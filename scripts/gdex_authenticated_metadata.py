#!/usr/bin/env python3
"""Four manifest-bound GDEX metadata GETs; offline unless --execute is supplied.

Authentication is added only inside the narrow wire opener. The unchanged
public collector receives token-free descriptors and sanitized responses.
Neither the official client nor its default credential reader is imported.
No subset submission, native retrieval, source adoption or fitting is enabled.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
from urllib.error import HTTPError
from urllib.parse import quote, quote_plus, unquote
from urllib.request import Request, build_opener

# A frozen subprocess verifies its Python dependency before importing it. The
# normal path still imports the unchanged public collector in the usual way.
if __name__ == '__main__' and '--frozen' in sys.argv:
    try:
        _folder = Path(__file__).resolve().parent
        _plan = Path(sys.argv[sys.argv.index('--plan') + 1]).resolve()
        _runtime = Path(sys.argv[sys.argv.index('--runtime') + 1]).resolve()
        _records = json.loads((_folder / 'source_freeze.json').read_bytes())
        _names = {'gdex_authenticated_metadata.py', 'cfs_bounded_capture.py', _plan.name,
                  'official_gdex_client.py', 'official_api_README.md'}
        if (_folder != _runtime / 'frozen' or _plan.parent != _folder
                or len(_records) != 5 or len(_names) != 5
                or {Path(item['path']).name for item in _records} != _names):
            raise ValueError('freeze')
        for _item in _records:
            _path = Path(_item['path']).resolve()
            _raw = _path.read_bytes()
            if (_path.parent != _folder or len(_raw) != _item['bytes']
                    or hashlib.sha256(_raw).hexdigest() != _item['sha256']):
                raise ValueError('freeze')
    except Exception:
        print(json.dumps({'status': 'blocked', 'reason': 'frozen_bootstrap_identity_mismatch',
                          'credential_details_printed': False}))
        raise SystemExit(2)

import cfs_bounded_capture as capture

BODY_CAP = 262144
TOTAL_CAP = 4 * BODY_CAP
DATASETS = ('d093001', 'd094001')
# Explicit identifiers for these two registered collections only. Canonical
# GDEX endpoints retain the corresponding RDA identifier in control templates.
DATASET_IDENTIFIERS = {'d093001': 'd093001', 'ds093.1': 'd093001',
                       'd094001': 'd094001', 'ds094.1': 'd094001'}
URLS = tuple('https://gdex.ucar.edu/api/' + operation + '/' + dataset + '/'
             for dataset in DATASETS for operation in ('summary', 'control_file_template'))
ENDPOINTS = {url: (dataset, operation) for url, (dataset, operation) in zip(URLS,
    [(dataset, operation) for dataset in DATASETS for operation in ('summary', 'control_file_template')])}
PHASE = 'gdex_authenticated_metadata'
LIMITS = {'workers': 1, 'retries': 0, 'timeout_seconds': 30,
          'per_response_body_bytes': BODY_CAP, 'total_response_body_bytes': TOTAL_CAP}


class SafeMetadataError(RuntimeError):
    """Only fixed, secret-free reason codes may cross the wire boundary."""


def identity(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': capture.sha(raw)}


def verify(item):
    actual = identity(item['path'])
    if any(actual[key] != item[key] for key in ('bytes', 'sha256')):
        raise SafeMetadataError('evidence_identity_changed')
    return actual


def read_json(path):
    def pairs(values):
        result = {}
        for key, value in values:
            if key in result:
                raise SafeMetadataError('duplicate_json_key')
            result[key] = value
        return result
    def invalid(_):
        raise SafeMetadataError('nonfinite_json_value')
    return json.loads(Path(path).read_bytes(), object_pairs_hook=pairs, parse_constant=invalid)


def immutable_json(path, value):
    raw = capture.canonical(value)
    if path.exists():
        if path.read_bytes() != raw:
            raise SafeMetadataError('immutable_output_already_exists')
        return
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def validate_plan(path):
    value = read_json(path)
    if (value.get('kind') != 'gdex_authenticated_metadata_preparation_plan'
            or type(value.get('schema_version')) is not int or value['schema_version'] not in (2, 3, 4)
            or value.get('new_limits') != LIMITS
            or value.get('tasks') != [{'method': 'GET', 'url': url} for url in URLS]
            or value.get('tds_recovery_authorized') is not False
            or value.get('subset_submission_authorized_by_this_plan') is not False
            or value.get('native_download_authorized_by_this_plan') is not False
            or value.get('model_fitting_authorized') is not False
            or value.get('credential_value_in_manifest') is not False):
        raise SafeMetadataError('finite_metadata_plan_mismatch')
    if value['schema_version'] == 3:
        validate_authenticated_continuation(value)
        return value
    if value['schema_version'] == 4:
        validate_cache_requalification_continuation(value)
        return value
    verify(value['redirect_evidence'])
    receipt = read_json(value['redirect_evidence']['path'])
    evidence = value.get('canonical_path_evidence', {})
    old_url = 'https://gdex.ucar.edu/api/summary/d093001'
    state_path = Path(value['source_parent_runtime']).resolve() / 'capture/state.json'
    state = read_json(state_path)
    if (receipt.get('kind') != 'gdex_one_public_summary_probe'
            or receipt.get('authentication_mode') != 'anonymous_no_credentials'
            or receipt.get('credential_file_read') is not False or receipt.get('logical_url') != old_url
            or evidence.get('logical_url') != old_url or evidence.get('http_status') != 301
            or evidence.get('Location') != '/api/summary/d093001/'
            or evidence.get('same_host_https_only') is not True or evidence.get('new_canonical_keys') != 4
            or evidence.get('parent_logical_keys') != len(state['packages']['A']['logical_keys'])
            or evidence.get('maximum_package_keys_after_registration') != len(state['packages']['A']['logical_keys']) + 4
            or len(state['packages']['A']['logical_keys']) + 4 > capture.POLICY['A']['logical_requests']
            or value.get('authentication_modes') != ['anonymous_public_metadata', 'private_token']):
        raise SafeMetadataError('canonical_metadata_amendment_unqualified')
    attempts = [attempt for row in state['requests'].values() if row['identity']['url'] == old_url
                for attempt in row['attempt_records'] if not attempt.get('imported')]
    if not any(row.get('http_status') == 301 and row.get('headers', {}).get('Location') == evidence['Location']
               for row in attempts):
        raise SafeMetadataError('canonical_redirect_not_in_parent_capture')
    return value


def validate_authenticated_continuation(plan):
    """Bind the sole permitted second attempt without opening a fresh allowance."""
    continuation = plan.get('authenticated_continuation', {})
    required = {'kind', 'anonymous_receipt', 'parent_state', 'parent_journal', 'output_runtime',
                'retry_url', 'maximum_additional_requests', 'new_logical_keys'}
    if (set(continuation) != required
            or continuation.get('kind') != 'private_token_after_bound_anonymous_schema_refusal'
            or continuation.get('retry_url') != URLS[0]
            or type(continuation.get('maximum_additional_requests')) is not int
            or continuation['maximum_additional_requests'] != 4
            or type(continuation.get('new_logical_keys')) is not int or continuation['new_logical_keys'] != 0
            or plan.get('authentication_modes') != ['private_token']):
        raise SafeMetadataError('authenticated_continuation_scope_mismatch')
    parent = Path(plan['source_parent_runtime']).resolve()
    output = Path(continuation['output_runtime'])
    if (not output.is_absolute() or output.resolve() == parent
            or parent in output.resolve().parents):
        raise SafeMetadataError('authenticated_continuation_output_namespace_invalid')
    for name, relative in (('anonymous_receipt', 'metadata_receipt.json'),
                           ('parent_state', 'capture/state.json'),
                           ('parent_journal', 'capture/journal.jsonl')):
        item = continuation[name]
        if Path(item['path']).resolve() != parent / relative:
            raise SafeMetadataError('authenticated_continuation_parent_binding_mismatch')
        verify(item)
    receipt = read_json(continuation['anonymous_receipt']['path'])
    state = read_json(continuation['parent_state']['path'])
    record = receipt.get('records', [])
    wire = receipt.get('wire_accounting', {})
    schema = wire.get('last_response_schema', {})
    if (receipt.get('kind') != 'gdex_bounded_metadata_execution'
            or receipt.get('authentication_mode') != 'anonymous_public_metadata'
            or receipt.get('credential_file_read') is not False
            or receipt.get('all_metadata_complete') is not False
            or receipt.get('limits') != LIMITS
            or receipt.get('new_requests') != 1 or receipt.get('new_charged_bytes') != BODY_CAP
            or len(record) != 1 or record[0].get('url') != URLS[0]
            or record[0].get('complete') is not False or record[0].get('http_status') != 200
            or record[0].get('safe_failure_code') != 'metadata_application_success_not_established'
            or wire.get('wire_requests') != 1 or wire.get('application_stop_code') is not None
            or type(wire.get('wire_observed_bytes')) is not int
            or not 0 < wire['wire_observed_bytes'] <= BODY_CAP
            or schema.get('logical_url') != URLS[0] or schema.get('explicit_application_code') is not None
            or schema.get('wrapper_fields') != ['data']
            or receipt.get('model_fits_started') != 0 or receipt.get('source_adopted') is not False
            or receipt.get('subset_submitted') is not False or receipt.get('native_downloaded') is not False):
        raise SafeMetadataError('anonymous_schema_refusal_not_qualified_for_private_continuation')
    if state != _last_state(Path(continuation['parent_journal']['path'])):
        raise SafeMetadataError('authenticated_continuation_parent_journal_mismatch')
    verify_parent_accounting(state)
    for key in ('attempts', 'charged_bytes', 'observed_bytes', 'active', 'reserved_bytes', 'hosts', 'packages'):
        if receipt.get('cumulative_resources', {}).get(key) != state.get(key):
            raise SafeMetadataError('anonymous_receipt_parent_accounting_mismatch')
    manifest = state.get('manifests', {}).get(PHASE, {})
    if (manifest.get('tasks') != tasks() or manifest.get('package') != 'A'
            or not all(capture.transport_key(task) in state['packages']['A']['logical_keys'] for task in tasks())):
        raise SafeMetadataError('canonical_keys_not_previously_registered')
    for index, task in enumerate(tasks()):
        row = state['requests'].get(capture.transport_key(task), {})
        if index == 0:
            attempts = row.get('attempt_records', [])
            if (row.get('lifetime_attempts') != 1 or row.get('prior_attempts') != 0 or row.get('cache')
                    or len(attempts) != 1 or attempts[0].get('status') != 'failed'
                    or attempts[0].get('http_status') != 200 or attempts[0].get('task') != task
                    or attempts[0].get('charged_bytes') != BODY_CAP
                    or (attempts[0].get('error') or {}).get('message') != 'metadata_application_success_not_established'):
                raise SafeMetadataError('canonical_summary_second_attempt_not_available')
        elif row.get('lifetime_attempts', 0) or row.get('cache') or row.get('attempt_records'):
            raise SafeMetadataError('remaining_canonical_endpoint_already_attempted')
    return state


def tasks():
    return [{'id': 'gdex_' + ENDPOINTS[url][1] + '_' + ENDPOINTS[url][0],
             'method': 'GET', 'url': url, 'category': 'metadata', 'metadata_only': True,
             'expected_status': 200, 'max_body_bytes': BODY_CAP, 'timeout_seconds': 30,
             'headers': {'Accept': 'application/json', 'Accept-Encoding': 'identity'}} for url in URLS]


def validate_cache_requalification_continuation(plan):
    """Requalify a sealed private prefix offline; never refresh its GETs."""
    continuation = plan.get('cache_requalification_continuation', {})
    required = {'kind', 'private_receipt', 'parent_state', 'parent_journal', 'output_runtime',
                'cached_prefix', 'maximum_additional_requests', 'new_logical_keys'}
    prefix = continuation.get('cached_prefix')
    if (set(continuation) != required
            or continuation.get('kind') != 'private_token_after_bound_safe_metadata_schema_mismatch'
            or plan.get('authentication_modes') != ['private_token']
            or not isinstance(prefix, list) or not 1 <= len(prefix) <= len(URLS)
            or type(continuation.get('maximum_additional_requests')) is not int
            or continuation['maximum_additional_requests'] != len(URLS) - len(prefix)
            or type(continuation.get('new_logical_keys')) is not int or continuation['new_logical_keys'] != 0):
        raise SafeMetadataError('cache_continuation_scope_mismatch')
    parent = Path(plan['source_parent_runtime']).resolve()
    output = Path(continuation['output_runtime'])
    if not output.is_absolute() or output.resolve() == parent or parent in output.resolve().parents:
        raise SafeMetadataError('cache_continuation_output_namespace_invalid')
    for name, relative in (('private_receipt', 'metadata_receipt.json'),
                           ('parent_state', 'capture/state.json'),
                           ('parent_journal', 'capture/journal.jsonl')):
        item = continuation[name]
        if Path(item['path']).resolve() != parent / relative:
            raise SafeMetadataError('cache_continuation_parent_binding_mismatch')
        verify(item)
    receipt = read_json(continuation['private_receipt']['path'])
    state = read_json(continuation['parent_state']['path'])
    records = receipt.get('records', [])
    if (receipt.get('kind') != 'gdex_bounded_metadata_execution'
            or receipt.get('authentication_mode') != 'private_token'
            or receipt.get('credential_file_read') is not True
            or receipt.get('all_metadata_complete') is not False
            or receipt.get('stop_reason') != 'metadata_application_unqualified_stop'
            or receipt.get('limits') != LIMITS or len(records) != len(prefix)
            or receipt.get('model_fits_started') != 0 or receipt.get('source_adopted') is not False
            or receipt.get('subset_submitted') is not False or receipt.get('native_downloaded') is not False
            or records[-1].get('complete') is not False
            or not (records[-1].get('safe_failure_code') == 'metadata_application_success_not_established'
                or (records[-1].get('safe_failure_code') == 'control_template_dataset_mismatch'
                    and records[-1].get('url') in URLS[1::2]))):
        raise SafeMetadataError('private_cached_schema_refusal_not_qualified')
    if state != _last_state(Path(continuation['parent_journal']['path'])):
        raise SafeMetadataError('cache_continuation_parent_journal_mismatch')
    verify_parent_accounting(state)
    for key in ('attempts', 'charged_bytes', 'observed_bytes', 'active', 'reserved_bytes', 'hosts', 'packages'):
        if receipt.get('cumulative_resources', {}).get(key) != state.get(key):
            raise SafeMetadataError('private_receipt_parent_accounting_mismatch')
    if state.get('active') or state.get('reserved_bytes'):
        raise SafeMetadataError('cache_continuation_parent_not_closed')
    if state['hosts'].get('gdex.ucar.edu', {}).get('blocked'):
        raise SafeMetadataError('gdex_host_is_closed')
    tds = state['hosts'].get('tds.gdex.ucar.edu', {})
    if not tds.get('blocked') or tds.get('recovery', {}).get('used') != 1:
        raise SafeMetadataError('expected_preserved_tds_closure_missing')
    manifest = state.get('manifests', {}).get(PHASE, {})
    if (manifest.get('tasks') != tasks() or manifest.get('package') != 'A'
            or not all(capture.transport_key(task) in state['packages']['A']['logical_keys'] for task in tasks())):
        raise SafeMetadataError('canonical_keys_not_previously_registered')
    for index, task in enumerate(tasks()):
        row = state['requests'].get(capture.transport_key(task), {})
        if index >= len(prefix):
            if row.get('lifetime_attempts', 0) or row.get('cache') or row.get('attempt_records'):
                raise SafeMetadataError('remaining_canonical_endpoint_already_attempted')
            continue
        entry, record = prefix[index], records[index]
        if (set(entry) != {'url', 'body'} or entry['url'] != task['url']
                or record.get('url') != task['url'] or record.get('transport_complete') is not True
                or record.get('body') != entry['body']
                or (index < len(prefix) - 1 and record.get('complete') is not True)):
            raise SafeMetadataError('cache_prefix_record_mismatch')
        cache, attempts = row.get('cache') or {}, row.get('attempt_records', [])
        expected = 2 if index == 0 else 1
        if (row.get('lifetime_attempts') != expected or row.get('prior_attempts') != 0
                or len(attempts) != expected or not cache or cache.get('http_status') != 200
                or attempts[-1].get('status') != 'complete' or attempts[-1].get('task') != task
                or attempts[-1].get('http_status') != 200
                or any(cache.get(key) != entry['body'].get(key) for key in ('path', 'bytes', 'sha256'))
                or any(attempts[-1].get(key) != cache.get(key) for key in ('path', 'bytes', 'sha256'))):
            raise SafeMetadataError('cached_canonical_attempt_identity_mismatch')
        if index == 0 and (attempts[0].get('status') != 'failed'
                or attempts[0].get('charged_bytes') != BODY_CAP
                or (attempts[0].get('error') or {}).get('message') != 'metadata_application_success_not_established'):
            raise SafeMetadataError('cached_summary_original_attempt_mismatch')
        body = entry['body']
        if (Path(body['path']).resolve().parent != parent / 'capture/responses'
                or type(body.get('bytes')) is not int or not 0 < body['bytes'] <= BODY_CAP):
            raise SafeMetadataError('cache_prefix_body_namespace_or_size_mismatch')
        verify(body)
        # This gate intentionally precedes every credential read and network
        # opener. A safe negative/error envelope cannot authorize later GETs.
        qualify_metadata_payload(SecretGuard(None).json_body(Path(body['path']).read_bytes()), task['url'])
    return state


def read_private_token(path):
    """Read only an explicitly named, owned 600 file in an owned 700 directory."""
    if path is None:
        raise SafeMetadataError('private_token_file_required')
    path = Path(path)
    if not path.is_absolute():
        raise SafeMetadataError('private_token_path_must_be_absolute')
    for part in (path, *path.parents):
        if part.is_symlink():
            raise SafeMetadataError('private_token_symlink_refused')
    if any((parent / '.git').exists() for parent in path.parents):
        raise SafeMetadataError('private_token_must_be_outside_git')
    try:
        folder = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            directory = os.fstat(folder)
            if directory.st_uid != os.getuid() or stat.S_IMODE(directory.st_mode) != 0o700:
                raise SafeMetadataError('unsafe_private_token_directory')
            descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=folder)
            with os.fdopen(descriptor, 'rb') as stream:
                info = os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                        or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1
                        or not 1 <= info.st_size <= 4096):
                    raise SafeMetadataError('unsafe_private_token_file')
                raw = stream.read(4097)
        finally:
            os.close(folder)
    except SafeMetadataError:
        raise
    except OSError:
        raise SafeMetadataError('private_token_file_unavailable') from None
    if not raw or len(raw) > 4096 or any(byte < 33 or byte > 126 for byte in raw):
        raise SafeMetadataError('invalid_private_token_format')
    return raw.decode('ascii')


def _safe_exception(error):
    if isinstance(error, (KeyboardInterrupt, SystemExit)):
        return KeyboardInterrupt('gdex_metadata_interrupted')
    if isinstance(error, (TimeoutError,)):
        return SafeMetadataError('gdex_metadata_timeout')
    return SafeMetadataError('gdex_metadata_transport_failure')


class SecretGuard:
    def __init__(self, token):
        self.values = ({token, quote(token, safe=''), quote_plus(token),
                       json.dumps(token)[1:-1], json.dumps(token).replace('/', '\\/')[1:-1]}
                       if token is not None else set())

    def contains(self, text):
        # Percent escapes are case-insensitive; decode twice to catch a nested
        # URL echo as well as the raw and JSON-decoded representations.
        candidates = (text, unquote(text), unquote(unquote(text)))
        return any(value in candidate for candidate in candidates for value in self.values)

    def json_body(self, raw):
        try:
            text = raw.decode('utf-8')
            if self.contains(text) or re.search(r'[?&]token=', text, re.I):
                raise SafeMetadataError('credential_bearing_response_refused')
            def unique_pairs(items):
                result = {}
                for key, value in items:
                    if key in result:
                        raise SafeMetadataError('duplicate_metadata_json_key')
                    result[key] = value
                return result
            def invalid_constant(_):
                raise SafeMetadataError('metadata_json_invalid')
            parsed = json.loads(text, object_pairs_hook=unique_pairs, parse_constant=invalid_constant)
            stack = [parsed]
            while stack:
                value = stack.pop()
                if isinstance(value, dict):
                    if any(re.sub(r'[^a-z]', '', str(key).lower()) in
                           {'token', 'accesstoken', 'bearertoken', 'password', 'authorization', 'cookie', 'apikey'} for key in value):
                        raise SafeMetadataError('credential_bearing_response_refused')
                    stack.extend(value.keys())
                    stack.extend(value.values())
                elif isinstance(value, list):
                    stack.extend(value)
                elif isinstance(value, str) and (self.contains(value) or re.search(r'[?&]token=', value, re.I)):
                    raise SafeMetadataError('credential_bearing_response_refused')
            return parsed
        except SafeMetadataError:
            raise
        except (ValueError, UnicodeError, RecursionError):
            raise SafeMetadataError('metadata_json_invalid') from None


def qualify_metadata_payload(parsed, logical_url):
    """Validate declared application success and each operation's actual schema.

    The retained README documents result; the retained current client reads
    data. Neither wrapper alone establishes application success. An absent or
    unfamiliar success declaration remains unqualified instead of being guessed.
    """
    if not isinstance(parsed, dict):
        raise SafeMetadataError('metadata_json_object_required')
    current = 'http_response' in parsed or 'error_messages' in parsed
    if current:
        if ('https_response' in parsed or 'result' in parsed or 'messages' in parsed
                or parsed.get('status') != 'ok'
                or type(parsed.get('http_response')) is not int or parsed['http_response'] != 200
                or parsed.get('error_messages') != []):
            raise SafeMetadataError('metadata_application_success_not_established')
    elif (type(parsed.get('https_response')) is not int or parsed['https_response'] != 200
            or ('status' in parsed and parsed['status'] != 'ok')
            or ('messages' in parsed and parsed['messages'] not in ([], None))):
        raise SafeMetadataError('metadata_application_success_not_established')
    wrappers = [name for name in ('result', 'data') if name in parsed]
    if len(wrappers) != 1 or not isinstance(parsed[wrappers[0]], dict):
        raise SafeMetadataError('metadata_application_wrapper_unqualified')
    result = parsed[wrappers[0]]
    if logical_url not in ENDPOINTS:
        raise SafeMetadataError('metadata_operation_not_registered')
    dataset, operation = ENDPOINTS[logical_url]
    for key in ('dataset', 'dsid'):
        if key in result and (not isinstance(result[key], str)
                or DATASET_IDENTIFIERS.get(result[key]) != dataset):
            raise SafeMetadataError('metadata_dataset_identity_mismatch')
    output = {'dataset': dataset, 'operation': operation, 'api_response': 200,
        'response_schema': ('current_status_ok_http_response_200_empty_errors_data' if current else
            ('documented_legacy_result' if wrappers[0] == 'result' else 'current_client_data')
            + '_explicit_https_response_200'),
        'subsetting_available': 'UNKNOWN', 'template_fields': [], 'usable_control_template': False,
        'operation_status': 'validated_metadata', 'groups': [],
        'numerical_edition': 'UNKNOWN', 'historical_availability': 'UNKNOWN', 'source_adopted': False}
    if operation == 'summary':
        available = result.get('subsetting_available')
        if type(available) is not bool:
            raise SafeMetadataError('summary_capability_not_explicit')
        output['subsetting_available'] = available
        if not available:
            output['operation_status'] = 'valid_negative_capability'
            return output
        groups = result.get('data')
        if not isinstance(groups, list) or not groups:
            raise SafeMetadataError('summary_available_but_dataset_groups_missing')
        seen = set()
        for group in groups:
            if (not isinstance(group, dict) or type(group.get('group_index')) is not int
                    or group['group_index'] < 0 or not isinstance(group.get('request_type'), str)
                    or not group['request_type'].strip()
                    or (group['group_index'], group['request_type']) in seen):
                raise SafeMetadataError('summary_dataset_group_invalid')
            seen.add((group['group_index'], group['request_type']))
            output['groups'].append({'group_index': group['group_index'], 'request_type': group['request_type']})
        return output
    if operation != 'control_file_template':
        raise SafeMetadataError('metadata_operation_not_registered')
    template = result.get('template')
    if result.get('subsetting_available') is False and not template:
        output.update(subsetting_available=False, operation_status='valid_negative_capability')
        return output
    if not isinstance(template, str) or not template.strip():
        raise SafeMetadataError('control_template_missing_or_empty')
    fields, active = set(), {}
    for original in template.splitlines():
        line = original.strip()
        if not line:
            continue
        if line.startswith('#'):
            if '=' in line and re.fullmatch(r'#[a-zA-Z_][a-zA-Z0-9_]*', line.split('=', 1)[0].strip()):
                fields.add(line.split('=', 1)[0].strip()[1:])
            continue
        if '=' not in line:
            raise SafeMetadataError('control_template_malformed_line')
        key, value = (part.strip() for part in line.split('=', 1))
        if not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_]*', key) or key in active:
            raise SafeMetadataError('control_template_duplicate_or_invalid_field')
        active[key] = value
        fields.add(key)
    if DATASET_IDENTIFIERS.get(active.get('dataset')) != dataset:
        raise SafeMetadataError('control_template_dataset_mismatch')
    if not active.get('date') or 'param' not in active:
        raise SafeMetadataError('control_template_required_fields_missing')
    output.update(template_fields=sorted(fields), usable_control_template=True)
    return output


class SafeResponse:
    """Buffer at most the reserved body during read(), before releasing bytes.

    The collector already holds its full reservation when read() starts. A
    guard/read failure releases no raw bytes and conservatively charges that
    reservation, including failures spanning underlying response chunks.
    """
    def __init__(self, response, guard, accounting, logical_url):
        self.response, self.guard, self.accounting = response, guard, accounting
        self.logical_url = logical_url
        try:
            self.status = int(response.status)
            self.headers = {}
            self.header_refusal = False
            for name in ('Content-Length', 'Content-Type', 'Content-Range', 'Content-Encoding',
                         'ETag', 'Last-Modified', 'Date', 'Retry-After'):
                value = response.headers.get(name)
                if value is not None and (not isinstance(value, str) or guard.contains(value)
                        or re.search(r'[?&]token=', value, re.I)):
                    self.header_refusal = True
                    value = None
                self.headers[name] = value
            # In particular, never preserve an authenticated redirect URL.
            self.headers['Location'] = None
        except BaseException as error:
            try:
                response.close()
            except BaseException:
                pass
            raise _safe_exception(error) from None
        self.buffer = None

    def __enter__(self):
        return self

    def __exit__(self, *unused):
        try:
            self.response.close()
        except BaseException as error:
            raise _safe_exception(error) from None
        return False

    def read(self, requested):
        if self.buffer is None:
            try:
                if self.header_refusal:
                    raise SafeMetadataError('credential_bearing_header_refused')
                declared = self.headers.get('Content-Length')
                goal = int(declared) if declared is not None else BODY_CAP
                if not 0 < goal <= BODY_CAP:
                    raise SafeMetadataError('metadata_body_allowance_refused')
                chunks, count = [], 0
                while count < goal:
                    chunk = self.response.read(min(65536, goal - count))
                    if not isinstance(chunk, bytes) or len(chunk) > min(65536, goal - count):
                        raise SafeMetadataError('metadata_reader_bound_refused')
                    if not chunk:
                        break
                    count += len(chunk)
                    self.accounting['wire_observed_bytes'] += len(chunk)
                    chunks.append(chunk)
                if ((declared is not None and count != goal) or
                        (declared is None and count == BODY_CAP)):
                    raise SafeMetadataError('metadata_truncated_or_cap_limited')
                raw = b''.join(chunks)
                parsed = self.guard.json_body(raw)
                fields = parsed if isinstance(parsed, dict) else {}
                codes = [fields[name] for name in ('https_response', 'http_response')
                         if type(fields.get(name)) is int]
                code = next((value for value in (429, 403, 401) if value in codes),
                            codes[0] if len(codes) == 1 else None)
                self.accounting['last_response_schema'] = {'logical_url': self.logical_url,
                    'explicit_application_code': code if type(code) is int else None,
                    'top_level_type': type(parsed).__name__,
                    'wrapper_fields': [name for name in ('result', 'data') if name in fields],
                    'recognized_top_level_fields': sorted(set(fields) &
                        {'https_response', 'http_response', 'status', 'result', 'data', 'messages', 'error_messages'}),
                    'wrapper_value_types': {name: type(fields[name]).__name__
                        for name in ('result', 'data') if name in fields}}
                if code in (401, 403, 429):
                    self.accounting['application_stop_code'] = code
                # Safe complete JSON is transport evidence even if it reports
                # an application error or an unfamiliar response schema. The
                # execution layer qualifies it separately and stops on refusal.
                self.buffer = io.BytesIO(raw)
            except SafeMetadataError:
                raise
            except BaseException as error:
                raise _safe_exception(error) from None
        return self.buffer.read(requested)


class AuthenticatedMetadataOpener:
    def __init__(self, token=None, wire_opener=None, *, public_metadata=False):
        if ((public_metadata and token is not None) or
                (not public_metadata and (not isinstance(token, str) or not token))):
            raise SafeMetadataError('metadata_authentication_mode_mismatch')
        self._token = token
        self.public_metadata = public_metadata
        self.guard = SecretGuard(token)
        self.wire = wire_opener or build_opener(capture.NoRedirect()).open
        self.accounting = {'wire_requests': 0, 'wire_observed_bytes': 0, 'application_stop_code': None}

    def __call__(self, request, timeout=30):
        logical = request.full_url
        if logical not in URLS or request.get_method() != 'GET' or request.data is not None or timeout != 30:
            raise SafeMetadataError('authenticated_metadata_scope_refused')
        headers = dict(request.header_items())
        if (set(key.lower() for key in headers) - {'accept', 'accept-encoding', 'user-agent'}
                or any(self.guard.contains(str(value)) for value in headers.values())):
            raise SafeMetadataError('authenticated_metadata_headers_refused')
        self.accounting['wire_requests'] += 1
        if self.accounting['wire_requests'] > 4:
            raise SafeMetadataError('authenticated_metadata_request_ceiling')
        wire_url = logical if self.public_metadata else logical + '?token=' + quote(self._token, safe='')
        wire_request = Request(wire_url, headers=headers, method='GET')
        try:
            try:
                response = self.wire(wire_request, timeout=30)
            except HTTPError as error:
                response = error
            return SafeResponse(response, self.guard, self.accounting, logical)
        except SafeMetadataError:
            raise
        except BaseException as error:
            raise _safe_exception(error) from None


def _last_state(path):
    with path.open('rb') as stream:
        stream.seek(0, 2)
        size = stream.tell()
        if not size:
            raise SafeMetadataError('empty_parent_capture_journal')
        stream.seek(-1, 2)
        if stream.read(1) != b'\n':
            raise SafeMetadataError('torn_parent_capture_journal')
        data, position = b'', size
        while position:
            length = min(65536, position)
            position -= length
            stream.seek(position)
            data = stream.read(length) + data
            if b'\n' in data[:-1] or not position:
                break
    record = json.loads(data.rstrip(b'\n').split(b'\n')[-1])
    if capture.sha(capture.canonical(record['state'])) != record['state_sha256']:
        raise SafeMetadataError('parent_journal_checksum_changed')
    return record['state']


def verify_parent_accounting(state):
    current = []
    for request in state['requests'].values():
        previous = sum(row.get('attempts', 1) for row in request['attempt_records'] if row.get('imported'))
        new = [row for row in request['attempt_records'] if not row.get('imported')]
        if (request.get('prior_attempts') != previous or
                request.get('lifetime_attempts') != previous + len(new) or previous + len(new) > 2
                or any(row.get('status') not in ('complete', 'failed', 'abandoned_conservatively_charged') for row in new)):
            raise SafeMetadataError('parent_lifetime_accounting_mismatch')
        current.extend(new)
    def matches(values, attempts):
        return (values.get('attempts') == len(attempts)
            and values.get('charged_bytes') == sum(row.get('charged_bytes', 0) for row in attempts)
            and values.get('observed_bytes') == sum(row.get('observed_bytes', 0) for row in attempts))
    if not matches(state, current):
        raise SafeMetadataError('parent_cumulative_accounting_mismatch')
    for name, values in state['packages'].items():
        selected = [row for row in current if row['package'] == name]
        if (not matches(values, selected) or len(values['logical_keys']) != len(set(values['logical_keys']))
                or len(values['logical_keys']) > capture.POLICY[name]['logical_requests']
                or values['attempts'] > capture.POLICY[name]['attempts']
                or values['charged_bytes'] > capture.POLICY[name]['bytes']):
            raise SafeMetadataError('parent_package_accounting_mismatch')


def fork_capture(parent_runtime, runtime):
    """Copy verified retained blobs; rebind paths without resetting any history."""
    parent, runtime = Path(parent_runtime).resolve(), Path(runtime).resolve()
    if runtime == parent or parent in runtime.parents or (runtime / 'capture').exists():
        raise SafeMetadataError('fresh_separate_capture_namespace_required')
    source = parent / 'capture'
    with (source / 'operation.lock').open('rb') as operation, (source / 'state.lock').open('rb') as lock:
        try:
            fcntl.flock(operation, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SafeMetadataError('parent_capture_writer_active') from None
        fcntl.flock(lock, fcntl.LOCK_SH)
        before = identity(source / 'state.json')
        journal = identity(source / 'journal.jsonl')
        state = read_json(source / 'state.json')
        if (state != _last_state(source / 'journal.jsonl') or state.get('policy') != capture.POLICY
                or state.get('kind') != 'cfs_manifest_bounded_capture'):
            raise SafeMetadataError('parent_capture_snapshot_mismatch')
        if state.get('active') or state.get('reserved_bytes') or any(
                item.get('active') or item.get('reserved_bytes') for item in state['packages'].values()):
            raise SafeMetadataError('parent_capture_not_closed')
        verify_parent_accounting(state)
        if state['hosts'].get('gdex.ucar.edu', {}).get('blocked'):
            raise SafeMetadataError('gdex_host_is_closed')
        tds = state['hosts'].get('tds.gdex.ucar.edu', {})
        if not tds.get('blocked') or tds.get('recovery', {}).get('used') != 1:
            raise SafeMetadataError('expected_preserved_tds_closure_missing')
        allowed = [source / 'responses']
        if state.get('imported'):
            verify(state['imported']['source'])
            allowed.append(Path(state['imported']['source']['path']).parent / 'responses')
        paths = {}
        for request in state['requests'].values():
            for item in [request.get('cache')] + request['attempt_records']:
                if not item or not item.get('path'):
                    continue
                path = Path(item['path']).resolve()
                if not any(base.resolve() in path.parents for base in allowed):
                    raise SafeMetadataError('parent_response_path_outside_bound_captures')
                actual = verify(item)
                paths[str(path)] = actual
        rebound = copy.deepcopy(state)
        retained_size = sum({item['sha256']: item['bytes'] for item in paths.values()}.values())
        if shutil.disk_usage(runtime).free < capture.MINIMUM_FREE_BYTES + retained_size:
            raise SafeMetadataError('capture_fork_free_space_reserve')
        if retained_size > capture.POLICY['A']['retained_bytes']:
            raise SafeMetadataError('capture_fork_retention_allowance')
        destination = runtime / 'capture'
        destination.mkdir()
        (destination / 'responses').mkdir()
        mapping = {}
        for name, item in paths.items():
            target = destination / 'responses' / ('inherited_' + item['sha256'] + '.response')
            if not target.exists():
                with target.open('xb') as stream:
                    stream.write(Path(name).read_bytes())
            verify(dict(item, path=str(target)))
            mapping[name] = str(target)
        for request in rebound['requests'].values():
            for item in [request.get('cache')] + request['attempt_records']:
                if item and item.get('path'):
                    item['path'] = mapping[str(Path(item['path']).resolve())]
        immutable_json(destination / 'state.json', rebound)
        immutable_json(destination / 'journal.jsonl', {'at_utc': capture.now(), 'state': rebound,
            'state_sha256': capture.sha(capture.canonical(rebound))})
        verify(before)
        verify(journal)
        record = {'kind': 'gdex_metadata_capture_fork', 'parent_state': before, 'parent_journal': journal,
            'fork_initial_state': identity(destination / 'state.json'), 'path_rebindings': mapping,
            'baseline_attempts': state['attempts'], 'baseline_charged_bytes': state['charged_bytes'],
            'baseline_observed_bytes': state['observed_bytes'], 'baseline_packages': state['packages'],
            'host_states_preserved': state['hosts'], 'prior_runtime_unchanged': True,
            'lifetime_attempts_and_cumulative_costs_preserved': True}
        immutable_json(runtime / 'capture_fork.json', record)
        return record


def summarize_metadata(body, logical_url):
    try:
        parsed = json.loads(body)
    except (ValueError, UnicodeError):
        raise SafeMetadataError('retained_metadata_json_invalid') from None
    return qualify_metadata_payload(parsed, logical_url)


def execute(runtime, plan, token=None, *, wire_opener=None, public_metadata=False):
    runtime = Path(runtime).resolve()
    continuation = plan.get('schema_version') == 3
    cached_continuation = plan.get('schema_version') == 4
    if continuation or cached_continuation:
        if public_metadata or not isinstance(token, str) or not token:
            raise SafeMetadataError('authenticated_continuation_requires_private_token')
        validator = validate_authenticated_continuation if continuation else validate_cache_requalification_continuation
        validator(plan)
        continuation_key = 'authenticated_continuation' if continuation else 'cache_requalification_continuation'
        if runtime != Path(plan[continuation_key]['output_runtime']).resolve():
            raise SafeMetadataError('authenticated_continuation_output_namespace_mismatch')
    receipt_path = runtime / 'metadata_receipt.json'
    if receipt_path.exists():
        raise SafeMetadataError('metadata_stage_already_closed_no_automatic_retry')
    fork = read_json(runtime / 'capture_fork.json') if (runtime / 'capture_fork.json').exists() else fork_capture(plan['source_parent_runtime'], runtime)
    verify(fork['parent_state'])
    verify(fork['parent_journal'])
    opener = AuthenticatedMetadataOpener(token, wire_opener, public_metadata=public_metadata)
    collector = capture.BoundedCapture(runtime / 'capture', opener=opener)
    collector.register_manifest(PHASE, tasks(), policy='A')
    receipt = {'kind': 'gdex_bounded_metadata_execution', 'started_at_utc': capture.now(),
        'authentication_mode': 'anonymous_public_metadata' if public_metadata else 'private_token',
        'credential_file_read': not public_metadata, 'authenticated_access_established': False,
        'authenticated_request_sent': False,
        'limits': LIMITS, 'records': [], 'model_fits_started': 0, 'source_adopted': False,
        'subset_submitted': False, 'native_downloaded': False, 'credentials_recorded': False,
        'fork_identity': identity(runtime / 'capture_fork.json')}
    if continuation:
        receipt['authenticated_continuation'] = plan['authenticated_continuation']
    if cached_continuation:
        receipt['cache_requalification_continuation'] = plan['cache_requalification_continuation']
    if (runtime / 'frozen/source_freeze.json').exists():
        receipt['execution_source_freeze'] = identity(runtime / 'frozen/source_freeze.json')
    stop = None
    for task in tasks():
        row = {'id': task['id'], 'url': task['url'], 'complete': False, 'transport_complete': False}
        current = collector.snapshot()['requests'].get(capture.transport_key(task), {})
        row['previous_success_reused_without_request'] = bool(current.get('cache'))
        allowed_second = (continuation and task['url'] == URLS[0]
            and current.get('lifetime_attempts') == 1 and not current.get('cache')
            and len(current.get('attempt_records', [])) == 1
            and (current['attempt_records'][0].get('error') or {}).get('message')
                == 'metadata_application_success_not_established')
        if current.get('lifetime_attempts', 0) and not current.get('cache') and not allowed_second:
            stop = 'metadata_endpoint_attempt_already_used'
            row['reason'] = stop
            receipt['records'].append(row)
            break
        try:
            body, headers = collector.fetch(task)
            row.update(transport_complete=True, body=identity(collector.response_path(task)))
            row.update(complete=True, metadata=summarize_metadata(body, task['url']))
        except (KeyboardInterrupt, SystemExit):
            stop = 'metadata_execution_interrupted'
            row['reason'] = stop
        except SafeMetadataError as error:
            stop = 'metadata_application_unqualified_stop'
            row.update(reason=stop, http_status=200,
                safe_failure_code=str(error) if re.fullmatch(r'[a-z0-9_]+', str(error))
                    else 'metadata_application_unqualified')
        except Exception:
            # The collector already retains sanitized fixed reason codes.
            stop = 'metadata_request_failed_or_bounded_stop'
            row['reason'] = stop
            attempts = collector.snapshot()['requests'].get(capture.transport_key(task), {}).get('attempt_records', [])
            if attempts:
                latest = attempts[-1]
                row['http_status'] = latest.get('http_status')
                code = (latest.get('error') or {}).get('message', '')
                row['safe_failure_code'] = code if re.fullmatch(r'[a-z0-9_]+', code) else 'public_collector_bounded_refusal'
        receipt['records'].append(row)
        if stop:
            break
    if opener.accounting['application_stop_code'] == 429:
        with collector._state() as state:
            state['hosts'].setdefault('gdex.ucar.edu', {}).update(blocked=True,
                reason='authenticated_metadata_application_429', last_failure_utc=capture.now())
    final = collector.summary()
    new_requests = final['attempts'] - fork['baseline_attempts']
    charged = final['charged_bytes'] - fork['baseline_charged_bytes']
    request_limit = (plan['cache_requalification_continuation']['maximum_additional_requests']
                     if cached_continuation else 4)
    if (not 0 <= new_requests <= request_limit or not 0 <= charged <= request_limit * BODY_CAP
            or final['active'] or final['reserved_bytes']):
        raise SafeMetadataError('metadata_package_accounting_mismatch')
    if final['hosts'].get('tds.gdex.ucar.edu') != fork['host_states_preserved']['tds.gdex.ucar.edu']:
        raise SafeMetadataError('tds_service_stop_changed')
    verify(fork['parent_state'])
    verify(fork['parent_journal'])
    receipt.update(finished_at_utc=capture.now(), all_metadata_complete=len(receipt['records']) == 4
        and all(row['complete'] for row in receipt['records']), stop_reason=stop,
        new_requests=new_requests, new_charged_bytes=charged,
        new_observed_bytes=final['observed_bytes'] - fork['baseline_observed_bytes'],
        authenticated_request_sent=not public_metadata and opener.accounting['wire_requests'] > 0,
        wire_accounting=opener.accounting, cumulative_resources=final,
        public_collector=identity(capture.__file__), prior_runtime_unchanged=True)
    receipt['both_datasets_report_usable_subset_metadata'] = (receipt['all_metadata_complete']
        and all(row['metadata']['subsetting_available'] is True for row in receipt['records']
                if row['metadata']['operation'] == 'summary')
        and all(row['metadata']['usable_control_template'] for row in receipt['records']
                if row['metadata']['operation'] == 'control_file_template'))
    immutable_json(receipt_path, receipt)
    return receipt


def freeze_sources(runtime, plan_path):
    frozen = runtime / 'frozen'
    frozen.mkdir(exist_ok=True)
    paths = [Path(__file__).resolve(), Path(capture.__file__).resolve(), Path(plan_path).resolve(),
             Path(plan_path).resolve().parent / 'official_gdex_client.py',
             Path(plan_path).resolve().parent / 'official_api_README.md']
    if len({source.name for source in paths}) != 5:
        raise SafeMetadataError('frozen_source_name_collision')
    records = []
    for source in paths:
        raw = source.read_bytes()
        destination = frozen / source.name
        if destination.exists() and destination.read_bytes() != raw:
            raise SafeMetadataError('frozen_execution_source_changed')
        if not destination.exists():
            with destination.open('xb') as stream:
                stream.write(raw)
        records.append(dict(identity(destination), source_path=str(source)))
    immutable_json(frozen / 'source_freeze.json', records)
    return frozen


def verify_frozen_execution(runtime, plan_path):
    frozen = Path(runtime).resolve() / 'frozen'
    records = read_json(frozen / 'source_freeze.json')
    required = {Path(__file__).name, Path(capture.__file__).name, Path(plan_path).name,
                'official_gdex_client.py', 'official_api_README.md'}
    if (len(records) != 5 or len(required) != 5
            or {Path(item['path']).name for item in records} != required
            or Path(__file__).resolve() != frozen / Path(__file__).name
            or Path(capture.__file__).resolve() != frozen / Path(capture.__file__).name
            or Path(plan_path).resolve() != frozen / Path(plan_path).name):
        raise SafeMetadataError('frozen_entrypoint_dependency_or_manifest_mismatch')
    for item in records:
        if Path(item['path']).resolve().parent != frozen:
            raise SafeMetadataError('frozen_source_path_escape')
        verify(item)
    return records


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--token-file', type=Path)
    parser.add_argument('--public-metadata', action='store_true',
        help='Read only the four global dataset endpoints anonymously; never read credentials or fall back to authentication')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--frozen', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.public_metadata and args.token_file is not None:
        raise SafeMetadataError('anonymous_mode_cannot_take_a_token_file')
    plan = validate_plan(args.plan)
    if plan['schema_version'] in (3, 4) and args.public_metadata:
        raise SafeMetadataError('authenticated_continuation_requires_private_token')
    continuation_key = ('authenticated_continuation' if plan['schema_version'] == 3
                        else 'cache_requalification_continuation')
    if (plan['schema_version'] in (3, 4) and args.runtime.resolve() !=
            Path(plan[continuation_key]['output_runtime']).resolve()):
        raise SafeMetadataError('authenticated_continuation_output_namespace_mismatch')
    if not args.execute:
        print(json.dumps({'kind': 'gdex_four_get_offline_plan', 'network_requests': 0,
            'credential_file_read': False, 'logical_urls': URLS, 'limits': LIMITS,
            'plan_identity': identity(args.plan)}))
        return 0
    if args.frozen:
        # Reject a moved/tampered execution before opening its credential file.
        verify_frozen_execution(args.runtime, args.plan)
    # Missing/unsafe credentials fail before creating a fork or output tree.
    token = None if args.public_metadata else read_private_token(args.token_file)
    if token is not None and SecretGuard(token).contains(args.plan.read_text()):
        raise SafeMetadataError('credential_bearing_manifest_refused')
    runtime = args.runtime.resolve()
    if (not any(part.endswith('_runtime') for part in runtime.parts[:-1])
            or runtime == Path(plan['source_parent_runtime']).resolve()
            or Path(plan['source_parent_runtime']).resolve() in runtime.parents
            or (args.token_file is not None and runtime in args.token_file.resolve().parents)):
        raise SafeMetadataError('separate_runtime_namespace_required')
    runtime.mkdir(parents=True, exist_ok=True)
    if not args.frozen:
        frozen = freeze_sources(runtime, args.plan)
        del token
        command = [sys.executable, '-B', str(frozen / Path(__file__).name),
            '--plan', str(frozen / args.plan.name), '--runtime', str(runtime), '--execute', '--frozen']
        command += ['--public-metadata'] if args.public_metadata else ['--token-file', str(args.token_file)]
        return subprocess.run(command, check=False).returncode
    receipt = execute(runtime, plan, token, public_metadata=args.public_metadata)
    print(json.dumps({'all_metadata_complete': receipt['all_metadata_complete'],
        'new_requests': receipt['new_requests'], 'new_charged_bytes': receipt['new_charged_bytes'],
        'receipt': str(runtime / 'metadata_receipt.json'), 'stop_reason': receipt['stop_reason']}))
    return 0 if receipt['all_metadata_complete'] else 2


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SafeMetadataError as error:
        print(json.dumps({'status': 'blocked', 'reason': str(error), 'credential_details_printed': False}))
        raise SystemExit(2)
    except (Exception, KeyboardInterrupt):
        print(json.dumps({'status': 'blocked', 'reason': 'metadata_execution_failed', 'credential_details_printed': False}))
        raise SystemExit(2)
