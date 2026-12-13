#!/usr/bin/env python3
"""Offline exact manifest, disjoint day batches and prospective storage admission.

This adapter accepts the *closed* expanded recovery, not the first 120-day
packet.  It replays lifetime request ancestry before identifying native fields
as unspent.  Its outputs are proposals: no HTTP, job submission, file writing,
scientific adoption or fitting authority is provided here.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import stat
import sys

MIB = 1024**2
GIB = 1024**3
MAX_JSON = 32*MIB
MAX_EVIDENCE = 256*MIB
BASE_URL = 'https://noaa-gefs-pds.s3.amazonaws.com/'
FLAGS = dict(native_acquisition_authorized=False, source_adopted=False,
             input_release_promoted=False, historical_publication_proven=False,
             source_editions_qualified=False, fitting_authorized=False,
             model_fits_started=0, native_GRIB_GETs=0, new_HTTP_requests=0, old_allowances_reset=False,
             article_changed=False)


class Hold(ValueError):
    pass


def need(ok, message='DUAL_SITE_PREPARATION_REFUSED'):
    if not ok:
        raise Hold(message)


def integer(value):
    need(type(value) is int and value >= 0, 'Exact nonnegative integer required')
    return value


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def _stamp(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def identity(path, maximum=MAX_EVIDENCE):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path and not path.is_symlink(),
         'Canonical nonsymlink evidence required')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_size <= integer(maximum), 'Bound finite regular evidence required')
    result = hashlib.sha256()
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        need(_stamp(before) == _stamp(os.fstat(stream.fileno())), 'Evidence changed before reading')
        for raw in iter(lambda: stream.read(MIB), b''):
            result.update(raw)
        need(_stamp(before) == _stamp(os.fstat(stream.fileno())), 'Evidence changed during reading')
    need(_stamp(before) == _stamp(path.lstat()), 'Evidence changed after reading')
    return dict(path=str(path), bytes=before.st_size, sha256=result.hexdigest())


def checked(reference, maximum=MAX_EVIDENCE):
    need(type(reference) is dict and set(reference) == {'path', 'bytes', 'sha256'}
         and type(reference['path']) is str and type(reference['bytes']) is int
         and reference['bytes'] >= 0 and type(reference['sha256']) is str
         and re.fullmatch('[0-9a-f]{64}', reference['sha256']) is not None,
         'Exact typed evidence identity required')
    need(identity(reference['path'], maximum) == reference, 'Bound evidence identity changed')
    return Path(reference['path'])


def strict(raw):
    def pairs(rows):
        value = {}
        for key, item in rows:
            need(key not in value, 'Duplicate JSON key')
            value[key] = item
        return value

    def nonfinite(_):
        raise Hold('Nonfinite JSON value')

    def finite_float(raw):
        value = float(raw)
        need(math.isfinite(value), 'Nonfinite JSON value')
        return value

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite,
                      parse_float=finite_float)


def read(path):
    reference = identity(path, MAX_JSON)
    value = strict(Path(path).read_bytes())
    need(identity(path, MAX_JSON) == reference, 'JSON evidence changed during reading')
    need(type(value) is dict, 'JSON evidence object required')
    return value


def module(reference, name):
    """Load only an explicitly bound old parser; prohibit bytecode side effects."""
    path = checked(reference)
    old_bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        value = importlib.util.module_from_spec(spec)
        sys.modules[name] = value
        spec.loader.exec_module(value)
        return value
    finally:
        sys.path.pop(0)
        sys.dont_write_bytecode = old_bytecode


def field_id(url, selected_range):
    """Identical stable request identity to prepare_gefs_native_manifest."""
    raw = json.dumps([url, selected_range['start'], selected_range['end'],
                      selected_range['short_name']], separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


def exact(method, url, start=None, end=None):
    return json.dumps([method, url, start, end], separators=(',', ':'))


def counts_digest(counts):
    result = hashlib.sha256()
    for key in sorted(counts):
        result.update(key.encode()+b'\0'+str(counts[key]).encode()+b'\0')
    return result.hexdigest()


def closed_process(record):
    need(type(record) is dict and type(record['pid']) is int and record['pid'] > 0
         and type(record['start_ticks']) is int, 'Exact process identity required')
    path = Path('/proc')/str(record['pid'])/'stat'
    try:
        values = path.read_text().rsplit(')', 1)[1].split()
    except FileNotFoundError:
        return True
    need(len(values) > 19, 'Malformed current process identity')
    need(int(values[19]) != record['start_ticks'] or values[0] in ('Z', 'X'),
         'Original producer or watcher remains alive')
    return True


def _flags(value):
    for key, expected in FLAGS.items():
        # Accepted metadata records do not carry a new_HTTP_requests counter.
        if key == 'new_HTTP_requests':
            continue
        need(type(value.get(key)) is type(expected) and value[key] == expected,
             'Metadata preservation, adoption or fitting flags differ')


def validate_task(task, target_date):
    """Expanded calendar check; membership is separately bound to exact scope."""
    target = date.fromisoformat(target_date)
    need(target.isoformat() == target_date, 'Canonical target date required')
    need(type(task) is dict and task['role'] in ('provider_mean', 'control')
         and type(task['cycle_hour_utc']) is int and task['cycle_hour_utc'] == 0
         and type(task['lead_hours']) is int and task['lead_hours'] in (54, 60, 66, 72),
         'Exact rolling mean/control endpoints required')
    issue = (target-timedelta(days=2)).isoformat()
    stem = 'geavg' if task['role'] == 'provider_mean' else 'gec00'
    key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{task["lead_hours"]:03d}'
    need(task['weather_issue_date'] == issue and task['source_key'] == key
         and task['url'] == BASE_URL+key and task['variables'] == ['SOILW', 'APCP']
         and task['historical_targets'] == [target_date] and task['future_origins'] == [],
         'Expanded task source, target, variables or consumer identity differs')


def parent_source_key(record):
    """Read the actual producer contract, never invent a top-level alias."""
    need(type(record) is dict and type(record.get('task')) is dict,
         'PARENT_TASK_SCHEMA_REQUIRED')
    task = record['task']
    key = task.get('source_key')
    need(type(key) is str and bool(key), 'PARENT_SOURCE_KEY_REQUIRED')
    need(task.get('url') == BASE_URL+key, 'PARENT_SOURCE_URL_KEY_MISMATCH')
    need('source_key' not in record or record['source_key'] == key,
         'PARENT_SOURCE_KEY_ALIAS_MISMATCH')
    return key


def _ledger(reference, evidence):
    path = checked(reference)
    evidence[str(path)] = reference
    # Validate every line even when a frozen legacy parser ignores an event.
    with path.open('rb') as stream:
        for line in stream:
            need(line.endswith(b'\n') and len(line) <= MIB, 'Truncated or oversized ledger line')
            need(type(strict(line)) is dict, 'Ledger event object required')
    return path.read_bytes()


def replay_ancestry(scope, handoff, receipts, evidence):
    """Replay original copied-prefix inventory once, then every later ledger."""
    native = read(checked(scope['current_native_manifest']))
    evidence[scope['current_native_manifest']['path']] = scope['current_native_manifest']
    ancestor_ref = native['native_ancestry_replay_source']
    ancestor = module(ancestor_ref, '_dual_site_bound_ancestry')
    parser = module(scope['source'], '_dual_site_bound_scope')
    evidence[ancestor_ref['path']] = ancestor_ref
    evidence[scope['source']['path']] = scope['source']
    old_rows = scope['original_ancestry_ledgers']
    need(all(x['prefix'] is False for x in old_rows), 'Closed whole original ledgers required')
    for row in old_rows:
        _ledger(row['identity'], evidence)
    counts = ancestor.ancestry_counts(old_rows)
    for reference in scope['metadata_ledger_refs']:
        delta, _ = parser.metadata_ledger(_ledger(reference, evidence))
        counts.update(delta)
    counts.update(ancestor.request_events(_ledger(scope['supplemental_future_ledger'], evidence)))
    for reference in scope['current_native_ledgers']:
        delta, _ = parser.native_ledger(_ledger(reference, evidence))
        counts.update(delta)
    initial = dict(attempts=sum(counts.values()), distinct_keys=len(counts),
                   counts_sha256=counts_digest(counts))
    need(initial == scope['full_replayed_ancestry'], 'Full original ancestry replay differs')
    need(initial == handoff['predecessor_ancestry_reproduced'], 'Predecessor ancestry certificate differs')
    new_ledgers = [x['ledger'] for x in handoff['accepted_chunk_evidence']]
    new_ledgers += [handoff['partial_ledger']]
    new_ledgers += [x['ledger'] for x in receipts]
    need(len({r['path'] for r in new_ledgers}) == len(new_ledgers), 'Repeated metadata ledger')
    for reference in new_ledgers:
        delta, _ = parser.metadata_ledger(_ledger(reference, evidence))
        # These later sources must consist solely of first-attempt metadata.
        for key, value in delta.items():
            method, url, start, end = strict(key)
            need(value == 1 and counts[key] == 0 and start is end is None
                 and (method == 'HEAD' or method == 'GET' and url.endswith('.idx')),
                 'Later metadata duplicated ancestry or contains native acquisition')
        counts.update(delta)
    final = dict(attempts=sum(counts.values()), distinct_keys=len(counts),
                 counts_sha256=counts_digest(counts))
    need(final['attempts'] == 227348 and final['distinct_keys'] == 225245,
         'Complete closed lifetime request counts differ')
    return counts, final


def build_fields(rows, references, engine, ancestry, *, expected_days):
    """Replay every literal inventory and exact source before proposing fields."""
    by_key = {row['parent_key']: row for row in rows}
    need(len(rows) == len(by_key) == len(references), 'Parent domain is not exact and unique')
    fields = []
    for key, row in sorted(by_key.items()):
        task = row['task']
        need(key == task['source_key'] and key in references
             and row['native_exact_attempts'] == [] and row['native_cache_candidate_refs'] == [],
             'Parent membership, existing acquisition or cache partition differs')
        target = task['historical_targets'][0]
        validate_task(task, target)
        reference = references[key]
        record = read(checked(reference))
        _flags(record)
        need(parent_source_key(record) == key and record['task'] == task
             and type(record['native_cache_bytes']) is int and record['native_cache_bytes'] == 0,
             'Accepted parent task or cache differs')
        parent = record['parent']
        need(type(parent) is dict and set(parent) == {'size', 'etag', 'last_modified'}
             and type(parent['size']) is int and parent['size'] > 0
             and type(parent['etag']) is str and 0 < len(parent['etag']) <= 256
             and type(parent['last_modified']) is str and bool(parent['last_modified']),
             'Complete immutable parent generation required')
        need(parsedate_to_datetime(parent['last_modified']).tzinfo is not None,
             'Dated parent generation required')
        index_ref = record['index_payload']
        index_path = checked(index_ref, 128*1024)
        selected = engine.selected_ranges(task, index_path.read_bytes(), parent['size'])
        need(record['ranges'] == selected and len(selected) == 2
             and {r['short_name'] for r in selected} == {'APCP', 'SOILW'}, 'Literal native ranges differ')
        need(type(record['selected_native_bytes']) is int
             and record['selected_native_bytes'] == sum(x['end']-x['start']+1 for x in selected),
             'Exact parent byte quote differs')
        for item in selected:
            start, end = item['start'], item['end']
            need(type(start) is int and type(end) is int and 0 <= start <= end < parent['size']
                 and 20 <= end-start+1 <= 2*MIB, 'Finite literal native range required')
            attempts = ancestry[exact('GET', task['url'], start, end)]
            need(type(attempts) is int and attempts == 0,
                 'Native exact request was previously attempted; recovery review required')
            fields.append(dict(field_id=field_id(task['url'], item), url=task['url'], task=task,
                parent=parent, range=item, target_date=target, parent_record=reference,
                index_payload=index_ref, ancestral_exact_GET_attempts=attempts))
    fields.sort(key=lambda f: (f['target_date'], f['task']['role'], f['task']['lead_hours'], f['range']['short_name']))
    validate_fields(fields, expected_days=expected_days)
    return fields


def validate_fields(fields, *, expected_days=None):
    need(type(fields) is list and len(fields) > 0, 'Nonempty field list required')
    identities = set()
    days = defaultdict(set)
    for field in fields:
        task = field['task']
        validate_task(task, field['target_date'])
        item = field['range']
        need(field['url'] == task['url'] and type(item['start']) is int and type(item['end']) is int
             and 0 <= item['start'] <= item['end'] < field['parent']['size']
             and item['short_name'] in ('APCP', 'SOILW')
             and field['field_id'] == field_id(field['url'], item)
             and field['field_id'] not in identities, 'Stable field identity/domain differs')
        need(type(field['ancestral_exact_GET_attempts']) is int
             and field['ancestral_exact_GET_attempts'] == 0, 'Unspent exact request required')
        identities.add(field['field_id'])
        selector = (task['role'], task['lead_hours'], item['short_name'])
        need(selector not in days[field['target_date']], 'Duplicate daily native selector')
        days[field['target_date']].add(selector)
    expected = {(role, lead, variable) for role in ('control', 'provider_mean')
                for lead in (54, 60, 66, 72) for variable in ('APCP', 'SOILW')}
    need(all(value == expected for value in days.values()), 'Incomplete daily native definition')
    if expected_days is not None:
        need(set(days) == set(expected_days), 'Expanded residual calendar differs')
    return dict(fields=len(fields), parents=len(fields)//2, days=len(days),
                selected_native_body_bytes=sum(f['range']['end']-f['range']['start']+1 for f in fields),
                field_domain_sha256=digest(sorted(identities)))


def build_manifest(recovery_root):
    """Read-only production adapter; refuses until worker *and watcher* close."""
    root = Path(recovery_root)
    need(root.is_absolute() and root.resolve() == root and root.is_dir(), 'Canonical recovery root required')
    evidence = {}

    def get(path=None, reference=None):
        reference = identity(path) if reference is None else reference
        path = checked(reference)
        value = read(path)
        evidence[str(path)] = reference
        return value, reference

    accepted, accepted_ref = get(root/'recovery.accepted.json')
    quote, quote_ref = get(root/'native.quote.json')
    final, final_ref = get(root/'recovery.final.json')
    watch, watch_ref = get(root/'recovery.watch.final.json')
    launch, _ = get(root/'recovery.launch.json')
    watch_launch, _ = get(root/'recovery.watch.launch.json')
    authority, authority_ref = get(root/'recovery.authority.json')
    need(authority['root'] == str(root) and launch['authority'] == authority_ref
         and final['authority'] == accepted['authority'] == authority_ref
         and accepted['final'] == final_ref and quote['acceptance'] == accepted_ref,
         'Closed recovery acceptance/authority chain differs')
    for value in (authority, accepted, quote, final, watch):
        _flags(value)
    need(accepted['kind'] == 'gefs_expanded_recovery_phase_acceptance_v1' and accepted['status'] == 'PASS'
         and quote['kind'] == 'gefs_expanded_recovery_exact_native_quote_v1'
         and quote['status'] == 'PASS_EXACT_RANGE_QUOTE' and final['status'] == watch['status'] == 'PASS'
         and watch['process_closed'] is True and watch['signals'] == [] and watch['failure'] is None
         and watch['audit']['acceptance'] == accepted_ref and watch['audit']['native_quote'] == quote_ref,
         'Complete successful metadata recovery and watcher closeout required')
    closed_process(launch['worker'])
    closed_process(watch_launch['watcher'])
    need(accepted['worker_physically_closed'] is True and accepted['independent_chunk_and_ledger_replay'] is True
         and accepted['old_HOLD_preserved'] is True, 'Independent closure evidence required')
    profile, profile_ref = get(reference=accepted['profile'])
    need(final['profile'] == profile_ref and profile['kind'] == 'gefs_expanded_recovery_resource_profile_v1',
         'Closed metadata resource profile binding differs')
    for reference in authority['sources']:
        checked(reference)
        evidence[reference['path']] = reference
    need(authority['source'] in authority['sources'], 'Controller is not in its frozen source registry')
    handoff, handoff_ref = get(reference=authority['plan'])
    plan, plan_ref = get(reference=authority['scope_plan'])
    scope, _ = get(reference=plan['scope'])
    need(handoff_ref == accepted['handoff'] == quote['handoff'] and plan_ref == handoff['scope_plan']
         == accepted['scope_plan'] == quote['scope_plan'], 'Exact expanded scope binding differs')
    need(plan['kind'] == 'gefs_expanded_metadata_plan_v1' and len(plan['rows']) == 5208
         and accepted['whole_metadata_parents'] == quote['parents'] == 5208
         and accepted['whole_metadata_fields'] == quote['fields'] == 10416
         and quote['days'] == 651 and quote['verified_existing_native_fields_in_residual'] == 0,
         'Complete expanded residual domain required')
    old_final, _ = get(reference=handoff['old_final'])
    old_watch, _ = get(reference=handoff['old_watcher_final'])
    need(old_final['status'] == old_watch['status'] == 'HOLD'
         and old_final['reason'] == 'Expanded disjoint-union free-space reserve does not fit'
         and old_watch['process_closed'] is True and old_watch['signals'] == []
         and handoff['old_HOLD_preserved'] is True, 'Original HOLD must remain preserved')
    for row in handoff['old_process_closure']:
        closed_process(row['expected'])
    parser = module(scope['source'], '_dual_site_exact_scope')
    future, _ = get(reference=scope['future_manifest'])
    tasks, sets, calendar_days = parser.calendar(scope['registered_origins'], future['tasks'])
    need({r['task']['url'] for r in plan['rows']} == sets['residual'], 'Independent expanded calendar differs')
    references = {}
    receipts = []
    for reference in handoff['completed_parent_records']:
        value, _ = get(reference=reference)
        key = parent_source_key(value)
        need(key not in references and value['source'] == handoff['old_source']
             and value['plan'] == plan_ref, 'Duplicate or substituted inherited parent')
        references[key] = reference
    need(len(references) == 2863, 'Exact inherited complete parent partition required')
    need(final['chunks'] == accepted['chunks'] and len(final['chunks']) == len(authority['groups']) == 11,
         'Complete immutable recovery chunk domain required')
    for group, chunk in zip(authority['groups'], final['chunks']):
        receipt, _ = get(reference=chunk['receipt'])
        acceptance, _ = get(reference=chunk['acceptance'])
        need(chunk['name'] == group['name'] == receipt['chunk'] == acceptance['chunk']
             and receipt['status'] == acceptance['status'] == 'PASS'
             and receipt['handoff'] == handoff_ref and receipt['scope_plan'] == plan_ref
             and acceptance['receipt'] == chunk['receipt'] and acceptance['ledger'] == receipt['ledger']
             and receipt['source'] == authority['source'], 'Recovery chunk source or receipt differs')
        rows = [handoff['rows'][i] for i in group['row_indices']]
        need(len(receipt['parent_results']) == len(rows), 'Recovery parent receipt coverage differs')
        for row, reference in zip(rows, receipt['parent_results']):
            value, _ = get(reference=reference)
            need(value['task'] == row['task'] and row['parent_key'] not in references
                 and value['source'] == authority['source'] and value['handoff'] == handoff_ref
                 and value['scope_plan'] == plan_ref,
                 'Duplicate or substituted recovery parent')
            references[row['parent_key']] = reference
        receipts.append(receipt)
    ancestry, ancestry_report = replay_ancestry(scope, handoff, receipts, evidence)
    # Use the reviewed expanded literal parser, with the frozen source identity
    # bound to this manifest. It has no first-packet calendar restriction.
    engine = module(handoff['old_source'], '_dual_site_bound_metadata')
    evidence[handoff['old_source']['path']] = handoff['old_source']
    fields = build_fields(plan['rows'], references, engine, ancestry, expected_days=calendar_days)
    summary = validate_fields(fields, expected_days=calendar_days)
    need(summary['fields'] == 10416 and summary['days'] == 651
         and summary['selected_native_body_bytes'] == quote['selected_native_body_bytes']
         == quote['proposed_missing_native_body_bytes']
         and summary['field_domain_sha256'] == quote['field_domain_sha256'],
         'Independent native byte quote or field domain differs')
    for field in fields:
        evidence[field['index_payload']['path']] = field['index_payload']
    # Complete rehash catches changes after each parser consumed its input.
    for reference in evidence.values():
        checked(reference)
    return dict(kind='gefs_dual_site_manifest_v1', status='OFFLINE_PROPOSAL_NOT_AUTHORIZED',
        recovery_root=str(root), recovery_acceptance=accepted_ref, recovery_quote=quote_ref,
        recovery_watch_final=watch_ref, closed_metadata_resource_profile=profile_ref,
        scope_plan=plan_ref, source=identity(Path(__file__).resolve()),
        source_evidence=sorted(evidence.values(), key=lambda r:r['path']), fields=fields, summary=summary,
        complete_lifetime_ancestry=ancestry_report, exact_native_previous_attempts=0,
        metadata_only_successor_queries_verified=True, all_metadata_producers_physically_closed=True,
        old_HOLD_preserved=True, native_quote_is_metadata_only=True,
        native_resource_admission_passed=False, **FLAGS)


def partition_manifest(manifest, remote_available):
    """Deterministic four-day pilots and whole-day production candidates.

    Unavailable remote/mixed trials are *unassigned*, not silently credited or
    transferred to a local grant. Production assignment needs measured pilots.
    """
    need(type(remote_available) is bool, 'Explicit remote availability required')
    need(manifest['kind'] == 'gefs_dual_site_manifest_v1', 'Expanded manifest schema required')
    fields = manifest['fields']
    summary = validate_fields(fields)
    need(summary == manifest['summary'] and summary['days'] >= 40, 'Exact finite pilot domain required')
    by_day = defaultdict(list)
    for field in fields:
        by_day[field['target_date']].append(field)
    days = sorted(by_day)
    for rows in by_day.values():
        rows.sort(key=lambda f:f['field_id'])
    # Evenly spaced date strata use no weather values or observed throughput.
    indices = [(i*(len(days)-1))//39 for i in range(40)]
    pilot_days = [days[i] for i in indices]
    need(len(set(pilot_days)) == 40, 'Forty distinct pilot days required')
    names = ['L1', 'H1', 'L2', 'H2', 'L4', 'H4', 'L8', 'H8', 'M4', 'M8']
    pilots = []
    unassigned = []
    for i, name in enumerate(names):
        chosen = pilot_days[i::10]
        number = int(name[1:])
        local = number if name.startswith('L') else number//2 if name.startswith('M') else 0
        remote = number if name.startswith('H') else number//2 if name.startswith('M') else 0
        enabled = remote == 0 or remote_available
        sites = dict(local=[], hummingbird=[])
        ids = [field['field_id'] for day in chosen for field in by_day[day]]
        if enabled:
            for j, day in enumerate(chosen):
                site = 'hummingbird' if local == 0 or name.startswith('M') and j >= 2 else 'local'
                sites[site].extend(field['field_id'] for field in by_day[day])
        else:
            unassigned.extend(ids)
        pilots.append(dict(name=name, days=chosen, field_ids=ids, fields=64,
            local_workers=local, remote_workers=remote, combined_workers=local+remote,
            enabled=enabled, sites=sites, site='mixed' if name.startswith('M') else
            'local' if local else 'hummingbird',
            selected_body_bytes=sum(f['range']['end']-f['range']['start']+1
                                    for day in chosen for f in by_day[day]),
            assignment_status='PROPOSED_NOT_GRANTED' if enabled else 'UNASSIGNED_REMOTE_UNAVAILABLE'))
    remaining = [day for day in days if day not in set(pilot_days)]
    production = []
    for i in range(0, len(remaining), 8):
        chosen = remaining[i:i+8]
        ids = [f['field_id'] for day in chosen for f in by_day[day]]
        production.append(dict(name=f'P{i//8+1:03d}', days=chosen, field_ids=ids,
            fields=len(ids), site='unassigned', assignment_status='WAIT_FOR_PILOT_ALLOCATION',
            selected_body_bytes=sum(f['range']['end']-f['range']['start']+1
                                    for day in chosen for f in by_day[day])))
    all_ids = [fid for item in pilots+production for fid in item['field_ids']]
    need(len(all_ids) == len(set(all_ids)) == len(fields)
         and set(all_ids) == {f['field_id'] for f in fields}, 'Partition is not an exact disjoint union')
    need(all(len(p['days']) == 4 and len(p['field_ids']) == 64
             and p['combined_workers'] <= 8 for p in pilots), 'Finite pilot packet bounds differ')
    return dict(kind='gefs_dual_site_partition_v1', status='OFFLINE_PROPOSAL_NOT_AUTHORIZED',
        manifest_sha256=digest(manifest), pilots=pilots, production=production,
        pilot_fields=640, pilot_days=40, maximum_combined_workers=8,
        unassigned_field_ids=unassigned, remote_available=remote_available,
        all_fields=len(fields), exact_disjoint_complete_day_partition=True, **FLAGS)


def prospective_resources(closed_usage, planned_logical, planned_allocated, free_bytes, *,
                          remote_incoming_logical=0, remote_incoming_allocated=0,
                          logical_cap=4*GIB, floor=30*GIB, campaign=40*GIB, scratch=320*MIB,
                          prospective_joint_cap_reason=None):
    """Price disjoint new storage plus simultaneous remote return on this host.

    Old allocation is already reflected in observed free space. Both incoming
    and final local copies must be charged if they can coexist; no compression,
    removal, campaign credit, or unused expired allowance offsets this grant.
    """
    need(type(closed_usage) is dict and 'logical_bytes' in closed_usage
         and 'allocated_bytes' in closed_usage, 'Measured closed candidate usage required')
    for value in closed_usage.values():
        integer(value)
    for value in (planned_logical, planned_allocated, free_bytes, remote_incoming_logical,
                  remote_incoming_allocated, logical_cap, floor, campaign, scratch):
        integer(value)
    need(floor == 30*GIB and campaign == 40*GIB and scratch >= 320*MIB,
         'Preserved floor, campaign and scratch reservations required')
    need(logical_cap == 4*GIB or logical_cap > 4*GIB
         and type(prospective_joint_cap_reason) is str and len(prospective_joint_cap_reason.strip()) >= 16,
         'A larger prospective joint ceiling requires an explicit documented reason')
    need(planned_allocated >= planned_logical and remote_incoming_allocated >= remote_incoming_logical,
         'Future physical caps must cover their logical data')
    logical = closed_usage['logical_bytes']+planned_logical+remote_incoming_logical
    need(logical <= logical_cap, 'Aggregate candidate logical ceiling does not fit')
    components = dict(free_floor_bytes=floor, uncredited_campaign_bytes=campaign,
                      scratch_reservation_bytes=scratch, new_local_allocated_cap_bytes=planned_allocated,
                      simultaneous_remote_incoming_allocated_cap_bytes=remote_incoming_allocated)
    required = sum(components.values())
    need(free_bytes >= required, 'Prospective dual-site free-space reserve does not fit')
    return dict(status='ALLOW_PROPOSAL_ONLY', closed_usage=dict(closed_usage),
        prospective_candidate_logical_bytes=logical, candidate_logical_cap_bytes=logical_cap,
        free_bytes=free_bytes, free_required=required, headroom_bytes=free_bytes-required,
        components=components, remote_transfer_is_not_NOAA_retry=True,
        remote_incoming_and_final_copies_charged_separately=True,
        preserved_closed_old_logical_cap_bytes=4*GIB,
        prospective_joint_cap_reason=prospective_joint_cap_reason,
        actual_old_bytes_removed=0, campaign_credit_bytes=0, **FLAGS)
