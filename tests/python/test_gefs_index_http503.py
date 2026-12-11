"""Offline fault injection through the unchanged full-index reader and ledger."""
from datetime import datetime, timezone
from http.client import RemoteDisconnected
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_index_http503 as adapter
import test_gefs_transport_recovery as wire

NOW = datetime(2026, 12, 11, 19, 0, tzinfo=timezone.utc)
URL = wire.URL+'.idx'


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('No network permitted'))
    monkeypatch.setattr(wire.collector.shutil, 'disk_usage',
                        lambda _: type('Free', (), {'free': 10**15})())


def environment(tmp_path, outcomes, **limits):
    budget = wire.make_budget(tmp_path, **limits)
    return budget, wire.directory(budget), wire.Factory(outcomes), []


def opened(env, **kwargs):
    b, d, factory, sleeps = env
    return adapter.transport(wire.collector, wire.core, factory=factory,
        sleep=sleeps.append, now=lambda: NOW, **kwargs)


def fetch(env, payload):
    b, d, *_ = env
    return payload(URL, b, d, wire.EXPECTED)


def decisions(env):
    return [row for row in wire.events(env[0]) if row['event'] == 'http503_retry_decision']


def test_503_then_200_retains_original_accounting_cache_and_fresh_sessions(tmp_path):
    bad = wire.Response(status=503, headers={'Retry-After': '3'})
    good = wire.Response()
    env = environment(tmp_path, [bad, good]); b, d, factory, sleeps = env
    before = wire.collector.daily.fetch_exact, wire.collector.metadata.open_metadata
    with opened(env) as payload:
        assert fetch(env, payload)[0] == b'data'
        assert fetch(env, payload)[0] == b'data'
        assert payload.retry_decisions == payload.retries_started == payload.retries_succeeded == 1
        assert payload.opener.requests_opened == 2
        assert payload.original.retries_started == 0
    assert (wire.collector.daily.fetch_exact, wire.collector.metadata.open_metadata) == before
    assert not hasattr(wire.collector.daily, '_index_http503_active')
    assert b.request_attempts == b.new_requests == b.attempts[b.key(URL)] == 2
    assert b.bytes == b.observed_bytes == b.index_bytes == 4 and b.uncertain_bytes == 0
    assert not b.pending and not b.reservations
    assert bad.raw.reads == 0 and bad.closed == good.closed == 1 and sleeps == [3.0]
    proof = [row for row in wire.events(b) if row['event'] == 'http503_response_evidence']
    assert len(proof) == 1 and proof[0]['retry_after'] == '3'
    assert proof[0]['accounting_settled'] and proof[0]['body_read'] is False
    assert decisions(env)[0]['decision'] == 'retry_once'
    assert decisions(env)[0]['lifetime_exact_attempts'] == 1
    for session in factory.sessions:
        assert session.closed == 1 and session.trust_env is False
        retry = session.adapters[0][1].max_retries
        assert retry.total == retry.connect == retry.read == retry.redirect == retry.status == 0
        assert session.calls[0][1]['allow_redirects'] is False


def test_repeated_503_stops_and_restored_budget_never_gets_a_third_attempt(tmp_path):
    env = environment(tmp_path, [wire.Response(status=503), wire.Response(status=503)])
    b, _, factory, sleeps = env
    with opened(env) as payload:
        with pytest.raises(adapter.HTTP503): fetch(env, payload)
    assert b.request_attempts == len(factory.sessions) == 2 and sleeps == [2.0]
    assert decisions(env)[-1]['reason'] == 'single_503_retry_finished_unsuccessfully'
    restored = wire.make_budget(tmp_path)
    env = (restored, env[1], wire.Factory([]), [])
    with opened(env) as payload:
        with pytest.raises(ValueError, match='lifetime'): fetch(env, payload)
    assert restored.request_attempts == 2 and restored.new_requests == 0
    assert not b.pending and not b.reservations


@pytest.mark.parametrize('first,second,expected_reason', [
    (wire.Response(status=503), RemoteDisconnected('after503'), 'single_503_retry_finished_unsuccessfully'),
    (RemoteDisconnected('before503'), wire.Response(status=503), 'exactly_one_new_durable_GET_not_established'),
])
def test_communication_and_503_share_one_retry_and_never_open_third_GET(tmp_path, first, second, expected_reason):
    env = environment(tmp_path, [first, second]); b, _, factory, sleeps = env
    with opened(env) as payload:
        with pytest.raises((adapter.HTTP503, RemoteDisconnected)): fetch(env, payload)
        assert payload.opener.requests_opened == 2
    assert len(factory.sessions) == b.request_attempts == 2 and sleeps == [2.0]
    assert decisions(env)[-1]['reason'] == expected_reason
    assert not b.pending and not b.reservations


def test_communication_retry_remains_unchanged_without_503(tmp_path):
    env = environment(tmp_path, [RemoteDisconnected('closed'), wire.Response()])
    with opened(env) as payload:
        assert fetch(env, payload)[0] == b'data'
        assert payload.original.retries_succeeded == 1 and payload.retries_started == 0
    assert env[3] == [2.0] and decisions(env) == [] and env[0].request_attempts == 2


@pytest.mark.parametrize('status', [301, 302, 400, 403, 404, 429, 500, 502, 504])
def test_other_statuses_remain_terminal_without_body_read(tmp_path, status):
    response = wire.Response(status=status)
    env = environment(tmp_path, [response]); b, _, factory, sleeps = env
    with opened(env) as payload:
        with pytest.raises(ValueError, match='HTTP status'): fetch(env, payload)
    assert b.request_attempts == len(factory.sessions) == 1 and sleeps == []
    assert response.raw.reads == 0 and not b.pending and not b.reservations
    assert decisions(env) == []
    assert (b.ledger.parent/'service_stop.json').exists() == (status == 429)


@pytest.mark.parametrize('headers', [{'Content-Encoding': 'gzip'}, {'Content-Length': None},
    {'Content-Length': '999999'}, {'ETag': '"changed"'}, {'Last-Modified': 'invalid'}])
def test_header_and_archive_failures_never_become_503_retry(tmp_path, headers):
    env = environment(tmp_path, [wire.Response(headers=headers)])
    with opened(env) as payload:
        with pytest.raises((ValueError, TypeError)): fetch(env, payload)
    assert env[0].request_attempts == 1 and env[3] == [] and decisions(env) == []
    assert not list((env[1]/'responses').glob('*.json'))


def test_truncated_data_is_not_a_retry_candidate(tmp_path):
    env = environment(tmp_path, [wire.Response(body=b'd', headers={'Content-Length': '4'})])
    with opened(env) as payload:
        with pytest.raises(ValueError, match='Truncated'): fetch(env, payload)
    b = env[0]
    assert b.request_attempts == 1 and b.bytes == wire.collector.daily.INDEX_LIMIT
    assert b.observed_bytes == 1 and b.uncertain_bytes == wire.collector.daily.INDEX_LIMIT-1
    assert env[3] == [] and decisions(env) == []


def test_corrupt_retained_cache_refused_with_zero_additional_GETs(tmp_path):
    env = environment(tmp_path, [wire.Response()])
    with opened(env) as payload:
        fetch(env, payload)
        receipt = wire.core.response_receipt(env[1], URL, None, None)
        record = json.loads(receipt.read_text())
        Path(record['payload']['path']).write_bytes(b'corrupt')
        with pytest.raises(ValueError, match='identity changed'): fetch(env, payload)
    assert env[0].request_attempts == 1 and len(env[2].sessions) == 1 and env[3] == []


@pytest.mark.parametrize('header,wait', [(None, 2.0), ('0', 0.0), ('60', 60.0),
    ('Fri, 11 Dec 2026 19:00:12 GMT', 12.0)])
def test_fresh_retry_after_observed_and_honored(tmp_path, header, wait):
    headers = {} if header is None else {'Retry-After': header}
    env = environment(tmp_path, [wire.Response(status=503, headers=headers), wire.Response()])
    with opened(env) as payload: assert fetch(env, payload)[0] == b'data'
    assert env[3] == [wait]
    assert decisions(env)[0]['response_evidence']['retry_after_capture'] == 'new_response_observed'


@pytest.mark.parametrize('header', ['61', 'Fri, 11 Dec 2026 19:02:00 GMT'])
def test_long_retry_after_defers_without_early_GET(tmp_path, header):
    env = environment(tmp_path, [wire.Response(status=503, headers={'Retry-After': header})])
    with opened(env) as payload:
        with pytest.raises(adapter.Deferred503) as found: fetch(env, payload)
    assert found.value.retry_at_utc.startswith('2026-12-11T19:0')
    assert env[0].request_attempts == 1 and env[3] == []
    assert decisions(env)[0]['decision'] == 'defer'


@pytest.mark.parametrize('header', ['', '-1', '2.2', 'tomorrow', ' 2'])
def test_invalid_retry_after_stops_and_records_reason(tmp_path, header):
    env = environment(tmp_path, [wire.Response(status=503, headers={'Retry-After': header})])
    with opened(env) as payload:
        with pytest.raises(adapter.HTTP503): fetch(env, payload)
    assert env[0].request_attempts == 1 and env[3] == []
    assert decisions(env)[0]['reason'] == 'invalid_retry_after'


@pytest.mark.parametrize('settings', [dict(maximum_new_requests=1), dict(maximum_total_attempts=1),
    dict(source_body_bytes=wire.collector.daily.INDEX_LIMIT-1),
    dict(index_body_bytes=wire.collector.daily.INDEX_LIMIT-1)])
def test_original_window_total_and_body_caps_block_retry(tmp_path, settings):
    env = environment(tmp_path, [wire.Response(status=503)], **settings)
    with opened(env) as payload:
        with pytest.raises((adapter.HTTP503, ValueError, RuntimeError)): fetch(env, payload)
    assert env[0].request_attempts <= 1 and env[3] == []
    if env[0].request_attempts:
        assert decisions(env)[0]['reason'] in (
            'wire_attempt_window_exhausted', 'original_budget_preflight_blocked_retry')


def test_expiry_during_backoff_blocks_second_GET(tmp_path, monkeypatch):
    env = environment(tmp_path, [wire.Response(status=503)])
    b, _, factory, sleeps = env
    original_before = b.before_request
    expired = False
    def guarded(*args, **kwargs):
        if expired: raise ValueError('Fixture acquisition authority expired')
        return original_before(*args, **kwargs)
    def sleep(delay):
        nonlocal expired
        sleeps.append(delay); expired = True
    monkeypatch.setattr(b, 'before_request', guarded)
    with adapter.transport(wire.collector, wire.core, factory=factory,
                           sleep=sleep, now=lambda: NOW) as payload:
        with pytest.raises(ValueError, match='expired'): fetch(env, payload)
    assert b.request_attempts == len(factory.sessions) == 1 and sleeps == [2.0]
    assert decisions(env)[-1]['reason'] == 'single_503_retry_finished_unsuccessfully'


def test_native_ranged_and_nonpublic_requests_refused_before_http(tmp_path):
    env = environment(tmp_path, []); b, d, factory, sleeps = env
    with opened(env) as payload:
        for url, start, end in [(wire.URL, 0, 3), (URL, 0, 3),
                                ('https://example.com/file.idx', None, None)]:
            with pytest.raises(ValueError, match='full-index GETs'):
                payload(url, b, d, wire.EXPECTED, start=start, end=end)
    assert b.request_attempts == 0 and factory.sessions == [] and sleeps == []


def test_existing_one_failed_attempt_retains_only_one_lifetime_GET(tmp_path):
    env = environment(tmp_path, [wire.Response(status=503)])
    # A historical attempt has no freshly retained Retry-After evidence. The
    # separately approved runner handles this manual remaining attempt.
    with pytest.MonkeyPatch.context() as monkeypatch:
        call, fresh, _, _ = wire.adapter(monkeypatch, [wire.Response(status=503)])
        try:
            with pytest.raises(ValueError, match='HTTP status'):
                call(URL, env[0], env[1], wire.EXPECTED)
        finally:
            fresh.close()
    restored = wire.make_budget(tmp_path)
    env = (restored, env[1], wire.Factory([wire.Response()]), [])
    with opened(env) as payload:
        assert fetch(env, payload)[0] == b'data'
        assert payload.retries_started == 0
    assert restored.request_attempts == 2 and restored.new_requests == 1 and env[3] == []


def test_callbacks_restore_on_failure_and_nested_context_is_refused(tmp_path):
    env = environment(tmp_path, [])
    before = wire.collector.daily.fetch_exact, wire.collector.metadata.open_metadata
    with pytest.raises(RuntimeError, match='caller'):
        with opened(env):
            with pytest.raises(ValueError, match='Nested'):
                with opened(env): pass
            raise RuntimeError('caller')
    assert (wire.collector.daily.fetch_exact, wire.collector.metadata.open_metadata) == before
    assert not hasattr(wire.collector.daily, '_index_http503_active')


@pytest.mark.parametrize('value', [-1, float('inf'), float('nan'), 61, True])
def test_invalid_backoff_configuration_refused(tmp_path, value):
    env = environment(tmp_path, [])
    with pytest.raises(ValueError, match='Wait limits'):
        with opened(env, backoff_seconds=value): pass
    assert env[0].request_attempts == 0


@pytest.mark.parametrize('limit', ['source', 'index'])
def test_budget_reduction_after_settled_503_blocks_retry_preflight(tmp_path, monkeypatch, limit):
    env = environment(tmp_path, [wire.Response(status=503)])
    b = env[0]
    original_event = b.event
    def event(record):
        original_event(record)
        if record['event'] == 'request_error':
            if limit == 'source': b.maximum = wire.collector.daily.INDEX_LIMIT-1
            else: b.limits['index_body_bytes'] = wire.collector.daily.INDEX_LIMIT-1
    monkeypatch.setattr(b, 'event', event)
    with opened(env) as payload:
        with pytest.raises(adapter.HTTP503): fetch(env, payload)
    assert b.request_attempts == 1 and env[3] == []
    assert decisions(env)[0]['reason'] == 'original_budget_preflight_blocked_retry'


@pytest.mark.parametrize('field', ['url', 'range', 'status', 'missing_headers'])
def test_typed_conversion_requires_exact_new_request_headers_and_error(tmp_path, monkeypatch, field):
    env = environment(tmp_path, [wire.Response(status=503)])
    b = env[0]
    original_event = b.event
    def event(record):
        record = dict(record)
        if field == 'url' and record['event'] == 'request':
            record['url'] = URL.replace('f054', 'f060')
        if field == 'range' and record['event'] == 'request':
            record['byte_start'], record['byte_end'] = 0, 3
        if field == 'status' and record['event'] == 'response_headers':
            record['status'] = 500
        if field == 'missing_headers' and record['event'] == 'response_headers':
            return
        original_event(record)
    monkeypatch.setattr(b, 'event', event)
    with opened(env) as payload:
        with pytest.raises(ValueError, match='exact durable'): fetch(env, payload)
    assert b.request_attempts == len(env[2].sessions) == 1 and env[3] == []
    assert decisions(env) == []
    assert not any(row['event'] == 'http503_response_evidence' for row in wire.events(b))



def test_adapter_preserves_two_attempt_ceiling_even_if_fixture_limit_is_looser(tmp_path):
    env = environment(tmp_path, [wire.Response(status=503), wire.Response(status=503)],
                      maximum_attempts_per_request=3)
    with opened(env) as payload:
        with pytest.raises(adapter.HTTP503): fetch(env, payload)
        with pytest.raises(ValueError, match='lifetime'): fetch(env, payload)
    assert env[0].request_attempts == len(env[2].sessions) == 2 and env[3] == [2.0]
