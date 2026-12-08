#!/usr/bin/env python3
"""Recompute fixed-cell probe or UTC-day diagnostics in an offline interpreter."""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import socket
import sys


def identity(path):
    path=Path(path).resolve();raw=path.read_bytes()
    return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def replay(path):
    path=Path(path).resolve();expected=json.loads(path.read_bytes())
    sources=expected['execution_sources'];folder=Path(sources[0]['path']).parent
    if any(Path(x['path']).parent != folder for x in sources):raise ValueError('one_frozen_source_folder_required')
    inputs=[identity(path),*sources,*expected['input_identities']]
    for item in inputs:
        if identity(item['path']) != item:raise ValueError('bound_replay_evidence_changed')
    def denied(*args,**kwargs):raise RuntimeError('network_or_credentials_disabled')
    socket.socket.connect=denied;socket.socket.connect_ex=denied
    socket.create_connection=denied;socket.getaddrinfo=denied
    if any(name in sys.modules for name in ('cfs_native_weather','cfs_fixed_spatial','inspect_gdex_cfs_probe_outputs')):
        raise ValueError('fresh_interpreter_required')
    sys.path.insert(0,str(folder))
    inspector=importlib.import_module('inspect_gdex_cfs_probe_outputs')
    recipe=expected['spatial_recipe']
    draft=json.loads(Path(expected['original_draft']['path']).read_bytes())
    capture=json.loads(Path(expected['native_capture_receipt']['path']).read_bytes())
    if expected['kind']=='gdex_cfs_four_probe_inspection':
        pairs=[]
        for job in draft['jobs']:
            files=[r['body'] for r in capture['records'] if r['job']==job['id']]
            pairs.append((job,b''.join(Path(x['path']).read_bytes() for x in files)))
        actual=inspector.inspect_collection(pairs,spatial_recipe=recipe)
    elif expected['kind']=='gdex_cfs_two_UTC_day_native_parameter_diagnostics':
        analyzer=importlib.import_module('analyze_gdex_cfs_days')
        actual=analyzer.analyze_days(draft,capture)
    else:raise ValueError('unsupported_fixed_replay_role')
    comparison=dict(expected)
    if expected['kind']=='gdex_cfs_four_probe_inspection':
        comparison['reports']=[{k:v for k,v in row.items() if k!='source_files'} for row in expected['reports']]
    for key,value in actual.items():
        if comparison.get(key) != value:raise ValueError('fixed_replay_result_differs:'+key)
    for item in inputs:
        if identity(item['path']) != item:raise ValueError('replay_modified_evidence')
    return {'kind':'cfs_fixed_evidence_offline_replay','complete':True,
        'evidence':identity(path),'results_reproduced':True,
        'network_disabled_before_project_import':True,'network_requests':0,'credential_reads':0,
        'source_adopted':False,'model_fits_started':0,'input_identities':inputs}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence',required=True)
    p.add_argument('--output',required=True);a=p.parse_args()
    result=replay(a.evidence);out=Path(a.output)
    if out.exists():raise ValueError('immutable_replay_output_exists')
    out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'complete':True,'results_reproduced':True,'network_requests':0}))


if __name__=='__main__':main()
