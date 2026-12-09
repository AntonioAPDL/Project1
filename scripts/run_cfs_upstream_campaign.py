#!/usr/bin/env python3
"""Execute two explicitly scoped SOILW jobs per upstream qualification stage."""
from __future__ import annotations
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sys
import math
from datetime import datetime,timezone,timedelta

SOURCES=('run_cfs_upstream_campaign.py','run_cfs_fixed_day_campaign.py',
 'gdex_cfs_subset_capture.py','gdex_cfs_job_metadata.py','gdex_authenticated_metadata.py',
 'cfs_bounded_capture.py','capture_gdex_cfs_outputs.py','prepare_gdex_cfs_daily_gate.py',
 'inspect_gdex_cfs_probe_outputs.py','cfs_native_weather.py','cfs_fixed_spatial.py',
 'prepare_gdex_cfs_subset_probes.py','analyze_gdex_cfs_days.py','replay_cfs_fixed_evidence.py',
 'cfs_upstream_spatial.py','inspect_cfs_upstream_soil.py')

CONTINUATION = '--continuation' in sys.argv


def prefix(phase):
    if CONTINUATION and phase!='probe':raise ValueError('continuation_probe_only')
    return 'upstream_'+phase+('_continuation' if CONTINUATION else '')


def folder(runtime,phase):return Path(runtime).resolve()/(prefix(phase)+'_sources')


def bootstrap(runtime,phase):
    root=folder(runtime,phase)
    rows=json.loads((Path(runtime)/(prefix(phase)+'_freeze.json')).read_bytes())
    if Path(__file__).resolve().parent!=root or len(rows)!=len(SOURCES)+1 \
       or {Path(x['path']).name for x in rows}!=set(SOURCES)|{'campaign.json'}:
        raise ValueError('upstream_preimport_scope')
    for row in rows:
        p=Path(row['path']).resolve();raw=p.read_bytes()
        if p.parent!=root or len(raw)!=row['bytes'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:
            raise ValueError('upstream_preimport_identity')


if __name__=='__main__' and '--execute' in sys.argv:
    try:bootstrap(sys.argv[sys.argv.index('--runtime')+1],sys.argv[sys.argv.index('--phase')+1])
    except Exception:
        print(json.dumps({'complete':False,'failure':'upstream_bootstrap_refused'}));raise SystemExit(2)

import run_cfs_fixed_day_campaign as base
import gdex_authenticated_metadata as access
import gdex_cfs_subset_capture as submitter
import gdex_cfs_job_metadata as metadata
import cfs_bounded_capture as capture
import capture_gdex_cfs_outputs as outputs
import prepare_gdex_cfs_subset_probes as original
import analyze_gdex_cfs_days as analyzer
import cfs_upstream_spatial as spatial


def require(ok,why):
    if not ok:raise ValueError(why)


def validate_plan(plan,phase):
    require(plan.get('kind')=='cfs_upstream_soil_campaign_plan' and plan.get('phase')==phase
        and plan.get('source_adopted') is False and plan.get('model_fits_started')==0,
        'upstream_plan_scope')
    jobs=plan.get('jobs',[])
    require(len(jobs)==2 and {x.get('dataset') for x in jobs}==set(original.DATASETS)
        and len({x.get('id') for x in jobs})==2,'two_distinct_soil_roles')
    for dependency in plan['dependencies']:access.verify(dependency)
    for key in ('geometry_proposal','basin_payload'):
        access.verify(plan[key]);require(plan[key] in plan['dependencies'],'geometry_dependency_required')
    proposal=access.read_json(plan['geometry_proposal']['path'])
    require(proposal==spatial.build_candidate_campaign(access.read_json(plan['basin_payload']['path'])),
            'geometry_must_rebuild_from_bound_basin')
    require(plan['candidate_boxes']=={p['dataset']:p['soil_query_bbox'] for p in proposal['plans']},
            'candidate_boxes_must_follow_geography')
    for job in jobs:
        spec=original.DATASETS[job['dataset']];control=job['control']
        date=spec['day'].replace('-','');next_day=(datetime.fromisoformat(spec['day'])+timedelta(days=1)).strftime('%Y%m%d')
        expected=date+'0000/to/'+(date+'0600' if phase=='probe' else next_day+'0000')
        require(set(control)==original.CONTROL_KEYS and all(type(v) is str for v in control.values())
            and control['dataset']==spec['legacy'] and control['date']==expected
            and control['param']=='SOILW' and control['level']=='DBLL:0.1,0'
            and control['product']=='6-hour Forecast' and control['gridproj']=='gaussLatLon'
            and control['griddef']==spec['griddef'],'exact_upstream_native_soil_controls')
        expected_box=plan['candidate_boxes'][job['dataset']]
        require({k:control[k] for k in ('nlat','slat','wlon','elon')}==expected_box,
                'spatial_query_box_binding')
        require(36<float(control['slat'])<float(control['nlat'])<38
            and -124<float(control['wlon'])<float(control['elon'])<-120,
            'bounded_native_box')
        latitudes=original.gaussian_latitudes(spec['ny'])
        rows=sum(float(control['slat'])<=lat<=float(control['nlat']) for lat in latitudes)
        step=360/spec['nx']
        columns=math.floor((float(control['elon'])%360)/step)-math.ceil((float(control['wlon'])%360)/step)+1
        require(0<rows*columns<=64,'upstream_native_query_point_limit')
        analyzer.metadata_crosswalk(job)
    if phase=='day':
        result=access.read_json(plan['probe_qualification']['path']);access.verify(plan['probe_qualification'])
        require(result.get('all_selected_probe_targets_qualified') is True
            and result.get('source_adopted') is False
            and result.get('candidate_boxes')==plan['candidate_boxes'],'upstream_probe_gate_required')
        import inspect_cfs_upstream_soil as inspection
        inspection.verify_probe_evidence(result)
        probe_plan=access.read_json(result['inputs']['plan']['path'])
        require(all(plan[key]==probe_plan[key] for key in ('geometry_proposal','basin_payload')),
                'day_must_preserve_verified_probe_geometry')
    if CONTINUATION:
        decision=plan['manual_recovery_decision'];access.verify(decision)
        require(decision in plan['dependencies'],'continuation_decision_dependency_required')
        details=access.read_json(decision['path'])
        require(details.get('kind')=='cfs_upstream_manual_submission_recovery_decision'
            and details.get('phase')=='probe' and details.get('automatic_retry') is False
            and details.get('max_recovery_attempts')==1,'explicit_continuation_scope')
    return plan


def prepare(runtime,phase,plan_path,parent=None):
    runtime=Path(runtime).resolve();plan=validate_plan(access.read_json(plan_path),phase)
    root=folder(runtime,phase);require(not root.exists(),'upstream_phase_already_prepared')
    if phase=='probe' and not CONTINUATION:base.fork_preserved(parent,runtime)
    require((runtime/'capture/state.json').exists(),'preserved_capture_required')
    collector=capture.BoundedCapture(runtime/'capture',policy=base.POLICY);state=collector.snapshot();b=state['packages']['B']
    require(not state['active'] and not state['reserved_bytes'] and b['attempts']+16<=base.POLICY['B']['attempts']
        and b['charged_bytes']+17*1024**2<=base.POLICY['B']['bytes']
        and len(b['logical_keys'])+14<=base.POLICY['B']['logical_requests'],'remaining_upstream_allowance')
    root.mkdir()
    for name in SOURCES:shutil.copyfile(Path(__file__).parent/name,root/name)
    manifest={'plan':plan,'original_plan':access.identity(plan_path),
      'deadline_utc':(datetime.now(timezone.utc)+timedelta(hours=2)).isoformat(),
      'maximum_raw_bytes':8*1024**2,'maximum_raw_files':8,'source_adopted':False,
      'maximum_status_observations':2,'automatic_retries':0,'package':'B'}
    access.immutable_json(root/'campaign.json',manifest)
    access.immutable_json(runtime/(prefix(phase)+'_freeze.json'),
      [access.identity(root/name) for name in (*SOURCES,'campaign.json')])
    return {'prepared':True,'network_requests':0,'entrypoint':str(root/Path(__file__).name)}


def verify(runtime,phase):
    root=folder(runtime,phase);rows=access.read_json(Path(runtime)/(prefix(phase)+'_freeze.json'))
    require(len(rows)==len(SOURCES)+1 and {Path(x['path']).name for x in rows}==set(SOURCES)|{'campaign.json'},'freeze_scope')
    for row in rows:
        require(Path(row['path']).parent==root,'freeze_folder');access.verify(row)
    for name in SOURCES:
        module=sys.modules.get(Path(name).stem)
        if module is not None:require(Path(module.__file__).resolve().parent==root,'unfrozen_dependency')
    manifest=access.read_json(root/'campaign.json');access.verify(manifest['original_plan'])
    require(validate_plan(manifest['plan'],phase)==access.read_json(manifest['original_plan']['path']),'plan_changed')
    return manifest


def accepted_jobs(manifest,receipt):
    jobs={x['id']:x for x in manifest['plan']['jobs']};rows=receipt.get('records',[])
    require(receipt.get('complete') is True and len(rows)==2 and {x.get('job') for x in rows}==set(jobs)
        and len({x.get('request_id') for x in rows})==2,'two_exact_accepted_jobs')
    for row in rows:
        access.verify(row['receipt']);sub=access.read_json(row['receipt']['path']);raw=capture.canonical(jobs[row['job']]['control'])
        require(sub.get('application_qualified') is True and sub.get('request_id')==row['request_id']
          and sub.get('request_body_sha256')==capture.sha(raw) and sub.get('request_body_bytes')==len(raw),'submission_control_binding')
        access.verify(sub['body'])
        require(submitter.qualify_submission_response(access.read_json(sub['body']['path']))==row['request_id'],'submission_response_binding')
    return rows


def execute(runtime,phase,stage,token_file=None):
    runtime=Path(runtime).resolve();root=folder(runtime,phase)
    require(Path(__file__).resolve().parent==root,'frozen_entrypoint')
    with (runtime/'upstream_campaign.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        manifest=verify(runtime,phase)
        require(datetime.now(timezone.utc)<=datetime.fromisoformat(manifest['deadline_utc']),'campaign_deadline')
        output=runtime/(prefix(phase)+'_'+stage+'.json');require(not output.exists(),'closed_stage')
        collector=capture.BoundedCapture(runtime/'capture',policy=base.POLICY);rows=[];failure=None
        try:
            if stage=='submit':
                token=access.read_private_token(token_file)
                for job in manifest['plan']['jobs']:
                    kwargs={}
                    if CONTINUATION:
                        decision=manifest['plan']['manual_recovery_decision']
                        if job['id']==access.read_json(decision['path'])['recovered_job']:
                            kwargs['manual_recovery']=decision
                    result=submitter.submit_once(collector,job['control'],token,package='B',**kwargs)
                    path=runtime/(job['id']+('_continuation' if CONTINUATION else '')+'_submission.json');access.immutable_json(path,result)
                    rows.append({'job':job['id'],'request_id':result['request_id'],'receipt':access.identity(path)})
                    require(result['application_qualified'],'submission_refused')
            else:
                submitted=access.read_json(runtime/(prefix(phase)+'_submit.json'));accepted_jobs(manifest,submitted)
                require(submitted.get('campaign')==access.identity(root/'campaign.json')
                    and submitted.get('phase')==phase,'accepted_campaign_binding')
                if stage in ('status','refresh','filelists'):
                    token=access.read_private_token(token_file)
                    for item in submitted['records']:
                        if stage=='refresh':
                            old,_=metadata.cached_qualification(collector,metadata.task('status',item['request_id']),token)
                            if old['completed']:rows.append({'job':item['job'],'metadata':old,'skipped_completed':True});continue
                            require(old['pending'],'pending_refresh_required')
                        result=metadata.fetch_job_metadata(collector,'get_req_files' if stage=='filelists' else 'status',
                          item['request_id'],token,refresh=stage=='refresh',package='B')
                        rows.append(dict(result,job=item['job']));require(result['complete'],'metadata_unqualified')
                    if stage=='filelists':require(sum(x['metadata']['total_bytes'] for x in rows)<=manifest['maximum_raw_bytes'],'listed_size_bound')
                elif stage=='capture':
                    listing=access.read_json(runtime/(prefix(phase)+'_filelists.json'))
                    ids={x['job']:x['request_id'] for x in submitted['records']}
                    require(listing.get('complete') is True and len(listing['records'])==2
                      and listing.get('campaign')==access.identity(root/'campaign.json')
                      and listing.get('phase')==phase
                      and {x.get('job') for x in listing['records']}==set(ids)
                      and all(x.get('request_index')==ids[x['job']] for x in listing['records']),'filelist_role_binding')
                    tasks=[]
                    for item in listing['records']:
                        access.verify(item['body']);status,_=metadata.cached_qualification(collector,metadata.task('status',ids[item['job']]),None)
                        actual=metadata.qualify_envelope(access.read_json(item['body']['path']),'get_req_files',ids[item['job']],status['job_identity'])
                        require(actual==item['metadata'],'filelist_changed')
                        tasks.extend(outputs.native_task(item['job'],i,x) for i,x in enumerate(actual['files']))
                    require(0<len(tasks)<=manifest['maximum_raw_files'] and sum(x['listed_bytes'] for x in tasks)<=manifest['maximum_raw_bytes'],'native_scope')
                    collector.register_manifest('upstream_'+phase+'_native',tasks,'B')
                    for task in tasks:
                        body,_=collector.fetch(task)
                        require(len(body)==task['listed_bytes'] and body[:4]==b'GRIB' and body[7]==2,'exact_native_body')
                        rows.append({'job':task['job'],'filename':task['filename'],'body':access.identity(collector.response_path(task))})
                else:raise ValueError('unknown_stage')
        except BaseException:failure='upstream_'+phase+'_'+stage+'_stopped_no_retry'
        result={'kind':'cfs_upstream_campaign_receipt','phase':phase,'stage':stage,'at_utc':capture.now(),
          'campaign':access.identity(root/'campaign.json'),'complete':failure is None and bool(rows),'failure':failure,
          'records':rows,'cumulative_resources':collector.summary(),'source_adopted':False,'model_fits_started':0}
        access.immutable_json(output,result)
        return {'complete':result['complete'],'failure':failure,'records':len(rows)}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runtime',required=True)
    p.add_argument('--phase',choices=('probe','day'),required=True);p.add_argument('--plan');p.add_argument('--parent')
    p.add_argument('--stage',choices=('submit','status','refresh','filelists','capture'));p.add_argument('--token-file')
    p.add_argument('--execute',action='store_true');p.add_argument('--continuation',action='store_true');a=p.parse_args()
    try:result=execute(a.runtime,a.phase,a.stage,a.token_file) if a.execute else prepare(a.runtime,a.phase,a.plan,a.parent)
    except Exception:result={'complete':False,'failure':'upstream_preparation_or_execution_refused'}
    print(json.dumps(result));return 0 if result.get('complete',result.get('prepared')) else 2


if __name__=='__main__':raise SystemExit(main())
