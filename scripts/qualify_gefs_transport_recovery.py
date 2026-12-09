#!/usr/bin/env python3
"""Qualify transport recovery against the unchanged frozen GEFS collector.

The default prints an offline plan. Preparation freezes this wrapper and the
transport extension separately. Execution keeps the existing campaign ledger,
scientific producers, inventories, source configuration and lifetime limits.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

CAMPAIGN = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_remaining_origins_20261208_r01')
PREVIOUS_CONTROL = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/precalibration_20261208_r01/gefs_campaign_controller_r01')
RUNTIME = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_recovery_20261208_r01')
CONFIGURATION = 'gefs_remaining_origins_20261208.json'
ENTRY = 'prepare_gefs_remaining_origins.py'
STAGES = {'stage20': (20, False), 'stage200': (200, True), 'stage1000': (1000, True)}
PHASES = ('indices', 'native', 'replay')
CAP_ERROR = 'Bounded diagnostic request limit reached; explicit resume required'
HEARTBEAT_SECONDS = 30


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return json.loads(Path(path).read_bytes())


def identity(path, *, length=None):
    path = Path(path)
    require(not path.is_symlink(), 'Symlinked dependency refused')
    path = path.resolve()
    require(path.is_file(), 'Bound regular file required: ' + str(path))
    goal = path.stat().st_size if length is None else length
    require(type(goal) is int and goal >= 0 and goal <= path.stat().st_size, 'Invalid identity prefix size')
    digest = hashlib.sha256(); count = 0
    with path.open('rb') as stream:
        while count < goal:
            block = stream.read(min(1024**2, goal - count))
            require(block, 'Bound file was truncated during hashing')
            digest.update(block); count += len(block)
    return {'path': str(path), 'bytes': count, 'sha256': digest.hexdigest()}


def checked(record):
    require(identity(record['path']) == record, 'Bound file identity changed: ' + record['path'])
    return Path(record['path'])


def atomic(path, value, *, immutable=False):
    path = Path(path)
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    if immutable and path.exists():
        require(path.read_bytes() == raw, 'Immutable recovery receipt already differs')
        return
    temporary = path.with_name(path.name + '.tmp.' + str(os.getpid()))
    with temporary.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    temporary.replace(path)


def alive(pid):
    if type(pid) is not int or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    stat = Path('/proc') / str(pid) / 'stat'
    if stat.exists() and stat.read_text().split(') ', 1)[1].startswith('Z '):
        return False
    return True


def previous_inactive():
    path = PREVIOUS_CONTROL / 'status.json'
    if not path.exists():
        return
    status = read(path)
    for key in ('controller_pid', 'child_pid'):
        require(not alive(status.get(key)), 'Previous GEFS controller or collector is still active')


def collector_binding():
    freeze_path = CAMPAIGN / 'source_freeze.json'; frozen = read(freeze_path)
    require(frozen.get('kind') == 'gefs_remaining_origins_source_freeze', 'Wrong original GEFS freeze')
    names = set()
    for row in frozen['sources']:
        checked(row['original']); checked(row['frozen'])
        p = Path(row['frozen']['path'])
        require(p.parent == CAMPAIGN / 'sources' and p.name not in names,
                'Original collector dependency escaped or duplicated its frozen folder')
        names.add(p.name)
    require({ENTRY, CONFIGURATION} <= names, 'Original frozen collector/configuration absent')
    cfg = read(CAMPAIGN / 'sources' / CONFIGURATION)
    require(cfg.get('kind') == 'gefs_remaining_origins_preparation'
            and cfg.get('output_root') == str(CAMPAIGN), 'Recovery cannot select another campaign')
    permissions = cfg['permissions']
    require(all(permissions.get(name) is False for name in
                ('model_fitting', 'source_adoption', 'reference_replacement', 'article_changes')),
            'Recovery cannot expand scientific permissions')
    return {'freeze': identity(freeze_path), 'configuration': identity(CAMPAIGN / 'sources' / CONFIGURATION),
            'collector': identity(CAMPAIGN / 'sources' / ENTRY), 'environment': frozen['environment']}


def prepare(runtime):
    runtime = Path(runtime).resolve(); runtime.mkdir(parents=True, exist_ok=True)
    require(not (runtime / 'source_binding.json').exists(), 'Recovery preparation already exists')
    binding = collector_binding()
    folder = runtime / 'sources'; folder.mkdir()
    records = []
    for name in (Path(__file__).name, 'gefs_transport_recovery.py'):
        p = Path(__file__).resolve().parent / name
        require(p.is_file(), 'Recovery implementation missing: ' + name)
        q = folder / name; q.write_bytes(p.read_bytes())
        records.append({'original': identity(p), 'frozen': identity(q)})
    value = {'kind': 'gefs_transport_recovery_source_binding', 'schema_version': 1,
        'created_utc': now(), 'original_collector': binding, 'wrapper_sources': records,
        'qualification_stages': {key: {'maximum_new_requests': value[0], 'retry_enabled': value[1]}
                                 for key, value in STAGES.items()},
        'campaign': str(CAMPAIGN), 'previous_control': str(PREVIOUS_CONTROL),
        'source_recipe_adopted': False, 'model_fits_started': 0}
    atomic(runtime / 'source_binding.json', value, immutable=True)
    return value


def verify_binding(runtime, *, executed=False):
    runtime = Path(runtime).resolve(); binding = read(runtime / 'source_binding.json')
    require(binding.get('kind') == 'gefs_transport_recovery_source_binding'
            and binding.get('campaign') == str(CAMPAIGN)
            and binding.get('previous_control') == str(PREVIOUS_CONTROL), 'Recovery binding scope changed')
    require(binding['original_collector'] == collector_binding(), 'Original campaign source binding changed')
    for row in binding['wrapper_sources']:
        checked(row['frozen'])
        require(Path(row['frozen']['path']).parent == runtime / 'sources', 'Recovery source outside freeze')
    if executed:
        require(Path(__file__).resolve() == runtime / 'sources' / Path(__file__).name,
                'Execute the separately frozen recovery wrapper')
    return binding


def load_collector(runtime):
    """Import scientific producers exclusively from the actual original freeze."""
    binding = verify_binding(runtime, executed=True)
    original = CAMPAIGN / 'sources'
    module_names = {Path(row['frozen']['path']).stem for row in read(CAMPAIGN / 'source_freeze.json')['sources']
                    if Path(row['frozen']['path']).suffix == '.py'}
    require(not module_names.intersection(sys.modules), 'Foreign or previously imported collector dependencies')
    sys.path.insert(0, str(original))
    spec = importlib.util.spec_from_file_location('prepare_gefs_remaining_origins', original / ENTRY)
    module = importlib.util.module_from_spec(spec); sys.modules[spec.name] = module; spec.loader.exec_module(module)
    for name in module_names:
        if name in sys.modules:
            require(Path(sys.modules[name].__file__).resolve().parent == original,
                    'Scientific collector imported a foreign dependency')
    require(module.daily.environment_evidence() == binding['original_collector']['environment'],
            'Original native-decoder environment changed')
    path = Path(runtime) / 'sources' / 'gefs_transport_recovery.py'
    core_spec = importlib.util.spec_from_file_location('qualified_gefs_transport_recovery', path)
    core = importlib.util.module_from_spec(core_spec); sys.modules[core_spec.name] = core; core_spec.loader.exec_module(core)
    return module, core


@contextmanager
def exclusive(path):
    with Path(path).open('a') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def ledger_identity():
    path = CAMPAIGN / 'requests.jsonl'
    return identity(path) if path.exists() else None


def ledger_delta(before):
    path = CAMPAIGN / 'requests.jsonl'; offset = 0 if before is None else before['bytes']
    if before is not None:
        require(identity(path, length=offset) == before, 'Existing lifetime ledger prefix changed')
    with path.open('rb') as stream:
        stream.seek(offset); lines = stream.readlines()
    return [json.loads(line) for line in lines]


def delta_summary(events):
    requests = [row for row in events if row['event'] == 'request']
    final = {}; failures = 0
    for row in events:
        if row['event'] in ('request_complete', 'request_error'):
            final[row['request_id']] = row['event']
            failures += row['event'] == 'request_error'
    unresolved = [row['request_id'] for row in requests if final.get(row['request_id']) != 'request_complete']
    return {'new_attempts': len(requests), 'failed_attempts': failures,
        'unresolved_request_ids': sorted(set(unresolved)),
        'successful_exact_requests': sum(value == 'request_complete' for value in final.values())}


def classify_completion(error, maximum, new_requests, delta):
    if error is None:
        return 'PHASE_COMPLETED'
    if (type(error) is ValueError and str(error) == CAP_ERROR and maximum is not None
            and new_requests == maximum and not delta['unresolved_request_ids']):
        return 'PLANNED_QUALIFICATION_WINDOW_COMPLETED'
    return 'TERMINAL_FAILURE'


def cache_receipts():
    return {str(path.resolve()) for path in CAMPAIGN.glob('origin=*/responses/*.json')}


def counters(budget):
    return {name: getattr(budget, name) for name in
        ('bytes', 'observed_bytes', 'uncertain_bytes', 'index_bytes', 'request_attempts', 'new_requests')}


def qualification_prerequisites(runtime, stage):
    names = list(STAGES); required = names[:names.index(stage)] if stage in STAGES else names
    for name in required:
        p = Path(runtime) / (name + '.receipt.json'); record = read(p)
        require(record.get('qualified') is True and record.get('stage') == name
                and record.get('source_binding') == identity(Path(runtime) / 'source_binding.json'),
                'Preceding transport qualification is absent, failed or uses other sources')


def controller_child_authorized(runtime):
    import time
    path = Path(runtime) / 'controller_status.json'
    for attempt in range(100):
        status = read(path)
        if (status.get('status') == 'running' and status.get('child_pid') == os.getpid()
                and status.get('controller_pid') == os.getppid() and alive(status.get('controller_pid'))):
            return
        require(status.get('status') in ('starting_child', 'running')
                and status.get('controller_pid') == os.getppid()
                and alive(status.get('controller_pid')), 'Qualified controller parent is absent or terminated')
        time.sleep(.05)
    raise ValueError('Collector is not the active qualified controller child')


def execute_phase(runtime, *, stage=None, phase='indices', controller_child=False):
    """One invocation: retain original source, cache, ledger and all source guards."""
    runtime = Path(runtime).resolve(); require(phase in PHASES, 'Unknown collector phase')
    if stage is not None:
        require(stage in STAGES and phase == 'indices' and not controller_child, 'Qualification is index-only')
        maximum, retry = STAGES[stage]
        qualification_prerequisites(runtime, stage)
        receipt_path = runtime / (stage + '.receipt.json')
    else:
        require(controller_child, 'Unbounded phase requires the qualified durable controller')
        controller_child_authorized(runtime); qualification_prerequisites(runtime, None)
        maximum, retry = None, True
        receipt_path = runtime / ('controller_' + phase + '.receipt.json')
    require(not receipt_path.exists(), 'Recovery phase receipt already exists; no automatic restart')
    binding = verify_binding(runtime, executed=True)
    previous_inactive()
    require(not (CAMPAIGN / 'service_stop.json').exists(), 'Original provider service stop remains binding')
    if phase == 'replay':
        import socket
        def refused(*args, **kwargs):
            raise RuntimeError('Qualified native replay is offline')
        socket.socket.connect = refused; socket.socket.connect_ex = refused
        socket.create_connection = refused; socket.getaddrinfo = refused
    module, core = load_collector(runtime)
    cfg = module.load_config(CAMPAIGN / 'sources' / CONFIGURATION)
    require(Path(cfg['output_root']) == CAMPAIGN, 'Original campaign output changed')
    started = now(); error = None; result = None; fresh = None; recovery = None
    with ExitStack() as stack:
        if not controller_child:
            stack.enter_context(exclusive(PREVIOUS_CONTROL / '.controller.lock'))
        stack.enter_context(exclusive(CAMPAIGN / '.campaign.lock'))
        previous_inactive()
        require(not receipt_path.exists(), 'Recovery phase receipt appeared during lock acquisition')
        before_ledger = ledger_identity(); before_cache = cache_receipts()
        storage = module.Storage(CAMPAIGN, cfg['resource_limits']); storage.guard()
        budget = module.Budget(CAMPAIGN, cfg['resource_limits'], storage, phase, maximum,
                               settle_abandoned=phase != 'replay')
        before_counts = counters(budget)
        try:
            if phase == 'replay':
                result = module.native(cfg, CAMPAIGN, budget, replay=True)
            else:
                fresh = core.FreshOpener(factory=module.pooled.PooledOpener)
                recovery = core.RecoveryPayload(original=module.payload, opener=fresh, retry_enabled=retry)
                old_opener, old_payload = module.metadata.open_metadata, module.payload
                try:
                    module.metadata.open_metadata = fresh; module.payload = recovery
                    result = module.indices(cfg, CAMPAIGN, budget) if phase == 'indices' else module.native(cfg, CAMPAIGN, budget)
                finally:
                    module.metadata.open_metadata = old_opener; module.payload = old_payload
                    fresh.close()
        except BaseException as caught:
            error = caught
        events = ledger_delta(before_ledger); delta = delta_summary(events)
        require(delta['new_attempts'] == budget.new_requests, 'New wire attempt accounting differs from lifetime ledger')
        state = classify_completion(error, maximum, budget.new_requests, delta)
        new_paths = sorted(cache_receipts() - before_cache)
        receipt = {'kind': 'gefs_transport_recovery_phase_receipt', 'schema_version': 1,
            'stage': stage, 'phase': phase, 'started_utc': started, 'finished_utc': now(),
            'status': state, 'qualified': state != 'TERMINAL_FAILURE',
            'maximum_new_requests': maximum, 'retry_enabled': retry,
            'source_binding': identity(runtime / 'source_binding.json'), 'original_collector': binding['original_collector'],
            'ledger_before': before_ledger, 'ledger_after': ledger_identity(),
            'lifetime_counters_before': before_counts, 'lifetime_counters_after': counters(budget),
            'new_network_attempts': budget.new_requests, 'ledger_attempt_summary': delta,
            'successful_new_cache_receipts': len(new_paths),
            'new_cache_receipt_identities': [identity(p) for p in new_paths] if stage else [],
            'error_type': None if error is None else type(error).__name__,
            'error': None if error is None else str(error),
            'result_kind': None if result is None else result.get('kind'),
            'opener_stats': None if fresh is None else {key: getattr(fresh, key, None) for key in
                ('requests_opened', 'open_failures', 'responses_closed')},
            'recovery_stats': None if recovery is None else {key: getattr(recovery, key, None) for key in
                ('retry_decisions', 'retries_started', 'retries_succeeded')},
            'pending_requests': len(budget.pending), 'source_recipe_adopted': False,
            'reference_results_replaced': False, 'model_fits_started': 0, 'article_changed': False}
        require(not budget.pending and not budget.reservations, 'Recovery left an unsettled original request reservation')
        verify_binding(runtime, executed=True)
        atomic(receipt_path, receipt, immutable=True)
    print(json.dumps({'receipt': str(receipt_path), 'status': state, 'qualified': receipt['qualified'],
                      'new_network_attempts': receipt['new_network_attempts'],
                      'successful_new_cache_receipts': receipt['successful_new_cache_receipts']}), flush=True)
    return 0 if receipt['qualified'] else 2


def child_command(runtime, phase):
    return [sys.executable, '-B', str(Path(runtime) / 'sources' / Path(__file__).name),
            '--runtime', str(runtime), '--execute', '--frozen', '--controller-child', '--phase', phase]


def terminate(child):
    if child is None or child.poll() is not None:
        return
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        child.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL); child.wait(timeout=5)


class ControllerStop(BaseException):
    def __init__(self, signum):
        self.signum = signum


def run_controller(runtime, *, popen=None, heartbeat_seconds=HEARTBEAT_SECONDS):
    runtime = Path(runtime).resolve(); popen = subprocess.Popen if popen is None else popen
    require(heartbeat_seconds == 30 or popen is not subprocess.Popen, 'Production heartbeat must remain 30 seconds')
    binding = verify_binding(runtime, executed=True); qualification_prerequisites(runtime, None)
    previous_inactive(); require(not (CAMPAIGN / 'service_stop.json').exists(), 'Original service stop remains binding')
    require(not (runtime / 'controller_final_receipt.json').exists(), 'Durable recovery already terminated; no auto restart')
    with exclusive(PREVIOUS_CONTROL / '.controller.lock'), exclusive(runtime / '.controller.lock'):
        previous_inactive(); child = None
        status = {'kind': 'gefs_qualified_recovery_controller', 'status': 'starting',
            'controller_pid': os.getpid(), 'child_pid': None, 'started_utc': now(),
            'completed_phases': [], 'source_binding': identity(runtime / 'source_binding.json'),
            'automatic_process_restarts': 0, 'source_recipe_adopted': False, 'model_fits_started': 0}
        def save():
            status['heartbeat_utc'] = now()
            progress = CAMPAIGN / 'progress.json'
            if progress.exists():
                status['collector_progress'] = read(progress)
            atomic(runtime / 'controller_status.json', status)
        old_handlers = {}
        def stopped(signum, frame):
            raise ControllerStop(signum)
        for signum in (signal.SIGTERM, signal.SIGINT):
            old_handlers[signum] = signal.signal(signum, stopped)
        try:
            for phase in PHASES:
                verify_binding(runtime, executed=True)
                status.update(status='starting_child', phase=phase, child_pid=None); save()
                log = (runtime / ('controller_' + phase + '.log')).open('xb')
                try:
                    child = popen(child_command(runtime, phase), cwd=str(CAMPAIGN), start_new_session=True,
                                  stdout=log, stderr=subprocess.STDOUT)
                    status.update(status='running', child_pid=child.pid); save()
                    while True:
                        try:
                            code = child.wait(timeout=heartbeat_seconds); break
                        except subprocess.TimeoutExpired:
                            save()
                finally:
                    log.close()
                status['child_return_code'] = code
                if code != 0:
                    status.update(status='failed', finished_utc=now()); save()
                    atomic(runtime / 'controller_final_receipt.json', status, immutable=True)
                    return code if code > 0 else 128 - code
                status['completed_phases'].append(phase); child = None; save()
            verify_binding(runtime, executed=True)
            status.update(status='complete', child_pid=None, finished_utc=now()); save()
            atomic(runtime / 'controller_final_receipt.json', status, immutable=True)
            return 0
        except BaseException as error:
            terminate(child)
            status.update(status='terminated' if isinstance(error, ControllerStop) else 'failed',
                          error_type=type(error).__name__, error=str(error), finished_utc=now()); save()
            atomic(runtime / 'controller_final_receipt.json', status, immutable=True)
            if isinstance(error, ControllerStop):
                return 128 + error.signum
            raise
        finally:
            for signum, handler in old_handlers.items():
                signal.signal(signum, handler)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=RUNTIME)
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--stage', choices=tuple(STAGES))
    parser.add_argument('--phase', choices=PHASES, default='indices')
    parser.add_argument('--controller', action='store_true')
    parser.add_argument('--controller-child', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--frozen', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    require(not (args.prepare and args.execute), 'Preparation and execution are distinct')
    if args.prepare:
        value = prepare(args.runtime)
        print(json.dumps({'prepared': True, 'source_binding': str(args.runtime / 'source_binding.json'),
                          'network_requests': 0})); return 0
    if not args.execute:
        print(json.dumps({'kind': 'gefs_transport_recovery_offline_plan', 'network_requests': 0,
            'campaign': str(CAMPAIGN), 'runtime': str(args.runtime),
            'stages': {name: {'maximum_new_requests': maximum, 'retry_enabled': retry}
                       for name, (maximum, retry) in STAGES.items()},
            'controller_phases_after_qualification': list(PHASES),
            'source_recipe_adopted': False, 'model_fits_started': 0}, indent=2)); return 0
    if not args.frozen:
        binding = verify_binding(args.runtime)
        entry = args.runtime / 'sources' / Path(__file__).name
        forwarded = [str(entry), '--runtime', str(args.runtime), '--execute', '--frozen']
        if args.controller:
            forwarded.append('--controller')
        elif args.stage:
            forwarded += ['--stage', args.stage]
        else:
            raise ValueError('Execution requires a qualification stage or durable controller')
        os.execv(sys.executable, [sys.executable, '-B', *forwarded])
        raise RuntimeError('Frozen recovery exec returned unexpectedly')
    if args.controller:
        require(not args.stage and not args.controller_child, 'Choose one controller mode')
        return run_controller(args.runtime)
    return execute_phase(args.runtime, stage=args.stage, phase=args.phase, controller_child=args.controller_child)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, RuntimeError) as error:
        print(json.dumps({'status': 'refused', 'error_type': type(error).__name__, 'error': str(error)}), file=sys.stderr)
        raise SystemExit(2)
