"""A canonical URL needs its own bound request; redirects never authorize more."""
from contextlib import nullcontext
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import capture_canonical_nwm_crosswalk as m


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
    old = tmp_path/'nwm/old/receipt.json'
    old.parent.mkdir(parents=True)
    old.write_text(json.dumps(dict(response=dict(status=301, headers={'Location': m.URL}),
        accounting_settled=True, costs=dict(body=0, uncertain_body=0, uncertain_header=0))))
    monkeypatch.setattr(m, 'OLD', old)
    monkeypatch.setattr(m, 'OUTPUT', tmp_path/'nwm/canonical_r01')
    return tmp_path, old


def write_authority(root):
    p = root/'canonical.authorization.json'
    p.write_text(json.dumps(m.authority()))
    return p


def successful_transport(calls, status=200, raw=b'abc', location=None):
    def run(a, event):
        calls.append(a)
        event('request', url=a['url'], method='GET', body_wire_reservation=a['body_cap'], header_reservation=a['header_cap'])
        headers = {} if location is None else {'Location': location}
        event('response_headers', status=status, headers=headers)
        event('wire_charge', part='body', observed_bytes=len(raw), uncertain_bytes=0)
        event('settled', body=len(raw), header=40, uncertain_body=0, uncertain_header=0)
        return dict(capture=dict(body=raw, status=status, headers=headers), failure=None,
            body=len(raw), header=40, uncertain_body=0, uncertain_header=0)
    return run


def test_exact_canonical_url_is_bound_to_one_new_request_and_old_receipt(packet):
    root, old = packet
    before = old.read_bytes()
    a = m.authority()
    assert a['url'] == m.URL and a['prior_redirect'] == m.resources.identity(old)
    assert a['source'] == m.resources.identity(m.__file__)
    assert a['transport_source'] == m.resources.identity(m.transport.__file__)
    assert a['attempts'] == a['workers'] == 1 and a['body_cap'] == 600*1024
    assert a['retained_cap'] >= a['body_cap']+a['ledger_cap']+128*1024+1024
    assert a['redirects'] is a['retries'] is False
    assert old.read_bytes() == before


@pytest.mark.parametrize('change', ['missing_location', 'blank_location', 'wrong_location',
    'wrong_status', 'unsettled', 'body_charge', 'uncertain_body', 'uncertain_header'])
def test_canonical_precondition_is_not_inferred(packet, change):
    root, old = packet
    d = json.loads(old.read_text())
    if change == 'missing_location': d['response']['headers'].pop('Location')
    elif change == 'blank_location': d['response']['headers']['Location'] = ''
    elif change == 'wrong_location': d['response']['headers']['Location'] = 'https://other.test/file'
    elif change == 'wrong_status': d['response']['status'] = 200
    elif change == 'unsettled': d['accounting_settled'] = False
    elif change == 'body_charge': d['costs']['body'] = 1
    else: d['costs'][change] = 1
    old.write_text(json.dumps(d))
    with pytest.raises(ValueError, match='canonical redirect required'):
        m.authority()


def test_prior_receipt_change_after_approval_invalidates_new_authority(packet, monkeypatch):
    root, old = packet
    p = write_authority(root)
    old.write_text(old.read_text()+'\n')
    monkeypatch.setattr(m.transport, 'fetch', lambda *args: pytest.fail('Premature request'))
    with pytest.raises(ValueError, match='follow-up authority required'):
        m.execute(p)
    assert not m.OUTPUT.exists()


@pytest.mark.parametrize('change', ['body_cap', 'attempts', 'redirects', 'source'])
def test_changed_limits_or_source_refused_before_request(packet, monkeypatch, change):
    root, old = packet
    p = write_authority(root)
    a = json.loads(p.read_text())
    if change == 'source': a['source']['sha256'] = '0'*64
    elif change == 'redirects': a['redirects'] = True
    else: a[change] += 1
    p.write_text(json.dumps(a))
    monkeypatch.setattr(m.transport, 'fetch', lambda *args: pytest.fail('Premature request'))
    with pytest.raises(ValueError, match='follow-up authority required'):
        m.execute(p)
    assert not m.OUTPUT.exists()


def test_expiry_and_resource_refusal_happen_before_request(packet, monkeypatch):
    root, old = packet
    p = write_authority(root)
    monkeypatch.setattr(m.transport, 'fetch', lambda *args: pytest.fail('Premature request'))
    class Expired(FrozenDate):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 11, 20, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(m, 'datetime', Expired)
    with pytest.raises(ValueError, match='expired'):
        m.execute(p)
    assert not m.OUTPUT.exists()
    monkeypatch.setattr(m, 'datetime', FrozenDate)
    def refuse(*args, **kwargs):
        raise ValueError('Resource hold')
    monkeypatch.setattr(m.resources, 'guard', refuse)
    with pytest.raises(ValueError, match='Resource hold'):
        m.execute(p)
    assert not m.OUTPUT.exists()


def test_one_success_retains_native_without_altering_old_receipt(packet, monkeypatch):
    root, old = packet
    before = old.read_bytes()
    p = write_authority(root)
    calls = []
    monkeypatch.setattr(m.transport, 'fetch', successful_transport(calls))
    receipt = m.execute(p)
    assert receipt['status'] == 'CAPTURED' and receipt['accounting_settled'] is True
    assert receipt['no_following'] is receipt['full_native_response_retained'] is True
    assert receipt['source_adopted'] is False and receipt['model_fits_started'] == 0
    assert gzip.decompress((m.OUTPUT/'response.gz').read_bytes()) == b'abc'
    assert old.read_bytes() == before and len(calls) == 1
    with pytest.raises(ValueError, match='already attempted'):
        m.execute(p)
    assert len(calls) == 1


def test_new_redirect_stops_at_single_capture(packet, monkeypatch):
    root, old = packet
    p = write_authority(root)
    calls = []
    monkeypatch.setattr(m.transport, 'fetch', successful_transport(calls, status=302,
        raw=b'', location='https://other.test/file'))
    receipt = m.execute(p)
    assert receipt['status'] == 'HOLD' and receipt['response']['status'] == 302
    assert receipt['no_following'] is True and len(calls) == 1


def test_interruption_records_full_unsettled_exposure(packet, monkeypatch):
    root, old = packet
    p = write_authority(root)
    def interrupted(a, event):
        event('request', url=a['url'], method='GET')
        raise RuntimeError('Interrupted')
    monkeypatch.setattr(m.transport, 'fetch', interrupted)
    receipt = m.execute(p)
    assert receipt['status'] == 'HOLD' and receipt['accounting_settled'] is False
    assert receipt['unsettled_cap_exposure'] == dict(body=600*1024, header=16384)
    assert receipt['full_native_response_retained'] is False
