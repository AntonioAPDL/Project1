"""Offline finite transport and durable output checks for the single NWM GET."""
from contextlib import nullcontext
from datetime import datetime, timezone
import gzip
import io
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import capture_targeted_nwm_crosswalk as m


class FrozenDate(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 12, 10, 23, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *args, **kwargs: pytest.fail('Unexpected live network'))
    monkeypatch.setattr(m, 'datetime', FrozenDate)


class Fragments(io.BytesIO):
    def read(self, n=-1):
        return super().read(min(3, n) if n >= 0 else 3)


class FakeSocket:
    def __init__(self, raw, fragmented=False):
        self.raw, self.fragmented = raw, fragmented

    def makefile(self, mode, buffering=0):
        assert buffering == 0
        return Fragments(self.raw) if self.fragmented else io.BytesIO(self.raw)

    def settimeout(self, timeout):
        assert 0 < timeout <= 30


class FakeConnection:
    data = b''
    fragmented = False
    requests = []
    connects = 0

    def __init__(self, *args, **kwargs):
        self.sock = FakeSocket(self.data, self.fragmented)

    def connect(self):
        type(self).connects += 1

    def request(self, *args, **kwargs):
        type(self).requests.append((args, kwargs))

    def getresponse(self):
        response = self.response_class(self.sock)
        response.begin()
        return response

    def close(self):
        pass


def authority(body_cap=256*1024):
    return m.authority(m.INVENTORY_URL, 'inventory_r01', body_cap=body_cap)


def fetch(raw, monkeypatch, *, cap=256*1024, fragmented=False):
    FakeConnection.data = raw
    FakeConnection.fragmented = fragmented
    FakeConnection.requests = []
    events = []
    result = m.fetch(authority(cap), lambda name, **fields: events.append(dict(event=name, **fields)), FakeConnection)
    return result, events


@pytest.mark.parametrize('url', [
    'http://www.hydroshare.org/hsapi/resource/'+m.RESOURCE+'/files/',
    'https://hydroshare.org/hsapi/resource/'+m.RESOURCE+'/files/',
    'https://www.hydroshare.org:443/hsapi/resource/'+m.RESOURCE+'/files/',
    m.INVENTORY_URL+'?page=2', m.INVENTORY_URL+'#next',
    'https://www.hydroshare.org/resource/other/data/contents/a.csv',
    'https://www.hydroshare.org/resource/'+m.RESOURCE+'/data/contents/../a.csv',
    'https://www.hydroshare.org/resource/'+m.RESOURCE+'/data/contents/%61.csv',
])
def test_exact_published_resource_scope(url):
    with pytest.raises(ValueError):
        m.valid_url(url)


def test_chunk_framing_charged_and_no_member_following(monkeypatch):
    raw = b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n3\r\nabc\r\n0\r\n\r\n'
    result, events = fetch(raw, monkeypatch, fragmented=True)
    assert result['capture']['body'] == b'abc'
    assert result['body'] == 13 and result['header'] == raw.index(b'\r\n\r\n')+4
    assert result['failure'] is None
    assert result['uncertain_body'] == result['uncertain_header'] == 0
    assert len(FakeConnection.requests) == 1
    assert FakeConnection.requests[0][0] == ('GET', '/hsapi/resource/'+m.RESOURCE+'/files/')
    assert events[0]['event'] == 'request' and events[-1]['event'] == 'settled'
    assert sum(row.get('observed_bytes', 0) for row in events if row.get('part') == 'body') == 13


def test_fragmented_content_length_is_read_to_actual_completion(monkeypatch):
    result, events = fetch(b'HTTP/1.1 200 OK\r\nContent-Length: 6\r\n\r\nabcdef', monkeypatch, fragmented=True)
    assert result['capture']['body'] == b'abcdef' and result['body'] == 6
    assert result['failure'] is None and result['uncertain_body'] == 0


@pytest.mark.parametrize('raw', [
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\na',
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\nTransfer-Encoding: chunked\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\nContent-Length: 4\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nContent-Length: 4\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n3\r\nabc\r\n',
])
def test_failure_preserves_full_body_charge_and_one_attempt(raw, monkeypatch):
    result, events = fetch(raw, monkeypatch, cap=32)
    assert result['failure'] and result['body'] == 32
    assert result['uncertain_body'] > 0
    assert len(FakeConnection.requests) == 1 and events[-1]['event'] == 'settled'


def test_http_redirect_body_is_captured_without_following(monkeypatch):
    result, events = fetch(b'HTTP/1.1 302 Found\r\nContent-Length: 3\r\nLocation: https://elsewhere.test/\r\n\r\nerr', monkeypatch)
    assert result['capture']['status'] == 302 and result['capture']['body'] == b'err'
    assert len(FakeConnection.requests) == 1 and result['body'] == 3


def test_slow_connect_never_sends_get_after_deadline(monkeypatch):
    ticks = [0.0]
    monkeypatch.setattr(m.time, 'monotonic', lambda: ticks[0])
    class Slow(FakeConnection):
        requests = []
        def connect(self):
            ticks[0] = 91.0
    events = []
    Slow.data = b'HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n'
    result = m.fetch(authority(), lambda name, **fields: events.append(dict(event=name, **fields)), Slow)
    assert Slow.requests == []
    assert result['failure'] and result['body'] == 256*1024
    assert result['uncertain_header'] == 16384


def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(m.resources, 'ROOT', tmp_path)
    monkeypatch.setattr(m.resources, 'packet_lock', nullcontext)
    monkeypatch.setattr(m.resources, 'guard', lambda *args, **kwargs: {'status': 'ALLOW'})
    (tmp_path/'resource.authorization.json').write_text('{}')
    a = authority()
    path = tmp_path/'authority.json'
    path.write_text(json.dumps(a))
    return path, tmp_path/'nwm/inventory_r01'


def test_resource_refusal_precedes_packet_and_request(tmp_path, monkeypatch):
    path, output = setup(tmp_path, monkeypatch)
    def refuse(*args, **kwargs):
        raise ValueError('Resource hold')
    monkeypatch.setattr(m.resources, 'guard', refuse)
    monkeypatch.setattr(m, 'fetch', lambda *args, **kwargs: pytest.fail('Premature request'))
    with pytest.raises(ValueError, match='Resource hold'):
        m.execute(path)
    assert not output.exists()


def test_exclusive_capture_retains_native_and_closed_ledger(tmp_path, monkeypatch):
    path, output = setup(tmp_path, monkeypatch)
    FakeConnection.data = b'HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\nabc'
    FakeConnection.requests = []
    monkeypatch.setattr(m.http.client, 'HTTPSConnection', FakeConnection)
    receipt = m.execute(path)
    assert receipt['status'] == 'CAPTURED' and gzip.decompress((output/'response.gz').read_bytes()) == b'abc'
    assert receipt['costs']['body'] == 3 and receipt['costs']['uncertain_body'] == 0
    assert receipt['accounting_settled'] is receipt['full_native_response_retained'] is True
    assert receipt['unsettled_cap_exposure'] is None
    rows = [json.loads(line) for line in (output/'requests.jsonl').read_text().splitlines()]
    assert rows[0]['event'] == 'request' and rows[-1]['event'] == 'settled'
    assert not receipt['source_adopted'] and receipt['model_fits_started'] == 0
    with pytest.raises(ValueError, match='already attempted'):
        m.execute(path)
    assert len(FakeConnection.requests) == 1


def test_abandoned_ledger_retains_explicit_unsettled_cap_exposure(tmp_path, monkeypatch):
    path, output = setup(tmp_path, monkeypatch)
    def interrupted(a, event):
        event('request', url=a['url'], method='GET', body_wire_reservation=a['body_cap'], header_reservation=a['header_cap'])
        raise RuntimeError('Forced interruption before settlement')
    monkeypatch.setattr(m, 'fetch', interrupted)
    receipt = m.execute(path)
    assert receipt['status'] == 'HOLD'
    assert receipt['unsettled_cap_exposure']['body'] == 256*1024
    assert receipt['unsettled_cap_exposure']['header'] == 16384
    assert receipt['accounting_settled'] is receipt['full_native_response_retained'] is False
    assert (output/'requests.jsonl').exists()


def test_incomplete_chunked_entity_preserves_available_partial_without_claiming_complete(tmp_path, monkeypatch):
    path, output = setup(tmp_path, monkeypatch)
    # The first chunk is complete; the second is cut short. HTTPResponse reports
    # the already decoded first chunk as IncompleteRead.partial.
    FakeConnection.data = (b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n'
        b'3\r\nabc\r\n3\r\nxy')
    FakeConnection.requests = []
    monkeypatch.setattr(m.http.client, 'HTTPSConnection', FakeConnection)
    receipt = m.execute(path)
    assert receipt['status'] == 'HOLD' and 'IncompleteRead' in receipt['failure']
    assert gzip.decompress((output/'response.gz').read_bytes()) == b'abc'
    assert receipt['body_bytes'] == 3 and receipt['full_native_response_retained'] is False
    assert receipt['accounting_settled'] is True and receipt['unsettled_cap_exposure'] is None
    assert receipt['costs']['body'] == 256*1024 and receipt['costs']['uncertain_body'] > 0
    assert len(FakeConnection.requests) == 1


@pytest.mark.parametrize('key,value', [('root_review_approved', False), ('attempts', 2), ('retries', True)])
def test_changed_authority_refused_before_request(tmp_path, monkeypatch, key, value):
    path, output = setup(tmp_path, monkeypatch)
    a = json.loads(path.read_text())
    a[key] = value
    path.write_text(json.dumps(a))
    monkeypatch.setattr(m, 'fetch', lambda *args, **kwargs: pytest.fail('Premature request'))
    with pytest.raises(ValueError, match='reviewed crosswalk authority'):
        m.execute(path)
    assert not output.exists()
