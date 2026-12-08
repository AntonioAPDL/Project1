"""Bounded selector qualification with synthetic responses and no credentials."""
import copy
import io
import json
from pathlib import Path
import socket
import subprocess
import sys
from urllib.parse import parse_qs, urlparse
from urllib.request import Request

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import gdex_cfs_selector_qualification as mod

FAKE = 'OFFLINE_SELECTOR_TOKEN_9x_12345_NOT_A_CREDENTIAL'


@pytest.fixture(autouse=True)
def deny_network_and_real_token(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Unexpected network call'))
    monkeypatch.setattr(mod.access, 'read_private_token',
                        lambda *a, **k: pytest.fail('Unexpected private credential read'))


def payload(dataset='d093001'):
    return {'status': 'ok', 'http_response': 200, 'error_messages': [],
            'data': {'dataset': dataset, 'subsetting_available': True, 'data': [
                {'group_index': 0, 'request_type': 'T', 'parameters': [
                    {'code': 'candidate-prate', 'description': 'Precipitation rate'},
                    {'code': 'candidate-soil', 'description': 'Volumetric soil moisture'},
                    {'code': 'candidate-tmp', 'description': 'Temperature'}],
                 'products': ['6-hour forecast'], 'grid': 'Gaussian grid'}]}}


def raw(value=None):
    return json.dumps(payload() if value is None else value, separators=(',', ':')).encode()


class Response(io.BytesIO):
    def __init__(self, body, status=200, headers=None, chunks=None):
        super().__init__(body)
        self.status = status
        self.headers = {'Content-Length': str(len(body)), **(headers or {})}
        self.chunks = None if chunks is None else list(chunks)
        self.reads = []

    def read(self, count):
        self.reads.append(count)
        if self.chunks is not None:
            return self.chunks.pop(0) if self.chunks else b''
        return super().read(count)


def guarded(response):
    accounting = {'wire_requests': 1, 'wire_observed_bytes': 0,
                  'application_stop_code': None}
    return mod.SafeJsonResponse(response, mod.access.SecretGuard(FAKE), accounting,
                                mod.URLS[0]), accounting


def assert_no_secret(root):
    for path in root.rglob('*'):
        if path.is_file():
            assert FAKE.encode() not in path.read_bytes(), str(path)


def test_tasks_are_exact_two_selector_gets_without_subset_or_values():
    tasks = mod.tasks()
    assert [task['url'] for task in tasks] == [
        'https://gdex.ucar.edu/api/metadata/d093001/',
        'https://gdex.ucar.edu/api/metadata/d094001/']
    assert len({task['id'] for task in tasks}) == 2
    assert all(task['method'] == 'GET' and task['metadata_only'] is True for task in tasks)
    assert all(task['max_body_bytes'] == 1024**2 and task['timeout_seconds'] == 30 for task in tasks)
    assert all('token' not in json.dumps(task).lower() for task in tasks)


@pytest.mark.parametrize('dataset,declared', [
    ('d093001', 'd093001'), ('d093001', 'ds093.1'),
    ('d094001', 'd094001'), ('d094001', 'ds094.1')])
def test_matches_are_contextual_candidates_and_never_qualified_native_recipe(dataset, declared):
    result = mod.qualify(payload(declared), dataset)
    assert result['dataset'] == dataset and result['groups'] == 1
    matches = result['candidate_matches']
    assert any(match['path'] == ['data', 'data', '0', 'parameters', '0', 'description']
               and match['value'] == 'Precipitation rate' for match in matches)
    assert any('soil moisture' in match['value'] for match in matches)
    assert not any(match['value'] == 'Temperature' for match in matches)
    assert result['native_recipe_qualified'] is False and result['source_adopted'] is False
    assert result['historical_edition'] == result['historical_publication'] == 'UNKNOWN'


@pytest.mark.parametrize('change', [
    'not_object', 'bad_status', 'missing_code', 'string_code', 'bool_code', 'app_403',
    'errors', 'legacy_wrapper', 'contradictory_code', 'bad_data',
    'capability_false', 'capability_integer', 'missing_groups', 'nonlist_groups', 'mixed_messages'])
def test_unknown_or_contradictory_success_never_qualifies(change):
    value = payload()
    if change == 'not_object': value = []
    elif change == 'bad_status': value['status'] = 'error'
    elif change == 'missing_code': value.pop('http_response')
    elif change == 'string_code': value['http_response'] = '200'
    elif change == 'bool_code': value['http_response'] = True
    elif change == 'app_403': value['http_response'] = 403
    elif change == 'errors': value['error_messages'] = ['not available']
    elif change == 'legacy_wrapper': value['result'] = {}
    elif change == 'contradictory_code': value['https_response'] = 403
    elif change == 'bad_data': value['data'] = []
    elif change == 'capability_false': value['data']['subsetting_available'] = False
    elif change == 'capability_integer': value['data']['subsetting_available'] = 1
    elif change == 'missing_groups': value['data'].pop('data')
    elif change == 'nonlist_groups': value['data']['data'] = {}
    elif change == 'mixed_messages': value['messages'] = []
    with pytest.raises(mod.access.SafeMetadataError): mod.qualify(value, 'd093001')


@pytest.mark.parametrize('field', ['dataset', 'dsid'])
@pytest.mark.parametrize('declared', ['d094001', 'ds094.1', 'ds093.0', 'D093001', 'other'])
def test_a_different_collection_cannot_supply_requested_selectors(field, declared):
    value = payload(); value['data'][field] = declared
    with pytest.raises(mod.access.SafeMetadataError, match='dataset_mismatch'):
        mod.qualify(value, 'd093001')


def test_requested_dataset_itself_must_be_registered():
    value = payload(); value['data'].pop('dataset')
    with pytest.raises(mod.access.SafeMetadataError): mod.qualify(value, 'd999999')


@pytest.mark.parametrize('declared', [[], {}, 93, None])
def test_malformed_dataset_identity_is_a_safe_refusal(declared):
    value = payload(declared)
    with pytest.raises(mod.access.SafeMetadataError): mod.qualify(value, 'd093001')


def test_safe_json_streams_in_bounded_chunks_then_replays_only_sanitized_body():
    body = raw(); response = Response(body, chunks=[body[:17], body[17:]])
    safe, accounting = guarded(response)
    assert safe.read(11) + safe.read(len(body)) == body
    reads = len(response.reads)
    assert safe.read(1) == b'' and len(response.reads) == reads
    assert all(0 < size <= 65536 for size in response.reads)
    assert accounting['wire_observed_bytes'] == len(body)


@pytest.mark.parametrize('kind', ['overflow', 'zero_length', 'negative', 'truncated',
                                 'unknown_at_cap', 'overread', 'nonbytes'])
def test_body_bounds_fail_closed_without_releasing_partial_bytes(kind):
    body = raw(); headers = {}; chunks = None
    if kind == 'overflow': headers['Content-Length'] = str(mod.BODY_CAP+1)
    if kind == 'zero_length': headers['Content-Length'] = '0'
    if kind == 'negative': headers['Content-Length'] = '-1'
    if kind == 'truncated': headers['Content-Length'] = str(len(body)+1)
    if kind == 'unknown_at_cap': body, headers = b' ' * mod.BODY_CAP, {'Content-Length': None}
    if kind == 'overread': chunks = [b'x' * (len(body)+1)]
    if kind == 'nonbytes': chunks = ['not bytes']
    response = Response(body, headers=headers, chunks=chunks)
    safe, accounting = guarded(response)
    with pytest.raises(mod.access.SafeMetadataError): safe.read(1)
    assert safe.buffer is None and accounting['wire_observed_bytes'] <= mod.BODY_CAP
    if kind in ('overflow', 'zero_length', 'negative'): assert response.reads == []


def test_known_exact_cap_is_accepted_but_unknown_length_needs_eof_before_cap():
    body = raw() + b' ' * (mod.BODY_CAP-len(raw()))
    safe, accounting = guarded(Response(body))
    assert safe.read(mod.BODY_CAP) == body
    assert accounting['wire_observed_bytes'] == mod.BODY_CAP
    short = raw()
    safe, accounting = guarded(Response(short, headers={'Content-Length': None}))
    assert safe.read(mod.BODY_CAP) == short
    assert accounting['wire_observed_bytes'] == len(short)


@pytest.mark.parametrize('body', [
    b'{"status":"ok","status":"error"}', b'{"value":NaN}', b'{"value":Infinity}',
    b'<html>login</html>', b'{broken', b'\xff'])
def test_invalid_json_or_nonfinite_values_never_escape_private_boundary(body):
    safe, _ = guarded(Response(body))
    with pytest.raises(mod.access.SafeMetadataError): safe.read(1)
    assert safe.buffer is None


@pytest.mark.parametrize('kind', ['raw', 'escaped', 'query', 'credential_key', 'split'])
def test_credentials_and_encoded_echoes_are_refused_before_public_release(kind):
    body = json.dumps({'data': {'description': FAKE}}).encode(); chunks = None
    if kind == 'escaped':
        body = ('{"data":"'+''.join('\\u%04x' % ord(c) for c in FAKE)+'"}').encode()
    if kind == 'query': body = b'{"data":"https://example.invalid/?token=other-private-value"}'
    if kind == 'credential_key': body = b'{"data":{"access_token":"other-private-value"}}'
    if kind == 'split': chunks = [body[:15], body[15:]]
    safe, accounting = guarded(Response(body, chunks=chunks))
    with pytest.raises(mod.access.SafeMetadataError, match='credential_bearing') as error: safe.read(1)
    assert safe.buffer is None and FAKE not in str(error.value)
    assert accounting['wire_observed_bytes'] == len(body)


def test_secret_header_is_never_retained_and_prevents_body_read():
    response = Response(raw(), headers={'ETag': FAKE, 'Location': 'https://example.invalid/?token='+FAKE})
    safe, _ = guarded(response)
    assert safe.headers['ETag'] is safe.headers['Location'] is None
    with pytest.raises(mod.access.SafeMetadataError, match='credential_bearing_header'): safe.read(1)
    assert response.reads == []


@pytest.mark.parametrize('change', ['url', 'query', 'method', 'body', 'timeout', 'header', 'token_header'])
def test_wire_scope_refuses_unregistered_requests_before_any_connection(change):
    kwargs = {'method': 'GET'}; url = mod.URLS[0]; timeout = 30
    if change == 'url': url = 'https://tds.gdex.ucar.edu/thredds/catalog.html'
    if change == 'query': url += '?new=selector'
    if change == 'method': kwargs['method'] = 'POST'
    if change == 'body': kwargs['data'] = b'{}'
    if change == 'timeout': timeout = 60
    if change == 'header': kwargs['headers'] = {'Authorization': 'not allowed'}
    if change == 'token_header': kwargs['headers'] = {'User-Agent': FAKE}
    opener = mod.SelectorOpener(FAKE, lambda *a, **k: pytest.fail('Escaped selector scope'))
    with pytest.raises(mod.access.SafeMetadataError): opener(Request(url, **kwargs), timeout=timeout)
    assert opener.accounting['wire_requests'] == 0


def test_only_two_wire_calls_and_token_query_stays_inside_injected_wire(tmp_path):
    seen = []
    def wire(request, timeout):
        seen.append((request, timeout)); return Response(raw())
    opener = mod.SelectorOpener(FAKE, wire)
    for url in mod.URLS:
        response = opener(Request(url), timeout=30)
        assert json.loads(response.read(mod.BODY_CAP))['status'] == 'ok'
    assert len(seen) == 2
    assert all(parse_qs(urlparse(request.full_url).query) == {'token': [FAKE]}
               and timeout == 30 for request, timeout in seen)
    with pytest.raises(mod.access.SafeMetadataError, match='scope_refused'):
        opener(Request(mod.URLS[0]))
    assert opener.accounting['wire_requests'] == 2


@pytest.mark.parametrize('code', [401, 403, 429])
def test_application_stop_blocks_any_following_wire_call(code):
    calls = []
    def wire(*args, **kwargs):
        calls.append(1); return Response(raw({'status': 'error', 'http_response': code,
                                             'error_messages': ['unavailable'], 'data': {}}))
    opener = mod.SelectorOpener(FAKE, wire)
    safe = opener(Request(mod.URLS[0])); safe.read(mod.BODY_CAP)
    assert opener.accounting['application_stop_code'] == code
    with pytest.raises(mod.access.SafeMetadataError, match='scope_refused'):
        opener(Request(mod.URLS[1]))
    assert calls == [1]


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(mod.capture.canonical(value))
    return path


def frozen_runtime(tmp_path):
    runtime = tmp_path/'selector_runtime'; runtime.mkdir()
    manifest = {'tasks': mod.tasks(), 'package_C': mod.C_PACKAGE,
                'native_download': False, 'subset_submission': False,
                'source_adoption': False, 'model_fitting': False}
    write(runtime/'selector_manifest.json', manifest)
    frozen = runtime/'frozen'; frozen.mkdir()
    records = []
    for module in (mod, mod.access, mod.capture):
        destination = frozen/Path(module.__file__).name
        destination.write_bytes(Path(module.__file__).read_bytes())
        records.append(mod.access.identity(destination))
    destination = frozen/'selector_manifest.json'
    destination.write_bytes((runtime/'selector_manifest.json').read_bytes())
    records.append(mod.access.identity(destination))
    write(runtime/'selector_source_freeze.json', records)
    return runtime


def ready_runtime(tmp_path):
    """A genuine closed A/B fork, extended prospectively without a reset."""
    runtime = frozen_runtime(tmp_path)
    parent = tmp_path/'parent_runtime'/'metadata'
    collector = mod.capture.BoundedCapture(parent/'capture', pace_seconds=0,
                                          opener=lambda *a, **k: Response(raw()))
    task = {'id': 'prior_public_metadata', 'url': 'https://gdex.ucar.edu/datasets/d093001/',
            'category': 'metadata', 'metadata_only': True, 'max_body_bytes': 1000}
    collector.register_manifest('prior_public_metadata', [task]); collector.fetch(task)
    with collector._state() as state:
        state['hosts']['tds.gdex.ucar.edu'] = {'blocked': True, 'reason': 'HTTP429',
            'recovery': {'used': 1, 'authorization': {'max_attempts': 1}}}
        state['hosts']['gdex.ucar.edu']['last_started'] = 0
    fork = mod.access.fork_capture(parent, runtime)
    collector = mod.capture.BoundedCapture(runtime/'capture', pace_seconds=0)
    collector.amend_policy(dict(mod.capture.POLICY, C=mod.C_PACKAGE),
        expected_state=mod.access.identity(runtime/'capture/state.json'),
        expected_journal=mod.access.identity(runtime/'capture/journal.jsonl'),
        parent=mod.access.identity(runtime/'capture_fork.json'),
        reason='Finite offline fixture for the actual selector-only extension.')
    manifest = mod.access.read_json(runtime/'selector_manifest.json')
    manifest.update(parent_capture_state=fork['parent_state'],
                    parent_capture_journal=fork['parent_journal'])
    write(runtime/'selector_manifest.json', manifest)
    frozen = runtime/'frozen'/'selector_manifest.json'
    frozen.write_bytes((runtime/'selector_manifest.json').read_bytes())
    records = mod.access.read_json(runtime/'selector_source_freeze.json')
    records = [mod.access.identity(item['path']) for item in records]
    write(runtime/'selector_source_freeze.json', records)
    return runtime, parent


@pytest.mark.parametrize('change', ['task', 'budget', 'native', 'subset', 'adopt', 'fit'])
def test_forged_manifest_is_refused_before_token_read_or_capture_creation(tmp_path, change):
    runtime = frozen_runtime(tmp_path)
    value = mod.access.read_json(runtime/'selector_manifest.json')
    if change == 'task': value['tasks'][0]['url'] = 'https://gdex.ucar.edu/api/submit/'
    if change == 'budget': value['package_C']['bytes'] += 1
    if change == 'native': value['native_download'] = True
    if change == 'subset': value['subset_submission'] = True
    if change == 'adopt': value['source_adoption'] = True
    if change == 'fit': value['model_fitting'] = True
    write(runtime/'selector_manifest.json', value)
    with pytest.raises(mod.access.SafeMetadataError, match='manifest_mismatch'):
        mod.execute(runtime, '/not/read')
    assert not (runtime/'capture').exists()


@pytest.mark.parametrize('change', ['source', 'manifest', 'missing_source', 'missing_record', 'outside_path'])
def test_changed_freeze_is_refused_before_token_read(tmp_path, change):
    runtime = frozen_runtime(tmp_path)
    if change == 'source': (runtime/'frozen'/Path(mod.__file__).name).write_bytes(b'changed source')
    if change == 'manifest': (runtime/'frozen'/'selector_manifest.json').write_text('{}')
    if change == 'missing_source': (runtime/'frozen'/Path(mod.capture.__file__).name).unlink()
    if change in ('missing_record', 'outside_path'):
        records = mod.access.read_json(runtime/'selector_source_freeze.json')
        if change == 'missing_record': records.pop()
        else:
            outside = tmp_path/'copied_selector.py'; outside.write_text('outside')
            records[0] = mod.access.identity(outside)
        write(runtime/'selector_source_freeze.json', records)
    with pytest.raises((mod.access.SafeMetadataError, FileNotFoundError)):
        mod.execute(runtime, '/not/read')
    assert not (runtime/'capture').exists()


def test_application_429_closes_capture_and_no_second_dataset_is_requested(tmp_path, monkeypatch):
    runtime, _ = ready_runtime(tmp_path)
    monkeypatch.setattr(mod.capture.time, 'sleep', lambda *a: None)
    calls = []
    def wire(*args, **kwargs):
        calls.append(1)
        return Response(raw({'status': 'error', 'http_response': 429,
                             'error_messages': ['rate limited'], 'data': {}}))
    result = mod.execute(runtime, None, token=FAKE, wire=wire)
    assert result['complete'] is False and result['wire']['wire_requests'] == 1
    assert len(calls) == 1 and result['cumulative_after']['hosts']['gdex.ucar.edu']['blocked']
    assert result['native_fields'] == result['complete_UTC_days'] == result['model_fits'] == 0
    assert result['source_adopted'] is False
    assert_no_secret(runtime)


def test_complete_metadata_preserves_parent_service_stop_and_is_not_native_success(tmp_path, monkeypatch):
    runtime, parent = ready_runtime(tmp_path)
    parent_before = {path: path.read_bytes() for path in (parent/'capture').rglob('*') if path.is_file()}
    monkeypatch.setattr(mod.capture.time, 'sleep', lambda *a: None)
    calls = []
    def wire(request, timeout):
        calls.append(request.full_url)
        dataset = 'd093001' if 'd093001' in request.full_url else 'd094001'
        return Response(raw(payload(dataset)))
    result = mod.execute(runtime, None, token=FAKE, wire=wire)
    assert result['complete'] is True and len(calls) == 2
    assert result['wire']['wire_observed_bytes'] == sum(len(raw(payload(ds))) for ds in mod.access.DATASETS)
    assert result['cumulative_after']['attempts'] == result['cumulative_before']['attempts']+2
    assert result['cumulative_after']['hosts']['tds.gdex.ucar.edu']['blocked'] is True
    assert result['cumulative_after']['hosts']['tds.gdex.ucar.edu']['recovery']['used'] == 1
    assert all(item['native_recipe_qualified'] is False for item in result['results'])
    assert {path: path.read_bytes() for path in parent_before} == parent_before
    assert_no_secret(runtime)


def test_unbound_empty_capture_cannot_read_token_or_start_requests(tmp_path):
    runtime = frozen_runtime(tmp_path)
    with pytest.raises((mod.access.SafeMetadataError, FileNotFoundError, mod.capture.CaptureError)):
        mod.execute(runtime, '/not/read')
    assert not (runtime/'capture').exists()


@pytest.mark.parametrize('which', ['state', 'journal'])
def test_changed_parent_evidence_is_refused_before_token_read(tmp_path, which):
    runtime, parent = ready_runtime(tmp_path)
    path = parent/'capture'/('state.json' if which == 'state' else 'journal.jsonl')
    path.write_bytes(path.read_bytes()+b'\n')
    with pytest.raises(mod.access.SafeMetadataError, match='identity_changed'):
        mod.execute(runtime, '/not/read', wire=lambda *a, **k: pytest.fail('Changed parent reached wire'))
    assert not (runtime/'selector_receipt.json').exists()


def test_baseline_counter_changes_cannot_be_hidden_in_fork_namespace(tmp_path):
    runtime, _ = ready_runtime(tmp_path)
    collector = mod.capture.BoundedCapture(runtime/'capture', policy=dict(mod.capture.POLICY, C=mod.C_PACKAGE))
    with collector._state() as state: state['attempts'] += 1
    with pytest.raises(mod.access.SafeMetadataError, match='baseline_or_execution_history_changed'):
        mod.execute(runtime, '/not/read', wire=lambda *a, **k: pytest.fail('Changed baseline reached wire'))


def test_checkout_cli_execution_is_refused_before_imports_or_credentials(tmp_path):
    runtime, _ = ready_runtime(tmp_path)
    before = {path: path.read_bytes() for path in runtime.rglob('*') if path.is_file()}
    result = subprocess.run([sys.executable, '-B', str(Path(mod.__file__)), '--execute',
                             '--runtime', str(runtime), '--token-file', '/must/not/read'],
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == 2
    assert json.loads(result.stdout)['error'] == 'selector_frozen_bootstrap_refused'
    assert result.stderr == ''
    assert {path: path.read_bytes() for path in before} == before
    assert not (runtime/'selector_receipt.json').exists()


def test_frozen_bootstrap_rejects_tampered_dependency_before_import(tmp_path):
    runtime, _ = ready_runtime(tmp_path)
    dependency = runtime/'frozen'/Path(mod.capture.__file__).name
    dependency.write_text('raise RuntimeError("TAMPERED_CODE_MUST_NEVER_IMPORT")\n')
    result = subprocess.run([sys.executable, '-B', str(runtime/'frozen'/Path(mod.__file__).name),
                             '--execute', '--runtime', str(runtime), '--token-file', '/must/not/read'],
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == 2
    assert json.loads(result.stdout)['error'] == 'selector_frozen_bootstrap_refused'
    assert 'TAMPERED_CODE' not in result.stdout+result.stderr
    assert not (runtime/'selector_receipt.json').exists()
