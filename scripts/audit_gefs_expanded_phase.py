#!/usr/bin/env python3
"""Offline phase replay and exact native-range quote after worker closure.

This module has no acquisition or fitting interface. The live watcher calls it
only after its exact worker has exited. A quote is evidence for a subsequent
finite authority; it does not permit a GRIB request.
"""
from __future__ import annotations
from collections import Counter
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

import run_gefs_expanded_metadata as e

COUNTS = ('requests', 'settled', 'body_bytes', 'header_bytes',
          'uncertain_body_bytes', 'uncertain_header_bytes', 'unsettled_requests')


def strict_flags(value):
    for key, expected in e.FLAGS.items():
        e.need(type(value.get(key)) is type(expected) and value[key] == expected,
               'Closed technical evidence changes source, fitting or preservation flags')


def sum_costs(reports):
    result = dict.fromkeys(COUNTS, 0)
    for report in reports:
        costs = report['costs']
        e.need(set(costs) == set(COUNTS), 'Complete phase cost schema required')
        for key in COUNTS:
            e.need(type(costs[key]) is int and costs[key] >= 0, 'Exact nonnegative cost required')
            result[key] += costs[key]
    e.need(result['requests'] == result['settled']
           and result['uncertain_body_bytes'] == result['uncertain_header_bytes']
           == result['unsettled_requests'] == 0, 'Successful phase has unsettled exposure')
    return result


def validate_profile_chain(initial, final, names):
    """Only independently accepted new chunks may extend a resource profile."""
    e.need(set(initial) == set(final), 'Resource profile schema changed')
    original = {key: value for key, value in initial.items() if key != 'closed_chunks'}
    current = {key: value for key, value in final.items() if key != 'closed_chunks'}
    e.need(e.canonical(original) == e.canonical(current),
           'Resource limits, ownership, sources or original witnesses changed')
    inherited = initial['closed_chunks']; closed = final['closed_chunks']
    e.need(type(inherited) is dict and type(closed) is dict
           and len(names) == len(set(names)) and not set(inherited).intersection(names)
           and set(closed) == set(inherited).union(names), 'Closed resource chunk domain changed')
    for name, witness in inherited.items():
        e.need(e.canonical(witness) == e.canonical(closed[name]),
               'Inherited closed resource witness changed')


def validate_worker_witness(worker, authority, authority_path, final):
    expected = [sys.executable, '-B', authority['source']['path'],
                '--authority', str(authority_path), '--worker']
    e.need(worker['argv'] == expected and worker['source'] == authority['source'],
           'Worker command or frozen source differs')
    e.need(final['actual_rlimits'] == dict(RLIMIT_AS=[2*1024**3, 2*1024**3],
        RLIMIT_CPU=[14400, 14520], RLIMIT_FSIZE=[32*e.MIB, 32*e.MIB], RLIMIT_NOFILE=[128, 128]),
        'Actual metadata worker limits differ from the reviewed launch')


def native_quote(plan, parents):
    """Reconcile a complete generation-bound residual domain, with no values."""
    rows = plan['rows']; bykey = {row['parent_key']: row for row in rows}
    e.need(len(bykey) == len(rows) == 5208 and len(parents) == 5208,
           'Complete expanded residual parent domain required')
    seen = set(); field_ids = set(); total = 0; maximum = 0; months = Counter(); dates = set()
    for record in parents:
        task = record['task']; key = task['source_key']
        e.need(key in bykey and key not in seen and task == bykey[key]['task'],
               'Quoted source domain or task differs')
        strict_flags(record); seen.add(key)
        row = bykey[key]
        e.need(row['native_cache_candidate_refs'] == [] and row['native_exact_attempts'] == [],
               'A native cache candidate or spent query needs another partition')
        ranges = record['ranges']; size = record['parent']['size']
        e.need(type(size) is int and size > 0 and len(ranges) == 2
               and {r['short_name'] for r in ranges} == {'APCP', 'SOILW'}, 'Two exact quoted fields required')
        ordered = sorted(ranges, key=lambda r:r['start'])
        e.need(ordered[0]['end'] < ordered[1]['start'], 'Quoted native fields overlap')
        subtotal = 0
        for selected in ranges:
            start, end = selected['start'], selected['end']
            e.need(type(start) is int and type(end) is int and 0 <= start <= end < size
                   and 20 <= end-start+1 <= 2*e.MIB, 'Native quote range exceeds parent or field cap')
            length = end-start+1; subtotal += length; maximum = max(maximum, length)
            stable = [task['url'], start, end, selected['short_name']]
            digest = hashlib.sha256(json.dumps(stable, separators=(',', ':')).encode()).hexdigest()
            e.need(digest not in field_ids, 'Repeated exact native field quote'); field_ids.add(digest)
        e.need(subtotal == record['selected_native_bytes'], 'Parent byte quote differs from selected ranges')
        target = task['historical_targets']
        e.need(len(target) == 1, 'Exact rolling-history target required')
        dates.add(target[0]); months[target[0][:7]] += subtotal; total += subtotal
    e.need(seen == set(bykey) and len(field_ids) == 10416 and len(dates) == 651,
           'Incomplete quoted parent, field or day union')
    return dict(kind='gefs_expanded_exact_native_quote_v1', status='PASS_EXACT_RANGE_QUOTE',
        parents=5208, fields=10416, days=651, proposed_new_native_GETs=10416,
        selected_native_body_bytes=total, proposed_missing_native_body_bytes=total,
        verified_existing_native_fields_in_residual=0, maximum_selected_message_bytes=maximum,
        monthly_selected_body_bytes=dict(sorted(months.items())),
        field_domain_sha256=hashlib.sha256(e.canonical(sorted(field_ids))).hexdigest(),
        generation_and_literal_ranges_replayed=True,
        resource_admission_for_native_passed=False,
        new_native_authority_required=True, **e.FLAGS)


def audit_phase(authority_path):
    """Hold original locks while replaying a physically closed phase."""
    a, plan, initial = e.authority(authority_path, check_clock=False)
    root = Path(a['root']); phase = a['phase']
    final_ref = e.identity(root/(phase+'.final.json')); final = e.read(final_ref['path'])
    strict_flags(final)
    e.need(final['status'] == 'PASS' and final['authority'] == e.identity(authority_path),
           'Exact successful metadata phase required')
    launch = e.read(root/(phase+'.launch.json'))
    e.need(launch['authority'] == final['authority'], 'Phase authority differs from actual launch')
    import guard_gefs_existing_parent as pinned
    worker = launch['worker']; actual = pinned.process_identity(worker['pid'])
    e.need(not actual.get('alive'), 'Raw replay requires physical worker closure')
    if actual.get('exists'):
        e.need(actual['start_ticks'] == worker['start_ticks'], 'Worker PID identity changed')
    validate_worker_witness(worker, a, authority_path, final)
    profile = e.read(e.checked(final['profile']))
    validate_profile_chain(initial, profile, [g['name'] for g in a['groups']])
    import gefs_expanded_resources as resources
    locks = []
    try:
        for text in resources.lock_paths(profile):
            path = Path(text); before = path.lstat()
            e.need(path.resolve() == path and stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                   'Original lock must already exist as an unaliased regular file')
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            handle = os.fdopen(descriptor, 'rb')
            observed = os.fstat(descriptor)
            e.need((observed.st_dev, observed.st_ino) == (before.st_dev, before.st_ino),
                   'Original lock changed while opening')
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            locks.append(handle)
        before = resources.guard(profile, full=True)
        e.need([x['name'] for x in final['chunks']] == [g['name'] for g in a['groups']],
               'Final phase chunk domain differs')
        reports = []; parent_refs = []; parent_records = []
        for group, item in zip(a['groups'], final['chunks']):
            rows = [plan['rows'][i] for i in group['row_indices']]
            receipt = e.read(e.checked(item['receipt']))
            strict_flags(receipt)
            e.need(receipt['status'] == 'PASS' and receipt['source'] == a['source']
                   and receipt['plan'] == a['plan'], 'Chunk source or metadata plan changed')
            replay = e.audit_chunk(a, group['name'], rows, receipt)
            accepted = e.read(e.checked(item['acceptance']))
            e.need(accepted == replay, 'Fresh chunk replay differs from accepted evidence')
            e.need(profile['closed_chunks'][group['name']]['acceptance'] == item['acceptance'],
                   'Resource closure and independent acceptance disagree')
            reports.append(replay)
            parent_refs.extend(receipt['parent_results'])
            parent_records.extend(e.read(e.checked(ref)) for ref in receipt['parent_results'])
        costs = sum_costs(reports)
        count = 32 if phase == 'pilot' else 5176
        e.need(costs == final['costs'] and len(parent_refs) == count
               and costs['requests'] == 2*count, 'Exact metadata phase count differs')
        after = resources.guard(profile, full=True)
        value = dict(kind='gefs_expanded_metadata_phase_acceptance_v1', status='PASS', phase=phase,
            source=a['source'], audit_source=e.identity(Path(__file__).resolve()),
            authority=e.identity(authority_path), plan=a['plan'], final=final_ref,
            profile=final['profile'], chunks=final['chunks'], costs=costs,
            parents=count, fields=2*count, selected_native_bytes=sum(r['selected_native_bytes'] for r in reports),
            independent_chunk_and_ledger_replay=True, worker_physically_closed=True,
            resource_before=before, resource_after=after, **e.FLAGS)
        # Resource timings/free-space are observations, not deterministic replay
        # material: a later manual replay must not overwrite an old acceptance.
        output = root/(phase+'.accepted.json')
        e.need(not output.exists(), 'Closed phase acceptance is immutable; use read-only comparison')
        resources.guard(profile, incoming=len(e.canonical(value)), full=False)
        accepted_ref = e.write_new(output, value)
        quote_ref = None
        if phase == 'remaining':
            prior = e.read(root/'pilot.accepted.json'); strict_flags(prior)
            e.need(prior['status'] == 'PASS' and prior['plan'] == a['plan']
                   and prior['parents'] == 32, 'Closed pilot belongs to another plan')
            pilot_refs = []
            for item in prior['chunks']:
                pilot_refs.extend(e.read(e.checked(item['receipt']))['parent_results'])
            pilot_parents = [e.read(e.checked(ref)) for ref in pilot_refs]
            quote = native_quote(plan, pilot_parents+parent_records)
            quote.update(plan=a['plan'], scope=plan['scope'], reuse=a['reuse'],
                accepted_metadata_phases=[e.identity(root/'pilot.accepted.json'), accepted_ref],
                metadata_costs=sum_costs([prior, value]))
            e.need(quote['metadata_costs']['requests'] == 10416
                   and quote['metadata_costs']['body_bytes'] <= e.BODY_CAP
                   and quote['metadata_costs']['header_bytes'] <= e.HEADER_CAP,
                   'Whole new metadata accounting exceeds authority')
            resources.guard(profile, incoming=len(e.canonical(quote)), full=False)
            quote_ref = e.write_new(root/'native.quote.json', quote)
        return dict(status='PASS', phase=phase, acceptance=accepted_ref, native_quote=quote_ref,
                    **e.FLAGS)
    finally:
        for handle in locks:
            handle.close()
