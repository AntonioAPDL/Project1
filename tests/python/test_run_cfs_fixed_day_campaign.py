from pathlib import Path
import copy
import hashlib
import importlib.util
import json
import sys
import subprocess

import pytest

SCRIPTS = Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0,str(SCRIPTS))
import run_cfs_fixed_day_campaign as m


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(m.capture.canonical(value));return path


@pytest.fixture
def parent(tmp_path):
    root=tmp_path/'case_runtime'/'parent';c=root/'capture';c.mkdir(parents=True)
    (c/'operation.lock').touch();(c/'state.lock').touch()
    body=c/'responses'/'source.response';body.parent.mkdir();body.write_bytes(b'original')
    evidence=m.access.identity(body)
    attempt=dict(evidence,status='complete',package='B',charged_bytes=8,observed_bytes=8)
    state={'schema_version':1,'kind':'cfs_manifest_bounded_capture','policy':copy.deepcopy(m.POLICY),
        'policy_amendments':[{'historical_amendment':'preserved'}],'revision':5,
        'active':0,'reserved_bytes':0,'attempts':1,'charged_bytes':8,'observed_bytes':8,
        'manifests':{},'registered':{},'started_at_utc':'2026-12-08T00:00:00+00:00',
        'imported':None,
        'hosts':{'tds.gdex.ucar.edu':{'blocked':True,'recovery':{'used':1}}},
        'packages':{name:{'active':0,'reserved_bytes':0,'attempts':int(name=='B'),
            'charged_bytes':8*int(name=='B'),'observed_bytes':8*int(name=='B'),
            'logical_keys':['old'] if name=='B' else []} for name in m.POLICY},
        'requests':{'old':{'cache':dict(evidence,http_status=200,headers={}),
            'attempt_records':[attempt],'prior_attempts':0,'lifetime_attempts':1}}}
    save(c/'state.json',state)
    save(c/'journal.jsonl',{'at_utc':'2026-12-08T00:00:00+00:00','state':state,
        'state_sha256':m.capture.sha(m.capture.canonical(state))})
    return root,state


def test_amended_fork_preserves_costs_lifetimes_closure_bytes_and_full_journal(parent):
    root,state=parent;new=root.parent/'new'
    before={n:(root/'capture'/n).read_bytes() for n in ('state.json','journal.jsonl')}
    result=m.fork_preserved(root,new)
    actual=m.access.read_json(new/'capture/state.json')
    assert result['baseline_attempts']==1 and result['baseline_charged_bytes']==8
    for key in ('attempts','charged_bytes','observed_bytes','packages','hosts','policy','policy_amendments'):
        assert actual[key]==state[key]
    assert actual['requests']['old']['lifetime_attempts']==1
    cache=actual['requests']['old']['cache'];m.access.verify(cache)
    assert Path(cache['path']).parent==new/'capture/responses'
    assert (new/'capture/journal.jsonl').read_bytes().startswith(before['journal.jsonl'])
    assert m.access._last_state(new/'capture/journal.jsonl')==actual
    assert all((root/'capture'/n).read_bytes()==raw for n,raw in before.items())
    assert m.capture.BoundedCapture(new/'capture',policy=m.POLICY).summary()['attempts']==1


@pytest.mark.parametrize('fault',['active','reserved','package_active','accounting','policy','journal','body'])
def test_invalid_parent_cannot_create_usable_fork(parent,fault):
    root,state=parent
    if fault=='active':state['active']=1
    if fault=='reserved':state['reserved_bytes']=10
    if fault=='package_active':state['packages']['B']['active']=1
    if fault=='accounting':state['charged_bytes']=0
    if fault=='policy':state['policy']['B']['bytes']+=1
    if fault=='journal':state['revision']+=1
    if fault=='body':Path(state['requests']['old']['cache']['path']).write_bytes(b'changed!')
    save(root/'capture/state.json',state)
    if fault!='journal':save(root/'capture/journal.jsonl',{'state':state,
        'state_sha256':m.capture.sha(m.capture.canonical(state))})
    with pytest.raises(Exception):m.fork_preserved(root,root.parent/'rejected')
    assert not (root.parent/'rejected/capture/state.json').exists()


def test_blocked_probe_gate_cannot_fork_capture(tmp_path,monkeypatch):
    monkeypatch.setattr(m.day_gate,'build',lambda *args:{'runnable_plan_prepared':False,'jobs':[]})
    with pytest.raises(ValueError,match='all_four'):m.prepare(tmp_path/'case_runtime','draft','gate','parent')
    assert not (tmp_path/'case_runtime/capture').exists()


def test_uncertain_submission_stops_once_and_cannot_replay_stage(tmp_path,monkeypatch):
    root=tmp_path/'case_runtime';folder=root/m.FOLDER;folder.mkdir(parents=True)
    monkeypatch.setattr(m,'__file__',str(folder/'run_cfs_fixed_day_campaign.py'))
    for name in m.SOURCES:
        module=sys.modules.get(Path(name).stem)
        if module is not None:monkeypatch.setattr(module,'__file__',str(folder/name))
    manifest={'deadline_utc':'2099-01-01T00:00:00+00:00','spatial_recipe_sha256':'fixture',
        'daily_gate':{'jobs':[{'id':'one','control':{'param':'SOILW'}}],
            'spatial_recipe_sha256':'fixture'}}
    save(folder/'campaign.json',manifest)
    monkeypatch.setattr(m,'verify',lambda runtime:manifest)
    class Collector:
        def __init__(self,*args,**kwargs):pass
        def summary(self):return {'attempts':1}
    monkeypatch.setattr(m.capture,'BoundedCapture',Collector)
    monkeypatch.setattr(m.access,'read_private_token',lambda path:'fixture_private_token')
    calls=[]
    def uncertain(*args,**kwargs):calls.append(1);raise RuntimeError('unknown POST outcome')
    monkeypatch.setattr(m.submitter,'submit_once',uncertain)
    result=m.execute(root,'submit','unused')
    assert result['complete'] is False and len(calls)==1
    saved=m.access.read_json(root/'daily_submit_receipt.json')
    assert saved['failure']=='daily_submit_stopped_no_automatic_retry'
    assert saved['source_adopted'] is False and saved['model_fits_started']==0
    with pytest.raises(ValueError,match='stage_already_closed'):m.execute(root,'submit','unused')
    assert len(calls)==1


def test_source_hash_mutation_refuses_execution_before_credentials(tmp_path,monkeypatch):
    root=tmp_path/'case_runtime';folder=root/m.FOLDER;folder.mkdir(parents=True)
    for name in (*m.SOURCES,'campaign.json'):(folder/name).write_text('original')
    save(root/'campaign_freeze.json',[m.access.identity(folder/n) for n in (*m.SOURCES,'campaign.json')])
    (folder/'cfs_native_weather.py').write_text('changed')
    with pytest.raises(Exception):m.verify(root)


def test_geographic_decision_must_match_recipe_and_unchanged_assessment(tmp_path):
    report=save(tmp_path/'geography.json',{'numeric_context':'fixture'})
    decision={'kind':'cfs_fixed_spatial_qualification_decision','spatial_recipe_sha256':'expected',
        'decision':'qualified_for_two_day_numeric_diagnostics','source_adopted':False,
        'model_fits_started':0,'geographic_assessment':m.access.identity(report)}
    path=save(tmp_path/'decision.json',decision)
    assert m.spatial_decision(path,'expected')==decision
    with pytest.raises(ValueError,match='geographic_qualification'):m.spatial_decision(path,'another')
    report.write_text('changed')
    with pytest.raises(Exception):m.spatial_decision(path,'expected')


@pytest.fixture
def accepted_fixture(tmp_path):
    jobs=[];rows=[]
    for i in range(4):
        job={'id':'job'+str(i),'control':{'param':'SOILW','date':str(i)}};jobs.append(job)
        body=save(tmp_path/('body'+str(i)+'.json'),{'status':'ok','http_response':200,
            'error_messages':[],'data':{'request_id':str(100+i)}})
        raw=m.capture.canonical(job['control'])
        receipt=save(tmp_path/('receipt'+str(i)+'.json'),{'kind':'gdex_cfs_subset_submission',
            'application_qualified':True,'request_id':str(100+i),
            'request_body_sha256':m.capture.sha(raw),'request_body_bytes':len(raw),
            'body':m.access.identity(body)})
        rows.append({'job':job['id'],'request_id':str(100+i),'receipt':m.access.identity(receipt)})
    return {'daily_gate':{'jobs':jobs}},{'complete':True,'records':rows}


def test_accepted_jobs_bind_exact_controls_response_and_roles(accepted_fixture):
    manifest,accepted=accepted_fixture
    assert len(m.accepted_jobs(manifest,accepted))==4


@pytest.mark.parametrize('fault',['different_id','duplicate_job','different_control','response_id'])
def test_valid_receipt_hash_cannot_authorize_another_job(accepted_fixture,fault):
    manifest,accepted=accepted_fixture
    if fault=='different_id':accepted['records'][0]['request_id']='999'
    if fault=='duplicate_job':accepted['records'][0]['job']=accepted['records'][1]['job']
    if fault=='different_control':manifest['daily_gate']['jobs'][0]['control']['param']='OTHER'
    if fault=='response_id':
        row=accepted['records'][0];receipt=m.access.read_json(row['receipt']['path'])
        save(Path(receipt['body']['path']),{'status':'ok','http_response':200,
            'error_messages':[],'data':{'request_id':'999'}})
        receipt['body']=m.access.identity(receipt['body']['path'])
        save(Path(row['receipt']['path']),receipt);row['receipt']=m.access.identity(row['receipt']['path'])
    with pytest.raises(Exception):m.accepted_jobs(manifest,accepted)


def test_bootstrap_rejects_changed_dependency_before_import(tmp_path):
    runtime=tmp_path/'case_runtime';folder=runtime/m.FOLDER;folder.mkdir(parents=True)
    script=folder/'run_cfs_fixed_day_campaign.py';script.write_bytes((SCRIPTS/script.name).read_bytes())
    for name in m.SOURCES:
        if name!=script.name:(folder/name).write_text('')
    save(folder/'campaign.json',{})
    save(runtime/'campaign_freeze.json',[m.access.identity(folder/n) for n in (*m.SOURCES,'campaign.json')])
    marker=tmp_path/'side_effect'
    (folder/'cfs_bounded_capture.py').write_text('from pathlib import Path\nPath('+repr(str(marker))+').touch()\n')
    result=subprocess.run([sys.executable,'-B',str(script),'--runtime',str(runtime),'--execute','--stage','submit'],
        text=True,capture_output=True)
    assert result.returncode==2 and 'preimport_bootstrap_refused' in result.stdout
    assert not marker.exists()
