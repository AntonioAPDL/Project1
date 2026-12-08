#!/usr/bin/env python3
"""Replay the two captured CFS selector responses with networking disabled."""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import socket
import sys


def identity(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def replay(runtime):
    runtime = Path(runtime).resolve()
    inputs = json.loads((runtime/'selector_source_freeze.json').read_bytes())
    for item in inputs:
        if identity(item['path']) != item or Path(item['path']).parent != runtime/'frozen':
            raise ValueError('Frozen selector source changed')
    guarded = [runtime/'selector_receipt.json', runtime/'capture'/'state.json',
               runtime/'capture'/'journal.jsonl']
    baseline = [identity(p) for p in guarded]
    receipt = json.loads(guarded[0].read_bytes())
    if receipt.get('complete') is not True or len(receipt.get('results', [])) != 2:
        raise ValueError('Two complete selector responses required')
    for item in receipt['results']:
        if identity(item['body']['path']) != item['body']:
            raise ValueError('Selector response identity changed')
        baseline.append(identity(item['body']['path']))
    def denied(*args, **kwargs):
        raise RuntimeError('Network disabled during selector replay')
    socket.socket.connect = denied
    socket.socket.connect_ex = denied
    socket.create_connection = denied
    socket.getaddrinfo = denied
    sys.path.insert(0, str(runtime/'frozen'))
    for name in ('cfs_bounded_capture', 'gdex_authenticated_metadata', 'gdex_cfs_selector_qualification'):
        if name in sys.modules:
            raise ValueError('Replay requires a fresh interpreter')
    runner = importlib.import_module('gdex_cfs_selector_qualification')
    for module in (runner, runner.access, runner.capture):
        if Path(module.__file__).resolve().parent != runtime/'frozen':
            raise ValueError('Replay imported an unfrozen module')
    outputs = []
    if [item['dataset'] for item in receipt['results']] != list(runner.access.DATASETS):
        raise ValueError('Unexpected selector datasets/order')
    for item in receipt['results']:
        expected = dict(item)
        body = expected.pop('body')
        actual = runner.qualify(runner.access.read_json(body['path']), item['dataset'])
        if actual != expected:
            raise ValueError('Selector result differs on offline replay')
        outputs.append({'dataset': item['dataset'], 'groups': actual['groups'],
                        'candidate_matches': len(actual['candidate_matches']),
                        'body': body})
    if [identity(item['path']) for item in baseline] != baseline:
        raise ValueError('Replay changed retained evidence')
    return {'kind': 'cfs_selector_offline_replay', 'complete': True,
            'network_disabled_before_project_import': True, 'network_requests': 0,
            'credential_reads': 0, 'source_identities': inputs, 'inputs': baseline,
            'outputs': outputs, 'source_adopted': False,
            'native_fields_qualified': 0, 'replay_script': identity(__file__)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = replay(args.runtime)
    with Path(args.output).open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'complete': True, 'datasets': len(result['outputs']), 'network_requests': 0}))


if __name__ == '__main__':
    main()
