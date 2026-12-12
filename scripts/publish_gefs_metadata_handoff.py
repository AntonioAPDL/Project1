#!/usr/bin/env python3
"""Publish one unchanged, verified GEFS handoff through counted admission.

This program has no collection path. It preserves every original receipt,
ledger and HOLD and writes only the named immutable handoff, after all five
bound readers/producers have stopped and the original resource guard allows it.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import stat
import sys

MIB = 1024**2
MAXIMUM = 128*1024
HANDOFF_SOURCE = dict(
    path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_continuation_readiness_20261211/scripts/prepare_gefs_metadata_handoff.py',
    bytes=29743, sha256='4be428361f26e945cac18f5e4f1c65b556f52ac59e684a348f819f879a69d280')
ROOT_PLAN = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_postclosure_review_20261211/docs/model_audit/gefs_postclosure_review_plan_20261211.md')
CONTROL = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_retry_20261211_r01/monitor/bounded_metadata_r02')
TARGET = CONTROL/'closed_metadata_handoff.json'
HANDOFF_OBSERVER = dict(pid=2053674, start_ticks=1936638879, argv=[
    '/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python',
    '-B', HANDOFF_SOURCE['path'], '--watch-until', '2026-12-12T01:25:00+00:00',
    '--poll-seconds', '30', '--maximum-seconds', '7200'])
FLAGS = dict(network_requests=0, native_GRIB_GETs=0, model_fits_started=0,
    execution_authorized=False, source_adopted=False, input_release_promoted=False,
    article_changed=False, reference_fits_modified=False, original_receipts_changed=False,
    original_ledgers_changed=False, old_allowances_reset=False, new_authority_written=False)
_HANDOFF = None


def need(value, message):
    if not value:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def serialize(value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
    need(0 < len(raw) <= MAXIMUM, 'Compact handoff exceeds 128 KiB publication bound')
    return raw


def parse(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, 'Duplicate JSON key')
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: need(False, 'Nonfinite JSON'))


def stamp(row):
    return (row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns,
        row.st_ctime_ns, row.st_mode, row.st_nlink)


def read_bytes(path, maximum=MAXIMUM):
    path = Path(path)
    need(path.is_absolute() and path == path.resolve(), 'Canonical absolute evidence required')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        and 0 < before.st_size <= maximum, 'Bounded unaliased regular evidence required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), 'Evidence changed before open')
        raw = stream.read(maximum+1)
        need(stamp(os.fstat(stream.fileno())) == stamp(before), 'Evidence changed during read')
    need(len(raw) == before.st_size and stamp(path.lstat()) == stamp(before),
        'Evidence path or size changed during read')
    return raw


def identity(path, maximum=MAXIMUM):
    raw = read_bytes(path, maximum)
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(ref, maximum=MAXIMUM):
    need(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'}
        and type(ref['bytes']) is int and 0 < ref['bytes'] <= maximum,
        'Exact bounded evidence reference required')
    need(identity(ref['path'], maximum) == ref, 'Bound evidence identity changed')
    return Path(ref['path'])


def plan_binding(ref):
    need(isinstance(ref, dict) and ref.get('path') == str(ROOT_PLAN),
        'Only the exact external postclosure root plan is permitted')
    checked(ref)
    return ref


def handoff_module():
    global _HANDOFF
    path = checked(HANDOFF_SOURCE)
    if _HANDOFF is None:
        spec = importlib.util.spec_from_file_location('_publication_frozen_handoff', path)
        value = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = value
        spec.loader.exec_module(value)
        _HANDOFF = value
    return _HANDOFF


def observer_closed(ctx):
    actual = ctx.c.process_identity(HANDOFF_OBSERVER['pid'])
    active = actual.get('alive') and actual.get('start_ticks') == HANDOFF_OBSERVER['start_ticks']
    if active:
        need(actual.get('argv') == HANDOFF_OBSERVER['argv'], 'Bound handoff observer argv differs')
    need(not active, 'Bound handoff observer is still active')


def closed_evidence(module, ctx):
    need(ctx.a.CONTROL == CONTROL and ctx.a.CERTIFICATE.parent == CONTROL,
        'Exact original control namespace required')
    need(ctx.a.closed_producers(ctx.plan)['all_closed'], 'Original producers or outer observer are active')
    observer_closed(ctx)
    certificate = identity(ctx.a.CERTIFICATE)
    value = parse(read_bytes(ctx.a.CERTIFICATE))
    need(module.certificate_writer_closed(ctx, value), 'Independent acceptance writer is still active')
    return dict(certificate=certificate, outer_exit=identity(CONTROL/'production.parent.exit.json'))


def clocks(ctx, helper):
    review = datetime.fromisoformat(ctx.grant['review_utc'])
    expiry = datetime.fromisoformat(ctx.grant['expires_utc'])
    resource_expiry = datetime.fromisoformat(helper.EXPIRES)
    need(review == ctx.c.REVIEW and expiry == ctx.c.EXPIRY
        and all(value.utcoffset() is not None and value.utcoffset().total_seconds() == 0
            for value in (review, expiry, resource_expiry)), 'Exact original UTC publication clocks required')
    moment = now()
    need(moment < review and moment < expiry and moment < resource_expiry,
        'Original production review or resource expiry reached')


def _inputs(plan_ref):
    own = identity(Path(__file__).resolve())
    plan_binding(plan_ref)
    module = handoff_module()
    ctx = module.context()
    helper_ref = ctx.producer['sources']['resources']
    checked(helper_ref)
    helper = ctx.c.resources(ctx.producer)
    need(Path(helper.__file__).resolve() == Path(helper_ref['path']), 'Actual resource helper source differs')
    clocks(ctx, helper)
    closed = closed_evidence(module, ctx)
    need(not TARGET.exists() and not TARGET.is_symlink(), 'Immutable handoff target already exists')
    value = module.prepare(ctx)
    need(value.get('kind') == 'gefs_closed_metadata_handoff_v1'
        and value.get('status') == 'PREPARED_NOT_AUTHORIZED' and value.get('source') == HANDOFF_SOURCE,
        'Exact original nonexecutable handoff required')
    need(all(type(value.get(key)) is type(expected) and value.get(key) == expected
        for key, expected in module.FLAGS.items()), 'Handoff permissions differ')
    raw = serialize(value)
    need(closed_evidence(module, ctx) == closed, 'Closed acceptance evidence changed during preparation')
    plan_binding(plan_ref)
    checked(HANDOFF_SOURCE)
    checked(helper_ref)
    need(identity(Path(__file__).resolve()) == own, 'Publisher source changed during preparation')
    clocks(ctx, helper)
    bindings = dict(source=own, handoff_source=HANDOFF_SOURCE, plan=plan_ref,
        resource_helper=helper_ref, closed=closed,
        context_sha256=hashlib.sha256(canonical([ctx.auth, ctx.plan, ctx.grant, ctx.producer])).hexdigest())
    return module, ctx, helper, value, raw, bindings


def prepare(plan_ref):
    """Pure verification; no resource lock or runtime write is performed."""
    return _inputs(plan_ref)[3]


def publish(plan_ref):
    plan_ref = parse(canonical(plan_ref))
    module, ctx, helper, value, raw, bindings = _inputs(plan_ref)
    binding_signature = canonical(bindings)
    with helper.packet_lock():
        target = helper.target(TARGET, 'monitor')
        need(target == TARGET and target.parent == CONTROL and target.parent.is_dir(),
            'Only the exact existing handoff publication target is permitted')
        need(not target.exists() and not target.is_symlink(), 'Immutable handoff target already exists')
        report = helper.guard(len(raw), packet='monitor')
        need(report['status'] == 'ALLOW' and type(report['free_required']) is int
            and report['free_required'] >= 0, 'Counted original resource admission required')
        _, current, same_helper, fresh, fresh_raw, fresh_bindings = _inputs(plan_ref)
        need(same_helper is helper and canonical(fresh_bindings) == binding_signature
            and fresh_raw == raw, 'Handoff or source-bound inputs changed after resource admission')
        need(shutil.disk_usage(helper.BASE).free >= report['free_required'],
            'Fresh free-space reserve no longer fits before publication')
        clocks(current, helper)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        result = identity(target)
    original_bindings = parse(binding_signature)
    return dict(kind='counted_gefs_handoff_publication_receipt_v1', status='PUBLISHED_IMMUTABLE_HANDOFF',
        source=original_bindings['source'], handoff_source=original_bindings['handoff_source'],
        plan=original_bindings['plan'], target=result,
        payload_unchanged=True, handoff_status=fresh['status'], publication_utc=now().isoformat(), **FLAGS)


def forbid_network():
    def audit(event, args):
        if event in ('socket.connect', 'socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr'):
            raise RuntimeError('Counted handoff publication forbids network connection and DNS')
    sys.addaudithook(audit)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan-ref', required=True, type=parse)
    args = parser.parse_args(argv)
    forbid_network()
    resource.setrlimit(resource.RLIMIT_AS, (512*MIB, 512*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64*MIB, 64*MIB))
    print(json.dumps(publish(args.plan_ref), sort_keys=True, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
