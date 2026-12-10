"""Exact shared verification calendar, native retention and training prohibition."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
import gzip
import io
import json
from pathlib import Path
import socket
import sys
import time

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import prepare_verification_gauge as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Unexpected live network'))


def fake_payload(item):
    start,end=[m.pilot.modern.gauge.midnight(item[key]) for key in ('start_day','end_exclusive')]
    n=int((end-start).total_seconds()/3600)
    features=[dict(type='Feature',id=item['name']+'-'+str(h),geometry=None,properties=dict(
        time_series_id='81fdf73e98614040959b5c3b2dcc7423',monitoring_location_id='USGS-11160500',
        parameter_code='00060',statistic_id='00011',time=(start+timedelta(hours=h)).isoformat(),
        value='10',unit_of_measure='ft^3/s',approval_status='Approved',qualifier=None,
        last_modified='2026-12-10T00:00:00Z',method_category=None)) for h in range(n+1)]
    # Preserve the genuinely reused December archive's two native boundaries.
    reuse=m.read(m.ROOT/'202212/receipt.json')
    actual=json.loads(gzip.decompress(m.checked(reuse['native_archive']['gzip']).read_bytes()))['features']
    endpoints={m.pilot.modern.gauge.utc_stamp(f['properties']['time']):f['properties']
               for f in (actual[0],actual[-1])}
    for f in features:
        stamp=m.pilot.modern.gauge.utc_stamp(f['properties']['time'])
        if stamp in endpoints:f['properties']=deepcopy(endpoints[stamp])
    return dict(type='FeatureCollection',features=features,numberReturned=len(features),links=[])


class FakeSocket:
    def __init__(self,wire):self.wire=wire
    def makefile(self,*args,**kwargs):return io.BytesIO(self.wire)


class FakeConnection:
    wire=b''
    def __init__(self,*args,**kwargs):pass
    def request(self,*args,**kwargs):pass
    def getresponse(self):
        response=self.response_class(FakeSocket(self.wire));response.begin();return response
    def close(self):pass


def setup(tmp_path,monkeypatch):
    # Keep the reused real December archive at its bound original path.
    monkeypatch.setattr(m,'OUTPUT',tmp_path/'verification_r01')
    p=m.make_plan();plan=tmp_path/'plan.json';m.pilot.save(plan,p)
    a=dict(kind=m.KIND,root_review_approved=True,plan=m.identity(plan),source_bindings=m.source_bindings(),
        limits=m.LIMITS,output=str(m.OUTPUT),training_use_permitted=False,source_adoption_authorized=False,
        verification_only=True,fitting_authorized=False,full_history_acquisition_authorized=False,
        automatic_retries=0,expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=45)).isoformat())
    auth=tmp_path/'authority.json';m.pilot.save(auth,a)
    # Production marker lives in ROOT; tests must retain all production originals.
    old_save=m.pilot.save
    def save(path,value):
        path=Path(path)
        return old_save(tmp_path/path.name if path==m.ROOT/'verification.used.json' else path,value)
    monkeypatch.setattr(m.pilot,'save',save)
    return p,plan,auth


def send(mutate=None,failure=False):
    def transport(item,budget):
        if failure:FakeConnection.wire=b'HTTP/1.1 503 Busy\r\nRetry-After: 30\r\nContent-Length: 0\r\n\r\n'
        else:
            p=fake_payload(item)
            if mutate:mutate(p)
            raw=json.dumps(p).encode()
            FakeConnection.wire=b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
        return m.request_once(item,budget,FakeConnection)
    return transport


def test_exact_union_is729_dates1428_pairs25_chunks_and24_new_requests():
    p=m.make_plan();cal=p['calendar']
    assert len(cal['dates'])==729 and len(cal['origin_target_pairs'])==1428 and len(cal['chunks'])==25
    assert (cal['dates'][0],cal['dates'][-1])==('2021-01-24','2023-01-22')
    assert len(p['request_tasks'])==24 and '202212' not in [t['name'] for t in p['request_tasks']]
    assert p['calendar']['origin_roles']==m.handoff.roles()
    assert p['verification_only'] and not p['training_use_permitted'] and not p['source_adopted']


def test_known_array_flags_are_opaque_and_affect_only_unadopted_candidate_mask():
    p=m.make_plan();item=p['request_tasks'][0];native=fake_payload(item)
    native['features'][5]['properties']['qualifier']=['ESTIMATED']
    raw=json.dumps(native).encode();days,summary,encoding,boundaries=m.analyze(raw,p,item)
    assert len(days)==8 and summary['numerically_complete_days']==8
    assert summary['approved_no_other_flag_candidate_days']==7
    assert encoding['changed_features']==1 and not encoding['qualifier_semantics_decoded']
    assert 'changes' not in encoding and boundaries


def test_full_offline_worker_produces_shared729_days_and1428_references_without_training_permission(tmp_path,monkeypatch):
    p,plan,auth=setup(tmp_path,monkeypatch)
    result=m.execute(plan,auth,guard=lambda **kwargs:None,transport=send())
    assert result['status']=='VERIFICATION_NUMERICAL_PREPARATION_COMPLETE'
    assert result['calendar_days']==result['numerically_complete_days']==729
    assert result['origin_target_pairs']==result['numerically_eligible_pairs']==1428
    assert result['costs']['attempts']==24 and result['costs']['uncertain_body']==0
    assert len(result['shared_midnight_checks'])==24
    assert all(row['status']=='MATCH' for row in result['shared_midnight_checks'])
    assert not result['training_use_permitted'] and not result['verification_truth_adopted']
    assert len(list(m.OUTPUT.glob('*/native.response.json.gz')))==24
    assert m.retained()<m.LIMITS['retained_bytes']
    for ref in result['monthly_receipts']:
        row=m.read(m.checked(ref));raw=gzip.decompress(m.checked(row['archive']['gzip']).read_bytes())
        assert len(raw)==row['archive']['uncompressed_bytes']


def test_first_http_failure_stops_all_later_months_and_consumes_no_fresh_retry(tmp_path,monkeypatch):
    p,plan,auth=setup(tmp_path,monkeypatch)
    result=m.execute(plan,auth,guard=lambda **kwargs:None,transport=send(failure=True))
    assert result['status']=='HOLD' and result['costs']['attempts']==1
    assert result['costs']['body']==result['costs']['uncertain_body']==4*1024**2
    assert not (m.OUTPUT/'202102').exists()


def test_paginated_native_is_retained_before_hold_without_following_or_later_requests(tmp_path,monkeypatch):
    p,plan,auth=setup(tmp_path,monkeypatch)
    def mutate(value):value['links']=[dict(rel='next',href='https://example.org/next')]
    result=m.execute(plan,auth,guard=lambda **kwargs:None,transport=send(mutate))
    assert result['status']=='HOLD' and result['costs']['attempts']==1
    row=m.read(m.OUTPUT/'202101/receipt.json')
    assert row['native_content_seen']['full_archive_retained'] and row['error_type']=='ValueError'
    assert gzip.decompress(m.checked(row['archive']['gzip']).read_bytes())


def test_resource_failure_precedes_marker_and_first_http(tmp_path,monkeypatch):
    p,plan,auth=setup(tmp_path,monkeypatch)
    def refuse(**kwargs):raise ValueError('Gauge4MiB combined allocation exhausted')
    with pytest.raises(ValueError,match='allocation'):
        m.execute(plan,auth,guard=refuse,transport=lambda *a:pytest.fail('HTTP bypass'))
    assert not m.OUTPUT.exists() and not (tmp_path/'verification.used.json').exists()


def test_shared_midnight_value_or_quality_conflict_is_not_silently_deduplicated():
    stamp=m.pilot.modern.gauge.midnight('2021-02-01').isoformat()
    chunks=[dict(task=dict(start_day='2021-01-31'),days=[],boundaries={stamp:{'value':'1'}},native_sha256='a'),
            dict(task=dict(start_day='2021-02-01'),days=[],boundaries={stamp:{'value':'2'}},native_sha256='b')]
    with pytest.raises(ValueError,match='Conflicting shared-midnight'):m.combine(chunks,{})


def test_expired_or_training_authority_is_refused_before_http(tmp_path,monkeypatch):
    p,plan,auth=setup(tmp_path,monkeypatch)
    a=m.read(auth);auth.unlink();a['training_use_permitted']=True;m.pilot.save(auth,a)
    with pytest.raises(ValueError,match='verification-only authority'):
        m.execute(plan,auth,guard=lambda **kwargs:pytest.fail('Invalid admission'),transport=send())


def test_expired_transport_does_not_open_an_additional_request():
    p=m.make_plan();item=p['request_tasks'][0]
    budget=dict(task=item,allowed_tasks=p['request_tasks'],attempts=0,deadline=time.monotonic()-1)
    with pytest.raises(ValueError,match='deadline'):m.request_once(item,budget,FakeConnection)
    assert budget['attempts']==0


def test_tls_delay_cannot_cross_deadline_then_send_http():
    p=m.make_plan();item=p['request_tasks'][0];events=[]
    b=dict(task=item,allowed_tasks=p['request_tasks'],attempts=0,body=0,header=0,
        uncertain_body=0,uncertain_header=0,deadline=time.monotonic()+30,
        event=lambda name,**fields:events.append((name,fields)))
    class DelayedTLS(FakeConnection):
        sent=False
        def connect(self):b['deadline']=time.monotonic()-1
        def request(self,*args,**kwargs):DelayedTLS.sent=True
    with pytest.raises(ValueError,match='deadline before HTTP send'):
        m.request_once(item,b,DelayedTLS)
    assert not DelayedTLS.sent and b['attempts']==1
    assert b['body']==b['uncertain_body']==4*1024**2
    assert [name for name,fields in events]==['request','request_settled']


def test_huge_opaque_qualifier_cannot_inflate_monthly_receipt_or_trigger_later_gets(tmp_path,monkeypatch):
    p,plan,auth=setup(tmp_path,monkeypatch)
    def mutate(value):value['features'][5]['properties']['qualifier']=['x'*300000]
    result=m.execute(plan,auth,guard=lambda **kwargs:None,transport=send(mutate))
    assert result['status']=='HOLD' and result['costs']['attempts']==1
    receipt=m.OUTPUT/'202101/receipt.json';row=m.read(receipt)
    assert row['error_type']=='ReceiptSizeLimit' and row['oversized_scientific_metadata_omitted']
    assert receipt.stat().st_size<=m.MAXIMUM_MONTHLY_RECEIPT
    native=json.loads(gzip.decompress(m.checked(row['archive']['gzip']).read_bytes()))
    assert len(native['features'][5]['properties']['qualifier'][0])==300000
    assert (m.OUTPUT/'receipt.json').stat().st_size<=m.FINAL_RECEIPT_RESERVE


def test_tight_retention_still_writes_final_hold_after_monthly_artifacts(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'LIMITS',dict(m.LIMITS,retained_bytes=96*1024))
    p,plan,auth=setup(tmp_path,monkeypatch)
    result=m.execute(plan,auth,guard=lambda **kwargs:None,transport=send())
    assert result['status']=='HOLD' and result['monthly_receipts']
    assert (m.OUTPUT/'receipt.json').exists() and m.retained()<=96*1024
    # This is the formerly failing edge: reserving another64KiB at finalization
    # would fail despite the actual final receipt fitting its explicit reserve.
    assert m.retained()+65536>96*1024
