"""Finite offline bootstrap checks; no campaign acquisition or real launches."""
from datetime import datetime,timezone,timedelta
import copy
import json
import os
from pathlib import Path
import resource
import socket
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import supervise_gefs_503_recovery as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('No network permitted'))
    monkeypatch.setattr(m.resource,'setrlimit',lambda *a:None)
    monkeypatch.setattr(m,'now',lambda:datetime(2026,12,11,10,tzinfo=timezone.utc))


@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'ROOT',tmp_path/'data_runtime_not_created')
    old=tmp_path/'predecessor';old.mkdir(mode=0o700)
    def put(path,value):path.write_text(json.dumps(value));path.chmod(0o600);return m.identity(path)
    old_intent=put(old/'intent.json',dict(private_root=str(old),runtime=str(m.ROOT),automatic_restarts=0))
    put(old/'started.json',dict(pid=99999999,intent=old_intent))
    put(old/'status.json',dict(status='WAIT_RESOURCE_CAPACITY',new_HTTP_requests=0,new_authorities=0))
    proof=dict(kind='gefs_503_policy_revision_retirement_v1',
        reason='Prospective user-authorized storage-policy revision',process_stopped=True,
        old_intent_will_not_restart=True,acquisition_runtime_exists=False,scientific_requests_started=0,
        launch=dict(intent=old_intent,private_root=str(old),pid=99999999,start_ticks=1))
    proofref=put(old/'retirement.root.json',proof)
    monkeypatch.setattr(m,'RETIREMENT',Path(proofref['path']))
    monkeypatch.setattr(m,'RETIREMENT_SHA',proofref['sha256'])
    sources=[]
    for name in ('rootplan','resources','collector','monitor'):
        p=tmp_path/(name+'.py');p.write_text('# fixture\n');sources.append(p)
    ref=m.prepare_bootstrap(tmp_path/'private',*sources)
    return Path(ref['path']),m.read(ref['path'])


def test_private_bootstrap_and_exact_source_closure(setup):
    path,intent=setup;m.validate(intent)
    assert intent['kind']=='gefs_503_bootstrap_intent_v2'
    assert intent['user_authorized_storage_policy_revision'] is True
    assert intent['storage_policy_kind']==m.STORAGE_POLICY
    assert intent['predecessor_retirement']==m.identity(m.RETIREMENT)
    assert set(intent['sources'])=={'supervisor','root_plan','resources','collector','monitor'}
    assert path.stat().st_mode&0o777==0o600
    assert path.parent.stat().st_mode&0o777==0o700
    assert m.private_usage(path.parent)<m.TOTAL and not m.ROOT.exists()
    Path(intent['sources']['monitor']['path']).write_text('changed')
    with pytest.raises(ValueError,match='source changed'):m.validate(intent)


@pytest.mark.parametrize('field,value',[('poll_seconds',1),('last_start_utc','2027-01-01T00:00:00+00:00'),
    ('automatic_restarts',1),('source_adoption_authorized',True),('maximum_private_bytes',2*1024**2),
    ('storage_policy_kind','legacy'),('user_authorized_storage_policy_revision',False),
    ('predecessor_retirement',dict(unbound=True)),('review_utc','2027-01-01T00:00:00+00:00'),
    ('expiry_utc','2027-01-01T00:00:00+00:00'),('startup_acknowledgement_seconds',181)])
def test_scope_refusal(setup,field,value):
    _,intent=setup;intent[field]=value
    with pytest.raises(ValueError):m.validate(intent)


def test_other_filesystem_is_required(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'BASE',tmp_path)
    with pytest.raises(ValueError,match='separate-filesystem'):
        m.prepare_bootstrap(tmp_path/'bad',tmp_path,tmp_path,tmp_path,tmp_path)
    assert not (tmp_path/'bad').exists()


def test_symlink_and_total_retention_refused(setup,tmp_path):
    path,intent=setup
    (path.parent/'link').symlink_to(path)
    with pytest.raises(ValueError,match='Unsafe'):m.private_usage(path.parent)
    (path.parent/'link').unlink()
    with pytest.raises(ValueError,match='reserve exhausted'):
        m.local_save(path.parent,'huge.json',dict(text='a'*m.FILE_LIMIT))


@pytest.mark.parametrize('message',sorted(m.RESOURCE_HOLDS))
def test_only_new_dynamic_capacity_hold_can_wait(setup,monkeypatch,message):
    _,intent=setup
    monkeypatch.setattr(m,'module',lambda *a:pytest.fail('Do not re-enter the legacy fixed floor'))
    assert m.recoverable_space_hold(intent,ValueError(message))
    intent['storage_policy_kind']='legacy'
    assert not m.recoverable_space_hold(intent,ValueError(message))


@pytest.mark.parametrize('message',['Joint resource obligation does not fit',
    'Joint storage or free-space obligations do not fit','Original resource evidence is held',
    'Combined physical free-space reserve does not fit','Combined physical free-space reservation does not fit',
    'Aggregate candidate envelope does not fit','Source changed','Existing packet cap exceeded'])
def test_legacy_or_nonspace_failures_are_not_waitable(setup,monkeypatch,message):
    _,intent=setup
    monkeypatch.setattr(m,'module',lambda *a:pytest.fail('Do not call the frozen legacy guard'))
    assert not m.recoverable_space_hold(intent,ValueError(message))


def test_preflight_uses_only_prospective_helper_api(monkeypatch):
    calls=[]
    helper=SimpleNamespace(POLICY=m.STORAGE_POLICY,
        preflight=lambda **kw:calls.append(kw) or dict(status='ALLOW'),
        inherited_module=lambda:pytest.fail('Frozen guard cannot re-enter'),
        decide=lambda *a:pytest.fail('No inherited free-space decision'))
    assert m.preflight(helper)==dict(status='ALLOW')
    assert calls==[dict(incoming=65536,packet='control')]
    helper.POLICY='old'
    with pytest.raises(ValueError,match='prospective'):m.preflight(helper)


@pytest.mark.parametrize('fault',['changed_proof','http','authority','admission','live','runtime'])
def test_predecessor_retirement_blocks_competing_or_started_work_before_replacement(setup,monkeypatch,tmp_path,fault):
    _,intent=setup;old=m.RETIREMENT.parent
    if fault=='changed_proof':m.RETIREMENT.write_text('{}')
    elif fault in ('http','authority'):
        status=m.read(old/'status.json');status['new_HTTP_requests' if fault=='http' else 'new_authorities']=1
        (old/'status.json').write_text(json.dumps(status))
    elif fault=='admission':(old/'admission.started.json').write_text('{}')
    elif fault=='runtime':m.ROOT.mkdir()
    else:
        proof=m.read(m.RETIREMENT);proof['launch']['pid']=os.getpid()
        proof['launch']['start_ticks']=int(Path(f'/proc/{os.getpid()}/stat').read_text().split(') ',1)[1].split()[19])
        m.RETIREMENT.write_text(json.dumps(proof));monkeypatch.setattr(m,'RETIREMENT_SHA',m.identity(m.RETIREMENT)['sha256'])
        started=m.read(old/'started.json');started['pid']=os.getpid();(old/'started.json').write_text(json.dumps(started))
    fresh=tmp_path/'replacement_not_created'
    src=intent['sources']
    with pytest.raises(ValueError):m.prepare_bootstrap(fresh,*[src[k]['path'] for k in ('root_plan','resources','collector','monitor')])
    assert not fresh.exists()


def test_wait_then_allow_admits_once_and_never_before_allow(setup,monkeypatch):
    path,intent=setup;clock=[datetime(2026,12,11,10,tzinfo=timezone.utc)];calls=[];count=[0]
    monkeypatch.setattr(m,'now',lambda:clock[0])
    monkeypatch.setattr(m,'module',lambda *a:object())
    def preflight(_):
        count[0]+=1
        if count[0]==1:raise ValueError('Original resource evidence is held')
        return dict(status='ALLOW')
    monkeypatch.setattr(m,'preflight',preflight);monkeypatch.setattr(m,'recoverable_space_hold',lambda *a:True)
    def admit(i):calls.append(count[0]);return dict(status='LAUNCHED_ONCE')
    monkeypatch.setattr(m,'admit_and_launch',admit)
    result=m.run(path,sleep=lambda seconds:clock.__setitem__(0,clock[0]+timedelta(seconds=seconds)))
    assert result['status']=='LAUNCHED_ONCE' and calls==[2] and not m.ROOT.exists()
    assert m.read(path.parent/'status.json')['status']=='LAUNCHED_ONCE'
    with pytest.raises(ValueError,match='already consumed'):m.run(path)
    assert calls==[2]


def test_finite_wait_stops_at_original_latest_start_without_admission(setup,monkeypatch):
    path,_=setup;clock=[m.LATEST-timedelta(seconds=300)]
    monkeypatch.setattr(m,'now',lambda:clock[0]);monkeypatch.setattr(m,'module',lambda *a:object())
    monkeypatch.setattr(m,'preflight',lambda _:(_ for _ in ()).throw(ValueError('Original resource evidence is held')))
    monkeypatch.setattr(m,'recoverable_space_hold',lambda *a:True)
    monkeypatch.setattr(m,'admit_and_launch',lambda _:pytest.fail('Admission after cutoff'))
    result=m.run(path,sleep=lambda seconds:clock.__setitem__(0,clock[0]+timedelta(seconds=seconds)))
    assert result['status']=='HOLD_LATEST_START_REACHED' and not m.ROOT.exists()


def test_structural_failure_stops_without_wait_or_admission(setup,monkeypatch):
    path,_=setup;monkeypatch.setattr(m,'module',lambda *a:object())
    monkeypatch.setattr(m,'preflight',lambda _:(_ for _ in ()).throw(ValueError('source changed')))
    monkeypatch.setattr(m,'admit_and_launch',lambda _:pytest.fail('Unexpected admission'))
    result=m.run(path,sleep=lambda _:pytest.fail('Unexpected wait'))
    assert result['status']=='HOLD_INDEPENDENT_REVIEW' and not m.ROOT.exists()


def test_partial_bootstrap_failure_does_not_restart(setup,monkeypatch):
    path,_=setup;calls=[];monkeypatch.setattr(m,'module',lambda *a:object())
    monkeypatch.setattr(m,'preflight',lambda _:dict(status='ALLOW'))
    def failed(_):calls.append(1);raise ValueError('qualification failed')
    monkeypatch.setattr(m,'admit_and_launch',failed)
    assert m.run(path)['status']=='HOLD_INDEPENDENT_REVIEW' and calls==[1]
    with pytest.raises(ValueError,match='consumed'):m.run(path)
    assert calls==[1]


def test_child_limits_preserve_parent_hard_file_allowance(setup,monkeypatch):
    _,intent=setup;calls=[]
    monkeypatch.setattr(m.resource,'getrlimit',lambda _: (m.FILE_LIMIT,resource.RLIM_INFINITY))
    monkeypatch.setattr(m.resource,'setrlimit',lambda k,v:calls.append((k,v)))
    m.child_limits(intent)
    assert (resource.RLIMIT_FSIZE,(256*1024**2,resource.RLIM_INFINITY)) in calls
    assert (resource.RLIMIT_AS,(2*1024**3,2*1024**3)) in calls


def test_launch_boundary_is_not_renewed(monkeypatch):
    monkeypatch.setattr(m,'now',lambda:m.LATEST)
    with pytest.raises(ValueError,match='no new child'):m.launch_window()
    assert m.environment()['PYTHONDONTWRITEBYTECODE']=='1'
    assert m.environment()['OPENBLAS_NUM_THREADS']==m.environment()['OMP_NUM_THREADS']=='1'


def test_private_output_is_finite_and_exclusive(setup):
    path,_=setup;m.local_save(path.parent,'one.json',dict(ok=True))
    with pytest.raises(FileExistsError):m.local_save(path.parent,'one.json',dict(ok=True))
    m.local_save(path.parent,'one.json',dict(ok=False),replace=True)
    assert m.read(path.parent/'one.json')==dict(ok=False)


def test_command_keeps_same_interpreter_and_no_bytecode(setup):
    _,intent=setup;c=m.command(intent,'collector','retry')
    assert c==[sys.executable,'-B',intent['sources']['collector']['path'],'retry']


def test_pipeline_orders_qualification_and_monitor_before_collecting_owner(setup,monkeypatch):
    _,intent=setup;events=[]
    def admit(_):
        events.append('admit');(m.ROOT/'control').mkdir(parents=True);return dict(resource=True)
    resources=SimpleNamespace(admit=admit)
    collector=SimpleNamespace(build_plan=lambda:dict(plan=True),make_authority=lambda *a:dict(authority=True))
    monitor=SimpleNamespace(build_plan=lambda *a:dict(plan=True),identity=m.identity,ROOT=m.ROOT,
        REVIEW=m.REVIEW,EXPIRY=m.EXPIRY,FLAGS={},__file__=intent['sources']['monitor']['path'])
    def modules(ref,name):return resources if 'resources' in name else collector if 'collector' in name else monitor
    def save(_,p,v,packet='control'):
        p.write_text(json.dumps(v));return m.identity(p)
    monkeypatch.setattr(m,'module',modules);monkeypatch.setattr(m,'save_data',save)
    monkeypatch.setattr(m,'bounded_child',lambda i,r,args,t:events.append('deploy' if '--deploy' in args else args[0]))
    monkeypatch.setattr(m,'verify_stage',lambda _,s:events.append('verify_'+s) or dict(stage=s))
    monkeypatch.setattr(m,'spawn_durable',lambda i,r,role,args:events.append('spawn_'+role) or dict(role=role))
    got=m.admit_and_launch(intent)
    assert events==['admit','prepare','retry','verify_retry','qualification','verify_qualification','deploy','spawn_monitor','spawn_collector']
    assert got['status']=='LAUNCHED_ONCE' and (m.ROOT/'control/bootstrap.launch.json').exists()


def stage_fixture(setup):
    _,intent=setup;(m.ROOT/'control').mkdir(parents=True)
    authority=m.ROOT/'control/authority.json';authority.write_text('{}')
    value=dict(kind='gefs_503_index_continuation_stage_v1',stage='retry',status='STAGE_COMPLETED',
        new_network_attempts=1,maximum_new_requests=1,
        lifetime_counters_before=dict(request_attempts=100,bytes=1000,index_bytes=900),
        lifetime_counters_after=dict(request_attempts=101,bytes=1010,index_bytes=910,observed_bytes=1010,uncertain_bytes=0),
        diagnostic_totals_added_once=dict(attempts=5,charged=10076160,observed=10076160,uncertain=0),
        ledger_attempt_summary=dict(unresolved_request_ids=[]),ledger_after=dict(ledger=True),authority=m.identity(authority),
        native_authorized=False,complete_index_release_authorized=False,source_recipe_adopted=False,fitting_authorized=False)
    collector=SimpleNamespace(checked=lambda *a,**k:None,PREFIX={},identity=m.identity,AUTHORITY=authority)
    return value,collector


@pytest.mark.parametrize('fault',[None,'extra_attempt','arithmetic','unresolved','scope'])
def test_actual_stage_receipt_checks(setup,fault):
    value,collector=stage_fixture(setup)
    if fault=='extra_attempt':value['new_network_attempts']=2
    if fault=='arithmetic':value['lifetime_counters_after']['bytes']=1011
    if fault=='unresolved':value['ledger_attempt_summary']['unresolved_request_ids']=['failed']
    if fault=='scope':value['native_authorized']=True
    p=m.ROOT/'control/retry.receipt.json';p.write_text(json.dumps(value))
    if fault is None:assert m.verify_stage(collector,'retry')==m.identity(p)
    else:
        with pytest.raises(ValueError):m.verify_stage(collector,'retry')


@pytest.mark.parametrize('fault',[None,'source','missing_ack'])
def test_durable_start_requires_exact_ack_and_preserves_launch_attempt(setup,monkeypatch,fault):
    _,intent=setup;(m.ROOT/'control').mkdir(parents=True);(m.ROOT/'monitor').mkdir()
    authority=m.ROOT/'control/monitor.authority.json'
    authority.write_text(json.dumps(dict(source=intent['sources']['monitor' if fault!='source' else 'collector'])))
    pid=os.getpid();ticks=int(Path(f'/proc/{pid}/stat').read_text().split(') ',1)[1].split()[19])
    if fault!='missing_ack':
        (m.ROOT/'monitor/started.json').write_text(json.dumps(dict(process=dict(pid=pid,start_ticks=ticks),authority=m.identity(authority))))
    class Lock:
        def __enter__(self):return self
        def __exit__(self,*a):return False
    helper=SimpleNamespace(packet_lock=Lock,guard=lambda *a,**k:None)
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**k:SimpleNamespace(pid=pid,poll=lambda:None))
    if fault=='missing_ack':
        times=iter([0,1,182]);monkeypatch.setattr(m.time,'monotonic',lambda:next(times))
        monkeypatch.setattr(m.time,'sleep',lambda _:None)
    if fault is None:
        result=m.spawn_durable(intent,helper,'monitor',['--authority',authority,'--execute'])
        assert result['startup_acknowledgement']==m.identity(m.ROOT/'monitor/started.json')
    else:
        with pytest.raises(ValueError):m.spawn_durable(intent,helper,'monitor',['--authority',authority,'--execute'])
    assert (Path(intent['private_root'])/'monitor.launch.started.json').exists()


def test_startup_acknowledgement_can_arrive_after_90_seconds_without_extending_http_or_clocks(setup,monkeypatch):
    _,intent=setup;(m.ROOT/'control').mkdir(parents=True);(m.ROOT/'monitor').mkdir()
    authority=m.ROOT/'control/monitor.authority.json';authority.write_text(json.dumps(dict(source=intent['sources']['monitor'])))
    pid=os.getpid();ticks=int(Path(f'/proc/{pid}/stat').read_text().split(') ',1)[1].split()[19])
    class Lock:
        def __enter__(self):return self
        def __exit__(self,*a):return False
    helper=SimpleNamespace(packet_lock=Lock,guard=lambda *a,**k:None)
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**k:SimpleNamespace(pid=pid,poll=lambda:None))
    # Actual acknowledgement occurs while checking at 105 seconds; the old
    # 90-second startup bound would have rejected it before the marker read.
    times=iter([0,105]);monkeypatch.setattr(m.time,'monotonic',lambda:next(times))
    (m.ROOT/'monitor/started.json').write_text(json.dumps(dict(process=dict(pid=pid,start_ticks=ticks),authority=m.identity(authority))))
    result=m.spawn_durable(intent,helper,'monitor',[])
    assert result['startup_acknowledgement']==m.identity(m.ROOT/'monitor/started.json')
    assert intent['startup_acknowledgement_seconds']==180
    assert intent['last_start_utc']==m.LATEST.isoformat() and intent['review_utc']==m.REVIEW.isoformat()
    assert intent['expiry_utc']==m.EXPIRY.isoformat()
