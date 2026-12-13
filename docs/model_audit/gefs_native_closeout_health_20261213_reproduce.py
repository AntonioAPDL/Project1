#!/usr/bin/env python3
"""Read-only replay of the closed r03 campaign and its retained partial batch.

This health investigation issues no HTTP, modifies no old namespace, writes no
data product, and grants no restart. Stdout is a bounded JSON health report.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

resource.setrlimit(resource.RLIMIT_AS, (2*1024**3,)*2)
resource.setrlimit(resource.RLIMIT_CPU, (300, 330))
resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2,)*2)
resource.setrlimit(resource.RLIMIT_NOFILE, (128,)*2)
sys.dont_write_bytecode = True


def guard(event, args):
    if event.startswith(('socket.', 'subprocess.', 'os.system', 'os.exec', 'os.posix_spawn')):
        raise RuntimeError('READ_ONLY_HEALTH_NETWORK_OR_CHILD_REFUSED')
    if event == 'open':
        if len(args) > 1 and isinstance(args[1], str) and any(c in args[1] for c in 'wax+'):
            raise RuntimeError('READ_ONLY_HEALTH_WRITE_REFUSED')
        if len(args) > 2 and isinstance(args[2], int) and args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
            raise RuntimeError('READ_ONLY_HEALTH_WRITE_REFUSED')
        if isinstance(args[0], (str, bytes)) and any(x in os.fsdecode(args[0]) for x in ('.netrc', '/gdex_access_', '/earthdata_access_')):
            raise RuntimeError('READ_ONLY_HEALTH_CREDENTIAL_REFUSED')


sys.addaudithook(guard)
ROOT = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_dual_site_native_20261213_r03')
sys.path.insert(0, str(ROOT/'sources'))
import run_gefs_dual_site as campaign
engine = campaign.engine
started = time.monotonic()


def summary(rows):
    result = dict(days=len(rows), first=min(x['target_date'] for x in rows),
                  last=max(x['target_date'] for x in rows))
    for key in ('ppt_mm', 'soil_m3_m3', 'log1p_ppt_mm', 'log1p_soil_m3_m3'):
        values = [x[key] for x in rows]
        assert all(math.isfinite(x) and x >= 0 for x in values)
        result[key] = dict(minimum=min(values), median=statistics.median(values), maximum=max(values))
    assert all(x['soil_m3_m3'] <= 1 for x in rows)
    assert all(abs(math.log1p(x['ppt_mm'])-x['log1p_ppt_mm']) <= 1e-14
        and abs(math.log1p(x['soil_m3_m3'])-x['log1p_soil_m3_m3']) <= 1e-14 for x in rows)
    result['zero_precipitation_days'] = sum(x['ppt_mm'] == 0 for x in rows)
    result['nonfinite_or_negative_values'] = 0
    return result


authority = campaign.read(ROOT/'campaign.authority.json')
final_ref = campaign.identity(ROOT/'campaign.final.json')
final = campaign.read(campaign.checked(final_ref))
watch_ref = campaign.identity(ROOT/'campaign.watch.final.json')
watch = campaign.read(campaign.checked(watch_ref))
assert final['status'] == watch['status'] == 'HOLD'
assert final['phase'] == 'PRODUCTION' and final['category'] == 'OWNED_CHILD_FAILED'
assert watch['worker_physically_closed'] is True and watch['signals'] == [] and watch['remote_cleanup'] == []
assert watch['final'] == final_ref and all(c['closed'] and not c['signals'] for c in watch['children'])
for filename, key in (('campaign.launch.json', 'worker'), ('campaign.watch.launch.json', 'watcher')):
    assert not campaign.alive(campaign.read(ROOT/filename)[key])
for ref in authority['sources']: campaign.checked(ref)
manifest_ref = campaign.identity(ROOT/'native.manifest.json')
manifest = campaign.read(manifest_ref['path'])
assert dict(bytes=manifest_ref['bytes'], sha256=manifest_ref['sha256']) == campaign.read(ROOT/'campaign.preflight.json')['manifest']
byid = {f['field_id']:f for f in manifest['fields']}
accepted = final['accepted']; assert len(accepted) == 87
rows = []; seen = set(); costs = Counter(); proofs = []; timings = []
for entry in accepted:
    p = ROOT/(entry['batch_id']+'.accepted.json')
    assert campaign.read(p) == entry
    batch = campaign.read(campaign.checked(entry['batch']))
    campaign.checked(entry['final'])
    actual = engine.audit_batch(batch, Path(entry['output']))
    assert actual == entry['result'] and actual['status'] == 'PASS_TECHNICAL_NATIVE_BATCH'
    keys = {f['field_id'] for f in batch['fields']}
    assert not seen.intersection(keys) and all(f == byid[f['field_id']] for f in batch['fields'])
    seen.update(keys); rows.extend(campaign.read(Path(entry['output'])/'daily.json'))
    for key in ('requests', 'body_reserved_or_observed_bytes', 'header_reserved_or_observed_bytes', 'uncertain_body_bytes', 'uncertain_header_bytes'):
        costs[key] += actual[key]
    proofs.append(campaign.identity(p))
    if entry['batch_id'].startswith('P'):
        timings.append(dict(batch=entry['batch_id'], fields=entry['fields'], seconds=entry['elapsed_seconds']))
assert len(seen) == final['accepted_fields'] == 10240
assert len(rows) == len({x['target_date'] for x in rows}) == 640
partial_path = Path(authority['store'])/'P076-local'
partial_batch_ref = campaign.identity(ROOT/'batches/P076-local.json')
partial_batch = campaign.read(partial_batch_ref['path'])
partial_result = engine.audit_batch(partial_batch, partial_path)
assert partial_result['status'] == 'HOLD' and partial_result['qualified_fields'] == 119
journal_ref = campaign.identity(partial_path/'requests.jsonl')
events = [engine.parse_json(x) for x in engine.bound_bytes(partial_path/'requests.jsonl').splitlines()]
intents = {x['field_id']:x for x in events if x['event'] == 'intent'}
outcomes = {x['field_id']:x for x in events if x['event'] == 'outcome'}
published = {x['field_id'] for x in events if x['event'] == 'published'}
assert len(intents) == len(outcomes) == 120 and len(published) == 119
failed = [k for k,v in outcomes.items() if not v['success']]
assert len(failed) == 1 and set(intents)-published == set(failed)
assert not seen.intersection(published); reusable = seen|published
groups = defaultdict(list)
for key in sorted(published):
    record = campaign.read(partial_path/'qualified'/(key+'.json'))
    groups[byid[key]['target_date']].append(record)
complete_records = [x for group in groups.values() if len(group) == 16 for x in group]
recoverable_days = engine.qualification.aggregate_days(complete_records)
all_recoverable_rows = rows+recoverable_days
assert len(recoverable_days) == 7 and len(all_recoverable_rows) == 647
missing = set(byid)-reusable
never_issued = missing-set(intents)
assert len(reusable) == 10359 and len(missing) == 57 and len(never_issued) == 56
new_body = sum(byid[k]['range']['end']-byid[k]['range']['start']+1 for k in missing)
failed_key = failed[0]; f = byid[failed_key]
for key in costs: costs[key] += partial_result[key]
quarter = defaultdict(list)
for row in all_recoverable_rows:
    quarter[row['target_date'][:4]+'-Q'+str((int(row['target_date'][5:7])-1)//3+1)].append(row)
assert campaign.identity(ROOT/'campaign.final.json') == final_ref
assert campaign.identity(ROOT/'campaign.watch.final.json') == watch_ref
assert campaign.identity(partial_path/'requests.jsonl') == journal_ref
for ref in authority['sources']: campaign.checked(ref)
report = dict(kind='gefs_r03_readonly_native_health_v1', status='PASS_OFFLINE_REPLAY_OF_HELD_CAMPAIGN',
    observed_pacific=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(),
    campaign_status='HOLD', final=final_ref, watcher_final=watch_ref, manifest=manifest_ref,
    source=campaign.identity(Path(__file__).resolve()), accepted_batch_evidence=proofs,
    accepted_fields=len(seen), recoverable_partial_fields=len(published), total_reusable_fields=len(reusable),
    native_fields_total=len(byid), accepted_production_groups=len(timings), production_groups_total=77,
    partial_result=partial_result, partial_batch=partial_batch_ref, partial_journal=journal_ref,
    actual_new_native_costs=dict(costs), new_request_domain=dict(count=len(missing), first_attempts=len(never_issued),
      second_attempts=len(failed), body_bytes=new_body, header_reservation_bytes=len(missing)*engine.HEADER_RESERVE,
      field_ids=sorted(missing), never_issued_field_ids=sorted(never_issued)),
    failed_request=dict(field_id=failed_key, target_date=f['target_date'], variable=f['range']['short_name'],
      role=f['task']['role'], url=f['url'], range=f['range'], intent=intents[failed_key], outcome=outcomes[failed_key]),
    accepted_daily_summary=summary(rows), partial_complete_days=[x['target_date'] for x in recoverable_days],
    recoverable_daily_summary=summary(all_recoverable_rows), quarterly_summaries={k:summary(v) for k,v in sorted(quarter.items())},
    missing_daily_fields=dict(sorted(Counter(byid[k]['target_date'] for k in missing).items())),
    partial_published_by_day=dict(sorted((k,len(v)) for k,v in groups.items())),
    production_timings=timings, elapsed_seconds=time.monotonic()-started,
    network_and_child_and_write_audit_block=True, actual_HTTP_requests=0,
    old_namespace_modified=False, fitting_authorized=False, model_fits_started=0,
    source_adopted=False, input_release_promoted=False, article_changed=False)
raw = engine.canonical(report)
assert len(raw) <= 1024**2
sys.stdout.buffer.write(raw)
