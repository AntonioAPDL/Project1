#!/usr/bin/env python3
"""Correct an unsupported metadata projection; inherit all recovery spending."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import signal
import time
import urllib.parse

import recover_gefs_timing_exceptions as recovery


def corrected_url(key):
    # timeFinalized is documented but this endpoint explicitly refuses it.
    fields='name,bucket,generation,metageneration,size,md5Hash,crc32c,etag,timeCreated,updated'
    return recovery.GCS+'storage/v1/b/'+recovery.BUCKET+'/o/'+urllib.parse.quote(key,safe='')+'?fields='+fields


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prior',type=Path,required=True)
    p.add_argument('--output-directory',type=Path,required=True);a=p.parse_args()
    resource.setrlimit(resource.RLIMIT_AS,(768*recovery.MIB,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(120,)*2);signal.alarm(600)
    prior=json.loads(a.prior.read_text());root=a.prior.parent
    def checked(ref):
        recovery.need(recovery.identity(ref['path'])==ref,'Changed prior recovery evidence')
        return json.loads(Path(ref['path']).read_text())
    for ref in prior['artifacts']: recovery.need(recovery.identity(ref['path'])==ref,'Changed prior artifact')
    sources=json.loads((root/'sources.json').read_text())
    for ref in sources: recovery.need(recovery.identity(ref['path'])==ref,'Changed pinned acquisition source')
    recovery.need(prior['actual_requests']==82 and prior['candidate_native_fields']==32
                  and recovery.identity(prior['request_journal']['path'])==prior['request_journal'],
                  'Unexpected prior closed scope')
    events=[json.loads(x) for x in Path(prior['request_journal']['path']).read_text().splitlines()]
    intents={x['key']:x for x in events if x['event']=='intent'}
    outcomes={x['key']:x for x in events if x['event']=='outcome'}
    recovery.need(len(intents)==len(outcomes)==82 and set(intents)==set(outcomes),'Unsettled prior request')
    recovery.need(sum(x['body_reservation'] for x in intents.values())==prior['body_reservations'],
                  'Inherited body spending differs')
    a.output_directory.mkdir(mode=0o700)
    run=recovery.Recovery(a.output_directory)
    run.requests=prior['actual_requests'];run.body_reserved=prior['body_reservations']
    run.observed_body=prior['observed_entity_bytes'];run.uncertain_body_reserved=prior['uncertain_body_reservations']
    run.seen=set(intents)
    # Preserve the original lifetime, rather than renewing an exhausted clock.
    age=(recovery.datetime.now(recovery.timezone.utc)-recovery.datetime.fromisoformat(prior['finished_utc'])).total_seconds()+prior['elapsed_seconds']
    run.started=time.monotonic()-age
    run.write('continuation.authority.json',dict(prior=recovery.identity(a.prior),
        inherited_requests=run.requests,inherited_body_reservations=run.body_reserved,
        inherited_lifetime_seconds=age,maximum_total_requests=128,maximum_total_body_reservations=16*recovery.MIB,
        reason='Exact nine projection repairs after explicit unsupported-field responses; no scientific/native retry',
        sources=[recovery.identity(Path(__file__).resolve()),*sources],**recovery.FLAGS))
    scope=json.loads((root/'scope.json').read_text());groups={}
    for f in scope['fields']:groups.setdefault(f['url'],[]).append(f)
    results=[]
    for url,fields in sorted(groups.items()):
        key=url[len(recovery.HOST):];deadline=min(f['deadline'] for f in fields)
        old=next(x for x in prior['original_issue'] if x['url']==url)
        old_receipt=checked(old['mirror_metadata']);old_error=json.loads(Path(old_receipt['payload']['path']).read_text())
        recovery.need(old_receipt['response']['status']==400 and old_error['error']['message']=='Invalid field selection timeFinalized',
                      'Projection repair lacks exact failed-request evidence')
        got=run.fetch('GET',corrected_url(key),16384)
        item=dict(url=url,old_failed_metadata=old['mirror_metadata'],corrected_metadata=got['receipt'],status='HOLD_CORRECTED_METADATA',fields=[])
        if got['error'] is None and got['response']['status']==200:
            try:
                doc=json.loads(got['raw']);m=recovery.gcs_metadata(doc,key,deadline);item['metadata']=m
                if m['created_before_deadline']:
                    ix=run.fetch('GET',recovery.GCS+recovery.BUCKET+'/'+key+'.idx',65536)
                    recovery.need(ix['error'] is None and ix['response']['status']==200,'Mirror index unavailable')
                    task=dict(weather_issue_date=fields[0]['issue'],lead_hours=fields[0]['lead'],role=fields[0]['ensemble_role'])
                    ranges=recovery.selected_ranges(task,ix['raw'],m['size'])
                    for f in fields:
                        rng=next(r for r in ranges if r['short_name']==f['variable'])
                        native=run.fetch('GET',recovery.GCS+recovery.BUCKET+'/'+key+'?generation='+m['generation'],
                            rng['end']-rng['start']+1,headers={'Range':f"bytes={rng['start']}-{rng['end']}"})
                        recovery.need(native['error'] is None,'Mirror native request failed')
                        recovery.validate_range(native['response'],native['raw'],rng['start'],rng['end'],m['size'],generation=m['generation'])
                        item['fields'].append(dict(field_id=f['field_id'],identical_native_bytes=hashlib.sha256(native['raw']).hexdigest()==f['native_sha256'],
                                                   receipt=native['receipt'],payload=native['payload']))
                    item['status']='PASS_PRE_CUTOFF_GENERATION_IDENTICAL_MESSAGES' if all(x['identical_native_bytes'] for x in item['fields']) else 'HOLD_DIFFERENT_NATIVE_BYTES'
                else:item['status']='HOLD_MIRROR_GENERATION_CREATED_AFTER_CUTOFF'
            except (ValueError,KeyError,StopIteration,json.JSONDecodeError) as exc:item['error']=type(exc).__name__
        results.append(item)
    run.journal.close()
    result=dict(kind='gefs_corrected_mirror_projection_v1',prior=recovery.identity(a.prior),results=results,
        recovered_parents=sum(x['status']=='PASS_PRE_CUTOFF_GENERATION_IDENTICAL_MESSAGES' for x in results),
        cumulative_requests=run.requests,new_requests=run.requests-prior['actual_requests'],
        cumulative_body_reservations=run.body_reserved,cumulative_observed_entity_bytes=run.observed_body,
        cumulative_uncertain_body_reservations=run.uncertain_body_reserved,
        request_journal=recovery.identity(run.root/'requests.jsonl'),artifacts=run.outputs,
        time_finalized_not_reported_or_inferred=True,historical_public_access_still_unproven=True,
        authoritative_catalog_changed=False,**recovery.FLAGS)
    recovery.need(recovery.allocations(root)<16*recovery.MIB and recovery.allocations(root.parent)<32*recovery.MIB,
                  'Cumulative retained cap exceeded')
    run.write('final.json',result);print(json.dumps({k:v for k,v in result.items() if k not in ('results','artifacts')},sort_keys=True))


if __name__=='__main__':main()
