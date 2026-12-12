#!/usr/bin/env python3
"""Finite outer supervision of one explicitly authorized metadata parent.

This wrapper cannot make an authority or fit a model. It retains the actual
controller identity, delegates its exact-child termination and bounded stderr
reader, and saves its observations through the same counted monitor helper.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

MIB = 1024**2
CONTROL = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_retry_20261211_r01/monitor/metadata_capacity_r01')
CONTROLLER = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_metadata_capacity_controller_20261211/scripts/continue_gefs_successor_metadata.py')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def terminate_owned_parent(signum, frame):
    raise RuntimeError('Finite outer supervisor received termination')


def identity(path):
    path = Path(path)
    need(path.is_absolute() and path == path.resolve(), 'Canonical source required')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 < before.st_size <= 2*MIB,
         'Bounded unaliased source required')
    with path.open('rb') as stream:
        raw = stream.read(2*MIB+1)
    after = path.lstat()
    fields = lambda row: (row.st_dev, row.st_ino, row.st_size, row.st_mode,
                         row.st_nlink, row.st_mtime_ns, row.st_ctime_ns)
    need(fields(before) == fields(after) and len(raw) == before.st_size,
         'Source changed during bounded read')
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def load_controller():
    path = CONTROL/'plan.json'
    before = identity(path)
    with path.open('rb') as stream:
        raw = stream.read(2*MIB+1)
    need(len(raw) == before['bytes'] and hashlib.sha256(raw).hexdigest() == before['sha256']
         and identity(path) == before, 'Counted plan changed')
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, 'Duplicate plan key')
            result[key] = value
        return result
    plan = json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: need(False, 'Finite plan required'))
    need(plan['source'] == identity(CONTROLLER), 'Actual controller differs from counted plan')
    spec = importlib.util.spec_from_file_location('_finite_successor_parent', CONTROLLER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    need(module.CONTROL == CONTROL and identity(CONTROLLER) == plan['source'],
         'Controller changed during import')
    return module


def limits():
    return dict(address_space_bytes=resource.getrlimit(resource.RLIMIT_AS),
        cpu_seconds=resource.getrlimit(resource.RLIMIT_CPU),
        file_size_bytes=resource.getrlimit(resource.RLIMIT_FSIZE))


def reserve_stderr(c, p, path):
    helper = c.resources(p)
    with helper.packet_lock():
        helper.guard(32768, packet='monitor')
        need(path.parent == CONTROL and not path.exists(), 'Fresh counted stderr reserve required')
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(bytes(32768)); stream.flush(); os.fsync(stream.fileno())
        row = path.lstat()
    return (row.st_dev, row.st_ino)


def retain_stderr(c, path, inode, diagnostic):
    """Fill only the counted preallocation, even after a resource refusal."""
    encoded = diagnostic['stderr_base64']
    need(type(encoded) is str and len(encoded) <= 43692, 'Bounded retained stderr required')
    raw = base64.b64decode(encoded, validate=True)
    need(len(raw) <= 32768 and len(raw) == diagnostic['stderr_retained_bytes']
         and hashlib.sha256(raw).hexdigest() == diagnostic['stderr_retained_sha256'],
         'Retained stderr differs from bounded reader')
    before = path.lstat()
    need(path.parent == CONTROL and path == path.resolve() and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1 and before.st_size == 32768
         and (before.st_dev, before.st_ino) == inode, 'Preallocated stderr inode changed')
    fd = os.open(path, os.O_WRONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'wb') as stream:
        row = os.fstat(stream.fileno())
        need((row.st_dev, row.st_ino) == inode, 'Stderr reserve replaced before fill')
        stream.write(raw); stream.truncate(len(raw)); stream.flush(); os.fsync(stream.fileno())
    return c.identity(path)


def run(authority_path, *, controller=None, popen=subprocess.Popen):
    c = controller or load_controller()
    authority_path = Path(authority_path)
    a, p = c.validate(authority_path)
    mode = a['mode']
    need(mode in ('qualification', 'production') and authority_path == CONTROL/(mode+'.authority.json'),
         'One exact separately authorized mode required')
    current = limits()
    need(current == dict(address_space_bytes=(2048*MIB, 2048*MIB),
                         cpu_seconds=(3600, 43200), file_size_bytes=(64*MIB, 64*MIB)),
         'Exact bounded outer kernel limits required')
    review = c.REVIEW.timestamp()
    remaining = review-datetime.now(timezone.utc).timestamp()
    need(remaining > (2130 if mode == 'qualification' else 7530), 'Finite parent runway unavailable')
    prefix = mode+'.outer'
    need(not any((CONTROL/(prefix+suffix)).exists() for suffix in ('.intent.json', '.launch.json', '.exit.json')),
         'Single-use outer supervision; no automatic restart')
    own_source = identity(Path(__file__).resolve())
    intent = dict(kind='gefs_successor_outer_intent_v1', supervisor_source=own_source,
        process=c.process_identity(os.getpid()), source=p['source'], authority=c.identity(authority_path),
        mode=mode, limits=current, stderr_read_cap_bytes=128*1024,
        stderr_retained_limit_bytes=32768, stdout='DEVNULL',
        maximum_wall_seconds=2400 if mode == 'qualification' else remaining+300,
        cleanup_after_review_seconds=300, new_authority_written=False, native_GRIB_GETs=0,
        model_fits_started=0)
    c.save(p, CONTROL/(prefix+'.intent.json'), intent)
    stderr_path = CONTROL/(prefix+'.stderr.bin')
    stderr_inode = reserve_stderr(c, p, stderr_path)
    fresh_authority, fresh_plan = c.validate(authority_path)
    need(fresh_authority == a and fresh_plan == p and identity(CONTROLLER) == p['source']
         and identity(Path(__file__).resolve()) == own_source,
         'Source, plan or authority changed during slow launch guards')
    need(c.REVIEW.timestamp()-datetime.now(timezone.utc).timestamp()
         > (2130 if mode == 'qualification' else 7530), 'Finite runway consumed during launch guards')
    command = [sys.executable, '-B', str(CONTROLLER), '--run', '--authority', str(authority_path)]
    started = time.monotonic()
    deadline = started+2400 if mode == 'qualification' else started+max(0,
        review-datetime.now(timezone.utc).timestamp())+300
    proc = popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                 stderr=subprocess.PIPE, start_new_session=True)
    record = None
    try:
        ack_deadline = time.monotonic()+5
        while True:
            actual = c.process_identity(proc.pid)
            if actual.get('alive') and actual.get('argv') == command:
                break
            need(proc.poll() is None and time.monotonic() < ack_deadline,
                 'Spawned parent identity unavailable')
            time.sleep(.01)
        record = dict(kind='gefs_successor_outer_parent_launch_v1', pid=proc.pid,
            start_ticks=actual['start_ticks'], command=command, source=p['source'],
            authority=c.identity(authority_path), supervisor_source=own_source,
            limits_inherited=current, started_utc=datetime.now(timezone.utc).isoformat())
        c.save(p, CONTROL/(prefix+'.launch.json'), record)
        code, diagnostic = c.drain_child(proc, record, deadline)
    except BaseException:
        if record is not None:
            c.stop_owned(proc, record)
        raise
    live = c.process_identity(proc.pid)
    need(not (live.get('alive') and live.get('start_ticks') == record['start_ticks']),
         'Outer parent still live after recorded exit')
    stderr_ref = retain_stderr(c, stderr_path, stderr_inode, diagnostic)
    result = dict(kind='gefs_successor_outer_exit_v1', source=p['source'],
        supervisor_source=own_source, authority=c.identity(authority_path), mode=mode,
        parent=record, exit_code=code, diagnostic=diagnostic, retained_stderr=stderr_ref,
        elapsed_seconds=time.monotonic()-started, finished_utc=datetime.now(timezone.utc).isoformat(),
        status='PARENT_EXITED' if code == 0 and diagnostic['stop_reason'] is None else 'HOLD_PARENT_FAILURE')
    try:
        ref = c.save(p, CONTROL/(prefix+'.exit.json'), result)
    except Exception as caught:
        compact = dict(result, diagnostic=None, status='HOLD_EXIT_PUBLICATION',
            publication_error=str(caught)[:512], stderr_excerpt=diagnostic['stderr_excerpt'][:2048])
        ref = c.save(p, CONTROL/(prefix+'.cleanup.json'), compact, cleanup=True)
        result = compact
    return dict(status=result['status'], exit_code=code, outer_exit=ref)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authority', type=Path, required=True)
    args = parser.parse_args(argv)
    resource.setrlimit(resource.RLIMIT_AS, (2048*MIB, 2048*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64*MIB, 64*MIB))
    resource.setrlimit(resource.RLIMIT_CPU, (3600, 43200))
    signal.signal(signal.SIGTERM, terminate_owned_parent)
    value = run(args.authority)
    print(json.dumps(value, sort_keys=True))
    return 0 if value['status'] == 'PARENT_EXITED' else 2


if __name__ == '__main__':
    raise SystemExit(main())
