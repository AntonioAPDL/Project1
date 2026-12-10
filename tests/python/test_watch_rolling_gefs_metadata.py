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
