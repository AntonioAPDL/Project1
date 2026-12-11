"""Isolated handoff checks: simulated HTTP bytes, no provider or active writes."""
from collections import Counter
import copy
from datetime import datetime, timezone, timedelta
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2]/'scripts/prepare_gefs_metadata_handoff.py'
spec = importlib.util.spec_from_file_location('gefs_handoff_tests', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket.socket, 'connect', lambda *a, **k: pytest.fail('No provider connection allowed'))


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(m.canonical(value)+b'\n')
    return m.identity(path)


def events(method='HEAD', url='https://noaa-gefs-pds.s3.amazonaws.com/example', key='1'):
    base = dict(request_id=key, at_utc='2026-12-11T23:05:00+00:00')
    return [dict(base, event='metadata_request', method=method, url=url,
                 body_reservation=0 if method == 'HEAD' else 131072, header_reservation=16384),
            dict(base, event='metadata_header_charge', observed_bytes=10, uncertain_bytes=0),
            dict(base, event='metadata_response', status=200, headers={}),
            dict(base, event='metadata_settled')]


def ledger(path, rows, tail=b''):
    path.write_bytes(b''.join(m.canonical(row)+b'\n' for row in rows)+tail)


def test_live_snapshot_keeps_inflight_and_partial_line(tmp_path):
    path = tmp_path/'ledger'
    rows = events()+events(url='https://noaa-gefs-pds.s3.amazonaws.com/next', key='2')[:2]
    ledger(path, rows, b'{"event":')
    result = m.ledger_snapshot(path)
    assert (result['requests'], result['settled'], result['pending']) == (2, 1, 1)
    assert result['trailing_partial_line'] is True and result['header_bytes'] == 20
    assert result['complete_prefix_sha256'] == hashlib.sha256(path.read_bytes()[:-9]).hexdigest()


@pytest.mark.parametrize('mutation', ['duplicate', 'settle', 'bad_charge', 'bad_json'])
def test_live_snapshot_refuses_malformed_complete_records(tmp_path, mutation):
    rows = events()
    if mutation == 'duplicate':
        rows += events(key='2')
    elif mutation == 'settle':
        rows = rows[:2]+rows[-1:]
    elif mutation == 'bad_charge':
        rows[1]['observed_bytes'] = True
    path = tmp_path/'ledger'
    ledger(path, rows)
    if mutation == 'bad_json':
        path.write_bytes(b'{"event":"a","event":"b"}\n')
    with pytest.raises(ValueError):
        m.ledger_snapshot(path)


@pytest.mark.parametrize('mutation', ['symlink', 'hardlink', 'changed_ref', 'too_large', 'nonfinite', 'duplicate_key'])
def test_strict_bounded_evidence(tmp_path, mutation):
    path = tmp_path/'input'
    ref = put(path, {'a': 1})
    if mutation == 'symlink':
        target = tmp_path/'real'
        path.rename(target)
        path.symlink_to(target)
    elif mutation == 'hardlink':
        os.link(path, tmp_path/'alias')
    elif mutation == 'changed_ref':
        path.write_bytes(b'new')
    elif mutation == 'too_large':
        ref['bytes'] = 10*m.MIB
    elif mutation == 'nonfinite':
        path.write_bytes(b'{"a":NaN}')
        ref = m.identity(path)
    elif mutation == 'duplicate_key':
        path.write_bytes(b'{"a":1,"a":2}')
        ref = m.identity(path)
    with pytest.raises(ValueError):
        m.parse(m.bound(ref))


def test_streamed_counts_digest_matches_original_algorithm():
    values = Counter({'z': 2, 'a': 1, '\u03b3': 0})
    expected = hashlib.sha256()
    for key in sorted(values):
        expected.update(key.encode()+b'\0'+str(values[key]).encode()+b'\0')
    assert m.counts_digest(values) == expected.hexdigest()


@pytest.fixture(scope='module')
def actual():
    # Read-only small authoritative inputs; no running output or tree scan.
    return m.context()


def test_actual_context_has_no_expired_live_admission_dependency(actual, monkeypatch):
    monkeypatch.setattr(actual.a, 'now', lambda: datetime(2030, 1, 1, tzinfo=timezone.utc))
    monkeypatch.setattr(actual.c, 'validate', lambda *a, **k: pytest.fail('No live admission for historical inputs'))
    ctx = m.context()
    assert ctx.manifest['counts']['remaining_parents'] == 951


def test_actual_residual_scope_is_derived(actual):
    worker = actual.c.load(actual.producer['sources']['worker'], '_scope_handoff_test_worker')
    selected = actual.c.mixed_order(actual.manifest['remaining_rows'])[:128]
    keys = {row['task']['source_key'] for row in selected}
    result = m.scope(actual.manifest, keys, worker, Counter(), set())
    assert (result['remaining_parents'], result['HEADs'], result['index_GETs']) == (823, 823, 819)
    assert result['remaining_queries'] == 1642
    assert result['modes'] == {'both_missing': 819, 'HEAD_only_missing': 4}
    assert result['additional_body_reservation_bytes'] == 107347968
    assert result['additional_header_reservation_bytes'] == 26902528


@pytest.mark.parametrize('kind', ['previously_spent', 'exhausted', 'boolean_count', 'wrong_done', 'duplicate_task'])
def test_remaining_scope_refuses_invalid_domains(actual, kind):
    worker = actual.c.load(actual.producer['sources']['worker'], '_scope_handoff_refusal_worker')
    manifest = copy.deepcopy(actual.manifest)
    selected = actual.c.mixed_order(manifest['remaining_rows'])[:128]
    keys = {row['task']['source_key'] for row in selected}
    row = next(row for row in manifest['remaining_rows'] if row['task']['source_key'] not in keys)
    key = worker.exact('HEAD', row['task']['url'])
    history, spent = Counter(), set()
    if kind == 'previously_spent': spent.add(key)
    elif kind == 'exhausted': history[key] = 2
    elif kind == 'boolean_count': history[key] = True
    elif kind == 'wrong_done': keys.pop()
    else: manifest['remaining_rows'][-1] = manifest['remaining_rows'][-2]
    with pytest.raises(ValueError):
        m.scope(manifest, keys, worker, history, spent)


@pytest.fixture
def captured(tmp_path, monkeypatch, actual, request):
    """Full128 actual task definitions;244 entirely local simulated HTTP responses."""
    a, c = actual.a, actual.c
    p, manifest, grant, plan = (copy.deepcopy(value) for value in
                                (actual.producer, actual.manifest, actual.grant, actual.plan))
    metadata = tmp_path/'metadata'
    output = metadata/'run=third'
    output.mkdir(parents=True)
    (output/'parents').mkdir()
    (output/'indexes').mkdir()
    (output/'requests.jsonl').touch()
    control = tmp_path/'control'
    control.mkdir()
    monkeypatch.setattr(a, 'OUTPUT', output)
    monkeypatch.setattr(a, 'CONTROL', control)
    monkeypatch.setattr(a, 'CERTIFICATE', control/'acceptance.json')
    monkeypatch.setattr(os, 'fsync', lambda fd: None)
    worker = c.load(p['sources']['worker'], '_handoff_fixture_worker')
    selector = c.load(p['sources']['selector'], '_handoff_fixture_selector')
    compatibility = c.role_module(p)
    adapter = c.load(p['sources']['legacy_adapter'], '_handoff_fixture_adapter')
    diag = c.old_role(p).legacy().diagnosis
    rows = c.mixed_order(manifest['remaining_rows'])[:128]
    responses = {}
    for row in rows:
        raw = c.checked(row['index_payload']).read_bytes() if row['index_payload'] else diag.fixture_index(row['task'])
        url = row['task']['url']
        if row['parent'] is None:
            size = max(int(line.split(b':', 2)[1]) for line in raw.splitlines())+1024*1024 if row['index_payload'] else 150
            responses['HEAD', url] = diag.http_fixture(b'', size)
        if row['index_payload'] is None:
            responses['GET', url+'.idx'] = diag.http_fixture(raw, len(raw)).replace(
                b'"offline-fixture"', ('"'+hashlib.md5(raw).hexdigest()+'"').encode())
    inherited = dict(attempts=10, body_bytes=26033, header_bytes=3980, attempt_keys=set())
    budget = c.one_pass_budget(worker, c.query_domain(rows), output, Counter(), inherited,
                              lambda incoming=0: None, 244, c.time.monotonic()+60)
    transport = diag.fixture_transport(worker, responses)
    proxy = c.CompatibleWorker(worker, compatibility)
    refs = {row['task']['source_key']: adapter.capture_parent(proxy, selector, row, output, budget,
                                                            transport, lambda incoming=0: None) for row in rows}
    hold = bool(getattr(request, 'param', False))
    log = output/'requests.jsonl'
    records = [json.loads(line) for line in log.read_text().splitlines()]
    for record in records:
        record['at_utc'] = '2026-12-12T00:05:00+00:00' if hold else '2026-12-11T23:05:00+00:00'
    ledger(log, records)
    receipt = c.receipt_value(p, grant, Path(plan['production_authority']['path']), budget, inherited, refs,
                              'HOLD' if hold else 'phase_complete', plan['only_permitted_HOLD_error'] if hold else None, {})
    phase = put(output/'receipt.json', receipt)
    # Independently tested original-parent/observer closure is represented by
    # exact private fixture references; science/ledger audit remains real.
    parent = put(control/'parent.json', {'status': receipt['status']})
    outer = put(control/'outer.json', {'exit_code': 2 if hold else 0})
    original = dict(phase_status=receipt['status'], phase_error=receipt['error'],
                    parent_status='HOLD_INDEPENDENT_REVIEW' if hold else 'BOUNDED_METADATA_COMPLETE',
                    outer_exit_code=2 if hold else 0, phase_receipt=phase, parent_receipt=parent,
                    outer_exit=outer, all_original_receipts_preserved=True)
    monkeypatch.setattr(a, 'closed_original_status', lambda plan, receipt: original)
    monkeypatch.setattr(a, 'closed_producers', lambda plan: {'all_closed': True})
    monkeypatch.setattr(a, 'evidence_refs', lambda *args: [phase, parent, outer, m.identity(log),
        *refs.values(), *[m.parse(m.bound(ref))['index_payload'] for ref in refs.values()]])
    prior_runs = []
    prior_counter = Counter()
    for index, run in enumerate(manifest['prior_runs']):
        path = metadata/('run=prior%d'%index)
        path.mkdir()
        old_log = path/'requests.jsonl'
        old_log.write_bytes(m.bound(run['ledger']))
        old_receipt = path/'receipt.json'
        old_receipt.write_bytes(m.bound(run['receipt']))
        prior_runs.append(dict(directory=str(path), ledger=m.identity(old_log), receipt=m.identity(old_receipt)))
        prior_counter.update(worker.request_events(old_log.read_bytes()))
    completed = {key: {} for key in manifest['sample']['completed_keys']}
    manifest['prior_runs'] = p['prior_runs'] = prior_runs
    native = tmp_path/'native_ancestry.jsonl'
    ledger(native, [dict(event='request', method='GET', url='https://noaa-gefs-pds.s3.amazonaws.com/older',
                         byte_start=0, byte_end=100)])
    ancestry = [dict(identity=m.identity(native), prefix=False)]
    base = worker.ancestry_counts(ancestry)
    base.update(prior_counter)
    manifest['ancestry'] = dict(ledger_refs=ancestry, full_replayed_key_count=len(base),
                                full_replayed_attempts=sum(base.values()), full_counts_sha256=m.counts_digest(base))
    manifest['closed_evidence'] = [m.identity(native)]
    old = c.manifest_module(p)
    old_proxy = SimpleNamespace(CONTROL=old.CONTROL,
        closed_sample=lambda *args: (prior_runs, completed, []))
    monkeypatch.setattr(c, 'manifest_module', lambda p: old_proxy)
    proof = a.audit_records(p, rows, refs, log, a.REVIEW, a.EXPIRY)
    diagnosis = dict(status='REJECTED_ONLY_BY_LEGACY_REVIEW', error_type='ValueError',
                     error='Metadata request outside prospective UTC clock',
                     review_utc='2026-12-12T00:00:00+00:00') if hold else dict(
                         status='PASS', review_utc='2026-12-12T00:00:00+00:00')
    cert = dict(kind='gefs_closed_metadata_clock_acceptance_certificate_v1',
                status='ACCEPTED_UNDER_ORIGINAL_PRODUCTION_GRANT', source=m.ACCEPTANCE,
                acceptance_authority=m.AUTHORITY, acceptance_plan=actual.auth['plan'],
                production_authority=plan['production_authority'], production_plan=plan['production_plan'],
                finished_utc='2026-12-12T00:15:00+00:00', actual_review_utc=a.REVIEW.isoformat(),
                original_resource_expiry_utc=a.EXPIRY.isoformat(), original_status=original,
                original_HOLD_rewritten=False, old_parser_or_controller_mutated=False,
                original_ledger=m.identity(log), evidence_closure=a.evidence_digest(a.evidence_refs()),
                independent_audit=proof, old_parser_diagnosis=diagnosis,
                verified_new_parents=128, verified_new_queries=244, cumulative_metadata_queries=254,
                total_verified_parents=137, remaining_parents=823, remaining_missing_queries=1642,
                verifier_process=dict(pid=99999999, start_ticks=1,
                    argv=[grant['python_executable'], '-B', m.ACCEPTANCE['path'], '--authority', m.AUTHORITY['path'], '--wait'],
                    exists=True, alive=True), **a.FLAGS)
    put(a.CERTIFICATE, cert)
    ctx = SimpleNamespace(a=a, c=c, auth=actual.auth, plan=plan, grant=grant, producer=p, manifest=manifest)
    monkeypatch.setattr(m, 'context', lambda: ctx)
    return SimpleNamespace(ctx=ctx, cert=cert, receipt=receipt, log=log, refs=refs,
                           output=output, control=control, hold=hold)


@pytest.mark.parametrize('captured', [False, True], indirect=True)
def test_full128_simulated_normal_and_clock_hold_handoffs(captured, monkeypatch):
    f = captured
    # Historical reporting remains valid after the production grant expires.
    monkeypatch.setattr(m, 'now', lambda: datetime(2030, 1, 1, tzinfo=timezone.utc))
    before = (f.output/'receipt.json').read_bytes()
    result = m.prepare()
    assert result['status'] == 'PREPARED_NOT_AUTHORIZED'
    assert result['inherited_costs']['attempts'] == 254 and result['total_verified_parents'] == 137
    assert result['remaining']['remaining_queries'] == 1642 and result['discretionary_retry_capacity'] == 0
    assert result['accepted_derivative_receipt_required'] is f.hold
    assert result['worker_prior_ready'] is False and result['future_production_window'] is None
    assert len(m.canonical(result)) < 128*1024
    assert (f.output/'receipt.json').read_bytes() == before


@pytest.mark.parametrize('field,value', [('remaining_parents', 822), ('cumulative_metadata_queries', 0),
    ('source_adopted', 0), ('original_HOLD_rewritten', True), ('actual_review_utc', '2030-01-01T00:00:00+00:00')])
def test_certificate_mutations_refuse(captured, field, value):
    f = captured
    put(f.ctx.a.CERTIFICATE, dict(f.cert, **{field: value}))
    with pytest.raises(ValueError): m.prepare()


def test_contradictory_original_clock_diagnosis_refuses(captured):
    f = captured
    f.cert['old_parser_diagnosis']['status'] = 'REJECTED_ONLY_BY_LEGACY_REVIEW'
    put(f.ctx.a.CERTIFICATE, f.cert)
    with pytest.raises(ValueError, match='clock diagnosis'): m.prepare()


@pytest.mark.parametrize('kind', ['active', 'no_certificate', 'partial', 'counter', 'worker_flag', 'extra_ledger', 'science'])
def test_closed_handoff_refuses_incomplete_or_inconsistent_evidence(captured, monkeypatch, kind):
    f = captured
    if kind == 'active': monkeypatch.setattr(f.ctx.a, 'closed_producers', lambda p: {'all_closed': False})
    elif kind == 'no_certificate': f.ctx.a.CERTIFICATE.unlink()
    elif kind == 'partial': f.receipt['parent_results'].pop(next(iter(f.refs))); put(f.output/'receipt.json', f.receipt)
    elif kind == 'counter': f.receipt['cumulative_metadata_attempts'] = 0; put(f.output/'receipt.json', f.receipt)
    elif kind == 'worker_flag': f.receipt['source_editions_qualified'] = True; put(f.output/'receipt.json', f.receipt)
    elif kind == 'extra_ledger':
        path = f.output.parent/'unexpected'
        path.mkdir()
        (path/'requests.jsonl').write_bytes(b'')
    elif kind == 'science':
        path = Path(next(iter(f.refs.values()))['path'])
        value = json.loads(path.read_text())
        value['ranges'][0]['end'] += 1
        put(path, value)
    with pytest.raises(ValueError): m.prepare()


def test_watcher_never_prepares_while_active(monkeypatch):
    clock = [datetime(2026, 12, 11, 23, tzinfo=timezone.utc)]
    monkeypatch.setattr(m, 'now', lambda: clock[0])
    monkeypatch.setattr(m, 'context', lambda: None)
    monkeypatch.setattr(m, 'observe', lambda _: dict(status='ACTIVE', closed_producers={'all_closed': False}))
    monkeypatch.setattr(m, 'prepare', lambda: pytest.fail('Cannot prepare while active'))
    monkeypatch.setattr(m.time, 'sleep', lambda seconds: clock.__setitem__(0, clock[0]+timedelta(seconds=seconds)))
    with pytest.raises(TimeoutError): m.watch(until=clock[0]+timedelta(seconds=30))


def test_acceptance_writer_pid_reuse_and_live_argv(actual, monkeypatch):
    ctx = actual
    expected = [ctx.grant['python_executable'], '-B', m.ACCEPTANCE['path'], '--authority', m.AUTHORITY['path'], '--wait']
    cert = dict(verifier_process=dict(pid=5, start_ticks=10, argv=expected, exists=True, alive=True))
    monkeypatch.setattr(ctx.c, 'process_identity', lambda pid: dict(alive=True, start_ticks=11, argv=['new']))
    assert m.certificate_writer_closed(ctx, cert) is True
    monkeypatch.setattr(ctx.c, 'process_identity', lambda pid: dict(alive=True, start_ticks=10, argv=expected))
    assert m.certificate_writer_closed(ctx, cert) is False
    monkeypatch.setattr(ctx.c, 'process_identity', lambda pid: dict(alive=True, start_ticks=10, argv=['wrong']))
    with pytest.raises(ValueError): m.certificate_writer_closed(ctx, cert)


def test_live_snapshot_checks_admitted_domain_and_same_snapshot_prefix(tmp_path):
    path = tmp_path/'ledger'
    rows = events()
    ledger(path, rows)
    prefix = dict(path=str(path), prefix_bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    domain = {('HEAD', rows[0]['url'])}
    clock = dict(review=datetime(2026, 12, 12, 1, 30, tzinfo=timezone.utc),
                 expiry=datetime(2026, 12, 12, 2, tzinfo=timezone.utc))
    with path.open('ab') as stream:
        stream.write(m.canonical(events(url='https://noaa-gefs-pds.s3.amazonaws.com/next', key='2')[0])+b'\n')
    domain.add(('HEAD', 'https://noaa-gefs-pds.s3.amazonaws.com/next'))
    assert m.ledger_snapshot(path, domain=domain, checkpoint=prefix, **clock)['pending'] == 1
    with pytest.raises(ValueError, match='admitted metadata domain'):
        m.ledger_snapshot(path, domain=set(), **clock)
    prefix['sha256'] = '0'*64
    with pytest.raises(ValueError, match='ledger prefix changed'):
        m.ledger_snapshot(path, domain=domain, checkpoint=prefix, **clock)


def test_rebound_ranged_query_alias_refuses(captured):
    f = captured
    records = [json.loads(line) for line in f.log.read_text().splitlines()]
    next(row for row in records if row['event'] == 'metadata_request').update(byte_start=0, byte_end=100)
    ledger(f.log, records)
    f.receipt['ledger'] = m.identity(f.log)
    ref = put(f.output/'receipt.json', f.receipt)
    f.cert['original_status']['phase_receipt'].update(ref)
    f.cert['original_ledger'] = f.receipt['ledger']
    a, c, p = f.ctx.a, f.ctx.c, f.ctx.producer
    selected = c.mixed_order(f.ctx.manifest['remaining_rows'])[:128]
    f.cert['independent_audit'] = a.audit_records(p, selected, f.refs, f.log, a.REVIEW, a.EXPIRY)
    f.cert['evidence_closure'] = a.evidence_digest(a.evidence_refs())
    put(a.CERTIFICATE, f.cert)
    with pytest.raises(ValueError, match='ranged query alias'): m.prepare()


def test_changed_full_ancestry_digest_refuses(captured):
    captured.ctx.manifest['ancestry']['full_counts_sha256'] = '0'*64
    with pytest.raises(ValueError, match='lifetime ancestry'): m.prepare()


def test_active_acceptance_writer_refuses(captured, monkeypatch):
    f = captured
    original = f.ctx.c.process_identity
    witness = f.cert['verifier_process']
    monkeypatch.setattr(f.ctx.c, 'process_identity', lambda pid: witness if pid == witness['pid'] else original(pid))
    with pytest.raises(ValueError, match='writer is still closing'): m.prepare()


def test_cli_has_no_filesystem_mutation_or_network_path():
    # Run the actual lightweight status branch in a disposable process with
    # mutations forbidden at the Python audit layer before module import.
    code = '''
import sys,os,importlib.util
def audit(event,args):
 if event == 'open' and isinstance(args[2],int) and args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC):
  raise AssertionError('write open forbidden')
 if event in ('os.mkdir','os.remove','os.rename','os.symlink','os.link','socket.connect','socket.getaddrinfo'):
  raise AssertionError('mutation or network forbidden')
sys.addaudithook(audit)
s=importlib.util.spec_from_file_location('readonly_handoff',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
m.main(['--status'])
'''
    result = subprocess.run([sys.executable, '-B', '-c', code, str(SOURCE)], capture_output=True, timeout=15,
                            env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    assert result.returncode == 0, result.stderr.decode()
    assert json.loads(result.stdout)['execution_authorized'] is False
