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
    return dict(status='ALLOW',aggregate_ancillary_limit=168*r.MIB,
        projected_candidate_upper_bound=2949814594,unchanged_candidate_limit=4*1024**3,
        free_required=79883777612,free_bytes=80647467008)


def empty():
    return dict(packets=dict(control=0,indices=0,monitor=0),charged_bytes=0,allocated_bytes=0)


def test_allocation_adds_once_and_preserves_old_thresholds():
    value=r.decide(prior(),empty(),4000)
    assert value['additional_limit']==32*r.MIB and value['aggregate_ancillary_limit']==200*r.MIB
    assert value['projected_candidate_upper_bound']==2983369026
    assert value['free_required']==79917332044
    assert value['old_reservations_preserved'] is True and value['old_limits_or_clocks_changed'] is False
    assert value['full_history_acquisition_authorized'] is False


def test_materialized_space_is_not_reserved_twice():
    used=empty();used['packets']['indices']=12*r.MIB;used['charged_bytes']=12*r.MIB;used['allocated_bytes']=12*r.MIB
    assert r.decide(prior(),used)['free_required']==prior()['free_required']+20*r.MIB


def test_sparse_logical_bytes_do_not_release_physical_reservation():
    used=empty();used['packets']['indices']=12*r.MIB;used['charged_bytes']=12*r.MIB
    assert r.decide(prior(),used)['free_required']==prior()['free_required']+32*r.MIB
    p=prior();p['free_bytes']=p['free_required']+31*r.MIB
    with pytest.raises(ValueError,match='Joint storage'):r.decide(p,used)


@pytest.mark.parametrize('change',['ancestry','candidate','disk','old_packet','incoming','boolean','negative','packet','inconsistent'])
def test_invalid_or_insufficient_admission_stops(change):
    p=prior();u=empty();incoming=0;packet='control'
    if change=='ancestry':p['aggregate_ancillary_limit']=144*r.MIB
    elif change=='candidate':p['projected_candidate_upper_bound']=4*1024**3
    elif change=='disk':p['free_bytes']=p['free_required']+31*r.MIB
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


@pytest.fixture
def fixture(tmp_path,monkeypatch):
    root=tmp_path/'new';frozen=tmp_path/'old_helper.py';old=tmp_path/'old_authority.json';plan=tmp_path/'plan.md'
    frozen.write_text('old source\n');old.write_text('{}');plan.write_text('Reviewed recovery\n')
    monkeypatch.setattr(r,'ROOT',root);monkeypatch.setattr(r,'AUTHORITY',root/'resource.authorization.json')
    monkeypatch.setattr(r,'FROZEN',frozen);monkeypatch.setattr(r,'OLD_AUTH',old)
    class Clock(datetime):
        @classmethod
        def now(cls,tz=None):return cls(2026,12,11,7,tzinfo=timezone.utc)
    monkeypatch.setattr(r,'datetime',Clock)
    class Parent:
        def guard(self,*args,**kwargs):return prior()
        def packet_lock(self):return nullcontext()
    monkeypatch.setattr(r,'inherited_module',lambda:Parent())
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
