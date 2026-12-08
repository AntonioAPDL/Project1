#!/usr/bin/env python3
"""Execute one frozen CFS qualification manifest, offline unless requested.

Source interpretation belongs to the CFS qualification/decoder modules. This
runner only executes registered bounded requests and retains truthful receipts.
"""
from datetime import datetime, timezone
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import cfs_bounded_capture as capture


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def atomic_json(path, value):
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--prior-runtime', type=Path, required=True)
    parser.add_argument('--phase', required=True)
    parser.add_argument('--policy', choices=['A', 'B'], default='A')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--frozen', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.phase or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789_' for c in args.phase):
        raise ValueError('Phase must contain lowercase letters, digits and underscores')
    raw = args.manifest.read_bytes()
    spec = json.loads(raw)
    tasks = spec.get('tasks')
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= 160 or len({t['id'] for t in tasks}) != len(tasks):
        raise ValueError('Manifest requires a finite unique named task list')
    if not args.execute:
        print(json.dumps({'kind': 'cfs_manifest_offline_plan', 'phase': args.phase,
            'policy': args.policy, 'requests': len(tasks), 'network_requests': 0,
            'response_caps_sum': sum(t['max_body_bytes'] for t in tasks),
            'manifest_sha256': sha(raw)}, indent=2))
        return
    root = args.runtime.resolve()
    if not any(p.endswith('_runtime') for p in root.parts[:-1]):
        raise ValueError('Execution requires a separate runtime directory')
    root.mkdir(parents=True, exist_ok=True)
    frozen = root / 'source_freezes' / args.phase
    if not args.frozen:
        frozen.mkdir(parents=True, exist_ok=True)
        sources = {Path(__file__).resolve(), Path(capture.__file__).resolve()}
        script_dir = Path(__file__).resolve().parent
        for module in list(sys.modules.values()):
            name = getattr(module, '__file__', None)
            if name:
                p = Path(name).resolve()
                if p.suffix == '.py' and p.is_relative_to(script_dir):
                    sources.add(p)
        for item in spec.get('code_dependencies', []):
            source = Path(item['path']).resolve()
            data = source.read_bytes()
            if not source.is_relative_to(script_dir) or source.suffix != '.py' or \
                    len(data) != item['bytes'] or sha(data) != item['sha256']:
                raise ValueError('Declared local manifest-builder dependency differs')
            sources.add(source)
        sources.add(args.manifest.resolve())
        records = []
        for source in sorted(sources):
            data = source.read_bytes()
            target = frozen / source.name
            if target.exists() and target.read_bytes() != data:
                raise ValueError('Existing frozen source differs: ' + str(target))
            if not target.exists():
                target.write_bytes(data)
            records.append({'source_path': str(source), 'frozen_path': str(target),
                            'bytes': len(data), 'sha256': sha(data)})
        freeze_path = frozen / 'source_freeze.json'
        if freeze_path.exists() and json.loads(freeze_path.read_text()) != records:
            raise ValueError('Frozen source manifest differs')
        atomic_json(freeze_path, records)
        command = [sys.executable, '-B', str(frozen / Path(__file__).name),
            '--manifest', str(frozen / args.manifest.name), '--runtime', str(root),
            '--prior-runtime', str(args.prior_runtime.resolve()), '--phase', args.phase,
            '--policy', args.policy, '--execute', '--frozen']
        sys.exit(subprocess.run(command, check=False).returncode)
    records = json.loads((frozen / 'source_freeze.json').read_text())
    required = {Path(__file__).name, Path(capture.__file__).name, args.manifest.name}
    if not required.issubset({Path(x['frozen_path']).name for x in records}):
        raise ValueError('Required frozen execution dependencies are missing')
    if Path(__file__).resolve() != (frozen / Path(__file__).name).resolve():
        raise ValueError('Frozen execution must use the captured entry point')
    if args.manifest.resolve() != (frozen / args.manifest.name).resolve():
        raise ValueError('Frozen execution must use the captured manifest path')
    if Path(capture.__file__).resolve() != (frozen / Path(capture.__file__).name).resolve():
        raise ValueError('Frozen execution must import the captured transport dependency')
    for item in records:
        p = Path(item['frozen_path']).resolve()
        if not p.is_relative_to(frozen) or p.stat().st_size != item['bytes'] or sha(p.read_bytes()) != item['sha256']:
            raise ValueError('Frozen execution identity changed')
    if raw != (frozen / args.manifest.name).read_bytes():
        raise ValueError('Loaded manifest differs from captured manifest bytes')
    for item in spec.get('code_dependencies', []):
        source = frozen / Path(item['path']).name
        if source.stat().st_size != item['bytes'] or sha(source.read_bytes()) != item['sha256']:
            raise ValueError('Frozen manifest-builder dependency differs')
    collector = capture.BoundedCapture(root / 'capture', prior_capture=args.prior_runtime / 'capture')
    collector.register_manifest(args.phase, tasks, policy=args.policy)
    for recovery in spec.get('service_recoveries', []):
        recovery = dict(recovery)
        probe_id = recovery.pop('probe_task_id')
        probes = [task for task in tasks if task['id'] == probe_id]
        if len(probes) != 1:
            raise ValueError('Recovery must identify exactly one registered metadata probe')
        collector.register_recovery(**recovery, probe_task=probes[0])
    receipt = {'kind': 'cfs_finite_manifest_execution', 'phase': args.phase, 'policy': args.policy,
        'started_at_utc': now(), 'manifest_sha256': sha(raw), 'records': [],
        'planned_tasks': len(tasks), 'model_fits_started': 0, 'source_recipe_adopted': False}
    path = root / (args.phase + '_receipt.json')
    if path.exists():
        # A resume gets its own receipt while the original remains unchanged.
        path = root / (args.phase + '_resume_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f') + '_receipt.json')
    for task in tasks:
        row = {'id': task['id'], 'url': task['url'], 'task': task, 'requested_at_utc': now()}
        try:
            body, headers = collector.fetch(task)
            row.update(complete=True, bytes=len(body), sha256=sha(body), headers=headers,
                       body_path=str(collector.response_path(task)), status=task.get('expected_status', 200))
        except Exception as error:
            row.update(complete=False, error_type=type(error).__name__, error=str(error))
        receipt['records'].append(row)
        atomic_json(path, receipt)
        print(json.dumps({'phase': args.phase, 'completed': len(receipt['records']),
                          'planned': len(tasks), 'id': task['id'], 'complete': row['complete']}), flush=True)
        if not row['complete'] and any(s in row['error'].lower() for s in
                ('429', 'cooldown', 'allowance', 'ceiling', 'reserve', 'cap reached', 'inflight')):
            break
    receipt.update(finished_at_utc=now(), all_requests_complete=(len(receipt['records']) == len(tasks)
                   and all(row['complete'] for row in receipt['records'])), resources=collector.summary())
    atomic_json(path, receipt)
    if not receipt['all_requests_complete']:
        sys.exit(2)


if __name__ == '__main__':
    main()
