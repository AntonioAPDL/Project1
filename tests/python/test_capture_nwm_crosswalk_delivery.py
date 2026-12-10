"""Offline delivery adapter checks; opaque test queries never use real tokens."""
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
import capture_nwm_crosswalk_delivery as m
import capture_targeted_nwm_crosswalk as original

TEST_LOCATION = m.DELIVERY_PATH+'?url_download=true&zipped=false&aggregation=false'


class FrozenDate(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 12, 10, 23, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *args, **kwargs: pytest.fail('Unexpected live network'))
    monkeypatch.setattr(m, 'datetime', FrozenDate)


@pytest.fixture
def packet(tmp_path, monkeypatch):
    monkeypatch.setattr(m.resources, 'ROOT', tmp_path)
    monkeypatch.setattr(m.resources, 'packet_lock', nullcontext)
    monkeypatch.setattr(m.resources, 'guard', lambda *args, **kwargs: {'status': 'ALLOW'})
    (tmp_path/'resource.authorization.json').write_text('{}')
    prior_authority = tmp_path/'canonical.authority.json'
    prior_authority.write_text(json.dumps(dict(kind='targeted_nwm_crosswalk_canonical_capture_v1',
        url=m.CANONICAL_URL, attempts=1, redirects=False,
        transport_source=m.resources.identity(original.__file__), wire=m.resources.identity(original.WIRE))))
    old = tmp_path/'nwm/canonical_r01/receipt.json'
    old.parent.mkdir(parents=True)
    old.write_text(json.dumps(dict(kind='targeted_nwm_crosswalk_canonical_capture_v1',
        authority=m.resources.identity(prior_authority), response=dict(status=302, headers={'Location': TEST_LOCATION}),
        accounting_settled=True, full_native_response_retained=True,
        costs=dict(body=0, uncertain_body=0, uncertain_header=0))))
    monkeypatch.setattr(m, 'OLD', old)
    monkeypatch.setattr(m, 'OUTPUT', tmp_path/'nwm/delivery_r01')
    return tmp_path, old


def write_authority(root):
    path = root/'delivery.authority.json'
    path.write_text(json.dumps(m.authority()))
    return path


def test_authority_binds_new_exact_route_without_mutating_original_validator(packet):
    root, old = packet
    before_old = old.read_bytes()
    before_source = Path(original.__file__).read_bytes()
    before_validator = original.valid_url
    a = m.authority()
    assert a['url'] == 'https://www.hydroshare.org'+TEST_LOCATION
    assert a['transport_validator_adapter'] == m.INJECTION_ID
    assert a['prior_redirect'] == m.resources.identity(old)
    assert a['transport_source'] == m.resources.identity(original.__file__)
    assert a['body_cap'] == 600*1024 and a['header_cap'] == 16384
    assert a['attempts'] == a['workers'] == 1 and a['seconds'] == 90
    assert a['redirects'] is a['retries'] is False
    assert old.read_bytes() == before_old and Path(original.__file__).read_bytes() == before_source
    assert original.valid_url is before_validator
    with pytest.raises(ValueError):
        original.valid_url(a['url'])


@pytest.mark.parametrize('location', [
    '', None, 'https://other.test'+TEST_LOCATION, 'http://www.hydroshare.org'+TEST_LOCATION,
    'https://www.hydroshare.org:443'+TEST_LOCATION,
    m.DELIVERY_PATH, m.DELIVERY_PATH+'?test=1#fragment',
    m.DELIVERY_PATH.replace(m.RESOURCE, 'other')+'?test=1',
    m.DELIVERY_PATH.replace('RouteLinks.tar.gz', 'Other.tar.gz')+'?test=1',
    TEST_LOCATION+'\r\nExtra: header',
])
def test_delivery_route_is_exact_and_not_arbitrary(location):
    with pytest.raises(ValueError):
        m.delivery_url(location)


@pytest.mark.parametrize('change', ['missing_location', 'duplicate_location', 'wrong_status', 'unsettled', 'incomplete', 'uncertain'])
def test_old_http302_is_a_required_bound_precondition(packet, change):
    root, old = packet
    d = json.loads(old.read_text())
    if change == 'missing_location': d['response']['headers'] = {}
    elif change == 'duplicate_location': d['response']['headers']['location'] = TEST_LOCATION
    elif change == 'wrong_status': d['response']['status'] = 301
    elif change == 'unsettled': d['accounting_settled'] = False
    elif change == 'incomplete': d['full_native_response_retained'] = False
    else: d['costs']['uncertain_header'] = 1
    old.write_text(json.dumps(d))
    with pytest.raises(ValueError):
        m.authority()


class FakeSocket:
    def makefile(self, mode, buffering=0):
        assert buffering == 0
        return io.BytesIO(b'HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\nabc')
    def settimeout(self, value):
        assert 0 < value <= 30


class FakeConnection:
    requests = []
    def __init__(self, *args, **kwargs):
        self.sock = FakeSocket()
    def connect(self):
        pass
    def request(self, *args, **kwargs):
        self.requests.append((args, kwargs))
    def getresponse(self):
        r = self.response_class(self.sock)
        r.begin()
        return r
    def close(self):
        pass


def test_actual_frozen_transport_preserves_the_bound_query_in_get(packet):
    root, old = packet
    a = m.authority()
    module = m.load_transport(a['transport_source'], a['url'])
    module.datetime = FrozenDate
    FakeConnection.requests = []
    events = []
    result = module.fetch(a, lambda kind, **fields: events.append(dict(event=kind, **fields)), FakeConnection)
    assert result['capture']['body'] == b'abc' and result['failure'] is None
    assert FakeConnection.requests[0][0] == ('GET', TEST_LOCATION)
    assert len(FakeConnection.requests) == 1 and events[-1]['event'] == 'settled'
    with pytest.raises(ValueError, match='exact bound delivery URL'):
        module.valid_url(a['url']+'&extra=1')


def install_fake_transport(monkeypatch, *, status=200, interrupted=False):
    original_loader = m.load_transport
    calls = []
    def load(ref, exact_url):
        module = original_loader(ref, exact_url)
        def fetch(a, event):
            calls.append(a['url'])
            event('request', url=a['url'], method='GET', body_wire_reservation=a['body_cap'], header_reservation=a['header_cap'])
            if interrupted:
                raise RuntimeError('Forced interruption')
            headers = {} if status == 200 else {'Location': '/another-unapproved-route'}
            event('response_headers', status=status, headers=headers)
            event('wire_charge', part='body', observed_bytes=3, uncertain_bytes=0)
            event('settled', body=3, header=40, uncertain_body=0, uncertain_header=0)
            return dict(capture=dict(body=b'abc', status=status, headers=headers), failure=None,
                body=3, header=40, uncertain_body=0, uncertain_header=0)
        module.fetch = fetch
        return module
    monkeypatch.setattr(m, 'load_transport', load)
    return calls


def test_success_is_exclusive_and_preserves_prior_attempt(packet, monkeypatch):
    root, old = packet
    before = old.read_bytes()
    path = write_authority(root)
    calls = install_fake_transport(monkeypatch)
    receipt = m.execute(path)
    assert receipt['status'] == 'CAPTURED' and receipt['full_native_response_retained'] is True
    assert receipt['accounting_settled'] is receipt['earlier_redirect_attempts_preserved'] is True
    assert receipt['source_adopted'] is False and receipt['model_fits_started'] == 0
    assert gzip.decompress((m.OUTPUT/'response.gz').read_bytes()) == b'abc'
    assert len(calls) == 1 and old.read_bytes() == before
    with pytest.raises(ValueError, match='already attempted'):
        m.execute(path)
    assert len(calls) == 1


def test_new_redirect_is_held_without_following(packet, monkeypatch):
    root, old = packet
    path = write_authority(root)
    calls = install_fake_transport(monkeypatch, status=302)
    receipt = m.execute(path)
    assert receipt['status'] == 'HOLD' and receipt['response']['status'] == 302
    assert receipt['no_following'] is True and len(calls) == 1


def test_abandoned_delivery_records_full_unsettled_exposure(packet, monkeypatch):
    root, old = packet
    path = write_authority(root)
    calls = install_fake_transport(monkeypatch, interrupted=True)
    receipt = m.execute(path)
    assert receipt['status'] == 'HOLD' and receipt['accounting_settled'] is False
    assert receipt['unsettled_cap_exposure'] == dict(body=600*1024, header=16384)
    assert len(calls) == 1


def test_changed_query_or_prior_identity_invalidates_authority(packet, monkeypatch):
    root, old = packet
    path = write_authority(root)
    a = json.loads(path.read_text())
    a['url'] += '&extra=1'
    path.write_text(json.dumps(a))
    calls = install_fake_transport(monkeypatch)
    with pytest.raises(ValueError, match='follow-up authority required'):
        m.execute(path)
    assert not calls and not m.OUTPUT.exists()
    path.write_text(json.dumps(m.authority()))
    old.write_text(old.read_text()+'\n')
    with pytest.raises(ValueError, match='follow-up authority required'):
        m.execute(path)
    assert not calls and not m.OUTPUT.exists()


def test_expiry_and_resource_refusal_precede_delivery(packet, monkeypatch):
    root, old = packet
    path = write_authority(root)
    calls = install_fake_transport(monkeypatch)
    class Expired(FrozenDate):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 11, 20, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(m, 'datetime', Expired)
    with pytest.raises(ValueError, match='expired'):
        m.execute(path)
    assert not calls and not m.OUTPUT.exists()
    monkeypatch.setattr(m, 'datetime', FrozenDate)
    def refuse(*args, **kwargs):
        raise ValueError('Resource hold')
    monkeypatch.setattr(m.resources, 'guard', refuse)
    with pytest.raises(ValueError, match='Resource hold'):
        m.execute(path)
    assert not calls and not m.OUTPUT.exists()
