from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).parents[2]/'scripts'))
import qualified_input_resources as m

def prior():
    return dict(status='ALLOW',aggregate_ancillary_limit=128*m.MIB,
        projected_candidate_upper_bound=2907871554,unchanged_candidate_limit=4*1024**3,
        free_required=80*1024**3,free_bytes=83*1024**3)

def usage():
    return dict(logical_bytes=0,allocated_bytes=0,packets={k:0 for k in m.ALLOCATIONS})

def test_entire_supplement_and_prior_obligations_are_reserved():
    p=prior();u=usage();r=m.decide(p,u)
    assert r['projected_candidate_upper_bound']==p['projected_candidate_upper_bound']+16*m.MIB
    assert r['free_required']==p['free_required']+16*m.MIB
    assert r['aggregate_ancillary_limit']==144*m.MIB
    assert r['old_reservations_preserved'] and not r['full_history_acquisition_authorized']
    assert p==prior() and u==usage()

@pytest.mark.parametrize('issue',['oldcap','space','candidate','packet','negative','float','unknown','totals'])
def test_refuses_invalid_reservations_without_widening_ancestors(issue):
    p=prior();u=usage();incoming=0;packet='control'
    if issue=='oldcap':p['aggregate_ancillary_limit']=64*m.MIB
    elif issue=='space':p['free_bytes']=p['free_required']
    elif issue=='candidate':p['projected_candidate_upper_bound']=p['unchanged_candidate_limit']
    elif issue=='packet':incoming=4*m.MIB+1
    elif issue=='negative':incoming=-1
    elif issue=='float':incoming=1.5
    elif issue=='unknown':packet='all-history'
    else:u['logical_bytes']=1
    with pytest.raises(ValueError):m.decide(p,u,incoming,packet)

def test_written_bytes_reduce_only_unspent_supplement_space():
    u=usage();u['packets']['history']=1024;u['logical_bytes']=1024
    r=m.decide(prior(),u,packet='history')
    assert r['free_required']==prior()['free_required']+16*m.MIB-1024
    assert r['projected_candidate_upper_bound']==prior()['projected_candidate_upper_bound']+16*m.MIB
