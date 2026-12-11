"""Offline bounded fixtures: no actual collector, HTTP, native arrays or fits."""
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
import time

import pytest


SOURCE = Path(__file__).resolve().parents[2] / 'scripts/monitor_gefs_503_continuation.py'
spec = importlib.util.spec_from_file_location('monitor_503_test', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
FROZEN = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata/sources.r03/inventory_rolling_gefs_metadata.py')
OBSERVER = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/source_evidence_resolution_20261210/scripts/observe_existing_input_jobs.py')


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))
    return m.identity(path)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    root = tmp_path / 'recovery'; old = tmp_path / 'old'; recon = tmp_path / 'recon'; meta = tmp_path / 'meta'
    root.mkdir()
    for key, value in dict(BASE=tmp_path, ROOT=root, MONITOR=root / 'monitor', OLD=old,
        RECONCILIATION=recon, OLD_META=meta, OLD_AUTH=meta / 'deferred.json',
        OLD_CONTINUATION=recon / 'authority.json', OBSERVER_AUTH=tmp_path / 'observer_authority.json').items():
        monkeypatch.setattr(m, key, value)
    monkeypatch.setattr(m, 'now', lambda: datetime(2026, 12, 11, 8, tzinfo=timezone.utc))
    monkeypatch.setattr(m, 'process', lambda pid: dict(pid=pid, exists=False, alive=False))
    monkeypatch.setattr(m.resource, 'setrlimit', lambda *_: None)
    @contextmanager
    def lock():
        yield
    helper = SimpleNamespace(packet_lock=lock, guard=lambda incoming=0, packet='control': None,
        save=lambda path, value, packet='control': put(path, value),METADATA_EXECUTION_QUALIFIED=True)
    monkeypatch.setattr(m, 'resources', lambda _: helper)
    code = tmp_path / 'fixture_source.py'; code.write_text('# fictional fixture source\n')
    ref = m.identity(code)
    oldbinding = put(old / 'binding.json', dict(kind='fictional_old_binding'))
    put(old / 'controller_status.json', dict(status='failed', child_return_code=2, source_binding=oldbinding))
    put(old / 'controller_indices.receipt.json', dict(status='TERMINAL_FAILURE'))
    put(recon / 'metadata_continuation_r01/receipt.json', dict(status='HOLD', network_requests_started_by_waiter=0))
    put(tmp_path / 'source_evidence_resolution_20261210_r01/control/terminal_observer_r01/receipt.json',
        dict(status='HOLD_INDEPENDENT_REVIEW', new_children_started=0, network_requests=0))
    put(recon / 'metadata_continuation.launch.r01.json', dict(pid=101))
    put(tmp_path / 'source_evidence_resolution_20261210_r01/control/terminal_observer.launch.r01.json', dict(pid=102))
    planref = put(meta / 'plan.json', dict(kind='fictional_metadata_plan'))
    base = dict(controller=m.identity(FROZEN), resource_auditor=ref, plan=planref, limits=dict(fixture=True),
        partial_index_support=dict(source_binding=oldbinding, controller_pid=103, child_pid=104))
    put(m.OLD_AUTH, base)
    cert = put(recon / 'certificate.json', dict(fixture=True))
    put(m.OLD_CONTINUATION, dict(sources=dict(bridge=ref), bridge_certificate=cert))
    put(m.OBSERVER_AUTH, dict(source=ref))
    plan = m.build_plan(code, code)
    planpath = tmp_path / 'plan.json'; pref = put(planpath, plan)
    authority = dict(kind='gefs_503_continuation_monitor_authority_v1', root_review_approved=True,
        source=m.identity(SOURCE), plan=pref, runtime=str(root), python_executable=m.sys.executable,
        review_utc=m.REVIEW.isoformat(), until_utc=m.EXPIRY.isoformat(), **m.FLAGS)
    authpath = tmp_path / 'authority.json'; put(authpath, authority)
    return SimpleNamespace(root=root, old=old, recon=recon, meta=meta, plan=plan,
        planpath=planpath, authority=authority, authpath=authpath, code=code, base=base)


def test_exact_source_bound_authority_and_preserved_closed_ancestry(setup):
    authority, plan = m.validate(setup.authpath)
    assert authority == setup.authority
    assert plan['metadata_maximum_attempts'] == 18 and plan['metadata_maximum_parents'] == 9
    assert len(plan['old_closed_evidence']) == 6
    assert plan['metadata_limits'] == setup.base['limits']
    assert all(plan[k] == v for k, v in m.FLAGS.items())


@pytest.mark.parametrize('key,value', [('until_utc', '2026-12-12T20:00:00+00:00'),
    ('review_utc', '2026-12-11T17:00:00+00:00'), ('automatic_restarts', 1),
    ('source_adopted', True), ('model_fits_started', False), ('root_review_approved', False),
    ('python_executable', '/unbound/python')])
def test_authority_cannot_extend_clock_widen_scope_or_change_types(setup, key, value):
    authority = dict(setup.authority, **{key: value}); put(setup.authpath, authority)
    with pytest.raises(ValueError): m.validate(setup.authpath)


@pytest.mark.parametrize('key,value', [('metadata_maximum_attempts', 20), ('metadata_maximum_parents', 10),
    ('pilot_attempts', True), ('poll_seconds', 1), ('child_address_space_bytes', 1024**3),
    ('expected_counts', dict(m.COUNTS, quarantined_tasks=0))])
def test_finite_monitor_plan_cannot_be_widened(setup, key, value):
    plan = dict(setup.plan, **{key: value})
    authority = dict(setup.authority, plan=put(setup.planpath, plan)); put(setup.authpath, authority)
    with pytest.raises(ValueError): m.validate(setup.authpath)


def test_changed_plan_or_old_failure_is_not_silently_rebound(setup):
    setup.planpath.write_text('{}')
    with pytest.raises(ValueError, match='changed'): m.validate(setup.authpath)
    put(setup.planpath, setup.plan)
    put(setup.old / 'controller_status.json', dict(status='inventory_complete_with_quarantine'))
    with pytest.raises(ValueError, match='changed'): m.validate(setup.authpath)


def test_live_old_writer_blocks_before_new_authorization(setup, monkeypatch):
    monkeypatch.setattr(m, 'process', lambda pid: dict(pid=pid, exists=True, alive=pid == 104))
    with pytest.raises(ValueError, match='writer remains live'): m.validate(setup.authpath)


@pytest.mark.parametrize('raw', ['{"a":1,"a":2}', '{"x":NaN}', '{"x":Infinity}'])
def test_duplicate_and_nonfinite_json_refused(tmp_path, raw):
    p = tmp_path / 'data.json'; p.write_text(raw)
    with pytest.raises(ValueError): m.read(p)


def test_prefix_identity_and_changed_or_symlink_evidence(tmp_path):
    p = tmp_path / 'ledger'; p.write_bytes(b'old\n')
    old = m.identity(p); p.write_bytes(b'old\nnew\n')
    assert m.checked(old, prefix=True) == p
    with pytest.raises(ValueError): m.checked(old)
    p.write_bytes(b'BAD\nnew\n')
    with pytest.raises(ValueError): m.checked(old, prefix=True)
    link = tmp_path / 'link'; link.symlink_to(p)
    with pytest.raises(ValueError): m.identity(link)


def test_owned_process_checks_start_identity_and_never_signals(monkeypatch):
    monkeypatch.setattr(m, 'process', lambda _: dict(pid=7, exists=True, alive=False, start_ticks=99))
    assert not m.stopped(dict(pid=7, start_ticks=99))['alive']
    with pytest.raises(ValueError, match='reused'): m.stopped(dict(pid=7, start_ticks=98))
    monkeypatch.setattr(m, 'process', lambda _: dict(pid=7, exists=True, alive=True, start_ticks=99))
    with pytest.raises(ValueError, match='remains live'): m.stopped(dict(pid=7, start_ticks=99))


def frozen_worker():
    return m.module(m.identity(FROZEN), '_test_actual_frozen_metadata_worker')


@pytest.fixture
def capture(tmp_path, monkeypatch):
    worker = frozen_worker()
    monkeypatch.setattr(worker, 'now', lambda: '2026-12-11T08:00:00+00:00')
    output = tmp_path / 'run=fictional'; output.mkdir(); (output / 'parents').mkdir(); (output / 'indexes').mkdir()
    budget = worker.Budget(output, Counter(), dict(attempts=0, body_bytes=0, header_bytes=0, attempt_keys=set()),
        lambda incoming=0: None, 2, time.monotonic() + 10)
    item = dict(source_key='fictional/mean/f054', url='https://noaa-gefs-pds.s3.amazonaws.com/fictional',
        lead_hours=54, role='provider_mean')
    raw = b'nonconstant synthetic index\nAPCP48-54\nSOILW54\n'
    selected = [dict(short_name='APCP', start=10, end=24, description='48-54 hour acc fcst', raw='APCP:ENS=ens mean'),
        dict(short_name='SOILW', start=70, end=89, description='54 hour fcst', raw='SOILW:ENS=ens mean')]
    selector = SimpleNamespace(selected_ranges=lambda item, raw, parent: selected)
    calls = []
    def transport(method, url, b):
        calls.append((method, url)); b.before(method, url); b.headers(17)
        b.event('metadata_response', request_id=b.request_id, status=200, headers={})
        if method == 'GET': b.body_charge(len(raw))
        b.event('metadata_settled', request_id=b.request_id)
        return dict(metadata=dict(size=100 if method == 'HEAD' else len(raw), etag='fictional-e',
            last_modified='fictional-t'), response_headers={}, body=raw)
    row = dict(task=item, parent=None, index_payload=None, native_cache_bytes=7)
    return SimpleNamespace(worker=worker, output=output, budget=budget, selector=selector,
        calls=calls, transport=transport, row=row, raw=raw, ranges=selected)


def test_new_adapter_exercises_frozen_head_get_budget_ranges_and_no_native(capture):
    c = capture
    ref = m.capture_parent(c.worker, c.selector, c.row, c.output, c.budget, c.transport, lambda _: None)
    value = m.read(m.checked(ref))
    assert [method for method, _ in c.calls] == ['HEAD', 'GET']
    assert c.budget.new == 2 and c.budget.body == len(c.raw) and c.budget.header == 34
    assert value['selected_native_bytes'] == 35 and value['native_cache_bytes'] == 7
    assert value['parent_retrieval']['kind'] == 'current_HEAD'
    assert value['index_retrieval']['kind'] == 'current_index_GET'
    assert c.worker.checked(value['index_payload']).read_bytes() == c.raw
    assert value['native_GRIB_GETs'] == value['model_fits_started'] == 0


def test_cached_parent_and_index_need_no_new_request_but_preserve_nonconstant_payload(capture):
    c = capture; p = c.output / 'retained.idx'; p.write_bytes(c.raw)
    c.row.update(parent=dict(size=100), index_payload=m.identity(p))
    ref = m.capture_parent(c.worker, c.selector, c.row, c.output, c.budget,
        lambda *_: pytest.fail('cache hit must not start HTTP'), lambda _: None)
    value = m.read(m.checked(ref))
    assert c.budget.new == 0 and value['index_payload'] == m.identity(p)
    assert value['index_retrieval']['kind'] == 'retained_bound_index_payload'


@pytest.mark.parametrize('mutation', ['role', 'native_cost', 'interval'])
def test_capture_refuses_changed_role_interval_or_native_bound(capture, mutation):
    c = capture
    if mutation == 'role': c.row['task']['role'] = 'control'
    elif mutation == 'native_cost': c.row['native_cache_bytes'] = 36
    else: c.ranges[0]['description'] = '0-54 hour acc fcst'
    with pytest.raises(ValueError):
        m.capture_parent(c.worker, c.selector, c.row, c.output, c.budget, c.transport, lambda _: None)
    assert not list((c.output / 'parents').iterdir())


def test_service_hold_is_propagated_without_retry_or_parent_publication(capture):
    c = capture
    def service(method, url, budget):
        c.calls.append((method, url)); raise c.worker.ServiceHold('synthetic503')
    with pytest.raises(c.worker.ServiceHold):
        m.capture_parent(c.worker, c.selector, c.row, c.output, c.budget, service, lambda _: None)
    assert len(c.calls) == 1 and not list((c.output / 'parents').iterdir())


def test_independent_frozen_metadata_accounting_accepts_real_adapter_ledger(capture):
    c = capture
    m.capture_parent(c.worker, c.selector, c.row, c.output, c.budget, c.transport, lambda _: None)
    observer = m.module(m.identity(OBSERVER), '_test_frozen_observer')
    totals, requests, responses = observer.metadata_ledger(c.budget.ledger)
    assert totals['attempts'] == 2 and totals['body'] == len(c.raw) and totals['header'] == 34
    assert len(requests) == len(responses) == 2


def test_closeout_uses_only_preallocated_reserve_without_expiry_guard(setup):
    m.MONITOR.mkdir(parents=True)
    (m.MONITOR / 'cleanup.reserve').write_bytes(bytes(m.RESERVE))
    result = m.close_hold(setup.plan, setup.authpath, 'synthetic expired resource refusal')
    receipt = m.read(result['path'])
    assert receipt['status'] == 'HOLD_INDEPENDENT_REVIEW' and receipt['cleanup_from_preallocated_reserve']
    assert (m.MONITOR / 'cleanup.reserve').stat().st_size == 0
    with pytest.raises(ValueError, match='reserve unavailable'): m.close_hold(setup.plan, setup.authpath, 'again')


def test_deploy_reserves_physical_closeout_and_refuses_redeployment(setup):
    ref = m.deploy(setup.authpath)
    assert m.read(ref['path'])['authority'] == m.identity(setup.authpath)
    reserve = m.MONITOR / 'cleanup.reserve'
    assert reserve.stat().st_size == m.RESERVE and reserve.stat().st_blocks * 512 >= m.RESERVE
    with pytest.raises(ValueError, match='redeployment'): m.deploy(setup.authpath)


def test_original_review_closes_monitor_once_without_launch_or_restart(setup, monkeypatch):
    m.deploy(setup.authpath)
    monkeypatch.setattr(m, 'now', lambda: datetime(2026, 12, 11, 16, 1, tzinfo=timezone.utc))
    monkeypatch.setattr(m, 'invoke', lambda *_: pytest.fail('No child after review'))
    result = m.execute(setup.authpath)
    receipt = m.read(result['path'])
    assert receipt['status'] == 'HOLD_INDEPENDENT_REVIEW'
    assert receipt['collector_restarts_started'] == receipt['model_fits_started'] == 0
    assert (m.MONITOR / 'started.json').is_file()
    with pytest.raises(ValueError, match='single use'): m.execute(setup.authpath)


@pytest.fixture
def terminal(setup, monkeypatch):
    ledger = setup.root / 'fictional_ledger.jsonl'
    def events(key, amount):
        return [dict(event='request', request_id=key, reserved_bytes=20,
            url='https://noaa-gefs-pds.s3.amazonaws.com/' + key + '.idx', byte_start=None, byte_end=None),
            dict(event='body_charge', request_id=key, read_bytes=amount),
            dict(event='request_complete', request_id=key)]
    ledger.write_text(''.join(json.dumps(row) + '\n' for row in events('old', 7)))
    prefix = m.identity(ledger)
    with ledger.open('a') as stream:
        stream.write(''.join(json.dumps(row) + '\n' for row in events('new', 3)))
    next_plan = put(setup.root / 'continuation_plan.json', dict(stopped_ledger_prefix=prefix))
    next_authority = put(setup.root / 'continuation_authority.json',
        dict(source=setup.plan['sources']['continuation'], plan=next_plan))
    binding = put(setup.root / 'continuation_binding.json',
        dict(source=setup.plan['sources']['continuation'], plan=next_plan, authority=next_authority))
    stage = put(setup.root / 'stage.json', dict(new_network_attempts=1))
    inventory = put(setup.root / 'inventory.json', dict(kind='fictional_inventory_checked_separately'))
    handoff = dict(kind='gefs_503_index_continuation_terminal_v1', status='INVENTORY_COMPLETE_WITH_QUARANTINE',
        counts=dict(m.COUNTS, campaign_origins=50), controller_pid=501, controller_start_ticks=7,
        child_pid=None, child_start_ticks=None, source_binding=binding, authority=next_authority,
        ancestor_failure=setup.plan['old_closed_evidence']['old_controller_invocation'],
        ledger_after=m.identity(ledger), stage_receipt=stage, inventory_ref=inventory,
        diagnostic_seed=dict(attempts=5, charged=10076160, observed=10076160, uncertain=0),
        cumulative_costs=dict(bytes=10076170, observed_bytes=10076170, uncertain_bytes=0,
            index_bytes=10, request_attempts=7, new_requests=1))
    actual_observer = m.module(m.identity(OBSERVER), '_test_actual_terminal_ledger_observer')
    monkeypatch.setattr(actual_observer, 'now', lambda: datetime(2026, 12, 11, 8, tzinfo=timezone.utc))
    cont = SimpleNamespace(terminal_handoff=lambda root: handoff)
    setup.plan['sources']['observer'] = m.identity(OBSERVER)
    monkeypatch.setattr(m, 'module', lambda ref, _: actual_observer if ref == m.identity(OBSERVER) else cont)
    checked_inventories = []
    monkeypatch.setattr(m, 'audit_inventory', lambda path, binding:
        checked_inventories.append(path) or dict(origins=50, complete_origins=49, quarantined_origins=1, qualified_tasks=173599))
    numerical = dict(completion=inventory, ledger=inventory)
    monkeypatch.setattr(m, 'numerical_boundary', lambda _: numerical)
    return SimpleNamespace(setup=setup, handoff=handoff, ledger=ledger, observer=actual_observer,
        checked_inventories=checked_inventories, numerical=numerical)


def test_new_terminal_independently_reconciles_actual_small_ancestor_plus_continuation_ledger(terminal):
    t = terminal
    result = m.terminal_boundary(t.setup.plan)
    assert result['independent_ledger_counters'] == t.handoff['cumulative_costs']
    assert t.checked_inventories == [Path(t.handoff['inventory_ref']['path'])]
    assert result['numerical'] == t.numerical
    assert m.read(t.setup.old / 'controller_status.json')['status'] == 'failed'


@pytest.mark.parametrize('mutation', ['failure', 'count', 'bool_count', 'diagnostics', 'costs', 'source', 'ancestry'])
def test_new_terminal_rejects_failed_or_inconsistent_handoff_before_any_followon(terminal, mutation):
    t = terminal; value = t.handoff
    if mutation == 'failure': value['status'] = 'TERMINAL_FAILURE'
    elif mutation == 'count': value['counts']['qualified_tasks'] = 173600
    elif mutation == 'bool_count': value['counts']['quarantined_tasks'] = True
    elif mutation == 'diagnostics': value['diagnostic_seed']['attempts'] = 10
    elif mutation == 'costs': value['cumulative_costs']['bytes'] += 1
    elif mutation == 'source':
        value['source_binding'] = put(t.setup.root / 'bad_binding.json',
            dict(source=m.identity(t.ledger)))
    else: value['ancestor_failure'] = m.identity(t.ledger)
    with pytest.raises(ValueError): m.terminal_boundary(t.setup.plan)


def test_changed_stopped_prefix_or_unsettled_request_blocks_handoff(terminal):
    t = terminal
    with t.ledger.open('a') as stream:
        stream.write(json.dumps(dict(event='request', request_id='pending', reserved_bytes=20,
            url='https://noaa-gefs-pds.s3.amazonaws.com/pending.idx')) + '\n')
    t.handoff['ledger_after'] = m.identity(t.ledger)
    with pytest.raises(ValueError, match='Pending'): m.terminal_boundary(t.setup.plan)


def test_continuation_not_terminal_yet_returns_waiting_without_any_capture(setup, monkeypatch):
    monkeypatch.setattr(m, 'module', lambda *_: SimpleNamespace(terminal_handoff=lambda root: None))
    assert m.terminal_boundary(setup.plan) is None


def test_explicit_new_inventory_validator_rejects_wrong_schema_or_51_origins(tmp_path):
    config = put(tmp_path / 'config.json', dict(origins=[]))
    oldbinding = dict(original_source=dict(configuration=config))
    p = tmp_path / 'inventory.json'
    value = dict(kind='gefs_503_index_inventory_with_quarantine_v1', status='inventory_complete_with_quarantine',
        campaign_origins=50, origins=[dict(study_origin='2021-01-23')] * 51, **m.COUNTS)
    put(p, value)
    with pytest.raises(ValueError, match='50-origin calendar'): m.audit_inventory(p, oldbinding)
    value['kind'] = 'gefs_index_inventory_with_quarantine'; put(p, value)
    with pytest.raises(ValueError, match='new inventory'): m.audit_inventory(p, oldbinding)


def test_plan_builder_actual_retained_schemas_are_compatible_read_only():
    """A genuine bounded schema smoke test prevents fixtures mirroring a wrong API."""
    tree = SOURCE.parents[1]
    value = m.build_plan(tree / 'scripts/resume_gefs_503_indices.py', tree / 'scripts/gefs_503_recovery_resources.py')
    assert value['kind'] == 'gefs_503_continuation_monitor_plan_v1'
    assert value['metadata_maximum_parents'] == 9 and value['expected_counts']['complete_origins'] == 49
    assert value['sources']['worker']['sha256'] == m.WORKER_SHA


def test_metadata_resource_guard_routes_to_new_policy_without_frozen_floor(monkeypatch):
    calls=[]
    profile=dict(fixture='profile');manifest=dict(fixture='manifest');consumer=dict(fixture='consumer')
    helper=SimpleNamespace(guard=lambda **kw:pytest.fail('The metadata helper owns the single full admission'),
        metadata_guard=lambda *args,**kw:calls.append(('metadata',args,kw)) or dict(status='ALLOW'))
    monkeypatch.setattr(m,'resources',lambda plan:helper)
    monkeypatch.setattr(m,'module',lambda *a:pytest.fail('No direct legacy resource-report entry'))
    assert m.metadata_resource_guard({},profile,manifest,consumer,8192)==dict(status='ALLOW')
    assert calls==[('metadata',(profile,manifest,consumer),dict(incoming=8192))]
    assert m.REVIEW==datetime(2026,12,11,16,tzinfo=timezone.utc)
    assert m.EXPIRY==datetime(2026,12,11,20,tzinfo=timezone.utc)


def test_actual_metadata_child_checks_dynamic_floor_before_output_or_transport(setup,monkeypatch):
    calls=[]
    child=dict(resource_manifest=put(setup.root/'manifest.json',dict(runtime='fictional')),
        consumer_authorization=put(setup.root/'consumer.json',dict(fixture=True)),
        inventory_root=str(setup.meta),output_root=str(setup.meta/'never_created'),
        historical_ledger_ancestry=[],additional_preparation_roots=[])
    childpath=setup.root/'child.json';put(childpath,child)
    @contextmanager
    def lock(*_):yield
    worker=SimpleNamespace(parent_ownership=lock,ancestry_counts=lambda _:Counter(),
        load_prior=lambda *a:(Counter(),dict(attempts=0),{}),LIMITS=dict(retained_bytes=24*1024**2))
    plan=dict(fixture=True)
    monkeypatch.setattr(m,'validate',lambda _:({},plan))
    monkeypatch.setattr(m,'terminal_boundary',lambda _:dict(
        ledger=setup.plan['sources']['continuation'],inventory=setup.plan['sources']['continuation'],
        numerical=dict(ledger=setup.plan['sources']['continuation'])))
    monkeypatch.setattr(m,'check_child',lambda *a:(worker,dict(tasks=[])))
    def floor(*args,**kw):
        calls.append(('metadata',args,kw))
        raise ValueError('Dynamic unused-capacity free-space reserve does not fit')
    helper=SimpleNamespace(packet_lock=lock,guard=lambda **kw:pytest.fail('No duplicate full admission'),
        metadata_guard=floor,METADATA_EXECUTION_QUALIFIED=True)
    monkeypatch.setattr(m,'resources',lambda _:helper)
    monkeypatch.setattr(m,'module',lambda *a:pytest.fail('A legacy auditor or selector must not load'))
    with pytest.raises(ValueError,match='Dynamic unused-capacity'):
        m.metadata_child(setup.authpath,childpath,transport=lambda *a:pytest.fail('No HTTP before admission'))
    assert len(calls)==1 and calls[0][0]=='metadata' and calls[0][2]==dict(incoming=512*1024)
    assert not Path(child['output_root']).exists()


def test_metadata_resource_guard_propagates_refusal_without_fallback_or_redundant_full_scan(monkeypatch):
    calls=[]
    def check(name):
        def call(*args,**kwargs):
            calls.append(name)
            raise ValueError('Dynamic unused-capacity free-space reserve does not fit')
        return call
    helper=SimpleNamespace(guard=lambda *a,**kw:pytest.fail('Metadata helper owns full admission'),metadata_guard=check('metadata'))
    monkeypatch.setattr(m,'resources',lambda plan:helper)
    monkeypatch.setattr(m,'module',lambda *a:pytest.fail('No frozen-floor fallback'))
    with pytest.raises(ValueError,match='Dynamic unused-capacity'):
        m.metadata_resource_guard({}, {}, {}, {}, 4096)
    assert calls==['metadata']


def test_unqualified_metadata_closes_after_terminal_reconciliation_without_child_or_http(setup,monkeypatch):
    monkeypatch.setattr(m,'resources',lambda _:SimpleNamespace(METADATA_EXECUTION_QUALIFIED=False))
    monkeypatch.setattr(m,'invoke',lambda *a:pytest.fail('Unqualified metadata cannot launch'))
    monkeypatch.setattr(m,'module',lambda *a:pytest.fail('No metadata worker or source request'))
    saved=[]
    monkeypatch.setattr(m,'save',lambda plan,path,value:saved.append((path,value)))
    ready=dict(terminal=dict(fictional=True))
    result=m.run_sample(setup.authpath,setup.authority,setup.plan,ready)
    assert saved==[(m.MONITOR/'independent_terminal.json',dict(
        kind='gefs_503_independent_terminal_handoff_v1',status='PASS',ready=ready,**m.FLAGS))]
    assert result['status']=='HOLD_METADATA_TIMING_QUALIFICATION'
    assert result['parents_completed']==result['new_attempts']==0
    assert result['metadata_maximum_parents']==setup.plan['metadata_maximum_parents']==9
    assert result['metadata_maximum_attempts']==setup.plan['metadata_maximum_attempts']==18
    assert setup.plan['pilot_seconds']==120 and setup.plan['inventory_seconds']==600
    assert all(result[k]==v for k,v in m.FLAGS.items())


def test_direct_metadata_child_refuses_before_terminal_or_transport_when_unqualified(setup,monkeypatch):
    monkeypatch.setattr(m,'resources',lambda _:SimpleNamespace(METADATA_EXECUTION_QUALIFIED=False))
    monkeypatch.setattr(m,'terminal_boundary',lambda *a:pytest.fail('Direct unqualified child cannot proceed'))
    with pytest.raises(ValueError,match='timing qualification'):
        m.metadata_child(setup.authpath,setup.root/'nonexistent_child.json',transport=lambda *a:pytest.fail('No HTTP'))
