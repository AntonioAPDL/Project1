"""Source-bound offline campaign replay and exact fixed-node daily diagnostics."""
import copy
from datetime import timedelta
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import inspect_cfs_upstream_soil as m

helper_spec=importlib.util.spec_from_file_location('upstream_native_fixture_helpers',
    Path(__file__).with_name('test_cfs_upstream_spatial.py'))
helper=importlib.util.module_from_spec(helper_spec);helper_spec.loader.exec_module(helper)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Offline analysis attempted network'))
    monkeypatch.setattr(m.access,'read_private_token',lambda *a,**k:pytest.fail('Offline analysis read credentials'))


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(m.spatial.canonical(value));return m.identity(path)


def envelope(value):return {'status':'ok','http_response':200,'error_messages':[],'data':value}


def campaign(tmp_path,phase='probe',probe=None,geometry=None):
    runtime=tmp_path/phase;root=runtime/('upstream_'+phase+'_sources');root.mkdir(parents=True)
    if geometry is None:
        basin=helper.basin();proposal=m.spatial.build_candidate_campaign(basin)
        basin_id=save(tmp_path/'basin.json',basin);geometry_id=save(tmp_path/'geometry.json',proposal)
    else:basin_id,geometry_id=geometry;proposal=m.bound_json(geometry_id)
    jobs=[];records=[];accepted=[];listing=[]
    for number,plan in enumerate(proposal['plans'],100001):
        dataset=plan['dataset'];spec=m.original.DATASETS[dataset];box=plan['soil_query_bbox'];day=spec['day'].replace('-','')
        finish=day+'0600' if phase=='probe' else (m.daily.day_start(spec['day'])+timedelta(days=1)).strftime('%Y%m%d0000')
        control={'dataset':spec['legacy'],'date':day+'0000/to/'+finish,'param':'SOILW','level':'DBLL:0.1,0',
            'product':'6-hour Forecast','gridproj':'gaussLatLon','griddef':spec['griddef'],**box}
        level={'level':'DBLL','level_value':'0.1,0'}
        row={'param':'SOILW','product':control['product'],'gridproj':control['gridproj'],'griddef':control['griddef'],
            'native_format':'WMO_GRIB2','levels':[level],'param_description':'Volumetric soil moisture content'}
        body=save(runtime/(dataset+'_metadata.json'),envelope({'data':[row]}))
        job={'id':dataset+'_soil_'+phase,'dataset':dataset,'variable':'soil','control':control,
            'selected_metadata':{'body':body,'row':row,'row_json_pointer':'/data/data/0',
                'row_sha256':m.spatial.digest(row),'selected_level':level}}
        jobs.append(job);request_id=str(number);jobname='FIXTURE'+request_id
        post_body=save(runtime/(dataset+'_post_body.json'),envelope({'request_id':number}))
        raw=m.spatial.canonical(control)
        post=save(runtime/(dataset+'_post.json'),{'application_qualified':True,'request_id':request_id,
            'request_body_sha256':hashlib.sha256(raw).hexdigest(),'request_body_bytes':len(raw),'body':post_body})
        accepted.append({'job':job['id'],'request_id':request_id,'receipt':post})
        raw=b''.join(helper.native_sample(plan,hour) for hour in ((0,6) if phase=='probe' else (0,6,12,18,24)))
        filename=dataset+'.grb2';path=runtime/filename;path.write_bytes(raw)
        records.append({'job':job['id'],'filename':filename,'body':m.identity(path)})
        body_value=envelope({'total_size':len(raw),'web_files':[{'wfile':filename,'size':len(raw),
            'web_path':'https://request.gdex.ucar.edu/dsrqst/'+jobname+'/'+filename}]})
        body=save(runtime/(dataset+'_filelist_body.json'),body_value)
        qualified=m.job_metadata.qualify_envelope(body_value,'get_req_files',request_id,jobname)
        listing.append({'job':job['id'],'request_index':request_id,'body':body,'metadata':qualified})
    plan={'kind':'cfs_upstream_soil_campaign_plan','phase':phase,'source_adopted':False,'model_fits_started':0,
        'jobs':jobs,'candidate_boxes':{p['dataset']:p['soil_query_bbox'] for p in proposal['plans']},
        'geometry_proposal':geometry_id,'basin_payload':basin_id,'dependencies':[geometry_id,basin_id]}
    if probe is not None:plan['probe_qualification']=probe
    plan_id=save(runtime/'plan.json',plan)
    manifest=save(root/'campaign.json',{'plan':plan,'original_plan':plan_id})
    receipt={'kind':'cfs_upstream_campaign_receipt','complete':True,'campaign':manifest,'phase':phase,
        'source_adopted':False,'model_fits_started':0}
    save(runtime/('upstream_'+phase+'_submit.json'),dict(receipt,stage='submit',records=accepted))
    save(runtime/('upstream_'+phase+'_filelists.json'),dict(receipt,stage='filelists',records=listing))
    capture=save(runtime/'capture.json',dict(receipt,stage='capture',records=records))
    return plan_id,capture


def probe_result(tmp_path):
    plan,cap=campaign(tmp_path);return plan,cap,m.analyze_probe(plan['path'],cap['path'])


def test_real_generated_native_probe_rebuilds_all_bound_controls_and_bitmaps(tmp_path):
    plan,cap,out=probe_result(tmp_path)
    assert out['all_selected_probe_targets_qualified'] and m.verify_probe_evidence(out)==out
    assert out['boundary_scope']==['contextual_screening_only']*2
    assert not out['source_adopted'] and not out['full_history_support_qualified']
    assert out['network_requests']==out['model_fits_started']==0
    assert out['spatial_comparison']['all_points_selected_for_review']
    assert json.loads(json.dumps(out,allow_nan=False))==out


@pytest.mark.parametrize('fault',['capture_campaign','capture_phase','capture_stage','capture_incomplete','unknown_job','duplicate_file',
    'wrong_size','post_control','post_response','listed_bytes','geometry'])
def test_forged_or_unrelated_campaign_evidence_refused_before_numeric_analysis(tmp_path,fault):
    plan,cap=campaign(tmp_path);value=m.bound_json(cap);runtime=Path(cap['path']).parent
    if fault=='capture_campaign':value['campaign']['sha256']='0'*64
    if fault=='capture_phase':value['phase']='day'
    if fault=='capture_stage':value['stage']='status'
    if fault=='capture_incomplete':value['complete']=False
    if fault=='unknown_job':value['records'][0]['job']='other'
    if fault=='duplicate_file':value['records'].append(copy.deepcopy(value['records'][0]))
    if fault=='wrong_size':value['records'][0]['body']['bytes']+=1
    if fault in ('post_control','post_response'):
        accepted=m.access.read_json(runtime/'upstream_probe_submit.json');record=accepted['records'][0]
        post=m.bound_json(record['receipt'])
        if fault=='post_control':post['request_body_sha256']='0'*64
        else:
            post['body']=save(Path(post['body']['path']),envelope({'request_id':999999}))
        record['receipt']=save(Path(record['receipt']['path']),post)
        save(runtime/'upstream_probe_submit.json',accepted)
    if fault=='listed_bytes':
        listing=m.access.read_json(runtime/'upstream_probe_filelists.json')
        listing['records'][0]['metadata']['files'][0]['bytes']+=1
        save(runtime/'upstream_probe_filelists.json',listing)
    if fault=='geometry':
        p=m.bound_json(plan);g=m.bound_json(p['geometry_proposal']);g['existing_GEFS_37N_122W_still_nearest']=False
        save(Path(p['geometry_proposal']['path']),g)
    save(Path(cap['path']),value)
    with pytest.raises((ValueError,m.access.SafeMetadataError)):m.analyze_probe(plan['path'],cap['path'])


def test_probe_boolean_flags_cannot_replace_evidence_rebuild(tmp_path):
    _,_,report=probe_result(tmp_path)
    report['all_selected_probe_targets_qualified']=False
    with pytest.raises(ValueError,match='does not rebuild'):m.verify_probe_evidence(report)


def continuation_case(tmp_path,*,fault=None,phase='probe'):
    """A separate prospective campaign; preserve every baseline artifact."""
    plan_id,capture_id=campaign(tmp_path,phase);plan=m.bound_json(plan_id);capture=m.bound_json(capture_id)
    runtime=Path(plan_id['path']).parent
    originals={p:m.identity(p) for p in runtime.rglob('*') if p.is_file()}
    decision={'kind':'cfs_upstream_manual_submission_recovery_decision','phase':'probe',
        'automatic_retry':False,'max_recovery_attempts':1}
    if fault=='decision_kind':decision['kind']='generic_permission'
    if fault=='automatic':decision['automatic_retry']=True
    if fault=='unbounded':decision['max_recovery_attempts']=2
    if fault=='boolean_attempts':decision['max_recovery_attempts']=True
    decision_id=save(runtime/'manual_recovery_decision.json',decision)
    if fault!='missing_decision':plan['manual_recovery_decision']=decision_id
    if fault!='unbound_decision':plan['dependencies'].append(decision_id)
    new_plan=save(runtime/'continuation_plan.json',plan)
    folder='unregistered_sources' if fault=='folder' else 'upstream_probe_continuation_sources'
    manifest_name='other.json' if fault=='manifest_name' else 'campaign.json'
    manifest=save(runtime/folder/manifest_name,{'plan':plan,'original_plan':new_plan})
    for stage in ('submit','filelists'):
        old=m.access.read_json(runtime/('upstream_'+phase+'_'+stage+'.json'))
        old['campaign']=manifest
        save(runtime/('upstream_probe_continuation_'+stage+'.json'),old)
    capture['campaign']=manifest
    new_capture=save(runtime/'continuation_capture.json',capture)
    return new_plan,new_capture,originals,decision_id


def test_registered_prospective_continuation_uses_new_receipts_and_keeps_originals(tmp_path):
    plan,cap,originals,decision=continuation_case(tmp_path)
    result=m.analyze_probe(plan['path'],cap['path'])
    assert result['all_selected_probe_targets_qualified'] and decision in result['input_identities']
    assert m.verify_probe_evidence(result)==result
    for old in originals.values():m.access.verify(old)
    names={Path(x['path']).name for x in result['input_identities']}
    assert 'upstream_probe_continuation_submit.json' in names
    assert 'upstream_probe_continuation_filelists.json' in names
    assert 'upstream_probe_submit.json' not in names


@pytest.mark.parametrize('fault',['folder','manifest_name','missing_decision','unbound_decision',
    'decision_kind','automatic','unbounded','boolean_attempts'])
def test_continuation_cannot_use_an_unregistered_folder_or_implicit_recovery(tmp_path,fault):
    plan,cap,_,_=continuation_case(tmp_path,fault=fault)
    with pytest.raises(ValueError):m.analyze_probe(plan['path'],cap['path'])


def test_probe_continuation_folder_is_not_a_day_campaign_alias(tmp_path):
    plan,cap,_,_=continuation_case(tmp_path,phase='day')
    with pytest.raises(ValueError,match='campaign folder'):m.load_campaign(plan['path'],cap['path'],'day')


@pytest.mark.parametrize('dataset',['d093001','d094001'])
def test_selected_cell_decoder_is_fixed_global_identity_and_preserves_zero(tmp_path,dataset):
    plans=m.spatial.build_candidate_campaign(helper.basin())['plans'];plan=next(p for p in plans if p['dataset']==dataset)
    selected=plan['candidates'][0];raw=helper.native_sample(plan,6)
    out=m.observe_selected(raw,dataset,selected)
    assert out['point']['value']==pytest.approx(.2,abs=1e-6)
    assert out['point']['global_row']==selected['global_row']
    masked=helper.native_sample(plan,6,masked=(selected['global_row'],selected['global_column']))
    with pytest.raises(ValueError,match='substitution forbidden'):m.observe_selected(masked,dataset,selected)


def prior_ppt():
    reports=[]
    for dataset,day in m.spatial.DAYS.items():
        start=m.daily.day_start(day);records=[]
        for hour in (0,6,12,18,24):
            end=start+timedelta(hours=hour);ref=end-timedelta(hours=6)
            observation={'headers':{'md5GridSection':'PPT_'+dataset},
                'point':{'latitude':37.,'longitude':238.,'index':0,'value':1e-5},
                'time':{'reference_utc':ref.isoformat(),'start_utc':ref.isoformat(),'end_utc':end.isoformat(),
                    'valid_utc':end.isoformat(),'operator':'mean_rate','time_role':'forecast'}}
            records.append({'observation':observation,'selection':'excluded' if hour==0 else 'selected',
                'exclusion_reason':'preceding_six_hour_interval_ending_at_day_start' if hour==0 else None})
        reports.append({'dataset':dataset,'variable':'precipitation','native_parameter_records_qualified':True,'records':records})
    return {'reports':reports}


def day_case(tmp_path,monkeypatch):
    probe_plan,probe_cap,report=probe_result(tmp_path);probe=save(tmp_path/'probe_report.json',report)
    p=m.bound_json(probe_plan)
    day_plan,day_capture=campaign(tmp_path,'day',probe,(p['basin_payload'],p['geometry_proposal']))
    prior_draft=save(tmp_path/'prior_draft.json',{});prior_capture=save(tmp_path/'prior_capture.json',{'records':[]})
    monkeypatch.setattr(m.daily,'analyze_days',lambda *a,**k:prior_ppt())
    return day_plan,day_capture,probe,prior_draft,prior_capture


def test_daily_right_endpoint_arithmetic_and_left_boundary_are_independently_replayed(tmp_path,monkeypatch):
    args=day_case(tmp_path,monkeypatch)
    out=m.analyze_day(*(a['path'] for a in args))
    assert out['all_numeric_UTC_days_qualified'] and out['native_SOIL_records_retained']==10
    for report in out['reports']:
        assert report['selected_count']==4 and report['excluded_count']==1
        excluded=[r for r in report['records'] if r['selection']=='excluded']
        assert excluded[0]['exclusion_reason']=='left_boundary_soil_state_not_a_right_endpoint'
    for row in out['daily']:
        assert row['native_prate_integral_mm']==pytest.approx(.864,abs=1e-12)
        assert row['native_soilw_right_endpoint_mean']==pytest.approx(.2,abs=1e-6)
        assert row['independent_reference']['comparison_passed'] and row['soil_phase']=='UNKNOWN'
    assert m.verify_day_evidence(out)==out
    out['daily'][0]['native_soilw_right_endpoint_mean']+=.1
    with pytest.raises(ValueError,match='does not rebuild'):m.verify_day_evidence(out)


@pytest.mark.parametrize('fault',['missing_endpoint','masked_endpoint','duplicate_endpoint','wrong_probe','bad_prior_ppt'])
def test_daily_failure_never_changes_selected_point_or_fills_gaps(tmp_path,monkeypatch,fault):
    args=day_case(tmp_path,monkeypatch);plan=m.bound_json(args[0]);cap=m.bound_json(args[1])
    if fault=='wrong_probe':
        plan['probe_qualification']['sha256']='0'*64;save(Path(args[0]['path']),plan)
    elif fault=='bad_prior_ppt':
        value=prior_ppt();value['reports'][0]['native_parameter_records_qualified']=False
        monkeypatch.setattr(m.daily,'analyze_days',lambda *a,**k:value)
    else:
        # The retained identity must also be re-bound in the qualified output
        # list. This unit tests the day-selection gate after source load.
        original_load=m.load_campaign
        def load(*a,**k):
            p,proposal,groups,inputs=original_load(*a,**k)
            ds='d093001';geo=next(x for x in proposal['plans'] if x['dataset']==ds)
            selected=geo['candidates'][0];parts=[]
            hours=(0,6,12,18) if fault=='missing_endpoint' else (0,6,12,18,18) if fault=='duplicate_endpoint' else (0,6,12,18,24)
            for hour in hours:
                mask=(selected['global_row'],selected['global_column']) if fault=='masked_endpoint' and hour==12 else None
                parts.append(helper.native_sample(geo,hour,masked=mask))
            path=tmp_path/'controlled_bad_native.grb2';path.write_bytes(b''.join(parts))
            groups[ds]=[{'body':m.identity(path),'filename':path.name}]
            return p,proposal,groups,inputs
        monkeypatch.setattr(m,'load_campaign',load)
    with pytest.raises((ValueError,m.access.SafeMetadataError)):m.analyze_day(*(a['path'] for a in args))
