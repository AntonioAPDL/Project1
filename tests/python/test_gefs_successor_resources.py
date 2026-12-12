"""Offline private-fixture checks; no authority publication or runtime locks."""
import ast
import base64
import copy
from contextlib import contextmanager
from datetime import datetime,timedelta,timezone
import fcntl
import importlib.util
import json
import os
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT=Path(__file__).resolve().parents[2]


def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


r=load(ROOT/'scripts/gefs_successor_resources.py','successor_resource_tests')
i=load(ROOT/'scripts/gefs_successor_inventory.py','successor_inventory_tests')
old=r.frozen()


def prior():
    return dict(status='HISTORICAL_NON_FREE_CONDITIONS_VERIFIED',aggregate_ancillary_limit=200*r.MIB,
        projected_candidate_upper_bound=2949814594,unchanged_candidate_limit=4*1024**3,
        remaining_ancillary_bytes=120*r.MIB,free_bytes=80647467008,
        campaign_occupancy_measured=False,campaign_credit_bytes=0,full_campaign_reservation_preserved=True,
        unchanged_campaign_limit=40*1024**3,candidate=dict(logical_bytes=2900000000,file_allocated_bytes=3000000000),
        immutable_bindings=[])


def empty():
    return dict(packets=dict(control=0,indices=0,monitor=0),charged_bytes=0,allocated_bytes=0)


def test_exact_default_assembler_ast_except_purpose_and_actual_entrypoint():
    original=ast.parse(Path(r.DEFAULT_REFERENCE['path']).read_text())
    candidate=ast.parse(Path(i.__file__).read_text())
    for tree in (original,candidate):
        tree.body[0]=ast.Expr(value=ast.Constant(value='PURPOSE'))
        for node in tree.body:
            if isinstance(node,ast.Assign) and any(isinstance(target,ast.Name) and target.id=='METADATA_SOURCE' for target in node.targets):
                node.value=ast.Constant(value='ACTUAL_NEW_ENTRYPOINT')
    assert ast.dump(original,include_attributes=False)==ast.dump(candidate,include_attributes=False)
    assert i.METADATA_SOURCE==r.CONTROLLER
    assert 'gefs_successor_r02_controller_20261211' in str(i.METADATA_SOURCE)
    assert r.identity(r.DEFAULT_REFERENCE['path'])==r.DEFAULT_REFERENCE


def test_new_assembler_refuses_old_entrypoint_identity_before_any_fd_access():
    old_entry='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_bounded_reader_recovery_20261211/scripts/continue_gefs_bounded_metadata.py'
    owned=dict(pid=os.getpid(),start_ticks=i.process_ticks(),source={'path':old_entry},fds={})
    with pytest.raises(ValueError,match='source changed'):
        i.verify_owned({},owned,lambda path:{'path':str(path)})


def test_complete_default_assembler_helper_attribute_contract():
    tree=ast.parse(Path(i.__file__).read_text());required=set()
    for node in ast.walk(tree):
        if not isinstance(node,ast.Attribute):continue
        target=node.value
        if isinstance(target,ast.Name) and target.id in ('helper','h'):required.add(node.attr)
        elif (isinstance(target,ast.Attribute) and isinstance(target.value,ast.Name)
            and target.value.id=='self' and target.attr=='helper'):required.add(node.attr)
    assert len(required)==31
    helper=r.make_helper()
    assert not sorted(name for name in required if not hasattr(helper,name))
    assert 'usage' in required and callable(helper.usage)


def test_usage_delegates_exact_root_allocation_and_preserves_private_accounting(tmp_path,monkeypatch):
    h=r.make_helper();h.ROOT=tmp_path/'packet';h.ROOT.mkdir()
    (h.ROOT/'indices').mkdir();(h.ROOT/'monitor').mkdir()
    (h.ROOT/'monitor'/'old.json').write_bytes(b'old')
    assert h.usage()==old.packet_usage(h.ROOT,h.ALLOCATIONS)
    captured=[]
    monkeypatch.setattr(h,'packet_usage',lambda root,allocations:captured.append((root,allocations)) or {'sentinel':True})
    assert h.usage()=={'sentinel':True} and captured==[(h.ROOT,h.ALLOCATIONS)]


def test_complete_default_constructor_exercises_real_usage_on_private_groups(private_helper,tmp_path,monkeypatch):
    h=private_helper;meta=tmp_path/'meta';meta.mkdir();output=meta/'run=fixture';control=h.ROOT/'monitor/fixture'
    monkeypatch.setattr(i,'META',meta)
    candidate=tmp_path/'candidate';candidate.mkdir();(candidate/'data').write_bytes(b'private')
    ancillary=tmp_path/'ancillary';ancillary.mkdir();summary=tmp_path/'summary';summary.mkdir()
    manifest=dict(retention_roots=[str(candidate)]);consumer=dict(ancillary_roots=[str(ancillary)],summary_roots=[str(summary)],
        ancillary_stages=[],converter_log_runtimes=[])
    legacy=dict(additional_retention_roots=[],additional_ancillary_roots=[],additional_summary_roots=[])
    groups={'legacy_'+key:roots for key,roots in i._legacy_groups(legacy,manifest,consumer).items()}
    groups.update(aggregate_candidate=[str(candidate)],packet_total=[str(h.ROOT)],packet_indices=[str(h.ROOT/'indices')],
        packet_monitor=[str(h.ROOT/'monitor')],outer_candidate=[str(candidate)],outer_ancillary=[str(ancillary)],
        outer_summaries=[str(summary)],metadata=[str(meta)],output=[str(output)])
    index=i.Inventory(h,groups,[control,output]);p=prior();p['candidate']=index.full('aggregate_candidate')
    snapshot={'resources':index.legacy_resources(legacy,manifest,consumer)}
    def inherited(helper,m,owned,capture=None):
        if capture is not None:capture['snapshot']=snapshot
        return p
    monkeypatch.setattr(i,'_inherited_measured',inherited)
    monkeypatch.setattr(i,'_outer_decide',lambda helper,profile,m,c,ref,incoming:(ref,
        {name:index.full(name) for name in ('outer_candidate','outer_ancillary','outer_summaries','metadata','output')}))
    def inventory(self):self._legacy_profile=legacy;self._groups=groups;return index
    monkeypatch.setattr(i.Resources,'_inventory',inventory);monkeypatch.setattr(i.Resources,'_check',lambda self:None)
    calls=[];actual=h.usage
    monkeypatch.setattr(h,'usage',lambda:calls.append(True) or actual())
    session=i.Resources(h,manifest,consumer,{'output_root':str(output)},None,
        dynamic_roots=[control,output],review_utc=datetime.fromisoformat(r.REVIEW))
    assert calls==[True] and session.fingerprint==index.fingerprint
    assert session.qualification_summary()['baseline_original_file_and_directory_measurements_equal'] is True


def test_caps_root_lock_and_reference_decider_are_not_redefined():
    h=r.make_helper()
    assert h.ROOT==old.ROOT and h.LOCK_PATH==old.LOCK_PATH and h.ALLOCATIONS==old.ALLOCATIONS
    assert h.ALLOCATIONS==dict(control=4*r.MIB,indices=24*r.MIB,monitor=4*r.MIB)
    assert h.decide is old.decide and h.validate_ancestor is old.validate_ancestor
    assert h.checked is old.checked
    assert h.EXPIRES!=old.EXPIRES and old.EXPIRES==r.OLD_EXPIRES
    assert h.AUTHORITY!=old.AUTHORITY and h.AUTHORITY==r.CONTROL/'resource.authorization.json'
    assert h._TRANSACTION is None and old._TRANSACTION is None
    assert h.ALLOCATIONS is not old.ALLOCATIONS


@pytest.mark.parametrize('incoming',[0,1,4095,4096,65536])
def test_frozen_admission_math_exact_parity(incoming):
    h=r.make_helper();assert h.decide(prior(),empty(),incoming,'monitor')==old.decide(prior(),empty(),incoming,'monitor')


@pytest.mark.parametrize('bad',['candidate','physical_credit','campaign_credit','free','monitor','incoming'])
def test_frozen_refusals_remain_binding(bad):
    p=prior();current=empty();incoming=0
    if bad=='candidate':p['projected_candidate_upper_bound']=4*1024**3
    elif bad=='physical_credit':p['candidate']['file_allocated_bytes']=0;p['free_bytes']=1
    elif bad=='campaign_credit':p['campaign_credit_bytes']=1
    elif bad=='free':p['free_bytes']=30*1024**3
    elif bad=='monitor':current['packets']['monitor']=4*r.MIB+1;current['charged_bytes']=4*r.MIB+1
    elif bad=='incoming':incoming=4*r.MIB+1
    for decide in (old.decide,r.make_helper().decide):
        with pytest.raises(ValueError):decide(p,current,incoming,'monitor')


@pytest.fixture
def private_helper(tmp_path,monkeypatch):
    h=r.make_helper();h.BASE=tmp_path;h.ROOT=tmp_path/'packet';h.ROOT.mkdir()
    (h.ROOT/'monitor').mkdir();(h.ROOT/'indices').mkdir()
    h.LOCK_PATH=tmp_path/'packet.lock';h.LOCK_PATH.touch();h.AUTHORITY=tmp_path/'new_authority.json'
    h.AUTHORITY.write_text('{}')
    monkeypatch.setattr(h,'validate_authority',lambda value,at:None)
    monkeypatch.setattr(h.shutil,'disk_usage',lambda _:SimpleNamespace(free=10**12))
    return h


def test_transaction_is_instance_owned_kernel_backed_and_released(private_helper):
    h=private_helper
    with h.packet_lock():
        transaction=h._TRANSACTION
        assert transaction['pid']==os.getpid()
        assert 'FLOCK' in Path('/proc/self/fdinfo',str(transaction['fd'])).read_text()
        assert old._TRANSACTION is None
        with pytest.raises(ValueError,match='not reentrant'):
            with h.packet_lock():pass
    assert h._TRANSACTION is None and old._TRANSACTION is None
    with h.LOCK_PATH.open('r+b') as stream:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)


def test_two_helper_objects_cannot_share_transaction_state(private_helper):
    other=r.make_helper()
    with private_helper.packet_lock():assert other._TRANSACTION is None and old._TRANSACTION is None


def test_guard_uses_new_authority_and_fresh_packet_counts_with_transaction_only_cache(private_helper,monkeypatch):
    h=private_helper;calls=[]
    monkeypatch.setattr(old,'validate_authority',lambda *args:pytest.fail('No old live admission'))
    monkeypatch.setattr(old,'inherited_evidence',lambda:calls.append('historical') or prior())
    with h.packet_lock():
        first=h.guard(0,packet='monitor')
        (h.ROOT/'monitor/private').write_bytes(b'stored')
        second=h.guard(0,packet='monitor')
        assert first['usage']['packets']['monitor']<second['usage']['packets']['monitor']
        assert calls==['historical'] and old._TRANSACTION is None
    with h.packet_lock():h.guard(0,packet='monitor')
    assert calls==['historical','historical']


def test_changed_packet_inode_or_foreign_pid_refuses(private_helper):
    h=private_helper
    with h.packet_lock():
        h._TRANSACTION['pid']=-1
        with pytest.raises(ValueError,match='Owned new'):h.preflight()
        h._TRANSACTION['pid']=os.getpid()
        h.LOCK_PATH.unlink();h.LOCK_PATH.touch()
        with pytest.raises(ValueError,match='transaction changed'):h.preflight()


def test_streamed_large_reference_and_alias_mutations_refuse(tmp_path):
    path=tmp_path/'ledger';path.write_bytes(b'x'*(3*r.MIB+1));ref=r.identity(path)
    assert r.checked(ref)==path
    path.write_bytes(b'y'*(3*r.MIB+1))
    with pytest.raises(ValueError,match='changed'):r.checked(ref)
    link=tmp_path/'alias';os.link(path,link)
    with pytest.raises(ValueError,match='unaliased'):r.identity(path)


def test_json_requires_parsed_bytes_match_the_original_digest(tmp_path,monkeypatch):
    path=tmp_path/'json';path.write_text('{"before":true}');ref=r.identity(path)
    monkeypatch.setattr(r,'identity',lambda *args:ref)
    path.write_text('{"after":true }')
    with pytest.raises(ValueError,match='bounded read'):r._json(path,64)


def test_json_bounds_the_actual_read_even_if_file_grows(monkeypatch):
    ref=dict(path='/private/growing',bytes=2,sha256='unused');requested=[]
    class Stream:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self,amount):requested.append(amount);return b'x'*amount
    monkeypatch.setattr(r,'identity',lambda *args:ref)
    monkeypatch.setattr(Path,'open',lambda *args,**kwargs:Stream())
    with pytest.raises(ValueError,match='bounded read'):r._json('/private/growing',32)
    assert requested==[33]


@pytest.fixture
def scope(monkeypatch,tmp_path):
    refs={key:dict(path='/'+key,bytes=1,sha256=key) for key in ('resources','inventory','controller')}
    handoff_ref=dict(path='/handoff',bytes=1,sha256='handoff')
    acceptance_ref=dict(path='/acceptance',bytes=1,sha256='acceptance')
    handoff=dict(kind='gefs_closed_metadata_handoff_v1',source=r.HANDOFF_SOURCE,status='PREPARED_NOT_AUTHORIZED',
        total_verified_parents=137,remaining={'remaining_parents':823,'remaining_queries':1642},acceptance=acceptance_ref,
        inherited_costs={'attempts':254,'body':685308,'header':101680,'uncertain_body':0,'uncertain_header':0},
        attempts_after_all_first_pass_queries=1896,discretionary_retry_capacity=0)
    cert=dict(status='ACCEPTED_UNDER_ORIGINAL_PRODUCTION_GRANT',source=r.ACCEPTANCE_SOURCE,
        cumulative_metadata_queries=254,remaining_missing_queries=1642)
    monkeypatch.setattr(r,'CONTROL',Path('/virtual/successor'))
    plan_ref=dict(path='/virtual/successor/plan.json',bytes=1,sha256='plan')
    failed={'kind':'fixture_closed_failure'}
    plan=dict(sources=copy.deepcopy(refs),handoff=handoff_ref,root_plan=r.ROOT_PLAN_REF,prior_failed_qualification=failed)
    monkeypatch.setattr(r,'failed_r01_qualification',lambda:failed)
    monkeypatch.setattr(r,'HANDOFF',Path('/handoff'));monkeypatch.setattr(r,'ACCEPTANCE',Path('/acceptance'))
    monkeypatch.setattr(r,'_source_refs',lambda:refs)
    monkeypatch.setattr(r,'checked',lambda ref:Path(ref['path']))
    monkeypatch.setattr(r,'identity',lambda path,*args:handoff_ref if str(path)=='/handoff' else acceptance_ref)
    monkeypatch.setattr(r,'_historical',lambda _:dict(path='/old_authority',bytes=1,sha256='old'))
    monkeypatch.setattr(r,'_json',lambda path,*args:plan if str(path)==plan_ref['path'] else handoff if str(path)=='/handoff' else cert)
    monkeypatch.setattr(r,'frozen',lambda:old)
    return SimpleNamespace(ref=plan_ref,plan=plan,handoff=handoff,cert=cert)


def test_new_scope_preserves_all_spending_caps_and_child_ceiling(scope):
    value=r.expected_fields(scope.ref)
    assert value['previous_metadata_attempts']==254 and value['remaining_first_pass_queries']==1642
    assert value['cumulative_metadata_attempt_limit']==1896 and value['discretionary_retry_capacity']==0
    assert value['cumulative_metadata_retained_limit']==24*r.MIB
    assert value['maximum_successor_children']==8 and value['lineage_child_ceiling']==12
    assert value['prior_failed_successor_children']==1 and value['total_successor_lineage_ceiling']==9
    assert value['maximum_successor_qualification_children']==1 and value['maximum_successor_production_children']==7
    assert value['metadata_HTTP_authorized_by_resource_authority'] is False
    assert value['previous_metadata_body_bytes']==685308 and value['previous_metadata_header_bytes']==101680
    assert value['cumulative_metadata_body_limit']==128*r.MIB and value['cumulative_metadata_header_limit']==32*r.MIB
    assert value['allocations']['monitor']==4*r.MIB and value['aggregate_ancillary_limit']==232*r.MIB


@pytest.mark.parametrize('mutation',['source','handoff','parent_count','queries','spent','retry','acceptance_source'])
def test_new_scope_refuses_changed_lineage_or_recharged_spending(scope,mutation):
    if mutation=='source':scope.plan['sources']['controller']={'wrong':True}
    elif mutation=='handoff':scope.plan['handoff']={'wrong':True}
    elif mutation=='parent_count':scope.handoff['total_verified_parents']=138
    elif mutation=='queries':scope.handoff['remaining']['remaining_queries']=1641
    elif mutation=='spent':scope.cert['cumulative_metadata_queries']=253
    elif mutation=='retry':scope.handoff['discretionary_retry_capacity']=1
    elif mutation=='acceptance_source':scope.cert['source']={'wrong':True}
    with pytest.raises(ValueError):r.expected_fields(scope.ref)


def test_new_authority_expiry_independent_of_old_expired_clock(scope,monkeypatch):
    expected=r.expected_fields(scope.ref)
    authority=dict(expected,created_utc='2026-12-12T01:00:00+00:00')
    monkeypatch.setattr(r,'expected_fields',lambda _:expected)
    helper=r.Helper(old)
    helper.validate_authority(authority,datetime(2026,12,12,10,tzinfo=timezone.utc))
    with pytest.raises(ValueError,match='expired'):
        helper.validate_authority(authority,datetime.fromisoformat(r.EXPIRES))
    changed=dict(authority,expires_utc='2026-12-13T21:00:00+00:00')
    with pytest.raises(ValueError,match='scope changed'):helper.validate_authority(changed,datetime(2026,12,12,10,tzinfo=timezone.utc))
    for bad in ('2026-12-12T02:00:00+00:00','2026-12-12T15:00:00+00:00','2026-12-12T01:00:00'):
        with pytest.raises(ValueError):helper.validate_authority(dict(authority,created_utc=bad),datetime(2026,12,12,10,tzinfo=timezone.utc))


def test_prepare_cannot_backdate_a_new_publication(scope,monkeypatch):
    monkeypatch.setattr(r,'now',lambda:datetime.fromisoformat(r.OLD_EXPIRES))
    with pytest.raises(ValueError,match='bootstrap must precede'):r.prepare_authority(scope.ref)


def test_bootstrap_uses_original_counted_transaction_and_guard_once(tmp_path,monkeypatch):
    path=tmp_path/'authority.json';value={'new':True};calls=[]
    monkeypatch.setattr(r,'AUTHORITY',path)
    monkeypatch.setattr(r,'prepare_authority',lambda ref:value)
    monkeypatch.setattr(r,'expected_fields',lambda ref:value)
    active=[False]
    @contextmanager
    def lock():
        active[0]=True
        try:yield
        finally:active[0]=False
    def guard(incoming,*,packet):calls.append((active[0],incoming,packet))
    monkeypatch.setattr(r,'frozen',lambda:SimpleNamespace(packet_lock=lock,guard=guard,target=lambda p,packet:p))
    monkeypatch.setattr(r,'make_helper',lambda:SimpleNamespace(validate_authority=lambda data,at:None))
    result=r.admit({'plan':'bound'})
    assert result==r.identity(path) and calls==[(True,len(r.canonical(value)),'monitor')]
    assert json.loads(path.read_text())==value and active[0] is False
    with pytest.raises(ValueError,match='Fresh successor'):r.admit({'plan':'bound'})


@pytest.mark.parametrize('failure',['clock','source','plan'])
def test_bootstrap_refuses_changes_or_expiry_during_original_guard(tmp_path,monkeypatch,failure):
    path=tmp_path/'authority.json';value={'source':'original'};changed=[False]
    monkeypatch.setattr(r,'AUTHORITY',path);monkeypatch.setattr(r,'prepare_authority',lambda ref:value)
    def expected(ref):
        if failure=='plan' and changed[0]:raise ValueError('bound plan changed')
        return {'source':'changed'} if failure=='source' and changed[0] else value
    monkeypatch.setattr(r,'expected_fields',expected)
    monkeypatch.setattr(r,'now',lambda:datetime.fromisoformat(r.OLD_EXPIRES) if failure=='clock' and changed[0]
        else datetime.fromisoformat(r.OLD_EXPIRES)-timedelta(minutes=1))
    @contextmanager
    def lock():yield
    monkeypatch.setattr(r,'frozen',lambda:SimpleNamespace(packet_lock=lock,target=lambda p,packet:p,
        guard=lambda *args,**kwargs:changed.__setitem__(0,True)))
    with pytest.raises(ValueError):r.admit({'plan':'bound'})
    assert not path.exists()


@pytest.fixture
def first_plan(tmp_path,monkeypatch):
    control=tmp_path/'successor';monkeypatch.setattr(r,'CONTROL',control)
    monkeypatch.setattr(r,'AUTHORITY',control/'resource.authorization.json')
    source={'path':'/source','bytes':1,'sha256':'fixed'}
    plan=dict(kind='gefs_certificate_aware_successor_plan_v1',source=source,sources={'controller':source},
        runtime=str(control),review_utc=r.REVIEW,expires_utc=r.EXPIRES,
        maximum_production_children=7,maximum_qualification_children=1,maximum_total_children=8,
        caps=dict(attempts=1896,body=128*r.MIB,header=32*r.MIB,retained=24*r.MIB,monitor=4*r.MIB),
        retries_authorized=False,qualification_grants_production=False)
    active=[False];calls=[];changed=[False]
    @contextmanager
    def lock():
        active[0]=True
        try:yield
        finally:active[0]=False
    def guard(incoming,*,packet):calls.append((incoming,packet,active[0]));changed[0]=True
    monkeypatch.setattr(r,'frozen',lambda:SimpleNamespace(packet_lock=lock,target=lambda p,packet:p,guard=guard))
    monkeypatch.setattr(r,'_scope_fields',lambda value,ref:dict(source=value['source'],plan=ref,static='bound'))
    monkeypatch.setattr(r,'now',lambda:datetime.fromisoformat(r.OLD_EXPIRES)-timedelta(minutes=1))
    return SimpleNamespace(plan=plan,control=control,calls=calls,changed=changed,active=active)


def test_first_plan_bootstrap_is_counted_exact_and_exclusive(first_plan):
    value=r.bootstrap_plan(first_plan.plan);path=first_plan.control/'plan.json'
    assert value==r.identity(path)
    assert first_plan.calls==[(len(r.canonical(first_plan.plan)),'monitor',True)]
    assert json.loads(path.read_text())==first_plan.plan and not first_plan.active[0]
    with pytest.raises(ValueError,match='Fresh successor plan'):r.bootstrap_plan(first_plan.plan)


@pytest.mark.parametrize('failure',['clock','source','root_plan','content'])
def test_first_plan_refuses_postguard_clock_source_rootplan_and_content_changes(first_plan,monkeypatch,failure):
    if failure=='clock':
        monkeypatch.setattr(r,'now',lambda:datetime.fromisoformat(r.OLD_EXPIRES)
            if first_plan.changed[0] else datetime.fromisoformat(r.OLD_EXPIRES)-timedelta(minutes=1))
    elif failure in ('source','root_plan'):
        monkeypatch.setattr(r,'_scope_fields',lambda value,ref:{failure:'changed' if first_plan.changed[0] else 'original'})
    else:
        original=r._scope_fields
        def binding(value,ref):
            if first_plan.changed[0]:value['extra']='changed'
            return original(value,ref)
        # Mutate before the postguard canonical check through the protocol's
        # source mapping access, with the original counted raw bytes unchanged.
        class Changes(dict):
            def __getitem__(self,key):
                if first_plan.changed[0]:first_plan.plan['extra']='changed'
                return super().__getitem__(key)
        first_plan.plan['sources']=Changes(first_plan.plan['sources'])
    with pytest.raises(ValueError):r.bootstrap_plan(first_plan.plan)
    assert not (first_plan.control/'plan.json').exists() and not first_plan.active[0]


@pytest.mark.parametrize('key,value',[('maximum_total_children',9),('expires_utc','2027-01-01T00:00:00+00:00'),
    ('retries_authorized',True),('qualification_grants_production',True)])
def test_first_plan_rejects_wrong_prospective_contract_before_counted_guard(first_plan,key,value):
    first_plan.plan[key]=value
    with pytest.raises(ValueError):r.bootstrap_plan(first_plan.plan)
    assert first_plan.calls==[] and not (first_plan.control/'plan.json').exists()


def test_compact_save_confined_and_fsync_inside_guarded_transaction(private_helper,tmp_path,monkeypatch):
    h=private_helper;control=h.ROOT/'monitor/successor';control.mkdir()
    monkeypatch.setattr(r,'CONTROL',control);events=[]
    monkeypatch.setattr(h,'guard',lambda incoming,packet:events.append(('guard',h._TRANSACTION is not None,incoming,packet)))
    actual=os.fsync
    monkeypatch.setattr(r.os,'fsync',lambda fd:(events.append(('fsync',h._TRANSACTION is not None)),actual(fd))[1])
    h.save(control/'phase.json',{'status':'fixture'})
    assert events[0][0]=='guard' and events[0][1] is True and events[-1]==('fsync',True)
    assert h._TRANSACTION is None and old._TRANSACTION is None
    with pytest.raises(ValueError,match='confined'):h.save(tmp_path/'elsewhere',{})


@pytest.mark.parametrize('failure',['clock','authority'])
def test_save_revalidates_after_slow_guard_before_any_publication(private_helper,monkeypatch,failure):
    h=private_helper;control=h.ROOT/'monitor/successor';control.mkdir();target=control/'never.json'
    monkeypatch.setattr(r,'CONTROL',control)
    clock=[datetime(2026,12,12,19,tzinfo=timezone.utc)]
    monkeypatch.setattr(r,'now',lambda:clock[0])
    def validate(value,at):
        if failure=='clock':r.need(at<datetime.fromisoformat(r.EXPIRES),'expired before publication')
        else:r.need(value=={},'authority changed before publication')
    monkeypatch.setattr(h,'validate_authority',validate)
    def slow_guard(incoming,packet):
        if failure=='clock':clock[0]=datetime.fromisoformat(r.EXPIRES)
        else:h.AUTHORITY.write_text('{"changed":true}')
    monkeypatch.setattr(h,'guard',slow_guard)
    with pytest.raises(ValueError,match='before publication'):h.save(target,{'safe':False})
    assert not target.exists() and h._TRANSACTION is None and old._TRANSACTION is None


@pytest.fixture
def failed_history(tmp_path,monkeypatch):
    control=tmp_path/'retired_r01';control.mkdir();sources=[]
    for number in range(4):
        path=tmp_path/('source%d.py'%number);path.write_text('frozen source %d'%number);sources.append(r.identity(path))
    doc=tmp_path/'root_plan.md';doc.write_text('frozen root plan')
    monkeypatch.setattr(r,'R01_ROOT_PLAN_REF',r.identity(doc));monkeypatch.setattr(r,'R01_CONTROL',control)
    monkeypatch.setattr(r,'R01_SOURCES',tuple(sources));monkeypatch.setattr(r,'R01_PROCESSES',((5,50),(6,60),(7,70)))
    monkeypatch.setattr(r,'_closed_pid',lambda pid,ticks:True);monkeypatch.setattr(r,'BASE',tmp_path/'base')
    raw=b'line 548, in __init__\n';ending=b"AttributeError: 'Helper' object has no attribute 'usage'\n"
    raw+=b'x'*(1480-len(raw)-len(ending))+ending
    diagnostic=dict(child={'pid':7,'start_ticks':70},exit_code=1,stderr_base64=base64.b64encode(raw).decode(),
        stderr_truncated=False,stderr_observed_bytes=1480,stderr_retained_bytes=1480,
        stderr_retained_sha256=hashlib.sha256(raw).hexdigest())
    data={name:{} for name,_,_ in r.R01_CONTROL_ROWS}
    data['plan.json']=dict(source=sources[0],sources={'resources':sources[1],'inventory':sources[2]})
    data['qualification.authority.json']=dict(mode='qualification',qualification=None)
    data['qualification.child.launch.json']=dict(pid=7,start_ticks=70)
    data['qualification.child.exit.json']=dict(child=data['qualification.child.launch.json'],exit_code=1,
        stop_reason=None,qualification_only=True)
    data['qualification.child.diagnostic.json']=diagnostic
    data['qualification.outer.launch.json']=dict(pid=6,start_ticks=60)
    data['qualification.outer.exit.json']=dict(status='HOLD_PARENT_FAILURE',exit_code=2,parent=data['qualification.outer.launch.json'])
    data['qualification.outer.intent.json']=dict(process={'pid':5,'start_ticks':50})
    data['qualification.parent.started.json']=dict(process={'pid':6,'start_ticks':60})
    for name,value in data.items():
        (control/name).write_bytes(b'' if name.endswith('.bin') else r.canonical(value))
    data['qualification.parent.receipt.json']={'detail':dict(status='HOLD_INDEPENDENT_REVIEW',completed_batch_numbers=[],
        child_failure_diagnostic={'diagnostic':r.identity(control/'qualification.child.diagnostic.json')})}
    (control/'qualification.parent.receipt.json').write_bytes(r.canonical(data['qualification.parent.receipt.json']))
    def pin():
        rows=[]
        for name in sorted(data):
            ref=r.identity(control/name);rows.append((name,ref['bytes'],ref['sha256']))
        monkeypatch.setattr(r,'R01_CONTROL_ROWS',tuple(rows))
    pin()
    return SimpleNamespace(control=control,data=data,pin=pin,sources=sources)


def test_failed_history_is_deterministic_after_new_r02_ledger(failed_history):
    before=r.failed_r01_qualification()
    meta=r.BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
    newer=meta/'run=successor_metadata_r02_batch01';newer.mkdir(parents=True);(newer/'requests.jsonl').write_text('new separately authorized ledger')
    after=r.failed_r01_qualification()
    assert before==after and after['HTTP_requests']==0 and after['fixture_started'] is False
    assert len(after['controls'])==13 and len(after['closed_processes'])==3
    assert after['original_stderr_complete'] is True and after['failed_qualification_children']==1


@pytest.mark.parametrize('mutation',['control','source','extra','live','old_output','stderr','exit','parent'])
def test_failed_history_refuses_rewrites_relaunch_and_changed_failure(failed_history,monkeypatch,mutation):
    f=failed_history
    if mutation=='control':(f.control/'plan.json').write_text('{}')
    elif mutation=='source':Path(f.sources[0]['path']).write_text('changed')
    elif mutation=='extra':(f.control/'qualification.json').write_text('{}')
    elif mutation=='live':monkeypatch.setattr(r,'_closed_pid',lambda pid,ticks:pid!=6)
    elif mutation=='old_output':
        (r.BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata/run=successor_metadata_r01_batch01').mkdir(parents=True)
    else:
        if mutation=='stderr':
            name='qualification.child.diagnostic.json';f.data[name]['stderr_truncated']=True
        elif mutation=='exit':
            name='qualification.child.exit.json';f.data[name]['exit_code']=0
        else:
            name='qualification.parent.receipt.json';f.data[name]['detail']['status']='PASS'
        (f.control/name).write_bytes(r.canonical(f.data[name]));f.pin()
    with pytest.raises(ValueError):r.failed_r01_qualification()
