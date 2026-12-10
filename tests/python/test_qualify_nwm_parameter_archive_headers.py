"""Offline framing, accounting and source-scope checks for two HEADs only."""
import copy
from datetime import datetime, timedelta, timezone
import fcntl
import importlib.util
import io
import json
from pathlib import Path
import socket
import time
import pytest

PATH = Path(__file__).resolve().parents[2]/'scripts/qualify_nwm_parameter_archive_headers.py'
if not PATH.exists():
    PATH = Path(__file__).with_name('qualify_nwm_parameter_archive_headers.py')
spec = importlib.util.spec_from_file_location('nwm_header_packet', PATH)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **kw: pytest.fail('Actual network forbidden'))


class HeaderStream(io.BytesIO):
    observed = 0

    def read(self, n=-1):
        raise AssertionError('A HEAD implementation must never read a response body')

    def readline(self, n=-1):
        raw = super().readline(n)
        self.observed += len(raw)
        return raw


class Sock:
    def __init__(self, raw):
        self.stream = HeaderStream(raw)

    def makefile(self, mode, buffering=0):
        assert buffering == 0
        return self.stream

    def settimeout(self, value):
        assert 0 < value <= 30


class Connection:
    def __init__(self, raw):
        self.sock, self.calls, self.closed = Sock(raw), [], False

    def request(self, *args, **kwargs):
        self.calls.append((args, kwargs))

    def getresponse(self):
        value = self.response_class(self.sock, method='HEAD')
        value.begin()
        return value

    def close(self):
        self.closed = True


def response(status=200, extra=b'', body=b''):
    return b'HTTP/1.1 '+str(status).encode()+b' Result\r\n'+extra+b'\r\n'+body


def budget(tmp_path, guard=lambda **kwargs: None):
    return m.Budget(tmp_path, guard, time.monotonic()+30)


def run(tmp_path, raw, task=None):
    b, c = budget(tmp_path), Connection(raw)
    value = m.request_once(task or m.tasks()[0], b, lambda *a, **kw: c)
    return value, b, c


def prepare_packet(tmp_path, monkeypatch):
    output = tmp_path/'packet'
    output.mkdir()
    monkeypatch.setattr(m, 'OUTPUT', output)
    monkeypatch.setattr(m, 'STAGE', tmp_path)
    p = m.plan()
    plan_path, auth_path = tmp_path/'plan.json', tmp_path/'authorization.json'
    plan_path.write_bytes(m.encoded(p))
    guard = tmp_path/'guard.py'
    guard.write_text('# Offline bound guard fixture\n')
    auth = dict(kind='nwm_parameter_archive_headers_authorization_v1', root_review_approved=True,
        network_token='root_serial_nwm_headers_r01', plan=m.identity(plan_path), sources=m.sources(),
        limits=m.LIMITS, output=str(output), resource_guard=m.identity(guard),
        expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=3)).isoformat(),
        external_timeout_seconds=120, external_cleanup_seconds=15)
    auth_path.write_bytes(m.encoded(auth))
    return output, plan_path, auth_path


def mock_transport(calls, wires=None):
    def transport(task, b):
        calls.append(task)
        raw = next(wires) if wires is not None else response(extra=b'Content-Length: 9999999999\r\nAccept-Ranges: bytes\r\n')
        c = Connection(raw)
        return m.request_once(task, b, lambda *a, **kw: c)
    return transport


def test_plan_binds_prior_costs_advertised_selectors_and_unknown_pilots():
    p = m.plan()
    assert len(p['tasks']) == 2 and all(t['method'] == 'HEAD' for t in p['tasks'])
    assert p['parent']['costs']['attempts'] == 4
    assert p['parent']['costs']['body'] == 68190 and p['parent']['uncertain_body'] == 65536
    assert all(r['production_applicability'] == 'UNKNOWN' for r in p['applicability_pilots'])
    assert p['no_GET_or_body_read'] and not p['source_adopted'] and not p['fitting_authorized']


def test_native_head_never_reads_body_despite_huge_content_length(tmp_path):
    head = response(extra=b'Content-Length: 999999999999\r\nContent-Type: application/gzip\r\nAccept-Ranges: bytes\r\n')
    value, b, c = run(tmp_path, head+b'x'*100000)
    assert c.calls[0][0][0] == 'HEAD' and len(c.calls) == 1 and c.closed
    assert c.sock.stream.observed == len(head)
    assert b.costs['body'] == b.costs['uncertain_body'] == 0
    assert b.costs['header'] == len(head) and b.costs['uncertain_header'] == 0
    assert value['analysis']['object_bytes_if_advertised'] == 999999999999
    assert value['analysis']['advertised_byte_ranges'] and not value['analysis']['byte_range_behavior_tested']
    assert value['analysis']['production_applicability'] == 'UNKNOWN'
    assert m.reconcile(tmp_path/'requests.jsonl')['costs'] == b.costs


@pytest.mark.parametrize('status,extra', [(404,b''),(405,b''),(503,b'Retry-After: 60\r\n'),
    (302,b'Location: https://example.invalid/elsewhere\r\n'),(200,b'Retry-After: 60\r\n')])
def test_endpoint_errors_are_recorded_without_get_redirect_retry_or_body(tmp_path, status, extra):
    value, b, c = run(tmp_path, response(status, extra+b'Content-Length: 20000000000\r\n', b'not-read'))
    assert value['analysis']['status'] == 'HOLD_ENDPOINT_OR_SERVICE'
    assert len(c.calls) == 1 and b.costs['body'] == 0
    with pytest.raises(ValueError, match='repeated'):
        m.request_once(m.tasks()[0], b, lambda *a, **kw: pytest.fail('Retry attempted'))


def test_missing_size_and_encoding_remain_metadata_without_container_inference(tmp_path):
    value, b, c = run(tmp_path, response(extra=b'Content-Encoding: gzip\r\nTransfer-Encoding: chunked\r\n'))
    assert value['analysis']['object_bytes_if_advertised'] is None
    assert value['analysis']['native_layout'] == 'UNKNOWN_NOT_INSPECTED'
    assert b.costs['body'] == 0 and c.closed


@pytest.mark.parametrize('extra', [b'Content-Length: 2\r\nContent-Length: 3\r\n',
    b'ETag: a\r\nETag: b\r\n', b'Content-Length: -1\r\n',
    b'Content-Length: 9223372036854775808\r\n', b'ETag: '+b'a'*1100+b'\r\n'])
def test_ambiguous_or_invalid_header_metadata_stops_without_body(tmp_path, extra):
    b, c = budget(tmp_path), Connection(response(extra=extra, body=b'not-read'))
    with pytest.raises(ValueError):
        m.request_once(m.tasks()[0], b, lambda *a, **kw: c)
    assert c.closed and b.costs['body'] == 0
    assert m.reconcile(tmp_path/'requests.jsonl')['costs'] == b.costs


@pytest.mark.parametrize('raw', [b'', b'HTTP/1.1 200 OK\r\nETag: abc',
    b'HTTP/1.1 200 OK\r\nX-Large: '+b'x'*20000+b'\r\n\r\n'])
def test_incomplete_or_oversized_native_headers_charge_full_reservation(tmp_path, raw):
    b, c = budget(tmp_path), Connection(raw)
    with pytest.raises(Exception):
        m.request_once(m.tasks()[0], b, lambda *a, **kw: c)
    assert b.costs['header'] == 16384 and b.costs['body'] == 0
    assert m.reconcile(tmp_path/'requests.jsonl')['costs'] == b.costs


def test_interim_100_headers_are_included_in_observed_cost(tmp_path):
    raw = b'HTTP/1.1 100 Continue\r\n\r\n'+response(extra=b'Content-Length: 100\r\n')
    value, b, _ = run(tmp_path, raw)
    assert value['status'] == 200 and b.costs['header'] == len(raw)
    assert b.capture['header'] == raw


@pytest.mark.parametrize('change', ['method','url','query','cap','deadline','attempts','header'])
def test_changed_or_exhausted_task_refused_before_egress(tmp_path, change):
    task = copy.deepcopy(m.tasks()[0])
    b = budget(tmp_path)
    if change == 'method': task['method'] = 'GET'
    elif change == 'url': task['url'] = task['url'].replace('.tar.gz','.nc')
    elif change == 'query': task['url'] += '?download=1'
    elif change == 'cap': task['header_reservation'] = 32768
    elif change == 'deadline': b.deadline = 0
    elif change == 'attempts': b.costs['attempts'] = 2
    else: b.costs['header'] = 32768
    with pytest.raises(ValueError):
        m.request_once(task, b, lambda *a, **kw: pytest.fail('Unexpected egress'))
    assert not (tmp_path/'requests.jsonl').exists()


def test_slow_guard_cannot_send_after_deadline(tmp_path):
    b = budget(tmp_path)
    b.guard = lambda **kwargs: setattr(b, 'deadline', time.monotonic()-1)
    c = Connection(response())
    with pytest.raises(ValueError, match='before HEAD'):
        m.request_once(m.tasks()[0], b, lambda *a, **kw: c)
    assert not c.calls and b.costs['header'] == 16384


def test_slow_tls_cannot_send_head_after_deadline(tmp_path):
    b = budget(tmp_path)
    class SlowTLS(Connection):
        def connect(self):
            b.deadline = time.monotonic()-1
    c = SlowTLS(response())
    with pytest.raises(ValueError, match='before HEAD send'):
        m.request_once(m.tasks()[0], b, lambda *a, **kw: c)
    assert not c.calls and c.closed
    assert b.costs['header'] == b.costs['uncertain_header'] == 16384
    assert m.reconcile(tmp_path/'requests.jsonl')['costs'] == b.costs


def test_private_qualified_reader_has_zero_body_cap_and_no_imported_helper_globals():
    reader = m.wire_reader()
    assert reader.__init__.__globals__['LIMITS']['response_body_wire_bytes'] == 0
    assert 'gauge' not in reader.__init__.__globals__
    charges = dict(deadline=time.monotonic()+2, body=0, header=0, uncertain_header=0, uncertain_body=0)
    stream = reader(io.BytesIO(b'x'), charges)
    stream.header = False
    with pytest.raises(ValueError):
        stream.read(1)
    assert charges['body'] == 0


def test_durable_open_request_and_partial_settlement_charge_full_header_reservation(tmp_path):
    b = budget(tmp_path)
    b.before(m.tasks()[0])
    p = tmp_path/'requests.jsonl'
    with p.open('ab') as stream: stream.write(b'{"event":"request_settled"')
    value = m.reconcile(p)
    assert value['unsettled'] and value['incomplete_tail']
    assert value['costs']['header'] == value['costs']['uncertain_header'] == 16384
    assert value['costs']['body'] == 0


def test_failed_durable_reservation_cannot_send_or_increment_attempt(tmp_path, monkeypatch):
    b = budget(tmp_path)
    monkeypatch.setattr(b, 'event', lambda *a, **kw: (_ for _ in ()).throw(OSError('fixture disk failure')))
    with pytest.raises(OSError):
        m.request_once(m.tasks()[0], b, lambda *a, **kw: pytest.fail('Egress without reservation'))
    assert b.costs['attempts'] == 0


def test_execute_two_headers_replay_and_single_use(tmp_path, monkeypatch):
    output, pp, ap = prepare_packet(tmp_path, monkeypatch)
    calls, guards = [], []
    result = m.execute(pp, ap, lambda **kw: guards.append(kw), mock_transport(calls))
    assert len(calls) == 2 and len(guards) == 4
    assert result['status'] == 'HEAD_PACKET_COMPLETE_SOURCE_QUALIFICATION_HELD'
    assert result['new_phase_costs']['attempts'] == 2 and result['new_phase_costs']['body'] == 0
    assert result['cumulative_costs']['attempts'] == 6 and result['cumulative_costs']['body'] == 68190
    assert m.retained(output) < 32768 and not list(output.glob('*.gz'))
    assert m.replay(output/'receipt.json')['network_requests'] == 0
    with pytest.raises(ValueError, match='restart'):
        m.execute(pp, ap, lambda **kw: None, mock_transport([]))


def test_endpoint_hold_does_not_repeat_or_block_other_independent_head(tmp_path, monkeypatch):
    output, pp, ap = prepare_packet(tmp_path, monkeypatch)
    calls = []
    wires = iter([response(404, b'Content-Length: 500\r\n'), response(extra=b'Content-Length: 1000\r\n')])
    result = m.execute(pp, ap, lambda **kw: None, mock_transport(calls, wires))
    assert len(calls) == 2 and result['responses'][0]['analysis']['status'] == 'HOLD_ENDPOINT_OR_SERVICE'
    assert result['responses'][1]['analysis']['status'] == 'CURRENT_OBJECT_HEADERS_CAPTURED'
    assert not result['source_eligible'] and m.replay(output/'receipt.json')['new_phase_costs']['body'] == 0


def test_settlement_failure_produces_conservative_hold_receipt(tmp_path, monkeypatch):
    output, pp, ap = prepare_packet(tmp_path, monkeypatch)
    original = m.Budget.event
    def event(self, kind, **kw):
        if kind == 'request_settled': raise OSError('fixture interrupted settlement')
        return original(self, kind, **kw)
    monkeypatch.setattr(m.Budget, 'event', event)
    result = m.execute(pp, ap, lambda **kw: None, mock_transport([]))
    assert result['status'] == 'HOLD' and result['accounting']['unsettled']
    assert result['new_phase_costs']['header'] == result['new_phase_costs']['uncertain_header'] == 16384
    assert m.replay(output/'receipt.json')['new_phase_costs']['header'] == 16384


def test_second_task_resource_failure_does_not_reuse_first_capture(tmp_path, monkeypatch):
    output, pp, ap = prepare_packet(tmp_path, monkeypatch)
    count = 0
    def guard(**kwargs):
        nonlocal count
        count += 1
        if count == 3: raise ValueError('fixture shared capacity hold')
    result = m.execute(pp, ap, guard, mock_transport([]))
    assert result['status'] == 'HOLD' and result['new_phase_costs']['attempts'] == 1
    assert result['responses'][1]['name'] == 'v21_labelled'
    assert result['responses'][1]['request_not_sent'] and 'native_header' not in result['responses'][1]
    assert not (output/'v21_labelled.headers.bin').exists()


@pytest.mark.parametrize('field,value', [('root_review_approved',False),('network_token','other'),
    ('external_timeout_seconds',300),('external_cleanup_seconds',0),
    ('expires_utc','2020-01-01T00:00:00Z')])
def test_bad_or_expired_authority_refused_before_marker(tmp_path, monkeypatch, field, value):
    output, pp, ap = prepare_packet(tmp_path, monkeypatch)
    a = m.read(ap)
    a[field] = value
    ap.write_bytes(m.encoded(a))
    with pytest.raises(ValueError):
        m.execute(pp, ap, lambda **kw: pytest.fail('Invalid authority reached admission'))
    assert not (output/'network.used.json').exists()


def test_shared_packet_lock_contention_has_no_egress_or_single_use_marker(tmp_path, monkeypatch):
    output, pp, ap = prepare_packet(tmp_path, monkeypatch)
    with (tmp_path/'packet.lock').open('a+b') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            m.execute(pp, ap, lambda **kw: pytest.fail('Lock contention reached admission'))
    assert not (output/'network.used.json').exists()


def test_replay_refuses_changed_header_or_false_acceptance(tmp_path, monkeypatch):
    output, pp, ap = prepare_packet(tmp_path, monkeypatch)
    m.execute(pp, ap, lambda **kw: None, mock_transport([]))
    p = output/'receipt.json'
    r = m.read(p)
    r['source_eligible'] = True
    p.write_bytes(m.encoded(r))
    with pytest.raises(ValueError, match='acceptance'):
        m.replay(p)
    r['source_eligible'] = False
    p.write_bytes(m.encoded(r))
    h = output/'unsuffixed.headers.bin'
    h.write_bytes(h.read_bytes().replace(b'9999999999', b'1111111111'))
    with pytest.raises(ValueError, match='changed'):
        m.replay(p)


def test_packet_output_and_closure_are_bounded(tmp_path):
    with pytest.raises(ValueError, match='retention'):
        m.write(tmp_path, 'too-large', b'x'*m.LIMITS['retained_bytes'])
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('kind,size', [('json',1024**2+1),('ledger',8193)])
def test_oversized_local_sources_refused_before_full_read(tmp_path, kind, size):
    path = tmp_path/'oversized'
    with path.open('wb') as stream:
        stream.truncate(size)
    with pytest.raises(ValueError):
        (m.read if kind == 'json' else m.reconcile)(path)
