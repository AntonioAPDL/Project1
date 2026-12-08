#!/usr/bin/env python3
"""Observe only the four accepted CFS jobs; two status rounds, no file GETs."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sys

NAMES = {'observe_gdex_cfs_jobs.py', 'gdex_cfs_job_metadata.py',
         'cfs_bounded_capture.py', 'gdex_authenticated_metadata.py',
         'submission_campaign_receipt.json'}
FROZEN_FOLDER = 'observation_frozen_r03'
FREEZE_RECORD = 'observation_source_freeze.r03.json'


def verify(runtime):
    folder = runtime/FROZEN_FOLDER
    items = json.loads((runtime/FREEZE_RECORD).read_bytes())
    if len(items) != len(NAMES) or {Path(x['path']).name for x in items} != NAMES:
        raise ValueError('observation_freeze_scope')
    for item in items:
        p = Path(item['path']).resolve()
        b = p.read_bytes()
        if p.parent != folder or len(b) != item['bytes'] or hashlib.sha256(b).hexdigest() != item['sha256']:
            raise ValueError('observation_freeze_changed')
    if (folder/'submission_campaign_receipt.json').read_bytes() != (runtime/'submission_campaign_receipt.json').read_bytes():
        raise ValueError('submission_evidence_changed')
    return folder


if __name__ == '__main__' and '--execute' in sys.argv:
    try:
        _runtime = Path(sys.argv[sys.argv.index('--runtime')+1]).resolve()
        if Path(__file__).resolve().parent != verify(_runtime):
            raise ValueError('observation_entrypoint_not_frozen')
    except Exception:
        print(json.dumps({'complete': False, 'failure': 'observation_bootstrap_refused'}))
        raise SystemExit(2)

import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access
import gdex_cfs_job_metadata as jobs


def prepare(runtime):
    runtime = Path(runtime).resolve()
    record = access.read_json(runtime/'submission_campaign_receipt.json')
    if record.get('complete') is not True or len(record['records']) != 4:
        raise ValueError('four_accepted_submissions_required')
    for row in record['records']:
        access.verify(row['receipt'])
        receipt = access.read_json(row['receipt']['path'])
        if (receipt.get('application_qualified') is not True
                or jobs.request_index(receipt.get('request_id')) != row['request_id']):
            raise ValueError('accepted_job_identity_mismatch')
    folder = runtime/FROZEN_FOLDER
    folder.mkdir()
    for module in (sys.modules[__name__], capture, access, jobs):
        p = Path(module.__file__).resolve()
        shutil.copyfile(p, folder/p.name)
    shutil.copyfile(runtime/'submission_campaign_receipt.json', folder/'submission_campaign_receipt.json')
    access.immutable_json(runtime/FREEZE_RECORD,
                          [access.identity(folder/name) for name in sorted(NAMES)])
    verify(runtime)
    return {'prepared': True, 'network_requests': 0, 'entrypoint': str(folder/Path(__file__).name)}


def execute(runtime, mode, token_file):
    runtime = Path(runtime).resolve()
    with (runtime/'job_observations.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        folder = verify(runtime)
        for module in (sys.modules[__name__], capture, access, jobs):
            if Path(module.__file__).resolve().parent != folder:
                raise ValueError('observation_imports_not_frozen')
        output = runtime/('job_'+mode+'_r03_receipt.json')
        if output.exists():
            raise ValueError('observation_round_already_closed')
        record = access.read_json(folder/'submission_campaign_receipt.json')
        collector = capture.BoundedCapture(runtime/'capture', policy=dict(capture.POLICY, C=capture.PACKAGE_C_POLICY))
        token = access.read_private_token(token_file)
        results, failure, total_output = [], None, 0
        for row in record['records']:
            try:
                refresh = mode == 'refresh_pending'
                operation = 'get_req_files' if mode == 'filelists' else 'status'
                if refresh:
                    previous, _ = jobs.cached_qualification(collector, jobs.task('status', row['request_id']), token)
                    if previous['completed']:
                        results.append({'job': row['job'], 'request_index': row['request_id'],
                                        'skipped_completed': True, 'metadata': previous})
                        continue
                    if not previous['pending']:
                        raise ValueError('job_is_not_pending')
                result = jobs.fetch_job_metadata(collector, operation, row['request_id'], token, refresh=refresh)
                results.append(dict(result, job=row['job']))
                if not result['complete']:
                    failure = result['failure']
                    break
                if mode == 'filelists':
                    total_output += result['metadata']['total_bytes']
                    if total_output > 8*1024**2:
                        raise ValueError('combined_probe_output_exceeds_8MiB')
            except BaseException as error:
                failure = str(error) if isinstance(error, access.SafeMetadataError) else 'job_observation_stopped'
                break
        result = {'kind': 'cfs_four_job_observation', 'at_utc': capture.now(), 'mode': mode,
                  'complete': failure is None and len(results) == 4, 'failure': failure,
                  'records': results, 'combined_listed_output_bytes': total_output,
                  'cumulative_resources': collector.summary(), 'native_downloads': 0,
                  'source_adopted': False, 'model_fits_started': 0}
        access.immutable_json(output, result)
        return {'complete': result['complete'], 'failure': failure,
                'statuses': [(x.get('metadata') or {}).get('status') for x in results],
                'records': len(results), 'combined_listed_output_bytes': total_output}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True)
    parser.add_argument('--token-file')
    parser.add_argument('--mode', choices=('status', 'refresh_pending', 'filelists'), default='status')
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    try:
        result = execute(args.runtime, args.mode, args.token_file) if args.execute else prepare(args.runtime)
        print(json.dumps(result))
        return 0 if result.get('complete', result.get('prepared')) else 2
    except Exception:
        print(json.dumps({'complete': False, 'failure': 'observation_execution_refused'}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
