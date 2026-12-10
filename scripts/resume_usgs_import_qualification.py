#!/usr/bin/env python3
"""One zero-attempt import repair; preserve the original USGS GET allowance."""
from contextlib import contextmanager
from datetime import datetime, timezone
import argparse
import fcntl
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import sys

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE / 'terminal_reconciliation_20261210_r01'
OLD = BASE / 'overnight_input_preparation_20261210_r01'
KIND = 'usgs_zero_attempt_import_repair_authorization_v1'
FINAL = '2026-12-11T20:00:00+00:00'
NAMES = ('prepare_usgs_utc_history_pilot', 'qualify_usgs_modern_overlap',
         'qualify_usgs_utc_daily', 'audit_usgs_qualifier_policy', 'expand_usgs_utc_coverage')
FLAGS = dict(source_adopted=False, fitting_authorized=False, model_fits_started=0,
             full_history_acquisition_authorized=False, new_attempt_allowance=False,
             previous_attempts=0, existing_processes_signalled=0, automatic_restarts=0)


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    p = Path(path)
    need(p.is_absolute() and p.is_file() and not p.is_symlink(), 'Absolute regular binding required')
    h = hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(65536), b''):
            h.update(block)
    return dict(path=str(p), bytes=p.stat().st_size, sha256=h.hexdigest())


def checked(ref):
    need(identity(ref['path']) == ref, 'Bound import-repair evidence changed')
    return Path(ref['path'])


def read(path):
    p = Path(path)
    need(p.stat().st_size <= 65536, 'Compact import-repair evidence required')
    return json.loads(p.read_bytes())


def load(path, name):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


def open_deadline(value=FINAL):
    need(value == FINAL and datetime.now(timezone.utc) < datetime.fromisoformat(value), 'Original finite USGS expiry required')


def failed_bindings():
    return {key: identity(ROOT / name) for key, name in
            [('log', 'usgs.child.log'), ('outcome', 'usgs.outcome.json'), ('started', 'usgs.started.json')]}


def zero_attempt_failure(refs, task):
    for ref in refs.values():
        checked(ref)
    need(refs['log']['bytes'] <= 4096, 'Original failed log must remain bounded')
    log = Path(refs['log']['path']).read_text()
    outcome, started = read(refs['outcome']['path']), read(refs['started']['path'])
    need(log.startswith('Traceback (most recent call last):') and
         log.rstrip().endswith("ModuleNotFoundError: No module named 'qualify_usgs_modern_overlap'") and
         'import qualify_usgs_modern_overlap as modern' in log and task['source']['path'] in log,
         'Only the observed pre-execute import failure may be repaired')
    need(outcome.get('kind') == 'terminal_reconciliation_packet_outcome_v1' and outcome.get('task') == 'usgs'
         and outcome.get('returncode') == 1 and outcome.get('status') == 'HOLD_PACKET_RESULT'
         and outcome.get('execution_closed') is False and outcome.get('receipt') is None
         and outcome.get('packet_status') is None and outcome.get('source_adopted') is False
         and outcome.get('model_fits_started') == 0,
         'Exact closed import failure with no gauge receipt required')
    need(started.get('task') == 'usgs' and started.get('plan') == task['plan']
         and started.get('authorization') == task['authorization'], 'Original failed launch scope differs')
    need(not (OLD / 'usgs_month_r01').exists() and not (OLD / 'usgs_month.used.json').exists()
         and not (ROOT / 'usgs.closed_replay.json').exists(),
         'Any gauge acquisition, used marker or readback requires scoped accounting; never reset')


def make_child_authorization():
    packets = read(ROOT / 'packets.authorization.json')
    task = packets['tasks']['usgs']
    zero_attempt_failure(failed_bindings(), task)
    old = read(checked(task['authorization']))
    return dict(old, import_repair_parent_authorization=task['authorization'],
                import_repair_source=identity(Path(__file__).resolve()), import_repair_failed_evidence=failed_bindings())


def make_authority(child_authorization):
    packets_ref = identity(ROOT / 'packets.authorization.json')
    packets = read(packets_ref['path'])
    task = packets['tasks']['usgs']
    zero_attempt_failure(failed_bindings(), task)
    need(read(checked(child_authorization)) == make_child_authorization(), 'Derived authority may change only explicit import provenance')
    old = read(checked(task['authorization']))
    need(old['maximum_retained_bytes'] == 512*1024 and old['limits']['attempts'] == 1
         and old['limits']['body_wire_bytes'] == 2*1024**2 and old['limits']['execution_seconds'] == 180
         and old['maximum_full_history_gets'] == 0 and old['expires_utc'] == FINAL,
         'The original bounded one-GET allowance must remain unchanged')
    return dict(kind=KIND, root_review_approved=True, source=identity(Path(__file__).resolve()),
                runtime=str(ROOT), packets_authorization=packets_ref, runner=packets['source'],
                invoke_source=packets['invoke_source'], child_authorization=child_authorization,
                failed_evidence=failed_bindings(), original_task=task, qualified_sources=old['source_bindings'],
                expires_utc=FINAL, seconds=205, retained_cap=512*1024, **FLAGS)


def validate(path):
    a = read(path)
    need(a.get('kind') == KIND and a.get('root_review_approved') is True and a.get('runtime') == str(ROOT), 'Root-bound import repair required')
    open_deadline(a['expires_utc'])
    need(a == make_authority(a['child_authorization']), 'Exact single-use import repair authority required')
    return dict(a, _authorization_path=str(Path(path).resolve()))


@contextmanager
def qualified_imports(refs):
    need(len(refs) == 5 and {Path(r['path']).stem for r in refs} == set(NAMES), 'Exact five-file qualified import closure required')
    by_name = {Path(r['path']).stem: r for r in refs}
    parents = {str(checked(r).parent) for r in refs}
    need(len(parents) == 1, 'One bound old helper folder required')
    for name in NAMES:
        need(name not in sys.modules, 'Existing USGS module could shadow the qualified import: ' + name)
    old_path = list(sys.path)
    try:
        sys.path.insert(0, parents.pop())
        for name in NAMES[1:]:
            importlib.import_module(name)
        for name in NAMES[1:]:
            need(name in sys.modules and identity(Path(sys.modules[name].__file__).resolve()) == by_name[name],
                 'Imported helper differs from its qualified source')
        yield
        for ref in refs:
            checked(ref)
    finally:
        sys.path[:] = old_path
        for name in NAMES:
            sys.modules.pop(name, None)


def task_context(packets, child_authorization):
    context = json.loads(json.dumps(packets))
    context['tasks']['usgs']['authorization'] = child_authorization
    return context


def child(a):
    runner = load(checked(a['runner']), '_usgs_import_repair_frozen_runner')
    packets = runner.validate(checked(a['packets_authorization']))
    zero_attempt_failure(a['failed_evidence'], a['original_task'])
    derived = read(checked(a['child_authorization']))
    need(derived == make_child_authorization(), 'Derived gauge context changed')
    context = task_context(packets, a['child_authorization'])
    with qualified_imports(a['qualified_sources']):
        open_deadline(a['expires_utc'])
        marker = read(ROOT / 'usgs_import_r02.started.json')
        need(marker.get('authority') == identity(a['_authorization_path']) and marker.get('source') == a['source'],
             'Bound parent import-repair launch required')
        save(ROOT / 'usgs_import_r02.child.used.json', dict(authority=identity(a['_authorization_path']), **FLAGS))
        return runner.child(context, 'usgs')


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    need(len(raw) <= 16384, 'Compact import-repair output required')
    with Path(path).open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return identity(path)


def run(authority_path):
    a = validate(authority_path)
    runner = load(checked(a['runner']), '_usgs_import_repair_parent_runner')
    packets = runner.validate(checked(a['packets_authorization']))
    prefix = ROOT / 'usgs_import_r02'
    paths = {k: prefix.with_name(prefix.name+'.'+k) for k in ('started.json','child.log','outcome.json')}
    with (ROOT / '.packet.owner.lock').open('a+b') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        need(not any(p.exists() for p in paths.values()), 'Import repair executes only once')
        zero_attempt_failure(a['failed_evidence'], a['original_task'])
        runner.guard(packets, a['retained_cap']+32768)
        open_deadline(a['expires_utc'])
        save(paths['started.json'], dict(authority=identity(authority_path), source=a['source'], **FLAGS))
        helper = load(checked(a['invoke_source']), '_usgs_import_repair_original_invoke')
        open_deadline(a['expires_utc'])
        execution = helper.invoke([sys.executable,'-B',str(Path(__file__).resolve()),'--child',
                                   '--authorization',str(authority_path)], paths['child.log'], seconds=a['seconds'])
        receipt_path = OLD / 'usgs_month_r01/receipt.json'
        receipt = read(receipt_path) if receipt_path.exists() else None
        if receipt is not None:
            need(receipt.get('authorization') == a['child_authorization'] and receipt.get('plan') == a['original_task']['plan'],
                 'New gauge receipt must bind the exact derived authority and original plan')
            need(receipt.get('request_attempts', 2) <= 1 and receipt.get('source_adopted') is False
                 and receipt.get('model_fits_started') == 0, 'Original gauge allowance or authority exceeded')
        result = dict(kind='usgs_zero_attempt_import_repair_outcome_v1',
                      status='COMPLETED_SCOPED_PREPARATION' if execution['returncode']==0 and receipt and
                          receipt.get('status')=='DIAGNOSTIC_MONTH_CAPTURED' else 'HOLD_PACKET_RESULT',
                      authority=identity(authority_path), previous_failed_evidence=a['failed_evidence'],
                      receipt=identity(receipt_path) if receipt else None, **execution, **FLAGS)
        runner.guard(packets,16384)
        return save(paths['outcome.json'], result)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--authorization', type=Path, required=True)
    p.add_argument('--child', action='store_true')
    args = p.parse_args()
    if args.child:
        result = child(validate(args.authorization))
    else:
        result = run(args.authorization)
    print(json.dumps(dict(status=result.get('status','CLOSED_OUTCOME'), source_adopted=False, model_fits_started=0)))
