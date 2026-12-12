#!/usr/bin/env python3
"""Offline public-response capture layered over the unchanged NLDAS core.

Explicit injected connections and caller-known secrets are required. Complete
responses retain decoded entity bytes; failures retain an explicitly unparsed
HTTP body-wire prefix. Authentication responses are never captured to disk.
This supplies neither a live collector nor scientific acquisition permission.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import types
from urllib.parse import parse_qs, urlparse

import audit_nldas_coalesced_attempt as accounting
import nldas_coalesced_attempt as core
import qualify_nldas_boundary_profiles as boundary

require = core.require
HEADER_KEYS = {'content-type', 'content-length', 'transfer-encoding',
               'content-encoding', 'date', 'etag', 'last-modified'}


def read_journal(path):
    """Bound every journal read, including a concurrently changed artifact."""
    try:
        initial = path.lstat()
    except FileNotFoundError:
        return None, None
    require(stat.S_ISREG(initial.st_mode) and not path.is_symlink()
            and initial.st_size <= accounting.MAX_BYTES, 'Bounded regular journal required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(fields(initial) == fields(before) and before.st_nlink == 1
                and before.st_uid == os.geteuid(), 'Owned unchanged journal required')
        raw = os.read(fd, accounting.MAX_BYTES+1)
        require(len(raw) == before.st_size <= accounting.MAX_BYTES
                and fields(before) == fields(os.fstat(fd)) == fields(path.lstat()),
                'Journal changed or exceeded bounded read')
    finally: os.close(fd)
    return raw, dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save_new(path, raw, cap):
    """Bounded fresh publication; failed writes are never a success descriptor."""
    require(type(raw) is bytes and type(cap) is int and 0 <= len(raw) <= cap,
            'Artifact exceeds separately declared content ceiling')
    require(path.is_absolute() and path.parent.resolve() == path.parent
            and path.parent.is_dir() and not path.exists() and not path.is_symlink(),
            'Fresh artifact in an existing canonical directory required')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        st = os.fstat(fd)
        require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == os.geteuid(),
                'Owned unaliased artifact required')
        with os.fdopen(fd, 'wb', closefd=False) as stream:
            require(stream.write(raw) == len(raw), 'Short artifact write')
            stream.flush(); os.fsync(fd)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try: os.fsync(directory)
        finally: os.close(directory)
        require(os.fstat(fd).st_size == len(raw), 'Artifact size changed')
    finally: os.close(fd)
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def strict_month(raw, expected):
    """Reject malformed nonblank rows before reusing the existing derivation."""
    require(type(raw) is bytes and len(raw) <= 65536, 'Bounded native CSV required')
    kept = [line for line in raw.decode('utf-8-sig').splitlines(keepends=True) if line.strip()]
    text = ''.join(kept)
    for row in csv.reader(io.StringIO(text), strict=True):
        require(len(row) == 2 and all('\n' not in cell and '\r' not in cell for cell in row),
                'Every nonblank native CSV row must have exactly two fields')
    core.expected_request(expected)
    require(expected['task_id'] in ('precipitation', 'soil'), 'Only public scientific CSV can be derived')
    interval = parse_qs(urlparse(expected['url']).query)['time'][0].split('/')
    start = date.fromisoformat(interval[0][:10])
    from datetime import timedelta
    end = date.fromisoformat(interval[1][:10]) - timedelta(days=1)
    profile = object.__new__(boundary.Boundary)
    profile.start, profile.end, profile.days = start, end, (end-start).days+1
    result = boundary.Boundary.compare(profile, text.encode(), expected['task_id'])
    result['strict_all_nonblank_two_column_precheck'] = True
    result['blank_separator_rows'] = sum(not line.strip() for line in raw.splitlines())
    return result


class _Capture:
    def __init__(self, expected):
        self.expected = expected
        self.wire = bytearray()
        self.headers = None
        self.status = None
        self.overflow = False

    def observe(self, raw):
        if len(self.wire) + len(raw) > self.expected['body_reservation']:
            self.overflow = True
            raise ValueError('Observed public wire prefix exceeded request ceiling')
        self.wire.extend(raw)


class _JournalObserver:
    def __init__(self, original, capture):
        self.original, self.capture = original, capture

    def __getattr__(self, key): return getattr(self.original, key)

    def event(self, event, **fields):
        if event == 'response_headers':
            self.capture.status = fields.get('status')
            self.capture.headers = dict(fields.get('headers', {}))
        return self.original.event(event, **fields)


def _exercise(journal, authorization, factory, capture):
    """Private globals only: capture bytes before the old wire callback runs."""
    class Tee:
        def __init__(self, stream, reader): self.stream, self.reader = stream, reader
        def _get(self, method, n=-1):
            raw = getattr(self.stream, method)(n)
            if not self.reader.header:
                capture.observe(raw)
            return raw
        def read(self, n=-1): return self._get('read', n)
        def readline(self, n=-1): return self._get('readline', n)
        def __getattr__(self, key): return getattr(self.stream, key)

    old_reader = core.frozen.wire.WireReader
    class Reader(old_reader):
        def __init__(self, stream, budget, body_cap, sock=None):
            super().__init__(stream, budget, body_cap, sock)
            self.stream = Tee(stream, self)

    wire_proxy = types.SimpleNamespace(**vars(core.frozen.wire))
    wire_proxy.WireReader = Reader
    frozen_proxy = types.SimpleNamespace(**vars(core.frozen))
    frozen_proxy.wire = wire_proxy
    env = dict(vars(core)); env.update(frozen=frozen_proxy, AttemptJournal=_JournalObserver)
    worker = types.FunctionType(core.exercise_attempt.__code__, env,
        core.exercise_attempt.__name__, core.exercise_attempt.__defaults__, core.exercise_attempt.__closure__)
    worker.__kwdefaults__ = core.exercise_attempt.__kwdefaults__
    return worker(_JournalObserver(journal, capture), authorization, connection_factory=factory)


@dataclass(repr=False)
class CaptureResult:
    """Only report() is serializable; raw private/core fields remain in memory."""
    outcome: core.AttemptOutcome
    journal_raw: bytes | None = field(repr=False)
    data: dict = field(repr=False)
    def report(self): return dict(self.data)


def run_capture(journal, authorization, *, connection_factory, known_secrets,
                output, gzip_cap=65536, header_cap=16384):
    """Run one explicitly injected fixture attempt and retain only public data.

    The output directory is caller-owned and must already exist. Publication
    failure, privacy reflection, compressed expansion or parser failure is HOLD.
    No authorization, retry or source acceptance follows from any return value.
    """
    require(isinstance(journal, core.AttemptJournal) and callable(connection_factory),
            'Explicit journal and injected factory required')
    require(type(known_secrets) is tuple and 1 <= len(known_secrets) <= 32
            and all(type(s) is str and 0 < len(s) <= 8192 for s in known_secrets)
            and sum(map(len, known_secrets)) <= 65536,
            'Explicit caller-known nonempty secret strings required')
    require(type(authorization) is str and ' ' in authorization, 'Explicit memory-only authorization required')
    require(type(gzip_cap) is int and 0 < gzip_cap <= 65536
            and type(header_cap) is int and 0 < header_cap <= 16384, 'Narrowed declared artifact caps required')
    output = Path(output)
    require(output.is_absolute() and output.is_dir() and output.resolve() == output
            and not output.is_symlink(), 'Existing canonical output directory required')
    expected = core.expected_request(journal.expected)
    if not expected['private_response']:
        require(all(not p.exists() and not p.is_symlink() for p in
                (output/'native.response.gz', output/'public.headers.json')),
                'Existing native evidence must not trigger a repeated request')
    capture = _Capture(expected)
    private = expected['private_response']
    outcome = (core.exercise_attempt(journal, authorization, connection_factory=connection_factory)
               if private else _exercise(journal, authorization, connection_factory, capture))
    try:
        journal_raw, journal_ref = read_journal(journal.path)
    except BaseException:
        raise ValueError('NATIVE_JOURNAL_EVIDENCE_REFUSED') from None
    account = accounting.reconcile(journal_raw, expected, request_started=outcome.attempt_marked)
    result = dict(kind='nldas_monthly_public_native_capture_v1', status='HOLD',
        core_outcome=outcome.report(), accounting=account,
        journal=journal_ref,
        native=None, safe_headers=None, derived=None, error_category=None,
        partial_native_withheld_reason=None,
        private_authentication_validated=False,
        retention=dict(native_bytes=0, header_bytes=0, derived_bytes=0,
            metadata_bytes=0 if journal_raw is None else len(journal_raw), files=0 if journal_raw is None else 1),
        public_body_wire_bytes_observed=0 if private else len(capture.wire),
        known_secret_guard_scope='Exact caller-known strings and supplied authorization only; not universal secret detection',
        scientific_source_adopted=False, historical_publication_proven=False,
        acquisition_authorized=False, fitting_authorized=False, model_fits_started=0,
        full_history_executor_implemented=False, live_acquisition_authorized=False)
    try:
        if private:
            require(outcome.completed and outcome.status == 200 and account['status'] == 'SETTLED'
                    and account['request_clean'] is True, 'Private accounting did not complete')
            core.frozen.token_from(outcome.body)
            result.update(status='PASS_PRIVATE_ACCOUNTING', private_authentication_validated=True)
        else:
            require(not capture.overflow, 'Public native capture overflowed')
            secret_values = known_secrets + (authorization, authorization.split(' ', 1)[1])
            complete = (outcome.body is not None and account['status'] == 'SETTLED'
                        and account['request_clean'] is True)
            native = outcome.body if complete else bytes(capture.wire)
            require(type(native) is bytes and native, 'No observed public native bytes available')
            transfer = [v for k,v in (capture.headers or {}).items() if k.lower() == 'transfer-encoding']
            withheld = not complete and transfer and transfer[0] == 'chunked'
            if withheld:
                # A known secret split across HTTP chunks need not be a raw
                # wire substring. Do not persist an ambiguously screened body
                # or introduce another framing parser merely to make it pass.
                result['partial_native_withheld_reason'] = 'PARTIAL_CHUNKED_PRIVACY_SCREENING_UNQUALIFIED'
            else:
                require(all(s.encode() not in native for s in secret_values), 'Known private material reflected in public body')
                archive = gzip.compress(native, compresslevel=9, mtime=0)
                require(len(archive) <= gzip_cap,
                        'Lossless representation requires prospective repricing')
                ref = save_new(output/'native.response.gz', archive, gzip_cap)
                result['native'] = dict(representation='decoded_http_entity' if complete else 'http_body_wire_prefix',
                    complete=complete, http_status=capture.status, raw_bytes=len(native),
                    raw_sha256=hashlib.sha256(native).hexdigest(), gzip=ref)
            safe = {}
            for key, value in (capture.headers or {}).items():
                normalized = key.lower()
                if normalized in HEADER_KEYS:
                    require(type(value) is str and '\r' not in value and '\n' not in value,
                            'Unreviewed public header value')
                    require('[redacted]' not in value, 'Modified private-header reflection cannot be retained as native metadata')
                    require(all(s not in value for s in secret_values), 'Known private material reflected in public headers')
                    require(normalized not in safe, 'Duplicate normalized public header')
                    safe[normalized] = value
            header = json.dumps(dict(schema_version=1, status=capture.status,
                headers=safe, known_secrets_guard_applied=True), sort_keys=True,
                separators=(',', ':'), allow_nan=False).encode()
            require(len(header) <= header_cap,
                    'Lossless representation requires prospective repricing')
            result['safe_headers'] = save_new(output/'public.headers.json', header, header_cap)
            require(not withheld, 'Partial chunked native publication is not privacy-qualified')
            require(outcome.completed and complete and outcome.status == 200 and account['status'] == 'SETTLED'
                    and account['request_clean'] is True, 'Public source operation did not complete')
            result['derived'] = strict_month(native, expected)
            result['status'] = 'PASS_PUBLIC_CAPTURE'
    except BaseException:
        result['error_category'] = ('PARTIAL_CHUNKED_NATIVE_WITHHELD'
            if result['partial_native_withheld_reason'] is not None else 'NATIVE_CAPTURE_OR_DERIVATION_REFUSED')
    # Count physical bytes even when a short write or sync failure produced no
    # valid artifact descriptor. Never treat failed publication as free space.
    counts = dict(native_bytes=0, header_bytes=0)
    owned = [('metadata_bytes', journal.path)]
    if not private:
        owned += [('native_bytes', output/'native.response.gz'),
                  ('header_bytes', output/'public.headers.json')]
    for category, path in owned:
        try:
            observed = path.lstat()
        except FileNotFoundError:
            counts[category] = 0
        else:
            counts[category] = observed.st_size
    result['retention'].update(counts, files=sum(p.exists() for _, p in owned))
    return CaptureResult(outcome, journal_raw, result)
