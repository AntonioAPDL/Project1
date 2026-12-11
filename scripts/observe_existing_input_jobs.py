#!/usr/bin/env python3
"""Finite read-only observation of two existing jobs; never launches acquisition.

Writes only a new source-bound observer packet. Existing processes, sources,
authorities, ledgers, clocks and reservations are never changed or signalled.
"""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from urllib.parse import urlparse

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
COLLECTOR = BASE / 'gefs_partial_index_inventory_20261209_r01'
WAITER = BASE / 'terminal_reconciliation_20261210_r01'
METADATA = BASE / 'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
ROOT = BASE / 'source_evidence_resolution_20261210_r01'
REVIEW = datetime(2026, 12, 11, 16, tzinfo=timezone.utc)
EXPIRY = datetime(2026, 12, 11, 20, tzinfo=timezone.utc)
COUNTS = dict(visited_tasks=173600, qualified_tasks=173599, quarantined_tasks=1,
    complete_origins=49, reused_bound_complete_origins=16)
FLAGS = dict(network_requests=0, model_fits_started=0, new_children_started=0,
    existing_processes_signalled=0, automatic_restarts=0, old_authorities_changed=False,
    source_adopted=False, input_release_promoted=False, fitting_authorized=False)
ALLOCATION = 192 * 1024
CLEANUP_RESERVE = 32 * 1024


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def now():
    return datetime.now(timezone.utc)


def utc_stamp(value):
    stamp=datetime.fromisoformat(value.replace('Z','+00:00'))
    need(stamp.utcoffset()==timedelta(0), 'Explicit UTC evidence timestamp required')
    return stamp


def identity(path):
    p = Path(path)
    need(p.is_absolute() and p.is_file() and not p.is_symlink(), 'Absolute regular evidence required')
    size = p.stat().st_size
    h = hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    need(p.stat().st_size == size, 'Evidence grew during immutable replay')
    return dict(path=str(p.resolve()), bytes=size, sha256=h.hexdigest())


def checked(ref):
    need(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'}
        and identity(ref['path']) == ref, 'Immutable observer evidence changed')
    return Path(ref['path'])


def read(path, maximum=8 * 1024**2):
    p = Path(path)
    need(p.is_file() and not p.is_symlink() and p.stat().st_size <= maximum, 'Bounded regular JSON required')
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'Duplicate JSON key')
            out[key] = value
        return out
    return json.loads(p.read_bytes(), object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def process_record(pid):
    """Linux proc reads only. No kill(0), ps child, restart or signal."""
    need(type(pid) is int and pid > 0, 'Positive owned PID required')
    root = Path('/proc') / str(pid)
    try:
        stat = (root / 'stat').read_text().rsplit(')', 1)[1].split()
        argv = (root / 'cmdline').read_bytes().rstrip(b'\0').split(b'\0')
    except FileNotFoundError:
        return dict(pid=pid, alive=False, exists=False)
    return dict(pid=pid, exists=True, alive=stat[0] not in ('Z', 'X'), state=stat[0],
        start_ticks=int(stat[19]), argv=[v.decode() for v in argv if v])


def owned_process(expected):
    actual = process_record(expected['pid'])
    if actual['exists']:
        need(actual['start_ticks'] == expected['start_ticks'], 'Owned PID was reused')
        if actual['alive']:
            need(actual['argv'] == expected['argv'] and expected['source'] in actual['argv'],
                'Owned process command/source changed')
    return actual


def legacy_ledger(path, deadline=None):
    pending, attempts = {}, Counter()
    totals = dict(bytes=0, observed_bytes=0, uncertain_bytes=0, index_bytes=0, request_attempts=0)
    charge_events = {'body_charge', 'uncertain_body_bound_charge', 'interrupted_request_bound_charge'}
    end_events = {'request_complete', 'request_error', 'response', 'interrupted_request_settled'}
    informational = {'response_headers', 'transport_recovery_decision', 'http503_response_evidence', 'http503_retry_decision'}
    with Path(path).open() as stream:
        for number, line in enumerate(stream):
            if deadline is not None and number % 1000 == 0:
                need(now() < deadline, 'Observer review bound reached during ledger replay')
            need(line.endswith('\n') and len(line) <= 256 * 1024, 'Truncated or oversized ledger line')
            row = json.loads(line); kind, key = row['event'], row.get('request_id')
            if kind == 'request':
                need(key not in pending and type(row['reserved_bytes']) is int and row['reserved_bytes'] > 0,
                    'Invalid or duplicate durable reservation')
                pending[key] = dict(limit=row['reserved_bytes'], charged=0, index=row['url'].endswith('.idx'))
                attempts[(row['url'], row.get('byte_start'), row.get('byte_end'))] += 1
                totals['request_attempts'] += 1
            elif kind in charge_events:
                amount = row['read_bytes'] if kind == 'body_charge' else row['charged_bytes']
                need(key in pending and type(amount) is int and amount > 0, 'Unbound body charge')
                slot = pending[key]; slot['charged'] += amount
                need(slot['charged'] <= slot['limit'], 'Body charge exceeds reservation')
                totals['bytes'] += amount
                totals['observed_bytes' if kind == 'body_charge' else 'uncertain_bytes'] += amount
                if slot['index']:
                    totals['index_bytes'] += amount
                if kind == 'interrupted_request_bound_charge':
                    pending.pop(key)
            elif kind in end_events:
                need(key in pending, 'Unbound request termination')
                pending.pop(key)
            else:
                need(kind in informational, 'Unknown durable accounting event')
    need(not pending, 'Pending durable reservations remain')
    return totals, attempts


def terminal_headers(final, phase, binding_ref):
    need(final['kind'] == 'gefs_partial_index_controller'
        and final['status'] == 'inventory_complete_with_quarantine'
        and final['completed_phases'] == ['indices'] and final['child_return_code'] == 0,
        'Collector did not close its exact index-only phase')
    need(phase['kind'] == 'gefs_quarantined_index_invocation_receipt'
        and phase['status'] == 'PHASE_COMPLETED' and phase['qualified'] is True
        and phase['error'] is None and final['source_binding'] == phase['source_binding'] == binding_ref,
        'Collector invocation/source closure differs')
    for value in (final, phase):
        need(value['native_authorized'] is False and value['model_fits_started'] == 0
            and value['source_recipe_adopted'] is False, 'Collector permission was widened')
    need(final['complete_index_release_authorized'] is False, 'Partial inventory was promoted to complete release')


def audit_inventory(path, binding, deadline=None):
    value = read(path)
    config=read(checked(binding['original_source']['configuration']))
    expected_origins={x['study_origin']:x['inventory'] for x in config['origins']}
    need(value['kind'] == 'gefs_index_inventory_with_quarantine'
        and value['status'] == 'inventory_complete_with_quarantine'
        and all(value[key] == amount for key, amount in COUNTS.items()), 'Exact50-origin terminal counts differ')
    need(len(value['origins']) == 50 and len({x['study_origin'] for x in value['origins']}) == 50
        and {x['study_origin'] for x in value['origins']}==set(expected_origins),
        'Older inventory must contain50 distinct origins, not51')
    complete = quarantined = reused = tasks = 0
    for entry in value['origins']:
        if deadline is not None:
            need(now() < deadline, 'Observer review bound reached during plan replay')
        plan = read(checked(entry['plan']))
        need(plan['study_origin'] == entry['study_origin'], 'Origin plan identity differs')
        need(plan['inventory']==expected_origins[entry['study_origin']], 'Origin inventory source differs')
        checked(plan['inventory'])
        rows = plan['tasks']; keys = [(x['task']['member'], x['task']['lead_hours']) for x in rows]
        expected = {(member, lead) for member in range(31) for lead in range(54, 721, 6)}
        need(len(keys) == len(set(keys)) and all(x['task']['study_origin'] == entry['study_origin'] for x in rows),
            'Duplicated or shifted individual-member task')
        issue=(date.fromisoformat(entry['study_origin'])-timedelta(days=1)).isoformat()
        for row in rows:
            task=row['task'];stem='gec00' if task['member']==0 else 'gep%02d'%task['member']
            key='gefs.%s/00/atmos/pgrb2ap5/%s.t00z.pgrb2a.0p50.f%03d'%(issue.replace('-',''),stem,task['lead_hours'])
            need(task['weather_issue_date']==issue and task['object_url']=='https://noaa-gefs-pds.s3.amazonaws.com/'+key,
                'Individual-member issue/parent path changed')
        blocked = plan.get('quarantined_tasks', [])
        if blocked:
            need(len(blocked) == 1 and blocked[0]['task'] == binding['quarantine_task']
                and blocked[0]['status'] == 'quarantined'
                and blocked[0]['reason'] == 'proven_truncated_archived_parent'
                and blocked[0]['selected_field_values_produced'] is False and plan['complete'] is False
                and entry['complete'] is False, 'Unapproved quarantine disposition')
            expected.remove((blocked[0]['task']['member'], blocked[0]['task']['lead_hours']))
            audit = read(checked(blocked[0]['native_audit']))
            need(audit['status'] == 'quarantined' and audit['candidate_fields'] == audit['derived_ranges'] == []
                and audit['framing']['problem']['reason'] == 'declared_message_exceeds_parent_or_too_short',
                'Quarantine native proof changed')
            quarantined += 1
        else:
            need(entry['complete'] is True, 'Unlabelled partial origin')
            complete += 1
        need(set(keys) == expected and entry['qualified_tasks'] == len(rows)
            and entry['quarantined_tasks'] == len(blocked), 'Origin task support differs')
        reused += int(entry.get('bound_existing_plan_reused', False)); tasks += len(rows)
    need((complete, quarantined, reused, tasks) == (49, 1, 16, 173599), 'Independent origin/count totals differ')
    for key in ('native_authorized', 'complete_index_release_authorized', 'source_recipe_adopted'):
        need(value[key] is False, 'Inventory permission promoted')
    need(value['model_fits_started']==0 and value['source_eligibility']=='UNKNOWN', 'Inventory scientific scope promoted')
    return dict(inventory=identity(path),older_origins=50,complete_origins=49,partial_origins=1,
        visited_tasks=173600,qualified_tasks=173599,quarantined_tasks=1,reused_bound_plans=16,
        study_origins=51,complete_index_release_authorized=False)


def audit_terminal(profile, processes):
    need(not processes['collector']['alive'] and not processes['collector_child']['alive'], 'Collector is still active')
    root = Path(profile['collector_runtime'])
    final_ref=identity(root/'controller_final_receipt.json');phase_ref=identity(root/'controller_indices.receipt.json')
    final, phase = read(final_ref['path']), read(phase_ref['path'])
    binding_ref = profile['collector_support']['source_binding']; binding = read(checked(binding_ref))
    terminal_headers(final, phase, binding_ref)
    totals, attempts = legacy_ledger(checked(phase['ledger_after']), deadline=REVIEW)
    need(phase['ledger_after']['path'] == str(Path(binding['campaign']) / 'requests.jsonl'), 'Final ledger path differs')
    diagnostics = binding['diagnostic_totals']
    need(phase['diagnostic_totals_added_once'] == diagnostics and diagnostics['attempts'] == 5
        and diagnostics['charged'] == diagnostics['observed'] == 10076160 and diagnostics['uncertain'] == 0,
        'Diagnostic charges must be added exactly once')
    for target, extra in (('request_attempts', 'attempts'), ('bytes', 'charged'),
            ('observed_bytes', 'observed'), ('uncertain_bytes', 'uncertain')):
        totals[target] += diagnostics[extra]
    totals['new_requests'] = phase['new_network_attempts']
    need(totals == phase['lifetime_counters_after'], 'Lifetime totals differ from independent ledger replay')
    limits = binding['limits_unchanged']
    need(totals['bytes'] <= limits['source_body_bytes'] and totals['index_bytes'] <= limits['index_body_bytes']
        and totals['request_attempts'] <= limits['maximum_total_attempts']
        and max(attempts.values(), default=0) <= limits['maximum_attempts_per_request'], 'Old lifetime cap exceeded')
    inventory = audit_inventory(root / 'partial_index_inventory.json', binding, deadline=REVIEW)
    for ref in (final_ref,phase_ref,binding_ref,phase['ledger_after']):
        checked(ref)
    return dict(kind='existing_index_terminal_independent_audit_v1',status='PASS',
        final_receipt=final_ref,invocation_receipt=phase_ref,
        ledger=phase['ledger_after'],counters=totals,pending_reservations=0,diagnostics_added_once=True,
        inventory=inventory,source_binding=binding_ref,old_storage_reservation_released=False,**FLAGS)


def metadata_ledger(path):
    pending, keys, responses = {}, [], {}
    totals = dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0)
    with Path(path).open() as stream:
        for line in stream:
            need(line.endswith('\n') and len(line) <= 256*1024, 'Truncated metadata ledger')
            e=json.loads(line);kind,key=e['event'],e['request_id']
            if kind=='metadata_request':
                if 'at_utc' in e:
                    stamp=utc_stamp(e['at_utc'])
                    need(stamp<EXPIRY, 'Metadata request passed original expiry')
                    totals.setdefault('first_request_utc',e['at_utc']);totals['last_request_utc']=e['at_utc']
                parsed=urlparse(e['url'])
                need(key not in pending and e['method'] in ('HEAD','GET') and parsed.scheme=='https'
                    and parsed.netloc=='noaa-gefs-pds.s3.amazonaws.com' and not parsed.query and not parsed.fragment
                    and parsed.path.endswith('.idx')==(e['method']=='GET'), 'Native/nonqualified metadata request')
                need(e['body_reservation']==(128*1024 if e['method']=='GET' else 0)
                    and e['header_reservation']==16*1024, 'Metadata reservation widened')
                pending[key]=dict(body=0,header=0,body_cap=e['body_reservation'])
                keys.append((e['method'],e['url']));totals['attempts']+=1
            elif kind in ('metadata_header_charge','metadata_body_charge'):
                observed,uncertain=e['observed_bytes'],e['uncertain_bytes']
                need(key in pending and type(observed) is int and type(uncertain) is int
                    and min(observed,uncertain)>=0 and observed+uncertain>0, 'Unbound metadata charge')
                part='header' if kind=='metadata_header_charge' else 'body'
                pending[key][part]+=observed+uncertain
                need(pending[key][part] <= (16384 if part=='header' else pending[key]['body_cap']), 'Metadata charge exceeds reservation')
                totals[part]+=observed+uncertain;totals['uncertain_'+part]+=uncertain
            elif kind=='metadata_settled':
                need(key in pending, 'Unbound metadata settlement');pending.pop(key)
            else:
                need(kind=='metadata_response' and key in pending and key not in responses, 'Unknown metadata ledger event')
                responses[key]=dict(status=e['status'],headers=e['headers'])
    need(not pending, 'Metadata accounting remains pending')
    need(len(keys)==len(set(keys)), 'Repeated metadata exact key in finite sample')
    return totals,keys,responses


def audit_sample(receipt_ref, profile):
    waiter=read(checked(receipt_ref));need(waiter['authority']==profile['waiter_authority'],'Waiter authority changed')
    authority=read(checked(profile['waiter_authority']))
    need(authority['review_utc']==REVIEW.isoformat() and authority['until_utc']==EXPIRY.isoformat()
        and authority['metadata_maximum_parents']==9 and authority['metadata_maximum_new_attempts']==18,
        'Existing sample review/expiry bounds changed')
    if 'finished_utc' in waiter:
        need(utc_stamp(waiter['finished_utc'])<=EXPIRY, 'Existing waiter closed after original expiry')
    need(waiter.get('network_requests_started_by_waiter')==0 and waiter.get('native_GRIB_GETs')==0
        and waiter.get('model_fits_started')==0, 'Waiter scope widened')
    sample=read(checked(waiter['sample_receipt'])) if 'sample_receipt' in waiter else None
    paths={phase:METADATA/('run=overnight_'+phase+'_r01')/'receipt.json' for phase in ('pilot','inventory')}
    for phase,path in paths.items():
        need(not path.parent.exists() or path.exists(),
            'An existing '+phase+' follow-on run is without a closed receipt; its costs are unresolved')
    present={phase:path for phase,path in paths.items() if path.exists()}
    if not present:
        need(not list(METADATA.glob('run=overnight_*_r01')), 'A follow-on run exists without a closed receipt')
        return dict(kind='existing_metadata_sample_independent_audit_v1',status='NOT_RUN',
            waiter_status=waiter['status'],waiter_receipt=receipt_ref,parents_completed=0,**FLAGS)
    need('pilot' in present, 'Inventory wave lacks its original pilot')
    plan=read(checked(profile['metadata_plan']))
    tasks={entry['task']['source_key']:entry['task'] for entry in plan['tasks']}
    parents,all_keys,attempts,body,headers,ub,uh=set(),[],0,0,0,0,0
    runs=[]
    pilot_passed=False
    for phase,key in (('pilot','pilot_receipt'),('inventory','inventory_receipt')):
        if phase not in present:
            continue
        ref=identity(present[phase]);r=read(checked(ref));ledger=checked(r['ledger']);counts,requests,responses=metadata_ledger(ledger)
        if sample is not None:
            need(sample.get(key)==ref, 'Sample summary points to a different run')
        auth_ref=identity(WAITER/'metadata_handoff_r01'/(phase+'.authorization.json'))
        auth=read(auth_ref['path'])
        need(auth['kind']=='rolling_gefs_metadata_authorization' and auth['root_review_approved'] is True
            and auth['phase']==phase and auth['source']==profile['worker_source']
            and auth['plan']==profile['metadata_plan'] and auth['output_root']==str(present[phase].parent)
            and auth['maximum_new_attempts']<=(2 if phase=='pilot' else 16)
            and auth['maximum_seconds']==(120 if phase=='pilot' else 600)
            and 0<len(auth['task_keys'])<=(1 if phase=='pilot' else 8), 'Scoped sample authority differs')
        for field in ('started_utc','child_started_utc'):
            if field in auth:
                need(utc_stamp(auth[field])<REVIEW,'Exposed metadata child start is past review')
            if field in r:
                need(utc_stamp(r[field])<REVIEW,'Exposed metadata child start is past review')
        if 'finished_utc' in r:
            finished=utc_stamp(r['finished_utc']);need(finished<=EXPIRY, 'Metadata receipt passed original expiry')
            if 'last_request_utc' in counts:
                need(utc_stamp(counts['last_request_utc'])<=finished,'Metadata request follows its receipt closure')
        if phase=='inventory':
            need(pilot_passed, 'Inventory started without a qualified actual pilot')
        maximum=2 if phase=='pilot' else 16
        need(r['kind']=='rolling_gefs_metadata_inventory_receipt' and r['registered_parents']==960
            and r['new_attempts']==counts['attempts']<=maximum and r['body_bytes']==counts['body']
            and r['header_bytes']==counts['header'] and r['uncertain_body_bytes']==counts['uncertain_body']
            and r['uncertain_header_bytes']==counts['uncertain_header'], 'Metadata receipt differs from durable accounting')
        need(r['source']==profile['worker_source'] and r['plan']==profile['metadata_plan'], 'Metadata source/plan differs')
        for flag in ('source_adopted','input_release_promoted','fitting_authorized','native_download_authorized','controller_mutated'):
            need(r[flag] is False,'Metadata permission widened')
        need(r['model_fits_started']==r['native_GRIB_GETs']==0, 'Native acquisition or fits appeared')
        need(set(r['parent_results']).issubset(set(auth['task_keys'])), 'Parent outside exact authority')
        for source_key,parent_ref in r['parent_results'].items():
            value=read(checked(parent_ref));raw=checked(value['index_payload']).read_bytes()
            need(value['source_key']==source_key and value['task']==tasks.get(source_key) and len(value['ranges'])==2
                and {x['short_name'] for x in value['ranges']}=={'APCP','SOILW'}, 'Incomplete parent native-variable support')
            size=value['parent']['size'];selected=0
            lines=[line for line in raw.decode().splitlines() if line.strip()]
            for item in value['ranges']:
                need(0<=item['start']<=item['end']<size and item['raw'] in lines,
                    'Selected interval is not in retained index/parent bounds')
                position=lines.index(item['raw'])
                end=int(lines[position+1].split(':',2)[1])-1 if position+1<len(lines) else size-1
                task=value['task'];lead=task['lead_hours']
                description=f'{lead} hour fcst' if item['short_name']=='SOILW' else f'{lead-6}-{lead} hour acc fcst'
                marker='ENS=ens mean' if task['role']=='provider_mean' else 'ENS=low-res ctl'
                need(int(item['raw'].split(':',2)[1])==item['start'] and item['end']==end
                    and item['description']==description and item['raw'].endswith(':'+marker),
                    'Independent index interval/role/range arithmetic differs')
                selected+=item['end']-item['start']+1
            need(selected==value['selected_native_bytes']>0, 'Selected range cost differs')
            parents.add(source_key)
        clean=r['status'] in ('phase_complete','metadata_complete') and r['error'] is None
        if clean:
            need(len(responses)==len(requests) and all(e['status']==200 and e['headers'].get('Location') is None
                and e['headers'].get('Retry-After') is None for e in responses.values()), 'Successful metadata response is refused/redirected')
        if phase=='pilot' and clean:
            need(counts['uncertain_body']==counts['uncertain_header']==0 and len(r['parent_results'])==1
                and {method for method,_ in requests}=={'HEAD','GET'}, 'Actual pilot did not qualify')
            assessment_ref=identity(present[phase].parent/'pilot_assessment.json')
            if sample is not None:
                need(sample['pilot_assessment']==assessment_ref, 'Pilot assessment summary changed')
            assessment=read(assessment_ref['path'])
            need(assessment['kind']=='rolling_gefs_metadata_pilot_assessment' and assessment['status']=='PASS'
                and assessment['receipt']==ref and assessment['actual_methods']==['GET','HEAD'], 'Independent pilot assessment differs')
            pilot_passed=True
        all_keys+=requests;attempts+=counts['attempts'];body+=counts['body'];headers+=counts['header']
        ub+=counts['uncertain_body'];uh+=counts['uncertain_header'];runs.append(dict(phase=phase,receipt=ref,status=r['status'],parents=len(r['parent_results']),
            first_request_utc=counts.get('first_request_utc'),last_request_utc=counts.get('last_request_utc'),
            child_start_timestamp_exposed=any(key in auth or key in r for key in ('started_utc','child_started_utc'))))
    need(runs and len(parents)<=9 and attempts<=18 and len(all_keys)==len(set(all_keys)), 'Finite sample count/reuse differs')
    if sample is not None:
        need(sample['parents_completed']==len(parents) and sample['registered_parents']==960
            and sample['full_historical_metadata_complete'] is False, '960-parent sample scope promoted')
    success=sample is not None and sample['status'] in ('BOUNDED_METADATA_SAMPLE_FINISHED','PILOT_PASS_COSTED_REMAINDER_HELD')
    if success:
        need(ub==uh==0 and all(x['status'] in ('phase_complete','metadata_complete') for x in runs), 'Successful sample contains uncertainty/failure')
    return dict(kind='existing_metadata_sample_independent_audit_v1',status='PASS' if success else 'HOLD_EXISTING_SAMPLE',
        waiter_receipt=receipt_ref,sample_receipt=waiter.get('sample_receipt'),runs=runs,parents_completed=len(parents),
        registered_historical_parents=960,attempts=attempts,body_bytes=body,header_bytes=headers,
        uncertain_body_bytes=ub,uncertain_header_bytes=uh,full_historical_metadata_complete=False,
        review_utc=REVIEW.isoformat(),original_expiry_utc=EXPIRY.isoformat(),
        child_start_time_basis='Exposed_start_fields_checked_when_present;otherwise_bound_prelaunch_source_guard_not_measured_start',**FLAGS)


def make_profile():
    import source_resolution_resources as resources
    waiter_authority=identity(WAITER/'metadata_continuation.authorization.r01.json')
    a=read(waiter_authority['path']);base=read(checked(a['old_metadata_authorization']))
    support=base['partial_index_support'];launch=read(checked(support['launch']))
    wlaunch=identity(WAITER/'metadata_continuation.launch.r01.json');wl=read(wlaunch['path'])
    need(wl['authorization']==waiter_authority and wl['source']==a['source']
        and wl['review_utc']==a['review_utc'] and wl['until_utc']==a['until_utc'], 'Existing waiter launch binding differs')
    processes={}
    for name,pid,source in (('collector',support['controller_pid'],support['source']['path']),
            ('collector_child',support['child_pid'],support['source']['path']),('waiter',wl['pid'],a['source']['path'])):
        record=process_record(pid)
        need(record['alive'] and source in record['argv'], 'Initial owned live process identity required')
        processes[name]=dict(pid=pid,start_ticks=record['start_ticks'],argv=record['argv'],source=source)
    return dict(kind='finite_existing_input_observer_profile_v1',source=identity(Path(__file__).resolve()),
        resource_source=identity(Path(resources.__file__).resolve()),output=str(ROOT/'control/terminal_observer_r01'),
        created_utc=now().isoformat(),review_utc=REVIEW.isoformat(),original_expiry_utc=EXPIRY.isoformat(),
        poll_seconds=300,maximum_retained_bytes=ALLOCATION,collector_runtime=str(COLLECTOR),waiter_runtime=str(WAITER),
        collector_support=support,waiter_authority=waiter_authority,waiter_launch=wlaunch,
        worker_source=a['sources']['worker'],metadata_plan=base['plan'],
        immutable_sources=list(a['sources'].values())+[a['source']],processes=processes,
        collector_launch_unchanged=launch,older_origins=50,study_origins=51,historical_metadata_parents=960,**FLAGS)


def validate_profile(profile):
    need(profile['kind']=='finite_existing_input_observer_profile_v1' and profile['source']==identity(Path(__file__).resolve())
        and profile['review_utc']==REVIEW.isoformat() and profile['original_expiry_utc']==EXPIRY.isoformat()
        and profile['poll_seconds']==300 and profile['maximum_retained_bytes']==ALLOCATION
        and profile['output']==str(ROOT/'control/terminal_observer_r01')
        and profile['collector_runtime']==str(COLLECTOR) and profile['waiter_runtime']==str(WAITER)
        and all(profile[k]==v for k,v in FLAGS.items()), 'Exact finite read-only observer profile required')
    for ref in list(profile['collector_support'][k] for k in ('source','source_binding','authorization','launch'))+[
            profile['waiter_authority'],profile['waiter_launch'],profile['worker_source'],profile['metadata_plan'],
            profile['resource_source']]+profile['immutable_sources']:
        checked(ref)
    a=read(profile['waiter_authority']['path'])
    need(a['review_utc']=='2026-12-11T16:00:00+00:00' and a['until_utc']=='2026-12-11T20:00:00+00:00'
        and a['metadata_maximum_parents']==9 and a['metadata_maximum_new_attempts']==18,
        'Existing waiter clock or sample scope changed')
    launch=read(profile['waiter_launch']['path'])
    need(launch['authorization']==profile['waiter_authority'] and launch['source']==a['source']
        and launch['pid']==profile['processes']['waiter']['pid'], 'Existing waiter ownership binding differs')
    support=profile['collector_support'];binding=read(support['source_binding']['path']);wire=read(support['authorization']['path'])
    cl=read(support['launch']['path'])
    need(cl==profile['collector_launch_unchanged'] and cl['authorization']==support['authorization']
        and cl['controller_pid']==support['controller_pid']==profile['processes']['collector']['pid']
        and support['child_pid']==profile['processes']['collector_child']['pid']
        and wire['source']==support['source'] and wire['source_binding']==support['source_binding']
        and wire['mode']=='controller' and wire['root_review_approved'] is True and wire['native_authorized'] is False,
        'Existing collector authority/ownership binding differs')
    need(binding['permissions']==dict(indices=True,native=False,replay=False,complete_index_release=False,
        source_adoption=False,model_fitting=False), 'Existing collector permission scope changed')


def snapshot(profile):
    # Only small immutable-source/status/proc reads while jobs remain active.
    for ref in [profile['source'],profile['collector_support']['source'],profile['waiter_authority'],profile['worker_source']]:
        checked(ref)
    processes={key:owned_process(ref) for key,ref in profile['processes'].items()}
    progress=read(COLLECTOR/'progress.json',16384)
    need(progress['total_tasks']==173600 and 0<=progress['visited_tasks']<=173600
        and progress['qualified_tasks']+progress['quarantined_tasks']==progress['visited_tasks']
        and progress['quarantined_tasks']==1 and progress['native_authorized'] is False
        and progress['model_fits_started']==0, 'Live inventory scope/counts changed')
    status_path=WAITER/'metadata_continuation_r01/status.json'
    status=read(status_path,16384) if status_path.exists() else dict(status='NO_STATUS')
    controller=read(COLLECTOR/'controller_status.json',16384)
    stamp=datetime.fromisoformat(progress['updated_at_utc'])
    age=(now()-stamp).total_seconds()
    return dict(observed_utc=now().isoformat(),processes=processes,progress_age_seconds=age,
        progress_warning='INSPECT_STALE_PROGRESS_NO_AUTOMATIC_ACTION' if age>900 else None,
        collector_heartbeat_utc=controller['heartbeat_utc'],
        collector={key:progress[key] for key in ('status','visited_tasks','total_tasks','qualified_tasks','quarantined_tasks',
            'complete_origins','attempts','source_body_bytes_charged','uncertain_bytes','updated_at_utc')},
        waiter_status=status.get('status'),**FLAGS)


def disposition(at, live, terminal, waiter_receipt):
    if at>=REVIEW:
        return 'HOLD_OBSERVER_REVIEW_BOUND'
    if not live['processes']['collector']['alive'] and not live['processes']['collector_child']['alive'] and terminal is None:
        return 'AUDIT_TERMINAL'
    if waiter_receipt:
        return 'AUDIT_FOLLOWON'
    if not live['processes']['waiter']['alive']:
        return 'HOLD_WAITER_STOPPED_WITHOUT_RECEIPT'
    return 'WAIT_EXISTING_JOBS'


def execute(profile_path,authority_path,*,sleeper=time.sleep):
    import source_resolution_resources as resources
    p=read(profile_path);validate_profile(p);a=read(authority_path)
    need(a['kind']=='finite_existing_input_observer_authority_v1' and a['root_review_approved'] is True
        and a['profile']==identity(profile_path) and a['source']==p['source']
        and a['stop_utc']==REVIEW.isoformat() and now()<REVIEW, 'Reviewed unexpired observer authority required')
    output=Path(p['output']);need(not output.exists(),'Observer is single-use; no restart')
    resources.guard(ALLOCATION,packet='control');output.mkdir(parents=True,exist_ok=False)
    reserve=output/'cleanup.reserve'
    # This real, preallocated file is included in the192KiB admission and every
    # local usage check. Final HOLD cleanup consumes it without fresh admission.
    with reserve.open('xb') as stream:
        stream.write(b'\0'*CLEANUP_RESERVE);stream.flush();os.fsync(stream.fileno())
    def put(name,value,replace=False):
        raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        need(len(raw)<=32768,'Compact observer report required')
        usage=sum(x.stat().st_size for x in output.rglob('*') if x.is_file())
        need(usage+len(raw)<=ALLOCATION,'Observer packet cap reached')
        if not replace:
            resources.guard(len(raw),packet='control')
        path=output/name;pending=path.with_name(path.name+'.pending') if replace else path
        with pending.open('xb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        if replace:pending.replace(path)
        return identity(path)
    with (output/'.owner.lock').open('a') as owner:
        fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
        terminal=sample=None;final_status=None;error=None
        try:
            put('started.json',dict(profile=identity(profile_path),authority=identity(authority_path),started_utc=now().isoformat(),**FLAGS))
            while True:
                live=snapshot(p)
                receipt=WAITER/'metadata_continuation_r01/receipt.json'
                action=disposition(now(),live,terminal,receipt.exists())
                if action=='AUDIT_TERMINAL':
                    validate_profile(p);terminal=audit_terminal(p,live['processes']);put('terminal.audit.json',terminal)
                    continue
                if action=='AUDIT_FOLLOWON':
                    sample=audit_sample(identity(receipt),p);put('metadata.audit.json',sample)
                    final_status='OBSERVED_CLOSED_SAMPLE' if sample['status']=='PASS' else 'HOLD_EXISTING_FOLLOWON'
                    break
                if action.startswith('HOLD_'):
                    final_status=action;break
                live.update(observer_status='WAIT_EXISTING_JOBS',review_utc=REVIEW.isoformat(),
                    terminal_audited=terminal is not None,old_storage_reservation_released=False)
                put('status.json',live,replace=True)
                sleeper(min(p['poll_seconds'],max(0,(REVIEW-now()).total_seconds())))
        except (ValueError,OSError,KeyError,TypeError,RuntimeError) as caught:
            final_status='HOLD_INDEPENDENT_REVIEW';error=dict(type=type(caught).__name__,message=str(caught)[:512])
        result=dict(kind='finite_existing_input_observer_receipt_v1',status=final_status,error=error,
            profile=identity(profile_path),authority=identity(authority_path),finished_utc=now().isoformat(),
            terminal_audit=identity(output/'terminal.audit.json') if (output/'terminal.audit.json').exists() else None,
            metadata_audit=identity(output/'metadata.audit.json') if (output/'metadata.audit.json').exists() else None,
            older_origins=50,study_origins=51,historical_metadata_parents=960,
            old_storage_reservation_released=False,cleanup_from_preallocated_reserve=True,**FLAGS)
        raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        need(reserve.is_file() and not reserve.is_symlink() and reserve.stat().st_size==CLEANUP_RESERVE
            and len(raw)<=CLEANUP_RESERVE and not (output/'receipt.json').exists(), 'Preallocated bounded cleanup unavailable')
        with reserve.open('r+b') as stream:
            stream.write(raw);stream.truncate(len(raw));stream.flush();os.fsync(stream.fileno())
        reserve.rename(output/'receipt.json')
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('mode',choices=('propose','execute'))
    parser.add_argument('--profile',type=Path);parser.add_argument('--authority',type=Path);args=parser.parse_args()
    if args.mode=='propose':
        print(json.dumps(make_profile(),sort_keys=True,indent=2));return
    need(args.profile is not None and args.authority is not None,'Exact profile and authority required')
    result=execute(args.profile,args.authority);print(json.dumps(dict(status=result['status'],network_requests=0,model_fits_started=0)))


if __name__=='__main__':main()
