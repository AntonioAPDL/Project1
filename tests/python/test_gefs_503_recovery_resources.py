"""Allocation ancestry, real filesystem charge and fail-closed admission."""
from contextlib import nullcontext
from datetime import datetime, timezone
import copy
import json
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_503_recovery_resources as r


def prior():
    return dict(status='NON_FREE_CONDITIONS_VERIFIED',aggregate_ancillary_limit=168*r.MIB,
        projected_candidate_upper_bound=2949814594,unchanged_candidate_limit=4*1024**3,
        remaining_ancillary_bytes=120*r.MIB,free_bytes=80647467008,
        campaign=dict(logical_bytes=1362264091,file_allocated_bytes=2443685888),
        candidate=dict(logical_bytes=2900000000,file_allocated_bytes=3000000000))


def empty():
    return dict(packets=dict(control=0,indices=0,monitor=0),charged_bytes=0,allocated_bytes=0)


def test_allocation_adds_once_preserving_caps_with_unused_capacity_policy():
    value=r.decide(prior(),empty(),4000)
    assert value['additional_limit']==32*r.MIB and value['aggregate_ancillary_limit']==200*r.MIB
    assert value['projected_candidate_upper_bound']==2983369026
    assert value['free_required']==30*r.GIB+(40*r.GIB-1362264091)+(4*r.GIB-2900000000)+320*r.MIB+152*r.MIB+69632
    assert value['old_logical_and_HTTP_limits_preserved'] is True and value['old_clocks_changed'] is False
    assert value['full_history_acquisition_authorized'] is False


def test_materialized_space_is_not_reserved_twice():
    used=empty();used['packets']['indices']=12*r.MIB;used['charged_bytes']=12*r.MIB;used['allocated_bytes']=12*r.MIB
    assert r.decide(prior(),used)['free_required']==r.decide(prior(),empty())['free_required']-12*r.MIB


def test_sparse_logical_bytes_do_not_release_physical_reservation():
    used=empty();used['packets']['indices']=12*r.MIB;used['charged_bytes']=12*r.MIB
    assert r.decide(prior(),used)['free_required']==r.decide(prior(),empty())['free_required']
    p=prior();p['free_bytes']=r.decide(p,used)['free_required']-1
    with pytest.raises(ValueError,match='unused-capacity'):r.decide(p,used)


@pytest.mark.parametrize('change',['ancestry','candidate','disk','old_packet','incoming','boolean','negative','packet','inconsistent'])
def test_invalid_or_insufficient_admission_stops(change):
    p=prior();u=empty();incoming=0;packet='control'
    if change=='ancestry':p['aggregate_ancillary_limit']=144*r.MIB
    elif change=='candidate':p['projected_candidate_upper_bound']=4*1024**3
    elif change=='disk':p['free_bytes']=30*r.GIB
    elif change=='old_packet':u['packets']['monitor']=5*r.MIB;u['charged_bytes']=5*r.MIB
    elif change=='incoming':incoming=4*r.MIB+1
    elif change=='boolean':incoming=True
    elif change=='negative':incoming=-1
    elif change=='packet':packet='unbounded'
    elif change=='inconsistent':u['charged_bytes']=1
    with pytest.raises(ValueError):r.decide(p,u,incoming,packet)


def test_physical_rounding_is_reserved_before_write():
    u=empty();u['packets']['control']=4*r.MIB-1000;u['charged_bytes']=u['packets']['control']
    with pytest.raises(ValueError,match='Incoming'):r.decide(prior(),u,1)


def test_exact_dynamic_floor_and_high_free_agree_without_changing_caps():
    p=prior();floor=r.decide(p,empty())['free_required']
    p['free_bytes']=floor
    assert r.decide(p,empty())['status']=='ALLOW'
    p['free_bytes']-=1
    with pytest.raises(ValueError,match='unused-capacity'):r.decide(p,empty())
    p['free_bytes']=100*r.GIB
    assert r.decide(p,empty())['unchanged_candidate_limit']==4*r.GIB


def test_rounding_does_not_overcredit_logical_caps_and_sparse_files_get_no_credit():
    p=prior();base=r.decide(p,empty())['free_required']
    p['campaign']['file_allocated_bytes']*=2
    assert r.decide(p,empty())['free_required']==base
    p['campaign']['file_allocated_bytes']=0
    assert r.decide(p,empty())['free_required']==base+p['campaign']['logical_bytes']
    p['candidate']['file_allocated_bytes']=0
    assert r.decide(p,empty())['free_required']==base+p['campaign']['logical_bytes']+p['candidate']['logical_bytes']


@pytest.mark.parametrize('group,cap',[('campaign',40*r.GIB),('candidate',4*r.GIB)])
def test_logical_cap_exhaustion_is_independent_of_available_space(group,cap):
    p=prior();p['free_bytes']=1000*r.GIB;p[group]['logical_bytes']=cap+1
    with pytest.raises(ValueError,match='Logical'):r.decide(p,empty())


def test_unmeasured_campaign_keeps_full40_reservation_and_makes_no_occupancy_claim():
    p=prior();measured=r.decide(p,empty());del p['campaign']
    p.update(campaign_occupancy_measured=False,campaign_credit_bytes=0,
        full_campaign_reservation_preserved=True,unchanged_campaign_limit=40*r.GIB)
    value=r.decide(p,empty())
    assert value['free_required']==measured['free_required']+1362264091
    assert value['dynamic_physical_reservation']['unused_campaign_capacity_bytes']==40*r.GIB
    assert value['campaign_occupancy_measured'] is False and value['campaign_credit_bytes']==0
    assert value['full_campaign_reservation_preserved'] is True


@pytest.mark.parametrize('failure',['credit','reservation','limit'])
def test_unmeasured_campaign_cannot_release_any_part_of40_reservation(failure):
    p=prior();p.update(campaign_occupancy_measured=False,campaign_credit_bytes=0,
        full_campaign_reservation_preserved=True,unchanged_campaign_limit=40*r.GIB)
    if failure=='credit':p['campaign_credit_bytes']=1
    elif failure=='reservation':p['full_campaign_reservation_preserved']=False
    else:p['unchanged_campaign_limit']=39*r.GIB
    with pytest.raises(ValueError):r.decide(p,empty())


def snapshot():
    return dict(errors=[],hard_cap_reasons=['HOLD_FREE_SPACE_RESERVE'],
        glofas=dict(closed_and_stopped_verified=True,reservation_bytes=0),terminal_reservation_bytes=0,
        future_state=dict(closed_and_settled=True,processes_stopped_verified=True),
        growth=dict(candidate_native_growth_bound_known=True,candidate_native_growth_upper_bound_bytes=0),
        limits=dict(ancillary=64*r.MIB,candidate=4*r.GIB,summaries=16*r.MIB),
        resources=dict(ancillary=dict(logical_bytes=63*r.MIB,allocated_bytes=65*r.MIB),
            summaries=dict(logical_bytes=r.MIB)))


def test_only_legacy_free_hold_can_be_superseded_without_fabricated_admission():
    r.validate_snapshot(snapshot())
    value=snapshot();value['hard_cap_reasons']=[];r.validate_snapshot(value)


@pytest.mark.parametrize('failure',['error','unknown','closed','stopped','growth_known','growth_none','growth_bool','ancillary','summary','cap','glofas','glofas_reservation','terminal'])
def test_every_non_free_snapshot_failure_still_stops(failure):
    value=snapshot()
    if failure=='error':value['errors']=['unknown']
    elif failure=='unknown':value['hard_cap_reasons'].append('HOLD_UNKNOWN')
    elif failure=='closed':value['future_state']['closed_and_settled']=False
    elif failure=='stopped':value['future_state']['processes_stopped_verified']=1
    elif failure=='growth_known':value['growth']['candidate_native_growth_bound_known']=False
    elif failure=='growth_none':value['growth']['candidate_native_growth_upper_bound_bytes']=None
    elif failure=='growth_bool':value['growth']['candidate_native_growth_upper_bound_bytes']=False
    elif failure=='ancillary':value['resources']['ancillary']['logical_bytes']=64*r.MIB+1
    elif failure=='summary':value['resources']['summaries']['logical_bytes']=16*r.MIB+1
    elif failure=='cap':value['limits']['candidate']=8*r.GIB
    elif failure=='glofas':value['glofas']['closed_and_stopped_verified']=False
    elif failure=='glofas_reservation':value['glofas']['reservation_bytes']=1
    elif failure=='terminal':value['terminal_reservation_bytes']=1
    with pytest.raises(ValueError):r.validate_snapshot(value)


def test_ancestor_source_scope_plan_and_expiry_are_validated_before_measurement(tmp_path,monkeypatch):
    from types import SimpleNamespace
    source=tmp_path/'helper.py';source.write_text('frozen')
    plan=tmp_path/'plan.md';plan.write_text('reviewed')
    root=tmp_path/'allocation';root.mkdir()
    module=SimpleNamespace(ROOT=root,__file__=str(source),ALLOCATIONS=dict(control=r.MIB))
    expected=dict(kind='physical_input_supplemental_allocation_v1',root_review_approved=True,
        runtime=str(root),source=r.identity(source),plan=r.identity(plan),allocations=module.ALLOCATIONS,
        total_retained_bytes=r.MIB,expires_utc=r.EXPIRES,full_history_acquisition_authorized=False,
        fitting_authorized=False,aggregate_ancillary_limit=96*r.MIB,old_four_root_limit=64*r.MIB,
        source_adoption_authorized=False,old_requests_or_clocks_reset=False)
    class Clock(datetime):
        @classmethod
        def now(cls,tz=None):return cls(2026,12,11,8,tzinfo=timezone.utc)
    monkeypatch.setattr(r,'datetime',Clock)
    a=tmp_path/'auth.json';a.write_text(json.dumps(expected))
    assert r.validate_ancestor(module,a,'physical')['total']==r.MIB
    for key,new in [('root_review_approved',1),('fitting_authorized',True),('aggregate_ancillary_limit',128*r.MIB),('expires_utc','2026-12-12T20:00:00+00:00')]:
        changed=dict(expected);changed[key]=new;a.write_text(json.dumps(changed))
        with pytest.raises(ValueError):r.validate_ancestor(module,a,'physical')
    a.write_text(json.dumps(expected));source.write_text('modified')
    with pytest.raises(ValueError):r.validate_ancestor(module,a,'physical')
    source.write_text('frozen');plan.write_text('modified')
    with pytest.raises(ValueError):r.validate_ancestor(module,a,'physical')


def test_combined_usage_deduplicates_nested_roots_and_supports_individual_files(tmp_path):
    child=tmp_path/'child';child.mkdir();p=child/'tiny';p.write_text('small')
    assert r.combined_usage([tmp_path,child,p])['logical_bytes']==5
    assert r.measure(p)['logical_bytes']==5


@pytest.fixture
def fixture(tmp_path,monkeypatch):
    root=tmp_path/'new';frozen=tmp_path/'old_helper.py';old=tmp_path/'old_authority.json';plan=tmp_path/'plan.md'
    frozen.write_text('old source\n');old.write_text('{}');plan.write_text('Reviewed recovery\n')
    monkeypatch.setattr(r,'ROOT',root);monkeypatch.setattr(r,'AUTHORITY',root/'resource.authorization.json')
    monkeypatch.setattr(r,'FROZEN',frozen);monkeypatch.setattr(r,'OLD_AUTH',old)
    monkeypatch.setattr(r,'META_AUTH',old)
    monkeypatch.setattr(r,'CAMPAIGN_CONFIG',old)
    lock=tmp_path/'packet.lock';lock.write_bytes(b'')
    monkeypatch.setattr(r,'LOCK_PATH',lock)
    class Clock(datetime):
        @classmethod
        def now(cls,tz=None):return cls(2026,12,11,7,tzinfo=timezone.utc)
    monkeypatch.setattr(r,'datetime',Clock)
    class Parent:
        def packet_lock(self):return nullcontext()
    monkeypatch.setattr(r,'inherited_module',lambda:Parent())
    monkeypatch.setattr(r,'inherited_evidence',prior)
    return root,plan


def test_bootstrap_requires_fresh_admission_and_preserves_old_authority(fixture):
    root,plan=fixture;old=r.OLD_AUTH.read_bytes()
    ref=r.admit(plan)
    assert ref==r.identity(r.AUTHORITY) and r.OLD_AUTH.read_bytes()==old
    assert r.guard()['status']=='ALLOW'
    with pytest.raises(ValueError,match='Fresh'):r.admit(plan)


@pytest.mark.parametrize('change',['expiry','scope','source','plan','allowance'])
def test_authority_is_source_plan_scope_and_time_bound(fixture,change):
    root,plan=fixture;a=r.make_authority(plan)
    now=datetime(2026,12,11,7,tzinfo=timezone.utc)
    if change=='expiry':now=datetime(2026,12,11,20,tzinfo=timezone.utc)
    elif change=='scope':a['fitting_authorized']=True
    elif change=='source':a['source']['sha256']='0'*64
    elif change=='plan':plan.write_text('changed')
    elif change=='allowance':a['allocations']=dict(r.ALLOCATIONS,monitor=8*r.MIB)
    with pytest.raises(ValueError):r.validate_authority(a,now)


def test_measure_charges_logical_and_allocated_space_without_aliasing(fixture):
    root,_=fixture;(root/'indices').mkdir(parents=True);(root/'monitor').mkdir()
    sparse=root/'indices'/'sparse';sparse.touch()
    with sparse.open('r+b') as f:f.truncate(2*r.MIB)
    (root/'tiny').write_text('x')
    value=r.usage()
    assert value['packets']['indices']==2*r.MIB
    assert value['packets']['control']>=4096
    assert value['charged_bytes']==sum(value['packets'].values())
    (root/'link').symlink_to(sparse)
    with pytest.raises(ValueError,match='symlink'):r.measure(root)


def test_hardlinked_and_outside_packet_outputs_are_refused(fixture):
    root,_=fixture;root.mkdir();a=root/'a';a.write_text('safe')
    os.link(a,root/'b')
    with pytest.raises(ValueError,match='Aliased'):r.measure(root)
    with pytest.raises(ValueError):r.target(root/'indices'/'result.json','control')
    with pytest.raises(ValueError):r.target(root.parent/'outside.json','control')


def test_fresh_and_atomic_outputs_use_guard_and_never_overwrite_immutable_evidence(fixture,monkeypatch):
    root,plan=fixture;r.admit(plan)
    path=root/'control'/'receipt.json'
    ref=r.save(path,{'status':'HOLD'})
    assert ref==r.identity(path)
    with pytest.raises(FileExistsError):r.save(path,{'status':'PASS'})
    assert json.loads(path.read_bytes())['status']=='HOLD'
    mutable=root/'monitor'/'status.json'
    r.save(mutable,{'state':'START'},packet='monitor',immutable=False)
    r.save(mutable,{'state':'WAIT'},packet='monitor',immutable=False)
    assert json.loads(mutable.read_bytes())['state']=='WAIT'
    assert not list(mutable.parent.glob('.*status*'))


def test_expired_cleanup_records_failure_without_renewing_authority(fixture,monkeypatch):
    root,plan=fixture;r.admit(plan)
    (root/'control').mkdir()
    class Expired(datetime):
        @classmethod
        def now(cls,tz=None):return cls(2026,12,11,20,1,tzinfo=timezone.utc)
    monkeypatch.setattr(r,'datetime',Expired)
    with pytest.raises(ValueError,match='expired'):r.guard()
    path=root/'control'/'failure.json'
    r.cleanup_save(path,{'reason':'deadline'})
    report=json.loads(path.read_bytes())
    assert report['status']=='HOLD' and report['new_work_authorized'] is False
    assert report['scientific_HTTP_requests']==report['model_fits_started']==0
    with pytest.raises(FileExistsError):r.cleanup_save(path,{'reason':'repeat'})
    with pytest.raises(ValueError):r.cleanup_save(root/'control'/'large.json',{'log':'x'*32768})


@pytest.fixture
def metadata_fixture(fixture,monkeypatch):
    from types import SimpleNamespace
    root,plan=fixture;parent=root.parent
    extra=parent/'extra';extra.mkdir()
    native=parent/'native';native.mkdir()
    legacy=parent/'legacy';legacy.mkdir()
    summary=parent/'summary';summary.mkdir()
    runtime=parent/'runtime';runtime.mkdir()
    meta=parent/'metadata';meta.mkdir()
    reconciliation=parent/'reconciliation';reconciliation.mkdir()
    monkeypatch.setattr(r,'OLD_META',meta);monkeypatch.setattr(r,'RECONCILIATION',reconciliation)
    r.META_AUTH.write_text(json.dumps(dict(additional_preparation_roots=[str(extra)])))
    monkeypatch.setattr(r,'METADATA_EXECUTION_QUALIFIED',True)
    r.admit(plan)
    monkeypatch.setattr(r.shutil,'disk_usage',lambda _:SimpleNamespace(free=1000*r.GIB))
    roots=sorted([str(extra),str(root),str(reconciliation)])
    profile=dict(runtime=str(runtime),output_root=str(meta/'run=503_recovery_pilot_r01'),
        additional_retention_roots=roots,additional_ancillary_roots=roots,
        additional_summary_roots=[],maximum_output_bytes=24*r.MIB)
    manifest=dict(runtime=str(runtime),retention_roots=[str(native)])
    consumer=dict(ancillary_roots=[str(legacy)],summary_roots=[str(summary)])
    return profile,manifest,consumer,legacy,root


def test_metadata_separate_recovery_allocation_does_not_consume_legacy64(metadata_fixture):
    profile,manifest,consumer,legacy,root=metadata_fixture
    with (legacy/'history').open('wb') as f:f.truncate(63*r.MIB)
    (root/'indices').mkdir()
    with (root/'indices'/'plans').open('wb') as f:f.truncate(13*r.MIB)
    report=r.metadata_guard(profile,manifest,consumer,incoming=4096)
    assert report['status']=='ALLOW' and report['legacy_ancillary_limit']==64*r.MIB
    assert report['separate_recovery_limit']==32*r.MIB
    assert report['ancillary']['logical_bytes']==63*r.MIB
    assert report['candidate']['logical_bytes']>=13*r.MIB


@pytest.mark.parametrize('failure',['legacy64','own32','arbitrary_exclusion','ancestor','unknown_output','metadata_output','candidate','summaries','log'])
def test_metadata_non_free_limits_remain_binding(metadata_fixture,failure):
    profile,manifest,consumer,legacy,root=metadata_fixture
    if failure=='legacy64':
        with (legacy/'overflow').open('wb') as f:f.truncate(64*r.MIB+1)
    elif failure=='own32':
        (root/'indices').mkdir()
        with (root/'indices'/'overflow').open('wb') as f:f.truncate(33*r.MIB)
    elif failure=='arbitrary_exclusion':profile['additional_ancillary_roots']=[]
    elif failure=='ancestor':consumer['ancillary_roots']=[str(root.parent)]
    elif failure=='unknown_output':profile['output_root']=str(root/'unapproved')
    elif failure=='metadata_output':
        p=Path(profile['output_root']);p.mkdir()
        with (p/'overflow').open('wb') as f:f.truncate(24*r.MIB+1)
    elif failure=='candidate':
        with (Path(manifest['retention_roots'][0])/'overflow').open('wb') as f:f.truncate(4*r.GIB+1)
    elif failure=='summaries':
        with (Path(consumer['summary_roots'][0])/'overflow').open('wb') as f:f.truncate(16*r.MIB+1)
    elif failure=='log':
        p=Path(profile['runtime'])/'origin=fixture';p.mkdir()
        with (p/'converter.log').open('wb') as f:f.truncate(65537)
    with pytest.raises(ValueError):r.metadata_guard(profile,manifest,consumer)


def test_metadata_timing_gate_refuses_before_any_resource_or_transport_work(monkeypatch):
    monkeypatch.setattr(r,'METADATA_EXECUTION_QUALIFIED',False)
    monkeypatch.setattr(r,'guard',lambda *a,**k:pytest.fail('No resource or HTTP work may precede timing gate'))
    with pytest.raises(ValueError,match='HOLD_METADATA_TIMING_QUALIFICATION'):
        r.metadata_guard({}, {}, {})


def test_inherited_evidence_is_reused_only_inside_one_owned_transaction(fixture,monkeypatch):
    root,plan=fixture;r.admit(plan);calls=[]
    def evidence():calls.append(1);return prior()
    monkeypatch.setattr(r,'inherited_evidence',evidence)
    with r.packet_lock():
        assert r.guard()['status']=='ALLOW';assert r.guard()['status']=='ALLOW'
        assert len(calls)==1
    assert r._TRANSACTION is None
    with r.packet_lock():r.guard()
    assert len(calls)==2
    r.guard();r.guard()
    assert len(calls)==4


def test_standalone_guard_owns_measurement_lock_and_nested_save_reuses_it(fixture,monkeypatch):
    root,plan=fixture;r.admit(plan);calls=[]
    def evidence():
        assert r._TRANSACTION is not None
        calls.append(1);return prior()
    monkeypatch.setattr(r,'inherited_evidence',evidence)
    assert r.guard()['status']=='ALLOW' and r._TRANSACTION is None
    with r.packet_lock():
        r.guard()
        r.save(root/'control'/'transaction.json',{'status':'HOLD'})
    assert len(calls)==2 and r._TRANSACTION is None


def test_standalone_guard_revalidates_plan_after_lock_contention(fixture,monkeypatch):
    from contextlib import contextmanager
    root,plan=fixture;r.admit(plan);original=r.packet_lock
    @contextmanager
    def delayed_acquisition():
        with original():
            plan.write_text('changed while waiting')
            yield
    monkeypatch.setattr(r,'packet_lock',delayed_acquisition)
    with pytest.raises(ValueError,match='Bound plan changed'):r.guard()
    assert r._TRANSACTION is None


def test_transaction_cache_clears_on_exception_and_refuses_nested_owner(fixture,monkeypatch):
    root,plan=fixture;r.admit(plan);calls=[]
    monkeypatch.setattr(r,'inherited_evidence',lambda:(calls.append(1),prior())[1])
    with pytest.raises(RuntimeError):
        with r.packet_lock():
            r.guard()
            with pytest.raises(ValueError,match='not reentrant'):
                with r.packet_lock():pass
            raise RuntimeError('caller failed')
    assert r._TRANSACTION is None
    with r.packet_lock():r.guard()
    assert len(calls)==2


def test_cached_evidence_never_caches_disk_capacity_or_new_packet_usage(fixture,monkeypatch):
    from types import SimpleNamespace
    root,plan=fixture;r.admit(plan)
    free=[1000*r.GIB]
    monkeypatch.setattr(r.shutil,'disk_usage',lambda _:SimpleNamespace(free=free[0]))
    with r.packet_lock():
        first=r.guard();free[0]=first['free_required']-1
        with pytest.raises(ValueError,match='unused-capacity'):r.guard()
        free[0]=1000*r.GIB
        (root/'indices').mkdir()
        with (root/'indices'/'over-cap').open('wb') as f:f.truncate(25*r.MIB)
        with pytest.raises(ValueError,match='Existing packet'):r.guard()


def test_cached_proof_revalidates_bound_source_plan_and_expiry(fixture,monkeypatch):
    root,plan=fixture;r.admit(plan)
    ref=r.identity(r.FROZEN)
    monkeypatch.setattr(r,'inherited_evidence',lambda:dict(prior(),immutable_bindings=[ref]))
    with r.packet_lock():
        r.guard();r.FROZEN.write_text('changed source')
        with pytest.raises(ValueError):r.guard()
        r.FROZEN.write_text('old source\n');plan.write_text('changed plan')
        with pytest.raises(ValueError):r.guard()
        plan.write_text('Reviewed recovery\n')
        class Expired(datetime):
            @classmethod
            def now(cls,tz=None):return cls(2026,12,11,20,tzinfo=timezone.utc)
        monkeypatch.setattr(r,'datetime',Expired)
        with pytest.raises(ValueError,match='expired'):r.guard()


def test_shared_lock_waits_for_contention_and_has_fixed_timeout(fixture,monkeypatch):
    calls=[];clock=[0.0]
    def flock(_file,operation):
        calls.append(operation)
        if operation!=r.fcntl.LOCK_UN and len(calls)<=2:raise BlockingIOError()
    monkeypatch.setattr(r.fcntl,'flock',flock)
    monkeypatch.setattr(r.time,'monotonic',lambda:clock[0])
    monkeypatch.setattr(r.time,'sleep',lambda seconds:clock.__setitem__(0,clock[0]+seconds))
    with r.packet_lock():assert r._TRANSACTION is not None
    assert len(calls)==4 and clock[0]>0 and r._TRANSACTION is None
    def locked(*_args):raise BlockingIOError()
    monkeypatch.setattr(r.fcntl,'flock',locked)
    monkeypatch.setattr(r.time,'sleep',lambda _seconds:clock.__setitem__(0,clock[0]+60))
    with pytest.raises(ValueError,match='120-second'):
        with r.packet_lock():pytest.fail('An occupied lock cannot be acquired')
    assert r._TRANSACTION is None
