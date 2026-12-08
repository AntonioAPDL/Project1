#!/usr/bin/env python3
"""Fetch only qualified tiny GRIB outputs of the four accepted CFS probe jobs."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sys

NAMES = {'capture_gdex_cfs_outputs.py', 'cfs_bounded_capture.py',
         'gdex_authenticated_metadata.py', 'gdex_cfs_job_metadata.py', 'native_probe_manifest.json'}
FROZEN_FOLDER = 'native_probe_frozen_r02'
FREEZE_RECORD = 'native_probe_source_freeze.r02.json'
MANIFEST_RECORD = 'native_probe_manifest.r02.json'
CAPTURE_RECEIPT = 'native_probe_capture_receipt.r02.json'


def verify(runtime):
    folder = runtime/FROZEN_FOLDER
    records = json.loads((runtime/FREEZE_RECORD).read_bytes())
    if len(records) != len(NAMES) or {Path(x['path']).name for x in records} != NAMES:
        raise ValueError('native_probe_freeze_scope')
    for item in records:
        p = Path(item['path']).resolve()
        b = p.read_bytes()
        if p.parent != folder or len(b) != item['bytes'] or hashlib.sha256(b).hexdigest() != item['sha256']:
            raise ValueError('native_probe_freeze_changed')
    return folder


if __name__ == '__main__' and '--execute' in sys.argv:
    try:
        _runtime = Path(sys.argv[sys.argv.index('--runtime')+1]).resolve()
        if Path(__file__).resolve().parent != verify(_runtime):
            raise ValueError('native_probe_execution_not_frozen')
    except Exception:
        print(json.dumps({'complete': False, 'failure': 'native_probe_bootstrap_refused'}))
        raise SystemExit(2)

import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access
import gdex_cfs_job_metadata as jobs


def native_task(job, position, item):
    """Validate payload and its EOF reservation before sealing a manifest."""
    if type(item.get('bytes')) is not int or not 0 < item['bytes'] <= jobs.MAXIMUM_FILE_BYTES:
        raise ValueError('native_probe_payload_leaves_no_bounded_EOF_reservation')
    task = {'id': job+'_output_'+str(position), 'job': job,
        'url': item['url'], 'method': 'GET', 'category': 'native_probe', 'metadata_only': False,
        'max_body_bytes': item['bytes']+1, 'expected_status': 200, 'timeout_seconds': 30,
        'listed_bytes': item['bytes'], 'filename': item['filename'],
        'headers': {'Accept-Encoding': 'identity', 'Accept': 'application/octet-stream'}}
    return capture._validate_task(task)


def prepare(runtime, filelists):
    runtime, filelists = Path(runtime).resolve(), Path(filelists).resolve()
    report = access.read_json(filelists)
    accepted = access.read_json(runtime/'submission_campaign_receipt.json')
    expected = {x['job']: x['request_id'] for x in accepted['records']}
    if (not report.get('complete') or len(report['records']) != 4
            or {x['job'] for x in report['records']} != set(expected)):
        raise ValueError('four_qualified_filelists_required')
    collector = capture.BoundedCapture(runtime/'capture', policy=dict(capture.POLICY, C=capture.PACKAGE_C_POLICY))
    tasks, dependencies, total = [], [access.identity(filelists),
        access.identity(runtime/'submission_campaign_receipt.json')], 0
    for row in report['records']:
        index = expected[row['job']]
        access.verify(row['body'])
        status, evidence = jobs.cached_qualification(collector, jobs.task('status', index), None)
        if not status['completed'] or not status['job_identity']:
            raise ValueError('completed_job_evidence_required')
        actual = jobs.qualify_envelope(access.read_json(row['body']['path']), 'get_req_files',
                                       index, status['job_identity'])
        if actual != row['metadata']:
            raise ValueError('filelist_derived_metadata_changed')
        dependencies.extend([row['body'], evidence])
        for i, item in enumerate(actual['files']):
            total += item['bytes']
            tasks.append(native_task(row['job'], i, item))
    if not tasks or len(tasks) > 16 or total > 8*1024**2:
        raise ValueError('native_probe_total_allowance')
    manifest = {'kind': 'gdex_four_job_bounded_native_outputs', 'tasks': tasks,
        'dependencies': dependencies, 'total_bytes': total, 'package': 'B',
        'source_adopted': False, 'model_fits_started': 0,
        'initial_state': access.identity(runtime/'capture'/'state.json'),
        'initial_journal': access.identity(runtime/'capture'/'journal.jsonl')}
    access.immutable_json(runtime/MANIFEST_RECORD, manifest)
    folder = runtime/FROZEN_FOLDER
    folder.mkdir()
    for module in (sys.modules[__name__], capture, access, jobs):
        p = Path(module.__file__).resolve()
        shutil.copyfile(p, folder/p.name)
    shutil.copyfile(runtime/MANIFEST_RECORD, folder/'native_probe_manifest.json')
    access.immutable_json(runtime/FREEZE_RECORD,
                          [access.identity(folder/name) for name in sorted(NAMES)])
    verify(runtime)
    return {'prepared': True, 'requests': len(tasks), 'reserved_bytes': total,
            'maximum_response_reservations': sum(x['max_body_bytes'] for x in tasks),
            'network_requests': 0, 'entrypoint': str(folder/Path(__file__).name)}


def execute(runtime):
    runtime = Path(runtime).resolve()
    with (runtime/'native_probe_execution.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        folder = verify(runtime)
        for module in (sys.modules[__name__], capture, access, jobs):
            if Path(module.__file__).resolve().parent != folder:
                raise ValueError('native_probe_import_not_frozen')
        manifest = access.read_json(folder/'native_probe_manifest.json')
        for item in manifest['dependencies'] + [manifest['initial_state'], manifest['initial_journal']]:
            access.verify(item)
        if (runtime/CAPTURE_RECEIPT).exists():
            raise ValueError('native_probe_execution_already_closed')
        collector = capture.BoundedCapture(runtime/'capture', policy=dict(capture.POLICY, C=capture.PACKAGE_C_POLICY))
        collector.register_manifest('gdex_four_native_outputs_r02', manifest['tasks'], 'B')
        results, failure = [], None
        for task in manifest['tasks']:
            try:
                body, _ = collector.fetch(task)
                evidence = access.identity(collector.response_path(task))
                if len(body) != task['listed_bytes'] or body[:4] != b'GRIB' or body[7] != 2:
                    raise ValueError('listed_output_not_exact_GRIB2')
                results.append({'job': task['job'], 'filename': task['filename'], 'body': evidence})
            except BaseException:
                failure = 'native_probe_capture_or_GRIB2_gate_stopped'
                break
        record = {'kind': 'gdex_four_job_native_capture', 'at_utc': capture.now(),
            'complete': failure is None and len(results) == len(manifest['tasks']), 'failure': failure,
            'records': results, 'requests': len(results), 'expected_requests': len(manifest['tasks']),
            'cumulative_resources': collector.summary(), 'source_adopted': False,
            'native_semantics_qualified': False, 'complete_UTC_days': 0, 'model_fits_started': 0}
        access.immutable_json(runtime/CAPTURE_RECEIPT, record)
        return {'complete': record['complete'], 'failure': failure,
                'native_files': len(results), 'bytes': sum(x['body']['bytes'] for x in results)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True)
    parser.add_argument('--filelists')
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    try:
        result = execute(args.runtime) if args.execute else prepare(args.runtime, args.filelists)
        print(json.dumps(result))
        return 0 if result.get('complete', result.get('prepared')) else 2
    except Exception:
        print(json.dumps({'complete': False, 'failure': 'native_probe_preparation_or_execution_refused'}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
