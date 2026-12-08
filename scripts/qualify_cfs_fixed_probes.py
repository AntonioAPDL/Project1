#!/usr/bin/env python3
"""Reassess retained native probes under a separately frozen soil definition."""
import argparse
import copy
import json
from pathlib import Path
import shutil
import sys

import cfs_fixed_spatial as fixed
import cfs_native_weather as native
import gdex_authenticated_metadata as access
import inspect_gdex_cfs_probe_outputs as inspector
import prepare_gdex_cfs_subset_probes as original

NAMES=('qualify_cfs_fixed_probes.py','cfs_fixed_spatial.py','cfs_native_weather.py',
       'gdex_authenticated_metadata.py','cfs_bounded_capture.py',
       'inspect_gdex_cfs_probe_outputs.py','prepare_gdex_cfs_subset_probes.py')
FOLDER='fixed_probe_sources'


def prepare(runtime,draft,captured,geography):
    runtime=Path(runtime).resolve();folder=runtime/FOLDER
    if folder.exists():raise ValueError('fixed_probe_sources_already_prepared')
    if not any(x.endswith('_runtime') for x in runtime.parts):raise ValueError('external_runtime_required')
    manifest={key:access.identity(path) for key,path in
              [('draft',draft),('captured',captured),('geography',geography)]}
    folder.mkdir(parents=True)
    for name in NAMES:shutil.copyfile(Path(__file__).parent/name,folder/name)
    access.immutable_json(folder/'inputs.json',manifest)
    access.immutable_json(runtime/'fixed_probe_freeze.json',
        [access.identity(folder/name) for name in (*NAMES,'inputs.json')])
    return {'prepared':True,'network_requests':0,'entrypoint':str(folder/Path(__file__).name)}


def execute(runtime):
    runtime=Path(runtime).resolve();folder=runtime/FOLDER
    if Path(__file__).resolve().parent != folder:raise ValueError('frozen_fixed_probe_entrypoint_required')
    sources=access.read_json(runtime/'fixed_probe_freeze.json')
    if {Path(x['path']).name for x in sources} != set(NAMES)|{'inputs.json'}:raise ValueError('fixed_probe_freeze_scope')
    for source in sources:
        if Path(source['path']).parent != folder:raise ValueError('fixed_probe_source_path')
        access.verify(source)
    inputs=access.read_json(folder/'inputs.json')
    for source in inputs.values():access.verify(source)
    recipe=fixed.build_recipe(inputs['draft']['path'],inputs['captured']['path'],
                              geography_evidence=inputs['geography'])
    fixed.verify_recipe_evidence(recipe)
    access.immutable_json(runtime/'spatial_recipe.json',recipe)
    draft=copy.deepcopy(access.read_json(inputs['draft']['path']))
    draft.update(spatial_recipe=recipe,spatial_recipe_sha256=fixed.recipe_digest(recipe))
    for job in draft['jobs']:
        job['spatial_selection']=fixed.selection_for(recipe,job['dataset'],job['variable'])
        job['spatial_recipe_sha256']=fixed.recipe_digest(recipe)
    draft_path=runtime/'fixed_probe_draft.json';access.immutable_json(draft_path,draft)
    captured=access.read_json(inputs['captured']['path']);pairs=[];raw_inputs=[]
    for job in draft['jobs']:
        files=[x['body'] for x in captured['records'] if x['job']==job['id']]
        for item in files:access.verify(item)
        raw_inputs.extend(files)
        pairs.append((job,b''.join(Path(x['path']).read_bytes() for x in files)))
    result=inspector.inspect_collection(pairs,spatial_recipe=recipe)
    result.update(original_draft=access.identity(draft_path),native_capture_receipt=inputs['captured'],
        input_identities=[*inputs.values(),access.identity(draft_path),*raw_inputs],
        execution_sources=[access.identity(module.__file__) for module in (inspector,native,fixed,original)])
    for report in result['reports']:
        report['source_files']=[x['body'] for x in captured['records'] if x['job']==report['job_id']]
    access.immutable_json(runtime/'fixed_probe_inspection.json',result)
    return {'complete':result['all_numeric_targets_qualified'],'numeric_passes':sum(
        x['selected_target_qualified'] for x in result['reports']),'messages':result['total_messages'],
        'network_requests':0,'source_adopted':False}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runtime',required=True)
    p.add_argument('--draft');p.add_argument('--captured');p.add_argument('--geography')
    p.add_argument('--execute',action='store_true');a=p.parse_args()
    result=execute(a.runtime) if a.execute else prepare(a.runtime,a.draft,a.captured,a.geography)
    print(json.dumps(result));return 0 if result.get('complete',result.get('prepared')) else 2


if __name__=='__main__':raise SystemExit(main())
