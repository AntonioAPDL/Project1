import importlib.util
from pathlib import Path
import pytest

P = Path(__file__).resolve().parents[2]/'scripts/shared_release_resources.py'
spec = importlib.util.spec_from_file_location('shared_resources_test', P)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def evidence():
    return dict(status='ALLOW', aggregate_ancillary_limit=96*m.MIB,
        unchanged_candidate_limit=4*1024**3, projected_candidate_upper_bound=3*1024**3,
        free_required=80*1024**3, resources=dict(free_bytes=81*1024**3))


def usage():
    return dict(logical_bytes=0, allocated_bytes=0, packets={k:0 for k in m.ALLOCATIONS})


def test_reserves_all_new_space_and_preserves_prior_projection():
    d=m.decide(evidence(), usage(), 128, packet='geography')
    assert d['aggregate_ancillary_limit'] == 128*m.MIB
    assert d['projected_candidate_upper_bound'] == 3*1024**3+32*m.MIB
    assert d['free_required'] == 80*1024**3+32*m.MIB


@pytest.mark.parametrize('key,value', [('status','HOLD'),('aggregate_ancillary_limit',64*m.MIB),
    ('unchanged_candidate_limit',5*1024**3),('projected_candidate_upper_bound',4*1024**3)])
def test_cannot_waive_inherited_evidence_or_capacity(key,value):
    e=evidence();e[key]=value
    with pytest.raises(ValueError):m.decide(e,usage())


def test_low_free_space_refuses():
    e=evidence();e['resources']['free_bytes']=e['free_required']+31*m.MIB
    with pytest.raises(ValueError,match='free-space'):m.decide(e,usage())


def test_packets_cannot_borrow_or_hide_usage():
    with pytest.raises(ValueError,match='Packet'):m.decide(evidence(),usage(),2*m.MIB+1,packet='geography')
    u=usage();u['logical_bytes']=1
    with pytest.raises(ValueError,match='totals'):m.decide(evidence(),u)


@pytest.mark.parametrize('incoming',[-1,1.2,True])
def test_invalid_input(incoming):
    with pytest.raises(ValueError):m.decide(evidence(),usage(),incoming)


def test_symlink_refused(tmp_path):
    (tmp_path/'link').symlink_to(P)
    with pytest.raises(ValueError,match='Symlink'):m.measure(tmp_path)
