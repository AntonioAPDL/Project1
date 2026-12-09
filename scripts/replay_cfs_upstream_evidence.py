#!/usr/bin/env python3
"""Reproduce upstream-soil evidence with network and credential reads disabled."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import sys

PROJECT_MODULES = ('inspect_cfs_upstream_soil', 'cfs_upstream_spatial',
    'cfs_fixed_spatial', 'cfs_native_weather', 'analyze_gdex_cfs_days',
    'inspect_gdex_cfs_probe_outputs', 'prepare_gdex_cfs_subset_probes',
    'gdex_authenticated_metadata', 'gdex_cfs_job_metadata', 'gdex_cfs_subset_capture',
    'cfs_bounded_capture')
SOURCES = (Path(__file__).name, *(name+'.py' for name in PROJECT_MODULES))


def identity(path):
    path = Path(path).resolve(); raw = path.read_bytes()
    return {'path':str(path), 'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}


def require(ok, reason):
    if not ok: raise ValueError(reason)


def replay(request_path):
    request_path = Path(request_path).resolve()
    request = json.loads(request_path.read_bytes())
    require(request.get('kind') == 'cfs_upstream_offline_replay_request'
            and request.get('mode') in ('probe','day'), 'replay_request_scope')
    source_rows = request['execution_sources']; root = Path(__file__).resolve().parent
    require(len(source_rows) == len(SOURCES)
            and {Path(row['path']).name for row in source_rows} == set(SOURCES), 'replay_exact_source_set')
    inputs = [identity(request_path), request['evidence'], *source_rows]
    for row in inputs:
        require(identity(row['path']) == row, 'replay_identity_changed')
    require(all(Path(row['path']).parent == root for row in source_rows), 'replay_one_frozen_folder')
    require(not any(name in sys.modules for name in PROJECT_MODULES), 'fresh_interpreter_required')
    blocked = {'network':0, 'credentials':0}

    def audit(event, args):
        if event in ('socket.connect','socket.getaddrinfo','urllib.Request',
                     'http.client.connect','ftplib.connect','subprocess.Popen','os.system'):
            blocked['network'] += 1
            raise RuntimeError('offline_replay_network_or_process_disabled')
        if event == 'open' and args and isinstance(args[0], (str,bytes)):
            name = str(args[0]).lower()
            if any(term in name for term in ('.netrc','gdex_token','earthdata_access',
                                             'gdex_access','/private/','/credentials')):
                blocked['credentials'] += 1
                raise RuntimeError('offline_replay_credentials_disabled')

    sys.addaudithook(audit)
    sys.path.insert(0,str(root))
    module = importlib.import_module('inspect_cfs_upstream_soil')
    expected = json.loads(Path(request['evidence']['path']).read_bytes())
    verifier = module.verify_probe_evidence if request['mode']=='probe' else module.verify_day_evidence
    verifier(expected)
    require(blocked == {'network':0,'credentials':0}, 'offline_replay_attempted_external_access')
    for name in PROJECT_MODULES:
        imported = sys.modules.get(name)
        if imported is not None:
            require(Path(imported.__file__).resolve().parent == root, 'replay_unfrozen_import')
    for row in inputs:
        require(identity(row['path']) == row, 'replay_modified_evidence')
    return {'kind':'cfs_upstream_offline_replay', 'mode':request['mode'], 'complete':True,
        'evidence':request['evidence'], 'execution_sources':source_rows, 'results_reproduced':True,
        'network_disabled_before_project_import':True, 'credential_access_disabled_before_project_import':True,
        'network_requests':0, 'credential_reads':0, 'source_adopted':False, 'model_fits_started':0}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args()
    result=replay(args.request)
    with Path(args.output).open('x') as stream:
        json.dump(result,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')
    print(json.dumps({key:result[key] for key in ('mode','complete','network_requests','credential_reads')}))


if __name__=='__main__':main()
