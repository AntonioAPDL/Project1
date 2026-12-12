"""Independent offline controller and real frozen HTTP-parser compatibility checks."""
from collections import Counter
import importlib.util
import io
import json
from pathlib import Path
import sys
import time
import pytest

SCRIPTS = Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0, str(SCRIPTS))
import prepare_gefs_expanded_scope as scope
import inventory_rolling_gefs_metadata as transport

SPEC = importlib.util.spec_from_file_location('expanded_metadata_tests', SCRIPTS/'run_gefs_expanded_metadata.py')
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)

TASK = scope.source_task('2021-01-23', 'provider_mean', 54)
TASK['historical_targets'] = ['2021-01-25']
URL = TASK['url']
STAMP = 'Sat, 23 Jan 2021 04:27:05 GMT'


def raw_index(role='provider_mean', prefix=False):
    marker = ('ENS=' if prefix else '')+('ens mean' if role == 'provider_mean' else 'low-res ctl')
    descriptions = [('HGT', 'surface', '54 hour fcst'),
                    ('SOILW', '0-0.1 m below ground', '54 hour fcst'),
                    ('APCP', 'surface', '48-54 hour acc fcst'),
                    ('TMP', 'surface', '54 hour fcst')]
    return ''.join(f'{i+1}:{offset}:d=2021012300:{variable}:{level}:{description}:{marker}\n'
                   for i, (offset, (variable, level, description)) in enumerate(zip([0, 10, 30, 50], descriptions))).encode()


def response(body=b'', status=200, **headers):
    values = {'Content-Length': str(len(body)), 'ETag': '"generation"', 'Last-Modified': STAMP, **headers}
    return (f'HTTP/1.1 {status} status\r\n'+''.join(f'{key}: {value}\r\n' for key, value in values.items())+'\r\n').encode()+body


def connection(raw, calls):
    class Socket:
        def makefile(self, *args):
            return io.BytesIO(raw)
    class Connection:
        def __init__(self, *args, **kwargs): calls.append(('new', args, kwargs))
        def request(self, method, path, headers): self.method = method; calls.append((method, path, headers))
        def getresponse(self):
            result = self.response_class(Socket(), method=self.method); result.begin(); return result
        def close(self): calls.append(('close',))
    return Connection


def budget(tmp_path, allowed=None, guard=None, deadline=None, prior_costs=None):
    return m.Budget(tmp_path, allowed or [('HEAD', URL), ('GET', URL+'.idx')],
                    guard or (lambda *args, **kwargs: None),
                    time.monotonic()+30 if deadline is None else deadline,
                    prior_costs=prior_costs)


def test_real_frozen_head_parser_with_new_budget(tmp_path):
    b = budget(tmp_path); calls = []
    result = transport.request_once('HEAD', URL, b, connection(response(b'unread', **{'Content-Length': '20000000'}), calls))
    assert result['metadata']['size'] == 20000000 and result['body'] == b''
    assert b.body == 0 and b.header > 0
    assert len([c for c in calls if c[0] == 'new']) == 1


def test_real_frozen_index_parser_with_new_budget(tmp_path):
    b = budget(tmp_path, [('GET', URL+'.idx')]); raw = raw_index(); calls = []
    result = transport.request_once('GET', URL+'.idx', b, connection(response(raw), calls))
    assert result['body'] == raw and b.body == len(raw)
    assert b.uncertain_body == b.uncertain_header == 0
    assert len([c for c in calls if c[0] == 'new']) == 1


@pytest.mark.parametrize('method,url', [('GET', URL), ('HEAD', URL+'.idx'), ('GET', URL+'.idx?renew=1'),
    ('GET', URL.replace('https:', 'http:')+'.idx'), ('GET', URL.replace('noaa-gefs-pds.s3.amazonaws.com', 'other.test')+'.idx')])
def test_native_alias_or_other_host_refused_before_wire(tmp_path, method, url):
    b = budget(tmp_path)
    with pytest.raises(ValueError):
        transport.request_once(method, url, b, lambda *a, **k: pytest.fail('No wire expected'))


def test_unlisted_allowed_transport_query_refused_before_wire(tmp_path):
    b = budget(tmp_path, [('HEAD', URL)])
    with pytest.raises(ValueError):
        transport.request_once('GET', URL+'.idx', b, lambda *a, **k: pytest.fail('Unlisted request'))


@pytest.mark.parametrize('status,headers', [(503, {}), (429, {}), (200, {'Retry-After': '900'})])
def test_no_service_retry_and_full_failed_get_exposure_charged(tmp_path, status, headers):
    b = budget(tmp_path, [('GET', URL+'.idx')]); calls = []
    with pytest.raises(ValueError):
        transport.request_once('GET', URL+'.idx', b, connection(response(b'failure body', status, **headers), calls))
    assert b.body == b.uncertain_body == 128*1024
    assert len([c for c in calls if c[0] == 'new']) == 1
    with pytest.raises(ValueError): b.before('GET', URL+'.idx')


@pytest.mark.parametrize('headers', [
    {'Location': 'https://other.test/'}, {'Content-Encoding': 'gzip'}, {'Transfer-Encoding': 'chunked'},
    {'Content-Length': '131073'}, {'Content-Length': '-1'}, {'ETag': ''},
])
def test_bad_framing_generation_metadata_never_body_read_or_retry(tmp_path, headers):
    b = budget(tmp_path, [('GET', URL+'.idx')]); calls = []
    with pytest.raises(ValueError):
        transport.request_once('GET', URL+'.idx', b, connection(response(b'unread', **headers), calls))
    assert b.body == b.uncertain_body == 128*1024
    assert len([c for c in calls if c[0] == 'new']) == 1


def test_truncated_body_keeps_full_reservation(tmp_path):
    b = budget(tmp_path, [('GET', URL+'.idx')])
    with pytest.raises(ValueError):
        transport.request_once('GET', URL+'.idx', b, connection(response(b'abc', **{'Content-Length': '10'}), []))
    assert b.body == 128*1024 and b.uncertain_body == 128*1024-3


def test_header_bound_uses_actual_frozen_reader(tmp_path):
    b = budget(tmp_path)
    with pytest.raises(ValueError):
        transport.request_once('HEAD', URL, b, connection(response(**{'Huge': 'x'*17000}), []))
    assert b.header == 16*1024


def test_wall_expiry_precedes_request(tmp_path):
    b = budget(tmp_path, deadline=time.monotonic()-1)
    with pytest.raises(ValueError): b.before('HEAD', URL)


def test_repeated_exact_head_cannot_obtain_new_attempt(tmp_path):
    b = budget(tmp_path)
    b.before('HEAD', URL)
    with pytest.raises(ValueError): b.before('HEAD', URL)


@pytest.mark.parametrize('role,prefix', [('provider_mean', False), ('provider_mean', True), ('control', True)])
def test_selected_literal_index_role_grammars_and_offsets(role, prefix):
    task = scope.source_task('2021-01-23', role, 54)
    selected = m.selected_ranges(task, raw_index(role, prefix), 70)
    by_var = {row['short_name']: row for row in selected}
    assert len(selected) == 2
    assert (by_var['SOILW']['start'], by_var['SOILW']['end']) == (10, 29)
    assert (by_var['APCP']['start'], by_var['APCP']['end']) == (30, 49)


@pytest.mark.parametrize('old,new', [
    (b'd=2021012300', b'd=2021012200'),
    (b'0-0.1 m below ground', b'0-1 m below ground'),
    (b'48-54 hour acc fcst', b'0-54 hour acc fcst'),
    (b'ens mean', b'low-res ctl'),
    (b'2:10:', b'2:0:'),
    (b'3:30:', b'5:30:'),
    (b'4:50:', b'4:90:'),
])
def test_selected_wrong_issue_layer_interval_role_offsets_or_order_refused(old, new):
    with pytest.raises(ValueError): m.selected_ranges(TASK, raw_index().replace(old, new), 70)


def test_duplicate_selected_variable_refused():
    raw = raw_index().replace(b'APCP:surface:48-54 hour acc fcst', b'SOILW:0-0.1 m below ground:54 hour fcst')
    with pytest.raises(ValueError): m.selected_ranges(TASK, raw, 70)


def test_overlarge_index_refused():
    with pytest.raises(ValueError): m.selected_ranges(TASK, raw_index()+b' '*131072, 70)


def test_zero_or_unbounded_parent_size_refused():
    with pytest.raises(ValueError): m.selected_ranges(TASK, raw_index(), 0)


def test_all_preparation_source_flags_remain_false():
    for key in ('source_adopted', 'input_release_promoted', 'fitting_authorized', 'old_allowances_reset', 'article_changed'):
        assert m.FLAGS[key] is False
    assert m.FLAGS['model_fits_started'] == 0


def test_exact_actual_proposal_pilot_complement_and_query_sets():
    path = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_preparation_20261212_r01/scope/metadata_plan.json')
    if not path.exists(): pytest.skip('Source-bound integration proposal absent outside project server')
    plan = scope.read(path)
    pilot = m.chunk_groups(plan, 'pilot'); remaining = m.chunk_groups(plan, 'remaining')
    p = [i for group in pilot for i in group['row_indices']]
    r = [i for group in remaining for i in group['row_indices']]
    assert len(p) == len(set(p)) == 32
    assert len(r) == len(set(r)) == 5176
    assert set(p) == set(plan['pilot_row_indices'])
    assert not set(p) & set(r) and set(p) | set(r) == set(range(5208))
    assert len(m.query_order([plan['rows'][i] for i in p])) == 64
    assert len(m.query_order([plan['rows'][i] for i in r])) == 10352
    assert {q for q in m.query_order(plan['rows'])} == {(q['method'], q['url']) for q in plan['requests']}


def test_controller_read_accepts_actual_manifest_above_old_8mib_limit():
    path = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_preparation_20261212_r01/scope/metadata_plan.json')
    if not path.exists(): pytest.skip('Project integration manifest not present')
    assert path.stat().st_size > 8*1024**2
    assert m.read(path)['counts']['parents'] == 5208


@pytest.mark.parametrize('header', ['Content-Length: 3', 'ETag: "other-generation"'])
def test_duplicate_http_generation_or_length_header_refused(tmp_path, header):
    b = budget(tmp_path, [('GET', URL+'.idx')])
    raw = response(b'abc').replace(b'\r\n\r\n', ('\r\n'+header+'\r\n\r\n').encode(), 1)
    with pytest.raises(ValueError):
        transport.request_once('GET', URL+'.idx', b, connection(raw, []))
    assert b.body == b.uncertain_body == 128*1024


def test_midbody_wall_expiry_conservatively_settles_failed_query(tmp_path):
    b = budget(tmp_path, [('GET', URL+'.idx')]); calls = []
    Original = connection(response(b'x'*20000), calls)
    class Expiring(Original):
        def getresponse(self):
            result = super().getresponse(); original_read = result.read
            def read(length):
                raw = original_read(length)
                b.deadline = time.monotonic()-1
                return raw
            result.read = read
            return result
    with pytest.raises(ValueError):
        transport.request_once('GET', URL+'.idx', b, Expiring)
    assert b.body == 128*1024 and b.uncertain_body == 128*1024-16384
    assert len([c for c in calls if c[0] == 'new']) == 1


def test_nonselected_index_initialization_also_must_match_parent_issue():
    raw = raw_index().replace(b'1:0:d=2021012300', b'1:0:d=2021012200')
    with pytest.raises(ValueError): m.selected_ranges(TASK, raw, 70)


@pytest.mark.parametrize('prior,method,url', [
    ({'body_bytes': 64*1024**2-128*1024+1}, 'GET', URL+'.idx'),
    ({'header_bytes': 16*1024**2-16*1024+1}, 'HEAD', URL),
])
def test_body_header_caps_include_prior_pilot_spending(tmp_path, prior, method, url):
    b = budget(tmp_path, [(method, url)], prior_costs=prior)
    with pytest.raises(ValueError): b.before(method, url)
    assert b.summary()['requests'] == 0


def test_pending_request_blocks_next_query(tmp_path):
    b = budget(tmp_path); b.before('HEAD', URL)
    with pytest.raises(ValueError): b.before('GET', URL+'.idx')
    assert b.summary()['unsettled_requests'] == 1


def test_per_response_charge_cannot_exceed_reserved_body(tmp_path):
    b = budget(tmp_path, [('GET', URL+'.idx')]); b.before('GET', URL+'.idx')
    with pytest.raises(ValueError): b.body_charge(128*1024+1)
    assert b.body == 0


def test_settled_successful_http_counts_match_independent_reader(tmp_path):
    allowed = [('HEAD', URL), ('GET', URL+'.idx')]
    b = budget(tmp_path, allowed)
    transport.request_once('HEAD', URL, b, connection(response(**{'Content-Length': '70'}), []))
    transport.request_once('GET', URL+'.idx', b, connection(response(raw_index()), []))
    replay = m.replay_ledger(b.ledger, allowed)
    assert replay['costs'] == b.summary()
    assert replay['order'] == allowed
    counts, states = scope.metadata_ledger(b.ledger.read_bytes())
    assert counts == {scope.exact(method, url): 1 for method, url in allowed}
    assert all(item['status'] == 200 and item['settled'] for item in states.values())


def test_failed_http_ledger_is_settled_but_uncertain_and_spent(tmp_path):
    allowed = [('GET', URL+'.idx')]; b = budget(tmp_path, allowed)
    with pytest.raises(ValueError):
        transport.request_once('GET', URL+'.idx', b, connection(response(status=503), []))
    replay = m.replay_ledger(b.ledger, allowed)
    assert replay['costs'] == b.summary()
    assert replay['costs']['unsettled_requests'] == 0
    assert replay['costs']['uncertain_body_bytes'] == 128*1024
    assert replay['responses']['1']['status'] == 503


def test_chunk_ledger_truncation_is_not_a_complete_request(tmp_path):
    b = budget(tmp_path, [('HEAD', URL)])
    transport.request_once('HEAD', URL, b, connection(response(**{'Content-Length': '70'}), [])); b.close()
    p = b.ledger; p.write_bytes(p.read_bytes().rstrip(b'\n'))
    with pytest.raises(ValueError): m.replay_ledger(p, [('HEAD', URL)])


def test_unbound_or_repeated_settlement_refused(tmp_path):
    b = budget(tmp_path)
    with pytest.raises(ValueError): b.event('metadata_settled', request_id='1')
    b.before('HEAD', URL); b.event('metadata_settled', request_id='1')
    with pytest.raises(ValueError): b.event('metadata_settled', request_id='1')


def test_clock_failure_after_reservation_retains_request_ancestry(tmp_path):
    b = budget(tmp_path, [('HEAD', URL)])
    b.before('HEAD', URL); b.deadline = time.monotonic()-1
    replay = m.replay_ledger(b.ledger, [('HEAD', URL)])
    assert replay['costs']['requests'] == replay['costs']['unsettled_requests'] == 1
    with pytest.raises(ValueError): b.before('HEAD', URL)


@pytest.mark.parametrize('prior', [{'body_bytes': -1}, {'header_bytes': -1}, {'body_bytes': True},
                                   {'header_bytes': 0.0}, {'body_bytes': 64*1024**2+1},
                                   {'header_bytes': 16*1024**2+1}])
def test_prior_cost_schema_cannot_weaken_total_caps(tmp_path, prior):
    with pytest.raises(ValueError): budget(tmp_path, prior_costs=prior)


def launch_fixture(tmp_path, monkeypatch):
    auth_path = tmp_path/'pilot.authority.json'; auth_path.write_text('{}')
    a = dict(root=str(tmp_path), phase='pilot', wall_seconds=1800, sources=[])
    monkeypatch.setattr(m, 'authority', lambda *args, **kwargs: (a, {}, {}))
    return auth_path


@pytest.mark.parametrize('spent_name', ['pilot.launch.json', 'pilot.final.json'])
def test_spent_phase_never_spawns_another_worker(tmp_path, monkeypatch, spent_name):
    path = launch_fixture(tmp_path, monkeypatch); (tmp_path/spent_name).write_text('{}')
    monkeypatch.setattr(m.subprocess, 'Popen', lambda *a, **k: pytest.fail('Spent phase cannot launch'))
    with pytest.raises(ValueError): m.launch(path)


def test_observer_record_failure_closes_both_new_children(tmp_path, monkeypatch):
    import supervise_gefs_partial_batches as supervision
    path = launch_fixture(tmp_path, monkeypatch)
    children = []; stopped = []
    class Child:
        def __init__(self, argv, **kwargs):
            self.pid = 1000000+len(children); self.argv = argv; children.append(self)
    def record(child, argv, source):
        if len(children) == 2: raise ValueError('Observer record fixture failure')
        return dict(pid=child.pid, start_ticks=1, argv=argv, source=source)
    monkeypatch.setattr(m.subprocess, 'Popen', Child)
    monkeypatch.setattr(supervision, 'record', record)
    monkeypatch.setattr(supervision, 'stop_child', lambda child, witness: stopped.append(child.pid))
    with pytest.raises(ValueError, match='Observer record'): m.launch(path)
    assert len(children) == 2
    assert stopped == [children[1].pid, children[0].pid]


@pytest.mark.parametrize('worker_process', [True, False])
def test_actual_disposable_child_inherits_compatible_kernel_limits(worker_process):
    import subprocess
    import resource
    def outer():
        resource.setrlimit(resource.RLIMIT_AS, (512*1024**2, 2*1024**3))
        resource.setrlimit(resource.RLIMIT_CPU, (600, 14520))
        resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 32*1024**2))
        resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    code = ('import sys,json,resource;sys.path.insert(0,'+repr(str(SCRIPTS))+');'
            'import run_gefs_expanded_metadata as e;e.limits('+repr(worker_process)+');'
            'print(json.dumps({k:list(resource.getrlimit(getattr(resource,k))) for k in '
            '("RLIMIT_AS","RLIMIT_CPU","RLIMIT_FSIZE","RLIMIT_NOFILE")}))')
    done = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True,
                          preexec_fn=outer, timeout=30, check=True)
    limits = json.loads(done.stdout)
    assert limits['RLIMIT_AS'] == [2*1024**3, 2*1024**3]
    assert limits['RLIMIT_CPU'] == ([14400, 14520] if worker_process else [600, 660])
    assert limits['RLIMIT_FSIZE'] == ([32*1024**2]*2 if worker_process else [4*1024**2]*2)
    assert limits['RLIMIT_NOFILE'] == [128, 128]


def watch_fixture(tmp_path, monkeypatch, *, alive):
    import guard_gefs_existing_parent as pinned
    import audit_gefs_expanded_phase as auditor
    path = launch_fixture(tmp_path, monkeypatch)
    source = m.identity(Path(m.__file__).resolve())
    target = dict(pid=1000001, start_ticks=1, argv=['worker-fixture'], source=source)
    (tmp_path/'pilot.launch.json').write_text(json.dumps(dict(worker=target, deadline_epoch=time.time()-1 if alive else time.time()+30)))
    state = {'alive': alive}; calls = []; hooks = []; signals = []
    monkeypatch.setattr(m, 'process', lambda pid: dict(pid=pid, exists=True, alive=True, start_ticks=2, argv=['watch-fixture']))
    monkeypatch.setattr(pinned, 'process_identity', lambda pid: dict(pid=pid, exists=state['alive'], alive=state['alive'], start_ticks=1, argv=target['argv']))
    def send(record, number, check):
        check(); signals.append(number); state['alive'] = False
    monkeypatch.setattr(pinned, '_send_pinned', send)
    monkeypatch.setattr(m.signal, 'signal', lambda *args: None)
    monkeypatch.setattr(m.signal, 'setitimer', lambda *args: None)
    monkeypatch.setattr(m.sys, 'addaudithook', lambda hook: hooks.append(hook))
    monkeypatch.setattr(auditor, 'audit_phase', lambda p: calls.append(p) or dict(status='PASS'))
    return path, calls, hooks, signals


def test_watcher_replays_only_after_physical_worker_closure(tmp_path, monkeypatch):
    path, calls, hooks, signals = watch_fixture(tmp_path, monkeypatch, alive=False)
    result = m.watch(path)
    assert result['status'] == 'PASS' and result['process_closed'] is True
    assert calls == [path] and signals == [] and len(hooks) == 1
    for event in ('socket.connect', 'socket.getaddrinfo', 'subprocess.Popen'):
        with pytest.raises(RuntimeError): hooks[0](event, ())


def test_existing_final_file_cannot_hide_live_worker_or_justify_replay(tmp_path, monkeypatch):
    path, calls, hooks, signals = watch_fixture(tmp_path, monkeypatch, alive=True)
    (tmp_path/'pilot.final.json').write_text('{"status":"PASS"}')
    result = m.watch(path)
    assert result['status'] == 'HOLD' and result['process_closed'] is True
    assert signals == [m.signal.SIGTERM] and calls == [] and hooks == []
    assert result['signals'] == [m.signal.SIGTERM]
