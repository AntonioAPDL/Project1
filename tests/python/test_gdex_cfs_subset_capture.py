"""Fake POST/response fixtures only; no real credentials or requests."""
import copy
import io
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access
import gdex_cfs_subset_capture as mod

FAKE = 'OFFLINE_SUBSET_TOKEN_12345_NOT_A_CREDENTIAL'
CONTROL = {'dataset': 'ds093.1', 'date': '199301010000/to/199301012300',
           'param': 'PRATE', 'level': 'SFC:0', 'nlat': '37.1', 'slat': '37.0',
           'wlon': '-122.1', 'elon': '-122.0'}
SUCCESS = b'{"status":"ok","http_response":200,"error_messages":[],"data":{"request_id":"1234567"}}'


class Response(io.BytesIO):
    def __init__(self, raw=SUCCESS, status=200, headers=None):
        super().__init__(raw)
        self.status = status
        self.headers = {'Content-Length': str(len(raw)), **(headers or {})}
        self.reads = 0
    def read(self, count):
        self.reads += 1
        return super().read(count)


def collector(tmp_path):
    root = tmp_path / 'test_runtime' / 'capture'
    result = capture.BoundedCapture(root, pace_seconds=0)
    # This isolated recorder fixture supplies the same closed extended ledger
    # shape as the separately tested preserved-fork C amendment. No source
    # history or credential data is imported, and no real POST is authorized.
    extended = dict(capture.POLICY, C=capture.PACKAGE_C_POLICY)
    with result._state() as state:
        state['policy'] = copy.deepcopy(extended)
        state['policy_amendments'] = [{'fixture_only': True}]
        state['packages']['C'] = {'attempts': 0, 'charged_bytes': 0, 'observed_bytes': 0,
            'active': 0, 'reserved_bytes': 0, 'logical_keys': []}
        state['hosts']['tds.gdex.ucar.edu'] = {'blocked': True, 'reason': 'HTTP429', 'recovery': {'used': 1}}
    result.policy = copy.deepcopy(extended)
    return result


def no_secrets(root):
    for path in root.rglob('*'):
        if path.is_file():
            assert FAKE.encode() not in path.read_bytes(), str(path)


def test_POST_identity_uses_exact_canonical_body_and_cached_success_never_resubmits(tmp_path):
    c = collector(tmp_path)
    seen = []
    def wire(request, timeout):
        seen.append(request)
        assert timeout == 30 and request.get_method() == 'POST'
        assert request.full_url == mod.URL + '?token=' + FAKE
        assert request.data == capture.canonical(CONTROL)
        return Response()
    result = mod.submit_once(c, CONTROL, FAKE, wire=wire)
    assert result['transport_complete'] and result['application_qualified']
    assert result['request_id'] == '1234567' and result['new_requests'] == 1
    assert result['authenticated_access_established'] is True
    assert result['charged_bytes'] == result['observed_bytes'] == len(SUCCESS)
    row = c.snapshot()['requests'][result['request_key']]
    assert row['identity']['method'] == row['attempt_records'][0]['task']['method'] == 'POST'
    assert row['identity']['request_body_sha256'] == capture.sha(seen[0].data)
    assert row['identity']['url'] == mod.URL and row['lifetime_attempts'] == 1
    assert result['request_key'] != capture.transport_key(row['attempt_records'][0]['task'])
    replay = mod.submit_once(c, dict(reversed(list(CONTROL.items()))), FAKE,
        wire=lambda *a, **k: pytest.fail('Cached POST repeated'))
    assert replay['new_requests'] == replay['charged_bytes'] == 0
    assert replay['request_id'] == '1234567' and len(seen) == 1
    assert replay['authenticated_access_established'] is False
    assert result['cumulative_resources']['hosts']['tds.gdex.ucar.edu']['recovery']['used'] == 1
    no_secrets(c.root)


def test_distinct_controls_have_distinct_real_body_hashes():
    a, first, raw = mod.submission_descriptor(CONTROL, FAKE)
    b, second, other = mod.submission_descriptor(dict(CONTROL, date='199301020000/to/199301022300'), FAKE)
    assert first != second and raw != other and a['request_body_sha256'] != b['request_body_sha256']
    with pytest.raises(access.SafeMetadataError, match='credential_bearing'):
        mod.submission_descriptor(dict(CONTROL, extra=FAKE), FAKE)


@pytest.mark.parametrize('failure', ['opening', 'read', 'secret', 'truncated', 'cancel'])
def test_unknown_or_unsafe_outcomes_spend_one_key_and_conservatively_charge(tmp_path, failure):
    c = collector(tmp_path)
    def wire(*a, **k):
        if failure == 'opening': raise OSError('private URL ?token=' + FAKE)
        r = Response()
        if failure == 'read': r.read = lambda n: (_ for _ in ()).throw(OSError(FAKE))
        if failure == 'cancel': r.read = lambda n: (_ for _ in ()).throw(KeyboardInterrupt(FAKE))
        if failure == 'secret': r = Response(json.dumps({'data': FAKE}).encode())
        if failure == 'truncated': r = Response(b'{}', headers={'Content-Length': '100'})
        return r
    if failure == 'cancel':
        with pytest.raises(KeyboardInterrupt, match='subset_submission_interrupted'):
            mod.submit_once(c, CONTROL, FAKE, wire=wire)
    else:
        result = mod.submit_once(c, CONTROL, FAKE, wire=wire)
        assert not result['transport_complete'] and not result['application_qualified']
        assert result['charged_bytes'] == mod.CAP
    state = c.snapshot()
    assert state['attempts'] == state['packages']['C']['attempts'] == 1
    assert state['charged_bytes'] == mod.CAP and state['active'] == state['reserved_bytes'] == 0
    with pytest.raises(access.SafeMetadataError, match='attempt_already_used'):
        mod.submit_once(c, CONTROL, FAKE, wire=lambda *a, **k: pytest.fail('Ambiguous POST repeated'))
    assert all(path.stat().st_size == 0 for path in (c.root / 'responses').iterdir())
    no_secrets(c.root)


@pytest.mark.parametrize('payload', [b'[]', b'{"data":{"unknown":"safe"}}',
    b'{"status":"error","http_response":403,"error_messages":["refused"],"data":{}}'])
def test_safe_unfamiliar_or_negative_JSON_retained_but_no_success_claim(tmp_path, payload):
    c = collector(tmp_path)
    result = mod.submit_once(c, CONTROL, FAKE, wire=lambda *a, **k: Response(payload))
    assert result['transport_complete'] and not result['application_qualified'] and result['request_id'] is None
    assert Path(result['body']['path']).read_bytes() == payload
    assert result['charged_bytes'] == len(payload)
    assert result['authenticated_access_established'] is False
    no_secrets(c.root)


@pytest.mark.parametrize('mode', ['http429', 'app429', 'http403', 'http401', 'redirect'])
def test_HTTP_and_application_stops_never_become_accepted_jobs(tmp_path, mode):
    c = collector(tmp_path)
    if mode == 'app429':
        response = Response(b'{"status":"error","http_response":429,"error_messages":["wait"],"data":{}}')
    else:
        status = {'http429': 429, 'http403': 403, 'http401': 401, 'redirect': 302}[mode]
        response = Response(FAKE.encode(), status=status,
            headers={'Location': 'https://example.invalid/?token=' + FAKE})
    result = mod.submit_once(c, CONTROL, FAKE, wire=lambda *a, **k: response)
    assert not result['application_qualified']
    if mode != 'app429': assert response.reads == 0
    if mode in ('http429', 'app429'):
        assert c.snapshot()['hosts']['gdex.ucar.edu']['blocked'] is True
        with pytest.raises(access.SafeMetadataError, match='service_closed'):
            mod.submit_once(c, dict(CONTROL, date='x'), FAKE,
                wire=lambda *a, **k: pytest.fail('Closed service used'))
    no_secrets(c.root)


@pytest.mark.parametrize('limit', ['bytes', 'keys', 'attempts', 'worker', 'global_worker', 'free_space'])
def test_resource_checks_stop_before_any_wire_or_registration(tmp_path, monkeypatch, limit):
    c = collector(tmp_path)
    if limit == 'free_space':
        monkeypatch.setattr(mod.shutil, 'disk_usage', lambda p: type('Disk', (), {'free': 0})())
    else:
        with c._state() as state:
            p = state['packages']['C']
            if limit == 'bytes': p['charged_bytes'] = c.policy['C']['bytes'] - mod.CAP + 1
            if limit == 'keys': p['logical_keys'] = [str(i) for i in range(24)]
            if limit == 'attempts': p['attempts'] = c.policy['C']['attempts']
            if limit == 'worker': p['active'] = 1
            if limit == 'global_worker': state['active'] = 2
    before = c.snapshot()
    with pytest.raises(access.SafeMetadataError, match='allowance|free_space'):
        mod.submit_once(c, CONTROL, FAKE, wire=lambda *a, **k: pytest.fail('Exceeded a resource gate'))
    assert c.snapshot() == before


@pytest.mark.parametrize('payload', [
    {'status': 'ok', 'http_response': 200, 'error_messages': [], 'data': {'request_id': True}},
    {'status': 'ok', 'http_response': 200, 'error_messages': [], 'data': {'request_id': '123', 'request_index': '456'}},
    {'status': 'ok', 'http_response': 200, 'error_messages': [], 'https_response': 200, 'data': {'request_id': '123'}},
    {'status': 'ok', 'http_response': 200, 'error_messages': ['failed'], 'data': {'request_id': '123'}},
])
def test_ambiguous_or_conflicting_submission_payloads_remain_unqualified(payload):
    with pytest.raises(access.SafeMetadataError):
        mod.qualify_submission_response(payload)


def test_B_submission_charges_B_and_leaves_C_unchanged(tmp_path):
    c = collector(tmp_path)
    before = c.snapshot()
    result = mod.submit_once(c, CONTROL, FAKE, wire=lambda *a, **k: Response(), package='B')
    after = c.snapshot()
    assert result['application_qualified'] and result['package'] == 'B'
    assert after['packages']['C'] == before['packages']['C']
    assert after['packages']['B']['attempts'] == 1
    assert after['packages']['B']['charged_bytes'] == len(SUCCESS)
    row = after['requests'][result['request_key']]
    assert row['attempt_records'][0]['package'] == 'B'
    assert after['registered'][capture.sha(capture.canonical(row['attempt_records'][0]['task']))]['package'] == 'B'


def test_reusing_C_POST_from_B_does_not_repeat_register_or_charge(tmp_path):
    c = collector(tmp_path)
    first = mod.submit_once(c, CONTROL, FAKE, wire=lambda *a, **k: Response())
    before = c.snapshot()
    reused = mod.submit_once(c, CONTROL, FAKE, package='B',
        wire=lambda *a, **k: pytest.fail('Package switch repeated POST'))
    assert reused['request_key'] == first['request_key'] and reused['package'] == 'C'
    assert reused['new_requests'] == reused['charged_bytes'] == 0
    assert c.snapshot() == before


def test_package_switch_cannot_retry_an_ambiguous_C_submission(tmp_path):
    c = collector(tmp_path)
    mod.submit_once(c, CONTROL, FAKE,
        wire=lambda *a, **k: (_ for _ in ()).throw(OSError('unknown delivery')))
    before = c.snapshot()
    with pytest.raises(access.SafeMetadataError, match='attempt_already_used'):
        mod.submit_once(c, CONTROL, FAKE, package='B',
            wire=lambda *a, **k: pytest.fail('Package switch retried unknown job'))
    assert c.snapshot() == before


@pytest.mark.parametrize('limit', ['bytes', 'keys', 'attempts', 'workers'])
def test_B_resource_limits_are_applied_before_wire(tmp_path, limit):
    c = collector(tmp_path)
    with c._state() as state:
        p = state['packages']['B']
        if limit == 'bytes': p['charged_bytes'] = c.policy['B']['bytes'] - mod.CAP + 1
        if limit == 'keys': p['logical_keys'] = [str(i) for i in range(c.policy['B']['logical_requests'])]
        if limit == 'attempts': p['attempts'] = c.policy['B']['attempts']
        if limit == 'workers': p['active'] = c.policy['B']['workers']
    before = c.snapshot()
    with pytest.raises(access.SafeMetadataError, match='subset_B_resource_allowance'):
        mod.submit_once(c, CONTROL, FAKE, package='B',
            wire=lambda *a, **k: pytest.fail('B limit exceeded'))
    assert c.snapshot() == before


@pytest.mark.parametrize('package', ['A', 'D', '', None, True, {}])
def test_unsupported_package_fails_before_wire_or_control_processing(tmp_path, package):
    c = collector(tmp_path)
    before = c.snapshot()
    with pytest.raises(access.SafeMetadataError, match='package_not_authorized'):
        mod.submit_once(c, None, '', package=package,
            wire=lambda *a, **k: pytest.fail('Invalid package opened wire'))
    assert c.snapshot() == before
