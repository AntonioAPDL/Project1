#!/usr/bin/env python3
"""Independent, read-only final union replay; imports no residual adapter."""
from collections import Counter
import contextlib
import hashlib
import io
import json
from pathlib import Path
import runpy
import sys
import time

started=time.monotonic()
# Reuse the already reviewed independent r03 reader, including its read-only,
# no-network/no-child/no-credential hook and finite process limits.
legacy=Path(__file__).with_name('gefs_native_closeout_health_20261213_reproduce.py')
capture=io.BytesIO();stream=io.TextIOWrapper(capture,encoding='utf8',write_through=True)
with contextlib.redirect_stdout(stream):old=runpy.run_path(str(legacy))
old_report=json.loads(capture.getvalue());stream.detach()
campaign=old['campaign'];engine=old['engine'];decoder=engine.qualification
base=old['ROOT'].parent
first=base/'gefs_exact_residual_20261213_r01'
last=base/'gefs_exact_residual_20261213_r02'
receipts=[];costs=Counter(old_report['actual_new_native_costs'])
records=[]
for key in sorted(old['published']):
    row=old['byid'][key];root=old['partial_path']
    actual=decoder.qualify_field(engine.bound_bytes(root/'native'/(key+'.grib2')),row,
                                 response=old['outcomes'][key]['response'])
    assert actual==campaign.read(root/'qualified'/(key+'.json'))
    records.append(actual)

all_published=set(old['published'])
prior_attempts=Counter({k:1 for k in old['intents']})
for root,expected_requests,expected_published,status in (
        (first,53,52,'HOLD'),(last,5,5,'PASS_TECHNICAL_EXACT_NATIVE_UNION')):
    authority=campaign.read(root/'residual.authority.json')
    final=campaign.read(root/'final.json');watch=campaign.read(root/'watch.final.json')
    assert final['status']==watch['status']==status
    assert watch['worker_physically_closed'] is True and not watch['signals']
    assert watch['final']==campaign.identity(root/'final.json')
    for name,key in (('launch.json','worker'),('watch.launch.json','watcher')):
        assert not campaign.alive(campaign.read(root/name)[key])
    for ref in authority['sources']:campaign.checked(ref)
    plan=campaign.read(campaign.checked(authority['plan']))
    assert campaign.read(authority['claim_path'])['authority']==campaign.identity(root/'residual.authority.json')
    assert plan['prior_costs']==dict(costs)
    table={x['field_id']:x for x in plan['missing']};store=Path(authority['store'])
    events=[engine.parse_json(x) for x in engine.bound_bytes(store/'requests.jsonl').splitlines()]
    intents={};outcomes={};published={}
    for i,event in enumerate(events,1):
        assert event['sequence']==i
        key=event['field_id'];row=table[key]
        assert row==old['byid'][key]
        n=row['range']['end']-row['range']['start']+1
        if event['event']=='intent':
            assert key not in intents and key not in all_published
            assert event['method']=='GET' and event['url']==row['url']
            assert event['range']==row['range'] and event['parent']==row['parent']
            assert event['field_digest']==engine.digest(row)
            assert event['reserved_body_bytes']==n and event['reserved_header_bytes']==engine.HEADER_RESERVE
            assert event['previous_attempts']==prior_attempts[key]<2
            assert not intents or len(published)==len(intents)
            intents[key]=event;prior_attempts[key]+=1
        elif event['event']=='outcome':
            assert key in intents and key not in outcomes
            assert type(event['success']) is bool
            if event['success']:
                raw=engine.bound_bytes(store/'native'/(key+'.grib2'))
                assert engine._outcome(row,dict(raw=raw,response=event['response'],
                    observed_header_bytes=event['observed_header_bytes']))=={
                        k:v for k,v in event.items() if k not in ('sequence','utc')}
            else:
                assert event['body_uncertain_bytes']==n
                assert event['header_uncertain_bytes']==engine.HEADER_RESERVE
            outcomes[key]=event
        else:
            assert event['event']=='published' and key in outcomes and outcomes[key]['success']
            assert key not in published and key not in all_published
            actual=decoder.qualify_field(engine.bound_bytes(store/'native'/(key+'.grib2')),row,
                                         response=outcomes[key]['response'])
            assert actual==campaign.read(store/'qualified'/(key+'.json'))
            assert engine.digest(actual)==event['qualified_sha256']
            records.append(actual);published[key]=event;all_published.add(key)
    assert len(intents)==len(outcomes)==expected_requests and len(published)==expected_published
    charge=dict(requests=len(intents),body_reserved_or_observed_bytes=sum(
        table[k]['range']['end']-table[k]['range']['start']+1 for k in intents),
        header_reserved_or_observed_bytes=len(intents)*engine.HEADER_RESERVE,
        uncertain_body_bytes=sum(table[k]['range']['end']-table[k]['range']['start']+1
            for k in intents if not outcomes[k]['success']),
        uncertain_header_bytes=sum(engine.HEADER_RESERVE for k in intents if not outcomes[k]['success']))
    assert all(final['new_costs'][k]==v for k,v in charge.items());costs.update(charge)
    receipts.append(dict(authority=campaign.identity(root/'residual.authority.json'),
        final=campaign.identity(root/'final.json'),watch=campaign.identity(root/'watch.final.json'),
        journal=campaign.identity(store/'requests.jsonl'),new_costs=charge))

assert len(records)==len(all_published)==176
extra=decoder.aggregate_days(records)
daily=sorted(old['rows']+extra,key=lambda x:(x['target_date'],x['weather_issue_date']))
assert len(extra)==11 and len(daily)==len({x['target_date'] for x in daily})==651
keys=[x['field_id'] for d in daily for x in d['source_fields']]
assert len(keys)==len(set(keys))==10416 and set(keys)==set(old['byid'])
assert sum(x['bytes'] for d in daily for x in d['source_fields'])==980171319
assert daily==campaign.read(last/'historical.daily.json')
assert dict(costs)==campaign.read(last/'final.json')['cumulative_native_chain_costs']
assert costs['requests']==10418 and costs['body_reserved_or_observed_bytes']==980361562
assert costs['uncertain_body_bytes']==190243 and costs['uncertain_header_bytes']==532480
result=dict(kind='gefs_exact_completion_independent_replay_v1',status='PASS_INDEPENDENT_FINAL_NATIVE_UNION',
    reader=campaign.identity(Path(__file__).resolve()),legacy_reader=campaign.identity(legacy),
    legacy_campaign=old_report['final'],continuations=receipts,
    daily=campaign.identity(last/'historical.daily.json'),daily_summary=old['summary'](daily),
    unique_new_native_fields=10416,native_fields_freshly_redecoded_here=10416,
    older_inherited_fields_not_freshly_redecoded_here=24768,whole_required_field_count=35184,
    cumulative_native_chain_costs=dict(costs),
    finite_attempts_verified=True,old_namespaces_modified=False,network_requests=0,
    source_adopted=False,input_release_promoted=False,model_fits_started=0,article_changed=False,
    finished_utc=campaign.now(),elapsed_seconds=time.monotonic()-started)
sys.stdout.buffer.write(engine.canonical(result))
