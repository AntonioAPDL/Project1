"""Offline fault injection through the unchanged collector and durable budget."""
from collections import deque
from http.client import RemoteDisconnected
import io
import json
from pathlib import Path
import socket
import ssl
import sys
from types import SimpleNamespace
from urllib.error import HTTPError, URLError
from urllib.request import Request

import pytest
import requests
import urllib3.exceptions as u3

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_transport_recovery as core
import prepare_gefs_remaining_origins as collector


URL = collector.legacy.object_url('2021-02-06', 0, 54)
STAMP = 'Sat, 06 Feb 2021 04:00:00 GMT'
EXPECTED = {'size': 4, 'etag': '"fixed"', 'last_modified': '2021-02-06T04:00:00.000Z'}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Offline test attempted network'))
    monkeypatch.setattr(collector.shutil, 'disk_usage', lambda _: SimpleNamespace(free=10**15))


def make_budget(tmp_path, *, phase='indices', maximum_new_requests=None, **overrides):
    limits = {'source_body_bytes': 10_000_000, 'index_body_bytes': 5_000_000,
              'retained_bytes': 40*1024**3, 'minimum_free_bytes': 30*1024**3,
              'workers': 1, 'maximum_attempts_per_request': 2, 'maximum_total_attempts': 100}
    limits.update(overrides)
    root = tmp_path/'campaign_runtime'/'capture'
    root.mkdir(parents=True, exist_ok=True)
    return collector.Budget(root, limits, collector.Storage(root, limits), phase, maximum_new_requests)


class RawBody:
    def __init__(self, body=b'data', *, partial_error=None):
        self.body = io.BytesIO(body)
        self.partial_error, self.reads = partial_error, 0

    def read(self, count, decode_content=False):
        assert decode_content is False
        self.reads += 1
        if self.partial_error is not None:
            if self.reads == 1:
                return self.body.read(2)
            raise self.partial_error
        return self.body.read(count)


class Response:
    def __init__(self, body=b'data', *, status=200, headers=None, partial_error=None):
        self.status_code = status
        self.headers = {'Content-Length': str(len(body)), 'ETag': '"fixed"', 'Last-Modified': STAMP,
                        **(headers or {})}
        self.raw = RawBody(body, partial_error=partial_error)
        self.closed = 0

    def close(self):
        self.closed += 1


class Session:
    def __init__(self, outcome):
        self.outcome, self.calls, self.closed, self.adapters = outcome, [], 0, []
        self.cookies = SimpleNamespace(clear=lambda: None)

    def mount(self, scheme, adapter):
        self.adapters.append((scheme, adapter))

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome

    def close(self):
        self.closed += 1


class Factory:
    """Use the actual frozen PooledOpener, injecting only the wire session."""
    def __init__(self, outcomes):
        self.outcomes, self.sessions = deque(outcomes), []

    def __call__(self):
        assert self.outcomes, 'Unexpected extra wire attempt'
        session = Session(self.outcomes.popleft())
        self.sessions.append(session)
        return collector.pooled.PooledOpener(session=session)


def adapter(monkeypatch, outcomes, *, enabled=True, **kwargs):
    factory = Factory(outcomes)
    opener = core.FreshOpener(factory=factory)
    monkeypatch.setattr(collector.metadata, 'open_metadata', opener)
    sleeps = []
    wrapper = core.RecoveryPayload(original=collector.payload, opener=opener,
                                   retry_enabled=enabled, sleep=sleeps.append, **kwargs)
    return wrapper, opener, factory, sleeps


def directory(budget):
    return collector.directories(budget.ledger.parent, '2021-02-07')


def events(budget):
    return [json.loads(line) for line in budget.ledger.read_text().splitlines()]


def test_one_fresh_session_per_get_and_duplicate_cache_uses_no_wire(tmp_path, monkeypatch):
    b = make_budget(tmp_path)
    response = Response()
    wrapper, fresh, factory, sleeps = adapter(monkeypatch, [response])
    d = directory(b)
    assert wrapper(URL+'.idx', b, d, EXPECTED)[0] == b'data'
    assert wrapper(URL+'.idx', b, d, EXPECTED)[0] == b'data'
    assert b.request_attempts == b.new_requests == fresh.requests_opened == 1
    assert b.bytes == b.observed_bytes == b.index_bytes == 4
    assert b.uncertain_bytes == 0 and not b.pending and not b.reservations
    assert factory.sessions[0].closed == response.closed == fresh.responses_closed == 1
    assert factory.sessions[0].trust_env is False
    retry = factory.sessions[0].adapters[0][1].max_retries
    assert retry.total == retry.connect == retry.read == retry.redirect == retry.status == 0
    assert sleeps == [] and wrapper.retries_started == 0


def test_remote_close_retry_uses_second_fresh_get_and_original_ledger(tmp_path, monkeypatch):
    b = make_budget(tmp_path)
    wrapper, fresh, factory, sleeps = adapter(monkeypatch, [requests.ConnectionError(RemoteDisconnected('closed')), Response()])
    assert wrapper(URL+'.idx', b, directory(b), EXPECTED)[0] == b'data'
    assert b.request_attempts == fresh.requests_opened == 2
    assert b.attempts[b.key(URL+'.idx')] == 2
    assert b.bytes == 4 and b.uncertain_bytes == 0
    assert all(s.closed == 1 for s in factory.sessions)
    assert sleeps == [2.0]
    assert wrapper.retry_decisions == wrapper.retries_started == wrapper.retries_succeeded == 1
    decision = [r for r in events(b) if r['event'] == 'transport_recovery_decision']
    assert len(decision) == 1 and decision[0]['decision'] == 'retry_once'
    assert len([r for r in events(b) if r['event'] == 'request']) == 2


def test_partial_body_uncertain_charge_survives_retry_and_restart(tmp_path, monkeypatch):
    b = make_budget(tmp_path)
    wrapper, _, factory, _ = adapter(monkeypatch, [Response(partial_error=ConnectionResetError('mid-body')), Response()])
    assert wrapper(URL+'.idx', b, directory(b), EXPECTED)[0] == b'data'
    assert b.observed_bytes == 6
    assert b.uncertain_bytes == collector.daily.INDEX_LIMIT-2
    assert b.bytes == b.index_bytes == collector.daily.INDEX_LIMIT+4
    assert all(s.closed == 1 for s in factory.sessions)
    resumed = make_budget(tmp_path)
    assert resumed.bytes == b.bytes and resumed.uncertain_bytes == b.uncertain_bytes
    assert resumed.attempts[resumed.key(URL+'.idx')] == 2
    assert not resumed.pending and not resumed.reservations
    assert len(list((directory(b)/'responses').glob('*.json'))) == 1


def test_policy_disabled_smoke_stops_first_error_then_restart_uses_remaining_attempt(tmp_path, monkeypatch):
    b = make_budget(tmp_path)
    wrapper, _, _, sleeps = adapter(monkeypatch, [RemoteDisconnected('closed')], enabled=False)
    with pytest.raises(RemoteDisconnected):
        wrapper(URL+'.idx', b, directory(b), EXPECTED)
    assert b.request_attempts == 1 and sleeps == []
    resumed = make_budget(tmp_path)
    recovery, fresh, _, _ = adapter(monkeypatch, [Response()])
    assert recovery(URL+'.idx', resumed, directory(resumed), EXPECTED)[0] == b'data'
    assert resumed.request_attempts == 2 and fresh.requests_opened == 1
    assert recovery.retries_started == 0


def test_two_failures_are_terminal_and_cannot_gain_allowance_on_restart(tmp_path, monkeypatch):
    b = make_budget(tmp_path)
    wrapper, fresh, _, _ = adapter(monkeypatch, [RemoteDisconnected('first'), ConnectionResetError('second')])
    with pytest.raises(ConnectionResetError):
        wrapper(URL+'.idx', b, directory(b), EXPECTED)
    assert b.request_attempts == fresh.requests_opened == 2
    resumed = make_budget(tmp_path)
    with pytest.raises(ValueError, match='lifetime'):
        wrapper(URL+'.idx', resumed, directory(resumed), EXPECTED)
    assert resumed.request_attempts == 2 and fresh.requests_opened == 2
    assert not list((directory(b)/'responses').glob('*.json'))


@pytest.mark.parametrize('status', [301, 401, 403, 404, 429, 500, 503])
def test_http_status_and_rate_limit_are_never_retried(tmp_path, monkeypatch, status):
    b = make_budget(tmp_path)
    wrapper, fresh, factory, sleeps = adapter(monkeypatch, [Response(status=status)])
    with pytest.raises(ValueError, match='HTTP status'):
        wrapper(URL+'.idx', b, directory(b), EXPECTED)
    assert b.request_attempts == fresh.requests_opened == 1 and sleeps == []
    assert factory.sessions[0].closed == 1
    assert not b.pending and not b.reservations and b.bytes == 0
    if status == 429:
        assert (b.ledger.parent/'service_stop.json').is_file()
        with pytest.raises(ValueError, match='service stop'):
            make_budget(tmp_path).before_request(URL+'.idx')


@pytest.mark.parametrize('error', [ssl.SSLError('TLS'), requests.exceptions.SSLError('certificate'),
    requests.exceptions.ProxyError('proxy'), ValueError('source identity'), KeyboardInterrupt(),
    URLError('unclassified')], ids=lambda e: type(e).__name__)
def test_excluded_failures_are_never_retried(tmp_path, monkeypatch, error):
    b = make_budget(tmp_path)
    wrapper, fresh, factory, sleeps = adapter(monkeypatch, [error])
    with pytest.raises(type(error)):
        wrapper(URL+'.idx', b, directory(b), EXPECTED)
    assert b.request_attempts == fresh.requests_opened == 1 and sleeps == []
    assert factory.sessions[0].closed == 1
    assert not b.pending and not b.reservations


def test_urllib_http_error_retains_original_status_validation(tmp_path, monkeypatch):
    b = make_budget(tmp_path)
    error = HTTPError(URL+'.idx', 503, 'unavailable', {'Content-Length': '4'}, io.BytesIO(b'data'))
    wrapper, fresh, _, sleeps = adapter(monkeypatch, [error])
    with pytest.raises(ValueError, match='HTTP status'):
        wrapper(URL+'.idx', b, directory(b), EXPECTED)
    assert fresh.requests_opened == 1 and sleeps == []


@pytest.mark.parametrize('error', [requests.ConnectionError(ssl.SSLError('cert')),
    URLError(ssl.SSLCertVerificationError('cert')), u3.ProtocolError('outer', ValueError('validation'))])
def test_nested_tls_or_validation_excludes_communication_retry(error):
    assert core.transient_communication_error(error) is False


@pytest.mark.parametrize('error', [RemoteDisconnected(), ConnectionResetError(), TimeoutError(),
    requests.exceptions.ConnectTimeout(), requests.exceptions.ReadTimeout(),
    URLError(RemoteDisconnected()), u3.ProtocolError('closed', ConnectionResetError())])
def test_only_recognized_communication_types_are_candidates(error):
    assert core.transient_communication_error(error) is True


@pytest.mark.parametrize('failure', ['length', 'encoding', 'etag'])
def test_original_header_and_archive_checks_are_not_waived(tmp_path, monkeypatch, failure):
    headers = {'Content-Length': None} if failure == 'length' else (
        {'Content-Encoding': 'gzip'} if failure == 'encoding' else {'ETag': '"changed"'})
    b = make_budget(tmp_path)
    wrapper, fresh, _, sleeps = adapter(monkeypatch, [Response(headers=headers)])
    with pytest.raises(ValueError):
        wrapper(URL+'.idx', b, directory(b), EXPECTED)
    assert b.request_attempts == fresh.requests_opened == 1 and sleeps == []
    assert not list((directory(b)/'responses').glob('*.json'))


def test_native_retry_preserves_exact_range_and_parent_checks(tmp_path, monkeypatch):
    b = make_budget(tmp_path, phase='native')
    response = Response(status=206, headers={'Content-Range': 'bytes 100-103/1000'})
    wrapper, fresh, factory, _ = adapter(monkeypatch, [RemoteDisconnected(), response])
    expected = {**EXPECTED, 'size': 1000}
    assert wrapper(URL, b, directory(b), expected, start=100, end=103)[0] == b'data'
    assert b.request_attempts == fresh.requests_opened == 2
    for s in factory.sessions:
        _, kwargs = s.calls[0]
        assert kwargs['headers']['Range'] == 'bytes=100-103'
        assert kwargs['allow_redirects'] is False and kwargs['stream'] is True
    assert b.bytes == 4 and b.index_bytes == 0


def test_wrong_native_range_is_terminal_without_full_object_fallback(tmp_path, monkeypatch):
    b = make_budget(tmp_path, phase='native')
    wrapper, fresh, _, sleeps = adapter(monkeypatch, [Response(status=206, headers={'Content-Range': 'bytes 0-3/1000'})])
    with pytest.raises(ValueError, match='range'):
        wrapper(URL, b, directory(b), {**EXPECTED, 'size': 1000}, start=100, end=103)
    assert fresh.requests_opened == 1 and sleeps == [] and b.bytes == 0


@pytest.mark.parametrize('guard', ['window', 'total_attempts', 'source', 'index'])
def test_retry_respects_original_window_attempt_and_byte_caps(tmp_path, monkeypatch, guard):
    settings = {'maximum_new_requests': 1} if guard == 'window' else (
        {'maximum_total_attempts': 1} if guard == 'total_attempts' else
        {'source_body_bytes': collector.daily.INDEX_LIMIT} if guard == 'source' else
        {'index_body_bytes': collector.daily.INDEX_LIMIT})
    b = make_budget(tmp_path, **settings)
    first = Response(partial_error=ConnectionResetError()) if guard in ('source', 'index') else RemoteDisconnected()
    wrapper, fresh, _, sleeps = adapter(monkeypatch, [first])
    with pytest.raises((ConnectionResetError, RemoteDisconnected)):
        wrapper(URL+'.idx', b, directory(b), EXPECTED)
    assert b.request_attempts == fresh.requests_opened == 1 and sleeps == []


def test_no_post_or_nonpublic_get_reaches_factory():
    factory = Factory([])
    fresh = core.FreshOpener(factory)
    for request in (Request(URL, method='POST'), Request('https://example.com/data')):
        with pytest.raises(ValueError, match='public GEFS GET'):
            fresh(request)
    assert fresh.requests_opened == 0 and factory.sessions == []


def test_published_cache_blocks_retry_even_if_later_code_raises(tmp_path, monkeypatch):
    b = make_budget(tmp_path)
    _, fresh, _, sleeps = adapter(monkeypatch, [Response()])
    def published_then_error(*args, **kwargs):
        collector.payload(*args, **kwargs)
        raise requests.ConnectionError('after cache publication')
    wrapper = core.RecoveryPayload(published_then_error, fresh, retry_enabled=True, sleep=sleeps.append)
    with pytest.raises(requests.ConnectionError):
        wrapper(URL+'.idx', b, directory(b), EXPECTED)
    assert b.request_attempts == 1 and sleeps == []
    assert [r for r in events(b) if r['event'] == 'transport_recovery_decision'][-1]['reason'] == 'response_cache_already_published'


def test_unsettled_accounting_prevents_retry_and_restart_charges_once(tmp_path, monkeypatch):
    b = make_budget(tmp_path)
    _, fresh, _, sleeps = adapter(monkeypatch, [RemoteDisconnected()])
    def deliberately_abandoned(url, budget, d, inv, **kwargs):
        budget.before_request(url)
        budget.reserve(8)
        budget.local.request_id = 'crashed'
        budget.event({'event': 'request', 'request_id': 'crashed', 'url': url,
                      'byte_start': None, 'byte_end': None, 'reserved_bytes': 8})
        fresh(Request(url, headers={'Accept-Encoding': 'identity'}))
    wrapper = core.RecoveryPayload(deliberately_abandoned, fresh, retry_enabled=True, sleep=sleeps.append)
    with pytest.raises(RemoteDisconnected):
        wrapper(URL+'.idx', b, directory(b), EXPECTED)
    assert b.pending and b.reservations and sleeps == []
    resumed = make_budget(tmp_path)
    assert resumed.bytes == resumed.uncertain_bytes == 8 and not resumed.pending
    assert make_budget(tmp_path).bytes == 8


def test_fresh_finalization_closes_abandoned_response_once():
    response = Response()
    factory = Factory([response])
    fresh = core.FreshOpener(factory)
    fresh(Request(URL+'.idx', headers={'Accept-Encoding': 'identity'}))
    fresh.close()
    fresh.close()
    assert response.closed == factory.sessions[0].closed == fresh.responses_closed == 1


@pytest.mark.parametrize('backoff', [-1, float('inf'), float('nan'), 61, True])
def test_retry_backoff_is_bounded(backoff):
    with pytest.raises(ValueError, match='Backoff'):
        core.RecoveryPayload(lambda *a: None, core.FreshOpener(Factory([])), backoff_seconds=backoff)
