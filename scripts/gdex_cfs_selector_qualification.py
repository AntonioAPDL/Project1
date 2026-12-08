#!/usr/bin/env python3
"""Two bounded GDEX selector GETs, retaining the preceding capture history.

This module never submits a subset or downloads numerical data. A separate
manifest is required after the actual parameter/product/grid selectors exist.
"""
from __future__ import annotations

import argparse
import io
import json
import hashlib
from pathlib import Path
import re
import shutil
import sys
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, build_opener

# Verify the executed sources before importing either project dependency.
# Network execution is accepted only from the sealed runtime copy.
if __name__ == '__main__' and '--execute' in sys.argv:
    try:
        _runtime = Path(sys.argv[sys.argv.index('--runtime')+1]).resolve()
        _folder = Path(__file__).resolve().parent
        _records = json.loads((_runtime/'selector_source_freeze.json').read_bytes())
        _names = {'gdex_cfs_selector_qualification.py', 'gdex_authenticated_metadata.py',
                  'cfs_bounded_capture.py', 'selector_manifest.json'}
        if (_folder != _runtime/'frozen' or len(_records) != 4
                or {Path(x['path']).name for x in _records} != _names):
            raise ValueError('freeze')
        for _item in _records:
            _path = Path(_item['path']).resolve()
            _raw = _path.read_bytes()
            if (_path.parent != _folder or len(_raw) != _item['bytes']
                    or hashlib.sha256(_raw).hexdigest() != _item['sha256']):
                raise ValueError('freeze')
    except Exception:
        print(json.dumps({'complete': False, 'error': 'selector_frozen_bootstrap_refused'}))
        raise SystemExit(2)

import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access

URLS = tuple('https://gdex.ucar.edu/api/metadata/' + ds + '/' for ds in access.DATASETS)
BODY_CAP = 1024 ** 2
C_PACKAGE = {'bytes': 8 * 1024**2, 'logical_requests': 24, 'attempts': 32,
             'workers': 1, 'retained_bytes': 64 * 1024**2}


def tasks():
    return [{'id': 'cfs_selectors_' + ds, 'url': url, 'method': 'GET',
             'category': 'metadata', 'metadata_only': True,
             'max_body_bytes': BODY_CAP, 'timeout_seconds': 30,
             'headers': {'Accept': 'application/json', 'Accept-Encoding': 'identity'}}
            for ds, url in zip(access.DATASETS, URLS)]


def qualify(payload, dataset):
    """Do not infer availability or physical suitability from a metadata list."""
    if dataset not in access.DATASETS:
        raise access.SafeMetadataError('selector_metadata_dataset_unregistered')
    if (not isinstance(payload, dict) or payload.get('status') != 'ok'
            or type(payload.get('http_response')) is not int or payload['http_response'] != 200
            or payload.get('error_messages') != [] or 'messages' in payload or 'result' in payload
            or 'https_response' in payload or not isinstance(payload.get('data'), dict)):
        raise access.SafeMetadataError('selector_metadata_success_not_established')
    data = payload['data']
    for name in ('dataset', 'dsid'):
        if name in data and (not isinstance(data[name], str)
                or access.DATASET_IDENTIFIERS.get(data[name]) != dataset):
            raise access.SafeMetadataError('selector_metadata_dataset_mismatch')
    if data.get('subsetting_available') is not True or not isinstance(data.get('data'), list):
        raise access.SafeMetadataError('selector_metadata_groups_not_established')
    # Preserve path context: a text match is a candidate, never a validated
    # complete control-file selector or an automatic native recipe.
    hits = []
    def visit(value, path):
        if isinstance(value, dict):
            for key, child in value.items():
                visit(child, path + [str(key)])
        elif isinstance(value, list):
            for i, child in enumerate(value):
                visit(child, path + [str(i)])
        elif isinstance(value, str) and re.search(
                r'precip|\bprate\b|soil|moist|6.hour|gauss', value, re.I):
            hits.append({'path': path, 'value': value})
    visit(data, ['data'])
    return {'dataset': dataset, 'groups': len(data['data']), 'candidate_matches': hits,
            'native_recipe_qualified': False, 'historical_edition': 'UNKNOWN',
            'historical_publication': 'UNKNOWN', 'source_adopted': False}


class SafeJsonResponse(access.SafeResponse):
    """Same private response boundary, with the explicit selector-body limit."""
    def read(self, requested):
        if self.buffer is None:
            try:
                if self.header_refusal:
                    raise access.SafeMetadataError('credential_bearing_header_refused')
                declared = self.headers.get('Content-Length')
                goal = int(declared) if declared is not None else BODY_CAP
                if not 0 < goal <= BODY_CAP:
                    raise access.SafeMetadataError('selector_metadata_body_allowance_refused')
                chunks, count = [], 0
                while count < goal:
                    chunk = self.response.read(min(65536, goal-count))
                    if not isinstance(chunk, bytes) or len(chunk) > min(65536, goal-count):
                        raise access.SafeMetadataError('selector_metadata_reader_bound_refused')
                    if not chunk:
                        break
                    chunks.append(chunk)
                    count += len(chunk)
                    self.accounting['wire_observed_bytes'] += len(chunk)
                if count != goal and declared is not None or count == BODY_CAP and declared is None:
                    raise access.SafeMetadataError('selector_metadata_truncated_or_cap_limited')
                raw = b''.join(chunks)
                parsed = self.guard.json_body(raw)
                fields = parsed if isinstance(parsed, dict) else {}
                codes = [fields[n] for n in ('http_response', 'https_response')
                         if type(fields.get(n)) is int]
                self.accounting['application_stop_code'] = next(
                    (code for code in (429, 403, 401) if code in codes), None)
                self.buffer = io.BytesIO(raw)
            except access.SafeMetadataError:
                raise
            except BaseException as error:
                raise access._safe_exception(error) from None
        return self.buffer.read(requested)


class SelectorOpener:
    def __init__(self, token, wire=None):
        self.guard = access.SecretGuard(token)
        self._token = token
        self.wire = wire or build_opener(capture.NoRedirect()).open
        self.accounting = {'wire_requests': 0, 'wire_observed_bytes': 0,
                           'application_stop_code': None}

    def __call__(self, request, timeout=30):
        if (request.full_url not in URLS or request.get_method() != 'GET'
                or request.data is not None or timeout != 30
                or self.accounting['wire_requests'] >= 2
                or self.accounting['application_stop_code'] is not None):
            raise access.SafeMetadataError('selector_wire_scope_refused')
        headers = dict(request.header_items())
        if (set(k.lower() for k in headers)-{'accept', 'accept-encoding', 'user-agent'}
                or any(self.guard.contains(str(v)) for v in headers.values())):
            raise access.SafeMetadataError('selector_wire_headers_refused')
        self.accounting['wire_requests'] += 1
        wire_request = Request(request.full_url + '?token=' + quote(self._token, safe=''),
                               headers=headers, method='GET')
        try:
            try:
                response = self.wire(wire_request, timeout=30)
            except HTTPError as error:
                response = error
            return SafeJsonResponse(response, self.guard, self.accounting, request.full_url)
        except access.SafeMetadataError:
            raise
        except BaseException as error:
            raise access._safe_exception(error) from None


def execute(runtime, token_file, *, token=None, wire=None):
    runtime = Path(runtime).resolve()
    manifest = access.read_json(runtime / 'selector_manifest.json')
    if (manifest.get('tasks') != tasks() or manifest.get('package_C') != C_PACKAGE
            or manifest.get('native_download') is not False
            or manifest.get('subset_submission') is not False
            or manifest.get('source_adoption') is not False
            or manifest.get('model_fitting') is not False):
        raise access.SafeMetadataError('selector_manifest_mismatch')
    verify_freeze(runtime)
    if wire is None and any(Path(module.__file__).resolve().parent != runtime/'frozen'
                            for module in (sys.modules[__name__], access, capture)):
        raise access.SafeMetadataError('selector_live_execution_requires_frozen_modules')
    fork = access.read_json(runtime/'capture_fork.json')
    if (manifest.get('parent_capture_state') != fork.get('parent_state')
            or manifest.get('parent_capture_journal') != fork.get('parent_journal')):
        raise access.SafeMetadataError('selector_parent_bindings_mismatch')
    access.verify(fork['parent_state'])
    access.verify(fork['parent_journal'])
    policy = dict(capture.POLICY, C=C_PACKAGE)
    collector = capture.BoundedCapture(runtime/'capture', policy=policy)
    before = collector.summary()
    if (before['attempts'] != fork['baseline_attempts']
            or before['charged_bytes'] != fork['baseline_charged_bytes']
            or before['observed_bytes'] != fork['baseline_observed_bytes']
            or before['hosts'] != fork['host_states_preserved']
            or any(before['packages']['C'][name] for name in
                   ('attempts', 'charged_bytes', 'observed_bytes', 'reserved_bytes', 'active'))):
        raise access.SafeMetadataError('selector_baseline_or_execution_history_changed')
    if before['hosts'].get('gdex.ucar.edu', {}).get('blocked'):
        raise access.SafeMetadataError('gdex_host_is_closed')
    if (runtime/'selector_receipt.json').exists():
        raise access.SafeMetadataError('selector_execution_already_closed')
    collector.register_manifest('cfs_exact_selectors', tasks(), 'C')
    private = token if token is not None else access.read_private_token(token_file)
    opener = SelectorOpener(private, wire)
    collector.opener = opener
    results, failure = [], None
    for ds, task in zip(access.DATASETS, tasks()):
        try:
            body, _ = collector.fetch(task)
            parsed = opener.guard.json_body(body)
            result = qualify(parsed, ds)
            result['body'] = access.identity(collector.response_path(task))
            results.append(result)
        except BaseException as error:
            failure = ('selector_execution_interrupted' if isinstance(error, (KeyboardInterrupt, SystemExit))
                       else str(error) if isinstance(error, access.SafeMetadataError)
                       else 'selector_capture_or_qualification_stopped')
            break
    if opener.accounting['application_stop_code'] == 429:
        with collector._state() as state:
            state['hosts'].setdefault('gdex.ucar.edu', {}).update(
                blocked=True, reason='application_HTTP429', last_failure_utc=capture.now())
    record = {'kind': 'cfs_exact_selector_execution', 'at_utc': capture.now(),
              'complete': len(results) == 2 and failure is None, 'failure': failure,
              'scientific_selectors_qualified': False,
              'results': results, 'wire': opener.accounting,
              'cumulative_before': before, 'cumulative_after': collector.summary(),
              'native_fields': 0, 'complete_UTC_days': 0, 'model_fits': 0,
              'source_adopted': False}
    access.immutable_json(runtime/'selector_receipt.json', record)
    return record


def verify_freeze(runtime):
    record = access.read_json(runtime/'selector_source_freeze.json')
    expected = {'gdex_cfs_selector_qualification.py', 'gdex_authenticated_metadata.py',
                'cfs_bounded_capture.py', 'selector_manifest.json'}
    if {Path(item['path']).name for item in record} != expected or len(record) != 4:
        raise access.SafeMetadataError('selector_freeze_manifest_mismatch')
    for item in record:
        if Path(item['path']).parent != runtime/'frozen':
            raise access.SafeMetadataError('selector_freeze_path_mismatch')
        access.verify(item)
    if (runtime/'frozen'/'selector_manifest.json').read_bytes() != (runtime/'selector_manifest.json').read_bytes():
        raise access.SafeMetadataError('selector_manifest_freeze_changed')
    if Path(__file__).resolve().parent == runtime/'frozen':
        for module in (sys.modules[__name__], access, capture):
            if Path(module.__file__).resolve().parent != runtime/'frozen':
                raise access.SafeMetadataError('selector_executing_dependency_not_frozen')


def prepare(runtime, parent):
    """Seal two GETs and the prospective C amendment; never read credentials."""
    runtime, parent = Path(runtime).resolve(), Path(parent).resolve()
    if not any(p.endswith('_runtime') for p in runtime.parts[:-1]):
        raise access.SafeMetadataError('selector_runtime_must_be_external')
    runtime.mkdir(exist_ok=True)
    fork = access.fork_capture(parent, runtime)
    collector = capture.BoundedCapture(runtime/'capture')
    amendment = collector.amend_policy(dict(capture.POLICY, C=C_PACKAGE),
        expected_state=access.identity(runtime/'capture'/'state.json'),
        expected_journal=access.identity(runtime/'capture'/'journal.jsonl'),
        parent=access.identity(runtime/'capture_fork.json'),
        reason='Owner-authorized point1 selector qualification: preserve A/B and closed TDS; '
               'add finite C for two exact GDEX metadata GETs before any native recipe.')
    access.immutable_json(runtime/'selector_policy_amendment.json', amendment)
    manifest = {'kind': 'cfs_exact_selector_manifest', 'tasks': tasks(), 'package_C': C_PACKAGE,
        'parent_capture_state': fork['parent_state'], 'parent_capture_journal': fork['parent_journal'],
        'subset_submission': False, 'native_download': False, 'source_adoption': False,
        'model_fitting': False, 'automatic_retry': False, 'tds_recovery': False}
    access.immutable_json(runtime/'selector_manifest.json', manifest)
    folder = runtime/'frozen'
    folder.mkdir()
    sources = [Path(__file__), Path(access.__file__), Path(capture.__file__),
               runtime/'selector_manifest.json']
    for source in sources:
        shutil.copyfile(source, folder/source.name)
    access.immutable_json(runtime/'selector_source_freeze.json',
                          [access.identity(folder/p.name) for p in sources])
    verify_freeze(runtime)
    return {'prepared': True, 'network_requests': 0, 'credential_reads': 0,
            'frozen_entrypoint': str(folder/Path(__file__).name)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True)
    parser.add_argument('--token-file')
    parser.add_argument('--prepare-from')
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    if args.prepare_from and not args.execute:
        print(json.dumps(prepare(args.runtime, args.prepare_from)))
        return 0
    if not args.execute:
        print(json.dumps({'tasks': tasks(), 'network_requests': 0}))
        return 0
    try:
        result = execute(args.runtime, args.token_file)
        print(json.dumps({'complete': result['complete'], 'failure': result['failure'],
                          'wire': result['wire'], 'native_fields': 0}))
        return 0 if result['complete'] else 2
    except Exception as error:
        print(json.dumps({'complete': False, 'error_type': type(error).__name__,
                          'error': str(error) if isinstance(error, access.SafeMetadataError) else 'execution_refused'}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
