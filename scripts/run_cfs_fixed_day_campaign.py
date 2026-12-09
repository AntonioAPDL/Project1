#!/usr/bin/env python3
"""Finite, frozen execution of four qualified CFS daily diagnostic requests.

Each stage is invoked explicitly. POSTs are never retried; status has at most
two observations per job. Existing capture history and source closures persist.
"""
from __future__ import annotations

import argparse
import copy
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sys
from datetime import datetime, timedelta, timezone

FOLDER = 'daily_campaign_frozen'
SOURCES = ('run_cfs_fixed_day_campaign.py', 'cfs_bounded_capture.py',
    'gdex_authenticated_metadata.py', 'gdex_cfs_subset_capture.py',
    'gdex_cfs_job_metadata.py', 'capture_gdex_cfs_outputs.py',
    'prepare_gdex_cfs_daily_gate.py', 'inspect_gdex_cfs_probe_outputs.py',
    'cfs_native_weather.py', 'cfs_fixed_spatial.py', 'prepare_gdex_cfs_subset_probes.py',
    'analyze_gdex_cfs_days.py', 'replay_cfs_fixed_evidence.py')


def bootstrap(runtime):
    folder=Path(runtime).resolve()/FOLDER
    records=json.loads((Path(runtime)/'campaign_freeze.json').read_bytes())
    if (Path(__file__).resolve().parent != folder or len(records)!=len(SOURCES)+1
        or {Path(x['path']).name for x in records} != set(SOURCES)|{'campaign.json'}):
        raise ValueError('preimport_frozen_scope')
    for item in records:
        path=Path(item['path']).resolve();raw=path.read_bytes()
        if path.parent!=folder or len(raw)!=item['bytes'] or hashlib.sha256(raw).hexdigest()!=item['sha256']:
            raise ValueError('preimport_frozen_source_changed')


if __name__=='__main__' and '--execute' in sys.argv:
    try:
        bootstrap(sys.argv[sys.argv.index('--runtime')+1])
    except Exception:
        print(json.dumps({'complete':False,'failure':'fixed_daily_preimport_bootstrap_refused'}))
        raise SystemExit(2)

import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access
import gdex_cfs_subset_capture as submitter
import gdex_cfs_job_metadata as metadata
import capture_gdex_cfs_outputs as outputs
import prepare_gdex_cfs_daily_gate as day_gate

POLICY = dict(capture.POLICY, C=capture.PACKAGE_C_POLICY)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def fork_preserved(parent, runtime, preserved_policy=None):
    """Fork a closed capture without resetting policy or lifetime history.

    Existing callers retain the exact A/B/C40 contract. A future collector may
    explicitly preserve the named, evidence-bound two-document A42 amendment;
    selecting it never applies an amendment to an older parent automatically.
    """
    selected = capture.validate_policy(POLICY if preserved_policy is None else preserved_policy)
    require(selected in (POLICY, capture.SOURCE_EVIDENCE_POLICY), 'unsupported_preserved_policy')
    parent, runtime = Path(parent).resolve(), Path(runtime).resolve()
    source, target = parent/'capture', runtime/'capture'
    require(parent != runtime and parent not in runtime.parents and not target.exists(), 'fresh_runtime_required')
    require(any(x.endswith('_runtime') for x in runtime.parts), 'runtime_outside_git_required')
    runtime.mkdir(parents=True, exist_ok=True)
    with (source/'operation.lock').open('rb') as op, (source/'state.lock').open('rb') as lock:
        fcntl.flock(op, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(lock, fcntl.LOCK_SH)
        before = [access.identity(source/name) for name in ('state.json', 'journal.jsonl')]
        state = access.read_json(source/'state.json')
        require(state == access._last_state(source/'journal.jsonl') and state['policy'] == selected
            and state.get('policy_amendments'), 'closed_amended_parent_required')
        if selected == capture.SOURCE_EVIDENCE_POLICY:
            # Same exact amendment checks as BoundedCapture.__init__, while
            # retaining these already-held locks and never rewriting a parent
            # cache. The shared scope validator verifies both bound files.
            amendment = state['policy_amendments'][-1]
            require(amendment.get('kind') == 'cfs_source_evidence_policy_amendment'
                and amendment.get('prior_policy') == POLICY
                and amendment.get('new_policy') == capture.SOURCE_EVIDENCE_POLICY
                and len(set(amendment.get('prior_A_logical_keys', []))) == 40
                and set(amendment['prior_A_logical_keys']) <= set(state['packages']['A']['logical_keys']),
                'exact_source_evidence_amendment_required')
            capture.BoundedCapture._source_evidence_scope(amendment['authorization'], amendment['manifest'])
        require(not state['active'] and not state['reserved_bytes']
            and all(not v['active'] and not v['reserved_bytes'] for v in state['packages'].values()),
            'active_parent_refused')
        current = [a for q in state['requests'].values() for a in q['attempt_records'] if not a.get('imported')]
        for name, budget in [('all', state), *state['packages'].items()]:
            rows = current if name == 'all' else [a for a in current if a['package'] == name]
            require(budget['attempts'] == len(rows)
                and budget['charged_bytes'] == sum(a.get('charged_bytes', 0) for a in rows)
                and budget['observed_bytes'] == sum(a.get('observed_bytes', 0) for a in rows),
                'parent_accounting_mismatch')
        require(not state['hosts'].get('gdex.ucar.edu', {}).get('blocked'), 'gdex_host_closed')
        require(shutil.disk_usage(runtime).free >= capture.MINIMUM_FREE_BYTES+32*1024**2,
                'free_space_reserve')
        rebound = copy.deepcopy(state); mapping = {}
        (target/'responses').mkdir(parents=True)
        for request in rebound['requests'].values():
            for item in [request.get('cache'), *request['attempt_records']]:
                if not item or not item.get('path'):
                    continue
                old = Path(item['path']).resolve()
                require((source/'responses').resolve() in old.parents, 'unbound_parent_response')
                access.verify({k:item[k] for k in ('path','bytes','sha256')})
                new = target/'responses'/('inherited_'+item['sha256']+'.response')
                if not new.exists(): shutil.copyfile(old, new)
                mapping[str(old)] = str(new); item['path'] = str(new)
        rebound['revision'] += 1
        shutil.copyfile(source/'journal.jsonl', target/'journal.jsonl')
        with (target/'journal.jsonl').open('ab') as stream:
            stream.write(capture.canonical({'at_utc':capture.now(), 'state':rebound,
                'state_sha256':capture.sha(capture.canonical(rebound))}))
        access.immutable_json(target/'state.json', rebound)
        for item in before: access.verify(item)
        result = {'kind':'cfs_closed_ABC_capture_fork', 'parent':before,
            'preserved_policy':selected,
            'baseline_attempts':state['attempts'], 'baseline_charged_bytes':state['charged_bytes'],
            'baseline_observed_bytes':state['observed_bytes'], 'baseline_packages':state['packages'],
            'host_states_preserved':state['hosts'], 'path_rebindings':mapping,
            'lifetime_and_service_history_preserved':True}
        access.immutable_json(runtime/'capture_fork.json', result)
        return result


def spatial_decision(path, recipe_sha256):
    decision=access.read_json(path)
    require(decision.get('kind') == 'cfs_fixed_spatial_qualification_decision'
        and decision.get('spatial_recipe_sha256') == recipe_sha256
        and decision.get('decision') == 'qualified_for_two_day_numeric_diagnostics'
        and decision.get('source_adopted') is False and decision.get('model_fits_started') == 0,
        'geographic_qualification_decision_required')
    access.verify(decision['geographic_assessment'])
    return decision


def prepare(runtime, draft, probe_gate, parent, spatial_decision_path=None):
    runtime = Path(runtime).resolve()
    require(not (runtime/FOLDER).exists(), 'campaign_already_prepared')
    gate = day_gate.build(draft, probe_gate)
    require(gate['runnable_plan_prepared'] is True and len(gate['jobs']) == 4,
            'all_four_spatial_probes_required')
    require(gate.get('spatial_recipe_sha256') and gate.get('spatial_recipe'), 'fixed_recipe_required')
    spatial_decision(spatial_decision_path, gate['spatial_recipe_sha256'])
    fork = fork_preserved(parent, runtime)
    collector = capture.BoundedCapture(runtime/'capture', policy=POLICY)
    b = collector.snapshot()['packages']['B']
    # Four POSTs, up to eight status GETs, four file lists and sixteen raw files.
    require(b['attempts']+32 <= POLICY['B']['attempts']
        and b['charged_bytes']+25*1024**2 <= POLICY['B']['bytes']
        and len(b['logical_keys'])+28 <= POLICY['B']['logical_requests'], 'remaining_campaign_budget')
    folder = runtime/FOLDER; folder.mkdir()
    src = Path(__file__).resolve().parent
    for name in SOURCES: shutil.copyfile(src/name, folder/name)
    manifest = {'kind':'cfs_fixed_four_daily_campaign', 'daily_gate':gate,
        'draft':access.identity(draft), 'probe_gate':access.identity(probe_gate),
        'spatial_decision':access.identity(spatial_decision_path),
        'fork':access.identity(runtime/'capture_fork.json'),
        'source_adopted':False, 'model_fits_started':0,
        'execution_authorization':'owner_authorized_fixed_soil_and_two_day_qualification',
        'maximum_submissions':4, 'maximum_status_observations_per_job':2,
        'maximum_native_files':16, 'maximum_native_bytes':8*1024**2,
        'package':'B', 'automatic_retries':0,
        'deadline_utc':(datetime.now(timezone.utc)+timedelta(hours=2)).isoformat()}
    access.immutable_json(folder/'campaign.json', manifest)
    access.immutable_json(runtime/'campaign_freeze.json',
        [access.identity(folder/name) for name in (*SOURCES, 'campaign.json')])
    return {'prepared':True, 'network_requests':0, 'entrypoint':str(folder/Path(__file__).name),
        'baseline_attempts':fork['baseline_attempts']}


def verify(runtime):
    runtime = Path(runtime).resolve(); folder = runtime/FOLDER
    frozen = access.read_json(runtime/'campaign_freeze.json')
    require({Path(x['path']).name for x in frozen} == set(SOURCES)|{'campaign.json'}
        and len(frozen) == len(SOURCES)+1, 'freeze_scope')
    for item in frozen:
        require(Path(item['path']).resolve().parent == folder, 'freeze_path')
        access.verify(item)
    manifest = access.read_json(folder/'campaign.json')
    for key in ('draft','probe_gate','fork','spatial_decision'): access.verify(manifest[key])
    spatial_decision(manifest['spatial_decision']['path'], manifest['daily_gate']['spatial_recipe_sha256'])
    actual = day_gate.build(manifest['draft']['path'], manifest['probe_gate']['path'])
    require(actual == manifest['daily_gate'] and actual['runnable_plan_prepared'], 'daily_gate_changed')
    return manifest


def accepted_jobs(manifest, accepted):
    expected={job['id']:job for job in manifest['daily_gate']['jobs']}
    rows=accepted.get('records',[])
    require(accepted.get('complete') is True and len(expected)==len(rows)==4
        and {row.get('job') for row in rows}==set(expected)
        and len({row.get('request_id') for row in rows})==4, 'four_exact_accepted_jobs_required')
    for row in rows:
        access.verify(row['receipt']);receipt=access.read_json(row['receipt']['path'])
        raw=capture.canonical(expected[row['job']]['control'])
        require(receipt.get('kind')=='gdex_cfs_subset_submission'
            and receipt.get('application_qualified') is True
            and receipt.get('request_id')==row['request_id']
            and metadata.request_index(row['request_id'])==row['request_id']
            and receipt.get('request_body_sha256')==capture.sha(raw)
            and receipt.get('request_body_bytes')==len(raw), 'accepted_job_control_identity_mismatch')
        access.verify(receipt['body'])
        require(submitter.qualify_submission_response(access.read_json(receipt['body']['path']))==row['request_id'],
                'accepted_job_response_identity_mismatch')
    return rows


def execute(runtime, stage, token_file=None):
    runtime = Path(runtime).resolve()
    require(Path(__file__).resolve().parent == runtime/FOLDER, 'frozen_entrypoint_required')
    with (runtime/'campaign.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest = verify(runtime)
        for name in SOURCES:
            module=sys.modules.get(Path(name).stem)
            if module is not None and Path(module.__file__).resolve().parent!=runtime/FOLDER:
                raise ValueError('campaign_dependency_import_not_frozen')
        require(datetime.now(timezone.utc) <= datetime.fromisoformat(manifest['deadline_utc']), 'campaign_deadline')
        output = runtime/('daily_'+stage+'_receipt.json')
        require(not output.exists(), 'stage_already_closed')
        collector = capture.BoundedCapture(runtime/'capture', policy=POLICY)
        rows, failure = [], None
        try:
            if stage == 'submit':
                token = access.read_private_token(token_file)
                for job in manifest['daily_gate']['jobs']:
                    result = submitter.submit_once(collector, job['control'], token, package='B')
                    require(result['application_qualified'] is True, 'submission_not_qualified')
                    receipt = runtime/(job['id']+'_submission.json'); access.immutable_json(receipt,result)
                    rows.append({'job':job['id'], 'request_id':result['request_id'],
                                 'receipt':access.identity(receipt)})
            else:
                accepted = access.read_json(runtime/'daily_submit_receipt.json')
                accepted_jobs(manifest,accepted)
                if stage in ('status','refresh','filelists'):
                    token = access.read_private_token(token_file)
                    for row in accepted['records']:
                        access.verify(row['receipt']); index = row['request_id']
                        if stage == 'refresh':
                            old,_ = metadata.cached_qualification(collector,metadata.task('status',index),token)
                            if old['completed']:
                                rows.append({'job':row['job'],'metadata':old,'skipped_completed':True});continue
                            require(old['pending'], 'only_pending_status_refresh')
                        result = metadata.fetch_job_metadata(collector,
                            'get_req_files' if stage == 'filelists' else 'status', index, token,
                            refresh=stage == 'refresh', package='B')
                        rows.append(dict(result,job=row['job']))
                        require(result['complete'], 'job_metadata_not_qualified')
                    if stage == 'filelists':
                        require(sum(x['metadata']['total_bytes'] for x in rows) <= manifest['maximum_native_bytes'],
                                'combined_listed_size_exceeds_bound')
                elif stage == 'capture':
                    lists = access.read_json(runtime/'daily_filelists_receipt.json')
                    require(lists['complete'] and len(lists['records']) == 4, 'qualified_filelists_required')
                    ids = {x['job']:x['request_id'] for x in accepted['records']}
                    require({x.get('job') for x in lists['records']}==set(ids)
                        and len({x.get('job') for x in lists['records']})==4
                        and all(x.get('request_index')==ids[x['job']] for x in lists['records']),
                        'filelists_job_identity_mismatch')
                    tasks = []
                    for row in lists['records']:
                        access.verify(row['body'])
                        status,_ = metadata.cached_qualification(collector,metadata.task('status',ids[row['job']]),None)
                        actual = metadata.qualify_envelope(access.read_json(row['body']['path']),
                            'get_req_files',ids[row['job']],status['job_identity'])
                        require(actual == row['metadata'], 'filelist_changed')
                        tasks.extend(outputs.native_task(row['job'],i,item) for i,item in enumerate(actual['files']))
                    require(0 < len(tasks) <= manifest['maximum_native_files']
                        and sum(t['listed_bytes'] for t in tasks) <= manifest['maximum_native_bytes'], 'raw_output_scope')
                    collector.register_manifest('fixed_soil_two_daily_native_outputs', tasks, 'B')
                    for task in tasks:
                        body,_ = collector.fetch(task)
                        require(len(body) == task['listed_bytes'] and body[:4] == b'GRIB' and body[7] == 2,
                                'native_body_not_exact_GRIB2')
                        rows.append({'job':task['job'],'filename':task['filename'],
                                     'body':access.identity(collector.response_path(task))})
                else: raise ValueError('unknown_stage')
        except BaseException:
            failure = 'daily_'+stage+'_stopped_no_automatic_retry'
        result = {'kind':'cfs_fixed_daily_'+stage, 'stage':stage,'at_utc':capture.now(),
            'complete':failure is None and bool(rows), 'failure':failure,'records':rows,
            'campaign':access.identity(runtime/FOLDER/'campaign.json'),
            'spatial_recipe_sha256':manifest['daily_gate']['spatial_recipe_sha256'],
            'cumulative_resources':collector.summary(),'source_adopted':False,'model_fits_started':0}
        access.immutable_json(output,result)
        return {'complete':result['complete'],'failure':failure,'records':len(rows)}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime',required=True);p.add_argument('--draft');p.add_argument('--probe-gate')
    p.add_argument('--parent');p.add_argument('--token-file');p.add_argument('--spatial-decision')
    p.add_argument('--stage',choices=('submit','status','refresh','filelists','capture'))
    p.add_argument('--execute',action='store_true');a=p.parse_args(argv)
    try:
        result=execute(a.runtime,a.stage,a.token_file) if a.execute else prepare(
            a.runtime,a.draft,a.probe_gate,a.parent,a.spatial_decision)
        print(json.dumps(result));return 0 if result.get('complete',result.get('prepared')) else 2
    except Exception:
        print(json.dumps({'complete':False,'failure':'fixed_daily_preparation_or_execution_refused'}));return 2


if __name__ == '__main__': raise SystemExit(main())
