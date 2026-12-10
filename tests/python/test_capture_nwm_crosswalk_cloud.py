"""Cloud follow-up has exact object scope and reuses immutable execution code."""
from contextlib import nullcontext
import gzip
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import capture_nwm_crosswalk_cloud as m
import capture_nwm_crosswalk_delivery as delivery
import capture_targeted_nwm_crosswalk as transport

TEST_URL = 'https://'+m.HOST+m.OBJECT_PATH+'?test_signature=fixture_only'


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *args, **kwargs: pytest.fail('Unexpected live network'))


@pytest.fixture
def packet(tmp_path, monkeypatch):
    monkeypatch.setattr(m.resources, 'ROOT', tmp_path)
    monkeypatch.setattr(m.resources, 'packet_lock', nullcontext)
    monkeypatch.setattr(m.resources, 'guard', lambda *args, **kwargs: {'status': 'ALLOW'})
    (tmp_path/'resource.authorization.json').write_text('{}')
    pa = tmp_path/'delivery.authority.json'
    pa.write_text(json.dumps(dict(kind='targeted_nwm_crosswalk_delivery_capture_v1', attempts=1, redirects=False,
        source=m.resources.identity(delivery.__file__), transport_source=m.resources.identity(transport.__file__))))
    old = tmp_path/'nwm/delivery_r01/receipt.json'
    old.parent.mkdir(parents=True)
    old.write_text(json.dumps(dict(kind='targeted_nwm_crosswalk_delivery_capture_v1',
        authority=m.resources.identity(pa), accounting_settled=True, full_native_response_retained=True,
        response=dict(status=302, headers={'Location': TEST_URL}),
        costs=dict(body=0, uncertain_body=0, uncertain_header=0))))
    monkeypatch.setattr(m, 'OLD', old)
    monkeypatch.setattr(m, 'OUTPUT', tmp_path/'nwm/cloud_r01')
    return tmp_path, old


def write_authority(root):
    p = root/'cloud.authority.json'
    p.write_text(json.dumps(m.authority()))
    return p


@pytest.mark.parametrize('url', ['', None, TEST_URL.replace('https:', 'http:'),
    TEST_URL.replace(m.HOST, 'other.test'), TEST_URL.replace(m.HOST, m.HOST+':443'),
    TEST_URL.replace(m.RESOURCE, 'other'), TEST_URL.replace('RouteLinks.tar.gz', 'other.tar.gz'),
    TEST_URL.split('?')[0], TEST_URL+'#fragment', TEST_URL+'\r\nExtra: header'])
def test_exact_https_cloud_object_required(url):
    with pytest.raises(ValueError):
        m.cloud_url(url)


def test_authority_binds_both_frozen_adapters_and_preserves_original_namespaces(packet):
    root, old = packet
    before = old.read_bytes()
    validator = delivery.delivery_url
    original_validator = transport.valid_url
    a = m.authority()
    assert a['url'] == TEST_URL and a['kind'] == m.KIND
    assert a['source'] == m.resources.identity(m.__file__)
    assert a['delivery_adapter_source'] == m.resources.identity(delivery.__file__)
    assert a['transport_source'] == m.resources.identity(transport.__file__)
    assert a['body_cap'] == 600*1024 and a['header_cap'] == 16384 and a['seconds'] == 90
    assert a['attempts'] == a['workers'] == 1 and a['redirects'] is a['retries'] is False
    assert delivery.delivery_url is validator and transport.valid_url is original_validator
    assert old.read_bytes() == before
    owner = m.delivery_namespace(a['delivery_adapter_source'])
    private_transport = owner.load_transport(a['transport_source'], a['url'])
    assert private_transport.valid_url(a['url']).path == m.OBJECT_PATH+'?test_signature=fixture_only'
    with pytest.raises(ValueError):
        private_transport.valid_url(a['url']+'&different=1')


@pytest.mark.parametrize('change', ['location', 'duplicate', 'status', 'settlement', 'uncertain'])
def test_prior_302_must_be_complete_and_exact(packet, change):
    root, old = packet
    d = json.loads(old.read_text())
    if change == 'location': d['response']['headers'] = {}
    elif change == 'duplicate': d['response']['headers']['location'] = TEST_URL
    elif change == 'status': d['response']['status'] = 301
    elif change == 'settlement': d['accounting_settled'] = False
    else: d['costs']['uncertain_body'] = 1
    old.write_text(json.dumps(d))
    with pytest.raises(ValueError):
        m.authority()


def fake_namespace(monkeypatch, *, status=200, interrupted=False):
    actual = m.delivery_namespace
    calls = []
    def namespace(ref):
        owner = actual(ref)
        loader = owner.load_transport
        def load(transport_ref, exact_url):
            module = loader(transport_ref, exact_url)
            def fetch(a, event):
                calls.append(a['url'])
                event('request', url=a['url'], method='GET', body_wire_reservation=a['body_cap'], header_reservation=a['header_cap'])
                if interrupted:
                    raise RuntimeError('Interrupted')
                event('response_headers', status=status, headers={})
                event('wire_charge', part='body', observed_bytes=3, uncertain_bytes=0)
                event('settled', body=3, header=40, uncertain_body=0, uncertain_header=0)
                return dict(capture=dict(body=b'abc', status=status, headers={}), failure=None,
                    body=3, header=40, uncertain_body=0, uncertain_header=0)
            module.fetch = fetch
            return module
        owner.load_transport = load
        return owner
    monkeypatch.setattr(m, 'delivery_namespace', namespace)
    return calls


def test_reused_executor_keeps_one_capture_and_prior_immutable(packet, monkeypatch):
    root, old = packet
    before = old.read_bytes()
    p = write_authority(root)
    calls = fake_namespace(monkeypatch)
    r = m.execute(p)
    assert r['kind'] == m.KIND and r['status'] == 'CAPTURED'
    assert r['no_following'] is r['accounting_settled'] is True
    assert gzip.decompress((m.OUTPUT/'response.gz').read_bytes()) == b'abc'
    assert old.read_bytes() == before and len(calls) == 1
    with pytest.raises(ValueError, match='already attempted'):
        m.execute(p)
    assert len(calls) == 1


@pytest.mark.parametrize('status,interrupted', [(302, False), (500, False), (200, True)])
def test_cloud_redirect_error_or_interruption_stops(packet, monkeypatch, status, interrupted):
    root, old = packet
    p = write_authority(root)
    calls = fake_namespace(monkeypatch, status=status, interrupted=interrupted)
    r = m.execute(p)
    assert r['status'] == 'HOLD' and r['no_following'] is True and len(calls) == 1
    if interrupted:
        assert r['accounting_settled'] is False
        assert r['unsettled_cap_exposure'] == dict(body=600*1024, header=16384)


def test_changed_query_or_resource_refusal_precedes_network(packet, monkeypatch):
    root, old = packet
    p = write_authority(root)
    a = json.loads(p.read_text())
    a['url'] += '&extra=1'
    p.write_text(json.dumps(a))
    calls = fake_namespace(monkeypatch)
    with pytest.raises(ValueError, match='Exact cloud delivery authority'):
        m.execute(p)
    assert not calls and not m.OUTPUT.exists()
    p.write_text(json.dumps(m.authority()))
    def refuse(*args, **kwargs):
        raise ValueError('Resource hold')
    monkeypatch.setattr(m.resources, 'guard', refuse)
    with pytest.raises(ValueError, match='Resource hold'):
        m.execute(p)
    assert not calls and not m.OUTPUT.exists()
