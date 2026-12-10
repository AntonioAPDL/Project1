import importlib.util
from pathlib import Path
import pytest

P=Path(__file__).resolve().parents[2]/'scripts/physical_input_resources.py'
spec=importlib.util.spec_from_file_location('physical_resources_test',P)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def evidence():
    return dict(errors=[],hard_cap_reasons=[],
        future_state=dict(closed_and_settled=True,processes_stopped_verified=True),
        growth=dict(candidate_native_growth_bound_known=True,candidate_native_growth_upper_bound_bytes=0),
        limits=dict(ancillary=64*m.MIB,candidate=4*1024**3,summaries=16*m.MIB,free=80*1024**3),
        resources=dict(ancillary=dict(logical_bytes=61*m.MIB),candidate=dict(logical_bytes=3*1024**3),
            summaries=dict(logical_bytes=m.MIB),free_bytes=81*1024**3))


def usage():return dict(logical_bytes=0,allocated_bytes=0,packets={k:0 for k in m.ALLOCATIONS})


def test_reserves_both_envelopes_without_releasing_old_space():
    d=m.decide(evidence(),usage(),128,packet='atlas')
    assert d['aggregate_ancillary_limit']==96*m.MIB
    assert d['old_remaining_reserved']==3*m.MIB
    assert d['new_remaining_reserved']==32*m.MIB
    assert d['projected_candidate_upper_bound']==3*1024**3+35*m.MIB


@pytest.mark.parametrize('path,value',[
    (('future_state','closed_and_settled'),False),
    (('future_state','processes_stopped_verified'),False),
    (('growth','candidate_native_growth_bound_known'),False),
    (('growth','candidate_native_growth_upper_bound_bytes'),1),
    (('limits','ancillary'),96*m.MIB)])
def test_cannot_waive_original_evidence_or_limits(path,value):
    e=evidence();e[path[0]][path[1]]=value
    with pytest.raises(ValueError):m.decide(e,usage())


def test_aggregate_candidate_projection_accounts_for_old_future_growth():
    e=evidence();e['resources']['candidate']['logical_bytes']=4*1024**3-34*m.MIB
    with pytest.raises(ValueError,match='candidate'):m.decide(e,usage())


def test_free_space_reserves_entire_unspent_new_envelope():
    e=evidence();e['resources']['free_bytes']=80*1024**3+34*m.MIB
    with pytest.raises(ValueError,match='free-space'):m.decide(e,usage())


def test_packet_cannot_borrow_another_packets_unused_allocation():
    with pytest.raises(ValueError,match='Packet'):m.decide(evidence(),usage(),m.ALLOCATIONS['atlas']+1,packet='atlas')


@pytest.mark.parametrize('incoming',[-1,1.1,True])
def test_invalid_incoming(incoming):
    with pytest.raises(ValueError):m.decide(evidence(),usage(),incoming)


def test_symlink_is_not_hidden_storage(tmp_path):
    (tmp_path/'link').symlink_to(P)
    with pytest.raises(ValueError,match='Symlink'):m.measure(tmp_path)


def test_allocations_exhaust_exact_supplement():
    assert sum(m.ALLOCATIONS.values())==32*m.MIB
