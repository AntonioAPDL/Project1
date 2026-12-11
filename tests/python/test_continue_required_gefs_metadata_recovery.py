"""Prospective metadata fixtures: no provider requests, acquisition or model fits."""
from contextlib import contextmanager
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2]/'scripts/continue_required_gefs_metadata_recovery.py'
sys.path.insert(0,str(SOURCE.parent))
spec = importlib.util.spec_from_file_location('continue_required_metadata_recovery_test', SOURCE)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
ROOT = SOURCE.parents[1]


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(value))
    return m.identity(path)


@pytest.fixture
def planned(tmp_path, monkeypatch):
    control = tmp_path/'control'; control.mkdir()
    monkeypatch.setattr(m, 'CONTROL', control)
    monkeypatch.setattr(m, 'now', lambda: datetime(2026, 12, 11, 19, tzinfo=timezone.utc))
    root_plan = tmp_path/'root_plan.json'; put(root_plan, {'fixture': True})
    retirement = put(tmp_path/'retirement.json', {'unlaunched': True, 'network_requests': 0})
    closed = put(tmp_path/'closed.json', {})
    certificate = put(tmp_path/'certificate.json', dict(status=m.SCOPE_STATUS, retirement=retirement,
        ledger=closed, legacy=dict(global_individual_member_inventory_complete=False, closed_evidence_refs=[closed]),
        numerical=dict(completion=closed,ledger=closed,verification51=closed), required_scope={'first_origin_parents':960}))
    scope = tmp_path/'scope.py'
    scope.write_text('import json\nfrom pathlib import Path\ndef validate_certificate(ref, force_deep=False):\n return json.loads(Path(ref["path"]).read_bytes())\n')
    resource_source = Path(m.read(m.SERVICE_RESOURCE_AUTHORITY)['source']['path'])
    monkeypatch.setattr(m, 'predecessor_boundary', lambda **kwargs: {'fixture_closed_r02': True})
    p = m.prepare(root_plan, resource_source, scope, certificate)
    path = control/'plan.json'; put(path, p)
    authority = m.make_authority(path); put(control/'authority.json', authority)
    return SimpleNamespace(p=p, a=authority, path=path, auth=control/'authority.json', control=control)


def test_exact_new_plan_inherits_caps_and_revises_only_new_cpu_windows(planned, monkeypatch):
    monkeypatch.setattr(socket.socket, 'connect', lambda *args: pytest.fail('No network in preparation'))
    a, p = m.validate(planned.auth)
    assert p['maximum_parents'] == 9 and p['maximum_attempts'] == 18
    assert p['phases'] == dict(pilot=dict(parents=1, attempts=2, seconds=600, outer_seconds=900),
        inventory=dict(parents=8, attempts=16, seconds=1800, outer_seconds=2100))
    assert p['limits']['timeout_seconds'] == 30 and p['limits']['execution_seconds'] == 7200
    assert p['limits']['retained_bytes'] == 24*1024**2 and p['limits']['exact_attempts'] == 2
    assert all(p[k] == v for k, v in m.FLAGS.items())
    assert a['source'] == m.identity(SOURCE)


@pytest.mark.parametrize('key,value', [('root_review_approved', False), ('python_executable', '/wrong/python'),
    ('expires_utc', '2026-12-13T02:00:00+00:00'), ('model_fits_started', False), ('source_adopted', True)])
def test_changed_metadata_authority_cannot_widen_or_renew(planned, key, value):
    put(planned.auth, dict(planned.a, **{key: value}))
    with pytest.raises(ValueError): m.validate(planned.auth)


@pytest.mark.parametrize('key,value', [('maximum_parents', 10), ('maximum_attempts', 20),
    ('phases', {'pilot': {'seconds': 1200}}), ('old_allowances_reset', True)])
def test_changed_plan_limits_cannot_be_rebound(planned, key, value):
    changed = dict(planned.p, **{key: value}); ref = put(planned.path, changed)
    put(planned.auth, dict(planned.a, plan=ref))
    with pytest.raises(ValueError): m.validate(planned.auth)


def test_expired_clock_rejects_work_but_can_validate_cleanup_evidence(planned, monkeypatch):
    monkeypatch.setattr(m, 'now', lambda: m.EXPIRY)
    with pytest.raises(ValueError, match='review/expiry'): m.validate(planned.auth)
    assert m.validate(planned.auth, cleanup=True)[0] == planned.a


def test_changed_partial_certificate_refuses_before_new_http(planned):
    Path(planned.p['closed_partial_certificate']['path']).write_text('{}')
    with pytest.raises(ValueError,match='binding changed'): m.terminal(planned.p)


def test_partial_gate_cannot_be_relabelled_full_inventory(planned):
    certificate = m.read(m.checked(planned.p['closed_partial_certificate']))
    certificate['legacy']['global_individual_member_inventory_complete'] = True
    ref = put(Path(planned.p['closed_partial_certificate']['path']),certificate)
    p = dict(planned.p,closed_partial_certificate=ref)
    with pytest.raises(ValueError,match='relabelled complete'): m.terminal(p)


def test_closed_partial_scope_includes_actual_numerical51_ref_without_inventory_success(planned):
    ready = m.terminal(planned.p)
    assert ready['partial_snapshot']['global_individual_member_inventory_complete'] is False
    assert 'verification51' in ready['numerical']
    assert 'inventory' not in ready and 'index' not in ready


@pytest.fixture
def resource_fixture(tmp_path, monkeypatch):
    base = tmp_path/'runtime'; base.mkdir()
    current, old, meta = base/'new', base/'old', base/'metadata'
    for path in (current, old, meta): path.mkdir()
    for key, value in dict(BASE=base, ROOT=current, OLD_ROOT=old, META=meta).items(): monkeypatch.setattr(m, key, value)
    old_auth = put(base/'old_auth.json', {'additional_preparation_roots': []})
    runtime = base/'producer'; runtime.mkdir()
    candidate = base/'candidate'; candidate.mkdir()
    ancillary = base/'ancillary'; ancillary.mkdir()
    summary = base/'summary'; summary.mkdir()
    additions = sorted([str(current), str(old), str(base/'terminal_reconciliation_20261210_r01')])
    output = meta/'run=required_weather_pilot_r02'
    p = dict(old_authority=old_auth, output_roots={'pilot': str(output)})
    profile = dict(runtime=str(runtime), output_root=str(output), additional_retention_roots=additions,
        additional_ancillary_roots=additions, additional_summary_roots=[], maximum_output_bytes=24*1024**2)
    manifest = {'runtime': str(runtime), 'retention_roots': [str(candidate)]}
    consumer = dict(ancillary_roots=[str(ancillary)], summary_roots=[str(summary)])
    calls = []
    def usage(paths):
        calls.append(list(paths))
        return {'logical_bytes': 0}
    helper = SimpleNamespace(_TRANSACTION={'fixture_owned': True}, guard=lambda *args, **kwargs: {'free_required': 1000},
        CANDIDATE_LIMIT=4*1024**3, DIRECTORY_ALLOWANCE=65536,
        combined_usage=usage, dedup_roots=lambda paths: list(dict.fromkeys(map(Path, paths))),
        measure=lambda path: {'logical_bytes': 0}, shutil=SimpleNamespace(disk_usage=lambda path: SimpleNamespace(free=10**12)))
    monkeypatch.setattr(m, 'resources', lambda p: helper)
    monkeypatch.setattr(m, 'now', lambda: datetime(2026, 12, 11, 19, tzinfo=timezone.utc))
    return SimpleNamespace(p=p, profile=profile, manifest=manifest, consumer=consumer, helper=helper, calls=calls)


def test_metadata_real_guard_keeps_fresh_legacy_caps_and_explicit_separate_roots(resource_fixture):
    f = resource_fixture
    result = m.resource_guard(f.p, f.profile, f.manifest, f.consumer, 4096)
    assert result['status'] == 'ALLOW' and result['free_required'] == 1000+4096+65536
    assert str(m.ROOT) in f.calls[0] and str(m.OLD_ROOT) in f.calls[0]
    assert str(m.ROOT) not in f.calls[1] and str(m.OLD_ROOT) not in f.calls[1]
    assert len(f.calls) == 3


def test_metadata_guard_requires_brief_shared_lock(resource_fixture):
    f = resource_fixture; f.helper._TRANSACTION = None
    with pytest.raises(ValueError, match='Owned brief'): m.resource_guard(f.p, f.profile, f.manifest, f.consumer)


@pytest.mark.parametrize('kind', ['candidate', 'ancillary', 'summary', 'output', 'cumulative'])
def test_metadata_retention_overflow_refused(resource_fixture, kind):
    f = resource_fixture
    original = f.helper.combined_usage
    def combined(paths):
        usage = original(paths)
        index = len(f.calls)-1
        if index == {'candidate': 0, 'ancillary': 1, 'summary': 2}.get(kind):
            usage['logical_bytes'] = {'candidate': 4*1024**3+1, 'ancillary': 64*1024**2+1,
                'summary': 16*1024**2+1}[kind]
        return usage
    f.helper.combined_usage = combined
    if kind in ('output','cumulative'):
        f.helper.measure = lambda path: {'logical_bytes': 24*1024**2+1
            if (kind == 'output' and str(path) == f.profile['output_root']) or (kind == 'cumulative' and path == m.META) else 0}
    with pytest.raises(ValueError): m.resource_guard(f.p, f.profile, f.manifest, f.consumer)


def test_fresh_free_space_check_cannot_be_faked(resource_fixture):
    f = resource_fixture
    f.helper.shutil.disk_usage = lambda path: SimpleNamespace(free=999)
    with pytest.raises(ValueError, match='free-space'): m.resource_guard(f.p, f.profile, f.manifest, f.consumer)


def test_clock_rechecked_after_slow_allocation_scan(resource_fixture, monkeypatch):
    f = resource_fixture
    calls = iter([datetime(2026, 12, 11, 23, 59, tzinfo=timezone.utc)]*2+[m.REVIEW])
    monkeypatch.setattr(m, 'now', lambda: next(calls))
    with pytest.raises(ValueError, match='clock reached'): m.resource_guard(f.p, f.profile, f.manifest, f.consumer)


def events(stamp='2026-12-11T21:00:00+00:00'):
    return [dict(event='metadata_request', request_id='1', at_utc=stamp, method='GET',
        url='https://noaa-gefs-pds.s3.amazonaws.com/test.idx', body_reservation=131072, header_reservation=16384),
        dict(event='metadata_response', request_id='1', status=200, headers={}),
        dict(event='metadata_header_charge', request_id='1', observed_bytes=21, uncertain_bytes=0),
        dict(event='metadata_body_charge', request_id='1', observed_bytes=35, uncertain_bytes=0),
        dict(event='metadata_settled', request_id='1')]


def ledger(path, rows):
    path.write_bytes(b''.join((json.dumps(row)+'\n').encode() for row in rows))
    return path


def test_independent_new_clock_replay_accepts_after_old_noon_without_renewing_it(tmp_path):
    totals, keys, responses = m.audit_metadata_ledger(ledger(tmp_path/'ledger', events()))
    assert totals == dict(attempts=1, body=35, header=21, uncertain_body=0, uncertain_header=0)
    assert len(keys) == len(responses) == 1


@pytest.mark.parametrize('mutation', ['unsettled', 'overcharge', 'past_review', 'redirect_host', 'native', 'duplicate'])
def test_independent_metadata_ledger_refuses_bad_or_unsettled_costs(tmp_path, mutation):
    rows = events()
    if mutation == 'unsettled': rows.pop()
    elif mutation == 'overcharge': rows[3]['observed_bytes'] = 131073
    elif mutation == 'past_review': rows[0]['at_utc'] = m.REVIEW.isoformat()
    elif mutation == 'redirect_host': rows[0]['url'] = 'https://other.org/index.idx'
    elif mutation == 'native': rows[0]['url'] = 'https://noaa-gefs-pds.s3.amazonaws.com/native.grib2'
    else: rows += events()
    with pytest.raises(ValueError): m.audit_metadata_ledger(ledger(tmp_path/'ledger', rows))


def test_qualification_report_is_required_before_child_or_wire(planned):
    with pytest.raises(ValueError): m.qualification(planned.p, planned.auth)


def test_launch_failure_cleans_up_only_new_owned_child(planned, monkeypatch):
    calls = []
    proc = SimpleNamespace(pid=7, poll=lambda: None, send_signal=lambda sig: calls.append(sig), wait=lambda **kwargs: 0)
    command = [m.sys.executable, '-B', str(SOURCE), '--authority', str(planned.auth), '--phase', 'pilot']
    monkeypatch.setattr(m.subprocess, 'Popen', lambda *args, **kwargs: proc)
    monkeypatch.setattr(m, 'process_identity', lambda pid: dict(pid=pid, exists=True, alive=True, start_ticks=123, argv=command))
    def save(plan, path, value, **kwargs):
        if path.name.endswith('.launch.json'): raise ValueError('fixture cap')
    monkeypatch.setattr(m, 'save', save)
    with pytest.raises(ValueError, match='fixture cap'): m.invoke(planned.auth, 'pilot', planned.p)
    assert calls == [m.signal.SIGTERM]


def test_frozen_before_cannot_open_wire_after_slow_resource_guard(resource_fixture, monkeypatch):
    f = resource_fixture
    helper = f.helper
    @contextmanager
    def lock(): yield
    helper.packet_lock = lock
    monkeypatch.setattr(m, 'validate', lambda *args, **kwargs: None)
    monkeypatch.setattr(m, 'resource_guard', lambda *args, **kwargs: {'status': 'ALLOW'})
    monkeypatch.setattr(m.time, 'monotonic', lambda: 100)
    ready = dict(closed_partial_certificate=put(m.BASE/'monitor.json', {}),
        ledger=put(m.BASE/'closed_ledger.json',{}), partial_snapshot={'closed_evidence_refs': []},
        numerical={name: put(m.BASE/('numerical_'+name+'.json'), {}) for name in ('completion','ledger')})
    guard = m.guard_factory('/fixture', f.p, ready, f.profile, f.manifest, f.consumer, phase_deadline=[125])
    with pytest.raises(ValueError, match='phase deadline'): guard(1)


@pytest.fixture
def phase_fixture(tmp_path, monkeypatch, planned):
    import copy
    from collections import Counter
    meta = tmp_path/'phase_metadata'; meta.mkdir()
    monkeypatch.setattr(m, 'META', meta)
    p = copy.deepcopy(planned.p)
    p['output_roots'] = {name: str(meta/('run=required_weather_'+name+'_r02')) for name in m.PHASES}
    base = m.read(m.OLD_AUTH); tasks = m.read(m.checked(base['plan']))
    worker = m.load(p['sources']['worker'], '_metadata_service_frozen_worker')
    original_request = worker.request_once
    requests = {}
    for row in tasks['tasks'][:1]:
        item = row['task']; raw = m.diagnosis.fixture_index(item)
        requests['HEAD',item['url']] = m.diagnosis.http_fixture(b'',150)
        requests['GET',item['url']+'.idx'] = m.diagnosis.http_fixture(raw,len(raw))
    def fake_wire(method, url, budget, connection_factory=None):
        return original_request(method, url, budget,
            connection_factory=connection_factory or (lambda *args, **kwargs: m.diagnosis.FixtureConnection(requests[method,url])))
    monkeypatch.setattr(worker, 'request_once', fake_wire)
    monkeypatch.setattr(worker, 'ancestry_counts', lambda *args: Counter())
    child = dict(plan=p['metadata_plan'], source=p['sources']['worker'], limits=p['limits'],
        inventory_root=str(meta), output_root=p['output_roots']['pilot'], phase='pilot',
        task_keys=base['pilot_task_keys'], maximum_new_attempts=2, maximum_seconds=600,
        historical_ledger_ancestry=[], prior_runs=[], **worker.FLAGS)
    manifest, consumer, profile = {}, {}, {}
    monkeypatch.setattr(m, 'setup', lambda *args, **kwargs: (worker, tasks, manifest, consumer, profile, child))
    monkeypatch.setattr(m, 'validate', lambda *args, **kwargs: (planned.a,p))
    original_qualification = m.qualification
    monkeypatch.setattr(m, 'qualification', lambda *args: {})
    monkeypatch.setattr(m, 'terminal', lambda *args: {})
    monkeypatch.setattr(m, 'guard_factory', lambda *args, **kwargs: lambda *args, **kwargs: None)
    @contextmanager
    def owned(*args): yield
    monkeypatch.setattr(m, 'ownership', owned)
    monkeypatch.setattr(m, '_TERMINATING', False)
    return SimpleNamespace(p=p, worker=worker, child=child, auth=planned.auth,
        output=Path(child['output_root']), requests=requests, qualification=original_qualification)


def test_real_phase_and_frozen_transport_accounting_with_local_http_fixture(phase_fixture, monkeypatch):
    f = phase_fixture
    monkeypatch.setattr(socket.socket, 'connect', lambda *args: pytest.fail('No actual HTTP'))
    result = m.phase(f.auth, 'pilot')
    assert result['status'] == 'phase_complete' and result['new_attempts'] == 2
    assert len(result['parent_results']) == 1
    assert result['uncertain_body_bytes'] == result['uncertain_header_bytes'] == 0
    assert (f.output/'pilot_assessment.json').is_file()
    assert (f.output/'cleanup.reserve').stat().st_size == 32768
    totals, keys, responses = m.audit_metadata_ledger(f.output/'requests.jsonl')
    assert totals['attempts'] == len(keys) == len(responses) == 2
    with pytest.raises(ValueError, match='single-use'): m.phase(f.auth, 'pilot')


def test_phase_service_hold_produces_closed_hold_without_second_request(phase_fixture, monkeypatch):
    f = phase_fixture
    def held(method, url, budget):
        budget.before(method, url)
        budget.event('metadata_response', request_id=budget.request_id, status=503, headers={})
        budget.event('metadata_settled', request_id=budget.request_id)
        raise f.worker.ServiceHold('fixture503')
    monkeypatch.setattr(f.worker, 'request_once', held)
    result = m.phase(f.auth, 'pilot')
    assert result['status'] == 'HOLD' and result['new_attempts'] == 1
    assert result['parent_results'] == {}
    assert not (f.output/'pilot_assessment.json').exists()
    assert m.audit_metadata_ledger(f.output/'requests.jsonl')[0]['attempts'] == 1


def test_owned_sigterm_publishes_preallocated_hold_without_slow_cleanup_guards(phase_fixture, monkeypatch):
    f = phase_fixture
    def interrupted(method, url, budget):
        m.terminate_owned_child(15, None)
    monkeypatch.setattr(f.worker, 'request_once', interrupted)
    with pytest.raises(m.MetadataOuterBoundary): m.phase(f.auth, 'pilot')
    receipt = m.read(f.output/'receipt.json')
    assert receipt['status'] == 'HOLD_CLEANUP_RESOURCE'
    assert receipt['new_attempts'] == 0
    assert (f.output/'cleanup.reserve').stat().st_size == 0


def test_nested_boolean_cannot_stand_in_for_numeric_scope(planned):
    changed = m.read(planned.path)
    changed['phases']['pilot']['parents'] = True
    put(planned.auth, dict(planned.a, plan=put(planned.path, changed)))
    with pytest.raises(ValueError, match='limits changed'): m.validate(planned.auth)


def test_reused_pid_cannot_receive_owned_child_signal(planned, monkeypatch):
    calls = []
    proc = SimpleNamespace(pid=7, poll=lambda: None, send_signal=lambda sig: calls.append(sig))
    record = dict(start_ticks=123, command=['python','source'], source=m.identity(SOURCE))
    monkeypatch.setattr(m, 'process_identity', lambda pid: dict(pid=pid, exists=True,
        alive=True, start_ticks=124, argv=record['command']))
    with pytest.raises(ValueError, match='no signal'): m.stop_owned(proc, record)
    assert calls == []


def test_slow_intent_admission_prevents_late_child_spawn(planned, monkeypatch):
    stamp = [datetime(2026,12,11,19,tzinfo=timezone.utc)]
    monkeypatch.setattr(m, 'now', lambda: stamp[0])
    def save(*args, **kwargs): stamp[0] = m.REVIEW
    monkeypatch.setattr(m, 'save', save)
    monkeypatch.setattr(m.subprocess, 'Popen', lambda *args, **kwargs: pytest.fail('Late child must not spawn'))
    with pytest.raises(ValueError, match='runway elapsed'): m.invoke(planned.auth, 'pilot', planned.p)


def test_offline_real_guard_qualification_rejects_exhausted_actual_request(phase_fixture, monkeypatch):
    from collections import Counter
    f = phase_fixture
    raw = m.read(m.checked(f.p['metadata_plan']))['tasks'][0]['task']
    key = f.worker.exact('GET',raw['url']+'.idx')
    monkeypatch.setattr(f.worker, 'ancestry_counts', lambda *args: Counter({key:2}))
    with pytest.raises(ValueError, match='exhausted or previously spent'):
        m.qualify_phase(f.auth, 'pilot', ready={'partial_snapshot': {}})
    assert not f.output.exists()


def test_truncated_frozen_get_charges_full_uncertain_reservation_and_stops(phase_fixture):
    f = phase_fixture
    row = m.read(m.checked(f.p['metadata_plan']))['tasks'][0]
    key = ('GET',row['task']['url']+'.idx')
    raw = m.diagnosis.fixture_index(row['task'])
    f.requests[key] = m.diagnosis.http_fixture(raw[:-5],len(raw))
    result = m.phase(f.auth, 'pilot')
    assert result['status'] == 'HOLD' and result['new_attempts'] == 2
    assert result['body_bytes'] == 131072 and result['uncertain_body_bytes'] >= 5
    totals, _, _ = m.audit_metadata_ledger(f.output/'requests.jsonl')
    assert totals['body'] == 131072 and totals['uncertain_body'] == result['uncertain_body_bytes']
    assert not (f.output/'pilot_assessment.json').exists()


def test_late_resource_failure_uses_reserved_receipt_and_preserves_spending(phase_fixture, monkeypatch):
    f = phase_fixture
    calls = []
    def guard(incoming=0):
        calls.append(incoming)
        if len(calls) >= 6: raise ValueError('fixture low space')
    monkeypatch.setattr(m, 'guard_factory', lambda *args, **kwargs: guard)
    with pytest.raises(ValueError, match='fixture low space'): m.phase(f.auth, 'pilot')
    result = m.read(f.output/'receipt.json')
    assert result['status'] == 'HOLD_CLEANUP_RESOURCE'
    assert result['new_attempts'] == 2
    assert (f.output/'cleanup.reserve').stat().st_size == 0
    assert m.audit_metadata_ledger(f.output/'requests.jsonl')[0]['attempts'] == 2


def test_qualification_mode_uses_same_memory_cap_and_cannot_enter_real_phase(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(m.resource, 'setrlimit', lambda kind, value: calls.append(('memory',value)))
    monkeypatch.setattr(m.signal, 'signal', lambda *args: None)
    monkeypatch.setattr(m, 'qualify_phase', lambda auth, phase: calls.append(('fixture',phase)) or
        {'status':'PASS_REAL_GUARDS_OFFLINE_TRANSPORT_PHASE'})
    monkeypatch.setattr(m, 'phase', lambda *args: pytest.fail('Qualification cannot enter real phase'))
    assert m.main(['--authority','/fixture','--qualification-phase','pilot']) == 0
    assert calls == [('memory',(512*1024**2,512*1024**2)),('fixture','pilot')]


def test_qualification_phase_local_transport_has_memory_bound_and_zero_wire(phase_fixture, monkeypatch):
    f = phase_fixture
    monkeypatch.setattr(m.resource, 'getrlimit', lambda kind: (512*m.MIB,512*m.MIB))
    monkeypatch.setattr(m, 'save', lambda plan, path, value, **kwargs: put(path,value))
    monkeypatch.setattr(socket.socket, 'connect', lambda *args: pytest.fail('No qualification HTTP'))
    report = m.qualify_phase(f.auth,'pilot',ready={'partial_snapshot': {}})
    assert report['status'] == 'PASS_REAL_GUARDS_OFFLINE_TRANSPORT_PHASE'
    assert report['network_requests'] == 0 and report['address_space_limit_bytes'] == 512*m.MIB
    assert report['trace']['guard_calls'] == 7 and report['trace']['actual_ancestry_and_prior_costs_checked']
    assert report['trace']['same_after_guard_phase_deadline_check'] is True
    assert report['trace']['qualification_phase_clock_includes_initial_guard'] is True
    assert len(report['trace']['actual_request_eligibility']) == 2
    assert not f.output.exists()


def test_aggregate_qualification_requires_both_exact_memory_bounded_child_reports(phase_fixture, monkeypatch):
    f = phase_fixture
    calls = []
    monkeypatch.setattr(m, 'save', lambda plan, path, value, **kwargs: put(path,value))
    def invoke(auth, name, plan, qualification_only=False):
        assert qualification_only is True
        calls.append(name)
        put(m.CONTROL/('qualification.'+name+'.json'), dict(
            kind='gefs_required_metadata_real_guard_phase_qualification_v1',
            status='PASS_REAL_GUARDS_OFFLINE_TRANSPORT_PHASE', phase=name,
            source=plan['source'], plan=m.read(auth)['plan'], authority=m.identity(auth),
            terminal={'partial_snapshot': {}}, network_requests=0, address_space_limit_bytes=512*m.MIB,
            production_guard_executed=True, trace={'fixture':True},
            process=dict(pid=7,start_ticks=123,argv=['fixture'])))
        return dict(qualification_only=True,pid=7,start_ticks=123,command=['fixture'])
    monkeypatch.setattr(m, 'invoke', invoke)
    result = m.qualify(f.auth,ready={'partial_snapshot': {}})
    assert calls == ['pilot','inventory']
    assert result['production_address_space_limit_qualified_bytes'] == 512*m.MIB
    assert set(result['phase_reports']) == {'pilot','inventory'}
    assert f.qualification(f.p,f.auth)['path'].endswith('/qualification.json')


def test_qualification_aggregate_refuses_wrong_memory_limit(phase_fixture, monkeypatch):
    f = phase_fixture
    def invoke(auth,name,plan,qualification_only=False):
        put(m.CONTROL/('qualification.'+name+'.json'), dict(
            kind='gefs_required_metadata_real_guard_phase_qualification_v1',
            status='PASS_REAL_GUARDS_OFFLINE_TRANSPORT_PHASE', phase=name,
            source=plan['source'], plan=m.read(auth)['plan'], authority=m.identity(auth),
            terminal={'partial_snapshot': {}}, network_requests=0, address_space_limit_bytes=1024*m.MIB,
            production_guard_executed=True))
        return {}
    monkeypatch.setattr(m, 'invoke', invoke)
    with pytest.raises(ValueError,match='memory-bounded'): m.qualify(f.auth,ready={'partial_snapshot': {}})
    assert not (m.CONTROL/'qualification.json').exists()


def test_new_scope_cannot_reopen_unretired_previous_authority(planned):
    certificate = m.read(m.checked(planned.p['closed_partial_certificate']))
    certificate['retirement'] = None
    ref = put(Path(planned.p['closed_partial_certificate']['path']),certificate)
    with pytest.raises(ValueError,match='retirement required'):
        m.prepare(Path(planned.p['root_plan']['path']), Path(planned.p['sources']['resources']['path']),
            Path(planned.p['sources']['scope_qualifier']['path']), ref)


def test_new_scope_requires_exact_previously_admitted_resource_helper(planned):
    with pytest.raises(ValueError,match='already admitted service resource'):
        m.prepare(Path(planned.p['root_plan']['path']), ROOT/'scripts/gefs_service_retry_resources.py',
            Path(planned.p['sources']['scope_qualifier']['path']), planned.p['closed_partial_certificate'])


def test_new_namespace_keeps_old_r01_outputs_unreachable_from_production_plan(planned):
    assert set(Path(p).name for p in planned.p['output_roots'].values()) == {
        'run=required_weather_pilot_r02','run=required_weather_inventory_r02'}
    assert planned.p['global_individual_member_inventory_complete'] is False
    assert 'index_monitor' not in planned.p['sources']
    assert planned.a['purpose'] == 'qualify_then_conditional_required_metadata_sample'


@pytest.fixture
def predecessor_fixture(tmp_path, monkeypatch):
    old = m.PREDECESSOR_CONTROL
    pred = tmp_path/'r02'; pred.mkdir()
    control = tmp_path/'r03'; control.mkdir()
    meta = tmp_path/'metadata'; meta.mkdir()
    for path in old.iterdir(): put(pred/path.name,m.read(path))
    p = m.read(pred/'plan.json'); p['runtime'] = str(pred)
    p['output_roots'] = {phase:str(meta/('run=required_weather_'+phase+'_r02')) for phase in m.PHASES}
    a = m.read(pred/'authority.json'); a['runtime'] = str(pred); a['plan'] = put(pred/'plan.json',p)
    aref = put(pred/'authority.json',a)
    for name in ('coordinator.launch.json','qualification.pilot.launch.json'):
        row = m.read(pred/name); row['authority'] = aref; put(pred/name,row)
    monkeypatch.setattr(m,'PREDECESSOR_CONTROL',pred)
    monkeypatch.setattr(m,'CONTROL',control)
    monkeypatch.setattr(m,'META',meta)
    monkeypatch.setattr(m,'process_identity',lambda pid:dict(pid=pid,exists=False,alive=False))
    return SimpleNamespace(pred=pred,control=control,meta=meta,p=p)


def test_failed_qualification_boundary_preserves_exact_controls_and_zero_requests(predecessor_fixture):
    value=m.predecessor_boundary()
    assert len(value['controls']) == 9 and len(value['stopped_processes']) == 2
    assert value['metadata_requests_spent'] == 0
    assert value['previous_failed_qualification_children'] == 1
    assert value['output_roots_absent_at_admission'] is True


def test_extra_r02_execution_marker_blocks_recovery(predecessor_fixture):
    put(predecessor_fixture.pred/'qualification.inventory.intent.json',{})
    with pytest.raises(ValueError,match='Exact closed r02'):m.predecessor_boundary()


def test_active_failed_r02_pid_blocks_recovery(predecessor_fixture,monkeypatch):
    row=m.read(predecessor_fixture.pred/'qualification.pilot.launch.json')
    monkeypatch.setattr(m,'process_identity',lambda pid:dict(pid=pid,exists=True,alive=True,
        start_ticks=row['start_ticks']) if pid==row['pid'] else dict(pid=pid,exists=False,alive=False))
    with pytest.raises(ValueError,match='still active'):m.predecessor_boundary()


def test_unspent_output_reuse_requires_new_exact_authority_launch(predecessor_fixture):
    f=predecessor_fixture
    output=Path(f.p['output_roots']['pilot']);output.mkdir()
    with pytest.raises(ValueError,match='already spent before admission'):m.predecessor_boundary()
    with pytest.raises(ValueError,match='Canonical regular'):m.predecessor_boundary(allow_own_outputs=True)
    aref=put(f.control/'authority.json',{'fixture_authority':True})
    put(f.control/'pilot.launch.json',dict(source=m.identity(SOURCE),authority=aref,
        qualification_only=False,command=['fixture','--phase','pilot']))
    assert m.predecessor_boundary(allow_own_outputs=True)['metadata_requests_spent']==0
    changed=m.read(f.control/'pilot.launch.json');changed['qualification_only']=True
    put(f.control/'pilot.launch.json',changed)
    with pytest.raises(ValueError,match='Only the newly authorized'):m.predecessor_boundary(allow_own_outputs=True)


def test_recovery_does_not_renew_request_or_old_child_allowances(planned):
    assert planned.p['maximum_new_owned_children']==4
    assert planned.p['previous_failed_qualification_children']==1
    assert planned.p['cumulative_owned_children_ceiling']==5
    assert planned.p['maximum_attempts']==18 and planned.p['maximum_parents']==9
    assert 'required_metadata_r03' not in repr(planned.p['output_roots'])


def spawn_local_stderr(code):
    import subprocess
    proc=subprocess.Popen([sys.executable,'-c',code,str(SOURCE)],stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    actual=m.process_identity(proc.pid)
    record=dict(pid=proc.pid,start_ticks=actual['start_ticks'],command=actual['argv'],
        source=m.identity(SOURCE),authority={'fixture':True})
    return proc,record


def test_nonblocking_stderr_preserves_failure_bytes_and_original_exit_without_network():
    proc,record=spawn_local_stderr("import sys;sys.stderr.buffer.write(b'example traceback\\n');sys.exit(7)")
    code,diag=m.drain_child(proc,record,m.time.monotonic()+5)
    assert code==7 and diag['stop_reason'] is None
    assert m.base64.b64decode(diag['stderr_base64'])==b'example traceback\n'
    assert diag['stderr_observed_bytes']==18 and proc.poll()==7


def test_nonascii_failure_diagnostic_remains_under_control_limit():
    proc,record=spawn_local_stderr("import sys;sys.stderr.buffer.write(b'\\xff'*65536)")
    code,diag=m.drain_child(proc,record,m.time.monotonic()+5)
    assert code==0 and diag['stderr_observed_bytes']==65536
    assert diag['stderr_retained_bytes']==32768 and diag['stderr_truncated'] is True
    assert len(m.base64.b64decode(diag['stderr_base64']))==32768
    assert len(json.dumps(diag).encode())<128*1024


def test_stderr_read_ceiling_stops_only_exact_owned_local_child():
    proc,record=spawn_local_stderr("import sys,time;sys.stderr.buffer.write(b'x'*200000);sys.stderr.flush();time.sleep(20)")
    code,diag=m.drain_child(proc,record,m.time.monotonic()+5)
    assert code != 0 and diag['stop_reason']=='stderr_read_ceiling'
    assert diag['stderr_observed_bytes']==128*1024 and diag['stderr_retained_bytes']==32768
    assert proc.poll() is not None


def test_stderr_wallclock_boundary_retains_diagnostic_and_terminates_owned_child():
    proc,record=spawn_local_stderr("import time;time.sleep(20)")
    code,diag=m.drain_child(proc,record,m.time.monotonic()+.1)
    assert code != 0 and diag['stop_reason']=='outer_deadline'
    assert diag['stderr_observed_bytes']==0 and proc.poll() is not None


def invoke_fixture(planned,monkeypatch,*,exit_code=0,stderr=b''):
    command=[m.sys.executable,'-B',str(SOURCE),'--authority',str(planned.auth),'--phase','pilot']
    proc=SimpleNamespace(pid=7,poll=lambda:exit_code,stderr=None)
    monkeypatch.setattr(m.subprocess,'Popen',lambda *args,**kwargs:proc)
    monkeypatch.setattr(m,'process_identity',lambda pid:dict(pid=pid,exists=True,alive=True,start_ticks=123,argv=command))
    monkeypatch.setattr(m,'drain_child',lambda *args:(exit_code,dict(stop_reason=None,
        stderr_observed_bytes=len(stderr),stderr_retained_bytes=len(stderr),stderr_base64=m.base64.b64encode(stderr).decode(),
        stderr_retained_sha256=m.hashlib.sha256(stderr).hexdigest(),stderr_excerpt=stderr.decode())))
    writes=[]
    def save(p,path,value,**kwargs):
        writes.append(path.name);return put(path,value)
    monkeypatch.setattr(m,'save',save)
    return writes,save


def test_empty_success_does_not_spend_another_slow_guard_on_stderr(planned,monkeypatch):
    writes,_=invoke_fixture(planned,monkeypatch)
    m.invoke(planned.auth,'pilot',planned.p)
    assert writes==['pilot.intent.json','pilot.launch.json']


def test_original_child_failure_survives_diagnostic_admission_failure(planned,monkeypatch):
    writes,original=invoke_fixture(planned,monkeypatch,exit_code=7,stderr=b'original traceback')
    def refused(p,path,value,**kwargs):
        if path.name.endswith('.diagnostic.json'):raise OSError('fixture control cap')
        return original(p,path,value,**kwargs)
    monkeypatch.setattr(m,'save',refused)
    with pytest.raises(m.MetadataChildFailure,match='original exit and stderr') as result:
        m.invoke(planned.auth,'pilot',planned.p)
    detail=result.value.child_failure_diagnostic
    assert detail['exit_code']==7 and detail['stderr_excerpt']=='original traceback'
    assert detail['diagnostic'] is None
    assert detail['diagnostic_publication_error']=={'type':'OSError','message':'fixture control cap'}


def test_child_failure_publishes_diagnostic_and_binds_immutable_reference(planned,monkeypatch):
    writes,_=invoke_fixture(planned,monkeypatch,exit_code=2,stderr=b'original traceback')
    with pytest.raises(m.MetadataChildFailure,match='Metadata child failed') as result:
        m.invoke(planned.auth,'pilot',planned.p)
    detail=result.value.child_failure_diagnostic
    assert detail['diagnostic']==m.identity(planned.control/'pilot.diagnostic.json')
    assert detail['exit_code']==2 and writes[-1]=='pilot.diagnostic.json'


def test_reserved_pipeline_hold_keeps_original_child_failure_summary(planned,monkeypatch):
    detail=dict(exit_code=7,stop_reason=None,stderr_observed_bytes=32768,
        stderr_retained_bytes=32768,stderr_prefix_base64='A'*4096,
        stderr_excerpt='\ufffd'*2048,stderr_retained_sha256='a'*64,
        diagnostic=None,diagnostic_publication_error={'type':'OSError','message':'x'*512})
    monkeypatch.setattr(m,'validate',lambda *args,**kwargs:(planned.a,planned.p))
    monkeypatch.setattr(m,'terminal',lambda *args:{'closed':True})
    monkeypatch.setattr(m,'qualify',lambda *args:(_ for _ in ()).throw(m.MetadataChildFailure('original child failed',detail)))
    writes=[]
    monkeypatch.setattr(m,'save',lambda plan,path,value,**kwargs:writes.append((path.name,value,kwargs)))
    result=m.run(planned.auth)
    assert result['status']=='HOLD_INDEPENDENT_REVIEW'
    assert result['child_failure_diagnostic']==detail
    assert writes[-1][2]=={'cleanup':True}
    wrapped={'kind':'preallocated_gefs_service_retry_cleanup_v1','detail':result}
    assert len(json.dumps(wrapped).encode())<m.RESERVE


def test_early_stderr_eof_does_not_remove_child_deadline():
    proc,record=spawn_local_stderr("import os,time;os.close(2);time.sleep(20)")
    code,diag=m.drain_child(proc,record,m.time.monotonic()+.1)
    assert code!=0 and diag['stop_reason']=='outer_deadline'
    assert diag['stderr_observed_bytes']==0 and proc.poll() is not None


@pytest.fixture
def family_lock_fixture(tmp_path):
    family=tmp_path/'family';runtime=tmp_path/'native';campaign=tmp_path/'campaign'
    for path in (family,runtime,campaign):path.mkdir()
    locks=[family/'.owner.lock',runtime/'.worker.lock',campaign/'.campaign.lock']
    for path in locks:path.touch()
    worker=SimpleNamespace(OLD_CAMPAIGN=campaign)
    manifest=dict(family_claim={'path':str(family/'claims/claim.json')},runtime=str(runtime))
    return SimpleNamespace(worker=worker,manifest=manifest,locks=locks)


def test_exact_family_fds_stay_exclusive_for_full_owner_context(family_lock_fixture):
    import fcntl,os
    f=family_lock_fixture
    with m.owned_family(f.worker,f.manifest) as owner:
        assert owner is m._OWNED_FAMILY and owner['pid']==os.getpid()
        assert owner['source']==m.identity(SOURCE) and set(owner['fds'])==set(map(str,f.locks))
        for path,fd in owner['fds'].items():
            assert os.fstat(fd).st_ino==Path(path).stat().st_ino
            with Path(path).open('rb') as other:
                with pytest.raises(BlockingIOError):fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(ValueError,match='cannot nest'):
            with m.owned_family(f.worker,f.manifest):pass
    assert m._OWNED_FAMILY is None
    for path in f.locks:
        with path.open('rb') as other:fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)


def test_failed_family_acquisition_releases_every_earlier_lock(family_lock_fixture):
    import fcntl
    f=family_lock_fixture
    with f.locks[1].open('rb') as competitor:
        fcntl.flock(competitor,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            with m.owned_family(f.worker,f.manifest):pass
        assert m._OWNED_FAMILY is None
        with f.locks[0].open('rb') as other:fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)


def test_owned_family_refuses_aliased_lock(family_lock_fixture):
    f=family_lock_fixture
    f.locks[0].unlink();f.locks[0].symlink_to(f.locks[1])
    with pytest.raises(ValueError,match='canonical family lock'):
        with m.owned_family(f.worker,f.manifest):pass
    assert m._OWNED_FAMILY is None


def test_resource_guard_routes_owned_fds_only_to_source_bound_bridge(resource_fixture,monkeypatch):
    f=resource_fixture;calls=[]
    source=Path(f.profile['runtime'])/'bridge.py';source.write_text('# fixture only\n')
    f.p['sources']={'bridge':m.identity(source)}
    owner={'fixture_exact_fds':True}
    monkeypatch.setattr(m,'_OWNED_FAMILY',owner)
    def guard(helper,manifest,owned,**kwargs):
        calls.append((helper,manifest,owned,kwargs));return {'free_required':1000}
    monkeypatch.setattr(m,'load',lambda ref,name:SimpleNamespace(guard_owned=guard))
    f.helper.guard=lambda *args,**kwargs:pytest.fail('Raw free-lock probe conflicts with owned family')
    assert m.resource_guard(f.p,f.profile,f.manifest,f.consumer)['status']=='ALLOW'
    assert calls==[(f.helper,f.manifest,owner,{'incoming':0,'packet':'monitor'})]


def phase_domain_fixture(planned):
    worker=m.load(planned.p['sources']['worker'],'_projection_frozen_worker_test')
    tasks=m.read(m.checked(planned.p['metadata_plan']))
    old=m.read(m.OLD_AUTH)
    child={'task_keys':old['pilot_task_keys']}
    return worker,tasks,child,m.phase_request_domain(tasks,child)


def test_projection_preserves_exact_counts_and_releases_unrelated_full_counter(planned):
    from collections import Counter
    worker,tasks,child,domain=phase_domain_fixture(planned)
    parent=next(url for method,url in domain if method=='HEAD')
    full=Counter({worker.exact('HEAD',parent):1,worker.exact('GET',parent+'.idx'):2,
        worker.exact('GET',parent,0,999):17,worker.exact('GET',parent+'.idx',0,999):19,
        worker.exact('HEAD','https://unrelated.example/old'):23})
    expected={key:full[key] for key in (worker.exact(method,url) for method,url in domain)}
    projected,proof=m.project_ancestry(worker,full,domain)
    assert projected==Counter(expected) and not full
    assert proof['full_replayed_exact_key_count']==5 and proof['projected_exact_key_count']==2
    assert sum(projected.values())==3 and len(projected)==2
    assert worker.exact('GET',parent,0,999) not in projected
    assert worker.exact('GET',parent+'.idx',0,999) not in projected
    assert proof['nonregistered_query_refused_before_frozen_before'] is True


def test_projection_initializes_every_allowed_exact_key_at_zero(planned):
    from collections import Counter
    worker,_,_,domain=phase_domain_fixture(planned)
    projected,proof=m.project_ancestry(worker,Counter(),domain)
    assert len(projected)==2 and all(value==0 for value in projected.values())
    assert proof['full_replayed_exact_key_count']==0


@pytest.mark.parametrize('initial',[0,1,2])
def test_registered_budget_preserves_frozen_lifetime_and_attempt_side_effects(planned,tmp_path,monkeypatch,initial):
    from collections import Counter
    worker,_,_,domain=phase_domain_fixture(planned)
    method,url=next(pair for pair in domain if pair[0]=='HEAD');key=worker.exact(method,url)
    spend=dict(attempts=0,body_bytes=0,header_bytes=0,attempt_keys=set())
    calls=[];events=[]
    monkeypatch.setattr(worker,'progress',lambda *args,**kwargs:None)
    frozen=worker.Budget(tmp_path,Counter({key:initial}),spend,lambda **kw:calls.append(('old',kw)),2,m.time.monotonic()+60)
    projected=m.registered_budget(worker,domain,tmp_path,Counter({key:initial}),spend,lambda **kw:calls.append(('new',kw)),2,m.time.monotonic()+60)
    frozen.event=lambda *args,**kwargs:events.append(('old',args,kwargs))
    projected.event=lambda *args,**kwargs:events.append(('new',args,kwargs))
    assert projected.prior is spend
    if initial==2:
        with pytest.raises(ValueError,match='third attempt'):frozen.before(method,url)
        with pytest.raises(ValueError,match='third attempt'):projected.before(method,url)
        assert calls==events==[]
    else:
        frozen.before(method,url);projected.before(method,url)
        assert calls[0][1]==calls[1][1] and events[0][1:]==events[1][1:]
    assert frozen.new==projected.new and frozen.attempts[key]==projected.attempts[key]


@pytest.mark.parametrize('which',['native_get','unknown_url','unknown_method','range_query','other_host'])
def test_unregistered_queries_fail_before_any_frozen_before_guard_event_or_wire(planned,tmp_path,monkeypatch,which):
    from collections import Counter
    worker,_,_,domain=phase_domain_fixture(planned)
    parent=next(url for method,url in domain if method=='HEAD')
    queries={'native_get':('GET',parent),'unknown_url':('HEAD',parent+'x'),
        'unknown_method':('PUT',parent),'range_query':('GET',parent+'.idx?range=0-1'),
        'other_host':('GET','https://other.example/index.idx')}
    monkeypatch.setattr(worker.Budget,'before',lambda *args:pytest.fail('Gate must precede frozen before'))
    budget=m.registered_budget(worker,domain,tmp_path,Counter(),dict(attempts=0,body_bytes=0,
        header_bytes=0,attempt_keys=set()),lambda **kw:pytest.fail('No guard'),2,m.time.monotonic()+60)
    budget.event=lambda *args,**kwargs:pytest.fail('No event')
    with pytest.raises(ValueError,match='Unregistered exact metadata query'):budget.before(*queries[which])
    assert budget.new==0 and not (tmp_path/'requests.jsonl').exists()


@pytest.mark.parametrize('kind',['previous_alias','body','header','total_attempts','phase_attempts','third_exact'])
def test_registered_budget_keeps_all_original_spend_ceilings(planned,tmp_path,monkeypatch,kind):
    from collections import Counter
    worker,_,_,domain=phase_domain_fixture(planned)
    method,url=next(pair for pair in domain if pair[0]=='GET');key=worker.exact(method,url)
    spend=dict(attempts=0,body_bytes=0,header_bytes=0,attempt_keys=set());counts=Counter();maximum=2
    if kind=='previous_alias':spend['attempt_keys'].add(key)
    elif kind=='body':spend['body_bytes']=worker.LIMITS['body_bytes']
    elif kind=='header':spend['header_bytes']=worker.LIMITS['header_bytes']
    elif kind=='total_attempts':spend['attempts']=worker.LIMITS['total_attempts']
    elif kind=='phase_attempts':maximum=0
    else:counts[key]=2
    budget=m.registered_budget(worker,domain,tmp_path,counts,spend,
        lambda **kw:pytest.fail('Exhaustion must precede guard'),maximum,m.time.monotonic()+60)
    budget.event=lambda *args,**kwargs:pytest.fail('Exhaustion must precede request')
    with pytest.raises((ValueError,worker.Boundary)):budget.before(method,url)
    assert budget.new==0 and budget.prior is spend


def test_phase_receipt_records_actual_projection_scope_without_global_completeness(phase_fixture):
    result=m.phase(phase_fixture.auth,'pilot')
    proof=result['historical_ancestry_projection']
    assert proof['full_replayed_exact_key_count']==0 and proof['projected_exact_key_count']==2
    assert len(proof['projected_counts'])==2
    assert proof['global_metadata_spend_unchanged'] is True
