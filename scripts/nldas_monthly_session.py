#!/usr/bin/env python3
"""Finite, injected monthly composition; this module grants no live authority.

The qualification callback concerns the two older-prefix products' scientific
cohort/publication eligibility before acquisition. It must not demand an already
complete or accepted model bundle. Callers retain responsibility for actual
worker ownership, resource admission and durable publication. There is no real
connection or credential default, retry, resume, command line, or source adoption.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
from pathlib import Path
import time
import types

import nldas_monthly_campaign as campaign
import nldas_monthly_native as native

require = campaign.require
FLAGS = dict(campaign.FLAGS, live_acquisition_authorized=False,
             complete_physical_history_prepared=False, input_release_accepted=False)


class _Refused(Exception):
    """Internal fixed category only; never hold a provider exception."""


class _Connection:
    """Delegate response construction and gate the ordinary connect/send seam."""
    def __init__(self, inner, session, context):
        object.__setattr__(self, '_inner', inner)
        object.__setattr__(self, '_session', session)
        object.__setattr__(self, '_context', context)
        connect = getattr(inner, 'connect', None)
        object.__setattr__(self, '_connect', connect)
        # HTTPConnection.request calls its own connect, not this proxy's. Install
        # the gate on that object too; close must always remain unconditional.
        if connect is not None:
            setattr(inner, 'connect', self._gated_connect)

    def __getattr__(self, key): return getattr(self._inner, key)
    def __setattr__(self, key, value): setattr(self._inner, key, value)

    def _gated_connect(self, *args, **kwargs):
        self._session._admit('BEFORE_CONNECT', self._context)
        result = self._connect(*args, **kwargs)
        self._session._admit('AFTER_CONNECT', self._context)
        return result

    def request(self, *args, **kwargs):
        self._session._admit('BEFORE_REQUEST', self._context)
        return self._inner.request(*args, **kwargs)

    def close(self): return self._inner.close()


class Session:
    """Lazy finite session with one fresh Basic/token/Bearer cycle per month.

    Both gates take ``(phase, context)`` and must return exactly True. Publisher
    has Campaign's durable canonical-byte contract, including a final category
    ``fixed_control`` (<=32KiB). The caller reserves that closeout allocation.
    Metadata publication creates the canonical month/role directory before the
    runner. Credential loader returns a private (username,password) tuple.
    Factory must be a nonconnecting constructor; gates cannot police arbitrary
    side effects hidden in an injected callback. Monotonic deadlines use the
    injected domain. Remaining time is translated to the unchanged transport's
    real monotonic clock; neither clock permits new work after its own deadline.
    """
    def __init__(self, *, artifact_root, selected_months, fixed_control_bytes,
                 qualification_gate, resource_guard, publisher,
                 credential_loader, connection_factory, monotonic,
                 review_deadline, closeout_deadline):
        require(all(callable(c) for c in (qualification_gate, resource_guard,
            publisher, credential_loader, connection_factory, monotonic)),
            'All session dependencies must be explicitly injected')
        require(type(selected_months) is tuple and selected_months
            and all(type(i) is int and 0 <= i < 333 for i in selected_months)
            and tuple(sorted(set(selected_months))) == selected_months,
            'Explicit ordered unique month indices required')
        require(all(type(v) in (int, float) and math.isfinite(v)
            for v in (review_deadline, closeout_deadline))
            and review_deadline < closeout_deadline, 'Distinct finite monotonic deadlines required')
        self._root = Path(artifact_root)
        require(self.root.is_absolute() and '..' not in self.root.parts,
            'Absolute caller-owned root required')
        self._selected = selected_months
        self._fixed_control_bytes = campaign.integer(fixed_control_bytes)
        require(self.fixed_control_bytes <= campaign.envelope.nldas_scenario(science_retries=0)
                ['storage']['fixed_control_bytes_cap'] - 32768,
            'Caller must preserve the fixed closeout reservation')
        self._qualification, self._resource, self._publisher = qualification_gate, resource_guard, publisher
        self._credentials, self._factory, self._clock = credential_loader, connection_factory, monotonic
        self._review_deadline, self._closeout_deadline = review_deadline, closeout_deadline
        self._campaign = None
        self._failure = None
        self._closed = False
        self._receipt_identity = None
        self._month = None
        self._basic = self._token = None
        self._secrets = ()
        self._cleanup_failed = False
        self._closeout_failure = None
        self._closeout_attempted = False

    @property
    def root(self): return self._root
    @property
    def selected(self): return self._selected
    @property
    def fixed_control_bytes(self): return self._fixed_control_bytes
    @property
    def review_deadline(self): return self._review_deadline
    @property
    def closeout_deadline(self): return self._closeout_deadline

    def _refuse(self, category):
        if self._failure is None: self._failure = category
        raise _Refused(category)

    def _time(self, closeout=False, request_deadline=None):
        try: now = self._clock()
        except BaseException: self._refuse('CLOCK_REFUSED')
        if type(now) not in (int, float) or not math.isfinite(now): self._refuse('CLOCK_REFUSED')
        if now >= (self.closeout_deadline if closeout else self.review_deadline):
            self._refuse('CLOSEOUT_DEADLINE_REACHED' if closeout else 'REVIEW_DEADLINE_REACHED')
        if request_deadline is not None and time.monotonic() >= request_deadline:
            self._refuse('REQUEST_DEADLINE_REACHED')
        return now

    def _admit(self, phase, context, *, closeout=False):
        # Detach public context; callbacks receive no private authentication.
        context = dict(context, selected_month_indices=list(self.selected),
                       scope='NLDAS_OLDER_PREFIX_TWO_PRODUCT_PREACQUISITION')
        public = lambda: json.loads(campaign.canonical(context))
        check = lambda: self._time(closeout, None if closeout else context.get('request_deadline_real'))
        check()
        if not closeout:
            try: ok = self._qualification(phase, public()) is True
            except BaseException: ok = False
            check()
            if not ok: self._refuse('QUALIFICATION_GATE_REFUSED')
        try: ok = self._resource(phase, public()) is True
        except BaseException: ok = False
        check()
        if not ok: self._refuse('RESOURCE_GUARD_REFUSED')
        if not closeout:
            # A slow resource callback cannot turn a stale source decision into
            # permission to load credentials or open a connection.
            try: ok = self._qualification(phase, public()) is True
            except BaseException: ok = False
            check()
            if not ok: self._refuse('QUALIFICATION_GATE_REFUSED')

    def _clear_private(self):
        self._basic = self._token = self._month = None
        self._secrets = ()

    def _load_credentials(self, month):
        self._clear_private()
        self._admit('BEFORE_CREDENTIALS', dict(month_index=month))
        try:
            value = self._credentials()
            require(type(value) is tuple and len(value) == 2
                and all(type(s) is str and 0 < len(s) <= 1024
                    and '\r' not in s and '\n' not in s and '\x00' not in s for s in value)
                and ':' not in value[0], 'Private credential tuple required')
            username, password = value
            payload = base64.b64encode((username + ':' + password).encode()).decode('ascii')
            self._basic = 'Basic ' + payload
            self._secrets = (username, password, payload, self._basic)
            self._month = month
        except BaseException:
            self._clear_private(); self._refuse('CREDENTIALS_REFUSED')
        self._admit('AFTER_CREDENTIALS', dict(month_index=month))

    def _guard(self, phase, context):
        self._admit(phase, context, closeout=phase == 'BEFORE_MONTH_PUBLICATION')
        return True

    def _publish(self, event, category):
        # Intent admission already precedes this callback. A slow durable write
        # is still evidence: preserve its identity, then runner rechecks egress.
        return self._publisher(event, category)

    def _runner(self, expected, row):
        context = dict(month_index=self._month, attempt_id=expected['attempt_id'],
                       task_id=expected['task_id'])
        self._admit('BEFORE_FACTORY', context)
        require(self._month is not None and self._basic is not None,
                'Private monthly lifecycle is not initialized')
        authorization = self._basic if expected['private_response'] else (
            None if self._token is None else 'Bearer ' + self._token)
        if authorization is None: self._refuse('AUTHENTICATION_REFUSED')
        output = self.root / ('month=' + row[0]) / expected['task_id']
        deadline = time.monotonic() + min(120, self.review_deadline-self._time())
        context['request_deadline_real'] = deadline
        journal = campaign.core.AttemptJournal(output/'attempt.jsonl', expected,
                                               deadline=deadline, clock=time.monotonic)

        def factory(*args, **kwargs):
            self._admit('BEFORE_FACTORY', context)
            inner = self._factory(*args, **kwargs)
            try:
                self._admit('AFTER_FACTORY', context)
                return _Connection(inner, self, context)
            except BaseException:
                try: inner.close()
                except BaseException: self._cleanup_failed = True
                raise

        def derive(raw, contract):
            self._admit('BEFORE_DERIVATION', context)
            return native.strict_month(raw, contract)

        # Isolated globals retain old helper bytes and never change its global
        # strict_month for another caller, active worker or concurrent fixture.
        env = dict(vars(native)); env['strict_month'] = derive
        capture = types.FunctionType(native.run_capture.__code__, env,
            native.run_capture.__name__, native.run_capture.__defaults__,
            native.run_capture.__closure__)
        capture.__kwdefaults__ = native.run_capture.__kwdefaults__
        secrets = self._secrets + (() if self._token is None else (self._token, 'Bearer ' + self._token))
        result = capture(journal, authorization, connection_factory=factory,
                         known_secrets=secrets, output=output)
        self._cleanup_failed = self._cleanup_failed or result.outcome.cleanup_failed
        if expected['private_response']:
            try:
                if result.report()['status'] != 'PASS_PRIVATE_ACCOUNTING':
                    if self._failure is None: self._failure = 'AUTHENTICATION_REFUSED'
                else:
                    self._token = campaign.core.frozen.token_from(result.outcome.body)
            finally:
                # The Campaign receives only safe report/journal data. It has
                # no use for the private body, even on failed authentication.
                result.outcome.body = None
                result.outcome.headers = {}
            # Preserve the counted entity size in its safe report; mutation of
            # the memory-only outcome above does not change the helper report.
        return result

    def step(self):
        require(not self._closed and self._failure is None,
                'Only an open session may advance')
        try:
            if self._campaign is None:
                self._admit('INITIAL', {})
                self._load_credentials(self.selected[0])
                self._campaign = campaign.Campaign(artifact_root=self.root,
                    publish=self._publish, guard=self._guard,
                    selected_months=self.selected, fixed_control_bytes=self.fixed_control_bytes)
            state = self._campaign.snapshot()
            require(state['status'] == 'OPEN', 'Only an open campaign may advance')
            month = state['next_index']//3
            if self._month != month: self._load_credentials(month)
            state = self._campaign.step(self._runner)
            if state['status'] == 'HOLD' and self._failure is None:
                self._failure = state['failure_category']
            if state['status'] != 'OPEN' or state['next_index']//3 != month:
                self._clear_private()
        except BaseException:
            if self._failure is None: self._failure = 'SESSION_CALLBACK_REFUSED'
            self._clear_private()
        return self.report()

    def report(self):
        receipt = None if self._campaign is None else self._campaign.receipt()
        status = ('HOLD' if self._failure is not None else
                  'READY' if receipt is None else receipt['state']['status'])
        return dict(kind='nldas_injected_monthly_session_v1',status=status,
            failure_category=self._failure,closed=self._closed,
            campaign_receipt=receipt,receipt_identity=self._receipt_identity,
            private_state_present=bool(self._basic is not None or self._token is not None or self._secrets),
            cleanup_failed=self._cleanup_failed,selected_month_indices=list(self.selected),
            closeout_failure_category=self._closeout_failure,
            fixed_closeout_bytes=(self._receipt_identity['bytes'] if self._receipt_identity is not None
                else None if self._closeout_attempted else 0),
            qualification_scope='TWO_PREFIX_PRODUCTS_PREACQUISITION_ELIGIBILITY_ONLY',
            request_seconds_cap=120,review_deadline=self.review_deadline,
            closeout_deadline=self.closeout_deadline,**FLAGS)

    snapshot = report

    def close(self):
        if self._closed: return self.report()
        self._clear_private()
        if self._campaign is not None and self._campaign.snapshot()['status'] == 'OPEN':
            if self._failure is None: self._failure = 'SESSION_CLOSED_BEFORE_COMPLETION'
            self._campaign._hold('RUNNER_REFUSED')
            month = self._campaign.snapshot()['next_index']//3
            if self._campaign.rows.get(month): self._campaign._close_month(month, False)
        self._closed = True
        if self._campaign is not None:
            try:
                self._admit('BEFORE_SESSION_PUBLICATION',
                    dict(maximum_fixed_control_bytes=32768,
                         fixed_control_bytes_already_declared=self.fixed_control_bytes), closeout=True)
                self._closeout_attempted = True
                event = self.report(); event['receipt_identity'] = None
                raw = campaign.canonical(event)
                require(len(raw) <= 32768, 'Fixed session closeout ceiling exceeded')
                answer = self._publisher(event, 'fixed_control')
                require(type(answer) is dict and set(answer) == {'identity','durable'}
                    and answer['durable'] is True, 'Durable closeout receipt required')
                ref = campaign.reference(answer['identity'], self.root)
                require(ref['bytes'] == len(raw)
                    and ref['sha256'] == hashlib.sha256(raw).hexdigest(), 'Closeout identity differs')
                self._receipt_identity = ref
                self._time(closeout=True)
            except BaseException:
                self._closeout_failure = 'CLOSEOUT_PUBLICATION_REFUSED'
                if self._failure is None: self._failure = 'CLOSEOUT_PUBLICATION_REFUSED'
        return self.report()

    def run(self):
        if self._closed: return self.report()
        for _ in range(len(self.selected)*3):
            state = self.report()
            if state['status'] not in ('READY','OPEN'): break
            self.step()
        return self.close()
