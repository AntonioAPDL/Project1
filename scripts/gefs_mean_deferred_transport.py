"""Defer a verified GEFS 503 without spending its remaining attempt inline.

The immutable exact-task transport still validates requests, headers, caches and
body accounting. Only its typed 503 capture and bounded communication recovery
are reused; its outer inline-503 retry owner is deliberately bypassed. The
caller owns campaign scheduling and host cooldowns. This adapter owns the
per-exact-request not-before record and preserves the two-attempt lifetime cap.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import time

import gefs_mean_http503 as qualified


UTC = timezone.utc
EVENT = 'gefs_mean_deferred503_decision'
POLICY = dict(kind='gefs_exact503_deferred_transport_v1',
    maximum_lifetime_attempts_per_exact_request=2, inline_503_retries=0,
    missing_retry_after_seconds=900, invalid_retry_after='fatal',
    not_before_state='same_cumulative_request_ledger', communication_recovery='unchanged_bounded_single_retry',
    cancellation='before_every_actual_GET_including_communication_retry',
    other_statuses='unchanged_fatal', http429='unchanged_service_stop',
    automatic_http_retries=0, allowance_reset=False, source_adopted=False, fitting_authorized=False)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _instant(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z','+00:00'))
    require(isinstance(value, datetime) and value.tzinfo is not None
            and value.utcoffset() is not None, 'An explicit aware UTC clock or timestamp is required')
    return value.astimezone(UTC)


def _stamp(value):
    return _instant(value).isoformat().replace('+00:00','Z')


def cooldown_policy(evidence, at, *, lifetime_attempts, missing_retry_after_seconds=900,
                    deadline_utc=None):
    """Pure per-key disposition; host backoff and campaign deadlines stay external.

    A syntactically valid but very long Retry-After remains a deferral when its
    date is representable. ``within_deadline`` permits a scheduler to hold it
    without an early request. Invalid/unrepresentable values are fatal.
    """
    at = _instant(at)
    require(type(lifetime_attempts) is int and 1 <= lifetime_attempts <= 2,
            'Exactly one or two recorded lifetime attempts are required')
    require(isinstance(missing_retry_after_seconds,(int,float))
            and not isinstance(missing_retry_after_seconds,bool)
            and math.isfinite(missing_retry_after_seconds) and missing_retry_after_seconds == 900,
            'The approved missing-header cooldown is exactly 900 seconds')
    require(evidence.get('status') == 503 and evidence.get('body_read') is False
            and evidence.get('accounting_settled') is True
            and evidence.get('retry_after_capture') == 'new_response_observed',
            'A newly captured, settled, body-unread HTTP503 is required')
    delay, interpretation = qualified.retry_after_delay(evidence.get('retry_after'),at,
        response_date=evidence.get('response_date'), fallback_seconds=missing_retry_after_seconds)
    require(math.isfinite(delay) and delay >= 0, 'Finite nonnegative Retry-After delay required')
    try:
        not_before = at+timedelta(seconds=delay)
    except (OverflowError,ValueError) as error:
        raise ValueError('Retry-After exceeds representable calendar; no request permitted') from error
    within = deadline_utc is None or not_before <= _instant(deadline_utc)
    exhausted = lifetime_attempts == 2
    return dict(exhausted=exhausted,
        reason='exact_two_attempt_lifetime_cap_exhausted' if exhausted else 'defer_remaining_second_attempt',
        not_before_utc=None if exhausted else _stamp(not_before),
        wait_seconds=None if exhausted else delay,
        service_not_before_utc=_stamp(not_before),service_wait_seconds=delay,
        retry_after_interpretation=interpretation,within_deadline=within)


class Deferred503(qualified.HTTP503):
    """A materialized exact-request hold, including an exhausted lifetime key."""
    def __init__(self, url, start, end, key, evidence, disposition):
        super().__init__(evidence)
        self.url,self.start,self.end,self.key = url,start,end,key
        self.byte_start,self.byte_end = start,end
        self.exhausted = disposition['exhausted']
        self.not_before_utc = disposition['not_before_utc']
        self.retry_at_utc = self.not_before_utc
        self.service_not_before_utc = disposition['service_not_before_utc']
        self.service_wait_seconds = disposition['service_wait_seconds']
        self.reason = disposition['reason']
        self.disposition = disposition
        self.args = (('Exact GEFS HTTP503 request lifetime exhausted; no third GET permitted'
                      if self.exhausted else 'Exact GEFS HTTP503 request deferred until '+self.not_before_utc),)

    def as_dict(self):
        return dict(url=self.url,byte_start=self.start,byte_end=self.end,key=self.key,
                    evidence=self.evidence,**self.disposition)


class CancelledBeforeGET(RuntimeError):
    pass


class _LedgerState:
    """Incremental, append-only replay avoids rereading the campaign per field."""
    def __init__(self,budget):
        self.path = Path(budget.ledger)
        self.offset = 0
        self.inode = None
        self.records = {}
        self.fatal = {}

    def refresh(self,budget):
        if not self.path.exists():
            require(self.offset == 0,'Deferred ledger disappeared')
            return
        stat = self.path.stat()
        inode = (stat.st_dev,stat.st_ino)
        require(self.inode in (None,inode) and stat.st_size >= self.offset,
                'Deferred policy ledger was replaced or truncated')
        self.inode = inode
        with self.path.open() as stream:
            stream.seek(self.offset)
            for line in stream:
                require(line.endswith('\n'),'Deferred policy refuses an incomplete ledger record')
                row = json.loads(line)
                if row.get('event') not in (EVENT,'gefs_mean_deferred503_policy_fatal'):
                    continue
                key = budget.key(row['url'],row.get('byte_start'),row.get('byte_end'))
                require(row['key'] == key and row['policy'] == POLICY,
                        'Deferred exact-key policy record changed')
                if row['event'] == 'gefs_mean_deferred503_policy_fatal':
                    self.fatal[key] = row
                    continue
                require(type(row['exhausted']) is bool and row['lifetime_exact_attempts'] in (1,2),
                        'Deferred lifetime disposition is malformed')
                require(row['exhausted'] == (row['lifetime_exact_attempts'] == 2),
                        'Deferred exhausted flag disagrees with lifetime accounting')
                if not row['exhausted']:
                    _instant(row['not_before_utc'])
                _instant(row['service_not_before_utc'])
                self.records[key] = row
            self.offset = stream.tell()

    def gate(self,budget,url,start,end,instant):
        self.refresh(budget)
        key = budget.key(url,start,end)
        require(key not in self.fatal,'Recorded invalid HTTP503 policy evidence remains fatal for this exact request')
        row = self.records.get(key)
        if row is None:
            return
        if row['exhausted'] or _instant(instant) < _instant(row['not_before_utc']):
            raise Deferred503(url,start,end,key,row['evidence'],
                {name:row[name] for name in ('exhausted','reason','not_before_utc','wait_seconds',
                    'service_not_before_utc','service_wait_seconds','retry_after_interpretation','within_deadline')})


class _Payload:
    def __init__(self,original,core,now,deadline_utc):
        self.original,self.core,self.opener = original,core,original.opener
        self.now,self.deadline_utc = now,deadline_utc
        self.states = {}
        self.deferred_responses = 0

    def state(self,budget):
        path = str(Path(budget.ledger).resolve())
        if path not in self.states:
            self.states[path] = _LedgerState(budget)
        return self.states[path]

    def gate(self,budget,url,start,end):
        self.state(budget).gate(budget,url,start,end,self.now())

    def __call__(self,url,budget,directory,inventory,*,start=None,end=None):
        # Valid caches require no wire and retain the original cache validator.
        # Missing receipts are gated before its original before_request call.
        if not self.core.response_receipt(directory,url,start,end).exists():
            self.gate(budget,url,start,end)
        try:
            return self.original(url,budget,directory,inventory,start=start,end=end)
        except qualified.HTTP503 as error:
            # A persisted no-wire gate already has a durable disposition.
            if isinstance(error,Deferred503):
                raise
            require(not budget.pending and not budget.reservations,
                    'Cannot defer HTTP503 before request accounting settles')
            require(error.evidence['url'] == url,
                    'Captured HTTP503 differs from the exact requested URL')
            key = budget.key(url,start,end)
            attempts = budget.attempts[key]
            try:
                disposition = cooldown_policy(error.evidence,self.now(),lifetime_attempts=attempts,
                                              deadline_utc=self.deadline_utc)
            except (ValueError,OverflowError) as invalid:
                budget.event(dict(event='gefs_mean_deferred503_policy_fatal',url=url,
                    byte_start=start,byte_end=end,key=key,evidence=error.evidence,
                    reason=str(invalid),policy=POLICY,lifetime_exact_attempts=attempts))
                raise
            budget.event(dict(event=EVENT,url=url,byte_start=start,byte_end=end,key=key,
                evidence=error.evidence,policy=POLICY,lifetime_exact_attempts=attempts,
                cumulative_request_attempts=budget.request_attempts,cumulative_body_charge=budget.bytes,
                observed_bytes=budget.observed_bytes,uncertain_bytes=budget.uncertain_bytes,
                **disposition))
            self.deferred_responses += 1
            raise Deferred503(url,start,end,key,error.evidence,disposition) from error


@contextmanager
def transport(module,core,tasks,inventories,*,cancel_before_get=lambda:None,
              now=lambda:datetime.now(UTC),sleep=time.sleep,deadline_utc=None,
              missing_retry_after_seconds=900):
    """Yield the original payload with durable per-key deferral and cancellation.

    ``cancel_before_get`` is a no-argument closure: raise to cancel, or return
    False. It runs before reserving or opening every wire request, including an
    existing qualified communication retry. No 503 sleep or retry occurs here.
    """
    require(callable(cancel_before_get) and callable(now) and callable(sleep),
            'Explicit cancellation, clock and sleep callables are required')
    require(type(missing_retry_after_seconds) in (int,float) and missing_retry_after_seconds == 900,
            'The approved missing-header cooldown is exactly 900 seconds')
    _instant(now())
    if deadline_utc is not None:
        _instant(deadline_utc)
    with qualified.transport(module,core,tasks,inventories,sleep=sleep,now=now) as captured:
        # captured.original is the qualified single communication-retry owner.
        # Calling captured itself would retain its obsolete inline 503 retry.
        payload = _Payload(captured.original,core,now,deadline_utc)
        typed_fetch = module.daily.fetch_exact
        factory = payload.opener.factory
        inside_checked_fetch = [False]
        def scoped_factory():
            require(inside_checked_fetch[0], 'Direct opener bypass of checked exact GET is forbidden')
            return factory()
        payload.opener.factory = scoped_factory
        def checked_fetch(url,budget,*,start=None,end=None,opener=None):
            if cancel_before_get() is False:
                raise CancelledBeforeGET('GEFS exact GET cancelled before reservation')
            payload.gate(budget,url,start,end)
            require(budget.attempts[budget.key(url,start,end)] < 2,
                    'Exact two-attempt lifetime cap forbids a third GET')
            require(not inside_checked_fetch[0], 'Nested exact fetch is forbidden')
            inside_checked_fetch[0] = True
            try:
                return typed_fetch(url,budget,start=start,end=end,opener=opener)
            finally:
                inside_checked_fetch[0] = False
        module.daily.fetch_exact = checked_fetch
        try:
            yield payload
        finally:
            module.daily.fetch_exact = typed_fetch
            payload.opener.factory = factory
