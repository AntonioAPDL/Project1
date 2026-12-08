#!/usr/bin/env python3
"""Replay the completed Stage 1 GEFS pair from retained bytes, without network.

The public entry point runs an isolated worker importing the actual frozen
collector modules. JSON is written only to stdout; existing captures and
receipts are never modified. Use the ecCodes interpreter used for capture.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib
import importlib.metadata
import json
from pathlib import Path
import socket
import subprocess
import sys
import time


def _canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _identity(path, raw=None):
    path = Path(path).resolve()
    raw = path.read_bytes() if raw is None else raw
    return {'path': str(path), 'bytes': len(raw), 'sha256': _sha(raw)}


def _json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key in retained evidence: ' + key)
            result[key] = value
        return result
    def invalid(value):
        raise ValueError('Nonfinite JSON value in retained evidence: ' + value)
    raw = Path(path).read_bytes()
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid), raw


def _within(path, root):
    resolved, parent = Path(path).resolve(), Path(root).resolve()
    if resolved != parent and parent not in resolved.parents:
        raise ValueError('Retained evidence path escapes its declared runtime')
    return resolved


def _read_response(capture, state, task, bindings):
    ident = _sha(_canonical(task))
    record = state['requests'].get(ident)
    if not record or record.get('status') != 'complete' or record.get('task') != task:
        raise ValueError('Complete captured request binding is missing or changed: ' + ident)
    path = _within(Path(capture) / record['body_path'], Path(capture) / 'responses')
    raw = path.read_bytes()
    if len(raw) != record['bytes'] or _sha(raw) != record['sha256']:
        raise ValueError('Retained native/index response identity differs: ' + ident)
    if not 0 < len(raw) <= task['max_body_bytes']:
        raise ValueError('Retained response exceeds its declared exact request allowance')
    if record.get('http_status') != task.get('expected_status', 200):
        raise ValueError('Retained response HTTP status differs from its request')
    binding = {'request_id': ident, 'response': _identity(path, raw),
               'headers_sha256': _sha(_canonical(record['headers']))}
    if ident in bindings and bindings[ident] != binding:
        raise ValueError('One request identifies conflicting retained responses')
    bindings[ident] = binding
    return raw, record['headers'], path


def _frozen_sources(root):
    freeze, raw = _json(root / 'gefs_source_freeze.json')
    paths, observed = set(), []
    for record in freeze['files']:
        path = _within(record['frozen_path'], root / 'frozen_gefs' / 'scripts')
        if path.name in paths:
            raise ValueError('Frozen source filenames are duplicated')
        paths.add(path.name)
        identity = _identity(path)
        if identity['bytes'] != record['bytes'] or identity['sha256'] != record['sha256']:
            raise ValueError('Frozen executed source identity differs: ' + path.name)
        observed.append(identity)
    required = {'stage1_gefs_overlap.py', 'qualify_gefs_daily_comparison.py',
                'origin_bundle_gefs_prior_cycle.py', 'origin_bundle_gefs.py',
                'capture_historical_source_metadata.py', 'stage1_weather_capture.py',
                'execute_stage1_gefs.py'}
    if not required.issubset(paths):
        raise ValueError('The complete frozen execution dependency set is required')
    return freeze, _identity(root / 'gefs_source_freeze.json', raw), observed


def _verify(root):
    """Run only in a fresh worker; prevent networking before frozen imports."""
    def no_network(*args, **kwargs):
        raise RuntimeError('Network access is forbidden during offline GEFS replay')
    socket.create_connection = no_network
    socket.getaddrinfo = no_network
    socket.socket.connect = no_network
    socket.socket.connect_ex = no_network
    started, clock = datetime.now(timezone.utc).isoformat(), time.monotonic()
    root = Path(root).resolve()
    freeze, freeze_identity, frozen_sources = _frozen_sources(root)
    frozen_directory = root / 'frozen_gefs' / 'scripts'
    sys.path.insert(0, str(frozen_directory))
    gefs = importlib.import_module('stage1_gefs_overlap')
    if Path(gefs.__file__).resolve() != frozen_directory / 'stage1_gefs_overlap.py':
        raise ValueError('Replay imported a different GEFS source than the captured implementation')
    if freeze['plan'] != gefs.plan():
        raise ValueError('Frozen plan differs from its executed source')
    result_path, state_path = root / 'gefs_result.json', root / 'capture' / 'state.json'
    original, result_raw = _json(result_path)
    state, state_raw = _json(state_path)
    if (original.get('status') != 'qualified_daily_extraction'
            or original.get('native_field_count') != 496
            or original.get('daily_member_count') != 62
            or original.get('daily_mean_count') != 2):
        raise ValueError('A complete fixed Stage 1 result is required for replay')
    rows, bindings = [], {}
    for index_request in gefs.index_requests():
        index, index_headers, index_path = _read_response(root / 'capture', state, index_request, bindings)
        for request in gefs.range_requests(index_request, index, index_headers):
            raw, headers, path = _read_response(root / 'capture', state, request, bindings)
            rows.append(gefs.decode_range(request, raw, headers,
                retained_index_path=str(index_path), retained_message_path=str(path)))
    reconstructed = gefs.assemble(rows)
    if _canonical(reconstructed) != _canonical(original):
        raise ValueError('Native re-decoding/daily reconstruction differs from the retained result')
    if len(bindings) != 744:
        raise ValueError('Replay did not verify exactly 744 original request/response bindings')
    if _identity(result_path) != _identity(result_path, result_raw):
        raise ValueError('The completed result changed during replay')
    _, freeze_after, sources_after = _frozen_sources(root)
    if freeze_after != freeze_identity or sources_after != frozen_sources:
        raise ValueError('Frozen execution sources changed during replay')
    # Other independently budgeted metadata/ERA captures may finish meanwhile.
    # Require the GEFS-selected state bindings to remain unchanged, rather than
    # confusing an unrelated source update with mutation of completed GEFS data.
    state_after, _ = _json(state_path)
    for ident in bindings:
        if state_after['requests'].get(ident) != state['requests'][ident]:
            raise ValueError('A selected GEFS request binding changed during replay')
    response_bindings = [bindings[key] for key in sorted(bindings)]
    import eccodes
    return {'schema_version': 1, 'kind': 'stage1_gefs_offline_native_replay', 'status': 'verified',
            'started_at_utc': started, 'finished_at_utc': datetime.now(timezone.utc).isoformat(),
            'elapsed_seconds': time.monotonic() - clock,
            'study_targets': list(gefs.TARGETS), 'native_fields_redecoded': len(rows),
            'daily_members_reproduced': len(reconstructed['daily_members']),
            'daily_means_reproduced': len(reconstructed['daily_means']),
            'captured_requests_verified': len(bindings), 'network_requests': 0, 'model_fits_started': 0,
            'source_recipe_adopted': False, 'first_publication_proven': False,
            'frozen_execution_manifest': freeze_identity, 'frozen_sources': frozen_sources,
            'completed_result': _identity(result_path, result_raw),
            'capture_state_observed': _identity(state_path, state_raw),
            'selected_response_bindings_sha256': _sha(_canonical(response_bindings)),
            'selected_responses': response_bindings, 'replay_source': _identity(__file__),
            'environment': {'python': sys.version, 'executable': sys.executable,
                'eccodes_library_api': eccodes.codes_get_api_version(),
                'packages': {name: importlib.metadata.version(name) for name in ('eccodes', 'numpy', 'requests')}}}


def replay(root):
    """Return a replay result from an isolated interpreter, never modifying inputs."""
    completed = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()),
        '--output-root', str(Path(root).resolve()), '--worker'], capture_output=True, text=True, check=False)
    if completed.returncode:
        raise RuntimeError('Offline GEFS replay failed: ' + completed.stderr.strip())
    return json.loads(completed.stdout)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root', type=Path, required=True)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    result = _verify(args.output_root) if args.worker else replay(args.output_root)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
