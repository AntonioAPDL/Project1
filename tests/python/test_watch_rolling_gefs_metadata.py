"""Deferred authorizer tests: no HTTP, real child launch or model fitting."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import time
import pytest

BASE=Path(__file__).resolve().parents[2]/'scripts'
def load(name):
    spec=importlib.util.spec_from_file_location(name,BASE/(name+'.py'));value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value
w=load('watch_rolling_gefs_metadata');m=load('inventory_rolling_gefs_metadata')

def save(path,value):path.parent.mkdir(parents=True,exist_ok=True);return m.save(path,value)

def supersession_fixture(tmp_path,monkeypatch):
    inventory=tmp_path/'inventory';prior=inventory/'watch_r01';prior.mkdir(parents=True)
    source=m.identity(BASE/'inventory_rolling_gefs_metadata.py');watch=m.identity(BASE/'watch_rolling_gefs_metadata.py')
    plan=save(tmp_path/'old_plan.json',dict(tasks=[dict(key='exact_original_task')]))
    old=dict(inventory_root=str(inventory),watch_root=str(prior),controller=source,watcher=watch,
        limits=m.LIMITS,wait_until_utc='2099-01-01T00:00:00+00:00',maximum_pipeline_seconds=7200,
        pilot_task_keys=['exact_original_task'],plan=plan,python_executable='python',selector_source=source,
        resource_auditor=source,resource_manifest=plan,consumer_authorization=plan,parent_terminal_authorization=plan,
        partial_index_support={},terminal_completion_path=str(tmp_path/'terminal.json'),pilot_maximum_seconds=120,
        pilot_maximum_attempts=2,additional_preparation_roots=[str(tmp_path)],historical_ledger_ancestry=[],**m.FLAGS)
    auth=save(tmp_path/'old_auth.json',old)
    launch=save(tmp_path/'old_launch.json',dict(authorization=auth,watcher=watch,pid=123456))
    state=save(tmp_path/'old_status_snapshot.json',dict(phase='waiting_for_existing_downloads_and_terminal_audit'))
    proof=dict(kind='rolling_gefs_metadata_zero_request_supersession_v1',schema_version=1,
        root_review_approved=True,metadata_HTTP_attempts=0,automatic_restart=False,previous_launch=launch,
        previous_authorization=auth,previous_status_snapshot=state,stopped_pid=123456)
    ref=save(tmp_path/'supersession.json',proof)
    a=dict(old,watch_root=str(inventory/'watch_r02'),deferred_supersession=ref,resource_auditor=source)
    monkeypatch.setattr(m,'module',lambda *args:SimpleNamespace(process_record=lambda *args:dict(alive=False)))
    return a,inventory,proof

def test_only_reviewed_stopped_zero_request_waiter_can_be_replaced(tmp_path,monkeypatch):
    a,inventory,proof=supersession_fixture(tmp_path,monkeypatch)
    w.validate_supersession(a,m,inventory)
    monkeypatch.setattr(m,'module',lambda *args:SimpleNamespace(process_record=lambda *args:dict(alive=True)))
    with pytest.raises(ValueError,match='stopped before replacement'):w.validate_supersession(a,m,inventory)

@pytest.mark.parametrize('changed',['limit','deadline','tasks','request_count','prior_phase','run_directory','pilot_authorization','arbitrary_namespace','parent_authority','historical_ledger_added'])
def test_waiter_supersession_never_resets_or_restarts_acquisition(tmp_path,monkeypatch,changed):
    a,inventory,proof=supersession_fixture(tmp_path,monkeypatch)
    if changed=='limit':a['limits']=dict(m.LIMITS,body_bytes=m.LIMITS['body_bytes']+1)
    if changed=='deadline':a['wait_until_utc']='2099-01-02T00:00:00+00:00'
    if changed=='tasks':a['plan']=save(tmp_path/'other_plan.json',dict(tasks=[dict(key='different_task')]))
    if changed=='request_count':
        proof['metadata_HTTP_attempts']=1;a['deferred_supersession']=save(tmp_path/'nonzero.json',proof)
    if changed=='prior_phase':
        proof['previous_status_snapshot']=save(tmp_path/'active.json',dict(phase='inventory'))
        a['deferred_supersession']=save(tmp_path/'active_proof.json',proof)
    if changed=='run_directory':(inventory/'run=pilot_r01').mkdir()
    if changed=='pilot_authorization':(inventory/'watch_r01/pilot_authorization.json').write_text('{}')
    if changed=='arbitrary_namespace':a['watch_root']=str(inventory/'watch_r03')
    if changed=='parent_authority':a['selector_source']=a['plan']
    if changed=='historical_ledger_added':a['historical_ledger_ancestry']=[dict(identity=a['plan'],prefix=False)]
    with pytest.raises(ValueError):w.validate_supersession(a,m,inventory)

def test_initial_waiter_cannot_claim_replacement_authority(tmp_path):
    inventory=tmp_path/'inventory'
    w.validate_supersession(dict(watch_root=str(inventory/'watch_r01')),m,inventory)
    with pytest.raises(ValueError,match='Initial watcher'):
        w.validate_supersession(dict(watch_root=str(inventory/'watch_r01'),deferred_supersession={}),m,inventory)

def test_waiter_replacement_can_only_advance_a_preserved_live_prefix(tmp_path,monkeypatch):
    a,inventory,proof=supersession_fixture(tmp_path,monkeypatch)
    ledger=tmp_path/'live.jsonl';ledger.write_bytes(b'{"event":"old"}\n');old_ref=m.identity(ledger)
    old=m.read(proof['previous_authorization']['path']);old['historical_ledger_ancestry']=[dict(identity=old_ref,prefix=True)]
    proof['previous_authorization']=save(tmp_path/'old_live_auth.json',old)
    launch=m.read(proof['previous_launch']['path']);launch['authorization']=proof['previous_authorization']
    proof['previous_launch']=save(tmp_path/'old_live_launch.json',launch)
    a['deferred_supersession']=save(tmp_path/'live_proof.json',proof)
    with ledger.open('ab') as h:h.write(b'{"event":"new"}\n')
    a['historical_ledger_ancestry']=[dict(identity=m.identity(ledger),prefix=True)]
    w.validate_supersession(a,m,inventory)
    ledger.write_bytes(b'{"event":"bad"}\n'+b'{"event":"new"}\n')
    a['historical_ledger_ancestry']=[dict(identity=m.identity(ledger),prefix=True)]
    with pytest.raises(ValueError,match='evidence changed'):w.validate_supersession(a,m,inventory)

def fixture(tmp_path):
    plan=save(tmp_path/'plan.json',{});source=m.identity(BASE/'inventory_rolling_gefs_metadata.py')
    settled=save(tmp_path/'ledger.json',{})
    assessment=save(tmp_path/'parent_assessment.json',dict(ledger_after=settled))
    target=tmp_path/'parent_completion.json';save(target,dict(status='PASS',numerical_terminal_accepted=True,assessment=assessment))
    p=dict(tasks=[dict(task=dict(source_key=f'key{i}')) for i in range(960)])
    a=dict(watch_root=str(tmp_path/'inventory/watch_r01'),inventory_root=str(tmp_path/'inventory'),controller=source,plan=plan,
        source_binding=dict(original=source,frozen=source),python_executable='python',selector_source=source,resource_auditor=source,
        resource_manifest=plan,consumer_authorization=plan,historical_ledger_ancestry=[],additional_preparation_roots=[str(tmp_path)],limits=m.LIMITS,
        terminal_completion_path=str(target),wait_until_utc='2099-01-01T00:00:00+00:00',maximum_pipeline_seconds=7200,
        pilot_maximum_seconds=120,pilot_maximum_attempts=2,pilot_task_keys=['key0'],partial_index_support={})
    return a,p

def test_default_has_no_subprocess_or_http(monkeypatch,capsys):
    monkeypatch.setattr(w.subprocess,'Popen',lambda *a,**k:pytest.fail('No default child'))
    assert w.main([])==0 and json.loads(capsys.readouterr().out)['status']=='plan_only'

def test_child_authorization_keeps_original_ancestry_and_only_closes_actual_parent_prefix(tmp_path):
    a,p=fixture(tmp_path);settled=m.identity(tmp_path/'ledger.json')
    a['historical_ledger_ancestry']=[dict(identity=dict(settled,bytes=0),prefix=True),dict(identity=dict(path='/old/file',bytes=2,sha256='old'),prefix=False)]
    value=w.child_auth(a,m,'pilot',{'terminal':True},settled,[],['key0'],120,2)
    assert value['historical_ledger_ancestry'][0]==dict(identity=settled,prefix=False)
    assert value['historical_ledger_ancestry'][1]==a['historical_ledger_ancestry'][1]
    assert value['limits']==m.LIMITS and value['maximum_new_attempts']==2 and value['native_GRIB_GETs']==0

def test_terminal_hold_never_launches_pilot(tmp_path,monkeypatch):
    a,p=fixture(tmp_path);Path(a['terminal_completion_path']).write_text(json.dumps(dict(status='HOLD')))
    monkeypatch.setattr(w,'guard',lambda *a,**k:None);monkeypatch.setattr(m,'module',lambda *a:None);monkeypatch.setattr(m,'partial_settlement',lambda *a:dict(ledger=m.identity(tmp_path/'ledger.json')));monkeypatch.setattr(w,'invoke',lambda *a:pytest.fail('No pilot on HOLD'))
    result=w.run(a,p,m)
    assert result['status']=='HOLD' and 'did not pass' in m.read(result['receipt']['path'])['reason']['message']

def test_missing_terminal_at_deadline_does_not_launch(tmp_path,monkeypatch):
    a,p=fixture(tmp_path);Path(a['terminal_completion_path']).unlink();a['wait_until_utc']='2000-01-01T00:00:00+00:00'
    monkeypatch.setattr(w,'guard',lambda *a,**k:None);monkeypatch.setattr(m,'module',lambda *a:None);monkeypatch.setattr(m,'partial_settlement',lambda *a:dict(ledger=m.identity(tmp_path/'ledger.json')));monkeypatch.setattr(w,'invoke',lambda *a:pytest.fail('No late pilot'))
    result=w.run(a,p,m)
    assert result['status']=='HOLD' and 'wait ended' in m.read(result['receipt']['path'])['reason']['message']

def test_failed_pilot_is_never_restarted_and_inventory_not_launched(tmp_path,monkeypatch):
    a,p=fixture(tmp_path);calls=[]
    monkeypatch.setattr(w,'guard',lambda *a,**k:None);monkeypatch.setattr(m,'module',lambda *a:None);monkeypatch.setattr(m,'partial_settlement',lambda *a:dict(ledger=m.identity(tmp_path/'ledger.json')))
    def failed(*args):calls.append(args[4]);raise ValueError('pilot refused')
    monkeypatch.setattr(w,'invoke',failed)
    result=w.run(a,p,m)
    assert result['status']=='HOLD' and calls==['pilot']

def test_successful_fake_pilot_then_inventory_carry_cumulative_allowance(tmp_path,monkeypatch):
    a,p=fixture(tmp_path);calls=[]
    monkeypatch.setattr(w,'guard',lambda *a,**k:None);monkeypatch.setattr(m,'module',lambda *a:None);monkeypatch.setattr(m,'partial_settlement',lambda *a:dict(ledger=m.identity(tmp_path/'ledger.json')))
    def child(a,m,path,root,phase,deadline):
        auth=m.read(path);calls.append(auth);out=Path(auth['output_root']);out.mkdir(parents=True)
        if phase=='pilot':
            payload=out/'index';payload.write_bytes(b'idx')
            record=save(out/'parent.json',dict(index_payload=m.identity(payload),selected_native_bytes=20,ranges=[{},{}]))
            ledger=out/'requests.jsonl';ledger.write_text('\n'.join(json.dumps(dict(event='metadata_request',method=method)) for method in ('HEAD','GET'))+'\n')
            receipt=dict(status='phase_complete',error=None,plan=auth['plan'],source=auth['source'],parent_results={'key0':record},new_attempts=2,
                uncertain_body_bytes=0,uncertain_header_bytes=0,ledger=m.identity(ledger),**m.FLAGS)
            ref=save(out/'receipt.json',receipt);save(out/'pilot_assessment.json',m.assess_pilot(ref,auth))
        else:
            assert auth['maximum_new_attempts']==1894 and len(auth['prior_runs'])==1 and auth['maximum_seconds']<=7200
            save(out/'receipt.json',dict(status='metadata_complete',parent_results={f'key{i}':{} for i in range(960)},
                cumulative_metadata_attempts=1896,cumulative_metadata_body_bytes=100,cumulative_metadata_header_bytes=100))
    monkeypatch.setattr(w,'invoke',child)
    result=w.run(a,p,m)
    assert result['status']=='metadata_complete' and [x['phase'] for x in calls]==['pilot','inventory']

def test_owned_child_timeout_does_not_touch_original_collector(tmp_path,monkeypatch):
    a,p=fixture(tmp_path);root=tmp_path/'watch';root.mkdir();signals=[]
    class Child:
        pid=123456789;returncode=None
        def poll(self):return self.returncode
        def wait(self,timeout):self.returncode=-15;return -15
    monkeypatch.setattr(w.subprocess,'Popen',lambda *a,**k:Child())
    monkeypatch.setattr(w.os,'killpg',lambda pid,sig:signals.append((pid,sig)))
    monkeypatch.setattr(w,'guard',lambda *a,**k:None);monkeypatch.setattr(m,'module',lambda *a:None);monkeypatch.setattr(m,'partial_settlement',lambda *a:dict(ledger=m.identity(tmp_path/'ledger.json')))
    with pytest.raises(ValueError,match='pipeline deadline'):w.invoke(a,m,tmp_path/'auth',root,'pilot',time.monotonic()-60)
    assert signals==[(123456789,w.signal.SIGTERM)]


def test_tampered_controller_is_rejected_before_import(tmp_path,monkeypatch):
    controller=tmp_path/'controller.py';controller.write_text('raise RuntimeError("must not execute")')
    ref=m.identity(controller);controller.write_text('raise RuntimeError("tampered must not execute")')
    path=tmp_path/'auth.json';path.write_text(json.dumps(dict(kind='rolling_gefs_metadata_deferred_authorization',schema_version=1,
        root_review_approved=True,controller=ref,watcher=w.identity(w.__file__))))
    monkeypatch.setattr(w,'load',lambda *a:pytest.fail('Unverified code must never be imported'))
    with pytest.raises(ValueError,match='before importing'):w.validate(path)


def test_expired_watch_cannot_launch_even_if_old_pass_exists(tmp_path,monkeypatch):
    a,p=fixture(tmp_path);a['wait_until_utc']='2000-01-01T00:00:00+00:00'
    monkeypatch.setattr(w,'guard',lambda *a,**k:None);monkeypatch.setattr(m,'module',lambda *a:None);monkeypatch.setattr(m,'partial_settlement',lambda *a:dict(ledger=m.identity(tmp_path/'ledger.json')));monkeypatch.setattr(w,'invoke',lambda *a:pytest.fail('No expired launch'))
    assert w.run(a,p,m)['status']=='HOLD'


def test_mean_pass_with_old_index_active_still_launches_nothing(tmp_path,monkeypatch):
    a,p=fixture(tmp_path);a['wait_until_utc']='2099-01-01T00:00:00+00:00';calls=[]
    monkeypatch.setattr(w,'guard',lambda *a,**k:None);monkeypatch.setattr(m,'module',lambda *a:None)
    monkeypatch.setattr(m,'partial_settlement',lambda *a:None)
    monkeypatch.setattr(w,'invoke',lambda *a:pytest.fail('Both dependencies must close before HTTP'))
    def expired_after_wait(seconds):raise ValueError('bounded waiting fixture ended')
    monkeypatch.setattr(w.time,'sleep',expired_after_wait)
    result=w.run(a,p,m)
    assert result['status']=='HOLD'
    assert m.read(Path(a['watch_root'])/'status.json')['phase']=='waiting_for_existing_downloads_and_terminal_audit'
