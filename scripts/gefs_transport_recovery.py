#!/usr/bin/env python3
"""Fresh public GET sessions and one explicitly accounted transient retry.

This adapter has no execution command or automatic network work. A runner binds
FreshOpener to the unchanged collector's metadata opener, and RecoveryPayload to
its payload function. The original collector retains all request validation,
source identities, exact byte ranges, durable attempts and body charging.
"""
from __future__ import annotations

import hashlib
from http.client import IncompleteRead, RemoteDisconnected
import json
import math
from pathlib import Path
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request

import requests
import urllib3.exceptions as u3


PUBLIC_GET = re.compile(r'https://noaa-gefs-pds\.s3\.amazonaws\.com/gefs\.[0-9]{8}/00/atmos/pgrb2ap5/ge[cp][0-9]{2}\.t00z\.pgrb2a\.0p50\.f[0-9]{3}(?:\.idx)?')


def require(condition, message):
    if not condition:
        raise ValueError(message)


class _FreshResponse:
    def __init__(self, response, parent, owner):
        self._response, self._parent, self._owner = response, parent, owner
        self._closed = False

    def __getattr__(self, name):
        return getattr(self._response, name)

    def __enter__(self):
        try:
            self._response.__enter__()
        except BaseException as error:
            try:
                self._response.__exit__(type(error), error, error.__traceback__)
            finally:
                self._close_owner()
            raise
        return self

    def _close_owner(self):
        if self._closed:
            return
        self._closed = True
        try:
            self._owner.close()
        finally:
            self._parent._active.discard(self)
            self._parent.responses_closed += 1

    def __exit__(self, *args):
        try:
            self._response.__exit__(*args)
        finally:
            self._close_owner()
        return False


class FreshOpener:
    """Create and close one existing qualified public opener per exact GET.

The injected factory is normally the frozen PooledOpener class. Its requests
and urllib3 retry settings, no-redirect policy and credential exclusion remain
unchanged. No connection pool survives the response context.
"""
    def __init__(self, factory):
        require(callable(factory), 'A qualified opener factory is required')
        self.factory = factory
        self.requests_opened = self.open_failures = self.responses_closed = 0
        self._active = set()

    def __call__(self, request, timeout=30):
        require(isinstance(request, Request) and request.get_method() == 'GET'
                and PUBLIC_GET.fullmatch(request.full_url), 'Fresh transport accepts only declared public GEFS GETs')
        require(not self._active, 'Only one public GET response may be active')
        owner = self.factory()
        try:
            self.requests_opened += 1
            response = owner(request, timeout=timeout)
        except BaseException:
            self.open_failures += 1
            owner.close()
            raise
        wrapped = _FreshResponse(response, self, owner)
        self._active.add(wrapped)
        return wrapped

    def close(self):
        """Close abandoned response contexts during runner finalization."""
        for response in list(self._active):
            try:
                response._response.__exit__(None, None, None)
            finally:
                response._close_owner()


def exception_chain(error):
    pending, seen = [error], set()
    while pending:
        current = pending.pop()
        if not isinstance(current, BaseException) or id(current) in seen:
            continue
        seen.add(id(current))
        yield current
        pending.extend((current.__cause__, current.__context__, getattr(current, 'reason', None)))
        pending.extend(a for a in current.args if isinstance(a, BaseException))


def transient_communication_error(error):
    """Typed communication failures only; never source/header/status validation."""
    chain = list(exception_chain(error))
    excluded = (ssl.SSLError, requests.exceptions.SSLError, u3.SSLError,
                requests.exceptions.HTTPError, HTTPError, ValueError,
                requests.exceptions.ProxyError, requests.exceptions.RetryError)
    if any(isinstance(e, excluded) or not isinstance(e, Exception) for e in chain):
        return False
    allowed = (RemoteDisconnected, IncompleteRead, ConnectionResetError,
               ConnectionAbortedError, BrokenPipeError, TimeoutError,
               requests.exceptions.ConnectionError, requests.exceptions.Timeout,
               requests.exceptions.ChunkedEncodingError,
               u3.ProtocolError, u3.ReadTimeoutError, u3.ConnectTimeoutError,
               u3.NewConnectionError)
    return any(isinstance(e, allowed) for e in chain)


def response_receipt(directory, url, start, end):
    # Match the original cached_response key exactly; the durable Budget uses
    # its own canonical key and must not be substituted here.
    key = hashlib.sha256(json.dumps([url, start, end]).encode()).hexdigest()
    return Path(directory)/'responses'/(key+'.json')


class RecoveryPayload:
    """Call the unchanged payload again only after one settled transient GET.

There is at most one retry in this call, and at most two lifetime attempts for
the exact URL/range according to the original durable Budget. Cache hits use
no new request and never obtain a new allowance. Retry decisions are appended
to that same ledger; it remains the source of attempt and charge metrics.
    """
    def __init__(self, original_payload=None, opener=None, *, original=None,
                 retry_enabled=False, backoff_seconds=2.0, sleep=time.sleep):
        require((original_payload is None) != (original is None), 'Supply exactly one original payload callable')
        self.original = original_payload if original_payload is not None else original
        require(callable(self.original), 'Original payload must be callable')
        require(isinstance(opener, FreshOpener), 'Recovery requires the same FreshOpener bound to the collector')
        require(type(retry_enabled) is bool, 'Retry policy must be explicitly boolean')
        require(isinstance(backoff_seconds, (int, float)) and not isinstance(backoff_seconds, bool)
                and math.isfinite(backoff_seconds) and 0 <= backoff_seconds <= 60, 'Backoff must be finite and at most60seconds')
        require(callable(sleep), 'A bounded backoff function is required')
        self.opener, self.retry_enabled = opener, retry_enabled
        self.backoff_seconds, self.sleep = float(backoff_seconds), sleep
        self.retry_decisions = self.retries_started = self.retries_succeeded = 0

    def _decision(self, budget, url, start, end, error, *, retry, reason):
        budget.event({'event': 'transport_recovery_decision', 'url': url,
            'byte_start': start, 'byte_end': end, 'error_type': type(error).__name__,
            'decision': 'retry_once' if retry else 'stop', 'reason': reason,
            'retry_enabled': self.retry_enabled, 'backoff_seconds': self.backoff_seconds if retry else 0,
            'lifetime_exact_attempts': budget.attempts[budget.key(url, start, end)],
            'lifetime_request_attempts': budget.request_attempts,
            'window_new_requests': budget.new_requests,
            'observed_bytes': budget.observed_bytes, 'uncertain_bytes': budget.uncertain_bytes,
            'cumulative_body_charge': budget.bytes})
        if retry:
            self.retry_decisions += 1

    def __call__(self, url, budget, directory, inventory, *, start=None, end=None):
        key = budget.key(url, start, end)
        before_attempts = budget.attempts[key]
        before_requests, before_opens = budget.request_attempts, self.opener.requests_opened
        try:
            return self.original(url, budget, directory, inventory, start=start, end=end)
        except Exception as error:
            reason = None
            if not self.retry_enabled:
                reason = 'retry_policy_disabled'
            elif not transient_communication_error(error):
                reason = 'terminal_noncommunication_or_excluded_error'
            elif (budget.attempts[key]-before_attempts != 1
                  or budget.request_attempts-before_requests != 1
                  or self.opener.requests_opened-before_opens != 1):
                reason = 'exactly_one_new_durable_GET_not_established'
            elif budget.pending or budget.reservations:
                reason = 'request_accounting_not_settled'
            elif budget.attempts[key] >= min(2, budget.limits['maximum_attempts_per_request']):
                reason = 'exact_request_lifetime_cap_exhausted'
            elif (Path(budget.ledger).parent/'service_stop.json').exists():
                reason = 'service_stop_in_force'
            elif response_receipt(directory, url, start, end).exists():
                reason = 'response_cache_already_published'
            elif (budget.maximum_new_requests is not None
                  and budget.new_requests >= budget.maximum_new_requests):
                reason = 'wire_attempt_window_exhausted'
            if reason is not None:
                self._decision(budget, url, start, end, error, retry=False, reason=reason)
                raise
            try:
                # This checks the original total-attempt, source/index-byte,
                # storage, phase and window guards. The original payload will
                # check them again when it performs the actual next request.
                budget.before_request(url, start, end)
                allowance = (end-start+1) if start is not None else 128*1024
                require(budget.bytes+allowance <= budget.maximum, 'Insufficient remaining body allowance for retry')
                if start is None:
                    require(budget.index_bytes+allowance <= budget.limits['index_body_bytes'], 'Insufficient remaining index allowance for retry')
            except Exception:
                self._decision(budget, url, start, end, error, retry=False, reason='original_budget_preflight_blocked_retry')
                raise error
            self._decision(budget, url, start, end, error, retry=True, reason='one_settled_transient_GET_with_remaining_lifetime_allowance')
            self.sleep(self.backoff_seconds)
            self.retries_started += 1
            try:
                result = self.original(url, budget, directory, inventory, start=start, end=end)
            except Exception as retry_error:
                self._decision(budget, url, start, end, retry_error, retry=False, reason='single_application_retry_finished_unsuccessfully')
                raise
            self.retries_succeeded += 1
            return result
