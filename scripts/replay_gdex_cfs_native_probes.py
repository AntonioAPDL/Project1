#!/usr/bin/env python3
"""Replay all eight actual native probe records with networking disabled."""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import socket
import sys


def identity(path):
    path = Path(path).resolve()
    body = path.read_bytes()
    return {'path': str(path), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}


def replay(receipt_path):
    receipt_path = Path(receipt_path).resolve()
    receipt = json.loads(receipt_path.read_bytes())
    sources = receipt['execution_sources']
    if (len(sources) != 2 or {Path(x['path']).name for x in sources}
            != {'cfs_native_weather.py', 'inspect_gdex_cfs_probe_outputs.py'}
            or len({Path(x['path']).parent for x in sources}) != 1):
        raise ValueError('Native replay requires the two bound inspector sources')
    inputs = [identity(receipt_path)] + sources + receipt['input_identities']
    for item in inputs:
        if identity(item['path']) != item:
            raise ValueError('Native replay source/input identity changed')
    def denied(*args, **kwargs):
        raise RuntimeError('Network disabled during native replay')
    socket.socket.connect = denied
    socket.socket.connect_ex = denied
    socket.create_connection = denied
    socket.getaddrinfo = denied
    if any(name in sys.modules for name in ('cfs_native_weather', 'inspect_gdex_cfs_probe_outputs')):
        raise ValueError('Native replay requires a fresh interpreter')
    folder = Path(sources[0]['path']).parent
    sys.path.insert(0, str(folder))
    inspector = importlib.import_module('inspect_gdex_cfs_probe_outputs')
    if any(Path(m.__file__).resolve().parent != folder for m in (inspector, inspector.native)):
        raise ValueError('Native replay imported unfrozen code')
    draft = json.loads(Path(receipt['original_draft']['path']).read_bytes())
    capture = json.loads(Path(receipt['native_capture_receipt']['path']).read_bytes())
    if capture['complete'] is not True:
        raise ValueError('Successful raw capture required')
    pairs = []
    for job in draft['jobs']:
        files = [row['body'] for row in capture['records'] if row['job'] == job['id']]
        for item in files:
            if identity(item['path']) != item:
                raise ValueError('Native body changed')
        raw = b''.join(Path(item['path']).read_bytes() for item in files)
        pairs.append((job, raw))
    actual = inspector.inspect_collection(pairs)
    for result, expected in zip(actual['reports'], receipt['reports']):
        expected = dict(expected)
        expected.pop('source_files')
        if result != expected:
            raise ValueError('Native probe differs on offline replay')
    if (actual['all_numeric_targets_qualified'] != receipt['all_numeric_targets_qualified']
            or actual['total_messages'] != receipt['total_messages']):
        raise ValueError('Native replay gate/count mismatch')
    if any(identity(item['path']) != item for item in inputs):
        raise ValueError('Native replay changed retained evidence')
    return {'kind': 'gdex_actual_native_probe_replay', 'complete': True,
        'network_disabled_before_project_import': True, 'network_requests': 0, 'credential_reads': 0,
        'all_eight_messages_reproduced': actual['total_messages'] == 8,
        'selected_numeric_passes': sum(r['selected_target_qualified'] for r in actual['reports']),
        'all_numeric_targets_qualified': actual['all_numeric_targets_qualified'],
        'source_adopted': False, 'model_fits_started': 0, 'input_identities': inputs,
        'replay_script': identity(__file__)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inspection', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = replay(args.inspection)
    with Path(args.output).open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({k: result[k] for k in ('complete', 'all_eight_messages_reproduced',
                                            'selected_numeric_passes', 'network_requests')}))


if __name__ == '__main__':
    main()
