"""Finite offline catchment geometry, bitmap ranking and point-proxy checks."""
import copy
from datetime import datetime,timedelta
import hashlib
import json
import math
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import cfs_upstream_spatial as m


def rectangle(w=-122.26,s=37.02,e=-121.98,n=37.38):
    return {'type':'Polygon','coordinates':[[[w,s],[e,s],[e,n],[w,n],[w,s]]]}


def basin(geometry=None):
    return {'geometry':geometry or rectangle(),'crs':'EPSG:4326',
        'definition':'unsplit_context_whole_local_catchment_included',
        'exact_gauge_specific_boundary':False,'production_weights_authorized':False,
        'boundary_sensitivity_required':True,'source_adopted':False}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Offline spatial comparison attempted network'))


@pytest.fixture(scope='module')
def plans():
    return m.build_candidate_campaign(basin())['plans']


def classification(plan,value=.2):
    hashes=['1'*64,'2'*64]
    return {'kind':'cfs_upstream_sampled_soil_bitmap_classification','dataset':plan['dataset'],
        'plan_sha256':m.digest(plan),'sample_message_sha256':hashes,'candidates':[
            {'global_row':n['global_row'],'global_column':n['global_column'],
             'samples':[{'message_sha256':h,'bitmap':1,'value':value,'value_valid':True} for h in hashes]}
            for n in plan['candidates']]}


def find(mask,node):
    return next(r for r in mask['candidates'] if (r['global_row'],r['global_column'])==
        (node['global_row'],node['global_column']))


@pytest.mark.parametrize('index',[0,1])
def test_complete_additive_geometry_and_predeclared_ranking(plans,index):
    plan=plans[index];assert m.validate_plan(plan)==plan
    assert plan['partition_check']['complete'] and len(plan['candidates'])<=64
    assert math.fsum(n['basin_area_fraction'] for n in plan['candidates'])==pytest.approx(1,abs=1e-8)
    assert plan['partition_check']['symmetric_difference_area_m2']<=plan['partition_check']['tolerance_m2']
    assert plan['partition_check']['double_count_area_m2']<=plan['partition_check']['tolerance_m2']
    assert plan['soil_query_rectangular_point_count']<=512
    assert plan['boundary_scope']=='contextual_screening_only'
    assert not plan['production_weights_authorized'] and not plan['source_adopted']
    expected=sorted(plan['candidates'],key=lambda n:(n['distance_to_centroid_km'],n['global_row'],n['global_column']))
    assert plan['candidates']==expected
    assert sum(n['centroid_anchor_ring'] for n in plan['candidates'])==9
    if index==0:
        assert any(n['global_row']==168 and n['positive_area_overlap'] for n in plan['candidates'])


@pytest.mark.parametrize('geometry',[
    {'type':'Polygon','coordinates':[rectangle()['coordinates'][0],rectangle(-122.17,37.14,-122.10,37.22)['coordinates'][0]]},
    {'type':'MultiPolygon','coordinates':[rectangle(-122.26,37.02,-122.13,37.16)['coordinates'],
        rectangle(-122.10,37.20,-121.98,37.38)['coordinates']]},
])
def test_holes_and_multipolygons_are_partitioned_without_geometry_repair(geometry):
    plan=m.enumerate_candidates(basin(geometry),'d093001')
    assert sum(n['basin_area_fraction'] for n in plan['candidates'])==pytest.approx(1,abs=1e-8)
    assert 0<plan['independent_Geod_area_m2_context']<plan['basin_LAEA_area_m2']*1.01


@pytest.mark.parametrize('payload',[
    basin({'type':'Polygon','coordinates':[[[-122,37],[-121,38],[-122,38],[-121,37],[-122,37]]]}),
    basin(rectangle(-179,37,179,38)),basin(rectangle(-122,37,-116,38)),
    dict(basin(),crs='EPSG:3857'),
    {'type':'FeatureCollection','features':[]},
])
def test_invalid_nonlocal_wrong_crs_or_ambiguous_geometry_refused(payload):
    with pytest.raises(ValueError):m.enumerate_candidates(payload,'d093001')


def test_scan_and_candidate_bounds_fail_explicitly(monkeypatch):
    monkeypatch.setattr(m,'MAX_SCAN_CELLS',1)
    with pytest.raises(ValueError,match='finite bound'):m.enumerate_candidates(basin(),'d093001')
    monkeypatch.setattr(m,'MAX_SCAN_CELLS',4096);monkeypatch.setattr(m,'MAX_CANDIDATES',1)
    with pytest.raises(ValueError,match='64 native cells'):m.enumerate_candidates(basin(),'d093001')


def test_centroid_is_projected_area_centroid_and_gefs_is_only_geometry_check():
    result=m.build_candidate_campaign(basin());centroid=result['plans'][0]['basin_centroid']
    assert centroid['latitude']==pytest.approx(37.2,abs=.001)
    assert centroid['longitude']==pytest.approx(-122.12,abs=.001)
    assert result['current_GEFS_or_PPT_changed'] is False
    assert result['candidate_requests_executed']==result['network_requests']==result['model_fits_started']==0
    assert result['GEFS_centroid_nearest_geometric_check']['longitude']==-122.


@pytest.mark.parametrize('value',[0.,.2,1.])
def test_complete_supported_partition_known_constant_proxy_and_zero_valid(plans,value):
    plan=plans[0];out=m.rank(plan,classification(plan,value))
    assert out['selected_point_values_qualified'] and out['basin_summary_support_eligible']
    assert out['basin_summary_numeric_eligible'] and not out['weights_renormalized']
    assert out['missing_basin_weight_fraction']==0
    assert len(out['basin_weighted_point_diagnostics'])==2
    for row in out['basin_weighted_point_diagnostics']:
        assert row['weighted_point_proxy_m3_m3']==pytest.approx(value,abs=1e-8)


def test_masked_first_node_selects_fixed_next_geometric_node_without_renormalizing(plans):
    plan=plans[0];mask=classification(plan)
    positive=[n for n in plan['candidates'] if n['positive_area_overlap']]
    first=find(mask,positive[0])
    for sample in first['samples']:sample.update(bitmap=0,value=None,value_valid=False)
    out=m.rank(plan,mask)
    assert out['selected_point']['global_row']==positive[1]['global_row']
    assert out['selected_point']['global_column']==positive[1]['global_column']
    assert not out['basin_summary_support_eligible'] and not out['basin_summary_numeric_eligible']
    assert out['missing_basin_weight_fraction']==positive[0]['basin_area_fraction']
    assert out['basin_weighted_point_diagnostics']==[] and not out['weights_renormalized']


def test_unknown_positive_weight_blocks_selection_rather_than_skipping_it(plans):
    plan=plans[0];mask=classification(plan)
    first=next(n for n in plan['candidates'] if n['positive_area_overlap'])
    find(mask,first)['samples'][0].update(bitmap=None,value=None,value_valid=False)
    out=m.rank(plan,mask)
    assert out['status']=='BLOCKED_INCOMPLETE_MASK_DOMAIN' and out['selected_point'] is None


def test_bad_value_never_selects_farther_supported_point(plans):
    plan=plans[0];mask=classification(plan)
    first=next(n for n in plan['candidates'] if n['positive_area_overlap'])
    find(mask,first)['samples'][0].update(value=-.1,value_valid=False)
    out=m.rank(plan,mask)
    assert (out['selected_point']['global_row'],out['selected_point']['global_column'])==\
        (first['global_row'],first['global_column'])
    assert not out['selected_point_values_qualified'] and not out['basin_summary_numeric_eligible']
    assert out['basin_summary_support_eligible'] and out['basin_weighted_point_diagnostics']==[]


def test_all_masked_no_point_and_zero_weight_anchor_does_not_become_eligible(plans):
    plan=plans[0];mask=classification(plan)
    for n in plan['candidates']:
        if n['positive_area_overlap']:
            for v in find(mask,n)['samples']:v.update(bitmap=0,value=None,value_valid=False)
    out=m.rank(plan,mask)
    assert out['selected_point'] is None and out['status']=='NO_SUPPORTED_OVERLAP_NODE'
    assert out['missing_basin_weight_fraction']==pytest.approx(1)


@pytest.mark.parametrize('fault',['plan_hash','dataset','duplicate_node','missing_node','sample_hash','bitmap','forged_valid'])
def test_classification_integrity_failures_refused(plans,fault):
    plan=plans[0];mask=classification(plan)
    if fault=='plan_hash':mask['plan_sha256']='0'*64
    if fault=='dataset':mask['dataset']='d094001'
    if fault=='duplicate_node':mask['candidates'].append(copy.deepcopy(mask['candidates'][0]))
    if fault=='missing_node':mask['candidates'].pop()
    if fault=='sample_hash':mask['candidates'][0]['samples'][0]['message_sha256']='3'*64
    if fault=='bitmap':mask['candidates'][0]['samples'][0]['bitmap']=True
    if fault=='forged_valid':mask['candidates'][0]['samples'][0].update(value=-1,value_valid=True)
    with pytest.raises(ValueError):m.rank(plan,mask)


@pytest.mark.parametrize('fault',['coordinates','weights','duplicate','date','source_adopted','value_ranking','grid'])
def test_semantically_changed_plan_refused(plans,fault):
    plan=copy.deepcopy(plans[0])
    if fault=='coordinates':plan['candidates'][0]['longitude']+=.01
    if fault=='weights':plan['candidates'][0]['basin_area_fraction']+=.1
    if fault=='duplicate':plan['candidates'].append(copy.deepcopy(plan['candidates'][0]))
    if fault=='date':plan['probe_valid_UTC'][0]='1994-01-01T00:00:00+00:00'
    if fault=='source_adopted':plan['source_adopted']=True
    if fault=='value_ranking':plan['soil_values_used_for_ranking']=True
    if fault=='grid':plan['grid']['N']=440
    with pytest.raises(ValueError):m.validate_plan(plan)


def native_sample(plan,valid_hour,*,masked=None,parameter=192,depth=.1):
    import eccodes as codes
    grid=plan['grid'];nodes=plan['candidates']
    rows=range(min(n['global_row'] for n in nodes),max(n['global_row'] for n in nodes)+1)
    cols=range(min(n['global_column'] for n in nodes),max(n['global_column'] for n in nodes)+1)
    ordered=[m.fixed._node(plan['dataset'],r,c) for r in rows for c in cols]
    valid=datetime.fromisoformat(m.DAYS[plan['dataset']])+timedelta(hours=valid_hour)
    ref=valid-timedelta(hours=6);handle=codes.codes_grib_new_from_samples('regular_gg_sfc_grib2')
    try:
        fields={'centre':7,'subCentre':0,'tablesVersion':2,'localTablesVersion':1,'N':grid['N'],
            'Ni':len(cols),'Nj':len(rows),'latitudeOfFirstGridPointInDegrees':ordered[0]['latitude'],
            'latitudeOfLastGridPointInDegrees':ordered[-1]['latitude'],
            'longitudeOfFirstGridPointInDegrees':ordered[0]['longitude']%360,
            'longitudeOfLastGridPointInDegrees':ordered[-1]['longitude']%360,
            'iDirectionIncrementInDegrees':360/grid['nx'],'jScansPositively':0,
            'dataDate':int(ref.strftime('%Y%m%d')),'dataTime':int(ref.strftime('%H%M')),
            'typeOfGeneratingProcess':2,'discipline':2,'parameterCategory':0,'parameterNumber':parameter,
            'typeOfFirstFixedSurface':106,'scaleFactorOfFirstFixedSurface':0,'scaledValueOfFirstFixedSurface':0,
            'typeOfSecondFixedSurface':106,'scaleFactorOfSecondFixedSurface':2,
            'scaledValueOfSecondFixedSurface':round(depth*100),'forecastTime':6}
        for key,value in fields.items():codes.codes_set(handle,key,value)
        values=[.2]*len(ordered)
        if masked is not None:
            index=next(i for i,n in enumerate(ordered) if (n['global_row'],n['global_column'])==masked)
            values[index]=9999.;codes.codes_set(handle,'missingValue',9999.);codes.codes_set(handle,'bitmapPresent',1)
        codes.codes_set_values(handle,values)
        return codes.codes_get_message(handle)
    finally:codes.codes_release(handle)


def retained(tmp_path,raw):
    path=tmp_path/'sample.grb2';path.write_bytes(raw)
    return {'body':{'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}}


@pytest.mark.parametrize('index',[0,1])
def test_native_gaussian_two_sample_classification_and_calendar_boundary(plans,tmp_path,index):
    plan=plans[index];first=next(n for n in plan['candidates'] if n['positive_area_overlap'])
    raw=b''.join(native_sample(plan,hour,masked=(first['global_row'],first['global_column'])) for hour in (0,6))
    result=m.classify_soil_samples(plan,[retained(tmp_path,raw)]);out=m.rank(plan,result)
    assert len(result['sample_message_sha256'])==2 and out['selected_point'] is not None
    assert out['selected_point_values_qualified'] and not out['basin_summary_support_eligible']
    assert result['sample_native_time'][0]['reference_utc'].startswith('1992-12-31' if index==0 else '2020-09-29')
    assert json.loads(json.dumps(result,allow_nan=False))==result


@pytest.mark.parametrize('fault',['parameter','depth','duplicate_time','wrong_time','trailing','hash'])
def test_native_physical_calendar_and_retained_identity_failures(plans,tmp_path,fault):
    plan=plans[0];kwargs={'parameter':193} if fault=='parameter' else {'depth':.2} if fault=='depth' else {}
    raw=native_sample(plan,0,**kwargs)+native_sample(plan,0 if fault=='duplicate_time' else 12 if fault=='wrong_time' else 6)
    if fault=='trailing':raw+=b'junk'
    record=retained(tmp_path,raw)
    if fault=='hash':record['body']['sha256']='0'*64
    with pytest.raises(ValueError):m.classify_soil_samples(plan,[record])


def test_two_cohort_comparison_requires_distinct_complete_roles(plans):
    output=m.build_spatial_result(plans,[classification(p) for p in plans])
    assert output['all_points_selected_for_review'] and not output['source_adopted']
    assert not output['PPT_and_GEFS_changed'] and output['network_requests']==output['model_fits_started']==0
    with pytest.raises(ValueError):m.build_spatial_result([plans[0]]*2,[classification(plans[0])]*2)
