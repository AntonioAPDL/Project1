"""Offline tests of bounded indexed POST and independently replayed geometry."""
from contextlib import nullcontext
from datetime import datetime,timedelta,timezone
import gzip
import io
import json
import os
from pathlib import Path
import socket
import sys
import time

import pytest
from shapely.geometry import box,mapping,MultiPolygon
sys.path.insert(0,str(Path(__file__).parents[2]/'scripts'))
import qualify_indexed_gauge_basin as m
import replay_indexed_gauge_basin as replay
import qualify_retained_indexed_basin as retained
import assess_current_gauge_basin_context as context_acceptance


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Unexpected live network'))


def payload(split=False):
    features=[dict(type='Feature',id='catchment',properties=dict(catchmentID=17682474),
        geometry=mapping(box(-122.08,37.04,-122.06,37.06))),
        dict(type='Feature',id='drainageBasin',properties={},
        geometry=mapping(box(-122.08,37.04,-122.06,37.10)))]
    if split:
        features.append(dict(type='Feature',id='splitCatchment',properties={},
            geometry=mapping(box(-122.08,37.045,-122.06,37.06))))
    return dict(type='FeatureCollection',features=features)


def atlas():return json.loads((m.OLD/'atlas/audit.json').read_bytes())
def context():return dict(geometry=mapping(box(-122.08,37.04,-122.06,37.11)))
def assess(p):return m.assess(json.dumps(p).encode(),200,{},context(),atlas())


def budget():
    events=[]
    return dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0,
        deadline=time.monotonic()+120,event=lambda event,**kw:events.append(dict(event=event,**kw)),events=events)


class FakeSocket:
    def __init__(self,data):self.data=data
    def makefile(self,mode,buffering=0):return io.BytesIO(self.data)
    def settimeout(self,value):pass


class FakeConnection:
    data=b'';requests=[]
    def __init__(self,*a,**k):pass
    def request(self,*a,**k):self.requests.append((a,k))
    def getresponse(self):
        response=self.response_class(FakeSocket(self.data));response.begin();return response
    def close(self):pass


def transport(raw,status=200,headers=None):
    def run(b):
        b['attempts']=1
        b['event']('request',method='POST',url=m.URL,
            request_body_sha256=m.hashlib.sha256(m.REQUEST).hexdigest(),request_body_bytes=len(m.REQUEST),
            body_wire_reservation=m.LIMITS['body_wire_bytes'],header_reservation=m.LIMITS['header_bytes'])
        b['event']('response_headers',url=m.URL,status=status,headers=headers or {})
        b['body']=len(raw);b['event']('wire_charge',part='body',observed_bytes=len(raw),uncertain_bytes=0)
        b['event']('request_settled',url=m.URL,cumulative_body_wire_bytes=len(raw),
            cumulative_header_bytes=0,uncertain_body_bytes=0,uncertain_header_bytes=0)
        return raw,headers or {},status
    return run


def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'ROOT',tmp_path)
    monkeypatch.setattr(m.resources,'packet_lock',nullcontext)
    monkeypatch.setattr(m.resources,'guard',lambda *a,**k:None)
    p=m.plan();pp=tmp_path/'plan.json';pp.write_bytes(m.atlas.encoded(p))
    ap=tmp_path/'authority.json';ap.write_bytes(m.atlas.encoded(m.make_authority(pp)))
    return pp,ap,tmp_path/'geography/indexed_split_r01'


def test_plan_binds_exact_indexed_point_complete_inputs_and_old_costs():
    p=m.plan();request=json.loads(p['request_body_utf8'])
    assert request['inputs']==m.INPUTS and all(type(x['value']) is str for x in request['inputs'])
    assert p['prior']['costs']==dict(attempts=2,body=916,header=1776,uncertain_body=0,uncertain_header=0)
    assert p['method']=='POST' and p['limits']['attempts']==1
    assert p['retries'] is p['asynchronous_followup'] is False


def test_full_response_with_optional_split_absent_is_valid_current_diagnostic():
    a=assess(payload())
    assert a['optional_split_returned'] is False
    assert a['decomposition']['status']=='NOT_EVALUABLE_OPTIONAL_LOCAL_SPLIT_ABSENT'
    assert len(a['retained_atlas_comparison'])==81 and a['selected_product_cell'] is None
    assert a['upstream_outside_local_km2']>0 and a['indexed_point_covered']
    assert not a['gauge_specific_boundary_qualified'] and not a['source_adopted']


def test_optional_split_decomposition_is_explicitly_unmatched_edition_diagnostic():
    a=assess(payload(True))
    assert a['decomposition']['status']=='DIAGNOSTIC_DIFFERENT_CAPTURE_EDITION_UNPROVEN'
    assert not a['decomposition']['exact_identity_asserted']


def test_legitimate_multipart_is_reported_without_arbitrary_rejection():
    p=payload()
    p['features'][1]['geometry']=mapping(MultiPolygon([
        box(-122.08,37.04,-122.06,37.10),box(-122.12,37.12,-122.11,37.13)]))
    a=assess(p)
    assert a['geometry']['drainageBasin']['parts']==2
    assert a['precision']['geometry_repaired'] is False


@pytest.mark.parametrize('change',['missing_full','missing_local','duplicate','unknown_role','local_only',
    'wrong_comid','float_comid','wrong_crs','reversed_coordinates','invalid','no_upstream','pagination'])
def test_malformed_or_inadequate_native_results_hold(change):
    p=payload()
    if change=='missing_full':p['features'].pop()
    elif change=='missing_local':p['features'].pop(0)
    elif change=='duplicate':p['features'].append(p['features'][0])
    elif change=='unknown_role':p['features'][1]['id']='basin'
    elif change=='local_only':p['features'][1]['id']='splitCatchment'
    elif change=='wrong_comid':p['features'][0]['properties']['catchmentID']=17684066
    elif change=='float_comid':p['features'][0]['properties']['catchmentID']=17682474.0
    elif change=='wrong_crs':p['crs']=dict(type='name',properties=dict(name='EPSG:4269'))
    elif change=='reversed_coordinates':p['features'][1]['geometry']=mapping(box(37.04,-122.08,37.10,-122.06))
    elif change=='invalid':p['features'][1]['geometry']=dict(type='Polygon',coordinates=[[
        [-122.08,37.04],[-122.06,37.10],[-122.08,37.10],[-122.06,37.04],[-122.08,37.04]]])
    elif change=='no_upstream':p['features'][1]['geometry']=p['features'][0]['geometry']
    elif change=='pagination':p['links']=[dict(rel='next',href=m.URL)]
    with pytest.raises(ValueError):assess(p)


def test_exact_post_bytes_and_chunk_framing_accounted_once():
    FakeConnection.data=b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n3\r\nabc\r\n0\r\n\r\n'
    FakeConnection.requests=[];b=budget();raw,headers,status=m.request_once(b,FakeConnection)
    assert raw==b'abc' and b['body']==13 and b['uncertain_body']==0
    args,kwargs=FakeConnection.requests[0]
    assert args==('POST',m.URL.split('api.water.usgs.gov')[1]) and kwargs['body']==m.REQUEST
    assert kwargs['headers']['Content-Type']=='application/json'
    with pytest.raises(ValueError):m.request_once(b,FakeConnection)


@pytest.mark.parametrize('raw',[
    b'HTTP/1.1 200 OK\r\nContent-Length: 1048577\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\nTransfer-Encoding: chunked\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\na'])
def test_wire_caps_ambiguous_framing_truncation_do_not_retry(raw):
    FakeConnection.data=raw;FakeConnection.requests=[];b=budget()
    with pytest.raises((ValueError,m.http.client.IncompleteRead)):m.request_once(b,FakeConnection)
    assert len(FakeConnection.requests)==1 and b['attempts']==1
    assert b['body']==m.LIMITS['body_wire_bytes']


def test_deadline_after_connection_prevents_post(monkeypatch):
    ticks=[0.0];monkeypatch.setattr(m.time,'monotonic',lambda:ticks[0])
    class Slow(FakeConnection):
        requests=[]
        def connect(self):ticks[0]=2.0
    b=budget();b['deadline']=1.0
    with pytest.raises(ValueError,match='after connect'):m.request_once(b,Slow)
    assert Slow.requests==[]


@pytest.mark.parametrize('split',[False,True])
def test_execute_preserves_native_before_assessment_and_independent_replay(tmp_path,monkeypatch,split):
    pp,ap,out=setup(tmp_path,monkeypatch);raw=json.dumps(payload(split)).encode();old=m.assess
    def inspect(*a):
        assert gzip.decompress((out/'response.json.gz').read_bytes())==raw
        return old(*a)
    monkeypatch.setattr(m,'assess',inspect)
    r=m.execute(pp,ap,transport(raw))
    assert r['status'].startswith('CURRENT_FULL_BASIN') and r['composite_december10_exposure']['attempts']==3
    independent=replay.replay(out/'receipt.json')
    assert independent['status']=='PASS' and independent['atlas_cells']==81
    with pytest.raises(ValueError,match='Exclusive'):m.execute(pp,ap,lambda b:pytest.fail('Repeated POST'))


def test_partial_native_result_is_preserved_with_scientific_hold(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch);p=payload();p['features'][1]['id']='splitCatchment'
    raw=json.dumps(p).encode();r=m.execute(pp,ap,transport(raw))
    assert r['status']=='HOLD' and gzip.decompress((out/'response.json.gz').read_bytes())==raw
    a=replay.replay(out/'receipt.json')
    assert a['status']=='PASS' and a['scientific_scope']=='CAPTURE_AND_COST_REPLAY_ONLY_SCIENTIFIC_RESULT_HELD'


def test_http_error_native_body_retained(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch)
    r=m.execute(pp,ap,transport(b'problem',502))
    assert r['status']=='HOLD' and gzip.decompress((out/'response.json.gz').read_bytes())==b'problem'
    assert replay.replay(out/'receipt.json')['status']=='PASS'


def test_retention_refusal_prevents_interpretation(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch)
    monkeypatch.setattr(m,'assess',lambda *a:pytest.fail('Unretained scientific response interpreted'))
    r=m.execute(pp,ap,transport(os.urandom(m.MAX_GZIP+10000)))
    assert r['status']=='HOLD' and not r['full_native_response_retained']
    assert (out/'response.prefix.bin').stat().st_size==4096


def test_resource_refusal_before_output_or_request(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch)
    def refuse(*a,**k):raise ValueError('Resource hold')
    monkeypatch.setattr(m.resources,'guard',refuse)
    with pytest.raises(ValueError,match='Resource hold'):m.execute(pp,ap,lambda b:pytest.fail('Premature POST'))
    assert not out.exists()


def test_expired_and_changed_authority_refuse_before_request(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch);a=json.loads(ap.read_bytes())
    a['expires_utc']=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
    ap.write_bytes(m.atlas.encoded(a))
    with pytest.raises(ValueError,match='expired'):m.execute(pp,ap,lambda b:pytest.fail('Expired POST'))
    a['expires_utc']=(datetime.now(timezone.utc)+timedelta(minutes=1)).isoformat();a['source_adopted']=True
    ap.write_bytes(m.atlas.encoded(a))
    with pytest.raises(ValueError,match='approval'):m.execute(pp,ap,lambda b:pytest.fail('Changed POST'))


def test_missing_durable_request_keeps_full_composite_exposure(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch)
    r=m.execute(pp,ap,lambda b:(b'problem',{},502))
    assert r['status']=='HOLD' and r['unsettled_cap_exposure']['body']==1024**2
    assert r['composite_december10_exposure']['attempts']==3
    assert r['composite_december10_exposure']['body']==916+1024**2


def test_independent_replay_detects_modified_overlay(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch)
    r=m.execute(pp,ap,transport(json.dumps(payload()).encode()))
    r['assessment']['retained_atlas_comparison'][0]['basin_intersection_km2']+=1
    (out/'receipt.json').write_bytes(m.atlas.encoded(r))
    with pytest.raises(ValueError,match='overlay differs'):replay.replay(out/'receipt.json')


def job_headers(raw):
    return {'Location':'https://api.water.usgs.gov/nldi/pygeoapi/jobs/4b6ceb12-f4ec-11f1-b9df-d1c073c19f49',
        'Preference-Applied':'wait','Content-Type':'application/json','Content-Length':str(len(raw))}


@pytest.mark.parametrize('change',['foreign','relative','bad_uuid','extra_path','query','202','302',
    'missing_wait','wrong_length','missing_payload','local_only'])
def test_offline_metadata_exception_remains_narrow(change):
    raw=json.dumps(payload()).encode();h=job_headers(raw);status=200
    if change=='foreign':h['Location']=h['Location'].replace('api.water.usgs.gov','example.com')
    elif change=='relative':h['Location']=h['Location'].split('api.water.usgs.gov')[1]
    elif change=='bad_uuid':h['Location']=h['Location'].rsplit('/',1)[0]+'/not-a-job'
    elif change=='extra_path':h['Location']+='/results'
    elif change=='query':h['Location']+='?f=json'
    elif change in ('202','302'):status=int(change)
    elif change=='missing_wait':h.pop('Preference-Applied')
    elif change=='wrong_length':h['Content-Length']='1'
    elif change=='missing_payload':raw=b'{}';h=job_headers(raw)
    elif change=='local_only':
        p=payload();p['features'][1]['id']='splitCatchment';raw=json.dumps(p).encode();h=job_headers(raw)
    with pytest.raises(ValueError):retained.metadata(h,status,raw)


def test_offline_http200_job_metadata_qualification_preserves_hold_and_replays_independently(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch);raw=json.dumps(payload()).encode()
    r=m.execute(pp,ap,transport(raw,headers=job_headers(raw)))
    assert r['status']=='HOLD' and r['error']['message'].startswith('Unsuccessful')
    receipt_hash=m.identity(out/'receipt.json')
    q=retained.qualify(out/'receipt.json');qp=out/'offline_qualification.json'
    qp.write_bytes(m.atlas.encoded(q))
    assert q['original_status_preserved']=='HOLD' and q['additional_network_requests']==0
    monkeypatch.setattr(m,'assess',lambda *a:pytest.fail('Independent replay called producer assessment'))
    a=retained.independent_replay(qp)
    assert a['status']=='PASS' and a['atlas_cells']==81
    assert m.identity(out/'receipt.json')==receipt_hash


def test_offline_qualification_mutated_geometry_fails_independent_replay(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch);raw=json.dumps(payload()).encode()
    m.execute(pp,ap,transport(raw,headers=job_headers(raw)))
    q=retained.qualify(out/'receipt.json');q['assessment']['geometry']['drainageBasin']['geodesic_area_km2']+=1
    qp=out/'offline_qualification.json';qp.write_bytes(m.atlas.encoded(q))
    with pytest.raises(ValueError,match='areas differ'):retained.independent_replay(qp)


def test_current_context_acceptance_does_not_promote_exact_trim_or_product_mapping(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch);raw=json.dumps(payload()).encode()
    m.execute(pp,ap,transport(raw,headers=job_headers(raw)))
    q=retained.qualify(out/'receipt.json');qp=out/'offline_qualification.json';qp.write_bytes(m.atlas.encoded(q))
    independent=retained.independent_replay(qp);rp=out/'independent.json';rp.write_bytes(m.atlas.encoded(independent))
    a=context_acceptance.assess(qp,rp)
    assert a['accepted_current_gauge_associated_upstream_context'] is True
    assert a['exact_point_trim_identity_proven'] is a['historical_production_mapping_certified'] is False
    assert a['production_weights_authorized'] is False and a['selected_glofas_cell'] is None
    assert len(a['known_retained_routing_footprint_diagnostics'])==2
    assert all(c['production_contributing_basin_recovered'] is False for c in a['known_retained_routing_footprint_diagnostics'])
    independent['status']='HOLD';rp.write_bytes(m.atlas.encoded(independent))
    with pytest.raises(ValueError,match='Actual independent replay'):context_acceptance.assess(qp,rp)
