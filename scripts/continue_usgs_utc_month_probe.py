#!/usr/bin/env python3
"""One explicitly authorized unattempted month, within the original allowance.

The failed January 1993 URL stays held. Reuse the qualified wire reader and
quadrature, exact request ancestry, original campaign lock and cumulative caps.
"""
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import time

import expand_usgs_utc_coverage as base

PREVIOUS = base.BASE/'common_input_release_20261209_r01/independent_input_20261209_r01'
STAGE = base.BASE/'common_input_release_20261209_r01/source_correspondence_20261209_r01'
KIND = 'usgs_unattempted_month_continuation_v1'


def sources():
    return [base.identity(__file__), *base.source_bindings()]


def spend(rows):
    """Reconstruct durable exposure, including conservative unread-body charges."""
    costs = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
    attempted, settled = [], []
    open_url = None
    for row in rows:
        if row['event'] == 'request':
            base.require(open_url is None and row['method']=='GET' and row['url'] not in attempted,
                         'Ancestor has an open, duplicate or unexpected request')
            open_url = row['url']; attempted.append(open_url); costs['attempts'] += 1
        elif row['event'] == 'wire_charge':
            base.require(open_url is not None and row['part'] in ('header','body'), 'Unowned wire charge')
            a,b = row['observed_bytes'],row['uncertain_bytes']
            base.require(type(a) is int and type(b) is int and min(a,b)>=0, 'Invalid wire charge')
            costs[row['part']] += a+b
            costs['uncertain_'+row['part']] += b
        elif row['event'] == 'request_settled':
            base.require(open_url == row['url'], 'Ancestor settlement differs')
            base.require(row['cumulative_body_wire_bytes']==costs['body'] and
                         row['cumulative_header_bytes']==costs['header'] and
                         row['uncertain_body_bytes']==costs['uncertain_body'] and
                         row['uncertain_header_bytes']==costs['uncertain_header'], 'Ancestor costs differ')
            settled.append(open_url); open_url = None
        else:
            base.require(row['event']=='response_headers' and row['url']==open_url,
                         'Unknown or unowned ancestor event')
    base.require(open_url is None and attempted==settled, 'Ancestor request exposure is unsettled')
    return costs,attempted


def plan(parent=None):
    parent=PREVIOUS if parent is None else Path(parent)
    base.require(parent.resolve()==PREVIOUS.resolve(), 'Exact previous campaign required')
    old=base.read(parent/'gauge_plan.r01.json')
    receipt=base.read(parent/'gauge_probe.r01/receipt.json')
    auth=base.read(parent/'gauge_authorization.r01.json')
    refs={k:base.identity(parent/p) for k,p in dict(parent_plan='gauge_plan.r01.json',
        parent_receipt='gauge_probe.r01/receipt.json', parent_authorization='gauge_authorization.r01.json',
        parent_ledger='gauge_probe.r01/requests.jsonl', parent_marker='usgs_month_authorization_used.json').items()}
    handoff_ref=base.read(STAGE/'baseline.r01.json')['parent_handoff']
    handoff=base.read(base.checked(handoff_ref))
    base.require(Path(handoff_ref['path'])==parent/'handoff.r01.json', 'Exact earlier handoff required')
    for key,name in dict(parent_plan='gauge_plan.r01.json',parent_receipt='gauge_probe.r01/receipt.json',
                         parent_authorization='gauge_authorization.r01.json',parent_ledger='gauge_probe.r01/requests.jsonl').items():
        base.require(refs[key]==handoff['artifacts'][name], 'Ancestor differs from the reviewed handoff')
    for ref in old['source_bindings']:base.checked(ref)
    base.checked(old['contract'])
    for item in old['parents']:base.checked(item['receipt']);base.checked(item['ledger'])
    base.require(old['limits']==receipt['limits']==auth['limits']==base.LIMITS,
                 'Original cumulative allowance differs')
    base.require(receipt['plan']==auth['plan']==refs['parent_plan'] and
                 receipt['authorization']==refs['parent_authorization'] and
                 base.read(refs['parent_marker']['path'])['authorization']==refs['parent_authorization'],
                 'Original authorization or single-use marker differs')
    base.require([(x['bytes'],x['sha256']) for x in base.source_bindings()]==
                 [(x['bytes'],x['sha256']) for x in old['source_bindings']], 'Qualified dependencies changed')
    base.require(old['tasks']==base.make_plan(old['contract']['path'],
                 [p['receipt']['path'] for p in old['parents']])['tasks'], 'Original canonical task scope differs')
    raw=Path(refs['parent_ledger']['path']).read_bytes()
    base.require(raw.endswith(b'\n'), 'Incomplete ancestor ledger')
    costs,urls=spend([json.loads(line) for line in raw.splitlines()])
    base.require(costs==dict(attempts=receipt['request_attempts'],body=receipt['response_body_wire_bytes'],
                 header=receipt['response_header_bytes'],uncertain_body=receipt['uncertain_body_bytes'],
                 uncertain_header=receipt['uncertain_header_bytes']), 'Receipt differs from durable exposure')
    base.require(urls==[old['tasks'][0]['url']] and receipt['status']=='HOLD' and
                 len(receipt['windows'])==1 and receipt['windows'][0]['status']=='HOLD',
                 'Only the stopped first-request failure has this continuation')
    base.require(costs['attempts']+1<=base.LIMITS['attempts'] and
                 costs['body']+base.MIB<=base.LIMITS['body_wire_bytes'] and
                 costs['header']+16384<=base.LIMITS['header_bytes'], 'No original allowance remains')
    return dict(kind=KIND, schema_version=1, created_utc=base.now(), parent_handoff=handoff_ref, **refs,
                task=old['tasks'][1], prior_costs=costs, prior_attempt_urls=urls,
                cumulative_limits=base.LIMITS, maximum_new_attempts=1, source_bindings=sources(),
                failed_first_url_remains_held=True, **base.FLAGS)


def execute(plan_path, authorization_path, output, resource_guard, transport=base.request_once):
    p=base.read(plan_path);a=base.read(authorization_path);output=Path(output)
    base.require(a.get('kind')==KIND and a.get('root_review_approved') is True and
        a.get('plan')==base.identity(plan_path) and a.get('source_bindings')==sources() and
        a.get('output')==str(output.resolve()) and a.get('maximum_new_attempts')==1,
        'Exact source-bound root authorization required')
    base.require(output.absolute()==output.resolve() and output.parent==STAGE and
        not output.exists(), 'Exact fresh continuation output required')
    base.require(a.get('cumulative_limits')==base.LIMITS and
        datetime.now(timezone.utc)<base.gauge.utc_stamp(a['expires_utc']), 'Allowance differs or authorization expired')
    lock=(PREVIOUS/'usgs_month_campaign.lock').open('a+b')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    try:
        fresh=plan()
        base.require({k:v for k,v in p.items() if k!='created_utc'}==
                     {k:v for k,v in fresh.items() if k!='created_utc'}, 'Continuation evidence changed')
        resource_guard(incoming=base.MIB+16384)
        base.save(PREVIOUS/'usgs_month_continuation_used.json', dict(plan=base.identity(plan_path),
            authorization=base.identity(authorization_path), started_utc=base.now()))
        output.mkdir()
        def event(event,**fields):
            with (output/'requests.jsonl').open('ab') as h:
                h.write((json.dumps(dict(at_utc=base.now(),event=event,**fields),sort_keys=True)+'\n').encode())
                h.flush();os.fsync(h.fileno())
        seconds=min(180,max(0,(base.gauge.utc_stamp(a['expires_utc'])-datetime.now(timezone.utc)).total_seconds()))
        budget=dict(p['prior_costs'], tasks=[p['task']], attempt_urls=set(p['prior_attempt_urls']),
                    deadline=time.monotonic()+seconds, event=event)
        row=dict(p['task']);captured=False
        try:
            raw,headers=transport(p['task'],budget)
            target=output/'202101_full_month.response.json'
            with target.open('xb') as h:h.write(raw);h.flush();os.fsync(h.fileno())
            samples,meta=base.gauge.parse_samples(json.loads(raw),row['start_day'],row['end_exclusive'],retain_outside_target=True)
            result=base.quality.evaluate_window([r for r in samples if r['within_target_utc_window']],
                                               row['start_day'],row['end_exclusive'],meta['source_qualifier_definitions'])
            row.update(response=base.identity(target),headers=headers,status='native_window_captured',
                baseline_complete_days=result['baseline_accepted_days'],
                approved_only_candidate_complete_days=result['candidate_accepted_days'])
            captured=True
        except Exception as error:row.update(status='HOLD',error_type=type(error).__name__,error=str(error))
        prior=base.read(p['parent_receipt']['path'])
        result=dict(kind='bounded_usgs_utc_month_probe_v1',execution_mode=KIND,
            plan=p['parent_plan'],continuation_plan=base.identity(plan_path),authorization=base.identity(authorization_path),
            source_bindings=sources(),parent_receipt=p['parent_receipt'],parent_ledger=p['parent_ledger'],
            windows=[prior['windows'][0],row],limits=base.LIMITS,status='HOLD',
            continuation_task_status='native_window_captured' if captured else 'HOLD',
            original_first_month_still_held=True,new_request_attempts=budget['attempts']-p['prior_costs']['attempts'],
            request_attempts=budget['attempts'],response_body_wire_bytes=budget['body'],
            response_header_bytes=budget['header'],uncertain_body_bytes=budget['uncertain_body'],
            uncertain_header_bytes=budget['uncertain_header'],finished_utc=base.now(),**base.FLAGS)
        try:resource_guard(incoming=65536)
        except Exception as error:result.update(resource_failure=str(error),continuation_task_status='HOLD')
        base.save(output/'receipt.json',result)
        return result
    finally:fcntl.flock(lock,fcntl.LOCK_UN);lock.close()
