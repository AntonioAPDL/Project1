"""Offline continuation checks through the unchanged collector and transport."""
from datetime import datetime, timezone, timedelta
import importlib.util
import json
import fcntl
from pathlib import Path
import socket
import sys
import time
from types import SimpleNamespace

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import resume_gefs_service_indices as m
import test_gefs_transport_recovery as wire


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('No network permitted'))
    monkeypatch.setattr(wire.collector.shutil,'disk_usage',lambda _:SimpleNamespace(free=10**15))
    monkeypatch.setattr(m,'guard',lambda *a,**k:None)
    monkeypatch.setattr(m,'stamp',lambda:datetime(2026,12,11,10,tzinfo=timezone.utc))
    monkeypatch.setattr(m,'_LAST_RESOURCE_CHECK',time.monotonic())


def directory(budget):
    return wire.collector.directories(budget.ledger.parent,m.FAILED_TASK['study_origin'])


def restored(budget,maximum=None):
    cls=m.guarded_budget_class(wire.collector)
    return cls(budget.ledger.parent,budget.limits,wire.collector.Storage(budget.ledger.parent,budget.limits),
               'indices',maximum,settle_abandoned=False)


def first503(tmp_path,monkeypatch):
    b=wire.make_budget(tmp_path)
    call,opener,factory,sleeps=wire.adapter(monkeypatch,[wire.Response(status=503)])
    with pytest.raises(ValueError,match='HTTP status'):call(m.FAILED_URL,b,directory(b),wire.EXPECTED)
    assert b.request_attempts==1 and not b.pending and not b.reservations
    assert factory.sessions[0].outcome.raw.reads==0
    return b


def test_exact_failed_first_attempt_then_success_and_cache_has_zero_http(tmp_path,monkeypatch):
    first=first503(tmp_path,monkeypatch);b=restored(first,1)
    m.require_retry_state(b,False)
    call,opener,factory,_=wire.adapter(monkeypatch,[wire.Response()])
    assert call(m.FAILED_URL,b,directory(b),wire.EXPECTED)[0]==b'data'
    assert b.request_attempts==2 and b.new_requests==1 and opener.requests_opened==1
    assert call(m.FAILED_URL,b,directory(b),wire.EXPECTED)[0]==b'data'
    assert opener.requests_opened==1
    events=wire.events(b)
    assert len([x for x in events if x['event']=='request'])==2
    assert len([x for x in events if x['event']=='request_error'])==1
    assert len([x for x in events if x['event']=='request_complete'])==1
    assert b.bytes==4 and not b.pending and not b.reservations


def test_explicit_retry_writes_actual_origin_cache_then_inventory_reuses_it(tmp_path,monkeypatch):
    b=restored(first503(tmp_path,monkeypatch),1)
    monkeypatch.setattr(m,'CAMPAIGN',b.ledger.parent)
    call,opener,_,_=wire.adapter(monkeypatch,[wire.Response()])
    inv={'objects':{m.FAILED_URL.split('.com/',1)[1]:wire.EXPECTED}}
    checked_tasks=[]
    module=SimpleNamespace(directories=wire.collector.directories,
        index_record=lambda task,raw,inventory:checked_tasks.append((task,raw,inventory)))
    m.retry_exact_index(module,{'_inventories':{m.FAILED_TASK['study_origin']:inv}},b,call)
    assert m.response_path(m.FAILED_TASK).is_file()
    assert checked_tasks==[(m.FAILED_TASK,b'data',inv)]
    assert call(m.FAILED_URL,b,directory(b),wire.EXPECTED)[0]==b'data'
    assert opener.requests_opened==1 and b.new_requests==1
    wrong=b.ledger.parent/'origin=2022-11-29'
    assert not wrong.exists()


def test_second503_stops_and_lifetime_cannot_be_reset(tmp_path,monkeypatch):
    b=restored(first503(tmp_path,monkeypatch),1);m.require_retry_state(b,False)
    call,opener,_,sleeps=wire.adapter(monkeypatch,[wire.Response(status=503)])
    with pytest.raises(ValueError,match='HTTP status'):call(m.FAILED_URL,b,directory(b),wire.EXPECTED)
    assert b.request_attempts==2 and opener.requests_opened==1 and sleeps==[]
    again=restored(b)
    with pytest.raises(ValueError,match='one prior attempt'):m.require_retry_state(again,False)
    with pytest.raises(ValueError,match='lifetime'):call(m.FAILED_URL,again,directory(again),wire.EXPECTED)
    assert opener.requests_opened==1 and not again.pending and not again.reservations


@pytest.mark.parametrize('status',[301,403,404,410,429,500])
def test_other_status_on_explicit_second_attempt_is_terminal(tmp_path,monkeypatch,status):
    b=restored(first503(tmp_path,monkeypatch),1)
    call,opener,_,sleeps=wire.adapter(monkeypatch,[wire.Response(status=status)])
    with pytest.raises(ValueError,match='HTTP status'):call(m.FAILED_URL,b,directory(b),wire.EXPECTED)
    assert opener.requests_opened==1 and b.request_attempts==2 and sleeps==[]
    assert not list(directory(b).joinpath('responses').glob('*.json'))


def test_successful_request_with_lost_cache_is_never_repeated(tmp_path,monkeypatch):
    b=wire.make_budget(tmp_path);call,opener,_,_=wire.adapter(monkeypatch,[wire.Response()])
    call(m.FAILED_URL,b,directory(b),wire.EXPECTED)
    for p in (directory(b)/'responses').glob('*.json'):p.unlink()
    b=restored(b)
    with pytest.raises(ValueError,match='lost its valid cache'):call(m.FAILED_URL,b,directory(b),wire.EXPECTED)
    assert opener.requests_opened==1 and b.request_attempts==1


def test_generation_change_is_not_adopted_or_cached(tmp_path,monkeypatch):
    b=restored(first503(tmp_path,monkeypatch),1)
    call,opener,_,_=wire.adapter(monkeypatch,[wire.Response(headers={'ETag':'"different"'})])
    with pytest.raises(ValueError,match='ETag'):call(m.FAILED_URL,b,directory(b),wire.EXPECTED)
    assert opener.requests_opened==1 and not list((directory(b)/'responses').glob('*.json'))


def test_expiry_is_checked_at_each_http_boundary(tmp_path,monkeypatch):
    b=restored(first503(tmp_path,monkeypatch),1)
    monkeypatch.setattr(m,'stamp',lambda:datetime.fromisoformat(m.REVIEW)-timedelta(seconds=89))
    call,opener,_,_=wire.adapter(monkeypatch,[wire.Response()])
    with pytest.raises(ValueError,match='Insufficient prospective time'):call(m.FAILED_URL,b,directory(b),wire.EXPECTED)
    assert opener.requests_opened==0 and b.request_attempts==1


def test_native_or_range_request_refused_before_http(tmp_path,monkeypatch):
    b=restored(wire.make_budget(tmp_path))
    with pytest.raises(ValueError,match='Only declared full index'):b.before_request(m.FAILED_URL[:-4],0,3)
    assert b.request_attempts==0


def test_inherited_diagnostics_are_added_once_and_not_to_index_body(tmp_path):
    path=m.ANCESTOR/'sources/gefs_quarantined_index_inventory.py'
    spec=importlib.util.spec_from_file_location('_original_quarantine_seed_fixture',path)
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    b=wire.make_budget(tmp_path,source_body_bytes=40000000000,maximum_total_attempts=1041600)
    totals=dict(attempts=5,charged=10076160,observed=10076160,uncertain=0)
    old.seed_external(b,totals)
    assert b.bytes==b.observed_bytes==10076160 and b.request_attempts==5 and b.index_bytes==0
    with pytest.raises(ValueError,match='already seeded'):old.seed_external(b,totals)


def authority_fixture(tmp_path):
    p=tmp_path/'plan.json';p.write_text('{}'); helper=tmp_path/'resource.py';helper.write_text('# fixture\n')
    rootplan=tmp_path/'plan.md';rootplan.write_text('fixture')
    a=m.make_authority(p,helper,rootplan)
    plan=dict(runtime=str(m.RUNTIME),expires_utc=m.EXPIRY,retry_attempts=1,qualification_attempts=63,
        limits=dict(m.EXPECTED_LIMITS),failed_task=dict(m.FAILED_TASK),failed_url=m.FAILED_URL,
        stopped_ledger_prefix=dict(m.PREFIX),diagnostic_totals=dict(attempts=5,charged=10076160,observed=10076160,uncertain=0),
        missing_descriptors=3705,expected_successful_index_bytes=19300000,
        maximum_new_attempts=7409,last_start_utc=m.LATEST,review_utc=m.REVIEW,**m.FLAGS)
    return a,plan


def test_valid_authority_and_immutable_bound_source(tmp_path):
    a,plan=authority_fixture(tmp_path);m.validate_authority(a,plan)
    Path(a['resource_helper']['path']).write_text('changed')
    with pytest.raises(ValueError,match='Bound evidence changed'):m.validate_authority(a,plan)


@pytest.mark.parametrize('field,value',[('native_authorized',True),('retry_attempts',True),
    ('qualification_attempts',64),('root_review_approved',False)])
def test_authority_scope_refusals(tmp_path,field,value):
    a,plan=authority_fixture(tmp_path);a[field]=value
    with pytest.raises(ValueError):m.validate_authority(a,plan)


@pytest.mark.parametrize('field,value',[('native_authorized',True),('source_recipe_adopted',True),
    ('diagnostic_totals',dict(attempts=0,charged=0,observed=0,uncertain=0)),('missing_descriptors',3704)])
def test_plan_scope_refusals(tmp_path,field,value):
    a,plan=authority_fixture(tmp_path);plan[field]=value
    with pytest.raises(ValueError):m.validate_authority(a,plan)


def test_authority_expired_and_naive_time_are_refused(tmp_path):
    a,plan=authority_fixture(tmp_path)
    for at in [datetime.fromisoformat(m.EXPIRY),datetime(2026,12,11,10)]:
        with pytest.raises(ValueError):m.validate_authority(a,plan,at=at)


def test_altered_stopped_prefix_is_refused(tmp_path):
    p=tmp_path/'ledger';p.write_bytes(b'original\ntail\n');ref=m.identity(p,9);m.checked(ref,prefix=True)
    p.write_bytes(b'changed!\ntail\n')
    with pytest.raises(ValueError):m.checked(ref,prefix=True)


def test_exact_task_schedule_and_final_counts():
    ts=m.tasks('2022-12-14');assert len(ts)==3472 and ts[3239]==m.FAILED_TASK
    assert len({t['object_url'] for t in ts})==3472
    m.check_terminal_counts(dict(m.FINAL_COUNTS))
    for field in m.FINAL_COUNTS:
        bad=dict(m.FINAL_COUNTS);bad[field]+=1
        with pytest.raises(ValueError):m.check_terminal_counts(bad)


def test_waiting_handoff_is_read_only_none(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'CONTROL',tmp_path/'absent')
    assert m.terminal_handoff() is None and not (tmp_path/'absent').exists()


def test_process_identity_reuse_and_zombie(tmp_path):
    p=tmp_path/'12';p.mkdir();fields=['S']+['0']*18+['1234']
    (p/'stat').write_text('12 (fixture) '+' '.join(fields))
    assert m.process_is_live(12,1234,tmp_path)
    assert not m.process_is_live(12,1235,tmp_path)
    fields[0]='Z';(p/'stat').write_text('12 (fixture) '+' '.join(fields))
    assert not m.process_is_live(12,1234,tmp_path)
    assert not m.process_is_live(13,1234,tmp_path)


def test_outer_expiry_uses_preallocated_closeout_without_production_or_http(tmp_path,monkeypatch):
    a,plan=authority_fixture(tmp_path);control=tmp_path/'control';control.mkdir()
    authority=control/'authority.json';authority.write_text(json.dumps(a))
    calls=[]
    class Lock:
        def __enter__(self):return self
        def __exit__(self,*args):return False
    def closeout(path,value,packet):
        calls.append((path,value,packet));path.write_text(json.dumps(dict(
            kind='preallocated_gefs_service_retry_cleanup_v1',status='HOLD',detail=value)))
        return m.identity(path)
    helper=SimpleNamespace(packet_lock=Lock,cleanup_save=closeout)
    monkeypatch.setattr(m,'AUTHORITY',authority);monkeypatch.setattr(m,'CONTROL',control)
    monkeypatch.setattr(m,'load_module',lambda *args:helper)
    monkeypatch.setattr(m,'production',lambda:pytest.fail('Expired cleanup initialized new work'))
    def expired(stage):raise ValueError('Recovery authority expired')
    monkeypatch.setattr(m,'_execute_stage',expired)
    got=m.execute_stage('qualification')
    assert got['status']=='TERMINAL_FAILURE' and len(calls)==1
    assert calls[0][0]==control/'qualification.failure.closeout.json'
    assert calls[0][1]['stage']=='qualification' and calls[0][1]['error']=='Recovery authority expired'
    assert calls[0][1]['model_fits_started']==0


def test_original503_task_unresolved_but_budget_closed(tmp_path,monkeypatch):
    b=first503(tmp_path,monkeypatch)
    old=m.load_module('_original_recovery_delta_fixture',m.TRANSPORT/'sources/qualify_gefs_transport_recovery.py')
    summary=old.delta_summary(wire.events(b))
    assert summary['new_attempts']==summary['failed_attempts']==1
    assert len(summary['unresolved_request_ids'])==1 and not b.pending and not b.reservations


def test_adapter_dependency_closure_cannot_be_removed_or_substituted(tmp_path):
    a,plan=authority_fixture(tmp_path)
    for value in ([],a['adapter_dependencies'][:1],list(reversed(a['adapter_dependencies']))):
        bad=dict(a,adapter_dependencies=value)
        with pytest.raises(ValueError,match='dependency closure'):m.validate_authority(bad,plan)


@pytest.mark.parametrize('raw',['{"x":1,"x":2}','{"x":NaN}','{"x":Infinity}'])
def test_ambiguous_bound_json_refused(tmp_path,raw):
    p=tmp_path/'input.json';p.write_text(raw)
    with pytest.raises(ValueError):m.read(p)


def test_controller_late_launch_is_refused_before_guard_or_HTTP(monkeypatch):
    monkeypatch.setattr(m,'stamp',lambda:datetime.fromisoformat(m.LATEST))
    monkeypatch.setattr(m,'guard',lambda *a,**k:pytest.fail('Late launch reached resource/HTTP work'))
    with pytest.raises(ValueError,match='Latest controller launch'):m._run_controller()


@pytest.mark.parametrize('role',['controller','qualification'])
def test_duplicate_live_owner_cannot_publish_failure_over_legitimate_run(tmp_path,monkeypatch,role):
    monkeypatch.setattr(m,'CONTROL',tmp_path)
    monkeypatch.setattr(m,'cleanup_failure',lambda *a,**k:pytest.fail('Duplicate poisoned live owner'))
    monkeypatch.setattr(m,'_run_controller',lambda:pytest.fail('Duplicate launched controller'))
    monkeypatch.setattr(m,'_execute_stage',lambda _:pytest.fail('Duplicate launched stage'))
    with (tmp_path/('.'+role+'.owner.lock')).open('a') as owner:
        fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
        result=m.run_controller() if role=='controller' else m.execute_stage(role)
    assert result['status']=='DUPLICATE_REJECTED'
    assert not list(tmp_path.glob('*.json'))


@pytest.mark.parametrize('role',['controller','qualification'])
def test_consumed_stage_is_rejected_without_altering_earlier_closeout(tmp_path,monkeypatch,role):
    monkeypatch.setattr(m,'CONTROL',tmp_path)
    marker=tmp_path/(role+'.started.json');marker.write_text('{"original":true}')
    monkeypatch.setattr(m,'cleanup_failure',lambda *a,**k:pytest.fail('Consumed stage produced new failure'))
    result=m.run_controller() if role=='controller' else m.execute_stage(role)
    assert result['status']=='DUPLICATE_REJECTED' and marker.read_text()=='{"original":true}'
    assert not list(tmp_path.glob('*.failure.closeout.json'))
