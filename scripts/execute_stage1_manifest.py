#!/usr/bin/env python3
"""Capture one immutable, finite Stage 1 request manifest; offline by default."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

from stage1_weather_capture import BoundedCapture, sha, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--phase', required=True)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--frozen', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not re.fullmatch('[a-z0-9_]{1,60}', args.phase):
        raise ValueError('Invalid phase name')
    spec = json.loads(args.manifest.read_text())
    if not spec.get('tasks') or len(spec['tasks']) > 100 or len({t['id'] for t in spec['tasks']}) != len(spec['tasks']):
        raise ValueError('Expected 1..100 uniquely identified fixed requests')
    if not args.execute:
        print(json.dumps({'phase': args.phase, 'request_count': len(spec['tasks']),
                          'maximum_response_bytes': sum(t['max_body_bytes'] for t in spec['tasks']),
                          'network_requests': 0}, indent=2))
        return
    output = args.output.resolve()
    if not any(p.endswith('_runtime') for p in output.parts[:-1]):
        raise ValueError('Execution requires a separate runtime directory')
    frozen = output / ('frozen_' + args.phase)
    if not args.frozen:
        frozen.mkdir(parents=True, exist_ok=True)
        sources = [Path(__file__), Path(__file__).with_name('stage1_weather_capture.py'), args.manifest]
        records = []
        for source in sources:
            raw = source.read_bytes()
            target = frozen / source.name
            if target.exists() and target.read_bytes() != raw:
                raise ValueError('Frozen phase file changed')
            target.write_bytes(raw)
            records.append({'source_path': str(source.resolve()), 'frozen_path': str(target),
                            'sha256': sha(raw), 'bytes': len(raw)})
        manifest = frozen / 'source_freeze.json'
        if manifest.exists() and json.loads(manifest.read_text()) != records:
            raise ValueError('Frozen phase source manifest changed')
        write_json(manifest, records)
        result = subprocess.run([sys.executable, str(frozen / Path(__file__).name),
            '--execute', '--frozen', '--manifest', str(frozen / args.manifest.name),
            '--output', str(output), '--phase', args.phase], check=False)
        sys.exit(result.returncode)
    for item in json.loads((frozen / 'source_freeze.json').read_text()):
        if sha(Path(item['frozen_path']).read_bytes()) != item['sha256']:
            raise ValueError('Frozen executed source changed')
    collector = BoundedCapture(output / 'capture')
    receipt = {'phase': args.phase, 'started_at_utc': datetime.now(timezone.utc).isoformat(),
               'manifest_sha256': sha(args.manifest.read_bytes()), 'records': [],
               'model_fits_started': 0, 'source_recipe_adopted': False}
    receipt_path = output / (args.phase + '_receipt.json')
    for task in spec['tasks']:
        record = {'id': task['id'], 'url': task['url'], 'task': task}
        try:
            body, headers = collector.fetch(task)
            from stage1_weather_capture import canonical
            response_id = sha(canonical(task))
            record.update(status=task.get('expected_status', 200), complete=True, bytes=len(body),
                          sha256=sha(body), headers=headers,
                          body_path=str(collector.response_path(task)))
        except Exception as exc:
            record.update(complete=False, error_type=type(exc).__name__, error=str(exc))
        receipt['records'].append(record)
        write_json(receipt_path, receipt)
        print(json.dumps({'phase': args.phase, 'completed': len(receipt['records']),
                          'planned': len(spec['tasks']), 'id': task['id'], 'complete': record['complete']}), flush=True)
        # Do not continue hammering a throttled source or an exhausted package.
        if not record['complete'] and any(x in record['error'] for x in ('429', 'allowance', 'ceiling', 'reserve', 'cap reached')):
            break
    receipt['finished_at_utc'] = datetime.now(timezone.utc).isoformat()
    receipt['all_requests_complete'] = len(receipt['records']) == len(spec['tasks']) and all(r['complete'] for r in receipt['records'])
    write_json(receipt_path, receipt)
    if not receipt['all_requests_complete']:
        sys.exit(2)


if __name__ == '__main__':
    main()
