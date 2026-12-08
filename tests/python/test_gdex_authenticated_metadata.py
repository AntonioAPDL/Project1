"""Fake-token tests only. No actual credential files or services are accessed."""
import copy
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from urllib.error import HTTPError
from urllib.request import Request

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import gdex_authenticated_metadata as mod
import cfs_bounded_capture as public

FAKE = 'OFFLINE_FIXTURE_TOKEN_12345_NOT_A_CREDENTIAL'
CURRENT_SUMMARY = (b'{"status": "ok", "http_response": 200, "error_messages": [], '
    b'"data": {"subsetting_available": true, "data": [{"request_type": "T", "group_index": 0}]}, '
    b'"contact": "datahelp@ucar.edu"}')
CURRENT_LEGACY_ID_TEMPLATE = (b'{"status": "ok", "http_response": 200, "error_messages": [], '
    b'"data": {"template": "dataset=ds093.1\\ndate=198001010000/to/198001101200\\nparam=SPF H/TMP\\n'
    b'level=ISBL:700/500\\n#oformat=netCDF\\n#nlat=60\\n#slat=-25\\n#wlon=-170\\n#elon=-30\\n'
    b'#product=Analysis\\ngridproj=latLon\\ngriddef=144:73:90N:0E:90S:357.5E:2.5:2.5\\n'
    b'targetdir=/glade/scratch\\n"}, "contact": "datahelp@ucar.edu"}')


class Response(io.BytesIO):
    def __init__(self, raw=b'{"result":{}}', status=200, headers=None, chunks=None):
        super().__init__(raw)
        self.status = status
        self.headers = {'Content-Length': str(len(raw)), **(headers or {})}
        self.reads = 0
        self.chunks = chunks
    def read(self, count):
        self.reads += 1
        if self.chunks:
            return self.chunks.pop(0)
        return super().read(count)


def plan(parent):
    evidence = parent / 'receipt.json'
    if not evidence.exists():
        write(evidence, {'kind': 'gdex_one_public_summary_probe', 'authentication_mode': 'anonymous_no_credentials',
            'credential_file_read': False, 'logical_url': 'https://gdex.ucar.edu/api/summary/d093001'})
    state = mod.read_json(parent / 'capture/state.json') if (parent / 'capture/state.json').exists() else None
    count = len(state['packages']['A']['logical_keys']) if state else 1
    return {'schema_version': 2, 'kind': 'gdex_authenticated_metadata_preparation_plan',
        'source_parent_runtime': str(parent), 'tds_recovery_authorized': False,
        'credential_value_in_manifest': False, 'new_limits': mod.LIMITS,
        'tasks': [{'method': 'GET', 'url': url} for url in mod.URLS],
        'subset_submission_authorized_by_this_plan': False,
        'native_download_authorized_by_this_plan': False, 'model_fitting_authorized': False,
        'authentication_modes': ['anonymous_public_metadata', 'private_token'],
        'redirect_evidence': mod.identity(evidence), 'canonical_path_evidence': {
            'logical_url': 'https://gdex.ucar.edu/api/summary/d093001', 'http_status': 301,
            'Location': '/api/summary/d093001/', 'same_host_https_only': True,
            'new_canonical_keys': 4, 'parent_logical_keys': count,
            'maximum_package_keys_after_registration': count + 4}}


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(public.canonical(value))
    return path


def parent_capture(tmp_path):
    parent = tmp_path / 'parent_runtime' / 'cfs'
    collector = public.BoundedCapture(parent / 'capture', pace_seconds=0,
        opener=lambda *a, **k: Response())
    task = {'id': 'prior_public_metadata', 'url': 'https://gdex.ucar.edu/datasets/d093001/',
            'category': 'metadata', 'max_body_bytes': 1000, 'expected_status': 200}
    collector.register_manifest('old', [task])
    collector.fetch(task)
    redirect = dict(task, id='public_redirect', url='https://gdex.ucar.edu/api/summary/d093001')
    collector.register_manifest('public_redirect', [redirect])
    collector.opener = lambda *a, **k: Response(status=301, headers={'Location': '/api/summary/d093001/'})
    with pytest.raises(public.CaptureError):
        collector.fetch(redirect)
    with collector._state() as state:
        state['hosts']['tds.gdex.ucar.edu'] = {'blocked': True, 'reason': 'HTTP429',
            'last_failure_utc': '2026-12-08T18:18:00Z',
            'recovery': {'used': 1, 'authorization': {'max_attempts': 1}}}
        state['hosts']['gdex.ucar.edu']['last_started'] = 0
    return parent, collector


def new_runtime(tmp_path):
    root = tmp_path / 'new_runtime' / 'metadata'
    root.mkdir(parents=True)
    return root


def assert_no_fake_secrets(root):
    for path in root.rglob('*'):
        if path.is_file():
            assert FAKE.encode() not in path.read_bytes(), str(path)
            assert ('?token=' + FAKE).encode() not in path.read_bytes(), str(path)


def test_plan_is_exactly_four_metadata_gets_and_no_auth_read(tmp_path, monkeypatch, capsys):
    parent, _ = parent_capture(tmp_path)
    path = write(tmp_path / 'plan.json', plan(parent))
    monkeypatch.setattr(mod, 'read_private_token', lambda *a: pytest.fail('Offline plan read a token'))
    output = new_runtime(tmp_path)
    assert mod.main(['--plan', str(path), '--runtime', str(output)]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value['network_requests'] == 0 and value['credential_file_read'] is False
    assert len(value['logical_urls']) == 4
    assert not (output / 'capture').exists()


@pytest.mark.parametrize('change', ['post', 'query', 'tds', 'fifth', 'budget'])
def test_scope_amendment_cannot_expand_the_finite_plan(tmp_path, change):
    value = plan(tmp_path)
    if change == 'post': value['tasks'][0]['method'] = 'POST'
    if change == 'query': value['tasks'][0]['url'] += '?token=anything'
    if change == 'tds': value['tasks'][0]['url'] = 'https://tds.gdex.ucar.edu/'
    if change == 'fifth': value['tasks'].append(value['tasks'][0])
    if change == 'budget': value['new_limits'] = dict(mod.LIMITS, retries=1)
    with pytest.raises(mod.SafeMetadataError, match='plan_mismatch'):
        mod.validate_plan(write(tmp_path / 'plan.json', value))


def token_file(tmp_path, content=FAKE):
    folder = tmp_path / 'private'
    folder.mkdir(mode=0o700)
    target = folder / 'gdex_token.txt'
    target.write_text(content)
    target.chmod(0o600)
    return target


def test_explicit_owned_private_token_only(tmp_path):
    target = token_file(tmp_path)
    assert mod.read_private_token(target) == FAKE
    assert stat.S_IMODE(target.stat().st_mode) == 0o600


@pytest.mark.parametrize('bad', ['missing', 'file_mode', 'dir_mode', 'symlink', 'hardlink', 'whitespace', 'git'])
def test_unsafe_token_file_is_refused_without_creating_outputs(tmp_path, bad):
    target = token_file(tmp_path, FAKE + '\n' if bad == 'whitespace' else FAKE)
    if bad == 'missing': target.unlink()
    if bad == 'file_mode': target.chmod(0o644)
    if bad == 'dir_mode': target.parent.chmod(0o755)
    if bad == 'symlink':
        alias = target.parent / 'alias'; alias.symlink_to(target); target = alias
    if bad == 'hardlink': os.link(target, target.parent / 'second')
    if bad == 'git': (tmp_path / '.git').mkdir()
    with pytest.raises(mod.SafeMetadataError) as error:
        mod.read_private_token(target)
    assert FAKE not in str(error.value)


def test_missing_token_stops_before_runtime_or_fork_creation(tmp_path):
    parent, _ = parent_capture(tmp_path)
    manifest = write(tmp_path / 'plan.json', plan(parent))
    output = tmp_path / 'new_runtime' / 'not_created'
    with pytest.raises(mod.SafeMetadataError, match='file_required'):
        mod.main(['--plan', str(manifest), '--runtime', str(output), '--execute'])
    assert not output.exists()


def test_wire_adds_query_only_in_memory_and_retained_state_has_no_secret(tmp_path):
    seen = []
    def wire(request, timeout):
        seen.append((request.full_url, timeout))
        return Response(b'{"https_response":200,"result":{"subsetting_available":true,"data":[{"request_type":"T","group_index":0}]}}')
    opener = mod.AuthenticatedMetadataOpener(FAKE, wire)
    collector = public.BoundedCapture(new_runtime(tmp_path) / 'capture', opener=opener, pace_seconds=0)
    task = mod.tasks()[0]
    collector.register_manifest(mod.PHASE, [task])
    body, headers = collector.fetch(task)
    assert '?token=' + FAKE in seen[0][0]
    assert seen[0][1] == 30 and json.loads(body)['result']['subsetting_available'] is True
    assert headers['Location'] is None
    assert_no_fake_secrets(collector.root)


@pytest.mark.parametrize('url,method,timeout', [
    ('https://tds.gdex.ucar.edu/thredds/catalog.html', 'GET', 30),
    (mod.URLS[0] + '?token=x', 'GET', 30), (mod.URLS[0], 'POST', 30), (mod.URLS[0], 'GET', 60)])
def test_opener_cannot_escape_exact_wire_scope(url, method, timeout):
    opener = mod.AuthenticatedMetadataOpener(FAKE, lambda *a, **k: pytest.fail('Escaped scope'))
    with pytest.raises(mod.SafeMetadataError, match='scope_refused'):
        opener(Request(url, method=method), timeout=timeout)
    assert opener.accounting['wire_requests'] == 0


@pytest.mark.parametrize('status', [301, 302, 401, 403, 429])
def test_redirect_and_auth_failures_never_read_bodies_or_retain_locations(tmp_path, status):
    response = Response(b'not read ' + FAKE.encode(), status=status,
                        headers={'Location': mod.URLS[0] + '?token=' + FAKE})
    collector = public.BoundedCapture(new_runtime(tmp_path) / 'capture', pace_seconds=0,
        opener=mod.AuthenticatedMetadataOpener(FAKE, lambda *a, **k: response))
    task = mod.tasks()[0]; collector.register_manifest(mod.PHASE, [task])
    with pytest.raises(public.CaptureError): collector.fetch(task)
    assert response.reads == 0 and collector.summary()['charged_bytes'] == 0
    if status == 429:
        assert collector.summary()['hosts']['gdex.ucar.edu']['blocked']
    assert_no_fake_secrets(collector.root)


@pytest.mark.parametrize('kind', ['raw', 'chunks', 'json_escape', 'query_echo', 'secret_key'])
def test_secret_bodies_are_never_released_and_errors_are_conservatively_charged(tmp_path, kind):
    raw = json.dumps({'result': {'value': FAKE}}).encode()
    chunks = None
    if kind == 'chunks': chunks = [raw[:25], raw[25:]]
    if kind == 'json_escape': raw = ('{"result":{"value":"' + ''.join('\\u%04x' % ord(c) for c in FAKE) + '"}}').encode()
    if kind == 'query_echo': raw = b'{"result":"https://example.invalid/?token=another-secret"}'
    if kind == 'secret_key': raw = b'{"result":{"token":"another-secret"}}'
    response = Response(raw, chunks=chunks)
    collector = public.BoundedCapture(new_runtime(tmp_path) / 'capture', pace_seconds=0,
        opener=mod.AuthenticatedMetadataOpener(FAKE, lambda *a, **k: response))
    task = mod.tasks()[0]; collector.register_manifest(mod.PHASE, [task])
    with pytest.raises(public.CaptureError, match='credential_bearing'):
        collector.fetch(task)
    assert collector.summary()['charged_bytes'] == mod.BODY_CAP
    assert collector.summary()['observed_bytes'] == 0
    assert all(path.stat().st_size == 0 for path in (collector.root / 'responses').glob('*'))
    assert_no_fake_secrets(collector.root)


def test_transport_exception_with_secret_url_is_sanitized(tmp_path):
    def wire(*a, **k): raise OSError(mod.URLS[0] + '?token=' + FAKE)
    collector = public.BoundedCapture(new_runtime(tmp_path) / 'capture', pace_seconds=0,
        opener=mod.AuthenticatedMetadataOpener(FAKE, wire))
    task = mod.tasks()[0]; collector.register_manifest(mod.PHASE, [task])
    with pytest.raises(public.CaptureError, match='transport_failure'):
        collector.fetch(task)
    assert_no_fake_secrets(collector.root)


@pytest.mark.parametrize('bad', ['overflow', 'truncated', 'unknown_exact_cap', 'html'])
def test_body_bounds_and_invalid_metadata_never_become_success(tmp_path, bad):
    raw, headers = b'{"result":{}}', {}
    if bad == 'overflow': headers['Content-Length'] = str(mod.BODY_CAP + 1)
    if bad == 'truncated': headers['Content-Length'] = str(len(raw) + 10)
    if bad == 'unknown_exact_cap': raw, headers = b'x' * mod.BODY_CAP, {'Content-Length': None}
    if bad == 'html': raw = b'<html>sign in</html>'
    response = Response(raw, headers=headers)
    collector = public.BoundedCapture(new_runtime(tmp_path) / 'capture', pace_seconds=0,
        opener=mod.AuthenticatedMetadataOpener(FAKE, lambda *a, **k: response))
    task = mod.tasks()[0]; collector.register_manifest(mod.PHASE, [task])
    with pytest.raises(public.CaptureError): collector.fetch(task)
    state = collector.summary()
    assert state['active'] == state['reserved_bytes'] == 0
    assert state['charged_bytes'] <= mod.BODY_CAP


def test_clone_preserves_costs_attempts_stops_and_cached_bytes_without_parent_mutation(tmp_path):
    parent, collector = parent_capture(tmp_path)
    before = {p: mod.identity(p) for p in (parent / 'capture').rglob('*') if p.is_file()}
    output = new_runtime(tmp_path)
    receipt = mod.fork_capture(parent, output)
    cloned = public.BoundedCapture(output / 'capture', pace_seconds=0,
        opener=lambda *a, **k: pytest.fail('Fork/cache made a request'))
    original, current = collector.snapshot(), cloned.snapshot()
    for key in ('attempts', 'charged_bytes', 'observed_bytes', 'hosts', 'packages', 'registered', 'manifests'):
        assert current[key] == original[key]
    old_task = current['manifests']['old']['tasks'][0]
    assert cloned.fetch(old_task)[0] == b'{"result":{}}'
    assert str(output / 'capture/responses') in str(cloned.response_path(old_task))
    assert receipt['baseline_attempts'] == original['attempts']
    assert all(mod.identity(path) == item for path, item in before.items())


@pytest.mark.parametrize('bad', ['active', 'journal', 'blob', 'gdex_closed', 'tds_reopened'])
def test_invalid_parent_fails_before_copying_capture(tmp_path, bad):
    parent, collector = parent_capture(tmp_path)
    if bad in ('active', 'gdex_closed', 'tds_reopened'):
        with collector._state() as state:
            if bad == 'active': state['active'] = 1
            if bad == 'gdex_closed': state['hosts']['gdex.ucar.edu']['blocked'] = True
            if bad == 'tds_reopened': state['hosts']['tds.gdex.ucar.edu']['blocked'] = False
    elif bad == 'journal':
        path = parent / 'capture/journal.jsonl'; path.write_bytes(path.read_bytes().rstrip(b'\n'))
    else:
        next((parent / 'capture/responses').glob('*')).write_bytes(b'changed')
    output = new_runtime(tmp_path)
    with pytest.raises(mod.SafeMetadataError): mod.fork_capture(parent, output)
    assert not (output / 'capture').exists()


def test_four_fake_metadata_requests_use_existing_allowances_and_close_truthfully(tmp_path):
    parent, collector = parent_capture(tmp_path)
    initial = collector.summary()
    output = new_runtime(tmp_path)
    def wire(request, timeout):
        if '/summary/' in request.full_url:
            return Response(b'{"https_response":200,"result":{"subsetting_available":true,"data":[{"request_type":"T","group_index":0}]}}')
        dataset = request.full_url.split('?')[0].rstrip('/').rsplit('/', 1)[-1]
        return Response(json.dumps({'https_response': 200, 'result': {'template':
            'dataset=' + dataset + '\ndate=199301010000/to/199301020000\nparam=PRATE\n#groupindex=1\n'}}).encode())
    result = mod.execute(output, plan(parent), FAKE, wire_opener=wire)
    assert result['all_metadata_complete'] is True
    assert result['new_requests'] == 4 and result['new_charged_bytes'] <= mod.TOTAL_CAP
    assert result['cumulative_resources']['attempts'] == initial['attempts'] + 4
    assert result['cumulative_resources']['hosts']['tds.gdex.ucar.edu']['blocked'] is True
    assert result['records'][1]['metadata']['template_fields'] == ['dataset', 'date', 'groupindex', 'param']
    assert result['records'][0]['metadata']['subsetting_available'] is True
    assert result['records'][0]['metadata']['historical_availability'] == 'UNKNOWN'
    assert result['model_fits_started'] == 0 and result['subset_submitted'] is False
    assert result['both_datasets_report_usable_subset_metadata'] is True
    assert_no_fake_secrets(output)
    with pytest.raises(mod.SafeMetadataError, match='already_closed'):
        mod.execute(output, plan(parent), FAKE, wire_opener=wire)


@pytest.mark.parametrize('status', [401, 403, 429])
def test_first_auth_or_service_failure_stops_remaining_tasks_without_retry(tmp_path, status):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    calls = []
    def wire(*a, **k): calls.append(1); return Response(status=status)
    result = mod.execute(output, plan(parent), FAKE, wire_opener=wire)
    assert len(calls) == result['new_requests'] == 1
    assert result['all_metadata_complete'] is False
    assert len(result['records']) == 1
    if status == 429: assert result['cumulative_resources']['hosts']['gdex.ucar.edu']['blocked']


def test_application_429_is_stopped_and_persists_host_closure(tmp_path):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    result = mod.execute(output, plan(parent), FAKE,
        wire_opener=lambda *a, **k: Response(b'{"https_response":429,"result":{}}'))
    assert result['new_requests'] == 1 and result['new_charged_bytes'] == len(b'{"https_response":429,"result":{}}')
    assert not result['records'][0]['complete'] and result['records'][0]['transport_complete']
    assert Path(result['records'][0]['body']['path']).read_bytes() == b'{"https_response":429,"result":{}}'
    assert result['cumulative_resources']['hosts']['gdex.ucar.edu']['blocked']
    assert_no_fake_secrets(output)


def test_source_freeze_preserves_exact_entrypoint_dependency_manifest_and_docs(tmp_path):
    parent, _ = parent_capture(tmp_path)
    manifest = write(tmp_path / 'plan.json', plan(parent))
    for name in ('official_gdex_client.py', 'official_api_README.md'):
        (tmp_path / name).write_text('retained official documentation fixture')
    output = new_runtime(tmp_path)
    frozen = mod.freeze_sources(output, manifest)
    records = mod.read_json(frozen / 'source_freeze.json')
    assert {Path(item['path']).name for item in records} == {
        'gdex_authenticated_metadata.py', 'cfs_bounded_capture.py', 'plan.json',
        'official_gdex_client.py', 'official_api_README.md'}
    for item in records: mod.verify(item)
    before = (frozen / 'source_freeze.json').read_bytes()
    assert mod.freeze_sources(output, manifest) == frozen
    assert (frozen / 'source_freeze.json').read_bytes() == before
    manifest.write_text('{}')
    with pytest.raises(mod.SafeMetadataError, match='source_changed'):
        mod.freeze_sources(output, manifest)


def test_percent_encoded_secret_echo_is_rejected_case_insensitively():
    token = 'OFFLINE/FAKE+TOKEN_NOT_A_CREDENTIAL'
    from urllib.parse import quote
    escaped = quote(token, safe='').replace('%2F', '%2f').replace('%2B', '%2b')
    with pytest.raises(mod.SafeMetadataError, match='credential_bearing'):
        mod.SecretGuard(token).json_body(json.dumps({'result': escaped}).encode())


def test_frozen_execution_rejects_wrong_entrypoint_before_private_token_read(tmp_path, monkeypatch):
    parent, _ = parent_capture(tmp_path)
    manifest = write(tmp_path / 'plan.json', plan(parent))
    for name in ('official_gdex_client.py', 'official_api_README.md'):
        (tmp_path / name).write_text('official metadata fixture')
    output = new_runtime(tmp_path)
    frozen = mod.freeze_sources(output, manifest)
    monkeypatch.setattr(mod, 'read_private_token', lambda *a: pytest.fail('Invalid freeze read credentials'))
    with pytest.raises(mod.SafeMetadataError, match='frozen_entrypoint'):
        mod.main(['--plan', str(frozen / manifest.name), '--runtime', str(output), '--execute', '--frozen'])
    assert not (output / 'capture').exists()


def test_frozen_identity_verifier_binds_all_five_sources(tmp_path, monkeypatch):
    parent, _ = parent_capture(tmp_path)
    manifest = write(tmp_path / 'plan.json', plan(parent))
    for name in ('official_gdex_client.py', 'official_api_README.md'):
        (tmp_path / name).write_text('official metadata fixture')
    output = new_runtime(tmp_path)
    frozen = mod.freeze_sources(output, manifest)
    monkeypatch.setattr(mod, '__file__', str(frozen / 'gdex_authenticated_metadata.py'))
    monkeypatch.setattr(mod.capture, '__file__', str(frozen / 'cfs_bounded_capture.py'))
    assert len(mod.verify_frozen_execution(output, frozen / manifest.name)) == 5
    (frozen / 'official_api_README.md').write_text('changed')
    with pytest.raises(mod.SafeMetadataError, match='identity_changed'):
        mod.verify_frozen_execution(output, frozen / manifest.name)


def test_interrupted_guarded_read_settles_without_secret_exception(tmp_path):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    response = Response()
    response.read = lambda n: (_ for _ in ()).throw(KeyboardInterrupt(FAKE))
    result = mod.execute(output, plan(parent), FAKE, wire_opener=lambda *a, **k: response)
    assert result['stop_reason'] == 'metadata_execution_interrupted'
    assert result['new_charged_bytes'] == mod.BODY_CAP
    assert result['cumulative_resources']['active'] == result['cumulative_resources']['reserved_bytes'] == 0
    assert_no_fake_secrets(output)


@pytest.mark.parametrize('payload', [
    {'https_response': 500, 'messages': ['error']},
    {}, {'https_response': 200},
    {'https_response': 200, 'result': {}},
    {'https_response': 200, 'result': {'subsetting_available': True}},
    {'https_response': 200, 'result': {'subsetting_available': True, 'data': []}},
    {'https_response': 200, 'result': {'subsetting_available': 'false'}},
    {'https_response': 200, 'result': {'subsetting_available': False, 'dataset': 'd094001'}},
])
def test_http200_cannot_qualify_errors_or_missing_summary_schema(tmp_path, payload):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    result = mod.execute(output, plan(parent), FAKE,
        wire_opener=lambda *a, **k: Response(json.dumps(payload).encode()))
    assert result['all_metadata_complete'] is False
    assert result['both_datasets_report_usable_subset_metadata'] is False
    assert result['new_requests'] == 1
    assert result['new_charged_bytes'] == len(json.dumps(payload).encode())
    assert result['records'][0]['complete'] is False
    assert result['records'][0]['transport_complete'] is True
    assert Path(result['records'][0]['body']['path']).read_bytes() == json.dumps(payload).encode()
    assert result['records'][0]['safe_failure_code'].startswith(('metadata_', 'summary_'))
    assert_no_fake_secrets(output)


@pytest.mark.parametrize('wrapper', ['result', 'data'])
def test_documented_wrappers_require_explicit_success_and_valid_operation_fields(wrapper):
    summary = {'https_response': 200, wrapper: {'subsetting_available': True,
        'data': [{'request_type': 'T', 'group_index': 1}]}}
    report = mod.qualify_metadata_payload(summary, mod.URLS[0])
    assert report['subsetting_available'] is True
    assert report['groups'] == [{'group_index': 1, 'request_type': 'T'}]
    template = {'https_response': 200, wrapper: {'template':
        'dataset=d093001\ndate=199301010000/to/199301020000\nparam=\n'}}
    report = mod.qualify_metadata_payload(template, mod.URLS[1])
    assert report['usable_control_template'] is True
    assert report['source_adopted'] is False
    del template['https_response']
    with pytest.raises(mod.SafeMetadataError, match='success_not_established'):
        mod.qualify_metadata_payload(template, mod.URLS[1])


def test_false_capability_is_valid_negative_evidence_without_source_eligibility(tmp_path):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    result = mod.execute(output, plan(parent), FAKE, wire_opener=lambda *a, **k:
        Response(b'{"https_response":200,"result":{"subsetting_available":false}}'))
    assert result['all_metadata_complete'] is True
    assert result['both_datasets_report_usable_subset_metadata'] is False
    assert all(row['metadata']['operation_status'] == 'valid_negative_capability' for row in result['records'])
    assert all(row['metadata']['source_adopted'] is False for row in result['records'])
    assert all(row['metadata']['usable_control_template'] is False for row in result['records'])


@pytest.mark.parametrize('template', ['', 'dataset=d094001\ndate=x\nparam=p',
    'dataset=d093001\nparam=p', 'dataset=d093001\ndate=x',
    'dataset=d093001\ndataset=d093001\ndate=x\nparam=p',
    'dataset=d093001\ndate=x\nparam=p\nmalformed line'])
def test_empty_malformed_or_wrong_dataset_templates_fail_closed(template):
    payload = {'https_response': 200, 'data': {'template': template}}
    with pytest.raises(mod.SafeMetadataError, match='control_template'):
        mod.qualify_metadata_payload(payload, mod.URLS[1])


def test_ambiguous_application_wrappers_are_rejected():
    with pytest.raises(mod.SafeMetadataError, match='wrapper_unqualified'):
        mod.qualify_metadata_payload({'https_response': 200, 'result': {}, 'data': {}}, mod.URLS[0])


def test_parent_attempt_counters_cannot_be_reset_before_fork(tmp_path):
    parent, collector = parent_capture(tmp_path)
    with collector._state() as state:
        state['attempts'] = 0
    output = new_runtime(tmp_path)
    with pytest.raises(mod.SafeMetadataError, match='parent_cumulative_accounting'):
        mod.fork_capture(parent, output)
    assert not (output / 'capture').exists()


def test_anonymous_public_metadata_uses_no_query_or_credential_reader(tmp_path, monkeypatch):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    seen = []
    monkeypatch.setattr(mod, 'read_private_token', lambda *a: pytest.fail('Anonymous mode opened credentials'))
    def wire(request, timeout):
        seen.append(request.full_url)
        return Response(b'{"https_response":200,"result":{"subsetting_available":false}}')
    result = mod.execute(output, plan(parent), wire_opener=wire, public_metadata=True)
    assert tuple(seen) == mod.URLS
    assert all(url.endswith('/') and '?' not in url for url in seen)
    assert result['authentication_mode'] == 'anonymous_public_metadata'
    assert result['credential_file_read'] is False
    assert result['authenticated_access_established'] is False
    assert result['all_metadata_complete'] is True
    assert result['both_datasets_report_usable_subset_metadata'] is False


def test_anonymous_cli_freezes_without_reading_a_missing_token(tmp_path, monkeypatch):
    parent, _ = parent_capture(tmp_path)
    manifest = write(tmp_path / 'canonical_plan.json', plan(parent))
    for name in ('official_gdex_client.py', 'official_api_README.md'):
        (tmp_path / name).write_text('official metadata fixture')
    output = new_runtime(tmp_path)
    monkeypatch.setattr(mod, 'read_private_token', lambda *a: pytest.fail('Anonymous mode opened credentials'))
    commands = []
    monkeypatch.setattr(mod.subprocess, 'run', lambda command, **k:
        (commands.append(command), type('Completed', (), {'returncode': 0})())[1])
    assert mod.main(['--plan', str(manifest), '--runtime', str(output), '--execute', '--public-metadata']) == 0
    assert '--public-metadata' in commands[0] and '--token-file' not in commands[0]
    assert not (output / 'capture').exists()


def test_anonymous_401_stops_once_without_authenticated_fallback(tmp_path):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    seen = []
    def wire(request, timeout):
        seen.append(request.full_url)
        return Response(status=401)
    result = mod.execute(output, plan(parent), wire_opener=wire, public_metadata=True)
    assert seen == [mod.URLS[0]]
    assert result['new_requests'] == 1 and result['credential_file_read'] is False
    assert result['all_metadata_complete'] is False


def test_unslashed_endpoint_is_never_silently_canonicalized_or_parsed():
    url = mod.URLS[0].rstrip('/')
    opener = mod.AuthenticatedMetadataOpener(public_metadata=True,
        wire_opener=lambda *a, **k: pytest.fail('Unapproved canonicalization'))
    with pytest.raises(mod.SafeMetadataError, match='scope_refused'):
        opener(Request(url))
    with pytest.raises(mod.SafeMetadataError, match='operation_not_registered'):
        mod.qualify_metadata_payload({'https_response': 200, 'result': {'subsetting_available': False}}, url)
    assert len({row['id'] for row in mod.tasks()}) == 4
    assert all(not row['id'].endswith('_') for row in mod.tasks())


def test_canonical_amendment_requires_the_actual_bound_redirect(tmp_path):
    parent, collector = parent_capture(tmp_path)
    value = plan(parent)
    path = write(tmp_path / 'plan.json', value)
    assert mod.validate_plan(path) == value
    value['canonical_path_evidence']['Location'] = '/different/'
    with pytest.raises(mod.SafeMetadataError, match='amendment_unqualified'):
        mod.validate_plan(write(path, value))


def test_anonymous_mode_cannot_accept_a_token_argument(tmp_path):
    opener = lambda: mod.AuthenticatedMetadataOpener(FAKE, public_metadata=True)
    with pytest.raises(mod.SafeMetadataError, match='authentication_mode_mismatch'):
        opener()
    with pytest.raises(mod.SafeMetadataError, match='cannot_take_a_token'):
        mod.main(['--plan', str(tmp_path / 'not_read.json'), '--runtime', str(tmp_path),
                  '--public-metadata', '--token-file', str(tmp_path / 'not_read_token')])


def test_frozen_subprocess_checks_dependency_before_import_or_credentials(tmp_path):
    parent, _ = parent_capture(tmp_path)
    manifest = write(tmp_path / 'plan.json', plan(parent))
    for name in ('official_gdex_client.py', 'official_api_README.md'):
        (tmp_path / name).write_text('official metadata fixture')
    output = new_runtime(tmp_path)
    frozen = mod.freeze_sources(output, manifest)
    marker = tmp_path / 'unsafe_dependency_was_imported'
    (frozen / 'cfs_bounded_capture.py').write_text('from pathlib import Path\nPath(' + repr(str(marker)) + ').write_text("unsafe")\n')
    process = subprocess.run([sys.executable, '-B', str(frozen / 'gdex_authenticated_metadata.py'),
        '--plan', str(frozen / manifest.name), '--runtime', str(output), '--execute', '--frozen'],
        capture_output=True, text=True, check=False)
    assert process.returncode == 2
    assert json.loads(process.stdout)['reason'] == 'frozen_bootstrap_identity_mismatch'
    assert not marker.exists() and not (output / 'capture').exists()
    assert not process.stderr


def private_continuation(tmp_path):
    parent, _ = parent_capture(tmp_path)
    anonymous = tmp_path / 'anonymous_runtime' / 'metadata'
    anonymous.mkdir(parents=True)
    # Reproduce the retained pre-separation refusal: its guard rejected an
    # application mismatch before releasing safe bytes to the public collector.
    # The real v3 authorization remains bound to that historical failed read.
    from unittest.mock import patch
    safe_read = mod.SafeResponse.read
    def legacy_application_guard(response, requested):
        raw = safe_read(response, requested)
        if raw:
            mod.qualify_metadata_payload(response.guard.json_body(raw), response.logical_url)
        return raw
    with patch.object(mod.SafeResponse, 'read', legacy_application_guard):
        refusal = mod.execute(anonymous, plan(parent), public_metadata=True,
            wire_opener=lambda *a, **k: Response(b'{"data":{"message":"fixture needs authentication"}}'))
    assert refusal['records'][0]['safe_failure_code'] == 'metadata_application_success_not_established'
    output = tmp_path / 'private_runtime' / 'continuation'
    output.mkdir(parents=True)
    value = plan(parent)
    value.update(schema_version=3, source_parent_runtime=str(anonymous), authentication_modes=['private_token'])
    value.pop('redirect_evidence'); value.pop('canonical_path_evidence')
    value['authenticated_continuation'] = {
        'kind': 'private_token_after_bound_anonymous_schema_refusal',
        'anonymous_receipt': mod.identity(anonymous / 'metadata_receipt.json'),
        'parent_state': mod.identity(anonymous / 'capture/state.json'),
        'parent_journal': mod.identity(anonymous / 'capture/journal.jsonl'),
        'output_runtime': str(output), 'retry_url': mod.URLS[0],
        'maximum_additional_requests': 4, 'new_logical_keys': 0}
    return anonymous, output, value


def continuation_success_response(request, timeout):
    dataset = request.full_url.split('?')[0].rstrip('/').rsplit('/', 1)[-1]
    result = ({'subsetting_available': True, 'data': [{'request_type': 'T', 'group_index': 0}]}
        if '/summary/' in request.full_url else {'template':
            'dataset=' + dataset + '\ndate=199301010000/to/199301020000\nparam=PRATE\n'})
    return Response(json.dumps({'https_response': 200, 'data': result}).encode())


def test_v3_private_continuation_preserves_keys_costs_and_only_second_summary_attempt(tmp_path):
    parent, output, value = private_continuation(tmp_path)
    before = mod.read_json(parent / 'capture/state.json')
    manifest = write(tmp_path / 'private_plan.json', value)
    assert mod.validate_plan(manifest) == value
    calls = []
    def wire(request, timeout):
        calls.append(request.full_url)
        return continuation_success_response(request, timeout)
    result = mod.execute(output, value, FAKE, wire_opener=wire)
    after = mod.read_json(output / 'capture/state.json')
    assert len(calls) == result['new_requests'] == 4
    assert all('?token=' + FAKE in url for url in calls)
    assert result['all_metadata_complete'] and result['both_datasets_report_usable_subset_metadata']
    assert after['packages']['A']['logical_keys'] == before['packages']['A']['logical_keys']
    assert after['attempts'] == before['attempts'] + 4
    assert after['charged_bytes'] == before['charged_bytes'] + result['new_charged_bytes']
    assert [after['requests'][public.transport_key(task)]['lifetime_attempts'] for task in mod.tasks()] == [2,1,1,1]
    assert after['hosts']['tds.gdex.ucar.edu'] == before['hosts']['tds.gdex.ucar.edu']
    assert mod.read_json(parent / 'capture/state.json') == before
    assert result['authenticated_continuation'] == value['authenticated_continuation']
    assert all(row['metadata']['historical_availability'] == 'UNKNOWN' for row in result['records'])
    assert_no_fake_secrets(output)


def test_v3_anonymous_retry_and_fresh_fork_namespace_are_refused_before_requests(tmp_path):
    _, output, value = private_continuation(tmp_path)
    wire = lambda *a, **k: pytest.fail('Unapproved retry opened HTTP')
    with pytest.raises(mod.SafeMetadataError, match='requires_private_token'):
        mod.execute(output, value, public_metadata=True, wire_opener=wire)
    with pytest.raises(mod.SafeMetadataError, match='output_namespace_mismatch'):
        mod.execute(output.parent / 'another_fork', value, FAKE, wire_opener=wire)
    assert not (output / 'capture').exists()
    assert not (output.parent / 'another_fork').exists()


def test_v3_cli_public_mode_stops_before_any_credential_read_or_fork(tmp_path, monkeypatch):
    _, output, value = private_continuation(tmp_path)
    manifest = write(tmp_path / 'private_plan.json', value)
    monkeypatch.setattr(mod, 'read_private_token', lambda *a: pytest.fail('Public retry read credentials'))
    with pytest.raises(mod.SafeMetadataError, match='requires_private_token'):
        mod.main(['--plan', str(manifest), '--runtime', str(output), '--execute', '--public-metadata'])
    assert not (output / 'capture').exists()


@pytest.mark.parametrize('change', ['retry_url','new_keys','requests','mode','receipt_identity','state_identity','parent_path'])
def test_v3_bound_continuation_scope_and_identities_cannot_expand(tmp_path, change):
    _, _, value = private_continuation(tmp_path)
    c = value['authenticated_continuation']
    if change == 'retry_url': c['retry_url'] = mod.URLS[1]
    if change == 'new_keys': c['new_logical_keys'] = 1
    if change == 'requests': c['maximum_additional_requests'] = 5
    if change == 'mode': value['authentication_modes'].append('anonymous_public_metadata')
    if change == 'receipt_identity': c['anonymous_receipt']['sha256'] = '0'*64
    if change == 'state_identity': c['parent_state']['sha256'] = '0'*64
    if change == 'parent_path': c['parent_state']['path'] = c['parent_journal']['path']
    with pytest.raises(mod.SafeMetadataError):
        mod.validate_plan(write(tmp_path / 'bad_private_plan.json', value))


@pytest.mark.parametrize('field,new_value', [
    ('authentication_mode','private_token'), ('new_requests',2),
    ('all_metadata_complete',True), ('credential_file_read',True),
])
def test_v3_requires_the_precisely_bound_anonymous_schema_refusal(tmp_path, field, new_value):
    parent, _, value = private_continuation(tmp_path)
    receipt = mod.read_json(parent / 'metadata_receipt.json');receipt[field] = new_value
    write(parent / 'metadata_receipt.json', receipt)
    value['authenticated_continuation']['anonymous_receipt'] = mod.identity(parent / 'metadata_receipt.json')
    with pytest.raises(mod.SafeMetadataError, match='anonymous_schema_refusal'):
        mod.validate_plan(write(tmp_path / 'bad_private_plan.json', value))


def test_v3_failed_second_summary_remains_failed_and_cannot_gain_a_third_attempt(tmp_path):
    _, output, value = private_continuation(tmp_path)
    calls = []
    def wire(*a, **k): calls.append(1);return Response(status=401)
    result = mod.execute(output, value, FAKE, wire_opener=wire)
    assert len(calls) == result['new_requests'] == 1 and not result['all_metadata_complete']
    state = mod.read_json(output / 'capture/state.json')
    assert state['requests'][public.transport_key(mod.tasks()[0])]['lifetime_attempts'] == 2
    with pytest.raises(mod.SafeMetadataError, match='already_closed'):
        mod.execute(output, value, FAKE, wire_opener=lambda *a, **k: pytest.fail('Third attempt'))


def test_v3_success_gate_is_not_weakened_by_authenticated_continuation(tmp_path):
    _, output, value = private_continuation(tmp_path)
    result = mod.execute(output, value, FAKE,
        wire_opener=lambda *a, **k: Response(b'{"data":{"subsetting_available":true}}'))
    assert not result['all_metadata_complete'] and result['new_requests'] == 1
    assert result['records'][0]['safe_failure_code'] == 'metadata_application_success_not_established'
    evidence = result['wire_accounting']['last_response_schema']
    assert evidence['recognized_top_level_fields'] == ['data']
    assert evidence['wrapper_value_types'] == {'data': 'dict'}
    assert result['new_charged_bytes'] == len(b'{"data":{"subsetting_available":true}}')
    assert result['records'][0]['transport_complete'] and 'body' in result['records'][0]
    assert_no_fake_secrets(output)


def test_v3_ledger_still_refuses_third_attempt_if_final_receipt_was_not_retained(tmp_path):
    _, output, value = private_continuation(tmp_path)
    mod.execute(output, value, FAKE, wire_opener=lambda *a, **k: Response(status=403))
    # Simulate interruption at the final-receipt boundary in this disposable
    # fixture. The persistent request ledger, not receipt existence, owns caps.
    (output / 'metadata_receipt.json').unlink()
    result = mod.execute(output, value, FAKE,
        wire_opener=lambda *a, **k: pytest.fail('A third summary attempt was opened'))
    assert result['wire_accounting']['wire_requests'] == 0
    assert result['stop_reason'] == 'metadata_endpoint_attempt_already_used'
    assert result['new_requests'] == 1  # total since the same bound parent


def test_v3_cli_namespace_mismatch_precedes_private_token_read(tmp_path, monkeypatch):
    _, output, value = private_continuation(tmp_path)
    manifest = write(tmp_path / 'private_plan.json', value)
    monkeypatch.setattr(mod, 'read_private_token', lambda *a: pytest.fail('Wrong namespace read private token'))
    with pytest.raises(mod.SafeMetadataError, match='output_namespace_mismatch'):
        mod.main(['--plan', str(manifest), '--runtime', str(output.parent / 'different'),
            '--execute', '--token-file', str(tmp_path / 'not_read')])


def test_safe_application_mismatch_is_retained_without_completing_or_continuing(tmp_path):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    raw = b'{"status":"error","data":{"message":"fixture authentication required"}}'
    calls = []
    def wire(*a, **k): calls.append(1);return Response(raw)
    result = mod.execute(output, plan(parent), FAKE, wire_opener=wire)
    row = result['records'][0]
    assert calls == [1] and result['all_metadata_complete'] is False
    assert row['transport_complete'] is True and row['complete'] is False
    assert row['safe_failure_code'] == 'metadata_application_success_not_established'
    assert result['stop_reason'] == 'metadata_application_unqualified_stop'
    assert Path(row['body']['path']).read_bytes() == raw
    assert mod.identity(row['body']['path']) == row['body']
    assert result['new_charged_bytes'] == result['new_observed_bytes'] == len(raw)
    state = mod.read_json(output / 'capture/state.json')
    request = state['requests'][public.transport_key(mod.tasks()[0])]
    assert request['attempt_records'][-1]['status'] == 'complete' and request['cache']
    with pytest.raises(mod.SafeMetadataError, match='already_closed'):
        mod.execute(output, plan(parent), FAKE, wire_opener=lambda *a, **k: pytest.fail('Implicit retry'))
    assert_no_fake_secrets(output)


@pytest.mark.parametrize('raw', [
    ('{"data":{"message":"' + FAKE + '"}}').encode(),
    ('{"status":"error","data":{"authorization":"' + FAKE + '"}}').encode(),
])
def test_application_mismatch_does_not_make_secret_bodies_retainable(tmp_path, raw):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    result = mod.execute(output, plan(parent), FAKE, wire_opener=lambda *a, **k: Response(raw))
    row = result['records'][0]
    assert not row['transport_complete'] and not row['complete'] and 'body' not in row
    assert result['new_charged_bytes'] == mod.BODY_CAP
    assert result['new_observed_bytes'] == 0
    assert all(p.stat().st_size == 0 for p in (output / 'capture/responses').glob('*.response')
        if not p.name.startswith('inherited_'))
    assert_no_fake_secrets(output)


def test_duplicate_json_cannot_hide_an_escaped_secret_before_retention(tmp_path):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    escaped = ''.join('\\u%04x' % ord(char) for char in FAKE)
    raw = ('{"ignored":"' + escaped + '","ignored":"redacted","data":{}}').encode()
    result = mod.execute(output, plan(parent), FAKE, wire_opener=lambda *a, **k: Response(raw))
    assert result['records'][0]['safe_failure_code'] == 'duplicate_metadata_json_key'
    assert not result['records'][0]['transport_complete'] and result['new_observed_bytes'] == 0
    assert_no_fake_secrets(output)


@pytest.mark.parametrize('payload', [[], 'safe but unfamiliar JSON schema'])
def test_safe_json_type_mismatch_is_transport_evidence_not_metadata_success(tmp_path, payload):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    raw = json.dumps(payload).encode()
    result = mod.execute(output, plan(parent), FAKE, wire_opener=lambda *a, **k: Response(raw))
    row = result['records'][0]
    assert row['transport_complete'] and not row['complete']
    assert row['safe_failure_code'] == 'metadata_json_object_required'
    assert Path(row['body']['path']).read_bytes() == raw
    assert result['new_requests'] == 1 and not result['all_metadata_complete']
    assert result['wire_accounting']['last_response_schema']['top_level_type'] == type(payload).__name__


def current_response(request, timeout):
    legacy = json.loads(continuation_success_response(request, timeout).getvalue())
    return Response(json.dumps({'status': 'ok', 'http_response': 200,
        'error_messages': [], 'data': legacy['data']}).encode())


def test_retained_183_byte_current_summary_and_template_have_explicit_success():
    assert len(CURRENT_SUMMARY) == 183
    summary = mod.summarize_metadata(CURRENT_SUMMARY, mod.URLS[0])
    assert summary['response_schema'] == 'current_status_ok_http_response_200_empty_errors_data'
    assert summary['groups'] == [{'group_index': 0, 'request_type': 'T'}]
    template = current_response(Request(mod.URLS[1]), 30).getvalue()
    assert mod.summarize_metadata(template, mod.URLS[1])['usable_control_template'] is True
    assert summary['source_adopted'] is False and summary['historical_availability'] == 'UNKNOWN'


@pytest.mark.parametrize('change', ['missing_status', 'missing_code', 'missing_errors', 'wrong_status',
    'string_code', 'bool_code', 'nonempty_errors', 'null_errors', 'mixed_code', 'mixed_result',
    'mixed_messages', 'list_wrapper'])
def test_current_success_requires_unambiguous_complete_envelope(change):
    payload = json.loads(CURRENT_SUMMARY)
    if change == 'missing_status': del payload['status']
    if change == 'missing_code': del payload['http_response']
    if change == 'missing_errors': del payload['error_messages']
    if change == 'wrong_status': payload['status'] = 'error'
    if change == 'string_code': payload['http_response'] = '200'
    if change == 'bool_code': payload['http_response'] = True
    if change == 'nonempty_errors': payload['error_messages'] = ['failed']
    if change == 'null_errors': payload['error_messages'] = None
    if change == 'mixed_code': payload['https_response'] = 200
    if change == 'mixed_result': payload['result'] = payload['data']
    if change == 'mixed_messages': payload['messages'] = ['error']
    if change == 'list_wrapper': payload['data'] = [payload['data']]
    with pytest.raises(mod.SafeMetadataError):
        mod.qualify_metadata_payload(payload, mod.URLS[0])


@pytest.mark.parametrize('code', [401, 403, 429])
def test_current_application_failure_stops_and_429_closes_host(tmp_path, code):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    payload = {'status': 'error', 'http_response': code, 'error_messages': ['unavailable'], 'data': {}}
    calls = []
    def wire(*a, **k): calls.append(1); return Response(json.dumps(payload).encode())
    result = mod.execute(output, plan(parent), FAKE, wire_opener=wire)
    assert len(calls) == result['new_requests'] == 1
    assert result['wire_accounting']['application_stop_code'] == code
    assert result['records'][0]['transport_complete'] and not result['all_metadata_complete']
    assert result['authenticated_request_sent'] is True and result['authenticated_access_established'] is False
    if code == 429:
        assert result['cumulative_resources']['hosts']['gdex.ucar.edu']['blocked'] is True
    assert_no_fake_secrets(output)


def test_mixed_error_envelope_still_prioritizes_429_service_closure(tmp_path):
    parent, _ = parent_capture(tmp_path)
    output = new_runtime(tmp_path)
    payload = {'status': 'error', 'https_response': 401, 'http_response': 429,
        'error_messages': ['unavailable'], 'data': {}}
    result = mod.execute(output, plan(parent), FAKE,
        wire_opener=lambda *a, **k: Response(json.dumps(payload).encode()))
    assert result['new_requests'] == 1 and not result['all_metadata_complete']
    assert result['wire_accounting']['application_stop_code'] == 429
    assert result['cumulative_resources']['hosts']['gdex.ucar.edu']['blocked'] is True


def cache_continuation(tmp_path, prefix_length=1, legacy_template=False):
    from unittest.mock import patch
    _, private, initial = private_continuation(tmp_path)
    original = mod.qualify_metadata_payload
    count = 0
    def wire(request, timeout):
        nonlocal count
        count += 1
        if legacy_template:
            return Response(CURRENT_LEGACY_ID_TEMPLATE) if count == prefix_length else current_response(request, timeout)
        return current_response(request, timeout) if count == prefix_length else continuation_success_response(request, timeout)
    def old_qualifier(payload, url):
        if legacy_template:
            result = payload.get('data', {})
            if result.get('template', '').startswith('dataset=ds093.1\n'):
                raise mod.SafeMetadataError('control_template_dataset_mismatch')
            return original(payload, url)
        if 'http_response' in payload:
            raise mod.SafeMetadataError('metadata_application_success_not_established')
        return original(payload, url)
    with patch.object(mod, 'qualify_metadata_payload', old_qualifier):
        refusal = mod.execute(private, initial, FAKE, wire_opener=wire)
    assert len(refusal['records']) == prefix_length and not refusal['all_metadata_complete']
    output = tmp_path / 'cache_runtime' / 'continuation'
    output.mkdir(parents=True)
    value = dict(initial, schema_version=4, source_parent_runtime=str(private))
    value.pop('authenticated_continuation')
    value['cache_requalification_continuation'] = {
        'kind': 'private_token_after_bound_safe_metadata_schema_mismatch',
        'private_receipt': mod.identity(private / 'metadata_receipt.json'),
        'parent_state': mod.identity(private / 'capture/state.json'),
        'parent_journal': mod.identity(private / 'capture/journal.jsonl'),
        'output_runtime': str(output),
        'cached_prefix': [{'url': row['url'], 'body': row['body']} for row in refusal['records']],
        'maximum_additional_requests': len(mod.URLS) - prefix_length, 'new_logical_keys': 0}
    return private, output, value


@pytest.mark.parametrize('prefix_length', [1, 2, 4])
def test_v4_requalifies_all_cached_prefix_without_repeating_any_get(tmp_path, prefix_length):
    parent, output, value = cache_continuation(tmp_path, prefix_length)
    before = mod.read_json(parent / 'capture/state.json')
    assert mod.validate_plan(write(tmp_path / 'v4.json', value)) == value
    calls = []
    def wire(request, timeout):
        calls.append(request.full_url.split('?')[0]); return current_response(request, timeout)
    result = mod.execute(output, value, FAKE, wire_opener=wire)
    after = mod.read_json(output / 'capture/state.json')
    assert calls == list(mod.URLS[prefix_length:])
    assert result['new_requests'] == 4 - prefix_length and result['all_metadata_complete']
    assert result['both_datasets_report_usable_subset_metadata']
    assert all(row['previous_success_reused_without_request'] for row in result['records'][:prefix_length])
    assert [after['requests'][public.transport_key(task)]['lifetime_attempts'] for task in mod.tasks()] == [2, 1, 1, 1]
    assert before['packages']['A']['logical_keys'] == after['packages']['A']['logical_keys']
    assert after['attempts'] == before['attempts'] + 4 - prefix_length
    assert after['hosts']['tds.gdex.ucar.edu'] == before['hosts']['tds.gdex.ucar.edu']
    assert mod.read_json(parent / 'capture/state.json') == before
    assert result['authenticated_request_sent'] is bool(calls)
    assert_no_fake_secrets(output)


@pytest.mark.parametrize('change', ['body_hash', 'receipt_hash', 'state_hash', 'new_keys', 'maximum', 'prefix_order', 'public'])
def test_v4_bound_cache_and_scope_fail_before_token_read(tmp_path, monkeypatch, change):
    parent, output, value = cache_continuation(tmp_path)
    c = value['cache_requalification_continuation']
    if change == 'body_hash': c['cached_prefix'][0]['body']['sha256'] = '0' * 64
    if change == 'receipt_hash': c['private_receipt']['sha256'] = '0' * 64
    if change == 'state_hash': c['parent_state']['sha256'] = '0' * 64
    if change == 'new_keys': c['new_logical_keys'] = 1
    if change == 'maximum': c['maximum_additional_requests'] = 4
    if change == 'prefix_order': c['cached_prefix'][0]['url'] = mod.URLS[1]
    if change == 'public': value['authentication_modes'] = ['anonymous_public_metadata']
    monkeypatch.setattr(mod, 'read_private_token', lambda *a: pytest.fail('Invalid cache read a private token'))
    with pytest.raises(mod.SafeMetadataError):
        mod.main(['--plan', str(write(tmp_path / 'v4.json', value)), '--runtime', str(output),
            '--execute', '--token-file', str(tmp_path / 'not_opened')])
    assert not (output / 'capture').exists()


def test_v4_cache_application_failure_is_refused_before_token_or_network(tmp_path, monkeypatch):
    parent, output, value = cache_continuation(tmp_path)
    body = value['cache_requalification_continuation']['cached_prefix'][0]['body']
    parsed = mod.read_json(body['path']); parsed.update(status='error', http_response=429)
    Path(body['path']).write_bytes(public.canonical(parsed))
    updated = mod.identity(body['path'])
    state = mod.read_json(parent / 'capture/state.json')
    row = state['requests'][public.transport_key(mod.tasks()[0])]
    for item in (row['cache'], row['attempt_records'][-1]):
        item.update(updated, charged_bytes=updated['bytes'], observed_bytes=updated['bytes'])
    # Rebind a self-consistent but scientifically negative fixture, proving
    # application qualification, rather than a stale checksum, owns refusal.
    delta = updated['bytes'] - body['bytes']
    for account in (state, state['packages']['A']):
        account['charged_bytes'] += delta; account['observed_bytes'] += delta
    write(parent / 'capture/state.json', state)
    write(parent / 'capture/journal.jsonl', {'state': state, 'state_sha256': public.sha(public.canonical(state))})
    receipt = mod.read_json(parent / 'metadata_receipt.json')
    receipt['records'][0]['body'] = updated; receipt['cumulative_resources'] = copy.deepcopy(state)
    write(parent / 'metadata_receipt.json', receipt)
    c = value['cache_requalification_continuation']; c['cached_prefix'][0]['body'] = updated
    for key, relative in [('private_receipt', 'metadata_receipt.json'), ('parent_state', 'capture/state.json'),
                          ('parent_journal', 'capture/journal.jsonl')]:
        c[key] = mod.identity(parent / relative)
    monkeypatch.setattr(mod, 'read_private_token', lambda *a: pytest.fail('Negative cached schema read a token'))
    with pytest.raises(mod.SafeMetadataError, match='application_success_not_established'):
        mod.main(['--plan', str(write(tmp_path / 'v4.json', value)), '--runtime', str(output), '--execute'])
    assert not (output / 'capture').exists()


def test_v4_used_remaining_endpoint_cannot_be_reset_or_retried(tmp_path):
    _, output, value = cache_continuation(tmp_path)
    result = mod.execute(output, value, FAKE, wire_opener=lambda *a, **k: Response(status=403))
    assert result['new_requests'] == 1 and result['records'][0]['complete']
    assert result['records'][1]['complete'] is False
    (output / 'metadata_receipt.json').unlink()
    resumed = mod.execute(output, value, FAKE, wire_opener=lambda *a, **k: pytest.fail('Used endpoint retried'))
    assert resumed['wire_accounting']['wire_requests'] == 0
    assert resumed['stop_reason'] == 'metadata_endpoint_attempt_already_used'


@pytest.mark.parametrize('dataset,alias,summary_url,template_url', [
    ('d093001', 'ds093.1', mod.URLS[0], mod.URLS[1]),
    ('d094001', 'ds094.1', mod.URLS[2], mod.URLS[3]),
])
@pytest.mark.parametrize('field', ['dataset', 'dsid'])
def test_only_registered_canonical_and_legacy_identifiers_are_equivalent(dataset, alias, summary_url, template_url, field):
    payload = json.loads(CURRENT_SUMMARY)
    payload['data'][field] = alias
    assert mod.qualify_metadata_payload(payload, summary_url)['dataset'] == dataset
    payload['data'] = {'dataset': dataset, 'dsid': alias, 'template':
        'dataset=' + alias + '\ndate=199301010000/to/199301020000\nparam=PRATE\n'}
    report = mod.qualify_metadata_payload(payload, template_url)
    assert report['dataset'] == dataset and report['usable_control_template'] is True
    assert report['source_adopted'] is False


@pytest.mark.parametrize('wrong', ['ds093.0', 'd093000', 'ds094.1', 'DS093.1', '093.1', None, ['ds093.1']])
def test_similar_or_other_collection_identifiers_remain_refused(wrong):
    payload = json.loads(CURRENT_SUMMARY)
    payload['data']['dsid'] = wrong
    with pytest.raises(mod.SafeMetadataError, match='dataset_identity_mismatch'):
        mod.qualify_metadata_payload(payload, mod.URLS[0])
    if isinstance(wrong, str):
        payload['data'] = {'template': 'dataset=' + wrong + '\ndate=x\nparam=PRATE\n'}
        with pytest.raises(mod.SafeMetadataError, match='control_template_dataset_mismatch'):
            mod.qualify_metadata_payload(payload, mod.URLS[1])


def test_actual_372_byte_legacy_identifier_template_requalifies_without_editing_bytes():
    assert len(CURRENT_LEGACY_ID_TEMPLATE) == 372
    body = CURRENT_LEGACY_ID_TEMPLATE
    report = mod.summarize_metadata(body, mod.URLS[1])
    assert report['dataset'] == 'd093001' and report['usable_control_template']
    assert body == CURRENT_LEGACY_ID_TEMPLATE and b'dataset=ds093.1' in body
    with pytest.raises(mod.SafeMetadataError, match='control_template_dataset_mismatch'):
        mod.summarize_metadata(body, mod.URLS[3])


def test_v4_alias_template_prefix_reuses_both_caches_and_only_fetches_remaining_dataset(tmp_path):
    parent, output, value = cache_continuation(tmp_path, prefix_length=2, legacy_template=True)
    prior = mod.read_json(parent / 'metadata_receipt.json')
    assert prior['records'][-1]['safe_failure_code'] == 'control_template_dataset_mismatch'
    assert prior['records'][-1]['body']['bytes'] == 372
    assert mod.validate_plan(write(tmp_path / 'v4_alias.json', value)) == value
    before = mod.read_json(parent / 'capture/state.json')
    calls = []
    def wire(request, timeout):
        calls.append(request.full_url.split('?')[0]); return current_response(request, timeout)
    result = mod.execute(output, value, FAKE, wire_opener=wire)
    after = mod.read_json(output / 'capture/state.json')
    assert calls == list(mod.URLS[2:]) and result['new_requests'] == 2
    assert result['all_metadata_complete'] and result['both_datasets_report_usable_subset_metadata']
    assert all(row['previous_success_reused_without_request'] for row in result['records'][:2])
    assert before['packages']['A']['logical_keys'] == after['packages']['A']['logical_keys']
    assert [after['requests'][public.transport_key(task)]['lifetime_attempts'] for task in mod.tasks()] == [2, 1, 1, 1]
    assert mod.read_json(parent / 'capture/state.json') == before
    assert_no_fake_secrets(output)
