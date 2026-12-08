#!/usr/bin/env python3
"""Freeze and analyze an actually issued four-job CFS daily campaign offline."""
import argparse
import copy
import json
from pathlib import Path
import shutil
import hashlib
import sys

FOLDER='fixed_day_analysis_sources'
NAMES=('run_cfs_fixed_day_campaign.py','cfs_bounded_capture.py','gdex_authenticated_metadata.py',
    'gdex_cfs_subset_capture.py','gdex_cfs_job_metadata.py','capture_gdex_cfs_outputs.py',
    'prepare_gdex_cfs_daily_gate.py','inspect_gdex_cfs_probe_outputs.py','cfs_native_weather.py',
    'cfs_fixed_spatial.py','prepare_gdex_cfs_subset_probes.py','analyze_gdex_cfs_days.py',
    'replay_cfs_fixed_evidence.py','analyze_cfs_fixed_campaign.py','inputs.json')


def bootstrap(runtime):
    runtime=Path(runtime).resolve();folder=runtime/FOLDER
    records=json.loads((runtime/'fixed_day_analysis_freeze.json').read_bytes())
    if (Path(__file__).resolve().parent!=folder or len(records)!=len(NAMES)
        or {Path(x['path']).name for x in records}!=set(NAMES)):
        raise ValueError('analysis_preimport_freeze_scope')
    for item in records:
        path=Path(item['path']).resolve();raw=path.read_bytes()
        if path.parent!=folder or len(raw)!=item['bytes'] or hashlib.sha256(raw).hexdigest()!=item['sha256']:
            raise ValueError('analysis_preimport_source_changed')


if __name__=='__main__' and '--execute' in sys.argv:
    try:bootstrap(sys.argv[sys.argv.index('--runtime')+1])
    except Exception:
        print(json.dumps({'complete':False,'failure':'analysis_preimport_bootstrap_refused'}))
        raise SystemExit(2)

import gdex_authenticated_metadata as access
import run_cfs_fixed_day_campaign as campaign
import analyze_gdex_cfs_days as analyzer

def prepare(runtime):
    runtime=Path(runtime).resolve();folder=runtime/FOLDER
    if folder.exists():raise ValueError('analysis_already_prepared')
    frozen=access.read_json(runtime/'campaign_freeze.json')
    for item in frozen:access.verify(item)
    inputs={name:access.identity(runtime/filename) for name,filename in
        [('campaign',campaign.FOLDER+'/campaign.json'),('accepted','daily_submit_receipt.json'),
         ('capture','daily_capture_receipt.json')]}
    folder.mkdir()
    names=(*campaign.SOURCES,Path(__file__).name)
    old={Path(x['path']).name:x for x in frozen}
    for name in names:
        source=Path(__file__).parent/name
        if name in old:
            actual=access.identity(source)
            if (actual['bytes'],actual['sha256'])!=(old[name]['bytes'],old[name]['sha256']):
                raise ValueError('analysis_source_differs_from_actual_campaign')
        shutil.copyfile(source,folder/name)
    access.immutable_json(folder/'inputs.json',inputs)
    access.immutable_json(runtime/'fixed_day_analysis_freeze.json',
        [access.identity(folder/name) for name in (*names,'inputs.json')])
    return {'prepared':True,'network_requests':0,'entrypoint':str(folder/Path(__file__).name)}


def validate_campaign_receipts(inputs,manifest,accepted,captured):
    digest=manifest['daily_gate']['spatial_recipe_sha256']
    for receipt in (accepted,captured):
        if (receipt.get('complete') is not True or receipt.get('campaign')!=inputs['campaign']
            or receipt.get('spatial_recipe_sha256')!=digest):
            raise ValueError('actual_campaign_receipt_binding_mismatch')
    campaign.accepted_jobs(manifest,accepted)


def execute(runtime):
    runtime=Path(runtime).resolve();folder=runtime/FOLDER
    if Path(__file__).resolve().parent!=folder:raise ValueError('frozen_analysis_required')
    sources=access.read_json(runtime/'fixed_day_analysis_freeze.json')
    if len(sources)!=len(NAMES) or {Path(x['path']).name for x in sources}!=set(NAMES):
        raise ValueError('analysis_exact_freeze_scope')
    for item in sources:
        if Path(item['path']).parent!=folder:raise ValueError('analysis_source_path')
        access.verify(item)
    inputs=access.read_json(folder/'inputs.json')
    for item in inputs.values():access.verify(item)
    manifest=access.read_json(inputs['campaign']['path'])
    accepted=access.read_json(inputs['accepted']['path'])
    captured=access.read_json(inputs['capture']['path'])
    validate_campaign_receipts(inputs,manifest,accepted,captured)
    draft=copy.deepcopy(manifest['daily_gate'])
    draft.update(actual_campaign=inputs['campaign'],accepted_submissions=inputs['accepted'],
        interpretation='actual_issued_controls_for_offline_numeric_diagnostics')
    for job in draft['jobs']:
        # The review-only gate remains unchanged. The separately authorized,
        # actually issued campaign supplies readiness for this analysis copy.
        job['diagnostic_subset_submission_ready']=True
        job['execution_authorized']=True
    draft_path=runtime/'authorized_daily_analysis_draft.json';access.immutable_json(draft_path,draft)
    result=analyzer.analyze_days(draft,captured)
    result.update(spatial_recipe=draft['spatial_recipe'],original_draft=access.identity(draft_path),
        native_capture_receipt=inputs['capture'],execution_sources=[item for item in sources
            if Path(item['path']).name not in ('inputs.json',)],
        input_identities=[*inputs.values(),access.identity(draft_path),
            *[x['body'] for x in captured['records']]])
    access.immutable_json(runtime/'fixed_two_day_analysis.json',result)
    return {'complete':result['all_numeric_UTC_days_qualified'],
        'qualified_days':result['numerical_UTC_day_diagnostic_count'],
        'source_files':result['source_files'],'source_bytes':result['source_bytes'],
        'native_records_retained':result['native_records_retained'],'network_requests':0,'source_adopted':False}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runtime',required=True)
    p.add_argument('--execute',action='store_true');a=p.parse_args()
    result=execute(a.runtime) if a.execute else prepare(a.runtime)
    print(json.dumps(result));return 0 if result.get('complete',result.get('prepared')) else 2


if __name__=='__main__':raise SystemExit(main())
