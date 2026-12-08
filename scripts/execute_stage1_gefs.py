#!/usr/bin/env python3
"""Run the fixed two-day GEFS qualification using the shared Stage 1 allowance."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
import traceback

import stage1_gefs_overlap as gefs
from stage1_weather_capture import BoundedCapture, canonical, sha, write_json


def freeze(output):
    destination = output / 'frozen_gefs' / 'scripts'
    destination.mkdir(parents=True, exist_ok=True)
    paths = [Path(__file__), Path(__file__).with_name('stage1_weather_capture.py'),
             Path(gefs.daily.metadata.__file__), *map(Path, gefs.SOURCE_FILES)]
    rows = []
    for source in dict.fromkeys(paths):
        target = destination / source.name
        raw = source.read_bytes()
        if target.exists() and target.read_bytes() != raw:
            raise ValueError('Existing frozen source differs: ' + str(target))
        if not target.exists():
            target.write_bytes(raw)
        rows.append({'source_path': str(source.resolve()), 'frozen_path': str(target),
                     'bytes': len(raw), 'sha256': sha(raw)})
    manifest = output / 'gefs_source_freeze.json'
    value = {'files': rows, 'plan': gefs.plan()}
    if manifest.exists() and json.loads(manifest.read_text()) != value:
        raise ValueError('Existing source freeze differs')
    write_json(manifest, value)
    return destination / Path(__file__).name


def run(output):
    collector = BoundedCapture(output / 'capture')
    rows = []
    status = {'kind': 'stage1_gefs_execution', 'started_at_utc': datetime.now(timezone.utc).isoformat(),
              'planned_object_tasks': 248, 'completed_object_tasks': 0, 'native_fields': 0,
              'model_fits_started': 0, 'source_recipe_adopted': False}
    target = output / 'gefs_progress.json'
    write_json(target, status)
    try:
        for index_task in gefs.index_requests():
            index, index_headers = collector.fetch(index_task)
            index_path = collector.response_path(index_task)
            fields = gefs.range_requests(index_task, index, index_headers)
            object_identity = None
            for field in fields:
                raw, headers = collector.fetch(field)
                current = (headers.get('ETag'), headers.get('Last-Modified'))
                if object_identity is not None and object_identity != current:
                    raise ValueError('GEFS object changed between its two field reads')
                object_identity = current
                path = collector.response_path(field)
                rows.append(gefs.decode_range(field, raw, headers,
                    retained_index_path=str(index_path), retained_message_path=str(path)))
            status.update(completed_object_tasks=status['completed_object_tasks'] + 1,
                          native_fields=len(rows), updated_at_utc=datetime.now(timezone.utc).isoformat())
            write_json(target, status)
        result = gefs.assemble(rows)
        write_json(output / 'gefs_result.json', result)
        status.update(outcome='complete', counts={key: result[key] for key in
            ('native_field_count', 'daily_member_count', 'daily_mean_count')})
    except BaseException as error:
        status.update(outcome='incomplete', error_type=type(error).__name__, error=str(error))
        (output / 'gefs_error.txt').write_text(traceback.format_exc())
        if rows:
            write_json(output / 'gefs_partial_native.json', rows)
        raise
    finally:
        status['finished_at_utc'] = datetime.now(timezone.utc).isoformat()
        write_json(target, status)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--frozen', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps(gefs.plan(), indent=2))
        return
    if not args.output:
        parser.error('--output is required for execution')
    output = args.output.resolve()
    if not any(part.endswith('_runtime') for part in output.parts[:-1]):
        raise ValueError('Output must be in the separate runtime area')
    output.mkdir(parents=True, exist_ok=True)
    if not args.frozen:
        entry = freeze(output)
        completed = subprocess.run([sys.executable, str(entry), '--execute', '--frozen',
                                    '--output', str(output)], check=False)
        sys.exit(completed.returncode)
    manifest = json.loads((output / 'gefs_source_freeze.json').read_text())
    for item in manifest['files']:
        if sha(Path(item['frozen_path']).read_bytes()) != item['sha256']:
            raise ValueError('Frozen GEFS source identity changed')
    run(output)


if __name__ == '__main__':
    main()
