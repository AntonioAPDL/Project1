"""Opt-in HTTP 503 continuation for the qualified exact GEFS transport.

No qualified collector file is changed. The existing status guard still rejects
503 before reading its body and settles its reservation. This adapter retains
the otherwise unrecorded Retry-After header, converts only that exact rejection
to a typed exception, and permits at most the remaining second lifetime GET.
Other statuses, source/header errors and cache corruption remain terminal.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import math
from pathlib import Path
import re
import time

import gefs_mean_control_transport as qualified


UTC = timezone.utc
STATUS_GUARD = 'Unexpected candidate HTTP status; response body left unread'
_DAY = r'(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)'
_MONTH = r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)'
_RFC850 = re.compile(
    rf'(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday), [0-9]{{2}}-{_MONTH}-([0-9]{{2}}) [0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}} GMT')
_HTTP_DATE = re.compile(
    rf'(?:{_DAY}, [0-9]{{2}} {_MONTH} [0-9]{{4}} [0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}} GMT'
    rf'|(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday), [0-9]{{2}}-{_MONTH}-[0-9]{{2}} [0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}} GMT'
    rf'|{_DAY} {_MONTH} [ 0-9][0-9] [0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}} [0-9]{{4}})')
POLICY = {
    'kind': 'gefs_mean_http503_continuation', 'schema_version': 1,
    'retry_statuses': [503], 'maximum_lifetime_attempts_per_exact_request': 2,
    'maximum_application_retries': 1, 'automatic_http_retries': 0,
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
    """A recorded, body-unread 503 rejected by the original exact status guard."""
    def __init__(self, evidence):
        super().__init__('Qualified exact GET returned HTTP 503; response body unread')
        self.evidence = evidence


class Deferred503(HTTP503):
    """A valid Retry-After requires a later separately controlled continuation."""
    def __init__(self, evidence, retry_at_utc):
        super().__init__(evidence)
        self.retry_at_utc = retry_at_utc


def _utc(now):
    require(isinstance(now, datetime) and now.tzinfo is not None,
            'Retry policy requires an aware UTC clock')
    return now.astimezone(UTC)


def _stamp(now):
    return _utc(now).isoformat().replace('+00:00', 'Z')


def _http_date(value, reference):
    require(isinstance(value, str) and _HTTP_DATE.fullmatch(value), 'Invalid HTTP-date')
    result = parsedate_to_datetime(value)
    # The obsolete asctime format has no written timezone; HTTP defines it UTC.
    result = result.replace(tzinfo=UTC) if result.tzinfo is None else result
    require(result.utcoffset() == timedelta(0), 'HTTP-date must specify GMT')
    short_year = _RFC850.fullmatch(value)
    if short_year:
        # email.utils uses a fixed 1969/2068 pivot. HTTP instead resolves a
        # two-digit year against the current century and moves a timestamp
        # more than 50 years ahead into the most recent corresponding past.
        reference = _utc(reference)
        result = result.replace(year=(reference.year//100)*100+int(short_year.group(1)))
        try:
            limit = reference.replace(year=reference.year+50)
        except ValueError:
            # A February 29 reference has no corresponding date 50 years on.
            limit = reference.replace(year=reference.year+50, day=28)
        if result > limit:
            result = result.replace(year=result.year-100)
    return result.astimezone(UTC)


def retry_after_delay(value, now, *, response_date=None, fallback_seconds=2.0):
    """Return (delay, interpretation), rejecting malformed Retry-After values.

    An HTTP-date is compared with both the local clock and a valid server Date;
    taking the larger delay avoids an early retry when the local clock is fast.
    An absent header is observed only for this newly captured response.
    """
    now = _utc(now)
    if value is None:
        return float(fallback_seconds), 'observed_absent_bounded_fallback'
    require(isinstance(value, str) and value == value.strip() and bool(value),
            'Invalid Retry-After header')
    if value.isascii() and value.isdigit():
        # Reject impractically large values without allocating giant integers.
        require(len(value) <= 12, 'Retry-After delay exceeds supported range')
        return float(int(value)), 'delta_seconds'
    try:
        target = _http_date(value, now)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError('Invalid Retry-After header') from error
    delay = max(0.0, (target-now).total_seconds())
    if response_date is not None:
        try:
            server = _http_date(response_date, now)
            delay = max(delay, (target-server).total_seconds())
        except (TypeError, ValueError, OverflowError):
            # An invalid Date cannot manufacture an earlier retry.
            pass
    return delay, 'http_date_conservative_clock_reference'


def _new_events(budget, offset):
    with Path(budget.ledger).open() as stream:
        stream.seek(offset)
        return [json.loads(line) for line in stream if line.strip()]


class _CaptureOwner:
    def __init__(self, owner, capture):
        self.owner, self.capture = owner, capture

    def __call__(self, request, timeout=30):
        response = self.owner(request, timeout=timeout)
        self.capture.clear()
        self.capture.update(url=request.full_url, status=response.status,
                            retry_after=response.headers.get('Retry-After'),
                            response_date=response.headers.get('Date'))
        return response

    def close(self):
        self.owner.close()


class _Payload:
    def __init__(self, original, core, *, backoff_seconds, maximum_inline_wait_seconds,
                 sleep, now):
        self.original, self.core, self.opener = original, core, original.opener
        self.backoff_seconds, self.maximum_inline_wait_seconds = backoff_seconds, maximum_inline_wait_seconds
        self.sleep, self.now = sleep, now
        self.retry_decisions = self.retries_started = self.retries_succeeded = 0

    def _decision(self, budget, url, start, end, *, decision, reason, **details):
        budget.event({'event': 'http503_retry_decision', 'url': url,
            'byte_start': start, 'byte_end': end, 'decision': decision, 'reason': reason,
            'lifetime_exact_attempts': budget.attempts[budget.key(url, start, end)],
            'lifetime_request_attempts': budget.request_attempts,
            'window_new_requests': budget.new_requests, 'observed_bytes': budget.observed_bytes,
            'uncertain_bytes': budget.uncertain_bytes, 'cumulative_body_charge': budget.bytes,
            **details})

    def __call__(self, url, budget, directory, inventory, *, start=None, end=None):
        key = budget.key(url, start, end)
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
                self._decision(budget, url, start, end, decision='stop', reason=reason)
                raise
            instant = _utc(self.now())
            try:
                delay, interpretation = retry_after_delay(error.evidence['retry_after'], instant,
                    response_date=error.evidence['response_date'], fallback_seconds=self.backoff_seconds)
            except ValueError:
                self._decision(budget, url, start, end, decision='stop', reason='invalid_retry_after',
                               response_evidence=error.evidence)
                raise error
            try:
                retry_at = _stamp(instant+timedelta(seconds=delay))
            except (OverflowError, ValueError):
                self._decision(budget, url, start, end, decision='stop',
                    reason='retry_after_outside_representable_calendar_no_retry',
                    retry_after_interpretation=interpretation, wait_seconds=delay,
                    response_evidence=error.evidence)
                raise error
            if delay > self.maximum_inline_wait_seconds:
                self._decision(budget, url, start, end, decision='defer', reason='retry_after_exceeds_inline_wait',
                    retry_after_interpretation=interpretation, retry_at_utc=retry_at,
                    wait_seconds=delay, response_evidence=error.evidence)
                raise Deferred503(error.evidence, retry_at) from error
            try:
                budget.before_request(url, start, end)
                allowance = end-start+1 if start is not None else 128*1024
                require(budget.bytes+allowance <= budget.maximum, 'Insufficient remaining body allowance for 503 retry')
                if start is None:
                    require(budget.index_bytes+allowance <= budget.limits['index_body_bytes'],
                            'Insufficient remaining index allowance for 503 retry')
            except Exception:
                self._decision(budget, url, start, end, decision='stop', reason='original_budget_preflight_blocked_retry')
                raise error
            self._decision(budget, url, start, end, decision='retry_once', reason='settled_typed503_with_remaining_lifetime_allowance',
                retry_after_interpretation=interpretation, retry_at_utc=retry_at, wait_seconds=delay,
                response_evidence=error.evidence)
            self.retry_decisions += 1
            self.sleep(delay)
            self.retries_started += 1
            try:
                result = self.original(url, budget, directory, inventory, start=start, end=end)
            except Exception as retry_error:
                self._decision(budget, url, start, end, decision='stop', reason='single_503_retry_finished_unsuccessfully',
                               error_type=type(retry_error).__name__)
                raise
            self.retries_succeeded += 1
            return result


@contextmanager
def transport(module, core, tasks, inventories, *, backoff_seconds=2.0,
              maximum_inline_wait_seconds=60.0, sleep=time.sleep,
              now=lambda: datetime.now(UTC)):
    """Yield the exact-task payload with a strictly typed, bounded 503 policy."""
    for value in (backoff_seconds, maximum_inline_wait_seconds):
        require(isinstance(value, (int, float)) and not isinstance(value, bool)
                and math.isfinite(value) and 0 <= value <= 60, 'Wait limits must be finite and at most 60 seconds')
    require(callable(sleep) and callable(now), 'Explicit sleep and clock callables are required')
    require(not getattr(module.daily, '_mean_http503_active', False), 'Nested HTTP503 adapter is forbidden')
    module.daily._mean_http503_active = True
    try:
        with qualified.transport(module, core, tasks, inventories) as original:
            original.sleep = sleep
            original.backoff_seconds = float(backoff_seconds)
            original_fetch = module.daily.fetch_exact
            factory = original.opener.factory
            capture = {}
            original.opener.factory = lambda: _CaptureOwner(factory(), capture)

            def typed_fetch(url, budget, *, start=None, end=None, opener=None):
                capture.clear()
                offset = Path(budget.ledger).stat().st_size if Path(budget.ledger).exists() else 0
                try:
                    return original_fetch(url, budget, start=start, end=end, opener=opener)
                except ValueError as error:
                    if str(error) != STATUS_GUARD or capture.get('status') != 503 or capture.get('url') != url:
                        raise
                    request_id = hashlib.sha256(f'{url}:{start}:{end}'.encode()).hexdigest()[:24]
                    records = _new_events(budget, offset)
                    matching = [row for row in records if row.get('request_id') == request_id]
                    require(sum(row['event'] == 'request' for row in matching) == 1
                            and sum(row['event'] == 'response_headers' and row.get('status') == 503 for row in matching) == 1
                            and sum(row['event'] == 'request_error' and row.get('error_type') == 'ValueError'
                                    and row.get('error') == STATUS_GUARD for row in matching) == 1
                            and not any(row['event'] in ('body_charge', 'uncertain_body_bound_charge', 'request_complete') for row in matching)
                            and not budget.pending and not budget.reservations,
                            '503 conversion requires durable body-unread settled status-guard evidence')
                    evidence = {'request_id': request_id, 'url': url, 'status': 503,
                        'retry_after': capture['retry_after'], 'response_date': capture['response_date'],
                        'retry_after_capture': 'new_response_observed', 'body_read': False,
                        'qualified_status_guard_rejected': True, 'accounting_settled': True}
                    budget.event({'event': 'http503_response_evidence', **evidence})
                    raise HTTP503(evidence) from error

            module.daily.fetch_exact = typed_fetch
            try:
                yield _Payload(original, core, backoff_seconds=float(backoff_seconds),
                    maximum_inline_wait_seconds=float(maximum_inline_wait_seconds), sleep=sleep, now=now)
            finally:
                module.daily.fetch_exact = original_fetch
                original.opener.factory = factory
    finally:
        del module.daily._mean_http503_active
