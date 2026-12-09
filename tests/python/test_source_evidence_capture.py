"""Offline controls for the two original-archive evidence records."""
import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import source_evidence_capture as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def denied(*a, **k):
        pytest.fail('Source evidence test attempted network')
    monkeypatch.setattr(socket, 'create_connection', denied)
    monkeypatch.setattr(socket.socket, 'connect', denied)


def manifest(tmp_path):
    path = tmp_path / 'discovery.json'
    path.write_text(json.dumps({'kind': 'weather_source_targeted_discovery',
        'query_count': 4, 'direct_body_requests_executed': 0,
        'results': [{'url': url, 'disposition': 'PROPOSE_CAPTURE'} for url in m.URLS]}))
    return m.make_manifest(path)


def test_only_two_literal_discovered_records_and_original_encoded_query(tmp_path):
    value = manifest(tmp_path)
    assert [x['url'] for x in value['tasks']] == list(m.URLS)
    assert value['tasks'][0]['url'].endswith('.pdf?id=30189')
    assert value['tasks'][1]['url'].endswith('gov.noaa.ncdc%3AC00765')
    assert value['maximum_new_requests'] == 2
    assert value['historical_eligibility'] == 'UNKNOWN'
    assert value['source_adopted'] is False and value['model_fits_started'] == 0


@pytest.mark.parametrize('fault', ['url', 'cap', 'timeout', 'retry', 'redirect', 'third', 'adopted', 'eligible'])
def test_changed_request_scope_or_adoption_is_refused(tmp_path, fault):
    value = manifest(tmp_path)
    if fault == 'url': value['tasks'][0]['url'] += '&extra=1'
    if fault == 'cap': value['tasks'][0]['max_body_bytes'] *= 2
    if fault == 'timeout': value['tasks'][0]['timeout_seconds'] = 60
    if fault == 'retry': value['automatic_retries'] = 1
    if fault == 'redirect': value['redirects_followed'] = True
    if fault == 'third': value['tasks'].append(copy.deepcopy(value['tasks'][0]))
    if fault == 'adopted': value['source_adopted'] = True
    if fault == 'eligible': value['historical_eligibility'] = 'PASS'
    with pytest.raises(ValueError): m.validate_manifest(value)


def test_discovery_identity_change_is_refused_before_any_request(tmp_path):
    value = manifest(tmp_path)
    Path(value['discovery']['path']).write_text('{}')
    with pytest.raises(m.access.SafeMetadataError): m.validate_manifest(value)


@pytest.mark.parametrize('fault', ['urls', 'requests', 'bytes', 'oldcap', 'newcap', 'adopted'])
def test_authorization_cannot_expand_or_bypass_the_exact_amendment(tmp_path, fault):
    value = {'kind': 'cfs_source_evidence_capture_authorization', 'scope_urls': list(m.URLS),
             'maximum_new_requests': 2, 'maximum_new_body_bytes': 2 * m.BODY_CAP,
             'old_A_logical_requests': 40, 'new_A_logical_requests': 42,
             'source_adopted': False, 'model_fits_started': 0}
    if fault == 'urls': value['scope_urls'].reverse()
    if fault == 'requests': value['maximum_new_requests'] = 3
    if fault == 'bytes': value['maximum_new_body_bytes'] += 1
    if fault == 'oldcap': value['old_A_logical_requests'] = 41
    if fault == 'newcap': value['new_A_logical_requests'] = 44
    if fault == 'adopted': value['source_adopted'] = True
    path = tmp_path / 'authorization.json'; path.write_text(json.dumps(value))
    with pytest.raises(ValueError): m.validate_authorization(path)


class FakeCollector:
    def __init__(self, fail_at=None, altered_cache=False):
        self.calls = []; self.fail_at = fail_at; self.requests = {}; self.altered_cache = altered_cache
    def fetch(self, task):
        self.calls.append(task['url'])
        if len(self.calls) == self.fail_at:
            raise m.capture.CaptureError('fixture failure')
        body = b'retained official document'
        self.requests[m.capture.transport_key(task)] = {'cache': {
            'path': '/fixture/document', 'bytes': len(body),
            'sha256': '0' * 64 if self.altered_cache else m.capture.sha(body)}}
        return body, {'Content-Type': 'application/pdf'}
    def snapshot(self): return {'requests': self.requests}


@pytest.mark.parametrize('fail_at', [1, 2])
def test_request_failure_stops_immediately_without_retry_or_next_url(tmp_path, fail_at):
    collector = FakeCollector(fail_at=fail_at)
    rows, complete = m.run_requests(collector, manifest(tmp_path))
    assert complete is False
    assert collector.calls == list(m.URLS[:fail_at])
    assert len(rows) == fail_at and rows[-1]['complete'] is False
    assert all(x['complete'] for x in rows[:-1])


def test_cache_identity_mismatch_prevents_second_request(tmp_path):
    collector = FakeCollector(altered_cache=True)
    rows, complete = m.run_requests(collector, manifest(tmp_path))
    assert complete is False and len(collector.calls) == 1
    assert rows[0]['failure_category'] == 'ValueError'


def test_complete_capture_keeps_bound_bodies_without_asserting_eligibility(tmp_path):
    collector = FakeCollector()
    rows, complete = m.run_requests(collector, manifest(tmp_path))
    assert complete and len(rows) == len(collector.calls) == 2
    assert all(set(x['body']) == {'path', 'bytes', 'sha256'} for x in rows)
    assert not any('eligibility' in x for x in rows)


def frozen_fixture(tmp_path, monkeypatch):
    runtime = tmp_path / 'stage'; folder = runtime / 'sources'; folder.mkdir(parents=True)
    for name in (*m.SOURCE_NAMES, 'campaign.json'):
        (folder / name).write_text('fixture')
    (runtime / 'source_freeze.json').write_text(json.dumps([m.access.identity(x) for x in folder.iterdir()]))
    monkeypatch.setattr(m, '__file__', str(folder / 'source_evidence_capture.py'))
    return runtime


def test_preimport_freeze_refuses_changed_dependency(tmp_path, monkeypatch):
    runtime = frozen_fixture(tmp_path, monkeypatch)
    m._bootstrap(runtime)
    (runtime / 'sources/cfs_bounded_capture.py').write_text('altered')
    with pytest.raises(ValueError): m._bootstrap(runtime)


def test_preimport_freeze_refuses_missing_or_extra_source(tmp_path, monkeypatch):
    runtime = frozen_fixture(tmp_path, monkeypatch)
    path = runtime / 'source_freeze.json'; rows = json.loads(path.read_text())
    rows.pop(); path.write_text(json.dumps(rows))
    with pytest.raises(ValueError): m._bootstrap(runtime)


def test_nonfrozen_execution_refused_before_transport(tmp_path):
    with pytest.raises(ValueError, match='frozen_entrypoint_required'):
        m.execute(tmp_path)


def test_closed_receipt_prevents_even_reopening_collector(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'verify_loaded_modules', lambda runtime: None)
    (tmp_path / 'capture_receipt.json').write_text('{}')
    with pytest.raises(ValueError, match='targeted_capture_already_closed'):
        m.execute(tmp_path)


def test_interrupted_campaign_with_prior_attempt_cannot_implicitly_resume(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'verify_loaded_modules', lambda runtime: None)
    monkeypatch.setattr(m, 'verify', lambda runtime: {
        'deadline_utc': (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        'baseline': {'attempts': 137, 'charged_bytes': 9488819, 'observed_bytes': 4770227}})
    class AlreadyAttempted:
        def __init__(self, *a, **k): pass
        def snapshot(self):
            return {'active': 0, 'reserved_bytes': 0,
                    'attempts': 138, 'charged_bytes': 9488819, 'observed_bytes': 4770227}
        def fetch(self, task): pytest.fail('Attempted campaign reached wire')
    monkeypatch.setattr(m.capture, 'BoundedCapture', AlreadyAttempted)
    with pytest.raises(ValueError, match='fresh_unattempted_campaign_required_no_implicit_resume'):
        m.execute(tmp_path)
