"""The unsuccessful setup is immutable history, never a renewed allowance."""
import copy
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_partial_resources as q


def packet():
    authority=dict(kind='gefs_partial_joint_resource_authority_v1',spec=q.SUPERSEDED_SPEC_REF,
        child_source=dict(path=str(q.SUPERSEDED_ROOT/'entry.py'),bytes=1,sha256='a'*64),
        slots={'qualification.launch.json':{},'qualification.exit.json':{},'qualification.json':{},
               'production.grant.json':{},'parent.started.json':{},'batch01.launch.json':{}},**q.FLAGS)
    launch=dict(kind='gefs_partial_qualification_launch_v1',network_prohibited=True,
        authority=q.SUPERSEDED_AUTHORITY_REF,process=dict(source=authority['child_source'],pid=2396594,start_ticks=1940421488))
    exit_value=dict(kind='gefs_partial_qualification_observed_exit_v1',launch=launch,exit_code=1,process_closed=True)
    blank=set(authority['slots'])-{'qualification.launch.json','qualification.exit.json'}
    return authority,launch,exit_value,blank


def test_closed_setup_is_history_and_adds_no_future_cap():
    a,l,e,b=packet();before=copy.deepcopy((a,l,e,b))
    q.validate_superseded_setup(a,l,e,process_closed=True,blank_slot_names=b)
    assert (a,l,e,b)==before
    names=('aggregate_candidate','proof_witnesses','legacy_ancillary','outer_ancillary','packet_total','metadata')
    old=str(q.BASE/'old')
    baseline={'comparison':{'inventory':{'roots':{key:[old] for key in names}}}}
    spec=dict(new_root=str(q.NEW_ROOT),superseded_setup_root=str(q.SUPERSEDED_ROOT),
        output_roots=list(q.OUTPUT_ROOTS),interpreter_ref={'path':'/external/python'})
    baseline['comparison']['inventory']['roots']['aggregate_candidate']=[str(q.BASE)]
    result=q._groups(baseline,spec,[],{'ancestral_packets':[]})
    assert str(q.SUPERSEDED_ROOT) in result['aggregate_candidate']
    assert result['superseded_setup']==[str(q.SUPERSEDED_ROOT)]
    assert result['new_control']==[str(q.NEW_ROOT)]
    assert str(q.SUPERSEDED_ROOT) not in result['new_outputs']


@pytest.mark.parametrize('failure',['active','unknown_exit','changed_authority','production_slot',
    'zero_exit','bool_exit','network_unknown','changed_source'])
def test_incomplete_or_changed_setup_closure_refuses_new_revision(failure):
    a,l,e,b=packet();closed=True
    if failure=='active':closed=False
    elif failure=='unknown_exit':e['process_closed']=False
    elif failure=='changed_authority':l['authority']=dict(q.SUPERSEDED_AUTHORITY_REF,sha256='0'*64)
    elif failure=='production_slot':b.remove('production.grant.json')
    elif failure=='zero_exit':e['exit_code']=0
    elif failure=='bool_exit':e['exit_code']=True
    elif failure=='network_unknown':l['network_prohibited']=False
    else:l['process']['source']=dict(a['child_source'],sha256='0'*64)
    with pytest.raises(ValueError):
        q.validate_superseded_setup(a,l,e,process_closed=closed,blank_slot_names=b)
