"""Deterministic topology/rounding/geometry/output checks, without model fits."""
import importlib.util
import json
import math
from pathlib import Path
import socket
import pytest

SCRIPT=Path(__file__).parents[2]/'scripts/audit_retained_river_correspondence.py'
spec=importlib.util.spec_from_file_location('retained_correspondence',SCRIPT)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def test_manual_contributors_and_pit():
    window=[[None,None,None],[6,5,None],[None,None,None]]
    result=m.graph_audit(window,(1,1))
    assert result['contributors']==[[1,0],[1,1]]
    assert result['downstream_end']=='PIT_CODE_5'
    assert result['upstream_status']=='INCOMPLETE_MISSING_OR_BOUNDARY'


def test_missing_mask_never_implies_ocean():
    window=[[5,5,5],[5,5,0],[5,5,5]]
    assert m.graph_audit(window,(1,1))['upstream_status']=='INCOMPLETE_MISSING_OR_BOUNDARY'
    assert m.graph_audit(window,(1,1),excluded={(1,2)})['upstream_status']=='CLOSED_IN_RETAINED_GRAPH'


def test_boundary_does_not_close_upstream_graph():
    assert m.graph_audit([[5]],(0,0))['contributing_boundary']


def test_downstream_mask_and_window_distinct():
    assert m.graph_audit([[6,0]],(0,0))['downstream_end']=='UNRESOLVED_MISSING'
    assert m.graph_audit([[6]],(0,0))['downstream_end']=='LEAVES_RETAINED_WINDOW'


def test_cycle_fails_even_away_from_target():
    with pytest.raises(ValueError,match='cycle'):
        m.graph_audit([[6,4],[5,5]],(1,1))


@pytest.mark.parametrize('window,target',[([[10]],(0,0)),([[True]],(0,0)),([[0]],(0,0)),([[5],[5,5]],(0,0)),([[5]],(-1,0))])
def test_invalid_graph_fails(window,target):
    with pytest.raises(ValueError):m.graph_audit(window,target)


def fixture_join():
    vectors,assessments,uparea={}, {}, {'coordinate_support':{}}
    raw={}
    for axis,count,origin,direction,centre in [('latitude',1500,8995,-1,529),('longitude',3600,-17995,1,579)]:
        values=[origin/100+direction*.1*i+i*math.ulp(origin/100) for i in range(count)]
        indices=list(range(centre-4,centre+5))
        keys=[origin+direction*10*i for i in indices]
        vectors[axis]=values
        assessments[axis]=dict(status='PASS',bad_count=0,encoding='binary64_endpoint_step_rounding_bound',nominal_origin_centidegrees=origin,
            direction=direction,construction_anchor_index=0,region_indices=indices,region_canonical_centidegrees=keys,region_actual=[values[i] for i in indices])
        uparea['coordinate_support'][axis]={'native_type':6}
        uparea['region_'+axis+'s']=[k/100 for k in keys]
        raw['row_indices' if axis=='latitude' else 'column_indices']=list(indices)
    return uparea,assessments,raw,vectors


def test_canonical_join_uses_indices_not_equal_float_axes():
    u,a,r,v=fixture_join()
    result=m.canonical_join(u,a,r,v)
    assert result['latitude']['canonical_centidegrees'][4]==3705
    assert not result['latitude']['bitwise_equal']


def test_shifted_coordinates_fail():
    u,a,r,v=fixture_join();v['latitude'][529]+=.001
    with pytest.raises(ValueError,match='construction error'):m.canonical_join(u,a,r,v)


def test_different_native_indices_fail():
    u,a,r,v=fixture_join();r['column_indices'][0]-=1
    with pytest.raises(ValueError,match='indices disagree'):m.canonical_join(u,a,r,v)


def test_area_coordinates_cannot_be_arbitrarily_close():
    u,a,r,v=fixture_join();u['region_latitudes'][4]+=.000001
    with pytest.raises(ValueError,match='ULP contract'):m.canonical_join(u,a,r,v)


def test_changed_key_does_not_silently_join():
    u,a,r,v=fixture_join();a['longitude']['region_canonical_centidegrees'][4]+=10
    with pytest.raises(ValueError,match='keys disagree'):m.canonical_join(u,a,r,v)


def test_geometry_invalid_and_wrong_crs_fail():
    payload=dict(crs='EPSG:4326',gauge_id='USGS-11160500',definition='test',geometry=dict(type='Polygon',coordinates=[[[-122,37],[-122.2,37.2],[-122.2,37],[-122,37.2],[-122,37]]]))
    with pytest.raises(ValueError,match='Invalid basin'):m.geometry_summary(payload)
    payload['crs']='EPSG:4269'
    with pytest.raises(ValueError,match='CRS'):m.geometry_summary(payload)


def test_disconnected_geometry_is_visible_not_accepted():
    payload=dict(crs='EPSG:4326',gauge_id='USGS-11160500',definition='diagnostic',geometry=dict(type='MultiPolygon',coordinates=[[[[-122,37],[-122.01,37],[-122.01,37.01],[-122,37.01],[-122,37]]],[[[-122.02,37],[-122.03,37],[-122.03,37.01],[-122.02,37.01],[-122.02,37]]]]))
    *_,result=m.geometry_summary(payload)
    assert result['connected_components']==2
    assert result['gauge_specific_boundary_certified'] is False


def test_output_exclusive_and_finite(tmp_path):
    result=m.write_outputs(tmp_path/'packet',dict(candidates=[]),b'<svg/>')
    assert result['total_payload_bytes']<m.MAX_OUTPUT
    with pytest.raises(FileExistsError):m.write_outputs(tmp_path/'packet',dict(candidates=[]),b'<svg/>')
    with pytest.raises(ValueError,match='allocation'):m.write_outputs(tmp_path/'large',dict(candidates=[]),b'x'*m.MAX_OUTPUT)
    assert not (tmp_path/'large').exists()


def test_anchor_identity_changed_fails(tmp_path):
    path=tmp_path/'evidence';path.write_text('a');ref=m.identity(path);path.write_text('b')
    with pytest.raises(ValueError,match='identity changed'):m.checked(ref)


def test_actual_retained_execution_is_offline_and_no_cell_selected(monkeypatch):
    def no_network(*args,**kwargs):raise AssertionError('No network permitted')
    monkeypatch.setattr(socket.socket,'connect',no_network)
    report,basin,reaches=m.audit()
    assert report['summary']['valid_native_cells']==49
    assert report['summary']['initial_valid_native_cells']==7
    assert report['summary']['gauge_reach_anchor_footprints']==[[4,4]]
    assert len(report['candidates'])==81
    assert not any(row['physical_selection'] for row in report['candidates'])
    assert report['source_adopted'] is False and report['network_requests']==0 and report['model_fits_started']==0
    west=next(c for c in report['candidates'] if (c['row'],c['column'])==(4,3))
    assert west['ldd']==5 and len(west['routing']['contributors'])==3
    assert west['intersects_gauge_reach_anchor'] is False
    assert len(m.encoded(report))+len(m.map_svg(report,basin,reaches))<m.MAX_OUTPUT-16000
