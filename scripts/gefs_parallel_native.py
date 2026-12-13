#!/usr/bin/env python3
"""Finite parallel GEFS range acquisition with serial native qualification.

Batches are immutable, single-use, complete UTC days. A coordinator durably
reserves each request before its worker starts; failures retain unconfirmed
exposure. Threads only download. Native decoding and publication are serial.
The independent offline replay redecodes retained bytes and reproduces days.
This module neither discovers work nor authorizes scientific adoption or fits.
"""
from __future__ import annotations

import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import threading
import time

import qualify_gefs_native_daily as qualification
from run_gefs_native_packet import validate_response

MIB = 1024**2
HEADER_RESERVE = 65 * 4096
MAX_BATCH_FIELDS = 10416
MAX_JSON = 32 * MIB
FLAGS = dict(source_adopted=False, input_release_promoted=False,
             fitting_authorized=False, model_fits_started=0,
             old_allowances_reset=False, article_changed=False)


def require(ok, category='PARALLEL_NATIVE_REFUSED'):
    if not ok:
        raise ValueError(category)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       allow_nan=False) + '\n').encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def stamp():
    return datetime.now(timezone.utc).isoformat()


def bound_bytes(path, cap=MAX_JSON):
    path = Path(path)
    before = path.lstat()
    require(path.resolve() == path.absolute() and stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1 and before.st_size <= cap,
            'UNSAFE_OR_OVERSIZED_FILE')
    with path.open('rb') as stream:
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(len(raw) == before.st_size
            and key(before) == key(after) == key(path.lstat()), 'FILE_CHANGED')
    return raw


def parse_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'DUPLICATE_JSON_KEY')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: require(False, 'NONFINITE_JSON'))


def read_json(path):
    return parse_json(bound_bytes(path))


def _sync_directory(path):
    descriptor = os.open(str(path), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_new(path, raw):
    path = Path(path)
    require(isinstance(raw, bytes), 'LITERAL_BYTES_REQUIRED')
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    _sync_directory(path.parent)


def minimum_storage(batch):
    """Bound native data plus records, journal, daily rows and block overhead."""
    fields = batch['fields']
    body = sum(row['range']['end'] - row['range']['start'] + 1 for row in fields)
    n = len(fields)
    logical = body + n * 48 * 1024 + 256 * 1024
    # Three per-field files/ledger entries, directory and partial-block padding.
    allocated = logical + (3 * n + 16) * 4096
    return dict(logical_bytes=logical, allocated_bytes=allocated)


def _sources(batch):
    root = Path(batch.get('source_root', Path(__file__).resolve().parent))
    require(root.is_absolute() and root.resolve() == root, 'UNSAFE_SOURCE_ROOT')
    seen = set()
    for ref in batch.get('source_refs', []):
        require(type(ref) is dict and set(ref) == {'path', 'bytes', 'sha256'},
                'SOURCE_REFERENCE_INVALID')
        path = Path(ref['path'])
        if not path.is_absolute():
            require('..' not in path.parts, 'SOURCE_PATH_ESCAPE')
            path = root / path
        require(str(path) not in seen, 'DUPLICATE_SOURCE_REFERENCE')
        seen.add(str(path))
        raw = bound_bytes(path, MIB)
        require(len(raw) == ref['bytes']
                and hashlib.sha256(raw).hexdigest() == ref['sha256'], 'SOURCE_CHANGED')


def validate_batch(batch, workers=None, *, check_deadline=True):
    require(type(batch) is dict and batch.get('kind') == 'gefs_parallel_native_batch_v1',
            'BATCH_KIND_INVALID')
    require(isinstance(batch.get('batch_id'), str)
            and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}', batch['batch_id'])
            and batch.get('site') in ('local', 'hummingbird'), 'BATCH_ID_OR_SITE_INVALID')
    rows, caps = batch['fields'], batch['caps']
    require(type(rows) is list and 0 < len(rows) <= MAX_BATCH_FIELDS,
            'BATCH_FIELD_COUNT_INVALID')
    keys, queries, daily = set(), set(), {}
    for row in rows:
        ref = qualification.field_identity(row)
        stable = json.dumps([row['url'], row['range']['start'], row['range']['end'],
                             row['range']['short_name']], separators=(',', ':')).encode()
        require(ref['field_id'] == hashlib.sha256(stable).hexdigest(), 'FIELD_ID_INVALID')
        key = (row['url'], ref['start'], ref['end'])
        require(ref['field_id'] not in keys and key not in queries, 'DUPLICATE_FIELD_REQUEST')
        keys.add(ref['field_id']); queries.add(key)
        day = (ref['issue_date'], ref['target_date'], ref['day_start_lead'])
        endpoint = (ref['role'], ref['variable'], ref['lead_hours'])
        require(endpoint not in daily.setdefault(day, set()), 'DUPLICATE_DAILY_ENDPOINT')
        daily[day].add(endpoint)
    for (_, _, start), endpoints in daily.items():
        expected = {(role, variable, start + offset) for role in qualification.ROLES
                    for variable in qualification.VARIABLES for offset in (6, 12, 18, 24)}
        require(endpoints == expected, 'COMPLETE_UTC_DAYS_REQUIRED')
    for name in ('requests', 'body_bytes', 'header_bytes', 'logical_bytes',
                 'allocated_bytes', 'maximum_workers', 'wall_seconds'):
        require(type(caps.get(name)) is int and caps[name] > 0, 'FINITE_CAP_REQUIRED')
    body = sum(row['range']['end'] - row['range']['start'] + 1 for row in rows)
    require(caps['requests'] == len(rows) and caps['body_bytes'] == body
            and caps['header_bytes'] >= len(rows) * HEADER_RESERVE,
            'REQUEST_EXPOSURE_CAP_INVALID')
    minimum = minimum_storage(batch)
    require(all(caps[name] >= value for name, value in minimum.items()),
            'STORAGE_CAP_BELOW_REQUIRED_RESERVATION')
    require(caps['logical_bytes'] <= 4 * 1024**3
            and caps['allocated_bytes'] <= 5 * 1024**3,
            'STORAGE_CAP_EXCEEDS_ENGINE_LIMIT')
    require(1 <= caps['maximum_workers'] <= 8, 'WORKER_CAP_INVALID')
    if workers is not None:
        require(type(workers) is int and 1 <= workers <= caps['maximum_workers'],
                'WORKER_COUNT_INVALID')
    expiry = batch['deadline_epoch']
    require(type(expiry) in (float, int) and math.isfinite(expiry), 'DEADLINE_INVALID')
    if check_deadline:
        require(time.time() < expiry, 'BATCH_EXPIRED')
    if 'free_floor_bytes' in caps:
        require(type(caps['free_floor_bytes']) is int and caps['free_floor_bytes'] >= 0,
                'FREE_FLOOR_INVALID')
    require(all(batch.get(key, value) == value for key, value in FLAGS.items()),
            'SCIENTIFIC_PROMOTION_FORBIDDEN')
    require(len(canonical(batch)) <= MAX_JSON, 'BATCH_TOO_LARGE')
    _sources(batch)
    return rows


class FetchFailure(Exception):
    """Fixed public category; never exposes arbitrary exception/remote content."""
    def __init__(self, category, *, body_bytes=0, header_bytes=0, response=None):
        super().__init__(category)
        self.category = category
        self.body_bytes = body_bytes
        self.header_bytes = header_bytes
        self.response = response


class HTTPFetcher:
    """One persistent, retry-free HTTPS session per download thread."""
    def __init__(self):
        self.local = threading.local()
        self.sessions = []
        self.lock = threading.Lock()
        # Set once before any request thread is started. Bound status/header lines.
        http.client._MAXLINE = 4096
        http.client._MAXHEADERS = 64

    def _session(self):
        if not hasattr(self.local, 'session'):
            import requests
            from requests.adapters import HTTPAdapter
            session = requests.Session()
            session.trust_env = False
            session.mount('https://', HTTPAdapter(max_retries=0, pool_connections=1,
                                                 pool_maxsize=1, pool_block=True))
            with self.lock:
                self.sessions.append(session)
            self.local.session = session
        return self.local.session

    def __call__(self, row, deadline_epoch):
        response = None; count = 0; header_bytes = 0; evidence = None
        try:
            remaining = deadline_epoch - time.time()
            require(remaining > 0, 'BATCH_EXPIRED')
            timeout = max(.001, min(20., remaining))
            selected = row['range']; length = selected['end'] - selected['start'] + 1
            response = self._session().get(row['url'], headers={
                'User-Agent': 'Project1-finite-parallel-GEFS/1.0',
                'Accept-Encoding': 'identity',
                'Range': f'bytes={selected["start"]}-{selected["end"]}',
                'If-Match': row['parent']['etag']}, stream=True,
                allow_redirects=False, timeout=(timeout, timeout))
            require(response.url == row['url'], 'RESPONSE_URL_CHANGED')
            raw_headers = response.raw.headers
            for name in ('Content-Length', 'Content-Range', 'ETag', 'Last-Modified'):
                require(len(raw_headers.getlist(name)) == 1, 'DUPLICATE_OR_MISSING_HEADER')
            headers = dict(response.headers)
            require(len(headers) <= 64
                    and len({k.lower() for k in headers}) == len(headers),
                    'HEADER_COUNT_OR_DUPLICATE_INVALID')
            header_bytes = 4096 + sum(len(k.encode('latin1')) + len(v.encode('latin1')) + 4
                                      for k, v in headers.items())
            require(header_bytes <= HEADER_RESERVE, 'HEADER_RESERVATION_EXCEEDED')
            evidence = dict(status=response.status_code, headers=headers, url=response.url)
            validate_response(row, response.status_code, headers)
            chunks = []
            while count < length:
                require(time.time() < deadline_epoch, 'BATCH_EXPIRED')
                block = response.raw.read(min(65536, length - count), decode_content=False)
                require(isinstance(block, bytes) and 0 < len(block) <= length - count,
                        'TRUNCATED_OR_OVERLONG_BODY')
                chunks.append(block); count += len(block)
            require(time.time() <= deadline_epoch, 'BATCH_EXPIRED')
            return dict(raw=b''.join(chunks), response=evidence,
                        observed_header_bytes=header_bytes)
        except BaseException:
            raise FetchFailure('HTTP_OR_PAYLOAD_FAILURE', body_bytes=count,
                               header_bytes=header_bytes, response=evidence) from None
        finally:
            if response is not None:
                response.close()
            if hasattr(self.local, 'session'):
                self.local.session.cookies.clear()

    def close(self):
        for session in self.sessions:
            session.close()


class Journal:
    def __init__(self, path):
        self.stream = Path(path).open('xb'); self.sequence = 0
        _sync_directory(Path(path).parent)

    def event(self, value):
        self.sequence += 1
        raw = canonical(dict(sequence=self.sequence, utc=stamp(), **value))
        require(len(raw) <= 64 * 1024 and self.stream.tell() + len(raw) <= MAX_JSON,
                'JOURNAL_CAP_EXCEEDED')
        self.stream.write(raw); self.stream.flush(); os.fsync(self.stream.fileno())

    def close(self):
        self.stream.close()


def _tree_usage(output):
    logical = allocated = files = 0
    for current, dirs, names in os.walk(output, followlinks=False):
        for name in dirs + names:
            path = Path(current) / name; info = path.lstat()
            require(not stat.S_ISLNK(info.st_mode)
                    and (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)),
                    'UNSAFE_OUTPUT_ENTRY')
            if stat.S_ISREG(info.st_mode):
                require(info.st_nlink == 1, 'OUTPUT_HARDLINK_REFUSED')
                logical += info.st_size; files += 1
            allocated += info.st_blocks * 512
    allocated += Path(output).lstat().st_blocks * 512
    return dict(logical_bytes=logical, allocated_bytes=allocated, files=files)


def _check_storage(batch, output, *, full=False):
    caps = batch['caps']
    # Reserve the entire still-possible batch allocation. Closed outputs are not
    # credited here; this conservative O(1) check avoids per-request tree scans.
    require(shutil.disk_usage(output).free >= caps.get('free_floor_bytes', 0)
            + caps['allocated_bytes'], 'FREE_SPACE_RESERVATION_FAILED')
    if full:
        usage = _tree_usage(output)
        require(all(usage[key] <= caps[key] for key in ('logical_bytes', 'allocated_bytes')),
                'OUTPUT_STORAGE_CAP_EXCEEDED')
        return usage


def _header_charge(headers):
    return 4096 + sum(len(k.encode('latin1')) + len(v.encode('latin1')) + 4
                      for k, v in headers.items())


def _outcome(row, result):
    raw, response = result['raw'], result['response']
    require(isinstance(raw, bytes), 'BODY_BYTES_REQUIRED')
    qualification.validate_response(row, response)
    validate_response(row, response['status'], response['headers'])
    require(response.get('url', row['url']) == row['url'], 'RESPONSE_URL_CHANGED')
    require(len(raw) == row['range']['end'] - row['range']['start'] + 1,
            'BODY_LENGTH_INVALID')
    headers = result['observed_header_bytes']
    require(type(headers) is int and headers == _header_charge(response['headers'])
            and 0 < headers <= HEADER_RESERVE, 'HEADER_CHARGE_INVALID')
    return dict(event='outcome', field_id=row['field_id'], success=True,
                observed_body_bytes=len(raw), observed_header_bytes=headers,
                body_sha256=hashlib.sha256(raw).hexdigest(), response=response,
                body_uncertain_bytes=0, header_uncertain_bytes=0)


def run_batch(batch, output, workers, *, fetcher=None, decoder=None, guard=None):
    """Run one new batch. A HOLD is immutable evidence, never a resumable queue.

    ``fetcher(row, deadline_epoch)`` returns literal raw bytes, response evidence
    and ``observed_header_bytes``. ``decoder`` supplies qualify_field and
    aggregate_days. Injected transports/decoders are for offline qualification.
    External finite-resource guards receive ``incoming=<selected length>``.
    A process owner must enforce the wall deadline if a third-party transport
    disregards socket timeouts; no automatic retry/restart is implemented here.
    """
    rows = validate_batch(batch, workers)
    output = Path(output).absolute()
    require(output.parent.resolve() == output.parent and output.parent.is_dir(),
            'UNSAFE_OUTPUT_PARENT')
    output.mkdir(mode=0o700, exist_ok=False)
    _sync_directory(output.parent)
    (output / 'native').mkdir(); (output / 'qualified').mkdir()
    _check_storage(batch, output, full=True)
    write_new(output / 'batch.json', canonical(batch))
    effective_deadline = min(batch['deadline_epoch'], time.time() + batch['caps']['wall_seconds'])
    write_new(output / 'batch.start.json', canonical(dict(
        kind='gefs_parallel_native_start_v1', batch_digest=digest(batch),
        batch_id=batch['batch_id'], site=batch['site'], workers=workers,
        pid=os.getpid(), started_utc=stamp(), deadline_epoch=effective_deadline, **FLAGS)))
    journal = Journal(output / 'requests.jsonl')
    decoder = decoder or qualification
    owned = fetcher is None; fetcher = fetcher or HTTPFetcher()
    pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix='gefs-range')
    pending = {}; cursor = 0; stopped = False; decoded = []
    started = time.monotonic()
    try:
        while pending or (cursor < len(rows) and not stopped):
            while not stopped and cursor < len(rows) and len(pending) < workers:
                row = rows[cursor]
                try:
                    require(time.time() < effective_deadline, 'BATCH_EXPIRED')
                    _check_storage(batch, output)
                    length = row['range']['end'] - row['range']['start'] + 1
                    if guard is not None:
                        guard(incoming=length)
                    journal.event(dict(event='intent', field_id=row['field_id'], method='GET',
                        url=row['url'], range=row['range'], parent=row['parent'],
                        field_digest=digest(row), reserved_body_bytes=length,
                        reserved_header_bytes=HEADER_RESERVE))
                    cursor += 1
                    pending[pool.submit(fetcher, row, effective_deadline)] = row
                except BaseException:
                    stopped = True
                    journal.event(dict(event='stop', category='ASSIGNMENT_OR_RESOURCE_FAILURE'))
            if not pending:
                break
            completed, _ = wait(pending, timeout=.25, return_when=FIRST_COMPLETED)
            for future in completed:
                row = pending.pop(future)
                try:
                    result = future.result()
                    event = _outcome(row, result)
                    journal.event(event)
                except BaseException as error:
                    stopped = True
                    # Full uncertain exposure is retained. Observed partial bytes
                    # corroborate progress and are not added to that exposure.
                    observed_body = getattr(error, 'body_bytes', 0)
                    observed_header = getattr(error, 'header_bytes', 0)
                    length = row['range']['end'] - row['range']['start'] + 1
                    journal.event(dict(event='outcome', field_id=row['field_id'], success=False,
                        category='HTTP_OR_PAYLOAD_FAILURE',
                        observed_body_bytes=max(0, min(length, observed_body)),
                        observed_header_bytes=max(0, min(HEADER_RESERVE, observed_header)),
                        body_uncertain_bytes=length, header_uncertain_bytes=HEADER_RESERVE))
                    continue
                try:
                    raw = result['raw']
                    write_new(output / 'native' / (row['field_id'] + '.grib2'), raw)
                    record = decoder.qualify_field(raw, row, response=result['response'])
                    encoded = canonical(record)
                    require(len(encoded) <= 24 * 1024, 'QUALIFIED_RECORD_CAP_EXCEEDED')
                    write_new(output / 'qualified' / (row['field_id'] + '.json'), encoded)
                    journal.event(dict(event='published', field_id=row['field_id'],
                                       qualified_sha256=hashlib.sha256(encoded).hexdigest()))
                    decoded.append(record)
                except BaseException:
                    stopped = True
                    journal.event(dict(event='stop', category='QUALIFICATION_OR_PUBLICATION_FAILURE'))
            if time.time() >= effective_deadline:
                stopped = True
        if not stopped and cursor == len(rows):
            daily = decoder.aggregate_days(decoded)
            raw = canonical(daily)
            require(len(raw) <= len(rows) * 4096, 'DAILY_RECORD_CAP_EXCEEDED')
            write_new(output / 'daily.json', raw)
    except BaseException:
        stopped = True
        journal.event(dict(event='stop', category='COORDINATOR_FAILURE'))
    finally:
        # Do not cancel or retry assigned work: drain every bounded request so
        # every durably recorded intent can receive its actual outcome.
        pool.shutdown(wait=True)
        if owned:
            fetcher.close()
        journal.close()
    try:
        result = audit_batch(batch, output, decoder=decoder)
    except BaseException:
        result = dict(status='HOLD', category='INDEPENDENT_REPLAY_FAILURE',
                      requests=cursor, qualified_fields=len(decoded),
                      remaining_fields=len(rows) - len(decoded), **FLAGS)
    result.update(batch_id=batch['batch_id'], site=batch['site'], workers=workers,
                  elapsed_seconds=time.monotonic() - started, closed_utc=stamp())
    require(len(canonical(result)) <= 64 * 1024, 'FINAL_RECORD_CAP_EXCEEDED')
    write_new(output / 'batch.final.json', canonical(result))
    return result


def audit_batch(batch, output, *, decoder=None):
    """Offline replay of durable intents/outcomes, bytes, native decode and days."""
    rows = validate_batch(batch, check_deadline=False)
    output = Path(output).absolute(); decoder = decoder or qualification
    require(read_json(output / 'batch.json') == batch, 'BATCH_BINDING_CHANGED')
    start = read_json(output / 'batch.start.json')
    require(start['batch_digest'] == digest(batch) and start['batch_id'] == batch['batch_id']
            and start['site'] == batch['site']
            and type(start['workers']) is int
            and 1 <= start['workers'] <= batch['caps']['maximum_workers'], 'START_BINDING_CHANGED')
    byid = {row['field_id']: row for row in rows}
    intents = {}; outcomes = {}; published = {}; stops = 0; active = set(); peak = 0
    raw = bound_bytes(output / 'requests.jsonl')
    require(not raw or raw.endswith(b'\n'), 'TORN_JOURNAL')
    events = [parse_json(line) for line in raw.splitlines()]
    for sequence, event in enumerate(events, 1):
        require(event['sequence'] == sequence, 'JOURNAL_SEQUENCE_CHANGED')
        kind = event['event']
        if kind == 'stop':
            require(event['category'] in ('ASSIGNMENT_OR_RESOURCE_FAILURE',
                'QUALIFICATION_OR_PUBLICATION_FAILURE', 'COORDINATOR_FAILURE'), 'STOP_CATEGORY_CHANGED')
            stops += 1; continue
        key = event['field_id']; require(key in byid, 'UNASSIGNED_JOURNAL_FIELD')
        row = byid[key]; length = row['range']['end'] - row['range']['start'] + 1
        if kind == 'intent':
            require(key not in intents and event['method'] == 'GET'
                    and event['url'] == row['url'] and event['range'] == row['range']
                    and event['parent'] == row['parent'] and event['field_digest'] == digest(row)
                    and event['reserved_body_bytes'] == length
                    and event['reserved_header_bytes'] == HEADER_RESERVE, 'INTENT_BINDING_CHANGED')
            intents[key] = event; active.add(key); peak = max(peak, len(active))
            require(peak <= start['workers'], 'CONCURRENCY_CAP_EXCEEDED')
        elif kind == 'outcome':
            require(key in intents and key not in outcomes and key in active, 'OUTCOME_ORDER_CHANGED')
            require(type(event['success']) is bool, 'OUTCOME_STATUS_INVALID')
            for name, maximum in [('observed_body_bytes', length),
                                  ('observed_header_bytes', HEADER_RESERVE)]:
                require(type(event[name]) is int and 0 <= event[name] <= maximum,
                        'OBSERVED_EXPOSURE_INVALID')
            if event['success']:
                qualification.validate_response(row, event['response'])
                validate_response(row, event['response']['status'], event['response']['headers'])
                require(event['response'].get('url', row['url']) == row['url']
                        and event['observed_body_bytes'] == length
                        and event['observed_header_bytes'] == _header_charge(event['response']['headers'])
                        and event['body_uncertain_bytes'] == event['header_uncertain_bytes'] == 0
                        and re.fullmatch(r'[0-9a-f]{64}', event['body_sha256']), 'SUCCESS_BINDING_CHANGED')
            else:
                require(event['category'] == 'HTTP_OR_PAYLOAD_FAILURE'
                        and event['body_uncertain_bytes'] == length
                        and event['header_uncertain_bytes'] == HEADER_RESERVE,
                        'FAILURE_EXPOSURE_CHANGED')
            outcomes[key] = event; active.remove(key)
        elif kind == 'published':
            require(key in outcomes and outcomes[key]['success']
                    and key not in published, 'PUBLICATION_ORDER_CHANGED')
            published[key] = event
        else:
            require(False, 'UNKNOWN_JOURNAL_EVENT')
    records = []
    for key, event in outcomes.items():
        if not event['success']:
            continue
        native = output / 'native' / (key + '.grib2')
        if key not in published:
            if native.exists():
                data = bound_bytes(native, qualification.MAX_MESSAGE_BYTES)
                require(hashlib.sha256(data).hexdigest() == event['body_sha256']
                        and len(data) == event['observed_body_bytes'], 'UNPUBLISHED_NATIVE_CHANGED')
            continue
        data = bound_bytes(native, qualification.MAX_MESSAGE_BYTES)
        require(hashlib.sha256(data).hexdigest() == event['body_sha256']
                and len(data) == event['observed_body_bytes'], 'NATIVE_BYTES_CHANGED')
        actual = decoder.qualify_field(data, byid[key], response=event['response'])
        saved = bound_bytes(output / 'qualified' / (key + '.json'), 24 * 1024)
        require(hashlib.sha256(saved).hexdigest() == published[key]['qualified_sha256']
                and parse_json(saved) == actual, 'QUALIFIED_RECORD_CHANGED')
        records.append(actual)
    complete = len(published) == len(rows) and len(outcomes) == len(rows) and not stops and not active
    if complete:
        require(read_json(output / 'daily.json') == decoder.aggregate_days(records),
                'DAILY_VALUES_CHANGED')
    expected = {'batch.json', 'batch.start.json', 'requests.jsonl'}
    expected.update('native/' + key + '.grib2' for key, out in outcomes.items()
                    if out['success'] and (output / 'native' / (key + '.grib2')).exists())
    expected.update('qualified/' + key + '.json' for key in published)
    for name in ('daily.json', 'batch.final.json'):
        if (output / name).exists(): expected.add(name)
    actual_files = {str(path.relative_to(output)) for path in output.rglob('*') if path.is_file()}
    require(actual_files == expected, 'UNEXPECTED_OUTPUT_FILES')
    usage = _tree_usage(output)
    require(all(usage[key] <= batch['caps'][key] for key in ('logical_bytes', 'allocated_bytes')),
            'OUTPUT_STORAGE_CAP_EXCEEDED')
    body = header = uncertain_body = uncertain_header = 0
    for key, intent in intents.items():
        out = outcomes.get(key)
        if out is None or not out['success']:
            body += intent['reserved_body_bytes']; header += HEADER_RESERVE
            uncertain_body += intent['reserved_body_bytes']; uncertain_header += HEADER_RESERVE
        else:
            body += out['observed_body_bytes']; header += HEADER_RESERVE
    require(len(intents) <= batch['caps']['requests'] and body <= batch['caps']['body_bytes']
            and header <= batch['caps']['header_bytes'], 'REPLAY_BUDGET_EXCEEDED')
    result = dict(kind='gefs_parallel_native_batch_result_v1',
        status='PASS_TECHNICAL_NATIVE_BATCH' if complete else 'HOLD',
        category='COMPLETE_OFFLINE_REPLAY' if complete else 'INCOMPLETE_OR_FAILED_BATCH',
        batch_digest=digest(batch), requests=len(intents), completed=len(outcomes),
        qualified_fields=len(published), remaining_fields=len(rows) - len(published),
        peak_in_flight=peak, body_reserved_or_observed_bytes=body,
        header_reserved_or_observed_bytes=header,
        conservative_header_charging='full_parser_reservation_per_issued_request',
        parsed_header_diagnostic_bytes=sum(out['observed_header_bytes']
                                           for out in outcomes.values()),
        uncertain_body_bytes=uncertain_body,
        uncertain_header_bytes=uncertain_header, daily_count=len(records) // 16 if complete else 0,
        output_usage=usage, **FLAGS)
    final_path = output / 'batch.final.json'
    if final_path.exists():
        final = read_json(final_path)
        for key, value in result.items():
            if key != 'output_usage':
                require(final.get(key) == value, 'FINAL_RECEIPT_CHANGED')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--workers', required=True, type=int)
    parser.add_argument('--audit-only', action='store_true')
    args = parser.parse_args()
    try:
        batch = read_json(args.batch)
        result = (audit_batch(batch, args.output) if args.audit_only
                  else run_batch(batch, args.output, args.workers))
        print(json.dumps({key: result[key] for key in
                         ('status', 'requests', 'qualified_fields', 'remaining_fields')}, sort_keys=True))
        return 0 if result['status'] == 'PASS_TECHNICAL_NATIVE_BATCH' else 2
    except BaseException:
        print(json.dumps(dict(status='HOLD', category='PARALLEL_NATIVE_ENTRY_REFUSED')))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
