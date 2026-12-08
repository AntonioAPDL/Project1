#!/usr/bin/env python3
"""One bounded, durable GDEX subset submission per exact control body.

The existing GET/HEAD collector remains unchanged. This recorder uses its
authoritative ledger and selected B/C allowance, with the actual POST-body hash in the
transport identity. No automatic retry or default credential reader exists.
"""
from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import time
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, build_opener

import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access

URL = 'https://gdex.ucar.edu/api/submit/'
CAP = access.BODY_CAP
CONTROL_CAP = 65536
HEADERS = {'Accept': 'application/json', 'Accept-Encoding': 'identity',
           'Content-Type': 'application/json'}


def submission_descriptor(control, token):
    """Return the exact secret-free descriptor and canonical wire body."""
    if (not isinstance(token, str) or not 1 <= len(token) <= 4096
            or any(not 33 <= ord(char) <= 126 for char in token)):
        raise access.SafeMetadataError('subset_private_token_required')
    if not isinstance(control, dict) or not control:
        raise access.SafeMetadataError('subset_control_object_required')
    try:
        raw = capture.canonical(control)
    except (TypeError, ValueError):
        raise access.SafeMetadataError('subset_control_json_invalid') from None
    if len(raw) > CONTROL_CAP:
        raise access.SafeMetadataError('subset_control_body_allowance_refused')
    access.SecretGuard(token).json_body(raw)
    digest = capture.sha(raw)
    identity = {'method': 'POST', 'url': URL,
        'headers': {key.lower(): value for key, value in HEADERS.items()},
        'request_body_sha256': digest}
    task = {'id': 'gdex_submit_' + digest, 'method': 'POST', 'url': URL,
        'category': 'metadata', 'metadata_only': True, 'expected_status': 200,
        'max_body_bytes': CAP, 'timeout_seconds': 30, 'headers': HEADERS,
        'request_body_sha256': digest, 'request_body_bytes': len(raw)}
    return task, identity, raw


def qualify_submission_response(parsed):
    """Require explicit success and exactly one usable request identifier."""
    if not isinstance(parsed, dict):
        raise access.SafeMetadataError('subset_application_success_not_established')
    current = 'http_response' in parsed or 'error_messages' in parsed
    if current:
        if ('https_response' in parsed or 'result' in parsed or 'messages' in parsed
                or parsed.get('status') != 'ok' or type(parsed.get('http_response')) is not int
                or parsed['http_response'] != 200 or parsed.get('error_messages') != []):
            raise access.SafeMetadataError('subset_application_success_not_established')
    elif (type(parsed.get('https_response')) is not int or parsed['https_response'] != 200
            or ('status' in parsed and parsed['status'] != 'ok')
            or ('messages' in parsed and parsed['messages'] not in ([], None))):
        raise access.SafeMetadataError('subset_application_success_not_established')
    wrappers = [name for name in ('data', 'result') if name in parsed]
    if len(wrappers) != 1 or not isinstance(parsed[wrappers[0]], dict):
        raise access.SafeMetadataError('subset_application_wrapper_unqualified')
    result = parsed[wrappers[0]]
    value = result.get('request_id')
    if type(value) is int:
        value = str(value)
    if not isinstance(value, str) or not re.fullmatch('[1-9][0-9]{0,19}', value):
        raise access.SafeMetadataError('subset_request_identifier_unqualified')
    if 'request_index' in result and str(result['request_index']) != value:
        raise access.SafeMetadataError('subset_request_identifier_conflict')
    return value


def _result(collector, task, key, raw, token, row, *, reused, accounting):
    cache = row.get('cache')
    parsed, request_id, reason = None, None, None
    body = None
    if cache:
        path = Path(cache['path'])
        actual = access.verify({name: cache[name] for name in ('path', 'bytes', 'sha256')})
        if path.resolve().parent != collector.root / 'responses':
            raise access.SafeMetadataError('subset_response_namespace_mismatch')
        parsed = access.SecretGuard(token).json_body(path.read_bytes())
        body = actual
        try:
            request_id = qualify_submission_response(parsed)
        except access.SafeMetadataError as error:
            reason = str(error)
    latest = row['attempt_records'][-1]
    return {'kind': 'gdex_cfs_subset_submission', 'url': URL, 'request_key': key,
        'package': latest['package'],
        'request_body_sha256': task['request_body_sha256'], 'request_body_bytes': len(raw),
        'transport_complete': bool(cache), 'application_qualified': request_id is not None,
        'request_id': request_id, 'safe_response': parsed, 'body': body,
        'safe_failure_code': reason or (latest.get('error') or {}).get('message'),
        'http_status': latest.get('http_status'), 'previous_success_reused_without_request': reused,
        'new_requests': 0 if reused else 1,
        'charged_bytes': 0 if reused else latest['charged_bytes'],
        'observed_bytes': 0 if reused else latest.get('observed_bytes', 0),
        'authenticated_request_sent': not reused,
        # An accepted user-specific POST is stronger evidence than public
        # dataset metadata. Cache inspection does not validate a new token.
        'authenticated_access_established': request_id is not None and not reused,
        'wire_accounting': accounting, 'cumulative_resources': collector.summary(),
        'source_adopted': False, 'native_downloaded': False, 'model_fits_started': 0}


def submit_once(collector, control, token, wire=None, *, package='C'):
    """Submit once; retain safe JSON independently from application success.

    Unknown/cancelled wire outcomes consume the exact POST key permanently.
    A complete safe transport response can be inspected again without a GET
    or POST. Submission authorization and scientific selector validation are
    owned by the caller's frozen plan; this function supplies no such policy.
    """
    if package not in ('B', 'C'):
        raise access.SafeMetadataError('subset_submission_package_not_authorized')
    task, identity, raw = submission_descriptor(control, token)
    expected = dict(capture.POLICY, C=capture.PACKAGE_C_POLICY)
    if capture.validate_policy(collector.policy) != expected:
        raise access.SafeMetadataError('subset_explicit_C_policy_required')
    key, descriptor = capture.sha(capture.canonical(identity)), capture.sha(capture.canonical(task))
    phase = 'submit_' + task['request_body_sha256']
    accounting = {'wire_requests': 0, 'wire_observed_bytes': 0, 'application_stop_code': None}
    opener = wire or build_opener(capture.NoRedirect()).open
    host = 'gdex.ucar.edu'
    with (collector.root / 'operation.lock').open('a+') as operation:
        fcntl.flock(operation, fcntl.LOCK_SH)
        with (collector.root / 'host_locks' / (capture.sha(host.encode()) + '.lock')).open('a+') as host_lock:
            fcntl.flock(host_lock, fcntl.LOCK_EX)
            with collector._state() as state:
                old = state['requests'].get(key)
                if old and old.get('cache'):
                    cached = json.loads(json.dumps(old))
                else:
                    cached = None
                    if old and old.get('lifetime_attempts', 0):
                        raise access.SafeMetadataError('subset_submission_attempt_already_used')
                if not cached and state['hosts'].get(host, {}).get('blocked'):
                    raise access.SafeMetadataError('subset_service_closed')
                last_started = state['hosts'].get(host, {}).get('last_started', 0)
            if cached:
                return _result(collector, task, key, raw, token, cached, reused=True, accounting=accounting)
            delay = max(0, min(collector.pace_seconds, collector.pace_seconds - (time.time() - last_started)))
            if delay:
                time.sleep(delay)
            if shutil.disk_usage(collector.root).free < capture.MINIMUM_FREE_BYTES:
                raise access.SafeMetadataError('subset_free_space_reserve')
            snapshot = collector.snapshot()
            packages = {row['package'] for row in snapshot['manifests'].values()} | {package}
            retained = sum(path.stat().st_size for path in collector.root.parent.rglob('*') if path.is_file())
            if retained + CAP > sum(collector.policy[name]['retained_bytes'] for name in packages):
                raise access.SafeMetadataError('subset_retained_output_allowance')
            path = collector.root / 'responses' / (key + '.attempt0001.response')
            if path.exists():
                raise access.SafeMetadataError('subset_attempt_evidence_already_exists')
            with collector._state() as state:
                budget = state['packages'][package]
                logical = set(budget['logical_keys']) | {key}
                if (len(logical) > collector.policy[package]['logical_requests']
                        or budget['attempts'] >= collector.policy[package]['attempts']
                        or budget['charged_bytes'] + budget['reserved_bytes'] + CAP > collector.policy[package]['bytes']
                        or state['active'] >= 2 or budget['active'] >= collector.policy[package]['workers']):
                    raise access.SafeMetadataError('subset_' + package + '_resource_allowance')
                if state['hosts'].get(host, {}).get('blocked'):
                    raise access.SafeMetadataError('subset_service_closed')
                if state['requests'].get(key, {}).get('lifetime_attempts', 0):
                    raise access.SafeMetadataError('subset_submission_attempt_already_used')
                record = {'package': package, 'policy': package, 'tasks': [task]}
                if phase in state['manifests'] and state['manifests'][phase] != record:
                    raise access.SafeMetadataError('subset_registered_manifest_changed')
                state['manifests'][phase] = record
                state['registered'][descriptor] = {'package': package, 'phase': phase, 'key': key, 'task': task}
                budget['logical_keys'] = sorted(logical)
                state['requests'][key] = {'identity': identity, 'lifetime_attempts': 1, 'prior_attempts': 0,
                    'cache': None, 'attempt_records': [{'attempt': 1, 'status': 'inflight', 'package': package,
                        'phase': phase, 'task': task, 'host': host, 'reserved_bytes': CAP,
                        'observed_bytes': 0, 'started_at_utc': capture.now(), 'pid': os.getpid()}]}
                for target in (state, budget):
                    target['attempts'] += 1
                    target['active'] += 1
                    target['reserved_bytes'] += CAP
                state['hosts'].setdefault(host, {'blocked': False})['last_started'] = time.time()
            response_headers, chunks, count, reading = {}, [], 0, False
            status, failure, cancelled = None, None, False
            accounting['wire_requests'] = 1
            try:
                request = Request(URL + '?token=' + quote(token, safe=''), data=raw,
                    method='POST', headers=HEADERS)
                try:
                    response = opener(request, timeout=30)
                except HTTPError as error:
                    response = error
                except BaseException as error:
                    # Delivery and any internal opener consumption are unknown.
                    # The POST key is still spent and its full reserve charged.
                    reading = True
                    raise access._safe_exception(error) from None
                with access.SafeResponse(response, access.SecretGuard(token), accounting, URL) as safe:
                    status, response_headers = safe.status, safe.headers
                    if status != 200:
                        raise access.SafeMetadataError('subset_http_' + str(status))
                    length = capture._validate_response_headers(task, status, response_headers)
                    goal = CAP if length is None else length
                    while count < goal:
                        reading = True
                        chunk = safe.read(min(65536, goal - count))
                        if not chunk:
                            reading = False
                            break
                        if len(chunk) > min(65536, goal - count):
                            raise access.SafeMetadataError('subset_response_bound_refused')
                        chunks.append(chunk)
                        count += len(chunk)
                        reading = False
                    if (length is not None and count != length) or (length is None and count == CAP):
                        raise access.SafeMetadataError('subset_response_truncated_or_cap_limited')
            except BaseException as error:
                cancelled = isinstance(error, (KeyboardInterrupt, SystemExit))
                safe_error = error if isinstance(error, access.SafeMetadataError) else access._safe_exception(error)
                message = str(safe_error)
                failure = {'type': 'KeyboardInterrupt' if cancelled else 'SafeMetadataError',
                    'message': message if re.fullmatch('[a-z0-9_]+', message) else 'subset_submission_interrupted'}
            body = b''.join(chunks)
            with path.open('xb') as stream:
                stream.write(body)
                stream.flush()
                os.fsync(stream.fileno())
            charged = CAP if reading else count
            with collector._state() as state:
                row, budget = state['requests'][key], state['packages'][package]
                row['attempt_records'][-1].update(status='failed' if failure else 'complete',
                    observed_bytes=count, charged_bytes=charged, headers=response_headers,
                    http_status=status, error=failure, path=str(path), bytes=len(body),
                    sha256=capture.sha(body), finished_at_utc=capture.now())
                for target in (state, budget):
                    target['active'] -= 1
                    target['reserved_bytes'] -= CAP
                    target['charged_bytes'] += charged
                    target['observed_bytes'] += count
                if status == 429 or accounting['application_stop_code'] == 429:
                    state['hosts'][host].update(blocked=True,
                        reason='subset_submission_HTTP_or_application_429', last_failure_utc=capture.now())
                if not failure:
                    row['cache'] = {'path': str(path), 'bytes': len(body), 'sha256': capture.sha(body),
                        'headers': response_headers, 'http_status': status, 'imported': False}
                final_row = json.loads(json.dumps(row))
            if cancelled:
                raise KeyboardInterrupt('subset_submission_interrupted') from None
            return _result(collector, task, key, raw, token, final_row, reused=False, accounting=accounting)
