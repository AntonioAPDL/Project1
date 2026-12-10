"""Fault injection through the unchanged exact transport and durable Budget."""
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_mean_http503 as adapter
from test_gefs_mean_control_transport import (
    environment, INDEX, Response, get_index, get_native, original, core,
)

NOW = datetime(2026, 12, 9, 23, 0, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Offline test attempted network'))


def events(env):
    return [json.loads(line) for line in env['budget'].ledger.read_text().splitlines()]


def opened(env, sleeps):
    return adapter.transport(original, core, [env['task']], env['objects'],
                             sleep=sleeps.append, now=lambda: NOW)


def queue_index(env):
    env['queue'].append(Response(env['task']['url']+'.idx', INDEX))


def test_503_then_206_one_retry_original_guards_and_settlement(environment):
    env = environment; sleeps = []; queue_index(env)
    bad = Response(env['task']['url'], b'failure', native=True, status=503,
                   headers={'Retry-After': '3'})
    good = Response(env['task']['url'], b'S'*10, native=True)
    env['queue'].extend([bad, good])
    old = original.daily.fetch_exact, original.metadata.open_metadata
    with opened(env, sleeps) as payload:
        get_index(env, payload)
        assert get_native(env, payload)[0] == b'S'*10
        assert payload.retry_decisions == payload.retries_started == payload.retries_succeeded == 1
        assert get_native(env, payload)[0] == b'S'*10  # cache, no request
    assert (original.daily.fetch_exact, original.metadata.open_metadata) == old
    assert not hasattr(original.daily, '_mean_http503_active')
    b = env['budget']
    assert b.attempts[b.key(env['task']['url'], 0, 9)] == 2
    assert b.request_attempts == b.new_requests == len(env['calls']) == 3
    assert b.bytes == b.observed_bytes == len(INDEX)+10 and b.uncertain_bytes == 0
    assert not b.pending and not b.reservations
    assert bad.raw.reads == 0 and bad.closed and good.closed
    assert sleeps == [3.0]
    proof = [x for x in events(env) if x['event'] == 'http503_response_evidence']
    assert len(proof) == 1 and proof[0]['retry_after'] == '3' and proof[0]['body_read'] is False
    decision = [x for x in events(env) if x['event'] == 'http503_retry_decision']
    assert decision[0]['decision'] == 'retry_once' and decision[0]['lifetime_exact_attempts'] == 1
    for session in env['sessions']:
        retry = session.adapters[0][1].max_retries
        assert retry.total == retry.connect == retry.read == retry.redirect == retry.status == 0
        assert session.closed


def test_second_503_stops_and_never_third_attempt(environment):
    env = environment; sleeps = []; queue_index(env)
    env['queue'].extend([Response(env['task']['url'], b'error', status=503, native=True),
                         Response(env['task']['url'], b'error', status=503, native=True)])
    with opened(env, sleeps) as payload:
        get_index(env, payload)
        with pytest.raises(adapter.HTTP503):
            get_native(env, payload)
    assert len(env['calls']) == 3 and sleeps == [2.0]
    assert not env['budget'].pending and not env['budget'].reservations
    assert [x for x in events(env) if x['event'] == 'http503_retry_decision'][-1]['reason'] == 'single_503_retry_finished_unsuccessfully'


def test_lifetime_and_probe_window_survive_restore(environment):
    env = environment; sleeps = []; queue_index(env)
    env['queue'].append(Response(env['task']['url'], b'error', status=503, native=True))
    with opened(env, sleeps) as payload:
        get_index(env, payload)
        env['budget'].maximum_new_requests = 2
        with pytest.raises(adapter.HTTP503):
            get_native(env, payload)
    assert len(env['calls']) == 2 and sleeps == []
    assert [x for x in events(env) if x['event'] == 'http503_retry_decision'][-1]['reason'] == 'wire_attempt_window_exhausted'
    env['budget'] = original.Budget(env['root'], env['limits'], original.Storage(env['root'], env['limits']), 'native')
    env['queue'].append(Response(env['task']['url'], b'error', status=503, native=True))
    with opened(env, sleeps) as payload:
        with pytest.raises(adapter.HTTP503):
            get_native(env, payload)
        with pytest.raises(ValueError, match='lifetime attempt cap'):
            get_native(env, payload)
    assert len(env['calls']) == 3 and env['budget'].new_requests == 1 and sleeps == []
    assert [x for x in events(env) if x['event'] == 'http503_retry_decision'][-1]['reason'] == 'exact_request_lifetime_cap_exhausted'


def test_partial_read_then_503_has_two_total_attempts_and_uncertain_charge(environment):
    env = environment; sleeps = []; queue_index(env)
    env['queue'].extend([Response(env['task']['url'], b'S'*10, native=True, fail_after=3),
                         Response(env['task']['url'], b'error', native=True, status=503)])
    with opened(env, sleeps) as payload:
        get_index(env, payload)
        with pytest.raises(adapter.HTTP503):
            get_native(env, payload)
    assert len(env['calls']) == 3 and sleeps == [2.0]
    b = env['budget']
    assert b.observed_bytes == len(INDEX)+3 and b.uncertain_bytes == 7
    assert b.bytes == len(INDEX)+10 and not b.pending and not b.reservations
    assert [x for x in events(env) if x['event'] == 'http503_retry_decision'][-1]['reason'] == 'exactly_one_new_durable_GET_not_established'


@pytest.mark.parametrize('status', [302, 400, 403, 404, 429, 500, 502, 504])
def test_other_status_terminal_and_429_service_stop(environment, status):
    env = environment; sleeps = []
    response = Response(env['task']['url']+'.idx', INDEX, status=status)
    env['queue'].append(response)
    with opened(env, sleeps) as payload:
        with pytest.raises(ValueError, match='HTTP status'):
            get_index(env, payload)
    assert len(env['calls']) == 1 and response.raw.reads == 0 and sleeps == []
    assert not any(x['event'] == 'http503_response_evidence' for x in events(env))
    assert (env['root']/'service_stop.json').exists() == (status == 429)


@pytest.mark.parametrize('headers', [{'ETag': '"changed"'}, {'Content-Length': '999999'},
    {'Content-Encoding': 'gzip'}, {'Content-Range': 'bytes 0-9/31'}])
def test_bad_headers_are_not_503_retry_candidates(environment, headers):
    env = environment; sleeps = []; queue_index(env)
    env['queue'].append(Response(env['task']['url'], b'S'*10, native=True, headers=headers))
    with opened(env, sleeps) as payload:
        get_index(env, payload)
        with pytest.raises(ValueError):
            get_native(env, payload)
    assert len(env['calls']) == 2 and sleeps == []
    assert not any(x['event'] == 'http503_retry_decision' for x in events(env))


def test_corrupt_cache_refused_without_wire(environment):
    env = environment; sleeps = []; queue_index(env)
    with opened(env, sleeps) as payload:
        get_index(env, payload)
        cached = core.response_receipt(env['root'], env['task']['url']+'.idx', None, None)
        retained = json.loads(cached.read_text())
        Path(retained['payload']['path']).write_bytes(INDEX+b'corrupt')
        with pytest.raises(ValueError, match='identity changed'):
            get_native(env, payload)
    assert len(env['calls']) == 1 and sleeps == []


@pytest.mark.parametrize('header,expected', [(None, 2.0), ('0', 0.0), ('5', 5.0),
    ('Wed, 09 Dec 2026 23:00:12 GMT', 12.0), ('Wed, 09 Dec 2026 22:59:00 GMT', 0.0),
    ('Wednesday, 09-Dec-26 23:00:12 GMT', 12.0), ('Wed Dec  9 23:00:12 2026', 12.0)])
def test_retry_after_valid_seconds_and_http_dates(header, expected):
    delay, _ = adapter.retry_after_delay(header, NOW)
    assert delay == expected


def test_retry_after_server_date_prevents_fast_local_clock_early_retry():
    delay, _ = adapter.retry_after_delay('Wed, 09 Dec 2026 22:59:45 GMT', NOW,
        response_date='Wed, 09 Dec 2026 22:59:30 GMT')
    assert delay == 15.0


@pytest.mark.parametrize('header,target', [
    ('Thursday, 06-Nov-70 08:49:37 GMT', datetime(2070, 11, 6, 8, 49, 37, tzinfo=timezone.utc)),
    ('Wednesday, 09-Dec-76 23:00:00 GMT', datetime(2076, 12, 9, 23, 0, 0, tzinfo=timezone.utc)),
    ('Thursday, 10-Dec-76 23:00:00 GMT', datetime(1976, 12, 10, 23, 0, 0, tzinfo=timezone.utc)),
    ('Saturday, 06-Nov-77 08:49:37 GMT', datetime(1977, 11, 6, 8, 49, 37, tzinfo=timezone.utc)),
])
def test_rfc850_uses_rolling_fifty_year_http_rule_instead_of_email_pivot(header, target):
    delay, interpretation = adapter.retry_after_delay(header, NOW)
    assert delay == max(0.0, (target-NOW).total_seconds())
    assert interpretation == 'http_date_conservative_clock_reference'


@pytest.mark.parametrize('header', ['', ' 2', '-1', '2.5', 'tomorrow', 'Wed, 09 Dec 2026 23:00:12', '9'*30])
def test_retry_after_invalid_values_refused(header):
    with pytest.raises(ValueError):
        adapter.retry_after_delay(header, NOW)


@pytest.mark.parametrize('header,retry_at', [('61', '2026-12-09T23:01:01Z'),
    ('Wed, 09 Dec 2026 23:02:00 GMT', '2026-12-09T23:02:00Z'),
    ('Thursday, 06-Nov-70 08:49:37 GMT', '2070-11-06T08:49:37Z')])
def test_long_retry_after_defers_cleanly_without_early_retry(environment, header, retry_at):
    env = environment; sleeps = []; queue_index(env)
    env['queue'].append(Response(env['task']['url'], b'error', native=True, status=503,
                                 headers={'Retry-After': header}))
    with opened(env, sleeps) as payload:
        get_index(env, payload)
        with pytest.raises(adapter.Deferred503) as found:
            get_native(env, payload)
    assert found.value.retry_at_utc == retry_at
    assert len(env['calls']) == 2 and sleeps == []
    assert not env['budget'].pending and not env['budget'].reservations
    decision = [x for x in events(env) if x['event'] == 'http503_retry_decision'][-1]
    assert decision['decision'] == 'defer' and decision['retry_at_utc'] == retry_at


def test_invalid_retry_after_stops_with_durable_explanation(environment):
    env = environment; sleeps = []; queue_index(env)
    env['queue'].append(Response(env['task']['url'], b'error', native=True, status=503,
                                 headers={'Retry-After': 'not-valid'}))
    with opened(env, sleeps) as payload:
        get_index(env, payload)
        with pytest.raises(adapter.HTTP503):
            get_native(env, payload)
    assert len(env['calls']) == 2 and sleeps == []
    assert [x for x in events(env) if x['event'] == 'http503_retry_decision'][-1]['reason'] == 'invalid_retry_after'


def test_valid_very_long_delta_never_overflows_into_unrecorded_or_early_retry(environment):
    env = environment; sleeps = []; queue_index(env)
    env['queue'].append(Response(env['task']['url'], b'error', native=True, status=503,
                                 headers={'Retry-After': '999999999999'}))
    with opened(env, sleeps) as payload:
        get_index(env, payload)
        with pytest.raises(adapter.HTTP503):
            get_native(env, payload)
    assert len(env['calls']) == 2 and sleeps == []
    assert [x for x in events(env) if x['event'] == 'http503_retry_decision'][-1]['reason'] == 'retry_after_outside_representable_calendar_no_retry'


def test_callbacks_restored_on_user_failure_and_nested_adapter_refused(environment):
    env = environment; sleeps = []
    before = original.daily.fetch_exact, original.metadata.open_metadata
    with pytest.raises(RuntimeError, match='caller'):
        with opened(env, sleeps):
            with pytest.raises(ValueError, match='Nested'):
                with opened(env, sleeps):
                    pass
            raise RuntimeError('caller')
    assert (original.daily.fetch_exact, original.metadata.open_metadata) == before
    assert not hasattr(original.daily, '_mean_http503_active')
