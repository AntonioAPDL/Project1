"""Offline deployment sequencing and finite launch tests."""
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import supervise_gefs_service_retry as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('No network permitted'))


def test_late_deployment_is_rejected_before_snapshot_or_admission(monkeypatch,tmp_path):
    monkeypatch.setattr(m.runner,'stamp',lambda:datetime.fromisoformat(m.runner.LATEST))
    monkeypatch.setattr(m.runner,'build_plan',lambda:pytest.fail('Late deployment reached snapshot'))
    with pytest.raises(ValueError,match='Latest deployment'):m.deploy(tmp_path/'unused')


def test_existing_runtime_is_not_adopted_or_restarted(monkeypatch,tmp_path):
    monkeypatch.setattr(m,'ROOT',tmp_path);monkeypatch.setattr(m,'PYTHON',sys.executable)
    monkeypatch.setattr(m,'window',lambda:None)
    monkeypatch.setattr(m.runner,'build_plan',lambda:pytest.fail('Existing runtime was adopted'))
    with pytest.raises(ValueError,match='already exists'):m.deploy(tmp_path/'unused')


def test_storage_wait_crossing_launch_boundary_cannot_start_child(monkeypatch):
    calls=[]
    monkeypatch.setattr(m,'validate_intent',lambda value:calls.append('initial_window'))
    monkeypatch.setattr(m.resources,'guard',lambda *a,**k:calls.append('resource_guard'))
    def late():raise ValueError('Latest deployment launch boundary reached')
    monkeypatch.setattr(m,'window',late)
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**k:pytest.fail('Late child launched'))
    with pytest.raises(ValueError,match='Latest deployment'):m.spawn({},'collector')
    assert calls==['initial_window','resource_guard']


def stage_fixture(tmp_path,monkeypatch,stage='qualification'):
    root=tmp_path/'runtime';(root/'control').mkdir(parents=True)
    monkeypatch.setattr(m,'ROOT',root)
    ledger=tmp_path/'ledger';ledger.write_text('retained fixture\n')
    ref=m.identity(ledger);monkeypatch.setattr(m.runner,'PREFIX',ref)
    # Driver uses the same bound reference checker object as runner.
    value=dict(kind='gefs_service_index_stage_v1',stage=stage,
        status='QUALIFICATION_WINDOW_COMPLETED' if stage=='qualification' else 'STAGE_COMPLETED',
        new_network_attempts=63 if stage=='qualification' else 1,
        ledger_attempt_summary=dict(unresolved_request_ids=[]),
        lifetime_counters_before=dict(request_attempts=10,bytes=100,index_bytes=90),
        diagnostic_totals_added_once=dict(attempts=5,charged=10076160,observed=10076160,uncertain=0),
        ledger_after=ref)
    value['lifetime_counters_after']=dict(request_attempts=10+value['new_network_attempts'],
        bytes=120,index_bytes=110,observed_bytes=120,uncertain_bytes=0)
    path=root/'control'/(stage+'.receipt.json');path.write_text(json.dumps(value))
    return path,value


@pytest.mark.parametrize('stage',['retry','qualification'])
def test_only_real_settled_stage_receipt_can_launch_continuation(tmp_path,monkeypatch,stage):
    p,value=stage_fixture(tmp_path,monkeypatch,stage)
    assert m.verify_stage(stage)==m.identity(p)
    value['status']='TERMINAL_FAILURE';p.write_text(json.dumps(value))
    with pytest.raises(ValueError,match='failed'):m.verify_stage(stage)


@pytest.mark.parametrize('mutation',['unresolved','arithmetic','diagnostics','window','uncertainty'])
def test_stage_costs_and_remaining_scope_cannot_be_reset(tmp_path,monkeypatch,mutation):
    p,v=stage_fixture(tmp_path,monkeypatch)
    if mutation=='unresolved':v['ledger_attempt_summary']['unresolved_request_ids']=['missing']
    if mutation=='arithmetic':v['lifetime_counters_after']['request_attempts']+=1
    if mutation=='diagnostics':v['diagnostic_totals_added_once']['attempts']=0
    if mutation=='window':v['new_network_attempts']=64
    if mutation=='uncertainty':v['lifetime_counters_after']['uncertain_bytes']=1
    p.write_text(json.dumps(v))
    with pytest.raises(ValueError):m.verify_stage('qualification')


def test_launch_intent_precedes_spawn_and_failed_record_retains_owned_PID(monkeypatch,tmp_path):
    events=[];monkeypatch.setattr(m,'ROOT',tmp_path)
    monkeypatch.setattr(m,'validate_intent',lambda _:None)
    monkeypatch.setattr(m,'window',lambda:None)
    monkeypatch.setattr(m.resources,'guard',lambda *a,**k:None)
    def record(path,value,*a,**k):
        events.append(path.name)
        if path.name.endswith('launch.started.json'):raise ValueError('Fixture storage refusal')
    monkeypatch.setattr(m,'record',record)
    def spawn(*a,**k):
        events.append('Popen');return SimpleNamespace(pid=os.getpid(),poll=lambda:None)
    monkeypatch.setattr(m.subprocess,'Popen',spawn)
    value=dict(sources={'resume_gefs_service_indices.py':m.identity(Path(m.runner.__file__).resolve())})
    with pytest.raises(ValueError,match='storage refusal') as caught:m.spawn(value,'collector')
    assert events==['collector.launch.intent.json','Popen','collector.launch.started.json']
    assert caught.value.owned_launch['pid']==os.getpid()
    assert caught.value.owned_launch['start_ticks']>0


def test_first_postadmission_failure_uses_existing_root_for_closeout(monkeypatch,tmp_path):
    root=tmp_path/'new';monkeypatch.setattr(m,'ROOT',root)
    monkeypatch.setattr(m,'PYTHON',sys.executable);monkeypatch.setattr(m,'window',lambda:None)
    monkeypatch.setattr(m.runner,'build_plan',lambda:{})
    monkeypatch.setattr(m,'preservation',lambda:{})
    monkeypatch.setattr(m,'intent',lambda _:{});monkeypatch.setattr(m,'validate_intent',lambda _:None)
    def admit(_):root.mkdir();return {'fixture':True}
    monkeypatch.setattr(m.resources,'admit',admit)
    timing=tmp_path/'timing.json';timing.write_text('{}')
    def fail(*a,**k):raise ValueError('First output refused')
    monkeypatch.setattr(m,'record',fail)
    saved=[]
    def closeout(path,value):
        assert path.parent.is_dir();saved.append(path);path.write_text(json.dumps(value))
    monkeypatch.setattr(m.resources,'cleanup_save',closeout)
    result=m.deploy(timing)
    assert result['status']=='HOLD_INDEPENDENT_REVIEW'
    assert saved==[root/'deployment.failure.json']
    assert not (root/'control').exists()
