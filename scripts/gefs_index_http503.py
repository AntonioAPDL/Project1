"""Opt-in, body-unread HTTP 503 retry for the frozen full-index transport.

The qualified collector, its source validation and durable Budget are unchanged.
This context captures fresh Retry-After evidence around the original status
rejection, then permits only the remaining second lifetime GET. Communication
retries continue through the existing RecoveryPayload, sharing that same cap.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import time

import gefs_mean_http503 as retry_policy


UTC = timezone.utc
STATUS_GUARD = 'Unexpected HTTP status; response body left unread'
POLICY = {
    'kind': 'gefs_full_index_http503_continuation', 'schema_version': 1,
    'retry_statuses': [503], 'full_index_GET_only': True,
    'maximum_lifetime_attempts_per_exact_request': 2,
    'maximum_application_retries_per_call_across_communication_and_503': 1,
    'automatic_http_retries': 0,
    'missing_retry_after_backoff_seconds': 2.0,
    'maximum_inline_wait_seconds': 60.0,
    'invalid_retry_after': 'stop', 'long_retry_after': 'defer_without_retry',
    'prior_unretained_retry_after': 'unknown_not_claimed_absent',
    'http429': 'unchanged_service_stop', 'qualified_sources_changed': False,
    'new_allowance': False, 'source_adopted': False, 'fitting_authorized': False,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


class HTTP503(RuntimeError):
    """A newly recorded, settled, body-unread original status rejection."""
    def __init__(self, evidence):
        super().__init__('Qualified full-index GET returned HTTP 503; response body unread')
        self.evidence = evidence


class Deferred503(HTTP503):
    """A valid Retry-After requires a separately controlled later continuation."""
    def __init__(self, evidence, retry_at_utc):
        super().__init__(evidence)
        self.retry_at_utc = retry_at_utc


def _scope(core, url, start, end):
    require(isinstance(url, str) and core.PUBLIC_GET.fullmatch(url)
            and url.endswith('.idx') and start is None and end is None,
            'HTTP503 index adapter permits only original full-index GETs')


def _new_events(budget, offset):
    with Path(budget.ledger).open('rb') as stream:
        stream.seek(offset)
        return [json.loads(line) for line in stream if line.strip()]


class _CaptureOwner:
    def __init__(self, owner, capture, core):
        self.owner, self.capture, self.core = owner, capture, core

    def __call__(self, request, timeout=30):
        _scope(self.core, request.full_url, None, None)
        require(request.get_method() == 'GET'
                and not any(key.lower() == 'range' for key, _ in request.header_items()),
                'HTTP503 index transport permits only un-ranged GETs')
        self.capture.clear()
        response = self.owner(request, timeout=timeout)
        self.capture.update(url=request.full_url, status=response.status,
            retry_after=response.headers.get('Retry-After'),
            response_date=response.headers.get('Date'))
        return response

    def close(self):
        self.owner.close()


class _Payload:
    def __init__(self, original, core, *, backoff_seconds,
                 maximum_inline_wait_seconds, sleep, now):
        self.original, self.core, self.opener = original, core, original.opener
        self.backoff_seconds = backoff_seconds
        self.maximum_inline_wait_seconds = maximum_inline_wait_seconds
        self.sleep, self.now = sleep, now
        self.retry_decisions = self.retries_started = self.retries_succeeded = 0

    def _decision(self, budget, url, *, decision, reason, **details):
        budget.event({'event': 'http503_retry_decision', 'url': url,
            'byte_start': None, 'byte_end': None, 'decision': decision, 'reason': reason,
            'lifetime_exact_attempts': budget.attempts[budget.key(url, None, None)],
            'lifetime_request_attempts': budget.request_attempts,
            'window_new_requests': budget.new_requests,
            'observed_bytes': budget.observed_bytes, 'uncertain_bytes': budget.uncertain_bytes,
            'cumulative_body_charge': budget.bytes, **details})

    def __call__(self, url, budget, directory, inventory, *, start=None, end=None):
        _scope(self.core, url, start, end)
        key = budget.key(url, start, end)
        # Valid existing caches remain readable after two attempts, but this
        # adapter cannot grant a third lifetime GET even with a looser fixture.
        if not self.core.response_receipt(directory, url, start, end).exists():
            require(budget.attempts[key] < min(2, budget.limits['maximum_attempts_per_request']),
                    'Exact-request lifetime attempt cap reached')
        before_attempts = budget.attempts[key]
        before_requests, before_opens = budget.request_attempts, self.opener.requests_opened
        try:
            return self.original(url, budget, directory, inventory, start=start, end=end)
        except HTTP503 as error:
            reason = None
            if (budget.attempts[key]-before_attempts != 1
                    or budget.request_attempts-before_requests != 1
                    or self.opener.requests_opened-before_opens != 1):
                reason = 'exactly_one_new_durable_GET_not_established'
            elif budget.pending or budget.reservations:
                reason = 'request_accounting_not_settled'
            elif budget.attempts[key] >= min(2, budget.limits['maximum_attempts_per_request']):
                reason = 'exact_request_lifetime_cap_exhausted'
            elif (Path(budget.ledger).parent/'service_stop.json').exists():
                reason = 'service_stop_in_force'
            elif self.core.response_receipt(directory, url, start, end).exists():
                reason = 'response_cache_already_published'
            elif (budget.maximum_new_requests is not None
                    and budget.new_requests >= budget.maximum_new_requests):
                reason = 'wire_attempt_window_exhausted'
            if reason is not None:
                self._decision(budget, url, decision='stop', reason=reason)
                raise
            instant = retry_policy._utc(self.now())
            try:
                delay, interpretation = retry_policy.retry_after_delay(
                    error.evidence['retry_after'], instant,
                    response_date=error.evidence['response_date'],
                    fallback_seconds=self.backoff_seconds)
            except ValueError:
                self._decision(budget, url, decision='stop', reason='invalid_retry_after',
                               response_evidence=error.evidence)
                raise error
            try:
                retry_at = retry_policy._stamp(instant+timedelta(seconds=delay))
            except (OverflowError, ValueError):
                self._decision(budget, url, decision='stop',
                    reason='retry_after_outside_representable_calendar_no_retry',
                    retry_after_interpretation=interpretation, wait_seconds=delay,
                    response_evidence=error.evidence)
                raise error
            if delay > self.maximum_inline_wait_seconds:
                self._decision(budget, url, decision='defer',
                    reason='retry_after_exceeds_inline_wait',
                    retry_after_interpretation=interpretation, retry_at_utc=retry_at,
                    wait_seconds=delay, response_evidence=error.evidence)
                raise Deferred503(error.evidence, retry_at) from error
            try:
                # The unchanged payload checks again after sleeping; expiration,
                # storage or budget changes during backoff cannot admit a GET.
                budget.before_request(url, start, end)
                require(budget.bytes+128*1024 <= budget.maximum,
                        'Insufficient remaining body allowance for 503 retry')
                require(budget.index_bytes+128*1024 <= budget.limits['index_body_bytes'],
                        'Insufficient remaining index allowance for 503 retry')
            except Exception:
                self._decision(budget, url, decision='stop',
                               reason='original_budget_preflight_blocked_retry')
                raise error
            self._decision(budget, url, decision='retry_once',
                reason='settled_typed503_with_remaining_lifetime_allowance',
                retry_after_interpretation=interpretation, retry_at_utc=retry_at,
                wait_seconds=delay, response_evidence=error.evidence)
            self.retry_decisions += 1
            self.sleep(delay)
            self.retries_started += 1
            try:
                result = self.original(url, budget, directory, inventory, start=start, end=end)
            except Exception as retry_error:
                self._decision(budget, url, decision='stop',
                    reason='single_503_retry_finished_unsuccessfully',
                    error_type=type(retry_error).__name__)
                raise
            self.retries_succeeded += 1
            return result


@contextmanager
def transport(module, core, *, factory=None, backoff_seconds=2.0,
              maximum_inline_wait_seconds=60.0, sleep=time.sleep,
              now=lambda: datetime.now(UTC)):
    """Yield a fresh-session, full-index-only payload; restore callbacks on exit.

    ``module`` and ``core`` must be the already-loaded frozen collector and
    RecoveryPayload modules. The optional opener factory supports offline fault
    injection; production uses that collector's unchanged PooledOpener.
    """
    for value in (backoff_seconds, maximum_inline_wait_seconds):
        require(isinstance(value, (int, float)) and not isinstance(value, bool)
                and math.isfinite(value) and 0 <= value <= 60,
                'Wait limits must be finite and at most 60 seconds')
    require(callable(sleep) and callable(now), 'Explicit sleep and clock callables are required')
    require(not getattr(module.daily, '_index_http503_active', False),
            'Nested HTTP503 index adapter is forbidden')
    require(not getattr(module.daily, '_mean_http503_active', False),
            'Mean/control HTTP503 adapter cannot be nested in the index adapter')
    module.daily._index_http503_active = True
    original_fetch, original_opener = module.daily.fetch_exact, module.metadata.open_metadata
    factory = module.pooled.PooledOpener if factory is None else factory
    capture = {}
    fresh = core.FreshOpener(factory=lambda: _CaptureOwner(factory(), capture, core))
    original = core.RecoveryPayload(original=module.payload, opener=fresh,
        retry_enabled=True, backoff_seconds=float(backoff_seconds), sleep=sleep)

    def typed_fetch(url, budget, *, start=None, end=None, opener=None):
        _scope(core, url, start, end)
        require(opener is None or opener is fresh,
                'HTTP503 index reader cannot bypass its qualified opener')
        capture.clear()
        offset = Path(budget.ledger).stat().st_size if Path(budget.ledger).exists() else 0
        try:
            return original_fetch(url, budget, start=start, end=end, opener=opener)
        except ValueError as error:
            if (str(error) != STATUS_GUARD or capture.get('status') != 503
                    or capture.get('url') != url):
                raise
            request_id = hashlib.sha256(f'{url}:{start}:{end}'.encode()).hexdigest()[:24]
            records = _new_events(budget, offset)
            matching = [row for row in records if row.get('request_id') == request_id]
            require(len(records) == 3 and matching == records
                    and [row['event'] for row in matching]
                        == ['request', 'response_headers', 'request_error']
                    and matching[0].get('url') == url
                    and matching[0].get('byte_start') is None
                    and matching[0].get('byte_end') is None
                    and matching[0].get('reserved_bytes') == module.daily.INDEX_LIMIT
                    and matching[1].get('status') == 503
                    and matching[2].get('error_type') == 'ValueError'
                    and matching[2].get('error') == STATUS_GUARD
                    and not budget.pending and not budget.reservations,
                    '503 conversion requires exact durable body-unread settled status-guard evidence')
            evidence = {'request_id': request_id, 'url': url, 'byte_start': None,
                'byte_end': None, 'status': 503, 'retry_after': capture['retry_after'],
                'response_date': capture['response_date'],
                'retry_after_capture': 'new_response_observed', 'body_read': False,
                'qualified_status_guard_rejected': True, 'accounting_settled': True}
            budget.event({'event': 'http503_response_evidence', **evidence})
            raise HTTP503(evidence) from error

    try:
        module.daily.fetch_exact = typed_fetch
        module.metadata.open_metadata = fresh
        yield _Payload(original, core, backoff_seconds=float(backoff_seconds),
            maximum_inline_wait_seconds=float(maximum_inline_wait_seconds), sleep=sleep, now=now)
    finally:
        module.daily.fetch_exact = original_fetch
        module.metadata.open_metadata = original_opener
        try:
            fresh.close()
        finally:
            del module.daily._index_http503_active
