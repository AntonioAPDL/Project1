"""Pure joint-reservation tests; no live filesystem scan or owner claim."""
from copy import deepcopy
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_partial_resources as q

MIB=1024**2
GIB=1024**3


def usage(logical=0,allocated=None,files=0,dirs=0,file_allocated=None):
    allocated=logical if allocated is None else allocated
    return dict(logical_bytes=logical,allocated_bytes=allocated,
        file_allocated_bytes=allocated if file_allocated is None else file_allocated,
        files=files,entries=files+dirs)


def values():
    return dict(free_bytes=100*GIB,candidate=usage(GIB,GIB,1000,100),
        baseline_metadata=usage(2*MIB,2*MIB,100,10), metadata=usage(3*MIB,3*MIB,110,12),
        new_control=usage(1000,4096,1,0),metadata_file_growth_cap=800,
        metadata_directory_growth_cap=12,control_cap_bytes=4*MIB,pending_write_cap_bytes=MIB)


def test_all_large_obligations_preserved_with_nested_growth_deduplicated():
    result=q.union_decision(**values())
    padding=800*4096+12*65536
    expected=30*GIB+40*GIB+3*GIB+320*MIB+padding+4*MIB
    assert result['status']=='ALLOW' and result['free_required']==expected
    # Ancillary growth already inside the candidate union is not charged twice;
    # the full untouched/campaign reserves remain as independent obligations.
    assert result['free_required']>70*GIB


def test_distinct_pending_writes_sum_then_round_physical_exposure():
    result=q.union_decision(**values(),incoming=4097,packet_incoming=8193)
    baseline=q.union_decision(**values())
    assert result['free_required']-baseline['free_required']==16384+65536


def test_free_threshold_is_exact_and_not_an_old_saved_observation():
    baseline=q.union_decision(**values())
    args=values();args['free_bytes']=baseline['free_required']
    assert q.union_decision(**args)['status']=='ALLOW'
    args['free_bytes']-=1
    with pytest.raises(ValueError):q.union_decision(**args)


def test_candidate_credit_uses_lower_physical_and_logical_bound():
    args=values();args['candidate']=usage(2*GIB,GIB,1000,100)
    low=q.union_decision(**args)
    args['candidate']=usage(2*GIB,2*GIB,1000,100)
    high=q.union_decision(**args)
    assert low['free_required']-high['free_required']==GIB


@pytest.mark.parametrize('field,value',[('logical_bytes',4*GIB+1),('allocated_bytes',True),
    ('file_allocated_bytes',-1),('files',1.0),('entries',False)])
def test_invalid_candidate_measurements_refuse(field,value):
    args=values();args['candidate'][field]=value
    with pytest.raises(ValueError):q.union_decision(**args)


@pytest.mark.parametrize('kind',['metadata_logical','control_logical','control_physical',
    'files','directories','allocation_padding','incoming','packet_incoming','free_type'])
def test_existing_or_prospective_caps_remain_binding(kind):
    args=values()
    if kind=='metadata_logical':args['metadata']=usage(24*MIB+1,24*MIB+1,110,12)
    elif kind=='control_logical':args['new_control']=usage(4*MIB+1,4*MIB+1,1)
    elif kind=='control_physical':args['new_control']=usage(1,4*MIB+1,1)
    elif kind=='files':args['metadata']=usage(3*MIB,3*MIB,901,12)
    elif kind=='directories':args['metadata']=usage(3*MIB,3*MIB,110,23)
    elif kind=='allocation_padding':
        args['metadata']=usage(3*MIB,3*MIB+800*4096+12*65536+1,110,12)
    elif kind=='incoming':args['incoming']=MIB+1
    elif kind=='packet_incoming':args['packet_incoming']=True
    else:args['free_bytes']=100.0*GIB
    with pytest.raises(ValueError):q.union_decision(**args)
