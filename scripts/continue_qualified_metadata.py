#!/usr/bin/env python3
"""Finite local settlement waiter for one unchanged bounded metadata sample."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE / 'terminal_reconciliation_20261210_r01'
OLDROOT = BASE / 'overnight_input_preparation_20261210_r01'
COMMON = BASE / 'common_input_release_20261209_r01'
OLD_META = COMMON / 'qualification_implementation_r01/rolling_gefs_metadata'
KIND = 'qualified_metadata_continuation_authorization_v1'
FINAL = datetime(2026, 12, 11, 20, tzinfo=timezone.utc)
REVIEW = datetime(2026, 12, 11, 16, tzinfo=timezone.utc)
CONTROL_CAP = 128 * 1024
SUPERVISOR_SHA = 'ff7262aa8009aced642038d00b83d5d628f3044fd689833540ce7ea6792fc99b'
WORKER_SHA = '288a7cfe1560eb1650ac4c18ccb36eb4c116b678c662a5581d41e68ff41f2860'
RESOURCE_SHA = 'f70419daf59ac064f5b5d9b5f3fd3e1cbe1eb3a792c6424e04f071ca60c75815'
FLAGS = dict(network_requests_started_by_waiter=0, native_GRIB_GETs=0, model_fits_started=0,
             source_adopted=False, fitting_authorized=False, input_release_promoted=False,
             article_changed=False, reference_fits_modified=False, existing_processes_signalled=0,
             existing_controllers_changed=False, automatic_restarts=0)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc)


def aware(value):
    value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(value.utcoffset() is not None and value.utcoffset().total_seconds() == 0, 'Explicit UTC timestamp required')
    return value


def identity(path):
    p = Path(path)
    require(p.is_absolute() and p.is_file() and not p.is_symlink(), 'Absolute regular evidence required')
    digest = hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda: stream.read(65536), b''):
            digest.update(block)
    return dict(path=str(p), bytes=p.stat().st_size, sha256=digest.hexdigest())


def checked(ref):
    require(identity(ref['path']) == ref, 'Bound continuation evidence changed')
    return Path(ref['path'])


def read(path):
    p = Path(path)
    require(p.stat().st_size <= 8 * 1024**2, 'Bounded local JSON read exceeded')
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(p.read_bytes(), object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    spec.loader.exec_module(result)
    return result


def make_authority(bridge_path, certificate_ref, old_supervisor_handoff_ref):
    old = read(OLDROOT / 'authorization.json')
    base = read(checked(old['old_metadata_authorization']))
    return dict(kind=KIND, root_review_approved=True, runtime=str(ROOT), source=identity(Path(__file__).resolve()),
                sources=dict(bridge=identity(Path(bridge_path).resolve()), supervisor=old['source'],
                             worker=base['controller'], resource_auditor=base['resource_auditor']),
                bridge_certificate=certificate_ref, old_supervisor_handoff=old_supervisor_handoff_ref,
                old_metadata_authorization=old['old_metadata_authorization'], old_metadata_launch=old['old_metadata_launch'],
                until_utc=FINAL.isoformat(), review_utc=REVIEW.isoformat(), poll_seconds=300,
                metadata_maximum_parents=9, metadata_maximum_new_attempts=18,
                maximum_control_bytes=CONTROL_CAP, python_executable=sys.executable, **FLAGS)


def validate(path):
    a = read(path)
    require(a.get('kind') == KIND and a.get('root_review_approved') is True
            and a.get('source') == identity(Path(__file__).resolve()) and a.get('runtime') == str(ROOT),
            'Exact source-bound root continuation authority required')
    require(aware(a['until_utc']) == FINAL and aware(a['review_utc']) == REVIEW
            and now() < FINAL and a.get('poll_seconds') == 300, 'Finite fixed continuation bounds required')
    require(a.get('metadata_maximum_parents') == 9 and a.get('metadata_maximum_new_attempts') == 18
            and a.get('maximum_control_bytes') == CONTROL_CAP and a.get('python_executable') == sys.executable,
            'Finite unchanged metadata sample required')
    require(all(a.get(k) == v for k, v in FLAGS.items()), 'Metadata continuation authority widened')
    require(set(a['sources']) == {'bridge', 'supervisor', 'worker', 'resource_auditor'}, 'Exact continuation source closure required')
    for ref in a['sources'].values():
        checked(ref)
    require(a['sources']['supervisor']['sha256'] == SUPERVISOR_SHA
            and a['sources']['worker']['sha256'] == WORKER_SHA
            and a['sources']['resource_auditor']['sha256'] == RESOURCE_SHA,
            'Qualified original supervisor, worker and resource guard must remain unchanged')
    base = read(checked(a['old_metadata_authorization']))
    checked(a['old_metadata_launch'])
    require(base['controller'] == a['sources']['worker'] and base['resource_auditor'] == a['sources']['resource_auditor'],
            'Worker/resource source differs from true old waiter lineage')
    checked(a['bridge_certificate'])
    checked(a['old_supervisor_handoff'])
    return a


def unused_inventory(base):
    root = Path(base['inventory_root'])
    require(root == OLD_META, 'Exact historical metadata inventory required')
    require(not list(root.glob('run=*')) and not list(root.rglob('requests.jsonl')),
            'Prior metadata acquisition needs scoped reconciliation; never restart or reset')
    require(not list(root.glob('watch_*/pilot_authorization.json'))
            and not list(root.glob('watch_*/inventory_authorization.json')),
            'Earlier acquisition authority cannot be silently reused')
    for phase in ('pilot', 'inventory'):
        require(not (root / ('run=overnight_' + phase + '_r01')).exists(), 'Metadata output already used')


def zero_handoffs(a, bridge):
    expected = read(checked(a['old_supervisor_handoff']))
    # The initial empty-output proof is historical. Approved packets may now
    # have produced outputs under OLDROOT; revalidate ownership, not emptiness.
    current = bridge.validate_supervisor_handoff(a['old_supervisor_handoff'])
    require(expected.get('kind') == 'overnight_supervisor_zero_acquisition_handoff_v1'
            and expected.get('root_review_approved') is True,
            'Root-reviewed zero-acquisition supervisor handoff required')
    require(all(expected.get(key) == current.get(key) for key in ('launch', 'authorization', 'status')),
            'Old supervisor source/status changed after zero-acquisition handoff')
    require(current['stopped_process']['alive'] is False and current['owner_lock_free'] is True,
            'Old supervisor must be closed before continuation')
    return bridge.zero_metadata_waiter_handoff(a['old_metadata_authorization'], a['old_metadata_launch'])


def derive_preparation_roots(base):
    result = dict(base)
    result['additional_preparation_roots'] = sorted(set(base['additional_preparation_roots']) |
        {str(COMMON), str(COMMON.parent / 'common_input_qualification_20261209_r01'), str(OLDROOT), str(ROOT)})
    return result


def prepare(a):
    bridge = load(checked(a['sources']['bridge']), '_qualified_metadata_bridge')
    certificate = bridge.validate_certificate(a['bridge_certificate'], force_deep=True)
    require(certificate['new_completion'] == bridge.identity(bridge.NEW_OUTPUT / 'completion.json'),
            'Exact actual r02 numerical acceptance required')
    outcome = zero_handoffs(a, bridge)
    base = read(checked(a['old_metadata_authorization']))
    unused_inventory(base)
    base = derive_preparation_roots(base)
    worker = load(checked(a['sources']['worker']), '_qualified_metadata_original_worker')
    auditor = worker.module(worker.checked(base['resource_auditor']), '_qualified_metadata_original_resource')
    resources = bridge.resource_adapter(a['bridge_certificate'])
    supervisor = load(checked(a['sources']['supervisor']), '_qualified_metadata_original_supervisor')
    return dict(bridge=bridge, certificate=certificate, outcome=outcome, base=base,
                worker=worker, auditor=auditor, resources=resources, supervisor=supervisor)


def settlement(prepared):
    older = prepared['worker'].partial_settlement(prepared['base']['partial_index_support'], prepared['auditor'])
    if older is None:
        return None
    proof = prepared['bridge'].validate_certificate(prepared['authority']['bridge_certificate'])
    return dict(base=prepared['base'], worker=prepared['worker'], older=older,
                terminal=proof['new_completion'], settled=proof['parent_ledger'], outcome=prepared['outcome'])


def older_progress(base):
    path = Path(base['partial_index_support']['runtime']) / 'progress.json'
    if not path.exists():
        return dict(status='UNKNOWN')
    require(path.stat().st_size <= 16384, 'Compact older-index status required')
    value = read(path)
    keys = ('status', 'phase', 'visited_tasks', 'total_tasks', 'complete_origins', 'updated_at_utc')
    return {key: value[key] for key in keys if key in value}


def local_bytes():
    roots = [ROOT / 'metadata_continuation_r01', ROOT / 'metadata_handoff_r01']
    total = sum(p.stat().st_size for root in roots if root.exists() for p in root.rglob('*') if p.is_file())
    marker = ROOT / 'metadata_continuation.used.json'
    return total + (marker.stat().st_size if marker.exists() else 0)


def report_admission(resources, incoming):
    snapshot = resources.resource_snapshot(ROOT)
    decision = resources.admit_report(snapshot, incoming)
    require(decision['allowed'], 'Shared report resource limit reached')
    return snapshot


def save(path, value, resources, *, replace=False, maximum=16384):
    path = Path(path)
    require(path.is_absolute() and (ROOT / 'metadata_continuation_r01' in path.parents
            or ROOT / 'metadata_handoff_r01' in path.parents or path == ROOT / 'metadata_continuation.used.json'),
            'Local metadata-control output only')
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    require(len(raw) <= min(maximum, 65536) and local_bytes() + len(raw) <= CONTROL_CAP,
            'Metadata-control128KiB cap or bounded document exceeded')
    report_admission(resources, len(raw) + 4096)
    pending = path.with_name(path.name + '.pending') if replace else path
    with pending.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if replace:
        pending.replace(path)
    return identity(path)


@contextmanager
def packet_owner(path=ROOT / '.packet.owner.lock'):
    with Path(path).open('a') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def run_sample(a, prepared, ready):
    private = prepared['supervisor']
    resources = prepared['resources']
    private.ROOT = ROOT
    private.REVIEW = REVIEW
    def guard(_authority, incoming=0):
        require(now() < FINAL, 'Finite metadata packet authority expired')
        prepared['bridge'].validate_certificate(a['bridge_certificate'])
        snapshot = resources.resource_snapshot(ROOT, force_deep=True)
        decision = resources.admit_follow_on(snapshot, incoming)
        require(decision['allowed'], 'Shared metadata acquisition admission refused')
        require(now() < FINAL, 'Finite metadata packet authority expired after guard')
        return decision
    private.packet_guard = guard
    private.save = lambda path, value, **kw: save(path, value, resources, **kw)
    original_invoke = private.invoke
    def invoke(command, log, *, seconds, **kw):
        require(now() < REVIEW and (FINAL-now()).total_seconds() > seconds+30,
                'Finite review/deadline reached before metadata child launch')
        return original_invoke(command, log, seconds=seconds, **kw)
    private.invoke = invoke
    # The original metadata_authority, run_metadata and bounded invoke functions
    # execute unchanged. Only private runtime/report/resource adapters differ.
    require(now() < REVIEW, 'No new metadata pilot after supervisory review bound')
    zero_handoffs(a, prepared['bridge'])
    unused_inventory(prepared['base'])
    return private.run_metadata(a, ready, resources)


def execute(authority_path, *, sleeper=time.sleep):
    a = validate(authority_path)
    p = prepare(a)
    p['authority'] = a
    output = ROOT / 'metadata_continuation_r01'
    marker = ROOT / 'metadata_continuation.used.json'
    require(not output.exists() and not marker.exists(), 'Metadata continuation is single use')
    report_admission(p['resources'], 16384)
    output.mkdir()
    with (output / '.owner.lock').open('a') as owner:
        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        save(marker, dict(authority=identity(authority_path), source=a['source'], started_utc=now().isoformat()), p['resources'])
        result = dict(kind='qualified_metadata_continuation_result_v1', status='WAITING_OLDER_SETTLEMENT',
                      authority=identity(authority_path), bridge_certificate=a['bridge_certificate'],
                      registered_historical_metadata_parents=960, maximum_sample_parents=9,
                      maximum_sample_attempts=18, older_index_tasks_are_a_separate_inventory=True, **FLAGS)
        while True:
            if now() >= FINAL:
                result.update(status='HOLD_FINITE_DEADLINE', reason='Local closure only; no new metadata child')
                break
            if now() >= REVIEW:
                result.update(status='HOLD_SUPERVISORY_REVIEW_BOUND',
                              reason='No settled eligible sample before review; no existing controller stopped')
                break
            try:
                ready = settlement(p)
                if ready is not None:
                    with packet_owner():
                        # Recheck under the same packet lock as immediate pilots.
                        ready = settlement(p)
                        require(ready is not None, 'Older settlement changed before sample')
                        sample = run_sample(a, p, ready)
                        result.update(status=read(checked(sample))['status'], sample_receipt=sample,
                                      full_historical_metadata_complete=False)
                        break
                result['older_index_progress'] = older_progress(p['base'])
                result['status'] = 'WAITING_OLDER_SETTLEMENT'
            except BlockingIOError:
                result['status'] = 'WAITING_SHARED_PACKET_OWNER'
            except (ValueError, OSError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
                result.update(status='HOLD', reason=dict(type=type(error).__name__, message=str(error)[:512]))
                break
            result['updated_utc'] = now().isoformat()
            save(output / 'status.json', result, p['resources'], replace=True, maximum=4096)
            seconds = min(300, max(0, (REVIEW-now()).total_seconds()), max(0, (FINAL-now()).total_seconds()))
            if seconds:
                sleeper(seconds)
        result['finished_utc'] = now().isoformat()
        receipt = save(output / 'receipt.json', result, p['resources'], maximum=8192)
        return dict(status=result['status'], receipt=receipt)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorization', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(execute(args.authorization)))
