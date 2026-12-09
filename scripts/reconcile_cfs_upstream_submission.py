#!/usr/bin/env python3
"""One read-only account-status observation after an ambiguous subset POST.

This never resubmits a job or infers that an absent job is safe to resubmit.
The official NCAR client documents status/ALL for account request history.
"""
from __future__ import annotations
import argparse
import json
from datetime import datetime,timezone
from pathlib import Path

import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access
import gdex_cfs_job_metadata as metadata
import run_cfs_fixed_day_campaign as base

TASK={'id':'upstream_ambiguous_submission_account_status','method':'GET',
    'url':'https://gdex.ucar.edu/api/status/ALL/','category':'metadata','metadata_only':True,
    'expected_status':200,'max_body_bytes':access.BODY_CAP,'timeout_seconds':30,
    'headers':{'Accept':'application/json','Accept-Encoding':'identity'}}


class AccountStatusOpener(metadata.JobMetadataOpener):
    def __init__(self,token,wire=None):
        super().__init__('status','1',token,wire)
        self.task=dict(TASK)


def observe(runtime,token_file,refresh=False):
    runtime=Path(runtime).resolve()
    failed=access.read_json(runtime/'upstream_probe_submit.json')
    if failed.get('complete') is not False or len(failed.get('records',[]))!=1:
        raise ValueError('one_ambiguous_first_submission_required')
    attempted=access.read_json(failed['records'][0]['receipt']['path'])
    if not (attempted.get('authenticated_request_sent') is True and attempted.get('request_id') is None
            and attempted.get('http_status') is None and attempted.get('observed_bytes')==0):
        raise ValueError('ambiguous_delivery_not_established')
    output=runtime/('submission_reconciliation_observation.r02.json' if refresh else 'submission_reconciliation_observation.r01.json')
    if output.exists():raise ValueError('closed_reconciliation')
    collector=capture.BoundedCapture(runtime/'capture',policy=base.POLICY)
    if refresh:
        prior=access.read_json(runtime/'submission_reconciliation_observation.r01.json')
        if prior.get('complete') is not True:raise ValueError('qualified_first_observation_required')
        access.verify(prior['body'])
        with collector._state() as state:
            row=state['requests'][capture.transport_key(TASK)]
            first=state['requests'][attempted['request_key']]['attempt_records'][0]
            quiet=(datetime.now(timezone.utc)-datetime.fromisoformat(first['finished_at_utc'])).total_seconds()
            if quiet<600 or row['lifetime_attempts']!=1 or row.get('manual_status_refresh') or not row.get('cache'):
                raise ValueError('finite_quiet_status_refresh_required')
            if access.identity(row['cache']['path'])!=prior['body']:raise ValueError('first_status_cache_changed')
            row['manual_status_refresh']={'at_utc':capture.now(),'preserved_cache':dict(row['cache']),
                'automatic_retry':False,'purpose':'explicit_review_after_600_second_POST_quiet_interval'}
            row['cache']=None
    collector.register_manifest('upstream_ambiguous_submission_reconciliation',[TASK],'B')
    token=access.read_private_token(token_file);opener=AccountStatusOpener(token);collector.opener=opener
    body=None;failure=None;count=None
    try:
        raw,_=collector.fetch(TASK);body=access.identity(collector.response_path(TASK))
        payload=opener.guard.json_body(raw)
        if not(payload.get('status')=='ok' and payload.get('http_response')==200
               and payload.get('error_messages')==[] and isinstance(payload.get('data'),list)):
            raise ValueError('unknown_account_status_envelope')
        count=len(payload['data'])
    except BaseException:
        failure='account_status_observation_stopped_no_retry'
    result={'kind':'cfs_ambiguous_submission_account_observation','complete':failure is None,
        'failure':failure,'body':body,'account_record_count':count,
        'ambiguous_submission':access.identity(runtime/'upstream_probe_submit.json'),
        'automatic_retries':0,'resubmissions':0,'source_adopted':False,'model_fits_started':0,
        'cumulative_resources':collector.summary(),
        'primary_documentation':'https://github.com/NCAR/gdex-api-client/blob/main/src/gdex_api_client/gdex_client.py'}
    access.immutable_json(output,result)
    return {'complete':result['complete'],'account_record_count':count,'failure':failure}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runtime',required=True)
    p.add_argument('--token-file',required=True);p.add_argument('--refresh',action='store_true');a=p.parse_args()
    print(json.dumps(observe(a.runtime,a.token_file,a.refresh)))


if __name__=='__main__':main()
