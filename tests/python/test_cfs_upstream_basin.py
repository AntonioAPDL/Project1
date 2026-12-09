from datetime import datetime,timezone,timedelta
from pathlib import Path
import copy
import json
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import cfs_upstream_basin as m


def save(path,value):
    path.write_bytes(m.canonical(value));return m.identity(path)


@pytest.fixture
def prior(tmp_path,monkeypatch):
    date='Tue, 08 Dec 2026 23:00:00 GMT'
    rows=[]
    for task in m.TASKS[:2]:
        body=save(tmp_path/(task['id']+'.json'),{'status':502,'upstream_status':400,
            'detail':"Error: 'NoneType' object has no attribute 'lower'"})
        rows.append(dict(task,id='basin',status='failed',http_status=502,headers={'Date':date},body=body))
    site=save(tmp_path/'site.json',{'type':'FeatureCollection','features':[{
        'type':'Feature','properties':{'identifier':'USGS-11160500','comid':17682474},
        'geometry':{'type':'Point','coordinates':[-122.072464,37.0443931]}}]})
    polygon={'type':'Polygon','coordinates':[[[-122.2,36.9],[-121.9,36.9],[-121.9,37.2],[-122.2,37.2],[-122.2,36.9]]]}
    basin=save(tmp_path/'basin.json',{'type':'FeatureCollection','features':[{'type':'Feature',
        'properties':{},'geometry':polygon}]})
    rows.extend([{'id':'site','status':'complete','url':m.geography.SOURCES[1]['url'],'body':site},
        {'id':'basin','status':'complete','url':m.geography.UNSPLIT_BASIN['url'],'body':basin}])
    path=tmp_path/'prior.json';ident=save(path,{'retained_prior_marker':True})
    result={'receipt':ident,'requests':5,'observed_bytes':44569,'charged_bytes':44569,'records':rows}
    monkeypatch.setattr(m,'prior_chain',lambda x:result)
    monkeypatch.setattr(m.shutil,'disk_usage',lambda p:type('Disk',(),{'free':m.MINIMUM_FREE_BYTES+10*m.MAX_BYTES})())
    return result,path


class Response:
    def __init__(self,body,status=200,declared=None,fail=False):
        self.body=body;self.status=status;self.fail=fail
        self.headers={'Content-Length':str(len(body)) if declared is None else declared,'Date':'Wed, 09 Dec 2026 00:00:00 GMT'}
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,n):
        if self.fail:raise OSError('unreported read consumption')
        result=self.body[:n];self.body=self.body[n:];return result


def after():return datetime(2026,12,9,tzinfo=timezone.utc)


def test_quiet_period_and_prior_error_are_explicit(prior):
    p,_=prior
    assert len(m.initial_manifest(p,at=after())['tasks'])==3
    with pytest.raises(ValueError,match='quiet'):m.initial_manifest(p,at=after()-timedelta(minutes=55))
    p['records'][0]['http_status']=429
    with pytest.raises(ValueError,match='retained_split'):m.initial_manifest(p,at=after())


def test_prior_url_attempt_history_cannot_be_reset(prior):
    p,_=prior;p['records'].append(copy.deepcopy(p['records'][0]))
    with pytest.raises(ValueError,match='exactly_one'):m.initial_manifest(p,at=after())


def test_capture_two_final_failures_retains_unsplit_context(prior,tmp_path):
    p,path=prior;calls=[]
    def wire(req,**kwargs):
        calls.append(req.full_url)
        return Response(b'{}',502) if len(calls)<=2 else Response(b'<html>documented process</html>')
    receipt=m.capture(tmp_path/'case_runtime',path,wire=wire,at=after())
    value,_=m.read_capture(receipt)
    assert len(calls)==value['new_requests']==3 and value['cumulative_requests']==8
    report=m.basin_report(receipt)
    assert report['definition']=='unsplit_context_whole_local_catchment_included'
    assert report['exact_gauge_specific_boundary'] is False
    assert report['production_weights_authorized'] is False and report['boundary_sensitivity_required'] is True
    assert report['geometry']['type']=='Polygon' and report['area_km2']>0
    with pytest.raises(ValueError,match='namespace'):m.capture(tmp_path/'case_runtime',path,wire=wire,at=after())
    assert len(calls)==3


def test_exact_full_polygon_preferred_and_payload_bound(prior,tmp_path):
    p,path=prior;raw=Path(p['records'][-1]['body']['path']).read_bytes()
    receipt=m.capture(tmp_path/'case_runtime',path,wire=lambda *a,**kw:Response(raw),at=after())
    report=m.basin_report(receipt)
    assert report['exact_gauge_specific_boundary'] is True and report['simplified'] is False
    assert report['definition']=='exact_gauge_split_upstream'
    assert report['production_weights_authorized'] is False
    record=json.loads(receipt.read_bytes());Path(record['records'][0]['body']['path']).write_bytes(b'changed')
    with pytest.raises(ValueError,match='identity'):m.basin_report(receipt)


def test_unknown_read_consumption_reserves_entire_response(prior,tmp_path):
    _,path=prior;calls=[]
    def wire(*a,**kw):
        calls.append(1);return Response(b'{}',fail=True) if len(calls)==1 else Response(b'{}',502)
    receipt=m.capture(tmp_path/'case_runtime',path,wire=wire,at=after())
    record,_=m.read_capture(receipt)
    first=record['records'][0]
    assert first['observed_bytes']==0 and first['charged_bytes']==m.TASKS[0]['max_bytes']
    assert len(calls)==3 and record['new_charged_bytes']<=m.MAX_BYTES


@pytest.mark.parametrize('status',[301,403,429])
def test_host_refusal_stops_without_retry(prior,tmp_path,status):
    _,path=prior;calls=[]
    def wire(*args,**kwargs):calls.append(1);return Response(b'{}',status)
    receipt=m.capture(tmp_path/'case_runtime',path,wire=wire,at=after())
    record,_=m.read_capture(receipt)
    assert len(calls)==1 and record['stop_reason']=='interrupted_or_host_closed'
    assert record['records'][0]['observed_bytes']==0


def test_identity_valid_counter_reset_is_rejected(prior,tmp_path):
    _,path=prior;receipt=m.capture(tmp_path/'case_runtime',path,wire=lambda *a,**kw:Response(b'{}',502),at=after())
    value=json.loads(receipt.read_bytes());value['prior_counts']['charged_bytes']=0
    receipt.write_bytes(m.canonical(value))
    with pytest.raises(ValueError,match='prior_count_reset'):m.read_capture(receipt)


def test_no_free_space_fails_before_wire(prior,tmp_path,monkeypatch):
    _,path=prior;monkeypatch.setattr(m.shutil,'disk_usage',lambda p:type('Disk',(),{'free':1})())
    with pytest.raises(ValueError,match='free_space'):m.capture(tmp_path/'case_runtime',path,
        wire=lambda *a,**kw:pytest.fail('network called'),at=after())


def test_altered_gauge_is_not_accepted(prior,tmp_path):
    p,path=prior;site=p['records'][-2]['body'];payload=json.loads(Path(site['path']).read_bytes())
    payload['features'][0]['properties']['identifier']='USGS-OTHER'
    p['records'][-2]['body']=save(Path(site['path']),payload)
    receipt=m.capture(tmp_path/'case_runtime',path,wire=lambda *a,**kw:Response(b'{}',502),at=after())
    with pytest.raises(ValueError,match='gauge_identity'):m.basin_report(receipt)


def test_documented_process_preserves_costs_and_binds_single_post(prior,tmp_path):
    _,path=prior;root=tmp_path/'case_runtime'
    first=m.capture(root,path,wire=lambda *a,**kw:Response(b'{}',502),at=after())
    schema={'id':'nldi-splitcatchment','inputs':{'lat':{},'lon':{},'upstream':{}}}
    second=m.capture(root,path,phase='process_schema',previous=first,
        wire=lambda *a,**kw:Response(m.canonical(schema)),at=after())
    calls=[]
    def wire(req,**kw):calls.append(req);return Response(b'{}',502)
    third=m.capture(root,path,phase='process_execution',previous=second,wire=wire,at=after())
    result,_=m.read_capture(third)
    assert len(calls)==1 and calls[0].method=='POST'
    assert json.loads(calls[0].data)==m.PROCESS_EXECUTION['control']
    assert result['new_requests']==5 and result['cumulative_requests']==10
    assert len(result['all_records'])==5 and result['new_charged_bytes']>0
    assert result['records'][0]['request_body_sha256']==m.hashlib.sha256(calls[0].data).hexdigest()
    with pytest.raises(ValueError,match='namespace'):m.capture(root,path,phase='process_execution',previous=second,wire=wire,at=after())
    assert len(calls)==1


def test_process_cannot_skip_schema_or_reset_parent(prior,tmp_path):
    _,path=prior;root=tmp_path/'case_runtime'
    first=m.capture(root,path,wire=lambda *a,**kw:Response(b'{}',502),at=after())
    with pytest.raises(ValueError,match='order'):m.capture(root,path,phase='process_execution',previous=first,
        wire=lambda *a,**kw:pytest.fail('network called'),at=after())


def test_required_process_inputs_are_checked_before_any_post(prior,tmp_path):
    _,path=prior;root=tmp_path/'case_runtime'
    first=m.capture(root,path,wire=lambda *a,**kw:Response(b'{}',502),at=after())
    schema={'id':'nldi-splitcatchment','inputs':{'lat':{},'lon':{},'upstream':{},'unexpected':{'minOccurs':1}}}
    second=m.capture(root,path,phase='process_schema',previous=first,
        wire=lambda *a,**kw:Response(m.canonical(schema)),at=after())
    with pytest.raises(ValueError,match='required_process_input_missing'):m.capture(root,path,
        phase='process_execution',previous=second,wire=lambda *a,**kw:pytest.fail('POST called'),at=after())


def test_documentation_refusal_is_preserved_and_stops_further_recovery(prior,tmp_path):
    _,path=prior;root=tmp_path/'case_runtime'
    first=m.capture(root,path,wire=lambda *a,**kw:Response(b'{}',502),at=after())
    schema={'id':'nldi-splitcatchment','inputs':{'lat':{},'lon':{},'upstream':{}}}
    second=m.capture(root,path,phase='process_schema',previous=first,
        wire=lambda *a,**kw:Response(m.canonical(schema)),at=after())
    third=m.capture(root,path,phase='process_execution',previous=second,wire=lambda *a,**kw:Response(b'{}',400),at=after())
    fourth=m.capture(root,path,phase='client_documentation',previous=third,wire=lambda *a,**kw:Response(b'docs'),at=after())
    fifth=m.capture(root,path,phase='official_blog',previous=fourth,wire=lambda *a,**kw:Response(b'refused',403),at=after())
    report=m.basin_report(fifth)
    assert report['new_requests']==7 and report['cumulative_requests']==12
    assert len(report['attempts'])==7 and report['attempts'][-1]['status']==403
    assert report['production_weights_authorized'] is False and not report['exact_gauge_specific_boundary']
    record,_=m.read_capture(fifth)
    assert record['stop_reason']=='interrupted_or_host_closed'


def test_context_map_is_offline(prior,tmp_path):
    _,path=prior;root=tmp_path/'case_runtime'
    receipt=m.capture(root,path,wire=lambda *a,**kw:Response(b'{}',502),at=after())
    report=m.basin_report(receipt);out=tmp_path/'map.png';m.map_context(report,out)
    assert out.read_bytes().startswith(b'\x89PNG')


def test_final_array_representation_binds_amendment_eighth_request_and_no_retry(prior,tmp_path):
    _,path=prior;root=tmp_path/'case_runtime'
    first=m.capture(root,path,wire=lambda *a,**kw:Response(b'{}',502),at=after())
    schema={'id':'nldi-splitcatchment','inputs':{'lat':{},'lon':{},'upstream':{}}}
    second=m.capture(root,path,phase='process_schema',previous=first,
        wire=lambda *a,**kw:Response(m.canonical(schema)),at=after())
    third=m.capture(root,path,phase='process_execution',previous=second,wire=lambda *a,**kw:Response(b'{}',400),at=after())
    fourth=m.capture(root,path,phase='client_documentation',previous=third,wire=lambda *a,**kw:Response(b'docs'),at=after())
    fifth=m.capture(root,path,phase='official_blog',previous=fourth,wire=lambda *a,**kw:Response(b'refused',403),at=after())
    with pytest.raises(ValueError,match='explicit_array_amendment'):m.capture(root,path,
        phase='array_execution',previous=fifth,wire=lambda *a,**kw:pytest.fail('POST called'),at=after())
    amendment=m.prepare_array_amendment(root,fifth)
    calls=[]
    def wire(req,**kw):calls.append(req);return Response(b'{}',400)
    final=m.capture(root,path,phase='array_execution',previous=fifth,wire=wire,at=after())
    record,_=m.read_capture(final)
    assert record['new_requests']==8 and record['cumulative_requests']==13
    assert len(calls)==1 and calls[0].method=='POST'
    body=json.loads(calls[0].data)
    assert body==m.ARRAY_EXECUTION['control']
    assert body['inputs'][0]=={'id':'lat','type':'text/plain','value':'37.0443931'}
    assert body['inputs'][2]['value']=='true' and body['inputs'][3]['value']=='false'
    assert record['new_charged_bytes']<=m.MAX_BYTES
    assert json.loads(amendment.read_bytes())['parent']==m.identity(fifth)
    with pytest.raises(ValueError,match='namespace'):m.capture(root,path,
        phase='array_execution',previous=fifth,wire=wire,at=after())
    assert len(calls)==1
    amendment.write_text('{}')
    with pytest.raises(ValueError,match='identity'):m.read_capture(final)


@pytest.mark.parametrize('fault',[None,'wrong_catchment','unexpected_full_feature'])
def test_local_success_does_not_manufacture_full_boundary(prior,tmp_path,fault):
    from shapely.geometry import box,mapping
    _,path=prior;root=tmp_path/'case_runtime'
    first=m.capture(root,path,wire=lambda *a,**kw:Response(b'{}',502),at=after())
    schema={'id':'nldi-splitcatchment','inputs':{'lat':{},'lon':{},'upstream':{}}}
    second=m.capture(root,path,phase='process_schema',previous=first,
        wire=lambda *a,**kw:Response(m.canonical(schema)),at=after())
    third=m.capture(root,path,phase='process_execution',previous=second,wire=lambda *a,**kw:Response(b'{}',400),at=after())
    fourth=m.capture(root,path,phase='client_documentation',previous=third,wire=lambda *a,**kw:Response(b'docs'),at=after())
    fifth=m.capture(root,path,phase='official_blog',previous=fourth,wire=lambda *a,**kw:Response(b'refused',403),at=after())
    m.prepare_array_amendment(root,fifth)
    features=[{'id':'catchment','type':'Feature','properties':{'catchmentID':'wrong' if fault=='wrong_catchment' else '17682474'},
        'geometry':mapping(box(-122.09,37.03,-122.06,37.05))},
        {'id':'splitCatchment','type':'Feature','properties':{},
         'geometry':mapping(box(-122.073,37.044,-122.072,37.045))}]
    if fault=='unexpected_full_feature':features.append(dict(features[1],id='drainageBasin'))
    payload={'type':'FeatureCollection','features':features}
    final=m.capture(root,path,phase='array_execution',previous=fifth,
        wire=lambda *a,**kw:Response(m.canonical(payload)),at=after())
    if fault:
        with pytest.raises(ValueError):m.analyze_local_split(final)
        return
    result=m.analyze_local_split(final)
    assert result['registered_gauge_COMID_matches'] is True
    assert result['full_drainage_basin_feature_returned'] is False
    assert result['exact_full_boundary_qualified'] is False
    assert result['production_weights_authorized'] is False
    assert result['independent_flow_snapping_established'] is False
    assert result['diagnostic_composition']['components']==2
    assert result['diagnostic_composition']['qualified_as_exact_full_boundary'] is False
    context=m.basin_report(final)
    assert context['definition']=='unsplit_context_whole_local_catchment_included'
    assert context['local_split_geometry_recovered'] is True
    assert context['exact_full_boundary_qualified'] is False
