from pathlib import Path
from datetime import datetime,timedelta
import copy
import json
import sys
import subprocess

import pytest

SCRIPTS=Path(__file__).resolve().parents[2]/'scripts';sys.path.insert(0,str(SCRIPTS))
import run_cfs_upstream_campaign as m


def save(p,d):p.write_bytes(m.capture.canonical(d));return p


@pytest.fixture
def plan(monkeypatch,tmp_path):
    monkeypatch.setattr(m.analyzer,'metadata_crosswalk',lambda job:{'validated':True})
    jobs=[];boxes={}
    for dataset,spec in m.original.DATASETS.items():
        box={'nlat':'37.5','slat':'36.8','wlon':'-122.4','elon':'-121.8'};boxes[dataset]=box
        jobs.append({'id':dataset+'_soil_probe','dataset':dataset,'variable':'soil',
            'control':{'dataset':spec['legacy'],'date':spec['day'].replace('-','')+'0000/to/'+spec['day'].replace('-','')+'0600',
              'param':'SOILW','level':'DBLL:0.1,0','product':'6-hour Forecast','gridproj':'gaussLatLon',
              'griddef':spec['griddef'],**box}})
    proposal={'plans':[{'dataset':key,'soil_query_bbox':value} for key,value in boxes.items()]}
    monkeypatch.setattr(m.spatial,'build_candidate_campaign',lambda basin:proposal)
    geom=save(tmp_path/'geometry.json',proposal);basin=save(tmp_path/'basin.json',{})
    identities=[m.access.identity(geom),m.access.identity(basin)]
    return {'kind':'cfs_upstream_soil_campaign_plan','phase':'probe','jobs':jobs,
        'candidate_boxes':boxes,'geometry_proposal':identities[0],'basin_payload':identities[1],
        'dependencies':identities,'source_adopted':False,'model_fits_started':0}


def test_exact_two_bounded_native_roles(plan):
    assert m.validate_plan(plan,'probe')==plan


@pytest.mark.parametrize('fault',['param','depth','product','grid','date','duplicate','box_binding','global_box','too_many_points','adoption'])
def test_different_scope_cannot_be_submitted(plan,fault):
    p=copy.deepcopy(plan);job=p['jobs'][0]
    if fault=='param':job['control']['param']='SOILL'
    if fault=='depth':job['control']['level']='DBLL:0.4,0.1'
    if fault=='product':job['control']['product']='Analysis'
    if fault=='grid':job['control']['griddef']='other'
    if fault=='date':job['control']['date']='199301010000/to/199302010000'
    if fault=='duplicate':p['jobs'][1]=copy.deepcopy(job)
    if fault=='box_binding':job['control']['nlat']='37.6'
    if fault in ['global_box','too_many_points']:
        box={'nlat':'89','slat':'-89','wlon':'-179','elon':'179'} if fault=='global_box' else {
            'nlat':'37.999','slat':'36.001','wlon':'-123.999','elon':'-120.001'}
        job['control'].update(box);p['candidate_boxes'][job['dataset']]=box
    if fault=='adoption':p['source_adopted']=True
    with pytest.raises(Exception):m.validate_plan(p,'probe')


def test_unqualified_probe_cannot_launch_days(plan,tmp_path):
    p=copy.deepcopy(plan);p['phase']='day'
    for job in p['jobs']:
        spec=m.original.DATASETS[job['dataset']];day=datetime.fromisoformat(spec['day'])
        job['control']['date']=day.strftime('%Y%m%d')+'0000/to/'+(day+timedelta(days=1)).strftime('%Y%m%d')+'0000'
    gate=save(tmp_path/'gate.json',{'all_selected_probe_targets_qualified':False,'source_adopted':False,
         'candidate_boxes':p['candidate_boxes']});p['probe_qualification']=m.access.identity(gate)
    with pytest.raises(ValueError,match='probe_gate_required'):m.validate_plan(p,'day')


def test_forged_true_probe_flag_cannot_launch_days(plan,tmp_path):
    p=copy.deepcopy(plan);p['phase']='day'
    for job in p['jobs']:
        spec=m.original.DATASETS[job['dataset']];day=datetime.fromisoformat(spec['day'])
        job['control']['date']=day.strftime('%Y%m%d')+'0000/to/'+(day+timedelta(days=1)).strftime('%Y%m%d')+'0000'
    gate=save(tmp_path/'forged.json',{'all_selected_probe_targets_qualified':True,'source_adopted':False,
         'candidate_boxes':p['candidate_boxes']});p['probe_qualification']=m.access.identity(gate)
    with pytest.raises(ValueError,match='Unrecognized probe report'):m.validate_plan(p,'day')


def test_mutated_dependency_refused_before_project_import(tmp_path):
    runtime=tmp_path/'case_runtime';folder=m.folder(runtime,'probe');folder.mkdir(parents=True)
    script=folder/'run_cfs_upstream_campaign.py';script.write_bytes((SCRIPTS/script.name).read_bytes())
    for name in m.SOURCES:
        if name!=script.name:(folder/name).write_text('')
    save(folder/'campaign.json',{})
    save(runtime/'upstream_probe_freeze.json',[m.access.identity(folder/n) for n in (*m.SOURCES,'campaign.json')])
    marker=tmp_path/'import_side_effect'
    (folder/'run_cfs_fixed_day_campaign.py').write_text('from pathlib import Path\nPath('+repr(str(marker))+').touch()\n')
    result=subprocess.run([sys.executable,'-B',str(script),'--runtime',str(runtime),'--phase','probe','--stage','submit','--execute'],
        capture_output=True,text=True)
    assert result.returncode==2 and 'bootstrap_refused' in result.stdout and not marker.exists()
