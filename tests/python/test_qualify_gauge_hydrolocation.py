"""Offline qualification of one diagnostic; the split POST is never executed."""
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
import gzip
import io
import json
import os
from pathlib import Path
import socket
import sys
import time

import pytest
sys.path.insert(0,str(Path(__file__).parents[2]/'scripts'))
import qualify_gauge_hydrolocation as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Unexpected live network'))


def station():return m.atlas.read(m.atlas.RUNTIME/'cfs_fixed_soil_20261208_r01/geography_sources/site.response')


def payload():
    return dict(type='FeatureCollection',features=[
        dict(type='Feature',geometry=dict(type='Point',coordinates=[-122.072464,37.0443931]),
             properties=dict(source='provided',type='point')),
        dict(type='Feature',geometry=dict(type='Point',coordinates=[-122.07245,37.04439]),
             properties=dict(source='indexed',type='hydrolocation',comid=17682474,reachcode='18060015000026',measure=10.5))])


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
        r=self.response_class(FakeSocket(self.data));r.begin();return r
    def close(self):pass


def transport(raw,status=200):
    def run(b):
        b['attempts']=1;b['event']('request',method='GET',url=m.URL,
            body_wire_reservation=m.LIMITS['body_wire_bytes'],header_reservation=m.LIMITS['header_bytes'])
        b['event']('response_headers',url=m.URL,status=status,headers={})
        b['body']=len(raw);b['event']('wire_charge',part='body',observed_bytes=len(raw),uncertain_bytes=0)
        b['event']('request_settled',url=m.URL,cumulative_body_wire_bytes=len(raw),cumulative_header_bytes=0,uncertain_body_bytes=0,uncertain_header_bytes=0)
        return raw,{},status
    return run


def setup(tmp_path,monkeypatch):
    old=m.prior()
    monkeypatch.setattr(m,'prior',lambda:old)
    monkeypatch.setattr(m.resources,'ROOT',tmp_path)
    monkeypatch.setattr(m.resources,'packet_lock',nullcontext)
    monkeypatch.setattr(m.resources,'guard',lambda *a,**k:None)
    (tmp_path/'geography').mkdir()
    (tmp_path/'resource.authorization.r03.json').write_text('{}')
    p=m.plan();pp=tmp_path/'plan.json';pp.write_bytes(m.atlas.encoded(p))
    a=dict(kind=m.KIND,root_review_approved=True,plan=m.atlas.identity(pp),source_bindings=m.sources(),
        limits=m.LIMITS,output=p['output'],resource_authorization=m.atlas.identity(p['resource_authorization']),
        expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat(),**m.FLAGS)
    ap=tmp_path/'authorization.json';ap.write_bytes(m.atlas.encoded(a))
    return pp,ap,tmp_path/'geography/hydrolocation_r01'


def test_plan_preserves_original_exposure_and_exact_scope():
    p=m.plan()
    assert p['prior']['costs']==dict(attempts=1,body=190,header=894,uncertain_body=0,uncertain_header=0)
    assert p['limits']['body_wire_bytes']==65536 and p['limits']['retained_bytes']==98304
    assert p['second_request'] is False and not p['snapped_point_split_post_authorized']


def test_consistent_two_points_is_never_basin_qualification():
    a=m.assess(json.dumps(payload()).encode(),200,{},station())
    assert a['current_network_link_consistency'] and a['geodesic_displacement_m']<2
    assert not a['gauge_specific_boundary_qualified'] and not a['source_adopted']
    prospective=a['prospective_only_split_post']
    assert prospective['execute_authorized'] is False
    inputs={row['id']:row['value'] for row in prospective['inputs']}
    assert inputs['upstream']=='true' and inputs['simplified']=='false'


@pytest.mark.parametrize('change',['wrong_comid','quoted_comid','float_comid','wrong_reachcode','quoted_measure','different_provided','duplicate_role','nan','measure','pagination','crs','missing'])
def test_invalid_or_unmatched_hydrolocations_hold(change):
    p=payload();f=p['features'][1]
    if change=='wrong_comid':f['properties']['comid']=17684066
    elif change=='quoted_comid':f['properties']['comid']='17682474'
    elif change=='float_comid':f['properties']['comid']=17682474.0
    elif change=='wrong_reachcode':f['properties']['reachcode']='other'
    elif change=='quoted_measure':f['properties']['measure']='10.5'
    elif change=='different_provided':p['features'][0]['geometry']['coordinates'][0]+=0.001
    elif change=='duplicate_role':f['properties']['source']='provided'
    elif change=='nan':f['geometry']['coordinates'][0]=float('nan')
    elif change=='measure':f['properties']['measure']=101
    elif change=='pagination':p['links']=[dict(rel='next',href=m.URL)]
    elif change=='crs':p['crs']=dict(type='name',properties=dict(name='EPSG:4269'))
    else:p['features'].pop()
    with pytest.raises(ValueError):m.assess(json.dumps(p).encode(),200,{},station())


def test_large_displacement_is_reported_without_qualifying_or_authorizing_post():
    p=payload();p['features'][1]['geometry']['coordinates'][0]+=0.1
    a=m.assess(json.dumps(p).encode(),200,{},station())
    assert a['geodesic_displacement_m']>5000
    assert a['no_distance_or_measure_threshold_used_for_physical_qualification']
    assert not a['gauge_specific_boundary_qualified'] and not a['prospective_only_split_post']['execute_authorized']


def test_exact_http_path_and_framing_counted():
    FakeConnection.data=b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n3\r\nabc\r\n0\r\n\r\n'
    FakeConnection.requests=[];b=budget();r=m.request_once(b,FakeConnection)
    assert r[0]==b'abc' and b['body']==13 and b['uncertain_body']==0
    assert FakeConnection.requests[0][0]==('GET',m.URL.split('api.water.usgs.gov')[1])
    with pytest.raises(ValueError):m.request_once(b,FakeConnection)


def test_deadline_after_tls_prevents_get(monkeypatch):
    ticks=[0.0];monkeypatch.setattr(m.time,'monotonic',lambda:ticks[0])
    class Slow(FakeConnection):
        requests=[]
        def connect(self):ticks[0]=2.0
    b=budget();b['deadline']=1.0
    with pytest.raises(ValueError,match='after connect'):m.request_once(b,Slow)
    assert Slow.requests==[] and b['uncertain_body']==65536


@pytest.mark.parametrize('data',[
    b'HTTP/1.1 200 OK\r\nContent-Length: 65537\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\nTransfer-Encoding: chunked\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\na'])
def test_cap_ambiguity_and_truncation_refuse_without_retry(data):
    FakeConnection.data=data;FakeConnection.requests=[];b=budget()
    with pytest.raises((ValueError,m.http.client.IncompleteRead)):m.request_once(b,FakeConnection)
    assert len(FakeConnection.requests)==1 and b['attempts']==1


def test_exclusive_success_retains_native_first_and_composes_old_costs(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch);raw=json.dumps(payload()).encode();old=m.assess
    def inspect(*a):
        assert gzip.decompress((out/'response.json.gz').read_bytes())==raw
        return old(*a)
    monkeypatch.setattr(m,'assess',inspect)
    r=m.execute(pp,ap,transport(raw))
    assert r['status']=='CURRENT_HYDROLOCATION_CAPTURED_ALL_SOURCE_GATES_HELD'
    assert r['composite_december10_exposure']['attempts']==2
    assert r['composite_december10_exposure']['body']==190+len(raw)
    assert r['composite_december10_exposure']['header']==894
    assert not r['snapped_point_split_post_authorized']
    with pytest.raises(ValueError,match='Exclusive'):m.execute(pp,ap,lambda b:pytest.fail('Second GET'))


def test_http_error_body_retained(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch)
    r=m.execute(pp,ap,transport(b'problem',502))
    assert r['status']=='HOLD' and gzip.decompress((out/'response.json.gz').read_bytes())==b'problem'


def test_large_incompressible_body_is_not_interpreted(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch)
    monkeypatch.setattr(m,'assess',lambda *a:pytest.fail('Unretained native body interpreted'))
    r=m.execute(pp,ap,transport(os.urandom(60000)))
    assert r['status']=='HOLD' and not r['full_native_response_retained']
    assert (out/'response.prefix.bin').stat().st_size==4096


def test_resource_refusal_before_output_or_http(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch)
    def refuse(*a,**k):raise ValueError('Resource hold')
    monkeypatch.setattr(m.resources,'guard',refuse)
    with pytest.raises(ValueError,match='Resource hold'):m.execute(pp,ap,lambda b:pytest.fail('Premature HTTP'))
    assert not out.exists()


def test_bad_authority_flag_before_http(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch);a=json.loads(ap.read_text())
    a['snapped_point_split_post_authorized']=True;ap.write_text(json.dumps(a))
    with pytest.raises(ValueError,match='approval'):m.execute(pp,ap,lambda b:pytest.fail('Premature HTTP'))


def test_missing_durable_request_retains_full_composite_exposure(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch)
    r=m.execute(pp,ap,lambda b:(b'problem',{},502))
    assert r['status']=='HOLD' and r['unsettled_cap_exposure']['body']==65536
    assert r['composite_december10_exposure']['body']==65726
    assert r['composite_december10_exposure']['header']==17278


def test_ledger_settlement_mismatch_or_open_request_refused(tmp_path):
    b=budget();transport(b'abc')(b);p=tmp_path/'ledger.jsonl'
    p.write_bytes(b''.join(m.atlas.encoded(row) for row in b['events']))
    assert m.replay_ledger(p)['costs']['body']==3
    rows=b['events'];rows[-1]['cumulative_body_wire_bytes']=4
    p.write_bytes(b''.join(m.atlas.encoded(row) for row in rows))
    with pytest.raises(ValueError,match='settlement differs'):m.replay_ledger(p)
    p.write_bytes(m.atlas.encoded(rows[0]))
    with pytest.raises(ValueError,match='remains open'):m.replay_ledger(p)
