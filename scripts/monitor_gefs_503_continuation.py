#!/usr/bin/env python3
"""Finite, single-use GEFS index-continuation monitor and metadata adapter.

The old failed collector and closed HOLD waiters are evidence, not successes.
Only a separately authorized continuation can settle their shared ledger.  This
adapter reuses the frozen metadata transport and accounting without changing its
legacy completion validator, and never starts/restarts the index collector.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import sys
import time

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE / 'gefs_503_index_recovery_20261210_r01'
MONITOR = ROOT / 'monitor'
OLD = BASE / 'gefs_partial_index_inventory_20261209_r01'
RECONCILIATION = BASE / 'terminal_reconciliation_20261210_r01'
OLD_META = BASE / 'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
OLD_AUTH = OLD_META / 'deferred_authorization.r03.json'
OLD_CONTINUATION = RECONCILIATION / 'metadata_continuation.authorization.r01.json'
OBSERVER_AUTH = BASE / 'source_evidence_resolution_20261210_r01/control/terminal_observer.authority.r01.json'
REVIEW = datetime(2026, 12, 11, 16, tzinfo=timezone.utc)
EXPIRY = datetime(2026, 12, 11, 20, tzinfo=timezone.utc)
COUNTS = dict(visited_tasks=173600, qualified_tasks=173599, quarantined_tasks=1, complete_origins=49)
WORKER_SHA = '288a7cfe1560eb1650ac4c18ccb36eb4c116b678c662a5581d41e68ff41f2860'
FLAGS = dict(source_adopted=False, input_release_promoted=False, fitting_authorized=False,
    model_fits_started=0, article_changed=False, reference_fits_modified=False,
    old_authorities_changed=False, existing_processes_signalled=0, automatic_restarts=0,
    native_GRIB_GETs=0, collector_restarts_started=0)
MAX_CONTROL = 4 * 1024**2
RESERVE = 32768
CHILD_RSS = 512 * 1024**2
_MODULES = {}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc)


def utc(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    need(result.utcoffset() is not None and result.utcoffset().total_seconds() == 0, 'Explicit UTC required')
    return result


def read(path, maximum=8 * 1024**2):
    path = Path(path)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= maximum, 'Bounded regular JSON required')
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(path.read_bytes(), object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def identity(path, length=None):
    path = Path(path)
    need(path.is_absolute() and path.is_file() and not path.is_symlink(), 'Absolute regular evidence required')
    original = path.stat()
    size = original.st_size if length is None else length
    need(type(size) is int and 0 <= size <= original.st_size, 'Valid evidence prefix required')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        remaining = size
        while remaining:
            raw = stream.read(min(65536, remaining))
            need(bool(raw), 'Evidence truncated during hashing')
            digest.update(raw)
            remaining -= len(raw)
    after = path.stat()
    need((after.st_ino, after.st_size, after.st_mtime_ns) ==
        (original.st_ino, original.st_size, original.st_mtime_ns), 'Evidence changed during hashing')
    return dict(path=str(path.resolve()), bytes=size, sha256=digest.hexdigest())


def checked(ref, prefix=False):
    need(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'}, 'Exact evidence identity required')
    need(identity(ref['path'], ref['bytes'] if prefix else None) == ref, 'Bound evidence changed')
    return Path(ref['path'])


def module(ref, name):
    checked(ref)
    key = (ref['path'], ref['sha256'])
    if key not in _MODULES:
        sys.path.insert(0, str(Path(ref['path']).parent))
        spec = importlib.util.spec_from_file_location(name, ref['path'])
        value = importlib.util.module_from_spec(spec)
        sys.modules[name] = value
        spec.loader.exec_module(value)
        _MODULES[key] = value
    return _MODULES[key]


def process(pid):
    need(type(pid) is int and pid > 0, 'Positive PID required')
    root = Path('/proc') / str(pid)
    try:
        row = (root / 'stat').read_text().rsplit(')', 1)[1].split()
        argv = [p.decode() for p in (root / 'cmdline').read_bytes().rstrip(b'\0').split(b'\0') if p]
    except FileNotFoundError:
        return dict(pid=pid, exists=False, alive=False)
    return dict(pid=pid, exists=True, alive=row[0] not in ('Z', 'X'), start_ticks=int(row[19]), argv=argv)


def stopped(record):
    actual = process(record['pid'])
    if actual['exists']:
        need(actual['start_ticks'] == record['start_ticks'], 'PID reused; independent review required')
    need(not actual['alive'], 'Bound writer remains live')
    return actual


def build_plan(continuation_source, resource_source, *, monitor_source=None):
    """Read-only plan; root freezes these exact sources before authorizing it."""
    old = read(OLD_CONTINUATION)
    base = read(OLD_AUTH)
    observer = read(OBSERVER_AUTH)
    closures = dict(old_controller_failure=identity(OLD / 'controller_status.json'),
        old_controller_invocation=identity(OLD / 'controller_indices.receipt.json'),
        old_waiter_hold=identity(RECONCILIATION / 'metadata_continuation_r01/receipt.json'),
        old_observer_hold=identity(BASE / 'source_evidence_resolution_20261210_r01/control/terminal_observer_r01/receipt.json'),
        old_waiter_launch=identity(RECONCILIATION / 'metadata_continuation.launch.r01.json'),
        old_observer_launch=identity(BASE / 'source_evidence_resolution_20261210_r01/control/terminal_observer.launch.r01.json'))
    sources = dict(continuation=identity(continuation_source), resources=identity(resource_source),
        worker=base['controller'], bridge=old['sources']['bridge'],
        resource_auditor=base['resource_auditor'], observer=observer['source'])
    for ref in sources.values():
        checked(ref)
    need(sources['worker']['sha256'] == WORKER_SHA, 'Frozen metadata worker changed')
    value = dict(kind='gefs_503_continuation_monitor_plan_v1', runtime=str(ROOT),
        monitor_root=str(MONITOR), source=identity(monitor_source or Path(__file__).resolve()),
        sources=sources, old_metadata_authorization=identity(OLD_AUTH),
        old_continuation_authorization=identity(OLD_CONTINUATION),
        old_observer_authorization=identity(OBSERVER_AUTH), old_closed_evidence=closures,
        bridge_certificate=old['bridge_certificate'], metadata_plan=base['plan'],
        continuation_runtime=str(ROOT), expected_counts=COUNTS, campaign_origins=50,
        poll_seconds=300, review_utc=REVIEW.isoformat(), until_utc=EXPIRY.isoformat(),
        monitor_control_bytes=MAX_CONTROL, cleanup_reserve_bytes=RESERVE,
        metadata_maximum_parents=9, metadata_maximum_attempts=18,
        pilot_parents=1, pilot_attempts=2, pilot_seconds=120,
        inventory_parents=8, inventory_attempts=16, inventory_seconds=600,
        child_address_space_bytes=CHILD_RSS, metadata_limits=base['limits'],
        metadata_retention_reservation='Existing shared24MiB; no new or renewed allowance',
        metadata_scratch_reservation='Existing shared32MiB; no new or renewed allowance', **FLAGS)
    closed_ancestry(value)
    return value


def closed_ancestry(plan):
    refs = plan['old_closed_evidence']
    for ref in refs.values():
        checked(ref)
    failure, waiter, observer = [read(checked(refs[key])) for key in
        ('old_controller_failure', 'old_waiter_hold', 'old_observer_hold')]
    need(failure['status'] == 'failed' and failure['child_return_code'] == 2,
        'Preserved old collector must be the actual failed lineage')
    need(waiter['status'] == 'HOLD' and waiter['network_requests_started_by_waiter'] == 0,
        'Old waiter must remain a zero-acquisition HOLD')
    need(observer['status'] == 'HOLD_INDEPENDENT_REVIEW' and observer['new_children_started'] == 0
        and observer['network_requests'] == 0, 'Old observer must remain a closed HOLD')
    need(failure['source_binding'] == read(checked(plan['old_metadata_authorization']))['partial_index_support']['source_binding'],
        'Old failure binding differs from metadata ancestry')
    base = read(checked(plan['old_continuation_authorization']))
    for key in ('old_waiter_launch', 'old_observer_launch'):
        launch = read(checked(refs[key]))
        record = launch.get('process', launch)
        pid = record.get('pid', launch.get('pid'))
        need(type(pid) is int and not process(pid)['alive'], 'Old waiter/observer remains live')
    partial = read(checked(plan['old_metadata_authorization']))['partial_index_support']
    for key in ('controller_pid', 'child_pid'):
        need(not process(partial[key])['alive'], 'Old collector writer remains live')
    checked(base['bridge_certificate'])
    return refs


def validate(authority_path):
    authority = read(authority_path)
    need(authority['kind'] == 'gefs_503_continuation_monitor_authority_v1'
        and authority['root_review_approved'] is True, 'Fresh root-reviewed monitor authority required')
    need(authority['source'] == identity(Path(__file__).resolve())
        and authority['runtime'] == str(ROOT) and authority['python_executable'] == sys.executable,
        'Exact monitor source/runtime/interpreter required')
    plan = read(checked(authority['plan']))
    need(plan['kind'] == 'gefs_503_continuation_monitor_plan_v1' and plan['source'] == authority['source']
        and plan['runtime'] == str(ROOT) and plan['monitor_root'] == str(MONITOR), 'Fixed monitor plan required')
    for value in (authority, plan):
        need(utc(value['review_utc']) == REVIEW and utc(value['until_utc']) == EXPIRY,
            'Original review and expiry clocks cannot be renewed')
        need(all(type(value[key]) is type(flag) and value[key] == flag for key, flag in FLAGS.items()),
            'Preparation-only flags changed')
    need(now() < EXPIRY, 'Monitor authority expired')
    expected = dict(poll_seconds=300, monitor_control_bytes=MAX_CONTROL, cleanup_reserve_bytes=RESERVE,
        metadata_maximum_parents=9, metadata_maximum_attempts=18, pilot_parents=1, pilot_attempts=2,
        pilot_seconds=120, inventory_parents=8, inventory_attempts=16, inventory_seconds=600,
        child_address_space_bytes=CHILD_RSS, campaign_origins=50)
    need(all(type(plan[k]) is int and plan[k] == v for k, v in expected.items())
        and plan['expected_counts'] == COUNTS, 'Finite monitor scope changed')
    need(set(plan['sources']) == {'continuation', 'resources', 'worker', 'bridge', 'resource_auditor', 'observer'},
        'Exact monitor source closure required')
    for ref in plan['sources'].values():
        checked(ref)
    need(plan['sources']['worker']['sha256'] == WORKER_SHA, 'Frozen worker changed')
    closed_ancestry(plan)
    return authority, plan


def resources(plan):
    return module(plan['sources']['resources'], '_gefs_503_monitor_resources')


def save(plan, path, value, *, replace=False):
    path = Path(path)
    need(MONITOR in path.parents, 'Monitor writes confined to its new namespace')
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    need(len(raw) <= 128 * 1024, 'Compact monitor document exceeded128KiB')
    helper = resources(plan)
    with helper.packet_lock():
        helper.guard(incoming=len(raw), packet='monitor')
        # The shared helper provides fresh-output storage. Replace only our own status.
        if replace:
            pending = path.with_name(path.name + '.pending')
            ref = helper.save(pending, value, packet='monitor')
            checked(ref).replace(path)
            return identity(path)
        return helper.save(path, value, packet='monitor')


def deploy(authority_path):
    authority, plan = validate(authority_path)
    need(not MONITOR.exists(), 'Fresh monitor namespace required; no redeployment')
    helper = resources(plan)
    with helper.packet_lock():
        helper.guard(incoming=RESERVE + 16384, packet='monitor')
        MONITOR.mkdir()
        with (MONITOR / 'cleanup.reserve').open('xb') as stream:
            stream.write(bytes(RESERVE)); stream.flush(); os.fsync(stream.fileno())
        need((MONITOR / 'cleanup.reserve').stat().st_blocks * 512 >= RESERVE, 'Dense closeout reserve required')
    return save(plan, MONITOR / 'deployment.json', dict(kind='gefs_503_monitor_deployment_v1',
        authority=identity(authority_path), source=authority['source'], plan=authority['plan'],
        created_utc=now().isoformat(), **FLAGS))


def numerical_boundary(plan):
    bridge = module(plan['sources']['bridge'], '_gefs_503_monitor_bridge')
    checked(plan['bridge_certificate'])
    certificate = bridge.validate_certificate(plan['bridge_certificate'], force_deep=True)
    need(certificate['new_completion'] == read(checked(plan['bridge_certificate']))['new_completion'],
        'Numerical r02 closure differs')
    completion = read(checked(certificate['new_completion']))
    assessment = read(checked(completion['assessment']))
    need(completion['status'] == assessment['status'] == 'PASS'
        and completion['numerical_terminal_accepted'] is True
        and assessment['numerical_terminal_accepted'] is True
        and assessment['ledger_before'] == assessment['ledger_after'] == certificate['parent_ledger'],
        'Original numerical r02 proof must remain accepted and unchanged')
    checked(certificate['parent_ledger'])
    return dict(completion=certificate['new_completion'], ledger=certificate['parent_ledger'])


def terminal_boundary(plan):
    """Read-only independent old+new ledger replay; never edits old closure."""
    closed_ancestry(plan)
    continuation = module(plan['sources']['continuation'], '_gefs_503_monitor_continuation')
    handoff = continuation.terminal_handoff(root=ROOT)
    if handoff is None:
        return None
    need(handoff['kind'] == 'gefs_503_index_continuation_terminal_v1'
        and handoff['status'] == 'INVENTORY_COMPLETE_WITH_QUARANTINE',
        'Continuation is not a successful terminal; manual review required')
    need(handoff['counts']['campaign_origins'] == 50 and all(type(handoff['counts'][key]) is int
        and handoff['counts'][key] == count for key, count in COUNTS.items()),
        'Exact50-origin continuation counts required')
    need(not stopped(dict(pid=handoff['controller_pid'], start_ticks=handoff['controller_start_ticks']))['alive']
        and handoff['child_pid'] is None and handoff['child_start_ticks'] is None,
        'Continuation writer must be stopped before handoff')
    binding = read(checked(handoff['source_binding']))
    need(binding['source'] == plan['sources']['continuation'], 'Continuation producer differs')
    next_authority = read(checked(handoff['authority']))
    need(next_authority['source'] == binding['source'] and binding['authority'] == handoff['authority']
        and next_authority['plan'] == binding['plan'], 'Continuation authority/plan/source closure differs')
    continuation_plan = read(checked(binding['plan']))
    need(handoff['ancestor_failure'] == plan['old_closed_evidence']['old_controller_invocation'],
        'Actual failed invocation ancestry differs')
    observer = module(plan['sources']['observer'], '_gefs_503_monitor_independent_observer')
    before, after = continuation_plan['stopped_ledger_prefix'], handoff['ledger_after']
    checked(before, prefix=True)
    ledger = checked(after)
    need(before['path'] == after['path'] and before['bytes'] <= after['bytes'], 'Continuation ledger ancestry differs')
    counts, attempts = observer.legacy_ledger(ledger, deadline=REVIEW)
    seed = handoff['diagnostic_seed']
    need(seed == dict(attempts=5, charged=10076160, observed=10076160, uncertain=0),
        'Original diagnostic allowance must be counted exactly once')
    stage = read(checked(handoff['stage_receipt']))
    combined = dict(bytes=counts['bytes'] + seed['charged'], observed_bytes=counts['observed_bytes'] + seed['observed'],
        uncertain_bytes=counts['uncertain_bytes'] + seed['uncertain'], index_bytes=counts['index_bytes'],
        request_attempts=counts['request_attempts'] + seed['attempts'], new_requests=stage['new_network_attempts'])
    need(combined == handoff['cumulative_costs'] and combined['uncertain_bytes'] == 0,
        'Independent lifetime ledger+diagnostic-once reconciliation differs')
    need(all(value <= 2 for value in attempts.values()), 'Old+new exact-request attempt ceiling exceeded')
    inventory = checked(handoff['inventory_ref'])
    old_binding = read(checked(read(checked(plan['old_metadata_authorization']))['partial_index_support']['source_binding']))
    inventory_proof = audit_inventory(inventory, old_binding)
    need(identity(ledger) == after, 'Final ledger changed during independent terminal audit')
    return dict(terminal=handoff, independent_ledger_counters=combined,
        inventory=handoff['inventory_ref'], inventory_proof=inventory_proof,
        ledger=after, numerical=numerical_boundary(plan))


def audit_inventory(path, old_binding):
    """Independent explicit validator of the new50-origin inventory schema."""
    value = read(path)
    config = read(checked(old_binding['original_source']['configuration']))
    expected_origins = {row['study_origin']: row['inventory'] for row in config['origins']}
    need(value['kind'] == 'gefs_503_index_inventory_with_quarantine_v1'
        and value['status'] == 'inventory_complete_with_quarantine'
        and value['campaign_origins'] == 50 and all(value[key] == count for key, count in COUNTS.items()),
        'Exact new inventory coverage required')
    entries = value['origins']
    need(len(entries) == 50 and len({row['study_origin'] for row in entries}) == 50
        and {row['study_origin'] for row in entries} == set(expected_origins), 'Exact original50-origin calendar required')
    complete = quarantined = tasks = 0
    for entry in entries:
        need(now() < REVIEW, 'Review bound reached during independent inventory replay')
        p = read(checked(entry['plan']))
        origin = entry['study_origin']; rows = p['tasks']
        need(p['study_origin'] == origin and p['inventory'] == expected_origins[origin], 'Origin inventory binding differs')
        checked(p['inventory'])
        keys = [(row['task']['member'], row['task']['lead_hours']) for row in rows]
        expected = {(member, lead) for member in range(31) for lead in range(54, 721, 6)}
        need(len(keys) == len(set(keys)), 'Duplicate individual-member descriptor')
        issue = (date.fromisoformat(origin) - timedelta(days=1)).isoformat()
        for row in rows:
            task = row['task']; stem = 'gec00' if task['member'] == 0 else 'gep%02d' % task['member']
            key = 'gefs.%s/00/atmos/pgrb2ap5/%s.t00z.pgrb2a.0p50.f%03d' % (issue.replace('-', ''), stem, task['lead_hours'])
            need(task['study_origin'] == origin and task['weather_issue_date'] == issue
                and task['object_url'] == 'https://noaa-gefs-pds.s3.amazonaws.com/' + key,
                'Individual-member origin/issue/parent differs')
        blocked = p.get('quarantined_tasks', [])
        if blocked:
            need(len(blocked) == 1 and blocked[0]['task'] == old_binding['quarantine_task']
                and blocked[0]['status'] == 'quarantined'
                and blocked[0]['reason'] == 'proven_truncated_archived_parent'
                and blocked[0]['selected_field_values_produced'] is False
                and p['complete'] is False and entry['complete'] is False,
                'Only the original unsupported parent may remain quarantined')
            expected.remove((blocked[0]['task']['member'], blocked[0]['task']['lead_hours']))
            native = read(checked(blocked[0]['native_audit']))
            need(native['status'] == 'quarantined' and native['candidate_fields'] == native['derived_ranges'] == []
                and native['framing']['problem']['reason'] == 'declared_message_exceeds_parent_or_too_short',
                'Original quarantine proof differs')
            quarantined += 1
        else:
            need(entry['complete'] is True, 'Undocumented incomplete origin')
            complete += 1
        need(set(keys) == expected, 'Origin descriptor coverage differs')
        tasks += len(rows)
    need((complete, quarantined, tasks) == (49, 1, 173599), 'Independent origin totals differ')
    for key in ('native_authorized', 'complete_index_release_authorized', 'source_recipe_adopted', 'fitting_authorized'):
        need(value[key] is False, 'Inventory scientific scope promoted')
    need(value['model_fits_started'] == 0, 'Inventory cannot fit models')
    return dict(origins=50, complete_origins=complete, quarantined_origins=quarantined, qualified_tasks=tasks)


def child_authority(authority, plan, ready, phase, keys, prior, pilot=None):
    base = read(checked(plan['old_metadata_authorization']))
    value = {key: base[key] for key in ('plan', 'selector_source', 'resource_auditor', 'resource_manifest',
        'consumer_authorization', 'inventory_root', 'limits')}
    worker = module(plan['sources']['worker'], '_gefs_503_metadata_worker')
    value.update(kind='gefs_503_metadata_child_authority_v1', root_review_approved=True,
        source=plan['sources']['worker'], adapter_source=authority['source'], worker=plan['sources']['worker'], monitor_plan=authority['plan'],
        monitor_authority=authority['_reference'], continuation_terminal=ready['terminal'],
        settled_parent_ledger=ready['numerical']['ledger'], phase=phase, prior_runs=prior,
        task_keys=keys, maximum_new_attempts=2 if phase == 'pilot' else 16,
        maximum_seconds=120 if phase == 'pilot' else 600,
        output_root=str(OLD_META / ('run=503_recovery_' + phase + '_r01')),
        additional_preparation_roots=sorted(set(base['additional_preparation_roots'] + [str(ROOT), str(RECONCILIATION)])),
        review_utc=REVIEW.isoformat(), until_utc=EXPIRY.isoformat(), **worker.FLAGS)
    rows = []
    for row in base['historical_ledger_ancestry']:
        ref = row['identity']
        replacement = next((r for r in (ready['ledger'], ready['numerical']['ledger']) if r['path'] == ref['path']), None)
        rows.append(dict(identity=replacement, prefix=False) if replacement else row)
    value['historical_ledger_ancestry'] = rows
    if pilot is not None:
        value['pilot_assessment'] = pilot
    return value


def check_child(child, authority, plan, ready):
    worker = module(plan['sources']['worker'], '_gefs_503_metadata_worker')
    need(child['kind'] == 'gefs_503_metadata_child_authority_v1' and child['root_review_approved'] is True
        and child['source'] == child['worker'] == plan['sources']['worker'] and child['adapter_source'] == authority['source']
        and child['monitor_plan'] == authority['plan'] and child['monitor_authority'] == authority['_reference'],
        'Fresh child authority/source closure differs')
    need(child['continuation_terminal'] == ready['terminal']
        and child['settled_parent_ledger'] == ready['numerical']['ledger'], 'Child settled lineage differs')
    need(child['limits'] == worker.LIMITS and all(child[key] == value for key, value in worker.FLAGS.items()),
        'Frozen metadata limits/permissions differ')
    phase = child['phase']
    need(phase in ('pilot', 'inventory'), 'Named finite metadata phase required')
    maximum = 1 if phase == 'pilot' else 8
    need(len(child['task_keys']) == len(set(child['task_keys'])) and 0 < len(child['task_keys']) <= maximum,
        'Metadata parent sample exceeded')
    need(child['maximum_new_attempts'] == (2 if phase == 'pilot' else 16)
        and child['maximum_seconds'] == (120 if phase == 'pilot' else 600), 'Child finite limits changed')
    need(child['inventory_root'] == str(OLD_META)
        and child['output_root'] == str(OLD_META / ('run=503_recovery_' + phase + '_r01')), 'Fresh child namespace required')
    need(utc(child['review_utc']) == REVIEW and utc(child['until_utc']) == EXPIRY, 'Child clock cannot renew')
    need(now().timestamp() + child['maximum_seconds'] + 30 < REVIEW.timestamp(), 'Child+closure cannot fit before review')
    p = read(checked(child['plan']))
    need(child['plan'] == plan['metadata_plan'] and p['kind'] == 'rolling_gefs_metadata_inventory_plan'
        and len(p['tasks']) == 960 and p['limits'] == worker.LIMITS, 'Exact existing960-parent calendar required')
    need(set(child['task_keys']) <= {row['task']['source_key'] for row in p['tasks']}, 'Unregistered metadata parent')
    checked(p['packet']); checked(p['selector_source'])
    need(child['selector_source'] == p['selector_source'], 'Frozen selector changed')
    manifest = read(checked(child['resource_manifest']))
    checked(child['consumer_authorization'])
    need(any(pair['frozen'] == child['selector_source'] for pair in manifest['sources']),
        'Selector outside existing frozen source closure')
    for pair in manifest['sources']:
        checked(pair['original']); checked(pair['frozen'])
    if phase == 'inventory':
        assessment = read(checked(child['pilot_assessment']))
        need(assessment == worker.assess_pilot(assessment['receipt'], child), 'Independent pilot replay failed')
        need(len(child['prior_runs']) == 1 and child['prior_runs'][0]['receipt'] == assessment['receipt'],
            'Inventory must retain the exact pilot as spent ancestry')
    else:
        need(child['prior_runs'] == [], 'Only the first fresh pilot is permitted')
    expected = child_authority(authority, plan, ready, phase, child['task_keys'], child['prior_runs'],
        child.get('pilot_assessment'))
    need(child == expected, 'Child fields differ from exact inherited metadata policy')
    worker.validate_ancestry_refs(child['historical_ledger_ancestry'])
    return worker, p


def metadata_child(authority_path, child_path, *, transport=None):
    """Explicit new-lineage adapter, preserving the frozen worker primitives."""
    authority, plan = validate(authority_path)
    need(resources(plan).METADATA_EXECUTION_QUALIFIED is True,
        'Metadata timing qualification is required before any child execution')
    authority['_reference'] = identity(authority_path)
    resource.setrlimit(resource.RLIMIT_AS, (CHILD_RSS, CHILD_RSS))
    ready = terminal_boundary(plan)
    need(ready is not None, 'Terminal dependency is not ready')
    child = read(child_path)
    worker, p = check_child(child, authority, plan, ready)
    manifest = read(checked(child['resource_manifest']))
    consumer = read(checked(child['consumer_authorization']))
    inventory, output = Path(child['inventory_root']), Path(child['output_root'])
    with (inventory / '.owner.lock').open('a') as owner:
        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with worker.parent_ownership(manifest):
            need(not output.exists(), 'Metadata child is single-use; no restart')
            historical = worker.ancestry_counts(child['historical_ledger_ancestry'])
            prior_counts, spend, previous = worker.load_prior(inventory, child)
            historical.update(prior_counts)
            need(spend['attempts'] <= 2 and len(previous) <= 1, 'Shared nine-parent sample has unexpected prior spend')
            profile = dict(runtime=manifest['runtime'], output_root=str(output),
                additional_retention_roots=child['additional_preparation_roots'],
                additional_ancillary_roots=child['additional_preparation_roots'], additional_summary_roots=[],
                maximum_output_bytes=worker.LIMITS['retained_bytes'])
            # Revalidate immutable terminal identities, not the large replay, at every request.
            terminal_refs = [ready['ledger'], ready['inventory'], ready['numerical']['ledger']]
            stamps = {}
            for ref in terminal_refs:
                st = checked(ref).stat()
                stamps[ref['path']] = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
            def guard(incoming=0):
                need(now() < REVIEW, 'Metadata supervisory review reached')
                for ref in terminal_refs:
                    st = Path(ref['path']).stat()
                    need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) == stamps[ref['path']],
                        'Settled terminal evidence changed under owned writer locks')
                with resources(plan).packet_lock():
                    metadata_resource_guard(plan,profile,manifest,consumer,incoming)
                    retained = sum(path.stat().st_size for path in inventory.rglob('*') if path.is_file())
                    need(retained + incoming <= worker.LIMITS['retained_bytes'], 'Existing shared24MiB reservation exhausted')
            guard(512 * 1024)
            output.mkdir(); (output / 'parents').mkdir(); (output / 'indexes').mkdir()
            (output / 'requests.jsonl').touch(exist_ok=False)
            selector = module(child['selector_source'], '_gefs_503_metadata_selector')
            budget = worker.Budget(output, historical, spend, guard, child['maximum_new_attempts'],
                time.monotonic() + child['maximum_seconds'])
            complete, status, error = {}, 'phase_complete', None
            try:
                for row in p['tasks']:
                    item = row['task']; key = item['source_key']
                    if key not in child['task_keys']:
                        continue
                    need(key not in previous, 'A new sample wave cannot repeat the pilot parent')
                    complete[key] = capture_parent(worker, selector, row, output, budget, transport or worker.request_once, guard)
                    worker.progress(output, budget, status='running', completed_this_wave=len(complete),
                        previous_complete_parents=len(previous), source_key=key)
            except worker.ServiceHold as caught:
                status, error = 'service_hold', dict(type=type(caught).__name__, message=str(caught))
            except worker.Boundary as caught:
                status, error = 'checkpoint_limit', dict(type=type(caught).__name__, message=str(caught))
            except Exception as caught:
                status, error = 'fatal', dict(type=type(caught).__name__, message=str(caught))
            worker.progress(output, budget, status=status, completed_this_wave=len(complete),
                previous_complete_parents=len(previous), error=error)
            guard(512 * 1024)
            receipt = dict(kind='rolling_gefs_metadata_inventory_receipt', schema_version=1, status=status,
                error=error, finished_utc=worker.now(), source=child['worker'], plan=child['plan'],
                continuation_adapter=authority['source'], continuation_terminal=ready['terminal'],
                child_authority=identity(child_path), ledger=worker.identity(budget.ledger),
                new_attempts=budget.new, body_bytes=budget.body, header_bytes=budget.header,
                uncertain_body_bytes=budget.uncertain_body, uncertain_header_bytes=budget.uncertain_header,
                cumulative_metadata_attempts=spend['attempts'] + budget.new,
                cumulative_metadata_body_bytes=spend['body_bytes'] + budget.body,
                cumulative_metadata_header_bytes=spend['header_bytes'] + budget.header,
                parent_results=complete, previous_complete_parents=len(previous), registered_parents=960,
                native_download_authorized=False, **worker.FLAGS)
            pending = output / 'receipt.pending.json'
            worker.save(pending, receipt); guard(65536); pending.rename(output / 'receipt.json')
            ref = worker.identity(output / 'receipt.json')
            assessment = None
            if child['phase'] == 'pilot' and status == 'phase_complete':
                assessment = worker.save(output / 'pilot_assessment.json', worker.assess_pilot(ref, child))
            return dict(status=status, receipt=ref, pilot_assessment=assessment,
                completed_this_wave=len(complete), network_attempts=budget.new, **worker.FLAGS)


def metadata_resource_guard(plan,profile,manifest,consumer,incoming=0):
    """Apply the same prospective floor to control and metadata retention.

    The caller holds the inherited packet lock. The resource helper preserves
    every frozen metadata non-free-space condition and existing request cap.
    """
    helper=resources(plan)
    return helper.metadata_guard(profile,manifest,consumer,incoming=incoming)


def capture_parent(worker, selector, row, output, budget, transport, guard):
    """Same HEAD/index/range publication order as the frozen worker."""
    item = row['task']; parent = row['parent']
    parent_retrieval = dict(kind='retained_bound_parent_identity')
    if parent is None:
        result = transport('HEAD', item['url'], budget); parent = result['metadata']
        parent_retrieval = dict(kind='current_HEAD', request_id=budget.request_id, response_headers=result['response_headers'])
    index = row['index_payload']; index_retrieval = dict(kind='retained_bound_index_payload')
    if index is None:
        result = transport('GET', item['url'] + '.idx', budget); raw = result.pop('body')
        path = output / 'indexes' / (hashlib.sha256(item['url'].encode()).hexdigest() + '.idx')
        index_retrieval = dict(kind='current_index_GET', request_id=budget.request_id,
            metadata=result['metadata'], response_headers=result['response_headers'])
        guard(len(raw) + 512 * 1024); path.write_bytes(raw); index = worker.identity(path)
    else:
        raw = worker.checked(index).read_bytes()
    ranges = worker.validate_ranges(selector, item, raw, parent); guard(512 * 1024)
    selected = sum(r['end'] - r['start'] + 1 for r in ranges)
    need(row['native_cache_bytes'] <= selected, 'Native cache cost exceeds selected ranges')
    value = dict(kind='rolling_gefs_parent_metadata_inventory', source_key=item['source_key'], task=item,
        parent=parent, index_payload=index, parent_retrieval=parent_retrieval, index_retrieval=index_retrieval,
        request_ledger_path=str(budget.ledger), ranges=ranges, selected_native_bytes=selected,
        native_cache_bytes=row['native_cache_bytes'],
        source_edition_basis='Current-or-retained-object-identity;historical-edition-eligibility-unqualified', **worker.FLAGS)
    return worker.save(output / 'parents' / (hashlib.sha256(item['source_key'].encode()).hexdigest() + '.json'), value)


def audit_metadata_receipt(ref, child, plan):
    observer = module(plan['sources']['observer'], '_gefs_503_monitor_independent_observer')
    receipt = read(checked(ref))
    totals, keys, responses = observer.metadata_ledger(checked(receipt['ledger']))
    expected = dict(attempts=receipt['new_attempts'], body=receipt['body_bytes'], header=receipt['header_bytes'],
        uncertain_body=receipt['uncertain_body_bytes'], uncertain_header=receipt['uncertain_header_bytes'])
    need({key: totals[key] for key in expected} == expected and totals['attempts'] <= child['maximum_new_attempts'],
        'Independent metadata ledger/receipt accounting differs')
    need(totals['uncertain_body'] == totals['uncertain_header'] == 0, 'Uncertain metadata sample requires review')
    need(receipt['source'] == child['worker'] and receipt['continuation_adapter'] == child['adapter_source']
        and receipt['plan'] == child['plan'] and receipt['continuation_terminal'] == child['continuation_terminal'],
        'Metadata receipt lineage differs')
    need(set(receipt['parent_results']) <= set(child['task_keys']), 'Unregistered completed sample parent')
    need('last_request_utc' not in totals or utc(totals['last_request_utc']) < REVIEW,
        'Sample request passed original review bound')
    need(all(response['status'] == 200 for response in responses.values()), 'Metadata response was not successful')
    return dict(receipt=ref, counters=expected, keys=keys, parents_completed=len(receipt['parent_results']))


def invoke(authority_path, child_path, log, seconds):
    """Supervise only our fresh child; no operation targets an existing process."""
    command = [sys.executable, '-B', str(Path(__file__).resolve()), '--authority', str(authority_path),
        '--metadata-child', str(child_path)]
    with Path(log).open('xb') as out:
        child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        started = process(child.pid)
        deadline, captured, peak = time.monotonic() + seconds, 0, 0
        selector = selectors.DefaultSelector(); selector.register(child.stdout, selectors.EVENT_READ)
        try:
            while selector.get_map() or child.poll() is None:
                need(time.monotonic() < deadline and now() < REVIEW, 'Fresh metadata child finite deadline reached')
                for key, _ in selector.select(timeout=.2):
                    block = os.read(key.fileobj.fileno(), 4096)
                    if not block:
                        selector.unregister(key.fileobj); continue
                    need(captured + len(block) <= 8192, 'Bounded metadata child log exhausted')
                    out.write(block); out.flush(); captured += len(block)
                try:
                    for line in (Path('/proc') / str(child.pid) / 'status').read_text().splitlines():
                        if line.startswith(('VmRSS:', 'VmHWM:')):
                            peak = max(peak, int(line.split()[1]))
                    need(peak * 1024 <= CHILD_RSS, 'Metadata child sampled RSS exceeded512MiB')
                except FileNotFoundError:
                    pass
            return dict(returncode=child.returncode, process=started, peak_rss_sampled_kib=peak,
                lifetime_maximum_guaranteed=False)
        finally:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL); child.wait(timeout=5)
            selector.close(); child.stdout.close()


def run_sample(authority_path, authority, plan, ready):
    save(plan, MONITOR / 'independent_terminal.json', dict(kind='gefs_503_independent_terminal_handoff_v1',
        status='PASS', ready=ready, **FLAGS))
    qualified=resources(plan).METADATA_EXECUTION_QUALIFIED
    need(type(qualified) is bool,'Source-bound metadata timing qualification must be Boolean')
    if not qualified:
        return dict(status='HOLD_METADATA_TIMING_QUALIFICATION',
            reason='Metadata execution requires bounded offline timing qualification before a new source-bound release',
            independent_terminal=str(MONITOR/'independent_terminal.json'),
            metadata_maximum_parents=9,metadata_maximum_attempts=18,
            parents_completed=0,new_attempts=0,registered_parents=960,
            full_historical_metadata_complete=False,
            next_action='Qualify metadata control timing offline; no metadata child or HTTP started',**FLAGS)
    need(now().timestamp() + 150 < REVIEW.timestamp(), 'Pilot+closure cannot fit before review')
    need(not list(OLD_META.glob('run=*')), 'Old metadata acquisition is not zero; no new alias')
    base = read(checked(plan['old_metadata_authorization']))
    keys = base['pilot_task_keys']; need(len(keys) == 1, 'Existing one-parent pilot required')
    pilot = child_authority(authority, plan, ready, 'pilot', keys, [])
    path = MONITOR / 'pilot.authority.json'; save(plan, path, pilot)
    result = invoke(authority_path, path, MONITOR / 'pilot.log', 145)
    need(result['returncode'] == 0, 'Pilot child failed; no second wave')
    worker = module(plan['sources']['worker'], '_gefs_503_metadata_worker')
    receipt_path = Path(pilot['output_root']) / 'receipt.json'
    receipt = read(receipt_path)
    assessment = worker.assess_pilot(identity(receipt_path), pilot)
    assessment_ref = identity(Path(pilot['output_root']) / 'pilot_assessment.json')
    need(read(checked(assessment_ref)) == assessment and len(receipt['parent_results']) == 1,
        'Pilot independent receipt/range/ledger replay failed')
    pilot_audit = audit_metadata_receipt(identity(receipt_path), pilot, plan)
    result = dict(status='PILOT_PASS_REMAINDER_HELD', pilot_process=result, pilot_receipt=identity(receipt_path),
        pilot_assessment=assessment_ref, pilot_independent_audit=pilot_audit,
        parents_completed=1, new_attempts=receipt['new_attempts'])
    tasks = read(checked(plan['metadata_plan']))['tasks']
    next_keys = [t['task']['source_key'] for t in tasks if t['task']['source_key'] not in keys][:8]
    if now().timestamp() + 630 < REVIEW.timestamp():
        ready2 = terminal_boundary(plan)
        need(ready2 == ready, 'Terminal lineage changed after pilot')
        wave = child_authority(authority, plan, ready, 'inventory', next_keys,
            [dict(receipt=identity(receipt_path), ledger=receipt['ledger'])], assessment_ref)
        path = MONITOR / 'inventory.authority.json'; save(plan, path, wave)
        outcome = invoke(authority_path, path, MONITOR / 'inventory.log', 625)
        final_path = Path(wave['output_root']) / 'receipt.json'
        need(final_path.exists(), 'Inventory child did not publish a closed receipt')
        final = read(final_path)
        final_audit = audit_metadata_receipt(identity(final_path), wave, plan)
        worker.load_prior(OLD_META, dict(prior_runs=[dict(receipt=identity(receipt_path), ledger=receipt['ledger']),
            dict(receipt=identity(final_path), ledger=final['ledger'])], plan=wave['plan']))
        result.update(status='BOUNDED_METADATA_SAMPLE_FINISHED' if outcome['returncode'] == 0
            and final['status'] == 'phase_complete' and final['error'] is None else 'HOLD_INVENTORY_CHILD',
            inventory_process=outcome, inventory_receipt=identity(final_path),
            inventory_independent_audit=final_audit,
            parents_completed=1 + len(final['parent_results']), new_attempts=receipt['new_attempts'] + final['new_attempts'])
    need(result['parents_completed'] <= 9 and result['new_attempts'] <= 18, 'Shared metadata sample ceiling exceeded')
    return dict(**result, registered_parents=960, full_historical_metadata_complete=False,
        next_action='Price remaining metadata; no native acquisition or source adoption authorized', **FLAGS)


def close_hold(plan, authority_path, reason):
    # Consume only our own preallocated closeout space, even after expiry/refusal.
    with resources(plan).packet_lock():
        reserve = MONITOR / 'cleanup.reserve'
        need(reserve.is_file() and reserve.stat().st_size == RESERVE, 'Preallocated closeout reserve unavailable')
        with reserve.open('wb') as stream:
            stream.truncate(0)
        value = dict(kind='gefs_503_monitor_receipt_v1', status='HOLD_INDEPENDENT_REVIEW',
            reason=str(reason)[:1500], finished_utc=now().isoformat(), authority=identity(authority_path),
            cleanup_from_preallocated_reserve=True, **FLAGS)
        raw = (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()
        need(len(raw) <= RESERVE, 'Closeout reservation exceeded')
        with (MONITOR / 'receipt.json').open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        return identity(MONITOR / 'receipt.json')


def execute(authority_path):
    authority, plan = validate(authority_path)
    authority['_reference'] = identity(authority_path)
    deployment = read(MONITOR / 'deployment.json')
    need(deployment['authority'] == authority['_reference'], 'Monitor deployment authority changed')
    resource.setrlimit(resource.RLIMIT_AS, (CHILD_RSS, CHILD_RSS))
    with (MONITOR / '.owner.lock').open('a') as owner:
        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        need(not (MONITOR / 'started.json').exists(), 'Monitor is single use; no automatic restart')
        save(plan, MONITOR / 'started.json', dict(kind='gefs_503_monitor_started_v1',
            process=process(os.getpid()), authority=authority['_reference'], started_utc=now().isoformat(), **FLAGS))
        try:
            while now() < REVIEW:
                resources(plan).guard(incoming=16384, packet='monitor')
                checked(authority['plan'])
                for ref in plan['sources'].values(): checked(ref)
                continuation = module(plan['sources']['continuation'], '_gefs_503_monitor_continuation')
                status_path = ROOT / 'control/controller_status.json'
                observed = read(status_path) if status_path.exists() else dict(status='NOT_LAUNCHED')
                progress_path = ROOT / 'control/progress.json'
                progress = read(progress_path) if progress_path.exists() else None
                observed_processes = {}
                for key in ('controller', 'child'):
                    if observed.get(key + '_pid') is not None:
                        record = process(observed[key + '_pid'])
                        if record['exists']:
                            need(record['start_ticks'] == observed[key + '_start_ticks'], 'Collector PID identity changed')
                        observed_processes[key] = record
                updated = next((progress[key] for key in ('updated_at_utc', 'updated_utc')
                    if progress is not None and key in progress), None)
                age = max(0, (now() - utc(updated)).total_seconds()) if updated else None
                status = dict(kind='gefs_503_monitor_status_v1', observed_utc=now().isoformat(),
                    monitor_process=process(os.getpid()), collector=observed, collector_progress=progress,
                    collector_processes=observed_processes,
                    progress_age_seconds=age,
                    health='STALE_PROGRESS_REVIEW_REQUIRED' if age is not None and age > 660 else 'OBSERVING',
                    review_utc=plan['review_utc'], until_utc=plan['until_utc'], **FLAGS)
                save(plan, MONITOR / 'status.json', status, replace=True)
                handoff = continuation.terminal_handoff(root=ROOT)
                if handoff is not None:
                    ready = terminal_boundary(plan)
                    outcome = run_sample(authority_path, authority, plan, ready)
                    return save(plan, MONITOR / 'receipt.json', dict(kind='gefs_503_monitor_receipt_v1',
                        finished_utc=now().isoformat(), authority=authority['_reference'], **outcome))
                need(not (observed.get('status') == 'running' and observed_processes
                    and all(not value['alive'] for value in observed_processes.values())),
                    'Continuation stopped without a terminal receipt; no restart')
                time.sleep(min(plan['poll_seconds'], max(.01, (REVIEW - now()).total_seconds())))
            return close_hold(plan, authority_path, 'Original08:00PST supervisory review bound; no automatic restart')
        except Exception as error:
            return close_hold(plan, authority_path, type(error).__name__ + ': ' + str(error))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authority', type=Path)
    parser.add_argument('--continuation-source', type=Path)
    parser.add_argument('--resource-source', type=Path)
    parser.add_argument('--deploy', action='store_true')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--metadata-child', type=Path)
    args = parser.parse_args(argv)
    if args.metadata_child:
        result = metadata_child(args.authority, args.metadata_child)
    elif args.deploy:
        result = deploy(args.authority)
    elif args.execute:
        result = execute(args.authority)
    else:
        result = build_plan(args.continuation_source, args.resource_source)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 2 if result.get('status') in ('fatal', 'service_hold', 'checkpoint_limit') else 0


if __name__ == '__main__':
    raise SystemExit(main())
