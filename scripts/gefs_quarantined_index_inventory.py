#!/usr/bin/env python3
"""Index-only finite continuation with one proven truncated-object quarantine.

No native/replay phase and no complete index release can be produced here.
The original collector, source configuration and qualified transport are reused.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
CAMPAIGN = BASE/'gefs_remaining_origins_20261208_r01'
OLD_RUNTIME = BASE/'gefs_recovery_20261208_r01'
DIAGNOSTIC = BASE/'gefs_parent_recovery_20261209_r01'
RUNTIME = BASE/'gefs_partial_index_inventory_20261209_r01'
KEY = 'gefs.20211004/00/atmos/pgrb2ap5/gep15.t00z.pgrb2a.0p50.f588'
URL = 'https://noaa-gefs-pds.s3.amazonaws.com/'+KEY
QUARANTINE = {'study_origin': '2021-10-05', 'weather_issue_date': '2021-10-04',
              'member': 15, 'lead_hours': 588, 'object_url': URL}
BOUND_ERROR = 'Native range outside parent/field cap'
DIAGNOSTIC_RETAINED = 32*1024**2
RUNTIME_RETAINED = 64*1024**2
QUALIFICATION = 'window64'

r = None
ORIGINAL_VERIFY = ORIGINAL_INACTIVE = ORIGINAL_READ = None


def install_runner(path=None):
    """Lazy runtime dependency; unit fixtures can use the repository runner.

    Production verification below unconditionally requires the retained frozen
    runner. Importing this module or printing its plan needs no runtime files.
    """
    global r, ORIGINAL_VERIFY, ORIGINAL_INACTIVE, ORIGINAL_READ
    path = OLD_RUNTIME/'sources/qualify_gefs_transport_recovery.py' if path is None else Path(path)
    spec = importlib.util.spec_from_file_location('original_qualified_gefs_runner', path)
    r = importlib.util.module_from_spec(spec); spec.loader.exec_module(r)
    ORIGINAL_VERIFY, ORIGINAL_INACTIVE, ORIGINAL_READ = r.verify_binding, r.previous_inactive, r.read
    return r


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return ORIGINAL_READ(path)


def bytes_under(root):
    return sum(p.stat().st_size for p in Path(root).rglob('*') if p.is_file())


def runtime_guard(root, extra=0):
    require(bytes_under(root)+extra <= RUNTIME_RETAINED, '64 MiB partial-inventory runtime allowance exhausted')
    require(bytes_under(DIAGNOSTIC) <= DIAGNOSTIC_RETAINED, '32 MiB diagnostic allowance exhausted')
    require(shutil.disk_usage(root).free >= 30*1024**3+extra+1024**2, '30 GiB reserve required')


def write(root, path, value, *, immutable=True):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
    runtime_guard(root, len(raw))
    r.atomic(path, value, immutable=immutable)


def protected(record, ledger_prefix):
    if record['path'] == ledger_prefix['path']:
        require(r.identity(record['path'], length=record['bytes']) == record, 'Original ledger prefix changed')
    else:
        r.checked(record)


def diagnostic_totals(records):
    require(len(records) == 3, 'All three closed diagnostic receipts required exactly once')
    seen, ledgers, totals = set(), set(), {'attempts': 0, 'charged': 0, 'observed': 0, 'uncertain': 0}
    kinds = {'gefs_exact_parent_head_diagnostic', 'gefs_one_parent_acquisition_receipt',
             'gefs_exact_google_mirror_metadata_receipt'}
    found = set()
    for binding in records:
        path = r.checked(binding); value = read(path)
        require(str(path) not in seen and value['kind'] in kinds, 'Duplicate or unsupported diagnostic receipt')
        require(value['kind'] not in found, 'Diagnostic kind counted twice')
        seen.add(str(path)); found.add(value['kind'])
        require(value['protected_unchanged'] is True and value['status'] in ('complete', 'failed'),
                'Diagnostic must be closed and preserve its bound evidence')
        ledger = r.checked(value['ledger']); require(str(ledger) not in ledgers, 'Diagnostic ledger counted twice')
        ledgers.add(str(ledger))
        events = [json.loads(line) for line in ledger.read_text().splitlines()]
        starts = [x for x in events if x['event'] == 'request_started']
        settles = [x for x in events if x['event'] == 'request_settled']
        require(len(starts) == len(settles) == value['wire_attempts'], 'Unsettled diagnostic attempt')
        for field, key in (('charged', 'body_bytes_charged'), ('observed', 'body_bytes_observed'),
                           ('uncertain', 'uncertain_body_bytes')):
            measured = sum(x.get(key, 0) for x in settles)
            require(measured == value.get(key, 0), 'Diagnostic receipt/ledger body charge differs')
            require(type(measured) is int and measured >= 0, 'Invalid diagnostic counter')
            totals[field] += measured
        totals['attempts'] += len(starts)
        require(totals['charged'] == totals['observed']+totals['uncertain'], 'Diagnostic charge decomposition differs')
    require(found == kinds, 'Original and mirror diagnostics must all be included exactly once')
    return totals


def previous_inactive():
    ORIGINAL_INACTIVE()
    status = read(OLD_RUNTIME/'controller_final_receipt.json')
    require(status['status'] == 'failed', 'Expected original stopped controller')
    for key in ('controller_pid', 'child_pid'):
        require(not r.alive(status[key]), 'Original recovery remains active')
    require(not (CAMPAIGN/'service_stop.json').exists(), 'Original provider service stop remains binding')


def prepare(root, diagnostic_paths):
    root.mkdir(parents=True, exist_ok=True); runtime_guard(root)
    require(not (root/'source_binding.json').exists(), 'Partial inventory already prepared')
    previous_inactive(); original = ORIGINAL_VERIFY(OLD_RUNTIME)
    r.qualification_prerequisites(OLD_RUNTIME, None)
    source = root/'sources'; source.mkdir(exist_ok=True)
    entry = source/Path(__file__).name
    with entry.open('xb') as stream:
        stream.write(Path(__file__).read_bytes()); stream.flush(); os.fsync(stream.fileno())
    diagnostic_records = [r.identity(p) for p in diagnostic_paths]
    totals = diagnostic_totals(diagnostic_records)
    oldphase = read(OLD_RUNTIME/'controller_indices.receipt.json')
    prefix = oldphase['ledger_after']; require(r.identity(CAMPAIGN/'requests.jsonl') == prefix,
        'Preparation requires the exact stopped original ledger')
    proof_paths = [DIAGNOSTIC/'native_audit.json', DIAGNOSTIC/'native_acquisition_receipt.json',
                   DIAGNOSTIC/'parent_response.grib', DIAGNOSTIC/'native_replay_receipt.json',
                   OLD_RUNTIME/'controller_final_receipt.json', OLD_RUNTIME/'controller_indices.receipt.json']
    proof = [r.identity(p) for p in proof_paths]
    oldcfg = original['original_collector']['configuration']
    cfg = read(r.checked(oldcfg))
    plans = [r.identity(p) for p in sorted(CAMPAIGN.glob('origin=*/index_plan.json'))]
    require(len(plans) == 16, 'Expected 16 preserved complete origin plans')
    item = next(x for x in cfg['origins'] if x['study_origin'] == '2021-10-05')
    cachekey = __import__('hashlib').sha256(json.dumps([URL+'.idx', None, None]).encode()).hexdigest()
    cache = CAMPAIGN/'origin=2021-10-05/responses'/(cachekey+'.json')
    value = {'kind': 'gefs_quarantined_index_inventory_binding', 'created_utc': now(),
        'campaign': str(CAMPAIGN), 'runtime': str(root), 'source': r.identity(entry),
        'original_transport_binding': r.identity(OLD_RUNTIME/'source_binding.json'),
        'qualified_stages': [r.identity(OLD_RUNTIME/(s+'.receipt.json')) for s in r.STAGES],
        'original_source': original['original_collector'], 'ledger_prefix': prefix,
        'diagnostic_receipts': diagnostic_records, 'diagnostic_totals': totals,
        'diagnostic_retention_bound': DIAGNOSTIC_RETAINED, 'runtime_retention_bound': RUNTIME_RETAINED,
        'proof': proof, 'preserved_origin_plans': plans, 'quarantine_task': QUARANTINE,
        'quarantine_inventory': item['inventory'], 'quarantine_index_cache': r.identity(cache),
        'permissions': {'indices': True, 'native': False, 'replay': False,
            'complete_index_release': False, 'source_adoption': False, 'model_fitting': False},
        'maximum_new_requests_for_qualification': 64, 'automatic_process_restarts': 0,
        'limits_unchanged': cfg['resource_limits']}
    write(root, root/'source_binding.json', value)
    return value


def verify_binding(root, *, executed=False):
    require(Path(r.__file__).resolve() == OLD_RUNTIME/'sources/qualify_gefs_transport_recovery.py',
            'Production requires the actual retained frozen original runner')
    value = read(root/'source_binding.json')
    require(value['kind'] == 'gefs_quarantined_index_inventory_binding'
        and value['campaign'] == str(CAMPAIGN) and value['runtime'] == str(root)
        and value['quarantine_task'] == QUARANTINE
        and value['permissions'] == {'indices': True, 'native': False, 'replay': False,
            'complete_index_release': False, 'source_adoption': False, 'model_fitting': False},
        'Partial inventory scope changed')
    r.checked(value['source'])
    if executed:
        require(Path(__file__).resolve() == Path(value['source']['path']), 'Run the new separately frozen index wrapper')
    r.checked(value['original_transport_binding'])
    require(ORIGINAL_VERIFY(OLD_RUNTIME)['original_collector'] == value['original_source'], 'Original sources changed')
    for record in value['proof']+value['preserved_origin_plans']+value['qualified_stages']:
        r.checked(record)
    protected(value['ledger_prefix'], value['ledger_prefix'])
    r.checked(value['quarantine_inventory']); r.checked(value['quarantine_index_cache'])
    require(diagnostic_totals(value['diagnostic_receipts']) == value['diagnostic_totals'], 'External accounting changed')
    audit = read(DIAGNOSTIC/'native_audit.json')
    require(audit['status'] == 'quarantined' and audit['derived_ranges'] == []
        and audit['candidate_fields'] == [] and audit['framing']['problem']['reason'] ==
        'declared_message_exceeds_parent_or_too_short', 'Exact proven truncation evidence required')
    quarantine_cache_ready(value)
    native = read(DIAGNOSTIC/'native_acquisition_receipt.json')
    require(audit['parent_response'] == native['parent_response'], 'Native audit/acquisition parent identities differ')
    r.checked(audit['parent_response'])
    require(not (CAMPAIGN/'index_release.json').exists(), 'A complete index release is not permitted by this wrapper')
    runtime_guard(root)
    return value


def quarantine_cache_ready(binding):
    cache = read(r.checked(binding['quarantine_index_cache']))
    audit = read(DIAGNOSTIC/'native_audit.json')
    require(cache['payload'] == audit['original_public_index'], 'Quarantine cache refers to another index payload')
    r.checked(audit['original_public_index'])
    return cache


def seed_external(budget, totals):
    require(not getattr(budget, '_external_diagnostics_seeded', False), 'External diagnostics already seeded')
    for target, key in (('request_attempts', 'attempts'), ('bytes', 'charged'),
                        ('observed_bytes', 'observed'), ('uncertain_bytes', 'uncertain')):
        setattr(budget, target, getattr(budget, target)+totals[key])
    budget._external_diagnostics_seeded = True
    require(budget.bytes <= budget.maximum and budget.request_attempts <= budget.limits['maximum_total_attempts'],
            'Combined original/diagnostic lifetime cap exceeded before wire')
    return budget


def qualified_quarantine(module, task, raw, inv, binding):
    require(task == binding['quarantine_task'] == QUARANTINE, 'Only the exact bound task may be quarantined')
    audit = read(DIAGNOSTIC/'native_audit.json')
    require(module.legacy.sha256_bytes(raw) == audit['original_public_index']['sha256'],
            'Quarantined task index bytes changed')
    try:
        module.index_record(task, raw, inv)
    except ValueError as error:
        require(str(error) == BOUND_ERROR, 'Quarantined task no longer has the exact known bounds failure')
    else:
        raise ValueError('Formerly blocked task now validates; a new decision is required')
    ranges = module.legacy.select_ranges(module.legacy.parse_idx(raw.decode()), 588)
    parent = inv['objects'][KEY]
    require(parent['size'] == 10076160 and len(ranges) == 2
        and all(0 < x['end']-x['start']+1 <= module.daily.MESSAGE_LIMIT for x in ranges)
        and all(x['start'] >= parent['size'] for x in ranges), 'Known parent-bound discrepancy changed')
    return {'task': task, 'status': 'quarantined', 'reason': 'proven_truncated_archived_parent',
            'native_audit': r.identity(DIAGNOSTIC/'native_audit.json'),
            'index_sha256': module.legacy.sha256_bytes(raw), 'parent': parent,
            'selected_field_values_produced': False}


def progress(root, counts, budget, started, current=None, *, error=None, status='running'):
    value = {'kind': 'gefs_partial_index_inventory_progress', 'phase': 'indices', 'status': status,
        **counts, 'total_tasks': 173600, 'current_origin': current,
        'elapsed_seconds': (datetime.now(timezone.utc)-started).total_seconds(),
        'source_body_bytes_charged': budget.bytes, 'observed_bytes': budget.observed_bytes,
        'uncertain_bytes': budget.uncertain_bytes, 'index_bytes_charged': budget.index_bytes,
        'attempts': budget.request_attempts, 'updated_at_utc': now(),
        'native_authorized': False, 'complete_index_release_authorized': False,
        'source_recipe_adopted': False, 'model_fits_started': 0}
    if error:
        value.update(error_type=type(error).__name__, error=str(error))
    write(root, root/'progress.json', value, immutable=False)
    print(json.dumps(value), flush=True)


def inventory(module, cfg, root, budget, binding):
    counts = {'visited_tasks': 0, 'qualified_tasks': 0, 'quarantined_tasks': 0, 'complete_origins': 0,
              'reused_bound_complete_origins': 0}
    started = datetime.now(timezone.utc); summaries, current_task, context = [], None, None
    preserved = {p['path']: p for p in binding['preserved_origin_plans']}
    try:
        for item in cfg['origins']:
            origin = item['study_origin']; inv = cfg['_inventories'][origin]
            directory = module.directories(CAMPAIGN, origin); rows, blocked = [], []
            old_plan = directory/'index_plan.json'
            if str(old_plan) in preserved:
                r.checked(preserved[str(old_plan)]); existing = read(old_plan)
                expected = module.old.pilot_tasks(origin)
                require(existing['kind'] == 'gefs_origin_frozen_index_plan'
                    and existing['study_origin'] == origin and existing['inventory'] == item['inventory']
                    and len(expected) == len(existing['tasks']) == 3472
                    and [x['task'] for x in existing['tasks']] == expected,
                    'Bound complete origin plan no longer matches its immutable source inventory')
                counts['visited_tasks'] += len(expected); counts['qualified_tasks'] += len(expected)
                counts['complete_origins'] += 1; counts['reused_bound_complete_origins'] += 1
                summaries.append({'study_origin': origin, 'plan': preserved[str(old_plan)], 'complete': True,
                                  'qualified_tasks': len(expected), 'quarantined_tasks': 0,
                                  'bound_existing_plan_reused': True, 'native_coverage_claimed': False})
                progress(root, counts, budget, started, origin)
                continue
            for task in module.old.pilot_tasks(origin):
                current_task = task
                key = task['object_url'].removeprefix(module.legacy.HTTP_ROOT+'/')
                if task == QUARANTINE:
                    quarantine_cache_ready(binding)
                raw, _ = module.payload(task['object_url']+'.idx', budget, directory, inv['objects'][key+'.idx'])
                if task == QUARANTINE:
                    blocked.append(qualified_quarantine(module, task, raw, inv, binding))
                    counts['quarantined_tasks'] += 1
                else:
                    try:
                        rows.append(module.index_record(task, raw, inv))
                    except ValueError as original_error:
                        context = {'task': task, 'parent': inv['objects'][key], 'original_error': str(original_error),
                                   'field_cap': module.daily.MESSAGE_LIMIT, 'auto_quarantined': False}
                        try:
                            ranges = module.legacy.select_ranges(module.legacy.parse_idx(raw.decode()), task['lead_hours'])
                            context['selected_ranges'] = ranges
                            context['range_failures'] = [{'short_name': x['short_name'],
                                'inside_parent': 0 <= x['start'] <= x['end'] < inv['objects'][key]['size'],
                                'inside_field_cap': 0 < x['end']-x['start']+1 <= module.daily.MESSAGE_LIMIT}
                                for x in ranges]
                        except ValueError as error:
                            context['range_explanation_error'] = str(error)
                        raise
                    counts['qualified_tasks'] += 1
                counts['visited_tasks'] += 1
                if counts['visited_tasks'] % 128 == 0:
                    progress(root, counts, budget, started, origin)
            total = sum(x['selected_native_bytes'] for x in rows)
            if blocked:
                require(len(blocked) == 1 and origin == QUARANTINE['study_origin'], 'Unregistered partial origin')
                output = root/('origin='+origin+'.index_plan.partial.json')
                write(root, output, {'kind': 'gefs_origin_partial_index_plan', 'study_origin': origin,
                    'inventory': item['inventory'], 'tasks': rows, 'quarantined_tasks': blocked,
                    'complete': False, 'selected_native_bytes_for_qualified_tasks': total,
                    'native_authorized': False, 'source_recipe_adopted': False})
            else:
                output = directory/'index_plan.json'
                budget.storage.json(output, {'kind': 'gefs_origin_frozen_index_plan', 'study_origin': origin,
                    'inventory': item['inventory'], 'tasks': rows, 'selected_native_bytes': total})
                counts['complete_origins'] += 1
            summaries.append({'study_origin': origin, 'plan': r.identity(output), 'complete': not blocked,
                              'qualified_tasks': len(rows), 'quarantined_tasks': len(blocked)})
    except BaseException as error:
        progress(root, counts, budget, started, None if current_task is None else current_task['study_origin'],
                 error=error, status='stopped')
        if context:
            write(root, root/'structural_stop.json', context)
        raise
    require(counts == {'visited_tasks': 173600, 'qualified_tasks': 173599,
        'quarantined_tasks': 1, 'complete_origins': 49, 'reused_bound_complete_origins': 16},
        'Partial inventory counts differ from exact scope')
    result = {'kind': 'gefs_index_inventory_with_quarantine', 'status': 'inventory_complete_with_quarantine',
        **counts, 'origins': summaries, 'source_eligibility': 'UNKNOWN',
        'native_authorized': False, 'complete_index_release_authorized': False,
        'source_recipe_adopted': False, 'model_fits_started': 0}
    write(root, root/'partial_index_inventory.json', result)
    progress(root, counts, budget, started, status='inventory_complete_with_quarantine')
    return result


def qualification_prerequisites(root, stage=None):
    require(stage is None, 'No legacy transport stages are rerun')
    proof = read(root/(QUALIFICATION+'.receipt.json'))
    require(proof['qualified'] is True and proof['new_network_attempts'] == 64
        and proof['source_binding'] == r.identity(root/'source_binding.json'), 'Bound 64-request qualification required')


def execute_phase(root, *, qualification=False, controller_child=False):
    require(qualification != controller_child, 'Choose the 64-request window or controller child')
    binding = verify_binding(root, executed=True); previous_inactive()
    verify_wire_authorization(root, 'qualification' if qualification else 'controller')
    if controller_child:
        qualification_prerequisites(root); r.controller_child_authorized(root)
    maximum = 64 if qualification else None
    receipt_path = root/((QUALIFICATION if qualification else 'controller_indices')+'.receipt.json')
    require(not receipt_path.exists(), 'This invocation has already ended; no automatic restart')
    module, core = r.load_collector(OLD_RUNTIME)
    cfg = module.load_config(CAMPAIGN/'sources'/r.CONFIGURATION)
    require(cfg['resource_limits'] == binding['limits_unchanged'], 'Original limits changed')
    error, result, fresh = None, None, None
    with ExitStack() as stack:
        if not controller_child:
            stack.enter_context(r.exclusive(r.PREVIOUS_CONTROL/'.controller.lock'))
        stack.enter_context(r.exclusive(CAMPAIGN/'.campaign.lock'))
        previous_inactive(); require(not receipt_path.exists(), 'Receipt appeared during lock acquisition')
        before = r.ledger_identity()
        storage = module.Storage(CAMPAIGN, cfg['resource_limits'])
        storage.bytes += DIAGNOSTIC_RETAINED+RUNTIME_RETAINED; storage.guard()
        budget = module.Budget(CAMPAIGN, cfg['resource_limits'], storage, 'indices', maximum)
        seed_external(budget, binding['diagnostic_totals']); before_counts = r.counters(budget)
        try:
            fresh = core.FreshOpener(factory=module.pooled.PooledOpener)
            recovery = core.RecoveryPayload(original=module.payload, opener=fresh, retry_enabled=True)
            old_opener, old_payload = module.metadata.open_metadata, module.payload
            try:
                module.metadata.open_metadata, module.payload = fresh, recovery
                result = inventory(module, cfg, root, budget, binding)
            finally:
                module.metadata.open_metadata, module.payload = old_opener, old_payload
                fresh.close()
        except BaseException as caught:
            error = caught
        delta = r.delta_summary(r.ledger_delta(before))
        require(delta['new_attempts'] == budget.new_requests, 'Actual new requests differ from original ledger delta')
        state = r.classify_completion(error, maximum, budget.new_requests, delta)
        require(not budget.pending and not budget.reservations, 'Unsettled original request reservation')
        verify_binding(root, executed=True)
        receipt = {'kind': 'gefs_quarantined_index_invocation_receipt', 'status': state,
            'qualified': state != 'TERMINAL_FAILURE', 'finished_utc': now(),
            'source_binding': r.identity(root/'source_binding.json'), 'maximum_new_requests': maximum,
            'ledger_before': before, 'ledger_after': r.ledger_identity(), 'ledger_attempt_summary': delta,
            'lifetime_counters_before': before_counts, 'lifetime_counters_after': r.counters(budget),
            'new_network_attempts': budget.new_requests, 'diagnostic_totals_added_once': binding['diagnostic_totals'],
            'error_type': None if error is None else type(error).__name__,
            'error': None if error is None else str(error), 'result_kind': None if result is None else result['kind'],
            'native_authorized': False, 'source_recipe_adopted': False, 'model_fits_started': 0}
        write(root, receipt_path, receipt)
    print(json.dumps({'receipt': str(receipt_path), 'status': state, 'new_network_attempts': budget.new_requests}), flush=True)
    return 0 if receipt['qualified'] else 2


@contextmanager
def index_only_controller_scope(root):
    names = ('PHASES', 'child_command', 'verify_binding', 'qualification_prerequisites', 'previous_inactive', 'read', 'atomic')
    before = {key: getattr(r, key) for key in names}
    def controller_read(path):
        if Path(path) == CAMPAIGN/'progress.json':
            return read(root/'progress.json') if (root/'progress.json').exists() else {'status': 'not_started'}
        return read(path)
    def controller_atomic(path, value, *, immutable=False):
        if Path(path) in (root/'controller_status.json', root/'controller_final_receipt.json'):
            value = {**value, 'kind': 'gefs_partial_index_controller', 'native_authorized': False,
                     'complete_index_release_authorized': False, 'source_eligibility': 'UNKNOWN'}
            if value['status'] == 'complete':
                value['status'] = 'inventory_complete_with_quarantine'
        return before['atomic'](path, value, immutable=immutable)
    try:
        r.PHASES = ('indices',)
        r.child_command = lambda runtime, phase: child_command(root, phase)
        r.verify_binding = verify_binding; r.qualification_prerequisites = qualification_prerequisites
        r.previous_inactive = previous_inactive; r.read = controller_read; r.atomic = controller_atomic
        yield
    finally:
        for key, value in before.items():
            setattr(r, key, value)


def child_command(root, phase):
    require(phase == 'indices', 'Native and replay phases are unconditionally forbidden')
    return [sys.executable, '-B', str(root/'sources'/Path(__file__).name), '--runtime', str(root),
            '--execute', '--controller-child']


def verify_wire_authorization(root, mode):
    require(mode in ('qualification', 'controller'), 'Unknown index-only execution mode')
    value = read(root/(mode+'_authorization.json'))
    require(value['kind'] == 'gefs_partial_index_execution_authorization'
        and value['root_review_approved'] is True and value['mode'] == mode
        and value['source_binding'] == r.identity(root/'source_binding.json')
        and value['source'] == r.identity(root/'sources'/Path(__file__).name),
        'Root-reviewed frozen index-only execution authorization required')
    require(value['maximum_new_requests'] == (64 if mode == 'qualification' else None)
        and value['native_authorized'] is False, 'Index-only request authorization differs')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=RUNTIME)
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--qualification', action='store_true')
    parser.add_argument('--controller', action='store_true')
    parser.add_argument('--controller-child', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    require(args.runtime.resolve() == RUNTIME, 'Only the isolated sibling runtime is permitted')
    if args.prepare or args.execute:
        install_runner()
    if args.prepare:
        prepare(args.runtime, [DIAGNOSTIC/'head_receipt.json', DIAGNOSTIC/'native_acquisition_receipt.json',
                              DIAGNOSTIC/'mirror_metadata/receipt.json'])
        print(json.dumps({'prepared': True, 'network_requests': 0})); return 0
    if not args.execute:
        print(json.dumps({'phase': 'indices', 'native_authorized': False, 'network_requests': 0,
            'quarantine_task': QUARANTINE, 'qualification_new_request_bound': 64})); return 0
    if args.controller:
        require(not args.qualification and not args.controller_child, 'Choose one execution mode')
        verify_binding(args.runtime, executed=True); verify_wire_authorization(args.runtime, 'controller')
        with index_only_controller_scope(args.runtime):
            return r.run_controller(args.runtime)
    return execute_phase(args.runtime, qualification=args.qualification, controller_child=args.controller_child)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, RuntimeError) as error:
        print(json.dumps({'status': 'refused', 'error_type': type(error).__name__, 'error': str(error)}), file=sys.stderr)
        raise SystemExit(2)
