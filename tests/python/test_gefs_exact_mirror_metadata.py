import json
from pathlib import Path
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0, str(SCRIPTS))
import gefs_exact_mirror_metadata as m


def test_exact_finite_metadata_plan():
    p = m.plan()
    assert p['method'] == 'HEAD'
    assert p['maximum_wire_attempts'] == 2
    assert p['body_allowance_bytes'] == 0
    assert p['urls'] == [m.BASE+m.h.KEY, m.BASE+m.h.KEY+'.idx']
    assert p['native_download'] is p['source_adoption'] is p['collector_resumption'] is False


def test_no_authorization_no_request(tmp_path):
    class Never:
        def open(self, *args, **kwargs):
            pytest.fail('No request may occur without bound authorization')
    with pytest.raises(FileNotFoundError):
        m.execute(tmp_path, Never())


def test_qualified_head_routine_refuses_other_objects(tmp_path):
    old = m.h.URLS
    m.h.URLS = m.URLS
    try:
        with pytest.raises(ValueError, match='exact registered'):
            m.h.head_once(m.BASE+'other', None, tmp_path/'ledger')
    finally:
        m.h.URLS = old
    assert not (tmp_path/'ledger').exists()


def authorize(tmp_path, monkeypatch):
    native = tmp_path/'native.json'
    native.write_text(json.dumps({'status':'complete','transport_clean':True,
        'combined_request_attempts':57328,'combined_source_body_bytes':309549904}))
    audit = tmp_path/'audit.json'
    audit.write_text(json.dumps({'status':'quarantined','derived_ranges':[]}))
    cfg = tmp_path/'sources'; cfg.mkdir()
    (cfg/'gefs_remaining_origins_20261208.json').write_text(json.dumps({'resource_limits':
        {'maximum_total_attempts':1041600,'source_body_bytes':40000000000}}))
    monkeypatch.setattr(m.h, 'CAMPAIGN', tmp_path)
    monkeypatch.setattr(m.h, 'free_guard', lambda root: None)
    auth = {'plan':m.plan(),'root_review_approved':True,
        'source':m.h.identity(Path(m.__file__)), 'helper':m.h.identity(Path(m.h.__file__)),
        'native_acquisition':m.h.identity(native),'native_audit':m.h.identity(audit),
        'protected':[m.h.identity(native),m.h.identity(audit)]}
    (tmp_path/'authorization.json').write_text(json.dumps(auth))


class HeadResponse:
    status = 200
    headers = {'Content-Length':'13000000','ETag':'"same-file"',
               'Last-Modified':'Mon, 04 Oct 2021 14:28:31 GMT'}
    def __init__(self, url): self.url, self.closed = url, False
    def geturl(self): return self.url
    def close(self): self.closed = True
    def read(self, *args): pytest.fail('HEAD must never read a response body')


def test_complete_and_exclusive_no_fresh_allowance(tmp_path, monkeypatch):
    authorize(tmp_path, monkeypatch)
    class Client:
        def __init__(self): self.responses = []
        def open(self, request, timeout):
            assert request.get_method() == 'HEAD' and timeout == 30
            response = HeadResponse(request.full_url)
            self.responses.append(response)
            return response
    client = Client()
    receipt = m.execute(tmp_path, client)
    assert receipt['status'] == 'complete'
    assert receipt['wire_attempts'] == 2
    assert receipt['combined_request_attempts'] == receipt['combined_attempts_conservative_bound'] == 57330
    assert receipt['body_bytes_observed'] == receipt['body_bytes_charged'] == 0
    assert receipt['protected_unchanged']
    assert all(response.closed for response in client.responses)
    with pytest.raises(FileExistsError): m.execute(tmp_path, client)
    assert len(client.responses) == 2


def test_error_consumes_reserved_window_and_restores_allowlist(tmp_path, monkeypatch):
    authorize(tmp_path, monkeypatch)
    old = m.h.URLS
    class Failing:
        def open(self, request, timeout): raise OSError('fixture transport failure')
    receipt = m.execute(tmp_path, Failing())
    assert receipt['status'] == 'failed'
    assert receipt['wire_attempts'] == 1
    assert receipt['lifetime_reserved_attempts'] == 2
    assert receipt['combined_attempts_conservative_bound'] == 57330
    assert receipt['body_bytes_charged'] == 0
    assert m.h.URLS == old
    with pytest.raises(FileExistsError): m.execute(tmp_path, Failing())
