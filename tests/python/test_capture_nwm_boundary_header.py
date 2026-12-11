"""Synthetic root attributes and two-request orchestration; never network."""
from contextlib import nullcontext
from copy import deepcopy
from datetime import datetime, timezone
import importlib.util
import http.client
import io
import json
from pathlib import Path
import socket
import ssl
import sys
from types import SimpleNamespace

import h5py
import numpy as np
import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import capture_nwm_boundary_header as m


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('No network in boundary fixtures'))
    monkeypatch.setattr(socket,'create_connection',lambda *a,**k:pytest.fail('No network in boundary fixtures'))


def native_body(**changes):
    attrs=dict(NWM_version_number='v2.1',code_version='fixture-code',model_configuration='medium_range',
        model_output_type='channel_rt',ensemble_member_number='1',
        model_initialization_time='2022-06-02_12:00:00',model_output_valid_time='2022-06-03_00:00:00')
    attrs.update(changes)
    buf=io.BytesIO()
    with h5py.File(buf,'w') as h:
        for k,v in attrs.items():
            if v is not None:h.attrs[k]=v
    raw=buf.getvalue();assert len(raw)<65536
    return raw+b'\0'*(65536-len(raw))


def test_root_version_is_observed_without_calendar_assignment():
    attrs=m.decode_root(native_body(NWM_version_number='v2.2'),65536)
    assert attrs['NWM_version_number']=='v2.2'
    assert m.decode_root(native_body(NWM_version_number='v3.0'),65536)['NWM_version_number']=='v3.0'


def test_native_integer_member_is_supported_without_accepting_float_or_boolean():
    assert m.decode_root(native_body(ensemble_member_number=1),65536)['ensemble_member_number']=='1'
    for value in (True,1.0):
        with pytest.raises(ValueError):m.decode_root(native_body(ensemble_member_number=value),65536)


@pytest.mark.parametrize('changes', [dict(NWM_version_number=None),dict(NWM_version_number='UNKNOWN'),
    dict(ensemble_member_number='7'),dict(model_configuration='short_range'),
    dict(model_output_valid_time='2022-06-03_01:00:00')])
def test_wrong_or_missing_native_metadata_is_held(changes):
    with pytest.raises((ValueError,KeyError)):m.decode_root(native_body(**changes),65536)


def test_prefix_never_zero_fills_or_requests_more_bytes():
    reader=m.PrefixFile(b'1234',1000000)
    assert reader.read(4)==b'1234'
    with pytest.raises(ValueError,match='outside'):reader.read(1)
    reader.seek(-1,2)
    with pytest.raises(ValueError,match='outside'):reader.read(1)


@pytest.fixture
def harness(tmp_path,monkeypatch):
    old=m.load(m.TRANSPORT,m.TRANSPORT_SHA,'_boundary_fixture_transport')
    out=tmp_path/'nwm/boundary_r01'
    plan=dict(proposal=dict(path=str(tmp_path/'proposal.json')),selected=dict(issue='2022-06-02',
        cycle_utc=12,member=1,lead_hours=12,url=m.proposal.URL),sources={'unit_fixture':True})
    authority=dict(scientific_requests_authorized=2,root_review_approved=True)
    planpath=tmp_path/'plan.json';planpath.write_text(json.dumps(plan))
    authpath=tmp_path/'authority.json';authpath.write_text(json.dumps(authority))
    monkeypatch.setattr(m,'make_plan',lambda p:plan)
    monkeypatch.setattr(m,'make_authority',lambda p:authority)
    monkeypatch.setattr(m,'ROOT',tmp_path)
    monkeypatch.setattr(m,'OUTPUT',out)
    class Clock(datetime):
        @classmethod
        def now(cls,tz=None):return datetime(2026,12,11,5,tzinfo=timezone.utc)
    monkeypatch.setattr(m,'datetime',Clock)
    monkeypatch.setattr(m.resource,'getrusage',lambda *args:SimpleNamespace(ru_maxrss=100000))
    def measure(path):
        return dict(logical_bytes=sum(p.stat().st_size for p in Path(path).rglob('*') if p.is_file()))
    shared=SimpleNamespace(packet_lock=nullcontext,guard=lambda *a,**k:dict(free_required=0),measure=measure)
    monkeypatch.setattr(m,'load',lambda path,sha,name:shared if path==m.RESOURCES else old)
    calls=[]
    def send(task,budget):
        count=0 if task['method']=='HEAD' else 65536
        n=budget.reserve(task,count);calls.append(task)
        meta={'Content-Length':'65536','Accept-Ranges':'bytes','ETag':'"'+'a'*32+'"',
            'x-goog-generation':'1234','Last-Modified':'Thu, 02 Jun 2022 17:00:00 GMT',
            'Location':None,'Retry-After':None,'Content-Encoding':None,'Transfer-Encoding':None}
        body= None if task['method']=='HEAD' else native_body()
        code=200 if body is None else 206
        hraw=(f'HTTP/1.1 {code} Fixture\r\nContent-Length: 65536\r\n\r\n').encode()
        hr=old.put_raw(budget.root,f'{n:03d}.headers.bin',hraw,budget.persist_guard)
        br=old.put_raw(budget.root,f'{n:03d}.body.bin',body,budget.persist_guard) if body is not None else None
        budget.costs['body']+=count;budget.costs['header']+=len(hraw)
        budget.event('settled',request_id=n,body=count,header=len(hraw),uncertain_body=0,
            uncertain_header=0,headers_complete=True,complete=True,header_ref=hr,body_ref=br,failure=None)
        return dict(task=task,headers=meta,header=hr,body=br,complete=True,status=code,error=None)
    return planpath,authpath,out,calls,send


def test_two_request_orchestration_preserves_false_acceptance_and_durable_ledger(harness):
    plan,authority,out,calls,send=harness
    result=m.execute(plan,authority,send)
    assert [x['method'] for x in calls]==['HEAD','GET']
    assert calls[1]['range']=='bytes=0-65535' and calls[1]['generation']=='1234'
    assert calls[1]['etag']=='"'+'a'*32+'"'
    assert result['status']=='ROOT_ATTRIBUTES_CAPTURED_SOURCE_HELD'
    assert result['native_root_attributes']['NWM_version_number']=='v2.1'
    assert result['costs']['attempts']==2 and result['costs']['body']==65536
    assert result['scientific_requests_authorized']==result['scientific_requests_started']==2
    assert result['accepted_for_model_inputs'] is result['historical_publication_certified'] is False
    assert result['actual_feature_arrays_read']==0 and (out/'started.json').is_file()
    assert result['accounting_status']=='SETTLED_LEDGER_REPLAYED'
    with pytest.raises(ValueError,match='Single-use'):m.execute(plan,authority,send)
    assert len(calls)==2


def test_missing_prefix_metadata_closes_hold_without_third_request(harness,monkeypatch):
    plan,authority,out,calls,send=harness
    def refuse(*args):raise ValueError('Required native bytes lie outside prefix')
    monkeypatch.setattr(m,'decode_root',refuse)
    result=m.execute(plan,authority,send)
    assert result['status']=='HOLD' and len(calls)==2 and result['costs']['body']==65536
    assert (out/'receipt.json').is_file() and result['native_root_attributes'] is None


def test_failed_head_does_not_admit_the_range(harness):
    plan,authority,out,calls,send=harness
    def fail(task,budget):
        row=send(task,budget);row['complete']=False;row['error']='fictional HEAD failure';return row
    result=m.execute(plan,authority,fail)
    assert result['status']=='HOLD' and len(calls)==1
    assert result['costs']['body']==0 and result['parent'] is None


def test_changed_root_authority_refuses_before_output(harness,monkeypatch):
    plan,authority,out,calls,send=harness
    monkeypatch.setattr(m,'make_authority',lambda p:dict(root_review_approved=False))
    with pytest.raises(ValueError,match='Separate exact'):m.execute(plan,authority,send)
    assert not out.exists() and calls==[]


def fake_connection(wire,calls):
    class FragmentStream(io.BytesIO):
        def read(self,n=-1):return super().read(min(n,31) if n>=0 else 31)
    class Socket:
        def makefile(self,mode,buffering=None):
            assert buffering==0;return FragmentStream(wire)
        def settimeout(self,value):assert value>0
    class Connection:
        def __init__(self,*a,**k):pass
        def connect(self):pass
        def request(self,method,path,headers):self.method=method;calls.append((method,path,headers))
        def getresponse(self):
            response=self.response_class(Socket(),method=self.method);response.begin();return response
        def close(self):pass
    return Connection


def native_headers(method, *, generation='1234', status=None, extra=(), length=65536):
    status=status or (200 if method=='HEAD' else 206)
    rows=[f'HTTP/1.1 {status} Fixture',f'Content-Length: {length}',
        f'x-goog-generation: {generation}','ETag: "'+'a'*32+'"','Accept-Ranges: bytes',
        'Last-Modified: Thu, 02 Jun 2022 17:00:00 GMT']
    if method=='GET':rows.append('Content-Range: bytes 0-65535/65536')
    rows.extend(extra);return ('\r\n'.join(rows)+'\r\n\r\n').encode()


@pytest.mark.parametrize('mutation', ('none','generation','redirect','whole_file','short_body','missing_root_attr'))
def test_actual_frozen_wire_transport_is_used_with_strict_limits_and_holds(harness,mutation):
    plan,authority,out,unused,fake=harness
    old=m.load(m.TRANSPORT,m.TRANSPORT_SHA,'_unused_bound_fixture_module')
    calls=[]
    def send(task,budget):
        method=task['method'];options={}
        if method=='GET' and mutation=='generation':options['generation']='9999'
        if method=='HEAD' and mutation=='redirect':options.update(status=302,extra=['Location: https://example.invalid/'])
        if method=='GET' and mutation=='whole_file':options['status']=200
        body=b'' if method=='HEAD' else native_body(NWM_version_number=None if mutation=='missing_root_attr' else 'v2.1')
        if method=='GET' and mutation=='short_body':body=body[:100]
        wire=native_headers(method,**options)+body
        return old.fetch(task,budget,fake_connection(wire,calls))
    result=m.execute(plan,authority,send)
    assert len(calls)==(1 if mutation=='redirect' else 2)
    if len(calls)==2:
        assert calls[1][2]['If-Match']=='"'+'a'*32+'"'
        assert calls[1][2]['Range']=='bytes=0-65535'
        assert calls[1][1].endswith('?generation=1234')
    assert result['status']==('ROOT_ATTRIBUTES_CAPTURED_SOURCE_HELD' if mutation=='none' else 'HOLD')
    assert result['costs']['attempts']==len(calls)
    assert result['costs']['body']==(0 if mutation=='redirect' else 65536)
    assert result['costs']['header']<=32768
    assert result['accounting_status']=='SETTLED_LEDGER_REPLAYED'
    if mutation=='short_body':
        assert result['costs']['uncertain_body']==65536-100
        assert Path(result['requests'][1]['body']['path']).stat().st_size==100
    assert (out/'receipt.json').is_file() and result['accepted_for_model_inputs'] is False
