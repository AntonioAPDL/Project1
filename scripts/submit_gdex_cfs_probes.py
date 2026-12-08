#!/usr/bin/env python3
"""Submit the four reviewed small CFS format probes; no native download or fit."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sys

NAMES = {'submit_gdex_cfs_probes.py', 'gdex_cfs_subset_capture.py',
         'cfs_bounded_capture.py', 'gdex_authenticated_metadata.py',
         'prepare_gdex_cfs_subset_probes.py', 'subset_probe_drafts.json'}
FROZEN_FOLDER = 'submission_frozen_r02'
FREEZE_RECORD = 'submission_source_freeze.r02.json'
PREPARATION_RECORD = 'submission_preparation.r02.json'


def verify_files(runtime):
    folder = runtime/FROZEN_FOLDER
    records = json.loads((runtime/FREEZE_RECORD).read_bytes())
    if len(records) != len(NAMES) or {Path(x['path']).name for x in records} != NAMES:
        raise ValueError('submission_freeze_scope')
    for item in records:
        path = Path(item['path']).resolve()
        raw = path.read_bytes()
        if (path.parent != folder or len(raw) != item['bytes']
                or hashlib.sha256(raw).hexdigest() != item['sha256']):
            raise ValueError('submission_freeze_changed')
    return folder


if __name__ == '__main__' and '--execute' in sys.argv:
    try:
        _runtime = Path(sys.argv[sys.argv.index('--runtime')+1]).resolve()
        if Path(__file__).resolve().parent != verify_files(_runtime):
            raise ValueError('submission_unfrozen_entrypoint')
    except Exception:
        print(json.dumps({'complete': False, 'failure': 'submission_bootstrap_refused'}))
        raise SystemExit(2)

import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access
import gdex_cfs_subset_capture as submitter
import prepare_gdex_cfs_subset_probes as builder


def prepare(runtime, draft):
    runtime, draft = Path(runtime).resolve(), Path(draft).resolve()
    report = access.read_json(draft)
    sources = report['metadata_sources']
    rebuilt = builder.build(sources['selectors']['path'], sources['access_templates']['path'],
                            sources['provider_readme']['path'])
    if rebuilt != report:
        raise ValueError('subset_draft_does_not_match_current_evidence')
    folder = runtime/FROZEN_FOLDER
    folder.mkdir()
    source_files = [Path(__file__), Path(submitter.__file__), Path(capture.__file__),
                    Path(access.__file__), Path(builder.__file__)]
    for path in source_files:
        shutil.copyfile(path, folder/path.name)
    shutil.copyfile(draft, folder/'subset_probe_drafts.json')
    access.immutable_json(runtime/FREEZE_RECORD,
                          [access.identity(folder/name) for name in sorted(NAMES)])
    access.immutable_json(runtime/PREPARATION_RECORD, {
        'kind': 'cfs_four_diagnostic_submission_preparation', 'draft': access.identity(draft),
        'initial_capture_state': access.identity(runtime/'capture'/'state.json'),
        'initial_capture_journal': access.identity(runtime/'capture'/'journal.jsonl'),
        'network_requests': 0, 'credential_reads': 0, 'model_fits_started': 0})
    verify_files(runtime)
    return {'prepared': True, 'network_requests': 0, 'entrypoint': str(folder/Path(__file__).name)}


def execute(runtime, token_file):
    runtime = Path(runtime).resolve()
    with (runtime/'submission_campaign.lock').open('a+') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('submission_campaign_already_running') from None
        return _execute_locked(runtime, token_file)


def _execute_locked(runtime, token_file):
    runtime = Path(runtime).resolve()
    folder = verify_files(runtime)
    for module in (sys.modules[__name__], capture, access, submitter, builder):
        if Path(module.__file__).resolve().parent != folder:
            raise ValueError('submission_executing_source_not_frozen')
    draft = access.read_json(folder/'subset_probe_drafts.json')
    preparation = access.read_json(runtime/PREPARATION_RECORD)
    for name in ('initial_capture_state', 'initial_capture_journal', 'draft'):
        access.verify(preparation[name])
    for source in draft['metadata_sources'].values():
        access.verify(source)
    if (draft.get('kind') != 'gdex_cfs_four_diagnostic_subset_drafts' or len(draft['jobs']) != 4
            or not all(job.get('diagnostic_subset_submission_ready') is True for job in draft['jobs'])
            or draft.get('source_adopted') is not False or draft.get('model_fits_started') != 0):
        raise ValueError('submission_diagnostic_draft_scope')
    if (runtime/'submission_campaign_receipt.json').exists():
        raise ValueError('submission_campaign_already_closed')
    collector = capture.BoundedCapture(runtime/'capture', policy=dict(capture.POLICY, C=capture.PACKAGE_C_POLICY))
    if collector.summary()['hosts'].get('gdex.ucar.edu', {}).get('blocked'):
        raise ValueError('submission_host_closed')
    token = access.read_private_token(token_file)
    records, failure = [], None
    for job in draft['jobs']:
        try:
            result = submitter.submit_once(collector, job['control'], token)
            access.immutable_json(runtime/(job['id']+'_submission.json'), result)
            records.append({'job': job['id'], 'request_id': result['request_id'],
                            'receipt': access.identity(runtime/(job['id']+'_submission.json')),
                            'application_qualified': result['application_qualified']})
            if result['application_qualified'] is not True:
                failure = result['safe_failure_code'] or 'submission_application_not_qualified'
                break
        except BaseException as error:
            failure = (str(error) if isinstance(error, access.SafeMetadataError)
                       else 'submission_campaign_stopped')
            break
    record = {'kind': 'cfs_four_diagnostic_submission_execution', 'at_utc': capture.now(),
              'complete': len(records) == 4 and failure is None, 'failure': failure,
              'records': records, 'cumulative_resources': collector.summary(),
              'native_fields_downloaded': 0, 'complete_UTC_days': 0,
              'source_adopted': False, 'model_fits_started': 0}
    access.immutable_json(runtime/'submission_campaign_receipt.json', record)
    return {'complete': record['complete'], 'failure': failure,
            'submitted_or_returned_jobs': len(records), 'native_fields_downloaded': 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True)
    parser.add_argument('--draft')
    parser.add_argument('--token-file')
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    try:
        result = execute(args.runtime, args.token_file) if args.execute else prepare(args.runtime, args.draft)
        print(json.dumps(result))
        return 0 if result.get('complete', result.get('prepared')) else 2
    except Exception:
        print(json.dumps({'complete': False, 'failure': 'submission_preparation_or_execution_refused'}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
