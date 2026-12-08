"""Fake identities and tokens only; no provider or credential access."""
import io
import json
from pathlib import Path
import socket
import sys
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import gdex_cfs_job_metadata as mod

FAKE = 'OFFLINE_JOB_METADATA_FAKE_TOKEN_12345'
INDEX, JOB = '1234567', 'FIXTURE1234567'


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Unexpected network'))
    monkeypatch.setattr(mod.access, 'read_private_token', lambda *a, **k: pytest.fail('Unexpected token read'))
    monkeypatch.setattr(mod.capture.time, 'sleep', lambda *a: None)


class Response(io.BytesIO):
    def __init__(self, value, status=200, headers=None):
        raw = value if isinstance(value, bytes) else json.dumps(value).encode()
        super().__init__(raw)
        self.status, self.headers = status, {'Content-Length': str(len(raw)), **(headers or {})}
        self.reads = 0

    def read(self, n): self.reads += 1; return super().read(n)


def envelope(data, legacy=False):
    return ({'https_response': 200, 'messages': [], 'result': data} if legacy else
            {'status': 'ok', 'http_response': 200, 'error_messages': [], 'data': data})


def status(state='Completed', legacy=False, index=INDEX):
    return envelope({'request_index': int(index), 'status': state,
                     'request_id': 'FIXTURE'+index, 'rqstid': 'FIXTURE'+index}, legacy)


def filelist(legacy=False):
    return envelope({'total_size': 200, 'web_files': [
        {'web_path': 'https://gdex.ucar.edu/dsrqst/'+JOB+'/subset.grb2',
         'wfile': 'subset.grb2', 'size': 200}]}, legacy)


@pytest.mark.parametrize('size,accepted', [(4*1024**2-1, True), (4*1024**2, False)])
def test_file_size_leaves_room_for_the_collector_EOF_sentinel(size, accepted):
    payload = filelist()
    payload['data']['total_size'] = size
    payload['data']['web_files'][0]['size'] = size
    if accepted:
        result = mod.qualify_envelope(payload, 'get_req_files', INDEX, JOB)
        assert result['files'][0]['bytes']+1 == mod.capture.MAXIMUM_RESPONSE_BYTES
    else:
        with pytest.raises(mod.access.SafeMetadataError):
            mod.qualify_envelope(payload, 'get_req_files', INDEX, JOB)


@pytest.fixture
def collector(tmp_path):
    parent = tmp_path/'parent_runtime'/'source'
    old = mod.capture.BoundedCapture(parent/'capture', pace_seconds=0,
        opener=lambda *a, **k: Response(b'{}'))
    descriptor = {'id': 'prior', 'url': 'https://gdex.ucar.edu/datasets/d093001/',
            'category': 'metadata', 'metadata_only': True, 'max_body_bytes': 100}
    old.register_manifest('prior', [descriptor]); old.fetch(descriptor)
    with old._state() as state:
        state['hosts']['tds.gdex.ucar.edu'] = {'blocked': True, 'reason': 'HTTP429',
            'recovery': {'used': 1, 'authorization': {'max_attempts': 1}}}
        state['hosts']['gdex.ucar.edu']['last_started'] = 0
    target = tmp_path/'new_runtime'/'jobs'; target.mkdir(parents=True)
    mod.access.fork_capture(parent, target)
    value = mod.capture.BoundedCapture(target/'capture', pace_seconds=0)
    value.amend_policy(dict(mod.capture.POLICY, C=mod.capture.PACKAGE_C_POLICY),
        expected_state=mod.access.identity(value.root/'state.json'),
        expected_journal=mod.access.identity(value.root/'journal.jsonl'),
        parent=mod.access.identity(target/'capture_fork.json'), reason='Explicit offline job fixture.')
    return value


def assert_no_secret(root):
    for path in root.rglob('*'):
        if path.is_file(): assert FAKE.encode() not in path.read_bytes(), str(path)


@pytest.mark.parametrize('index', ['ALL', '../123', '?id=1', '', '1'*13, -1, True, 12.0, None])
def test_request_indices_cannot_enumerate_or_escape_jobs(index):
    with pytest.raises(mod.access.SafeMetadataError): mod.task('status', index)


def test_exact_one_job_wire_scope_token_only_in_memory():
    calls = []
    def wire(request, timeout): calls.append((request, timeout)); return Response(status())
    opener = mod.JobMetadataOpener('status', INDEX, FAKE, wire)
    descriptor = mod.task('status', INDEX)
    response = opener(Request(descriptor['url'])); response.read(mod.BODY_CAP)
    assert calls[0][0].full_url.split('?')[0] == descriptor['url']
    assert parse_qs(urlsplit(calls[0][0].full_url).query) == {'token': [FAKE]}
    assert calls[0][1] == 30
    with pytest.raises(mod.access.SafeMetadataError, match='scope_refused'):
        opener(Request(descriptor['url']))
    assert len(calls) == 1


@pytest.mark.parametrize('change', ['other_job', 'other_operation', 'post', 'query', 'timeout', 'body', 'header'])
def test_wire_refuses_scope_changes_before_call(change):
    url = mod.task('status', INDEX)['url']; kwargs = {'method': 'GET'}; timeout = 30
    if change == 'other_job': url = mod.task('status', '9876543')['url']
    if change == 'other_operation': url = mod.task('get_req_files', INDEX)['url']
    if change == 'post': kwargs['method'] = 'POST'
    if change == 'query': url += '?unexpected=1'
    if change == 'timeout': timeout = 60
    if change == 'body': kwargs['data'] = b'{}'
    if change == 'header': kwargs['headers'] = {'Authorization': FAKE}
    opener = mod.JobMetadataOpener('status', INDEX, FAKE,
        lambda *a, **k: pytest.fail('Unregistered wire scope'))
    with pytest.raises(mod.access.SafeMetadataError): opener(Request(url, **kwargs), timeout=timeout)
    assert opener.accounting['wire_requests'] == 0


@pytest.mark.parametrize('legacy', [False, True])
def test_documented_current_and_legacy_status_and_filelist(legacy):
    result = mod.qualify_envelope(status(legacy=legacy), 'status', INDEX)
    assert result['completed'] and not result['pending'] and result['job_identity'] == JOB
    files = mod.qualify_envelope(filelist(legacy), 'get_req_files', INDEX, result['job_identity'])
    assert files['total_bytes'] == 200 and files['files'][0]['filename'] == 'subset.grb2'
    assert files['native_fields_qualified'] == files['native_bytes_downloaded'] == 0
    assert files['source_adopted'] is False


def test_observed_queued_for_processing_is_an_explicit_pending_status():
    value = mod.qualify_envelope(status('Queued for Processing'), 'status', INDEX)
    assert value['status'] == 'Queued for Processing' and value['pending'] is True
    assert value['completed'] is False and value['job_identity'] == JOB
    with pytest.raises(mod.access.SafeMetadataError, match='status_unknown'):
        mod.qualify_envelope(status('Queued For Processing'), 'status', INDEX)


@pytest.mark.parametrize('change', ['wrong_index', 'bool_index', 'missing_index', 'unknown_state',
                                  'identity_conflict', 'missing_code', 'error', 'mixed', 'wrong_wrapper'])
def test_status_cannot_qualify_unrelated_or_unknown_job(change):
    value = status()
    if change == 'wrong_index': value['data']['request_index'] = 999
    if change == 'bool_index': value['data']['request_index'] = True
    if change == 'missing_index': value['data'].pop('request_index')
    if change == 'unknown_state': value['data']['status'] = 'mysterious state'
    if change == 'identity_conflict': value['data']['rqstid'] = 'OTHER'+INDEX
    if change == 'missing_code': value.pop('http_response')
    if change == 'error': value['error_messages'] = ['unavailable']
    if change == 'mixed': value['https_response'] = 200
    if change == 'wrong_wrapper': value['data'] = [value['data']]
    with pytest.raises(mod.access.SafeMetadataError): mod.qualify_envelope(value, 'status', INDEX)


@pytest.mark.parametrize('change', ['empty', 'count', 'huge_total', 'huge_file', 'string_size', 'bool_size',
    'sum', 'host', 'http', 'query', 'fragment', 'traversal', 'encoding', 'other_job', 'tar', 'parent',
    'mismatch_name', 'duplicate', 'wrong_index', 'wrong_identity'])
def test_filelist_exact_identity_raw_grib_and_budgets(change):
    value = filelist(); data = value['data']; item = data['web_files'][0]
    if change == 'empty': data['web_files'] = []
    if change == 'count': data['web_files'] *= 5
    if change == 'huge_total': data['total_size'] = mod.MAXIMUM_TOTAL_BYTES+1
    if change == 'huge_file': item['size'] = mod.MAXIMUM_FILE_BYTES+1; data['total_size'] = item['size']
    if change == 'string_size': item['size'] = '200'
    if change == 'bool_size': item['size'] = True
    if change == 'sum': data['total_size'] += 1
    if change == 'host': item['web_path'] = item['web_path'].replace('gdex.ucar.edu', 'elsewhere.invalid')
    if change == 'http': item['web_path'] = item['web_path'].replace('https:', 'http:')
    if change == 'query': item['web_path'] += '?new=1'
    if change == 'fragment': item['web_path'] += '#fragment'
    if change == 'traversal': item['web_path'] = 'https://gdex.ucar.edu/dsrqst/'+JOB+'/../subset.grb2'
    if change == 'encoding': item['web_path'] = item['web_path'].replace('subset', '%73ubset')
    if change == 'other_job': item['web_path'] = item['web_path'].replace(JOB, 'OTHER1234567')
    if change == 'tar':
        item['wfile'] = 'subset.tar'; item['web_path'] = 'https://gdex.ucar.edu/dsrqst/'+JOB+'/subset.tar'
    if change == 'parent':
        item['wfile'] = 'prate.cdas1.202009.grb2'
        item['web_path'] = 'https://gdex.ucar.edu/dsrqst/'+JOB+'/'+item['wfile']
        item['size'] = data['total_size'] = 361338744
    if change == 'mismatch_name': item['wfile'] = 'other.grb2'
    if change == 'duplicate': data['web_files'] *= 2; data['total_size'] *= 2
    if change == 'wrong_index': data['request_index'] = 456
    if change == 'wrong_identity': data['request_id'] = 'OTHER1234567'
    with pytest.raises(mod.access.SafeMetadataError):
        mod.qualify_envelope(value, 'get_req_files', INDEX, JOB)


def test_per_file_and_total_exact_upper_bounds_are_allowed():
    value = filelist(); data = value['data']; item = data['web_files'][0]
    item['size'] = mod.MAXIMUM_FILE_BYTES
    other = dict(item, wfile='soil.grb2', web_path='https://gdex.ucar.edu/dsrqst/'+JOB+'/soil.grb2')
    support = {'wfile': 'unix-curl.'+INDEX+'.csh', 'size': 2,
        'web_path': 'https://gdex.ucar.edu/dsrqst/'+JOB+'/unix-curl.'+INDEX+'.csh'}
    data.update(web_files=[item, other, support], total_size=mod.MAXIMUM_TOTAL_BYTES)
    assert mod.qualify_envelope(value, 'get_req_files', INDEX, JOB)['total_bytes'] == mod.MAXIMUM_TOTAL_BYTES


def actual_style_files(index=INDEX, job=JOB):
    names_and_sizes = [('prate.gdas.199212.grb2', 375), ('prate.gdas.199301.grb2', 375),
                       ('dos-wget.'+index+'.bat', 601), ('unix-curl.'+index+'.csh', 800),
                       ('unix-wget.'+index+'.csh', 849)]
    return envelope({'total_size': 3000, 'web_files': [
        {'wfile': name, 'size': size,
         'web_path': 'https://request.gdex.ucar.edu/dsrqst/'+job+'/'+name}
        for name, size in names_and_sizes]})


def test_observed_small_monthly_named_subsets_and_three_helpers_are_separated():
    result = mod.qualify_envelope(actual_style_files(), 'get_req_files', INDEX, JOB)
    assert result['total_bytes'] == 3000 and result['download_bytes'] == 750
    assert result['total_listed_files'] == 5 and len(result['files']) == 2
    assert [item['filename'] for item in result['files']] == [
        'prate.gdas.199212.grb2', 'prate.gdas.199301.grb2']
    assert [item['bytes'] for item in result['files']] == [375, 375]
    assert len(result['ignored_support_files']) == 3
    assert all(item['download_authorized'] is item['execution_authorized'] is False
               for item in result['ignored_support_files'])
    assert result['native_bytes_downloaded'] == result['native_fields_qualified'] == 0


@pytest.mark.parametrize('change', ['evil_script', 'other_script_job', 'unknown_domain',
    'subdomain_suffix', 'traversal_support', 'wrong_sum', 'too_many_raw', 'no_raw', 'eighth_file'])
def test_auxiliary_compatibility_does_not_authorize_scripts_or_expand_scope(change):
    value = actual_style_files(); data = value['data']; item = data['web_files'][2]
    if change in ('evil_script', 'other_script_job', 'traversal_support'):
        name = {'evil_script': 'install.sh', 'other_script_job': 'dos-wget.9999999.bat',
                'traversal_support': '../dos-wget.'+INDEX+'.bat'}[change]
        item['wfile'] = name
        item['web_path'] = 'https://request.gdex.ucar.edu/dsrqst/'+JOB+'/'+name
    if change == 'unknown_domain': item['web_path'] = item['web_path'].replace('request.gdex.ucar.edu', 'request.invalid')
    if change == 'subdomain_suffix': item['web_path'] = item['web_path'].replace('request.gdex.ucar.edu', 'request.gdex.ucar.edu.evil.invalid')
    if change == 'wrong_sum': data['total_size'] += 1
    if change == 'too_many_raw':
        data['web_files'] = [{'wfile': str(i)+'.grb2', 'size': 1,
            'web_path': 'https://request.gdex.ucar.edu/dsrqst/'+JOB+'/'+str(i)+'.grb2'} for i in range(5)]
        data['total_size'] = 5
    if change == 'no_raw': data['web_files'] = data['web_files'][2:]; data['total_size'] = 2250
    if change == 'eighth_file': data['web_files'] += data['web_files'][:3]; data['total_size'] += 1351
    with pytest.raises(mod.access.SafeMetadataError):
        mod.qualify_envelope(value, 'get_req_files', INDEX, JOB)


def test_explicit_pending_refresh_preserves_first_body_and_never_allows_third(collector):
    calls = []
    def wire(request, timeout):
        calls.append(1); return Response(status('Queued' if len(calls) == 1 else 'Processing'))
    before = collector.summary()
    first = mod.fetch_job_metadata(collector, 'status', INDEX, FAKE, wire)
    again = mod.fetch_job_metadata(collector, 'status', INDEX, FAKE, wire)
    assert first['complete'] and again['complete'] and len(calls) == 1
    second = mod.fetch_job_metadata(collector, 'status', INDEX, FAKE, wire, refresh=True)
    assert second['complete'] and len(calls) == 2
    row = collector.snapshot()['requests'][mod.capture.transport_key(mod.task('status', INDEX))]
    assert row['lifetime_attempts'] == 2 and len(row['status_refreshes']) == 1
    assert row['status_refreshes'][0]['body_identity'] == first['body']
    assert Path(first['body']['path']).read_bytes() != Path(second['body']['path']).read_bytes()
    assert collector.summary()['attempts'] == before['attempts']+2
    with pytest.raises(mod.access.SafeMetadataError, match='second_status_observation_unavailable'):
        mod.fetch_job_metadata(collector, 'status', INDEX, FAKE, wire, refresh=True)
    assert len(calls) == 2
    assert_no_secret(collector.root.parent)


def test_completed_first_status_cannot_refresh_and_filelist_is_fetched_once(collector):
    calls = []
    def wire(request, timeout):
        calls.append(request.full_url)
        return Response(filelist() if 'get_req_files' in request.full_url else status())
    first = mod.fetch_job_metadata(collector, 'status', INDEX, FAKE, wire)
    assert first['metadata']['completed']
    with pytest.raises(mod.access.SafeMetadataError, match='pending_first_status'):
        mod.fetch_job_metadata(collector, 'status', INDEX, FAKE, wire, refresh=True)
    files = mod.fetch_job_metadata(collector, 'get_req_files', INDEX, FAKE, wire)
    again = mod.fetch_job_metadata(collector, 'get_req_files', INDEX, FAKE, wire)
    assert files['complete'] and again['complete'] and len(calls) == 2
    assert files['files_downloaded'] == 0
    with pytest.raises(mod.access.SafeMetadataError, match='refresh_scope'):
        mod.fetch_job_metadata(collector, 'get_req_files', INDEX, FAKE, wire, refresh=True)


def test_pending_or_absent_status_prevents_file_listing(collector):
    with pytest.raises(mod.access.SafeMetadataError, match='required_cache_missing'):
        mod.fetch_job_metadata(collector, 'get_req_files', INDEX, FAKE,
                               lambda *a, **k: pytest.fail('Premature file-list request'))
    mod.fetch_job_metadata(collector, 'status', INDEX, FAKE, lambda *a, **k: Response(status('Queued')))
    with pytest.raises(mod.access.SafeMetadataError, match='completed_status_identity'):
        mod.fetch_job_metadata(collector, 'get_req_files', INDEX, FAKE,
                               lambda *a, **k: pytest.fail('Premature file-list request'))


def test_unknown_complete_schema_is_retained_but_cannot_authorize_refresh(collector):
    result = mod.fetch_job_metadata(collector, 'status', INDEX, FAKE,
        lambda *a, **k: Response(status('new unknown provider status')))
    assert not result['complete'] and result['body'] and Path(result['body']['path']).exists()
    assert result['failure'] == 'job_status_unknown'
    with pytest.raises(mod.access.SafeMetadataError, match='status_unknown'):
        mod.fetch_job_metadata(collector, 'status', INDEX, FAKE,
            lambda *a, **k: pytest.fail('Unknown schema refreshed'), refresh=True)


@pytest.mark.parametrize('code', [401, 403, 429])
def test_application_errors_stop_one_observation_and_429_closes_host(collector, code):
    result = mod.fetch_job_metadata(collector, 'status', INDEX, FAKE,
        lambda *a, **k: Response({'status': 'error', 'http_response': code,
                                 'error_messages': ['stopped'], 'data': {}}))
    assert not result['complete'] and result['wire']['wire_requests'] == 1
    assert result['wire']['application_stop_code'] == code
    if code == 429: assert collector.summary()['hosts']['gdex.ucar.edu']['blocked']
    assert collector.summary()['hosts']['tds.gdex.ucar.edu']['blocked']
    assert_no_secret(collector.root.parent)


@pytest.mark.parametrize('kind', ['secret', 'escaped', 'header', 'truncated', 'overflow', 'duplicate'])
def test_unsafe_transport_never_releases_secret_or_enables_automatic_retry(collector, kind):
    value, headers = status(), {}
    if kind == 'secret': value['data']['description'] = FAKE
    if kind == 'escaped': value = ('{"data":"'+''.join('\\u%04x' % ord(c) for c in FAKE)+'"}').encode()
    if kind == 'header': headers['ETag'] = FAKE
    if kind == 'truncated': headers['Content-Length'] = str(len(json.dumps(value).encode())+5)
    if kind == 'overflow': headers['Content-Length'] = str(mod.BODY_CAP+1)
    if kind == 'duplicate': value = b'{"status":"ok","status":"error"}'
    response = Response(value, headers=headers)
    result = mod.fetch_job_metadata(collector, 'status', INDEX, FAKE, lambda *a, **k: response)
    assert not result['complete'] and result['body'] is None
    assert FAKE not in json.dumps(result)
    with pytest.raises(mod.access.SafeMetadataError, match='failed_or_interrupted'):
        mod.fetch_job_metadata(collector, 'status', INDEX, FAKE,
            lambda *a, **k: pytest.fail('Automatic retry'))
    assert_no_secret(collector.root.parent)


def test_explicit_B_daily_metadata_charges_B_and_preserves_C(collector):
    before = collector.summary(); calls = []
    def wire(request, timeout):
        calls.append(request.full_url)
        if 'get_req_files' in request.full_url: return Response(filelist())
        return Response(status('Queued' if len(calls) == 1 else 'Completed'))
    first = mod.fetch_job_metadata(collector, 'status', INDEX, FAKE, wire, package='B')
    assert first['complete'] and first['metadata']['pending']
    second = mod.fetch_job_metadata(collector, 'status', INDEX, FAKE, wire, refresh=True, package='B')
    assert second['complete'] and second['metadata']['completed']
    files = mod.fetch_job_metadata(collector, 'get_req_files', INDEX, FAKE, wire, package='B')
    assert files['complete'] and len(calls) == 3
    after = collector.summary()
    assert after['packages']['C'] == before['packages']['C']
    assert after['packages']['B']['attempts'] == 3
    assert after['packages']['B']['charged_bytes'] == sum(
        len(json.dumps(value).encode()) for value in (status('Queued'), status(), filelist()))
    row = collector.snapshot()['requests'][mod.capture.transport_key(mod.task('status', INDEX))]
    assert [attempt['package'] for attempt in row['attempt_records']] == ['B', 'B']


@pytest.mark.parametrize('package', ['A', 'D', '', None, True, 1])
def test_unregistered_job_package_refused_before_registration_or_wire(collector, package):
    before = collector.snapshot()
    with pytest.raises(mod.access.SafeMetadataError, match='package_unregistered'):
        mod.fetch_job_metadata(collector, 'status', INDEX, FAKE,
            lambda *a, **k: pytest.fail('Invalid package reached wire'), package=package)
    assert collector.snapshot() == before


@pytest.mark.parametrize('initial,changed', [('B', 'C'), ('C', 'B')])
@pytest.mark.parametrize('operation,refresh', [('status', False), ('status', True), ('get_req_files', False)])
def test_job_allocation_cannot_change_across_observations_or_operations(collector, initial, changed,
                                                                     operation, refresh):
    mod.fetch_job_metadata(collector, 'status', INDEX, FAKE,
        lambda *a, **k: Response(status('Queued')), package=initial)
    before = collector.snapshot()
    with pytest.raises(mod.access.SafeMetadataError, match='package_allocation_changed'):
        mod.fetch_job_metadata(collector, operation, INDEX, FAKE,
            lambda *a, **k: pytest.fail('Changed allocation reached wire'),
            refresh=refresh, package=changed)
    assert collector.snapshot() == before
