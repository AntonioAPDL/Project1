#!/usr/bin/env python3
"""Bounded metadata for one already-submitted GDEX request; never download files.

The caller supplies the actual request index returned by its separately scoped
submission. A second status observation requires an explicit refresh of a
verified pending first observation, retaining the original cache and attempts.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import Request, build_opener

import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access

BODY_CAP = access.BODY_CAP
OPERATIONS = ('status', 'get_req_files')
PENDING = frozenset({'Pending', 'Queued', 'Queued for Processing', 'Submitted', 'Processing', 'Running'})
TERMINAL = frozenset({'Completed', 'Failed', 'Error', 'Cancelled', 'Purged'})
# Reserve one EOF-sentinel byte within the collector's response ceiling.
MAXIMUM_FILE_BYTES = capture.MAXIMUM_RESPONSE_BYTES - 1
MAXIMUM_TOTAL_BYTES = 8 * 1024**2


def refuse(reason):
    raise access.SafeMetadataError(reason)


def request_index(value):
    if type(value) not in (str, int) or not re.fullmatch(r'[0-9]{1,12}', str(value)):
        refuse('job_request_index_invalid')
    return str(value)


def task(operation, request_id):
    index = request_index(request_id)
    if operation not in OPERATIONS: refuse('job_operation_unregistered')
    return {'id': 'cfs_job_'+operation+'_'+index, 'method': 'GET',
            'url': 'https://gdex.ucar.edu/api/'+operation+'/'+index+'/',
            'category': 'metadata', 'metadata_only': True, 'expected_status': 200,
            'max_body_bytes': BODY_CAP, 'timeout_seconds': 30,
            'headers': {'Accept': 'application/json', 'Accept-Encoding': 'identity'}}


def identity_name(value, index):
    # The exact identity is supplied by status metadata, not guessed from the
    # account name. It must form one safe directory component for this index.
    if (not isinstance(value, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,95}', value)
            or not value.endswith(index)):
        refuse('job_identity_invalid')
    return value


def qualify_envelope(payload, operation, request_id, job_identity=None):
    index = request_index(request_id)
    if operation not in OPERATIONS: refuse('job_operation_unregistered')
    if not isinstance(payload, dict): refuse('job_metadata_object_required')
    current = 'http_response' in payload or 'error_messages' in payload
    if current:
        if (payload.get('status') != 'ok' or type(payload.get('http_response')) is not int
                or payload['http_response'] != 200 or payload.get('error_messages') != []
                or any(key in payload for key in ('https_response', 'messages', 'result'))
                or not isinstance(payload.get('data'), dict)):
            refuse('job_metadata_success_not_established')
        data, schema = payload['data'], 'current_status_ok_http_response_200_empty_errors_data'
    else:
        if (type(payload.get('https_response')) is not int or payload['https_response'] != 200
                or payload.get('messages') != [] or 'data' in payload
                or 'status' in payload or not isinstance(payload.get('result'), dict)):
            refuse('job_metadata_success_not_established')
        data, schema = payload['result'], 'documented_https_response_200_empty_messages_result'
    if 'request_index' in data and request_index(data['request_index']) != index:
        refuse('job_metadata_index_mismatch')
    if operation == 'status':
        if 'request_index' not in data: refuse('job_status_index_missing')
        state = data.get('status')
        if not isinstance(state, str) or state not in PENDING | TERMINAL:
            refuse('job_status_unknown')
        names = [identity_name(data[name], index) for name in ('request_id', 'rqstid') if name in data]
        if len(set(names)) > 1: refuse('job_status_identity_conflict')
        if job_identity is not None and names and names[0] != job_identity:
            refuse('job_status_identity_mismatch')
        return {'request_index': index, 'operation': operation, 'schema': schema,
                'status': state, 'pending': state in PENDING, 'completed': state == 'Completed',
                'job_identity': names[0] if names else None, 'source_adopted': False}
    if job_identity is None: refuse('job_filelist_requires_completed_status_identity')
    job_identity = identity_name(job_identity, index)
    for name in ('request_id', 'rqstid'):
        if name in data and data[name] != job_identity: refuse('job_filelist_identity_mismatch')
    total, files = data.get('total_size'), data.get('web_files')
    if (type(total) is not int or not 0 < total <= MAXIMUM_TOTAL_BYTES
            or not isinstance(files, list) or not 1 <= len(files) <= 7):
        refuse('job_filelist_size_or_count_refused')
    output, support, seen = [], [], set()
    support_names = {'dos-wget.'+index+'.bat', 'unix-curl.'+index+'.csh',
                     'unix-wget.'+index+'.csh'}
    for item in files:
        if not isinstance(item, dict): refuse('job_filelist_entry_invalid')
        path, name, size = item.get('web_path'), item.get('wfile'), item.get('size')
        if (not isinstance(path, str) or not isinstance(name, str) or type(size) is not int
                or not 0 < size <= MAXIMUM_FILE_BYTES):
            refuse('job_filelist_entry_invalid')
        parsed = urlsplit(path)
        expected = '/dsrqst/'+job_identity+'/'+name
        if (parsed.scheme != 'https' or parsed.netloc not in {'gdex.ucar.edu', 'request.gdex.ucar.edu'}
                or parsed.username or parsed.password or parsed.query or parsed.fragment
                or parsed.path != expected or unquote(parsed.path) != parsed.path
                or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,220}', name)
                or '..' in name or parsed.path in seen):
            refuse('job_filelist_path_or_parent_refused')
        seen.add(parsed.path)
        record = {'url': path, 'filename': name, 'bytes': size}
        if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,199}\.(?:grb|grb2|grib|grib2)', name):
            # The provider retains monthly basenames for tiny job-specific
            # subsets. Size and later native/grid checks govern their content.
            output.append(record)
        elif name in support_names:
            support.append({**record, 'role': 'ignored_provider_download_script',
                            'download_authorized': False, 'execution_authorized': False})
        else:
            refuse('job_filelist_unrecognized_output_type')
    if not 1 <= len(output) <= 4 or len(support) > 3:
        refuse('job_filelist_raw_or_support_count_refused')
    if sum(item['bytes'] for item in output+support) != total: refuse('job_filelist_total_mismatch')
    return {'request_index': index, 'operation': operation, 'schema': schema,
            'job_identity': job_identity, 'files': output, 'total_bytes': total,
            'download_bytes': sum(item['bytes'] for item in output),
            'ignored_support_files': support, 'total_listed_files': len(files),
            'output_paths_qualified': True, 'native_bytes_downloaded': 0,
            'native_fields_qualified': 0, 'source_adopted': False}


class JobMetadataOpener:
    """One exact token-free logical GET; authentication exists only on the wire."""
    def __init__(self, operation, request_id, token, wire=None):
        self.task = task(operation, request_id)
        if not isinstance(token, str) or not token: refuse('job_private_token_required')
        self.guard, self._token = access.SecretGuard(token), token
        self.wire = wire or build_opener(capture.NoRedirect()).open
        self.accounting = {'wire_requests': 0, 'wire_observed_bytes': 0,
                           'application_stop_code': None}

    def __call__(self, request, timeout=30):
        if (request.full_url != self.task['url'] or request.get_method() != 'GET'
                or request.data is not None or timeout != 30 or self.accounting['wire_requests']
                or self.accounting['application_stop_code'] is not None):
            refuse('job_wire_scope_refused')
        headers = dict(request.header_items())
        if (set(key.lower() for key in headers)-{'accept', 'accept-encoding', 'user-agent'}
                or any(self.guard.contains(str(value)) for value in headers.values())):
            refuse('job_wire_headers_refused')
        self.accounting['wire_requests'] += 1
        private = Request(request.full_url+'?token='+quote(self._token, safe=''), headers=headers, method='GET')
        try:
            try: response = self.wire(private, timeout=30)
            except HTTPError as error: response = error
            return access.SafeResponse(response, self.guard, self.accounting, request.full_url)
        except access.SafeMetadataError: raise
        except BaseException as error: raise access._safe_exception(error) from None


def cached_qualification(collector, descriptor, token, *, job_identity=None):
    row = collector.snapshot()['requests'].get(capture.transport_key(descriptor), {})
    if not row.get('cache'): refuse('job_metadata_required_cache_missing')
    body, _, path = collector._cache(descriptor, row)
    parsed = access.SecretGuard(token).json_body(body)
    result = qualify_envelope(parsed, descriptor['url'].split('/')[-3],
                              descriptor['url'].split('/')[-2], job_identity)
    return result, access.identity(path)


def fetch_job_metadata(collector, operation, request_id, token, wire=None, refresh=False, package='C'):
    """Fetch/reuse one observation; refresh only a verified first pending status.

    Unknown complete JSON is retained as transport evidence and returned with
    ``complete=False``. No numerical output is fetched or accepted here.
    """
    descriptor = task(operation, request_id)
    if package not in ('B', 'C'): refuse('job_metadata_package_unregistered')
    if type(refresh) is not bool or refresh and operation != 'status':
        refuse('job_refresh_scope_refused')
    if collector.policy != dict(capture.POLICY, C=capture.PACKAGE_C_POLICY):
        refuse('job_metadata_requires_preserved_C_capture')
    index, key = request_index(request_id), capture.transport_key(descriptor)
    job_keys = {capture.transport_key(task(op, index)) for op in OPERATIONS}
    if any(item['key'] in job_keys and item['package'] != package
           for item in collector.snapshot()['registered'].values()):
        refuse('job_metadata_package_allocation_changed')
    job_identity = None
    if operation == 'get_req_files':
        status, _ = cached_qualification(collector, task('status', index), token)
        if not status['completed'] or not status['job_identity']:
            refuse('job_filelist_requires_completed_status_identity')
        job_identity = status['job_identity']
    if refresh:
        first, evidence = cached_qualification(collector, descriptor, token)
        if not first['pending']: refuse('job_refresh_requires_pending_first_status')
        with collector._state() as state:
            row = state['requests'].get(key, {})
            cache = row.get('cache')
            if (row.get('lifetime_attempts') != 1 or row.get('prior_attempts') != 0
                    or row.get('status_refreshes') or not cache
                    or access.identity(cache['path']) != evidence):
                refuse('job_second_status_observation_unavailable')
            row['status_refreshes'] = [{'kind': 'pendingstatus_refresh', 'at_utc': capture.now(),
                'first_status': first, 'preserved_cache': dict(cache), 'body_identity': evidence,
                'automatic_retry': False, 'maximum_status_observations': 2}]
            row['cache'] = None
    else:
        row = collector.snapshot()['requests'].get(key, {})
        if row.get('lifetime_attempts', 0) and not row.get('cache'):
            refuse('job_failed_or_interrupted_observation_requires_review')
    collector.register_manifest('cfs_job_'+operation+'_'+index, [descriptor], package)
    opener = JobMetadataOpener(operation, index, token, wire)
    collector.opener = opener
    body_identity, result, failure = None, None, None
    try:
        body, _ = collector.fetch(descriptor)
        body_identity = access.identity(collector.response_path(descriptor))
        result = qualify_envelope(opener.guard.json_body(body), operation, index, job_identity)
    except BaseException as error:
        failure = ('job_metadata_interrupted' if isinstance(error, (KeyboardInterrupt, SystemExit))
                   else str(error) if isinstance(error, access.SafeMetadataError)
                   else 'job_metadata_capture_or_qualification_stopped')
    finally:
        if opener.accounting['application_stop_code'] == 429:
            with collector._state() as state:
                state['hosts'].setdefault('gdex.ucar.edu', {}).update(
                    blocked=True, reason='application_HTTP429', last_failure_utc=capture.now())
    return {'kind': 'cfs_job_metadata_observation', 'operation': operation, 'request_index': index,
            'complete': failure is None, 'failure': failure, 'metadata': result, 'body': body_identity,
            'wire': opener.accounting, 'explicit_refresh': refresh, 'native_fields': 0,
            'files_downloaded': 0, 'source_adopted': False}
