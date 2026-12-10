#!/usr/bin/env python3
"""One finite local capacity queue; one source-bound native launch at most."""
import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import time

KIND = 'glofas_coherent_capacity_queue_v1'
UNTIL = datetime(2026, 12, 11, 20, tzinfo=timezone.utc)
CAP = 128*1024
RESOURCE_ERRORS = {'Shared ancillary64MiB retention exceeded',
    'Shared candidate4GiB retention exceeded', 'Shared compact summaries16MiB exceeded',
    'Joint free-space reserve reached'}


def require(ok, message):
    if not ok: raise ValueError(message)


def identity(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 1024**2, 'Bound small regular file required')
    raw = p.read_bytes()
    return dict(path=str(p.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(ref):
    require(identity(ref['path']) == ref, 'Frozen queue, worker, authority or helper changed')
    return Path(ref['path'])


def aware(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(result.tzinfo is not None, 'Aware finite deadline required')
    return result.astimezone(timezone.utc)


def retained(root):
    paths = list(root.rglob('*'))
    require(not any(p.is_symlink() for p in paths), 'Package symlink cannot hide retention')
    return sum(p.stat().st_size for p in paths if p.is_file())


def exclusive(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'))+'\n').encode()
    require(len(raw) <= 4096, 'Bounded queue record exceeded')
    with path.open('xb') as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())


def release_output_reserve(root):
    path = root/'queue.output.reserve'
    require(path.is_file() and not path.is_symlink() and path.stat().st_size in (0, 8192),
            'Own consumable output reservation changed')
    with path.open('wb') as handle:
        handle.flush(); os.fsync(handle.fileno())


def native_once(worker, log):
    """External timeout and bounded output; no child retry on any outcome."""
    command = ['/usr/bin/timeout', '--signal=TERM', '--kill-after=15s', '300s', sys.executable, '-B', str(worker)]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    output, reason = bytearray(), None
    selector = selectors.DefaultSelector(); selector.register(process.stdout, selectors.EVENT_READ)
    deadline = time.monotonic()+315
    try:
        while selector.get_map():
            if time.monotonic() >= deadline:
                reason = 'native_external_deadline'; break
            for key, _ in selector.select(max(.001, min(1, deadline-time.monotonic()))):
                block = os.read(key.fileobj.fileno(), max(1, 4097-len(output)))
                if not block: selector.unregister(key.fileobj); break
                output.extend(block)
                if len(output) > 4096: reason = 'native_output_limit'; break
            if reason: break
        if reason:
            os.killpg(process.pid, signal.SIGKILL)
        code = process.wait(timeout=max(.001, deadline-time.monotonic()))
    finally:
        selector.close(); process.stdout.close()
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL); process.wait(timeout=15)
    release_output_reserve(log.parent)
    with log.open('xb') as handle:
        handle.write(output[:4096]); handle.flush(); os.fsync(handle.fileno())
    return dict(exit_code=code, reason=reason, output_bytes=len(output), log=identity(log))


def execute(auth_path, *, helper=None, clock=None, sleep=time.sleep, launch=native_once):
    clock = clock or (lambda: datetime.now(timezone.utc))
    auth_path = Path(auth_path); raw = auth_path.read_bytes(); auth = json.loads(raw)
    auth_ref = identity(auth_path)
    require(auth_ref['sha256'] == hashlib.sha256(raw).hexdigest(), 'Queue authority changed while reading')
    require(auth.get('kind') == KIND and auth.get('root_review_approved') is True and
        auth.get('queue_source') == identity(__file__) and auth.get('poll_seconds') == 60 and
        auth.get('maximum_retained_bytes') == CAP and auth.get('external_timeout_seconds') == 300 and
        auth.get('external_cleanup_seconds') == 15, 'Exact finite source-bound queue authority required')
    deadline = aware(auth['until_utc'])
    require(clock() < deadline <= UNTIL, 'Queue deadline expired or widened')
    root = Path(auth['package_root'])
    require(root.is_dir() and root.resolve() == root and checked(auth['native_worker']).parent == root,
            'Exact existing native package required')
    refs = [auth[k] for k in ('queue_source', 'native_worker', 'native_authorization', 'helper')]
    for ref in refs: checked(ref)
    if helper is None:
        spec = importlib.util.spec_from_file_location('_bound_glofas_queue_helper', auth['helper']['path'])
        helper = importlib.util.module_from_spec(spec); spec.loader.exec_module(helper)
    lock = (root/'queue.lock').open('a+b'); fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        helper.resource_guard(16384, report_only=True)
        require(retained(root)+16384 <= CAP, 'Own queue setup retention exhausted')
        exclusive(root/'queue.used.json', dict(authorization=auth_ref, started_utc=clock().isoformat()))
        reserve = root/'queue.output.reserve'
        if not reserve.exists():
            with reserve.open('xb') as handle:
                handle.write(b'\0'*8192); handle.flush(); os.fsync(handle.fileno())
        require(reserve.is_file() and not reserve.is_symlink() and reserve.read_bytes() == b'\0'*8192,
                'Exact preallocated output reservation required')
        polls = 0
        def status(state, **details):
            value = dict(kind=KIND, status=state, observed_utc=clock().isoformat(), until_utc=auth['until_utc'],
                authorization_sha256=auth_ref['sha256'], polls=polls,
                queue_network_requests=0, automatic_restarts=0, model_fits_started=0, **details)
            raw = (json.dumps(value, sort_keys=True, separators=(',', ':'))+'\n').encode()
            require(len(raw) <= 4096 and retained(root)+len(raw) <= CAP, 'Own bounded queue status exhausted')
            helper.resource_guard(len(raw), report_only=True)
            pending = root/'queue.status.pending.json'
            with pending.open('xb') as handle:
                handle.write(raw); handle.flush(); os.fsync(handle.fileno())
            pending.replace(root/'queue.status.json')
            return value
        while True:
            try:
                require(identity(auth_path) == auth_ref,
                        'Queue authorization changed')
                for ref in refs: checked(ref)
                if clock()+timedelta(seconds=315) > deadline:
                    release_output_reserve(root)
                    return status('HOLD_DEADLINE', native_started=False, reason='Insufficient remaining native timeout and cleanup')
                remaining = CAP-retained(root)
                require(remaining > 0, 'Own native package retention exhausted')
                try:
                    resources = helper.resource_guard(remaining)
                except Exception as error:
                    if str(error) not in RESOURCE_ERRORS: raise
                    polls += 1
                    status('WAITING_CAPACITY', native_started=False, reason=str(error))
                    sleep(min(60, max(.001, (deadline-clock()).total_seconds())))
                    continue
                require(clock()+timedelta(seconds=315) <= deadline, 'Native timeout no longer fits queue deadline')
                exclusive(root/'queue.native.used.json', dict(authorization=auth_ref, started_utc=clock().isoformat()))
                status('NATIVE_STARTING', native_started=True,
                    terminal_reservation_bytes=resources.get('terminal_output_reservation_bytes'))
                result = launch(checked(auth['native_worker']), root/'native_worker.log')
                release_output_reserve(root)
                return status('NATIVE_FINISHED' if result['exit_code'] == 0 and not result.get('reason') else 'HOLD_NATIVE',
                              native_started=True, child=result)
            except Exception as error:
                release_output_reserve(root)
                return status('HOLD', native_started=(root/'queue.native.used.json').exists(),
                              reason=type(error).__name__+': '+str(error)[:300])
    finally:
        lock.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorization', required=True, type=Path)
    result = execute(parser.parse_args().authorization)
    print(json.dumps(dict(status=result['status'], queue_network_requests=0)))
