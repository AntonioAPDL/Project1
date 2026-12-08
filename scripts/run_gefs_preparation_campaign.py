#!/usr/bin/env python3
"""Run the fixed GEFS preparation chain once; default is an offline plan.

Every child uses the existing frozen collector and its cumulative guards.
A nonzero exit stops the chain. Recovery requires a new explicit invocation,
optionally naming the failed stage with --start-at; there is no automatic retry.
"""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

CAMPAIGN = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_remaining_origins_20261208_r01')
CONTROL = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/precalibration_20261208_r01/gefs_campaign_controller_r01')
ENTRY = 'prepare_gefs_remaining_origins.py'
CONFIGURATION = 'gefs_remaining_origins_20261208.json'
PHASES = ('indices', 'native', 'replay')
HEARTBEAT_SECONDS = 30


def require(ok, message):
    if not ok: raise ValueError(message)


def now(): return datetime.now(timezone.utc).isoformat()


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Missing or symlinked controller dependency: '+str(path))
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024**2), b''): digest.update(block)
    return {'path': str(path.resolve()), 'bytes': path.stat().st_size, 'sha256': digest.hexdigest()}


def checked(record):
    require(identity(record['path']) == record, 'Controller dependency identity changed: '+record['path'])


def read(path): return json.loads(Path(path).read_text())


def atomic_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    temporary = path.with_name(path.name+'.tmp.'+str(os.getpid()))
    with temporary.open('xb') as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())
    temporary.replace(path)


def command(phase):
    require(phase in PHASES, 'Unknown fixed preparation stage')
    args = [sys.executable, '-B', str(CAMPAIGN/'sources'/ENTRY), phase,
            '--configuration', str(CAMPAIGN/'sources'/CONFIGURATION), '--resume', '--frozen']
    if phase != 'replay': args.append('--execute')
    return args


def collector_binding():
    freeze_path = CAMPAIGN/'source_freeze.json'
    freeze = read(freeze_path)
    require(freeze.get('kind') == 'gefs_remaining_origins_source_freeze', 'Unexpected existing collector freeze')
    names = set()
    for record in freeze['sources']:
        for role in ('original', 'frozen'): checked(record[role])
        frozen = Path(record['frozen']['path'])
        require(frozen.resolve() == (CAMPAIGN/'sources'/frozen.name).resolve(), 'Frozen collector path escapes its directory')
        require(frozen.name not in names, 'Duplicate frozen collector dependency')
        names.add(frozen.name)
    require({ENTRY, CONFIGURATION} <= names, 'Frozen runner or registered configuration is missing')
    cfg = read(CAMPAIGN/'sources'/CONFIGURATION)
    require(cfg.get('kind') == 'gefs_remaining_origins_preparation'
            and cfg.get('output_root') == str(CAMPAIGN), 'Controller requires the fixed registered GEFS campaign')
    permissions = cfg['permissions']
    require(permissions.get('model_fitting') is False and permissions.get('source_adoption') is False
            and permissions.get('reference_replacement') is False and permissions.get('article_changes') is False,
            'Controller cannot authorize fitting, adoption or article changes')
    return {'collector_freeze': identity(freeze_path), 'runner': identity(CAMPAIGN/'sources'/ENTRY),
            'configuration': identity(CAMPAIGN/'sources'/CONFIGURATION)}


def snapshot():
    """Freeze controller and references before replacing this process with its copy."""
    CONTROL.mkdir(parents=True, exist_ok=True)
    with (CONTROL/'.snapshot.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        binding_path = CONTROL/'source_binding.json'
        current = collector_binding()
        destination = CONTROL/Path(__file__).name
        original = identity(__file__)
        if destination.exists():
            require(destination.read_bytes() == Path(__file__).read_bytes(), 'Captured controller source differs')
        else:
            destination.write_bytes(Path(__file__).read_bytes())
        config_copy = CONTROL/'campaign_configuration.json'
        cfg_bytes = Path(current['configuration']['path']).read_bytes()
        if config_copy.exists():
            require(config_copy.read_bytes() == cfg_bytes, 'Controller configuration copy differs')
        else:
            config_copy.write_bytes(cfg_bytes)
        expected = {**current, 'controller_original': original, 'controller_frozen': identity(destination),
                    'configuration_copy': identity(config_copy)}
        if binding_path.exists():
            require(read(binding_path) == expected, 'Controller execution binding differs')
        else:
            atomic_json(binding_path, expected)
        return expected


def verify_binding(binding):
    for record in binding.values(): checked(record)
    require(collector_binding() == {key: binding[key] for key in ('collector_freeze','runner','configuration')},
            'Existing collector freeze or registered configuration changed')


class ControllerStop(BaseException):
    def __init__(self, signum): self.signum = signum


def terminate(child):
    """Stop only this controller's new-session child process group."""
    if child is None or child.poll() is not None: return
    try: os.killpg(child.pid, signal.SIGTERM)
    except ProcessLookupError: return
    try: child.wait(timeout=10)
    except subprocess.TimeoutExpired:
        try: os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        child.wait(timeout=5)


def run_chain(binding, start_at='indices', popen=None, heartbeat_seconds=HEARTBEAT_SECONDS):
    require(start_at in PHASES, 'Unknown start stage')
    popen = subprocess.Popen if popen is None else popen
    require(heartbeat_seconds == HEARTBEAT_SECONDS or popen is not subprocess.Popen,
            'Production heartbeat is fixed at 30 seconds')
    CONTROL.mkdir(parents=True, exist_ok=True)
    with (CONTROL/'.controller.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')+'_'+str(os.getpid())
        directory = CONTROL/'runs'/run_id; directory.mkdir(parents=True)
        status = {'kind':'gefs_preparation_controller', 'run_id':run_id, 'controller_pid':os.getpid(),
            'started_at_utc':now(), 'status':'starting', 'requested_start_at':start_at,
            'completed_stages':[], 'child_pid':None, 'child_process_group':None,
            'source_binding':identity(CONTROL/'source_binding.json'), 'automatic_retries':0,
            'source_recipe_adopted':False, 'model_fits_started':0, 'reference_results_replaced':False}
        child = None

        def save():
            status['heartbeat_at_utc'] = now()
            progress = CAMPAIGN/'progress.json'
            if progress.exists(): status['collector_progress'] = read(progress)
            atomic_json(directory/'status.json',status)
            atomic_json(CONTROL/'status.json',status)

        previous = {}
        def stop(signum, frame): raise ControllerStop(signum)
        for signum in (signal.SIGTERM,signal.SIGINT):
            previous[signum] = signal.signal(signum,stop)
        try:
            for phase in PHASES[PHASES.index(start_at):]:
                verify_binding(binding)
                status.update(status='running', phase=phase, command=command(phase), child_pid=None,
                              child_process_group=None, child_return_code=None)
                save()
                child = popen(command(phase),cwd=str(CAMPAIGN),start_new_session=True)
                status.update(child_pid=child.pid,child_process_group=child.pid)
                save()
                while True:
                    try:
                        result = child.wait(timeout=heartbeat_seconds)
                        break
                    except subprocess.TimeoutExpired:
                        save()
                status['child_return_code'] = result
                if result != 0:
                    status.update(status='failed',finished_at_utc=now())
                    save(); return result if result > 0 else 128-result
                status['completed_stages'].append(phase)
                save(); child = None
            verify_binding(binding)
            status.update(status='complete',finished_at_utc=now(),child_pid=None,child_process_group=None)
            save(); return 0
        except ControllerStop as stopped:
            terminate(child)
            status.update(status='terminated',signal=stopped.signum,finished_at_utc=now())
            save(); return 128+stopped.signum
        except BaseException as error:
            terminate(child)
            status.update(status='failed',error_type=type(error).__name__,error=str(error),finished_at_utc=now())
            save()
            if isinstance(error,KeyboardInterrupt): return 130
            raise
        finally:
            for signum,handler in previous.items(): signal.signal(signum,handler)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--configuration',type=Path,default=CAMPAIGN/'sources'/CONFIGURATION,
                        help='Fixed registered, already-frozen GEFS preparation configuration')
    parser.add_argument('--start-at',choices=PHASES,default='indices',help='Explicit manual restart stage; no automatic retry')
    parser.add_argument('--frozen',action='store_true',help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    require(args.configuration.resolve() == (CAMPAIGN/'sources'/CONFIGURATION).resolve(),
            'Controller accepts only the existing registered frozen configuration')
    if not args.execute:
        print(json.dumps({'kind':'gefs_preparation_controller_offline_plan','network_requests':0,
            'subprocesses_started':0,'campaign':str(CAMPAIGN),'controller_evidence':str(CONTROL),
            'commands':[command(p) for p in PHASES[PHASES.index(args.start_at):]],
            'automatic_retries':0,'source_recipe_adopted':False,'model_fits_started':0},indent=2))
        return 0
    if not args.frozen:
        binding = snapshot()
        os.execv(sys.executable,[sys.executable,'-B',binding['controller_frozen']['path'],
                 '--execute','--start-at',args.start_at,'--frozen'])
        raise RuntimeError('Controller exec unexpectedly returned')
    binding = read(CONTROL/'source_binding.json')
    require(Path(__file__).resolve() == Path(binding['controller_frozen']['path']).resolve(),
            'Execution must use the frozen controller source')
    verify_binding(binding)
    return run_chain(binding,args.start_at)


if __name__ == '__main__':
    try: raise SystemExit(main())
    except (ValueError,OSError,RuntimeError) as error:
        print(json.dumps({'status':'refused','error_type':type(error).__name__,'error':str(error)}),file=sys.stderr)
        raise SystemExit(2)
