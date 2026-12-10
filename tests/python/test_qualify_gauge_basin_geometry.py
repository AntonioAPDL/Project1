"""Finite transport and geometry tests; no live network and no model fitting."""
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
sys.path.insert(0,str(Path(__file__).parents[2]/'scripts'))
import qualify_gauge_basin_geometry as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Unexpected network'))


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


def wire(data):
    FakeConnection.data=data;FakeConnection.requests=[];b=budget()
    return m.request_once(b,FakeConnection),b


def test_exact_plan_and_old_scientific_request_scope():
    p=m.plan()
    assert p['url']==m.URL and p['limits']['attempts']==1
    assert p['failed_prior_split_requests_retained'] and not p['source_adopted']
    assert not p['gauge_specific_boundary_qualified']


def test_actual_http_parser_counts_framing():
    result,b=wire(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n3\r\nabc\r\n0\r\n\r\n')
    assert result[0]==b'abc' and b['body']==13
    assert b['attempts']==1 and b['uncertain_body']==0
    assert FakeConnection.requests[0][0][1]==m.URL.split('api.water.usgs.gov')[1]


def test_http_error_body_is_preserved_not_redirected():
    result,b=wire(b'HTTP/1.1 502 Error\r\nContent-Length: 4\r\n\r\noops')
    assert result[0]==b'oops' and result[2]==502 and b['uncertain_body']==0
    assert len(FakeConnection.requests)==1


def test_redirect_body_is_preserved_without_follow():
    result,b=wire(b'HTTP/1.1 302 Moved\r\nLocation: https://example.com\r\nContent-Length: 3\r\n\r\nnew')
    assert result[0]==b'new' and result[2]==302 and len(FakeConnection.requests)==1


@pytest.mark.parametrize('data',[
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\nTransfer-Encoding: chunked\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\nContent-Length: 8\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nContent-Length: 3\r\n\r\nxzy',
    b'HTTP/1.1 200 OK\r\nContent-Length: 1048577\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\na'])
def test_failed_framing_has_no_second_attempt(data):
    FakeConnection.data=data;FakeConnection.requests=[];b=budget()
    with pytest.raises((ValueError,m.http.client.IncompleteRead)):m.request_once(b,FakeConnection)
    assert b['attempts']==1 and len(FakeConnection.requests)==1
    assert b['body']<=m.LIMITS['body_wire_bytes'] and b['header']<=m.LIMITS['header_bytes']


def test_second_attempt_and_expired_clock_refused():
    b=budget();b['attempts']=1
    with pytest.raises(ValueError,match='attempt'):m.request_once(b,FakeConnection)
    b=budget();b['deadline']=0
    with pytest.raises(ValueError,match='clock'):m.request_once(b,FakeConnection)


def test_connect_expiry_refuses_get_after_tls(monkeypatch):
    ticks=[0.0]
    monkeypatch.setattr(m.time,'monotonic',lambda:ticks[0])
    class SlowConnect(FakeConnection):
        requests=[]
        def connect(self):ticks[0]=2.0
    b=budget();b['deadline']=1.0
    with pytest.raises(ValueError,match='after connect'):m.request_once(b,SlowConnect)
    assert SlowConnect.requests==[] and b['attempts']==1
    assert b['uncertain_body']==m.LIMITS['body_wire_bytes']


def simulated_transport(raw,status=200,headers=None):
    def run(b):
        b['attempts']=1
        b['event']('request',method='GET',url=m.URL,body_wire_reservation=m.LIMITS['body_wire_bytes'],header_reservation=m.LIMITS['header_bytes'])
        b['event']('response_headers',url=m.URL,status=status,headers=headers or {})
        b['body']=len(raw)
        b['event']('wire_charge',part='body',observed_bytes=len(raw),uncertain_bytes=0)
        b['event']('request_settled',url=m.URL,cumulative_body_wire_bytes=b['body'],cumulative_header_bytes=0,uncertain_body_bytes=0,uncertain_header_bytes=0)
        return raw,headers or {},status
    return run


def context():return m.atlas.read(m.atlas.RUNTIME/'cfs_upstream_20261208_r01/basin_evidence.r03.json')


def payload(geometry=None):
    return dict(type='FeatureCollection',features=[dict(type='Feature',properties={},geometry=geometry or context()['geometry'])])


def test_unchanged_unsplit_is_never_certified_from_url():
    result=m.assess(json.dumps(payload()).encode(),200,{},context())
    assert result['identical_to_unsplit_geometry']
    assert not result['gauge_specific_boundary_qualified']
    assert result['url_parameter_is_not_proof_of_response_method']


@pytest.mark.parametrize('change',['empty','pagination','wrongcrs','invalid'])
def test_unqualified_geometry_fails(change):
    p=payload()
    if change=='empty':p['features']=[]
    elif change=='pagination':p['links']=[dict(rel='next',href=m.URL)]
    elif change=='wrongcrs':p['crs']={'type':'name','properties':{'name':'EPSG:4269'}}
    else:p['features'][0]['geometry']=dict(type='Polygon',coordinates=[[[-122,37],[-122.2,37.2],[-122.2,37],[-122,37.2],[-122,37]]])
    with pytest.raises(ValueError):m.assess(json.dumps(p).encode(),200,{},context())


def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(m.resources,'ROOT',tmp_path)
    monkeypatch.setattr(m.resources,'packet_lock',nullcontext)
    monkeypatch.setattr(m.resources,'guard',lambda *a,**k:None)
    p=m.plan();pp=tmp_path/'plan.json';pp.write_bytes(m.atlas.encoded(p))
    a=dict(kind=m.KIND,root_review_approved=True,plan=m.atlas.identity(pp),source_bindings=m.sources(),limits=m.LIMITS,
        output=str(tmp_path/'geography'),expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat())
    ap=tmp_path/'auth.json';ap.write_bytes(m.atlas.encoded(a))
    return pp,ap,tmp_path/'geography'


def test_full_response_survives_http_or_json_failure(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch)
    result=m.execute(pp,ap,simulated_transport(b'not json',502))
    assert result['status']=='HOLD' and result['full_native_response_retained']
    assert gzip.decompress((out/'response.json.gz').read_bytes())==b'not json'
    with pytest.raises(ValueError,match='no retry'):m.execute(pp,ap,lambda b:pytest.fail('second GET'))


def test_large_gzip_held_without_scientific_interpretation(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch);raw=os.urandom(500000)
    monkeypatch.setattr(m,'assess',lambda *a:pytest.fail('Unretained native data interpreted'))
    result=m.execute(pp,ap,simulated_transport(raw))
    assert result['status']=='HOLD' and not result['full_native_response_retained']
    assert result['native_body_bytes']==500000 and (out/'response.prefix.bin').stat().st_size==4096


def test_native_is_retained_before_geometry_interpretation(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch);raw=json.dumps(payload()).encode()
    original=m.assess
    def inspect(*args):
        assert gzip.decompress((out/'response.json.gz').read_bytes())==raw
        return original(*args)
    monkeypatch.setattr(m,'assess',inspect)
    result=m.execute(pp,ap,simulated_transport(raw))
    assert result['status']=='CURRENT_GEOMETRY_DIAGNOSTIC_CAPTURED_PHYSICAL_QUALIFICATION_HELD'
    assert not result['gauge_specific_boundary_qualified']


def test_resource_refusal_precedes_output_and_request(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch)
    def refuse(*args,**kwargs):raise ValueError('Resource hold')
    monkeypatch.setattr(m.resources,'guard',refuse)
    with pytest.raises(ValueError,match='Resource hold'):m.execute(pp,ap,lambda b:pytest.fail('Premature HTTP'))
    assert not out.exists()


def test_independent_ledger_reconciles_charges_and_memory(tmp_path):
    events=[];b=budget();b['event']=lambda event,**kw:events.append(dict(event=event,**kw))
    simulated_transport(b'abc')(b)
    p=tmp_path/'requests.jsonl';p.write_bytes(b''.join(m.atlas.encoded(e) for e in events))
    assert m.replay_ledger(p)['costs']==dict(attempts=1,body=3,header=0,uncertain_body=0,uncertain_header=0)
    events[-1]['cumulative_body_wire_bytes']=4;p.write_bytes(b''.join(m.atlas.encoded(e) for e in events))
    with pytest.raises(ValueError,match='settlement differs'):m.replay_ledger(p)


def test_open_or_partial_durable_ledger_does_not_settle(tmp_path):
    p=tmp_path/'requests.jsonl'
    p.write_bytes(m.atlas.encoded(dict(event='request',method='GET',url=m.URL,body_wire_reservation=m.LIMITS['body_wire_bytes'],header_reservation=m.LIMITS['header_bytes'])))
    with pytest.raises(ValueError,match='remains open'):m.replay_ledger(p)
    p.write_bytes(p.read_bytes()+b'{')
    with pytest.raises(ValueError,match='Incomplete'):m.replay_ledger(p)


def test_missing_durable_request_for_native_response_holds(tmp_path,monkeypatch):
    pp,ap,out=setup(tmp_path,monkeypatch);raw=json.dumps(payload()).encode()
    result=m.execute(pp,ap,lambda b:(raw,{},200))
    assert result['status']=='HOLD' and 'durable request' in result['accounting_error']
    assert result['unsettled_cap_exposure']['body']==m.LIMITS['body_wire_bytes']
