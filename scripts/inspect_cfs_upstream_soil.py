#!/usr/bin/env python3
"""Offline source-bound upstream SOILW probe and UTC-day diagnostics.

Selected global nodes are frozen by the geometry/bitmap probe. Daily values
cannot alter that selection. None of these diagnostics adopts a data source.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import analyze_gdex_cfs_days as daily
import cfs_upstream_spatial as spatial
import gdex_authenticated_metadata as access
import gdex_cfs_job_metadata as job_metadata
import gdex_cfs_subset_capture as submitter
import prepare_gdex_cfs_subset_probes as original


def require(ok,reason):
    if not ok:raise ValueError(reason)


def identity(path):return access.identity(Path(path).resolve())


def bound_json(record):
    require(type(record.get('bytes')) is int and 0<record['bytes']<=4*1024**2,'Bounded JSON identity required')
    access.verify(record)
    return access.read_json(record['path'])


def _receipt(value,campaign,phase,stage):
    require(value.get('kind')=='cfs_upstream_campaign_receipt' and value.get('complete') is True
        and value.get('campaign')==campaign and value.get('phase')==phase and value.get('stage')==stage
        and value.get('source_adopted') is False and value.get('model_fits_started')==0,
        'Actual campaign receipt binding differs')


def load_campaign(plan_path,capture_path,phase):
    """Rebuild geography and bind native files to exact accepted controls."""
    plan_id,capture_id=identity(plan_path),identity(capture_path)
    plan,captured=bound_json(plan_id),bound_json(capture_id)
    require(plan.get('kind')=='cfs_upstream_soil_campaign_plan' and plan.get('phase')==phase
        and plan.get('source_adopted') is False and plan.get('model_fits_started')==0,'Unregistered upstream plan')
    for dependency in plan['dependencies']:access.verify(dependency)
    require(plan['geometry_proposal'] in plan['dependencies'] and plan['basin_payload'] in plan['dependencies'],
            'Basin and geometry dependencies must be explicitly bound')
    proposal=bound_json(plan['geometry_proposal']);basin=bound_json(plan['basin_payload'])
    require(proposal==spatial.build_candidate_campaign(basin),'Candidate geometry does not rebuild from bound basin')
    require(plan['candidate_boxes']=={p['dataset']:p['soil_query_bbox'] for p in proposal['plans']},
            'Candidate query boxes differ from frozen geometry')
    jobs=plan['jobs'];require(len(jobs)==2 and {j['dataset'] for j in jobs}==set(spatial.DAYS)
        and len({j['id'] for j in jobs})==2,'Exactly two cohort SOIL roles required')
    for job in jobs:
        spec=original.DATASETS[job['dataset']];control=job['control'];day=spec['day'].replace('-','')
        finish=day+'0600' if phase=='probe' else (daily.day_start(spec['day'])+daily.timedelta(days=1)).strftime('%Y%m%d0000')
        require(job.get('variable')=='soil' and set(control)==original.CONTROL_KEYS
            and control.get('dataset')==spec['legacy'] and control.get('param')=='SOILW'
            and control.get('product')=='6-hour Forecast' and control.get('level')=='DBLL:0.1,0'
            and control.get('gridproj')=='gaussLatLon' and control.get('griddef')==spec['griddef']
            and control.get('date')==day+'0000/to/'+finish
            and {k:control[k] for k in ('nlat','slat','wlon','elon')}==plan['candidate_boxes'][job['dataset']],
            'Native SOIL controls or prospective spatial domain changed')
        daily.metadata_crosswalk(job)
    campaign_id=captured['campaign'];manifest=bound_json(campaign_id)
    require(manifest.get('original_plan')==plan_id and manifest.get('plan')==plan,
            'Capture campaign differs from the supplied original plan')
    _receipt(captured,campaign_id,phase,'capture')
    campaign_path=Path(campaign_id['path']).resolve();runtime=campaign_path.parent.parent
    prefix='upstream_'+phase
    allowed_folders={prefix+'_sources':prefix}
    if phase=='probe':allowed_folders['upstream_probe_continuation_sources']='upstream_probe_continuation'
    require(campaign_path.name=='campaign.json' and campaign_path.parent.name in allowed_folders,
            'Unregistered actual campaign folder')
    prefix=allowed_folders[campaign_path.parent.name]
    if prefix=='upstream_probe_continuation':
        decision=plan.get('manual_recovery_decision')
        require(isinstance(decision,dict) and decision in plan['dependencies'],
                'Continuation requires its explicit bound manual-recovery decision')
        recorded=bound_json(decision)
        require(recorded.get('kind')=='cfs_upstream_manual_submission_recovery_decision'
            and recorded.get('phase')=='probe' and recorded.get('automatic_retry') is False
            and type(recorded.get('max_recovery_attempts')) is int
            and recorded['max_recovery_attempts']==1,'Continuation manual-recovery scope differs')
    submit_id=identity(runtime/(prefix+'_submit.json'))
    listed_id=identity(runtime/(prefix+'_filelists.json'))
    submitted,listing=bound_json(submit_id),bound_json(listed_id)
    _receipt(submitted,campaign_id,phase,'submit');_receipt(listing,campaign_id,phase,'filelists')
    by_id={job['id']:job for job in jobs};accepted=submitted['records']
    require(len(accepted)==2 and {r['job'] for r in accepted}==set(by_id)
        and len({r['request_id'] for r in accepted})==2,'Exact distinct accepted cohort IDs required')
    request_ids={};inputs=[plan_id,capture_id,campaign_id,submit_id,listed_id,*plan['dependencies']]
    for row in accepted:
        response=bound_json(row['receipt']);inputs.append(row['receipt'])
        raw=spatial.canonical(by_id[row['job']]['control'])
        require(response.get('application_qualified') is True and response.get('request_id')==row['request_id']
            and response.get('request_body_sha256')==hashlib.sha256(raw).hexdigest()
            and response.get('request_body_bytes')==len(raw),'Accepted POST differs from exact controls')
        body=bound_json(response['body']);inputs.append(response['body'])
        require(submitter.qualify_submission_response(body)==row['request_id'],'Accepted POST identity differs')
        request_ids[row['job']]=row['request_id']
    listed=listing['records'];require(len(listed)==2 and {r['job'] for r in listed}==set(by_id),
                                   'Exact cohort output lists required')
    expected={}
    for row in listed:
        require(row.get('request_index')==request_ids[row['job']],'Output list job identity differs')
        body=bound_json(row['body']);inputs.append(row['body'])
        actual=job_metadata.qualify_envelope(body,'get_req_files',row['request_index'],row['metadata']['job_identity'])
        require(actual==row['metadata'],'Output list differs from retained provider body')
        for file in actual['files']:
            key=(row['job'],file['filename']);require(key not in expected,'Duplicate output filename')
            expected[key]=file['bytes']
    records=captured['records'];require(1<=len(records)<=8 and len(records)==len(expected),
                                      'Native file count differs from qualified output list')
    observed=set();groups={ds:[] for ds in spatial.DAYS};total=0
    for row in records:
        key=(row['job'],row['filename']);require(key in expected and key not in observed,'Unknown or duplicate native output')
        observed.add(key);evidence=row['body'];require(evidence['bytes']==expected[key],'Native output byte count differs')
        total+=evidence['bytes'];require(total<=8*1024**2,'Native collection exceeds 8MiB')
        spatial._body(evidence);inputs.append(evidence)
        groups[by_id[row['job']]['dataset']].append(row)
    require(observed==set(expected),'Incomplete qualified output collection')
    return plan,proposal,groups,inputs


def analyze_probe(plan_path,capture_path):
    plan,proposal,groups,inputs=load_campaign(plan_path,capture_path,'probe')
    classifications=[spatial.classify_soil_samples(p,groups[p['dataset']]) for p in proposal['plans']]
    comparison=spatial.build_spatial_result(proposal['plans'],classifications)
    qualified=all(r['selected_point'] is not None and r['selected_point_values_qualified'] for r in comparison['reports'])
    return {'kind':'cfs_upstream_soil_probe_qualification','all_selected_probe_targets_qualified':qualified,
        'candidate_boxes':plan['candidate_boxes'],'spatial_comparison':comparison,'classifications':classifications,
        'inputs':{'plan':identity(plan_path),'capture':identity(capture_path)},'input_identities':inputs,
        'boundary_scope':[p['boundary_scope'] for p in proposal['plans']],
        'full_history_support_qualified':False,'native_land_mask_qualified':False,
        'geographic_suitability_approved':False,'source_adopted':False,'network_requests':0,
        'credentials_read':False,'model_fits_started':0}


def verify_probe_evidence(report):
    require(report.get('kind')=='cfs_upstream_soil_probe_qualification','Unrecognized probe report')
    for evidence in report['input_identities']:access.verify(evidence)
    require(analyze_probe(report['inputs']['plan']['path'],report['inputs']['capture']['path'])==report,
            'Probe evidence does not rebuild exactly')
    return report


def observe_selected(message,dataset,selected):
    """Read exactly one preselected global cell; never move away from a mask."""
    snap=spatial.fixed._snapshot(message,dataset,values=True);h=snap['headers'];time=spatial.native.native_time(h)
    require((h.get('discipline'),h.get('parameterCategory'),h.get('parameterNumber'))==(2,0,192),
            'Daily field differs from native SOILW')
    top,bottom=spatial.native._depth(h)
    require(math.isclose(top,0,abs_tol=1e-12) and math.isclose(bottom,.1,abs_tol=1e-12)
        and spatial.native._normalized_units(h.get('units')) in {'m3m-3','fraction','proportion','~','numeric','1'},
        'Daily soil layer or units differ')
    require(time['operator']=='instantaneous' and time['time_role']=='forecast'
        and time['start_utc']==time['end_utc']==time['valid_utc']
        and daily.stamp(time['end_utc'])-daily.stamp(time['reference_utc'])==daily.timedelta(hours=6)
        and daily.stamp(time['reference_utc']).hour in (0,6,12,18)
        and daily.stamp(time['reference_utc']).minute==daily.stamp(time['reference_utc']).second==0,
        'Daily soil time is not the declared six-hour forecast')
    key=(selected['global_row'],selected['global_column']);indices=[i for i,k in enumerate(snap['global_ids']) if k==key]
    require(len(indices)==1,'Fixed global cell is absent or ambiguous; substitution forbidden')
    i=indices[0];node=spatial.fixed._node(dataset,*key)
    require(all(math.isclose(selected[k],node[k],rel_tol=0,abs_tol=1e-9) for k in ('latitude','longitude')),
            'Preselected cell coordinates changed')
    masked=snap['bitmap'][i]==0;value=None if masked else snap['values'][i]
    require(not masked and type(value) in (int,float) and math.isfinite(value) and 0<=value<=1,
            'Fixed daily cell masked or physically invalid; substitution forbidden')
    return {'headers':h,'time':time,'native_time_status':'structurally_verified',
        'point':{'index':i,'latitude':node['latitude'],'longitude':node['longitude']%360,
            'normalized_longitude':node['longitude'],'global_row':key[0],'global_column':key[1],
            'value':value,'masked':False,'selection_rule':'fixed_upstream_probe_global_cell_no_substitution'}}


def analyze_day(plan_path,capture_path,probe_path,prior_draft_path,prior_capture_path):
    plan,proposal,groups,inputs=load_campaign(plan_path,capture_path,'day')
    probe_id=identity(probe_path);probe=verify_probe_evidence(bound_json(probe_id))
    require(probe['all_selected_probe_targets_qualified'] is True
        and plan.get('probe_qualification')==probe_id and probe['candidate_boxes']==plan['candidate_boxes'],
        'Daily plan differs from verified fixed probe selection')
    require(bound_json(probe['inputs']['plan'])['geometry_proposal']==plan['geometry_proposal']
        and bound_json(probe['inputs']['plan'])['basin_payload']==plan['basin_payload'],
        'Daily geometry differs from qualified probe')
    prior_draft_id,prior_capture_id=identity(prior_draft_path),identity(prior_capture_path)
    prior_draft,prior_capture=bound_json(prior_draft_id),bound_json(prior_capture_id)
    prior=daily.analyze_days(prior_draft,prior_capture)
    ppt_reports={r['dataset']:r for r in prior['reports'] if r['variable']=='precipitation'}
    require(set(ppt_reports)==set(spatial.DAYS) and all(r['native_parameter_records_qualified'] for r in ppt_reports.values()),
            'Unchanged prior PPT UTC intervals are not qualified')
    selected={r['dataset']:r['selected_point'] for r in probe['spatial_comparison']['reports']}
    require(set(selected)==set(spatial.DAYS) and all(selected.values()),'Two fixed selected probe cells required')
    reports=[];days=[];total_messages=0
    for dataset,day in spatial.DAYS.items():
        records=[];chosen=[];excluded=[]
        for row in groups[dataset]:
            raw=spatial._body(row['body'])
            for offset,message in daily.split_daily_messages(raw):
                total_messages+=1;require(total_messages<=12,'Excessive daily SOIL record count')
                observation=observe_selected(message,dataset,selected[dataset])
                role,reason=daily.select_support('soil',observation['time'],day)
                record={'file':row['body'],'filename':row['filename'],'byte_offset':offset,
                    'message_sha256':hashlib.sha256(message).hexdigest(),'message_bytes':len(message),
                    'observation':observation,'selection':role,'exclusion_reason':reason}
                records.append(record)
                (chosen if role=='selected' else excluded).append(observation)
        require(len(records)==5 and len(chosen)==4 and len(excluded)==1,
                'Daily SOIL requires four right endpoints and the explicit left-boundary record')
        ppt=[r['observation'] for r in ppt_reports[dataset]['records'] if r['selection']=='selected']
        value=daily.compile_day(day,ppt,chosen)
        value.update(numerical_UTC_day_diagnostic_qualified=True,soil_global_row=selected[dataset]['global_row'],
            soil_global_column=selected[dataset]['global_column'],PPT_reused_without_change=True)
        days.append(value);reports.append({'dataset':dataset,'target_date':day,'records':records,
            'selected_count':4,'excluded_count':1,'fixed_cell':selected[dataset]})
    inputs.extend([probe_id,prior_draft_id,prior_capture_id,*[r['body'] for r in prior_capture['records']]])
    return {'kind':'cfs_upstream_two_day_SOIL_qualification','reports':reports,'daily':days,
        'all_numeric_UTC_days_qualified':True,'numerical_UTC_day_diagnostic_count':2,
        'native_SOIL_records_retained':total_messages,'prior_PPT_reports':list(ppt_reports.values()),
        'inputs':{'plan':identity(plan_path),'capture':identity(capture_path),'probe':probe_id,
            'prior_draft':prior_draft_id,'prior_capture':prior_capture_id},'input_identities':inputs,
        'soil_selection_changed_by_daily_values':False,'PPT_or_GEFS_changed':False,
        'full_history_support_qualified':False,'geographic_suitability_approved':False,
        'unresolved_evidence':{'total_water_phase':'UNKNOWN','historical_edition':'UNKNOWN',
            'historical_publication':'UNKNOWN','physical_crosswalk_approved':False},
        'source_adopted':False,'network_requests':0,'credentials_read':False,'model_fits_started':0}


def verify_day_evidence(report):
    require(report.get('kind')=='cfs_upstream_two_day_SOIL_qualification','Unrecognized daily report')
    for evidence in report['input_identities']:access.verify(evidence)
    inputs=report['inputs']
    require(analyze_day(*(inputs[k]['path'] for k in ('plan','capture','probe','prior_draft','prior_capture')))==report,
            'Daily evidence does not rebuild exactly')
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--plan',required=True);p.add_argument('--capture',required=True)
    p.add_argument('--output',required=True);p.add_argument('--probe');p.add_argument('--prior-draft');p.add_argument('--prior-capture')
    a=p.parse_args()
    if a.probe:
        require(a.prior_draft and a.prior_capture,'Prior unchanged PPT identities required')
        result=analyze_day(a.plan,a.capture,a.probe,a.prior_draft,a.prior_capture)
    else:result=analyze_probe(a.plan,a.capture)
    access.immutable_json(Path(a.output),result)
    print(json.dumps({'complete':result.get('all_selected_probe_targets_qualified',result.get('all_numeric_UTC_days_qualified')),
        'network_requests':0,'source_adopted':False}))
    return 0


if __name__=='__main__':raise SystemExit(main())
