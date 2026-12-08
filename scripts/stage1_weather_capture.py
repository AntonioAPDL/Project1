#!/usr/bin/env python3
"""Bounded, resumable capture for the fixed Stage 1 weather qualification.

No automatic redirects, archive expansion, or model fitting. Every request is
registered before it starts; retained responses are immutable and hash checked.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

LIMITS = {'total_bytes': 100_000_000, 'metadata': 10_000_000,
          'era': 10_000_000, 'gefs': 65_000_000, 'requests': 1200,
          'attempts_per_request': 2, 'retained_bytes': 1024**3,
          'free_bytes': 20 * 1024**3, 'workers': 2}
HOSTS = {'tds.gdex.ucar.edu', 'gdex.ucar.edu', 'noaa-gefs-pds.s3.amazonaws.com',
         'www.ncei.noaa.gov', 'www.nco.ncep.noaa.gov', 'confluence.ecmwf.int',
         'www.ecmwf.int', 'www.cpc.ncep.noaa.gov'}


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def write_json(path, value):
    path = Path(path)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_bytes(canonical(value))
    tmp.replace(path)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class CaptureError(RuntimeError):
    pass


class BoundedCapture:
    def __init__(self, root, *, opener=None, pace_seconds=1.0):
        self.root = Path(root).resolve()
        if not any(p.endswith('_runtime') for p in self.root.parts[:-1]):
            raise ValueError('Capture must use a separate runtime directory')
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / 'responses').mkdir(exist_ok=True)
        self.opener = opener or build_opener(NoRedirect()).open
        self.pace_seconds = pace_seconds
        self.local_lock = threading.RLock()
        self.source_locks = {x: threading.Lock() for x in ('metadata', 'era', 'gefs')}
        with self.state() as state:
            if not state:
                state.update(schema_version=1, kind='stage1_weather_bounded_capture',
                             limits=LIMITS, started_at_utc=now(), attempts=0,
                             charged_bytes=0, observed_bytes=0, reserved_bytes=0,
                             category_charged={x: 0 for x in self.source_locks},
                             category_reserved={x: 0 for x in self.source_locks},
                             active=0, requests={}, source_last_started={})
            if state['limits'] != LIMITS:
                raise CaptureError('Frozen capture limits differ')

    @contextmanager
    def state(self):
        with self.local_lock, (self.root / 'state.lock').open('a+') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            path = self.root / 'state.json'
            state = json.loads(path.read_text()) if path.exists() else {}
            yield state
            write_json(path, state)
            fcntl.flock(lock, fcntl.LOCK_UN)

    def event(self, value):
        with self.local_lock, (self.root / 'ledger.jsonl').open('ab') as stream:
            stream.write(canonical({'at_utc': now(), **value}))
            stream.flush()

    def summary(self):
        with self.state() as state:
            return json.loads(json.dumps(state))

    def response_path(self, task):
        ident = sha(canonical(dict(task)))
        with self.state() as state:
            record = state['requests'].get(ident, {})
            if record.get('status') != 'complete':
                raise CaptureError('No complete retained response for this task')
            path = self.root / record['body_path']
            raw = path.read_bytes()
            if len(raw) != record['bytes'] or sha(raw) != record['sha256']:
                raise CaptureError('Retained response identity changed')
            return path

    def fetch(self, task):
        task = dict(task)
        category = task.get('category', 'metadata')
        if category not in self.source_locks:
            raise ValueError('Unknown source-response allocation')
        parsed = urlparse(task['url'])
        if parsed.scheme != 'https' or parsed.netloc not in HOSTS or parsed.fragment:
            raise ValueError('URL is outside the declared public source hosts')
        if parsed.username or parsed.password:
            raise ValueError('Credentials are forbidden in public capture URLs')
        maximum = task['max_body_bytes']
        if type(maximum) is not int or not 0 < maximum <= 4 * 1024**2:
            raise ValueError('Invalid per-response cap')
        ident = sha(canonical(task))
        with self.source_locks[category], (self.root / (category + '.lock')).open('a+') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            return self._fetch(task, category, maximum, ident)

    def _fetch(self, task, category, maximum, ident):
        with self.state() as state:
            old = state['requests'].get(ident)
            if old and old.get('status') == 'complete':
                path = self.root / old['body_path']
                body = path.read_bytes()
                if len(body) != old['bytes'] or sha(body) != old['sha256']:
                    raise CaptureError('Retained response identity changed')
                self.event({'event': 'cache_reuse', 'request_id': ident})
                return body, old['headers']
            if old and old.get('status') == 'inflight':
                raise CaptureError('Unresolved inflight reservation requires explicit reconciliation')
            if old and old.get('attempts', 0) >= LIMITS['attempts_per_request']:
                raise CaptureError('Per-request attempt ceiling reached')
            wait = max(0, self.pace_seconds - (time.time() - state['source_last_started'].get(category, 0)))
        if wait:
            time.sleep(wait)
        if shutil.disk_usage(self.root).free < LIMITS['free_bytes']:
            raise CaptureError('Free-space reserve reached')
        retained = sum(p.stat().st_size for p in self.root.rglob('*') if p.is_file())
        if retained + maximum > LIMITS['retained_bytes']:
            raise CaptureError('Retained-output cap reached')
        with self.state() as state:
            if state['attempts'] >= LIMITS['requests'] or state['active'] >= LIMITS['workers']:
                raise CaptureError('Request or concurrency ceiling reached')
            if state['charged_bytes'] + state['reserved_bytes'] + maximum > LIMITS['total_bytes']:
                raise CaptureError('Total response-body allowance reached')
            if state['category_charged'][category] + state['category_reserved'][category] + maximum > LIMITS[category]:
                raise CaptureError('Category response-body allowance reached')
            attempts = state['requests'].get(ident, {}).get('attempts', 0) + 1
            state['requests'][ident] = {'task': task, 'status': 'inflight', 'attempts': attempts}
            state['attempts'] += 1
            state['active'] += 1
            state['reserved_bytes'] += maximum
            state['category_reserved'][category] += maximum
            state['source_last_started'][category] = time.time()
        self.event({'event': 'request', 'request_id': ident, 'attempt': attempts,
                    'task': task, 'reserved_bytes': maximum})
        headers = {'User-Agent': 'Project1-Stage1-weather-qualification/1.0',
                   'Accept-Encoding': 'identity', **task.get('headers', {})}
        response_headers, chunks, count, reading, uncertain = {}, [], 0, False, False
        outcome, error, status = 'failed', None, None
        try:
            try:
                response = self.opener(Request(task['url'], headers=headers), timeout=30)
            except HTTPError as exc:
                response = exc
            with response:
                status = response.status
                response_headers = {key: response.headers.get(key) for key in (
                    'Content-Length', 'Content-Type', 'Content-Range', 'Content-Encoding',
                    'ETag', 'Last-Modified', 'Date', 'Location', 'Retry-After')}
                self.event({'event': 'headers', 'request_id': ident,
                            'status': status, 'headers': response_headers})
                if status != task.get('expected_status', 200):
                    raise CaptureError('Unexpected HTTP status ' + str(status))
                if response_headers['Content-Encoding'] not in (None, '', 'identity'):
                    raise CaptureError('Unexpected response encoding')
                declared = response_headers['Content-Length']
                length = int(declared) if declared and declared.isdecimal() else None
                if length is not None and (length <= 0 or length > maximum):
                    raise CaptureError('Declared body exceeds the response cap')
                expected_range = task.get('headers', {}).get('Range')
                if expected_range:
                    prefix = expected_range.replace('=', ' ') + '/'
                    observed = response_headers['Content-Range'] or ''
                    if not observed.startswith(prefix):
                        raise CaptureError('Exact requested byte range was not honored')
                    start, end = map(int, expected_range.split('=')[1].split('-'))
                    if length != end - start + 1:
                        raise CaptureError('Exact-range length mismatch')
                # Known lengths can reach the cap exactly. Unknown lengths must
                # terminate below it; never read one extra uncharged byte.
                goal = maximum if length is None else length
                while count < goal:
                    reading = True
                    try:
                        chunk = response.read(min(65536, goal - count))
                    except BaseException:
                        uncertain = True
                        raise
                    if not chunk:
                        reading = False
                        break
                    if count + len(chunk) > goal:
                        uncertain = True
                        raise CaptureError('Reader exceeded requested byte count')
                    chunks.append(chunk)
                    count += len(chunk)
                    reading = False
                if (length is not None and count != length) or (length is None and count == maximum):
                    raise CaptureError('Truncated or cap-limited response')
                outcome = 'complete'
        except BaseException as exc:
            uncertain = uncertain or reading
            error = {'type': type(exc).__name__, 'message': str(exc)}
        body = b''.join(chunks)
        path = self.root / 'responses' / (ident + '.response')
        if body:
            if path.exists() and path.read_bytes() != body:
                path = path.with_name(ident + '.attempt' + str(attempts) + '.response')
            path.write_bytes(body)
        charged = maximum if uncertain else count
        with self.state() as state:
            state['active'] -= 1
            state['reserved_bytes'] -= maximum
            state['category_reserved'][category] -= maximum
            state['charged_bytes'] += charged
            state['observed_bytes'] += count
            state['category_charged'][category] += charged
            state['requests'][ident].update(status=outcome, bytes=count,
                charged_bytes=charged, sha256=sha(body), body_path=str(path.relative_to(self.root)),
                headers=response_headers, http_status=status, error=error, finished_at_utc=now())
        self.event({'event': outcome, 'request_id': ident, 'bytes': count,
                    'charged_bytes': charged, 'error': error})
        if outcome != 'complete':
            raise CaptureError(str(error))
        return body, response_headers
