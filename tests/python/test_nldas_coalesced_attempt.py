"""Synthetic accounting/cleanup qualification; no credentials or source HTTP."""
import copy
import io
import json
import os
from pathlib import Path
import socket
import stat
import sys
import time
from urllib.parse import urlencode

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import nldas_coalesced_attempt as q
import audit_nldas_coalesced_attempt as audit


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*a,**k): raise AssertionError('No network or credential access in core fixtures')
    monkeypatch.setattr(socket,'socket',forbidden)
    monkeypatch.setattr(socket,'create_connection',forbidden)
    monkeypatch.setattr(q.frozen,'credential_pair',forbidden)


def expected(role='precipitation',month='1993-01',closing='1993-02-01'):
    auth=role=='earthdata_auth'
    url=q.frozen.AUTH_URL if auth else q.frozen.SERVICE+'?'+urlencode(dict(
        data='NLDAS_FORA0125_H_2_0_Rainf' if role=='precipitation' else 'NLDAS_NOAH0125_H_2_0_SoilM_0_10cm',
        location='[37.0625,-122.0625]',time=month+'-01T'+('01' if role=='precipitation' else '06')+':00:00/'+closing+'T00:00:00'))
    return dict(attempt_id='fixture.01',task_id=role,method='POST' if auth else 'GET',url=url,
        body_reservation=16384 if auth else 65536,header_reservation=16384,private_response=auth)


def response(body=b'abc',headers=b'',status=b'200 OK'):
    return b'HTTP/1.1 '+status+b'\r\nContent-Length: '+str(len(body)).encode()+b'\r\n'+headers+b'\r\n'+body


class OneByte(io.BytesIO):
    def read(self,n=-1): return super().read(1 if n else 0)


class FakeSocket:
    def __init__(self,wire,fragmented=False): self.stream=(OneByte if fragmented else io.BytesIO)(wire)
    def makefile(self,*a,**k): return self.stream


class FakeConnection:
    def __init__(self,wire,*,fragmented=False,close_raises=False,connect_raises=False):
        self.sock=FakeSocket(wire,fragmented); self.close_calls=0; self.sent=0
        self.close_raises=close_raises; self.connect_raises=connect_raises
    def connect(self):
        if self.connect_raises: raise TimeoutError('PRIVATE_PROVIDER_EXCEPTION')
    def request(self,*a,**k): self.sent+=1
    def getresponse(self):
        self.response=self.response_class(self.sock)
        self.response.begin(); return self.response
    def close(self):
        self.close_calls+=1
        if self.close_raises: raise RuntimeError('PRIVATE_CLOSE_EXCEPTION')


def factory_for(wire,**kwargs):
    made=[]
    def factory(*a,**k):
        obj=FakeConnection(wire,**kwargs); made.append(obj); return obj
    return factory,made


def run(tmp_path,wire=None,*,role='precipitation',callback_failure=None,**kwargs):
    journal=q.AttemptJournal(tmp_path/'attempt.jsonl',expected(role),deadline=time.monotonic()+30)
    factory,made=factory_for(response() if wire is None else wire,**kwargs)
    if callback_failure:
        original=journal.event
        def event(kind,**fields):
            if kind==callback_failure: raise RuntimeError('PRIVATE_CALLBACK_EXCEPTION')
            return original(kind,**fields)
        journal.event=event
    authorization='Basic PRIVATE_BASIC' if role=='earthdata_auth' else 'Bearer PRIVATE_TOKEN'
    outcome=q.exercise_attempt(journal,authorization,connection_factory=factory)
    raw=journal.path.read_bytes() if journal.path.exists() else None
    replay=audit.reconcile(raw,journal.expected,request_started=outcome.attempt_marked)
    return journal,outcome,replay,made


def test_clean_native_body_has_three_durable_events_and_no_native_disk_copy(tmp_path):
    j,out,replay,made=run(tmp_path,response(b'fixture native CSV\n'))
    assert out.completed and out.body==b'fixture native CSV\n'
    assert replay['status']=='SETTLED' and replay['costs']['body']==len(out.body)
    rows=[json.loads(line) for line in j.path.read_bytes().splitlines()]
    assert [r['event'] for r in rows]==['request','response_headers','request_settled']
    assert rows[1]['headers']=={}
    assert j.events==3 and j.bytes<q.MAX_BYTES and all(len(line)<=q.MAX_EVENT_BYTES for line in j.path.read_bytes().splitlines(keepends=True))
    assert made[0].close_calls and made[0].sock.stream.closed
    assert list(tmp_path.iterdir())==[j.path]
    assert out.report()['native_response_retained'] is False


def test_chunk_framing_and_trailers_remain_wire_cost_not_entity_length(tmp_path):
    wire=b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n3\r\nabc\r\n0\r\nX-Test: trailer\r\n\r\n'
    j,out,replay,made=run(tmp_path,wire)
    assert out.completed and out.body==b'abc'
    assert replay['costs']['body']==30 and replay['costs']['header']==47
    assert len(out.body)!=replay['costs']['body'] and j.events==3


def test_tcp_fragmentation_adds_no_durable_rows(tmp_path):
    native=b'x'*32768
    j,out,replay,made=run(tmp_path,response(native),fragmented=True)
    assert out.completed and out.body==native
    assert replay['costs']['body']==len(native) and j.events==3 and j.bytes<2048


@pytest.mark.parametrize('event',['request','wire_charge','response_headers','request_settled'])
def test_callback_failure_closes_constructed_response_and_connection(tmp_path,event):
    j,out,replay,made=run(tmp_path,callback_failure=event)
    assert not out.completed and out.error_category=='TRANSPORT_OR_JOURNAL_FAILURE'
    if event=='request':
        assert not made and not j.path.exists()
    else:
        assert made[0].close_calls>0
        if hasattr(made[0],'response'): assert made[0].sock.stream.closed
    assert replay['status']=='HOLD_AMBIGUOUS'
    assert replay['costs']==dict(attempts=1,body=65536,header=16384,uncertain_body=65536,uncertain_header=16384)
    assert 'PRIVATE_CALLBACK' not in json.dumps(out.report())


def test_getresponse_begin_failure_is_tracked_before_response_returns(tmp_path):
    j,out,replay,made=run(tmp_path,callback_failure='wire_charge')
    assert hasattr(made[0],'response') and made[0].sock.stream.closed
    assert made[0].close_calls>=1 and not out.completed


def test_cleanup_error_does_not_skip_other_handles_or_rewrite_clean_costs(tmp_path):
    j,out,replay,made=run(tmp_path,close_raises=True)
    assert out.cleanup_failed and not out.completed and made[0].close_calls>=2
    assert made[0].sock.stream.closed
    assert replay['status']=='SETTLED' and replay['request_clean'] is True
    assert replay['costs']['body']==3 and replay['costs']['uncertain_body']==0
    assert 'PRIVATE_CLOSE' not in json.dumps(out.report())


def test_response_close_raises_but_connection_is_also_closed(tmp_path,monkeypatch):
    factory,made=factory_for(response()); original=factory
    def custom(*a,**k):
        conn=original(*a,**k)
        real=conn.getresponse
        def getresponse():
            obj=real()
            def fail(): raise RuntimeError('PRIVATE_RESPONSE_CLOSE')
            obj.close=fail
            return obj
        conn.getresponse=getresponse;return conn
    j=q.AttemptJournal(tmp_path/'attempt.jsonl',expected(),deadline=time.monotonic()+30)
    out=q.exercise_attempt(j,'Bearer fixture',connection_factory=custom)
    assert not out.completed and out.cleanup_failed and made[0].close_calls>=1
    assert audit.reconcile(j.path.read_bytes(),j.expected,request_started=True)['status']=='SETTLED'


def test_connect_timeout_preserves_uncertain_reservations_and_safe_error(tmp_path):
    j,out,replay,made=run(tmp_path,connect_raises=True)
    assert not out.completed and made[0].close_calls
    assert replay['status']=='SETTLED' and replay['request_clean'] is False
    assert replay['costs']['body']==replay['costs']['uncertain_body']==65536
    assert replay['costs']['header']==replay['costs']['uncertain_header']==16384
    assert 'PRIVATE_PROVIDER' not in json.dumps(out.report())


def test_truncated_body_preserves_full_exposure_without_exporting_partial_exception(tmp_path):
    wire=b'HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nPRIVATE_INCOMPLETE_BODY'
    j,out,replay,made=run(tmp_path,wire)
    assert not out.completed and out.body is None and replay['costs']['body']==65536
    assert 'PRIVATE_INCOMPLETE' not in j.path.read_text()+json.dumps(out.report())
    assert made[0].close_calls and made[0].sock.stream.closed


def test_declared_oversized_body_stops_without_whole_response_fallback(tmp_path):
    wire=b'HTTP/1.1 200 OK\r\nContent-Length: 65537\r\n\r\nPRIVATE_OVERSIZED_BODY'
    j,out,replay,made=run(tmp_path,wire)
    assert not out.completed and replay['costs']['body']==65536
    assert len(made)==1 and made[0].sent==1 and made[0].close_calls and made[0].sock.stream.closed
    assert 'PRIVATE_OVERSIZED' not in j.path.read_text()+json.dumps(out.report())


def test_physical_header_wire_cap_refuses_oversize_and_closes_before_return(tmp_path):
    wire=b'HTTP/1.1 200 OK\r\nX-Test: PRIVATE_OVERSIZED_HEADER'+b'x'*17000+b'\r\n\r\nabc'
    j,out,replay,made=run(tmp_path,wire)
    assert not out.completed and replay['costs']['body']==65536 and replay['costs']['header']==16384
    assert made[0].close_calls and made[0].sock.stream.closed
    assert 'PRIVATE_OVERSIZED' not in j.path.read_text()+json.dumps(out.report())


def test_timeout_during_body_read_preserves_partial_wire_charge_and_uncertainty(tmp_path):
    wire=response(b'PRIVATE_PARTIAL_BODY')
    start=wire.index(b'\r\n\r\n')+4
    class TimedStream(io.BytesIO):
        def read(self,n=-1):
            if self.tell()>=start+2:raise TimeoutError('PRIVATE_STREAM_TIMEOUT')
            return super().read(min(n,2) if n>=0 else 2)
    made=[]
    def factory(*a,**k):
        obj=FakeConnection(wire);obj.sock.stream=TimedStream(wire);made.append(obj);return obj
    j=q.AttemptJournal(tmp_path/'attempt.jsonl',expected(),deadline=time.monotonic()+30)
    out=q.exercise_attempt(j,'Bearer fixture',connection_factory=factory)
    replay=audit.reconcile(j.path.read_bytes(),j.expected,request_started=True)
    assert not out.completed and replay['status']=='SETTLED'
    assert replay['costs']['body']==65536 and replay['costs']['uncertain_body']==65534
    assert made[0].close_calls and made[0].sock.stream.closed
    assert 'PRIVATE_STREAM' not in j.path.read_text()+json.dumps(out.report())


@pytest.mark.parametrize('headers,status',[(b'Location: https://private.invalid/PRIVATE_REDIRECT\r\n',b'302 Found'),
    (b'Retry-After: 30\r\n',b'429 Too Many Requests'),(b'Content-Encoding: gzip\r\n',b'200 OK'),
    (b'Content-Length: 3\r\n',b'200 OK')])
def test_existing_redirect_rate_limit_compression_framing_refusals_remain(tmp_path,headers,status):
    j,out,replay,made=run(tmp_path,response(b'abc',headers,status))
    assert not out.completed and len(made)==1 and made[0].sent==1
    assert replay['costs']['body']==65536
    assert 'PRIVATE_REDIRECT' not in j.path.read_text()+json.dumps(out.report())


def test_auth_body_and_all_provider_header_values_are_memory_only(tmp_path):
    private=b'{"access_token":"PRIVATE_AUTH_PAYLOAD"}'
    wire=response(private,b'Set-Cookie: PRIVATE_COOKIE\r\nWWW-Authenticate: PRIVATE_CHALLENGE\r\nETag: PRIVATE_HEADER_VALUE\r\n')
    j,out,replay,made=run(tmp_path,wire,role='earthdata_auth')
    assert out.completed and out.body==private and replay['costs']['body']==len(private)
    persisted=j.path.read_text()+json.dumps(out.report())
    assert not any(v in persisted for v in ('PRIVATE_AUTH_PAYLOAD','PRIVATE_COOKIE','PRIVATE_CHALLENGE','PRIVATE_HEADER_VALUE','PRIVATE_BASIC'))


def test_arbitrarily_large_provider_header_dictionary_is_not_serialized(tmp_path):
    j=q.AttemptJournal(tmp_path/'attempt.jsonl',expected(),deadline=time.monotonic()+30)
    fields={k:v for k,v in j.expected.items() if k not in ('attempt_id','task_id')}
    j.event('request',name='precipitation',**fields)
    j.event('wire_charge',name='precipitation',part='header',observed_bytes=50,uncertain_bytes=0)
    j.event('response_headers',name='precipitation',status=200,headers={'ETag':'PRIVATE_HEADER'*100000})
    assert j.bytes<2048 and 'PRIVATE_HEADER' not in j.path.read_text()


def test_repeated_attempt_or_existing_file_cannot_reset_ownership(tmp_path):
    j,out,replay,made=run(tmp_path)
    with pytest.raises(ValueError,match='single-use'):
        q.exercise_attempt(j,'Bearer fixture',connection_factory=lambda *a,**k:pytest.fail('Repeated transport'))
    with pytest.raises(ValueError,match='Fresh'):
        q.AttemptJournal(j.path,expected(),deadline=time.monotonic()+30)


def test_expired_or_wrong_auth_has_no_durable_reservation_or_factory_call(tmp_path):
    for name,deadline,auth in [('expired',time.monotonic()-1,'Bearer fixture'),
            ('auth',time.monotonic()+30,'Basic fixture')]:
        j=q.AttemptJournal(tmp_path/(name+'.jsonl'),expected(),deadline=deadline)
        outcome=q.exercise_attempt(j,auth,connection_factory=lambda *a,**k:pytest.fail('Unexpected factory'))
        assert not outcome.completed and not outcome.attempt_marked and not j.path.exists()


def test_reservation_fsync_failure_prevents_connection_construction(tmp_path):
    def fail(fd): raise OSError('PRIVATE_FSYNC_EXCEPTION')
    j=q.AttemptJournal(tmp_path/'attempt.jsonl',expected(),deadline=time.monotonic()+30,sync=fail)
    out=q.exercise_attempt(j,'Bearer fixture',connection_factory=lambda *a,**k:pytest.fail('Reservation not durable'))
    assert not out.completed and j.poisoned
    replay=audit.reconcile(j.path.read_bytes(),j.expected,request_started=True)
    assert replay['status']=='HOLD_AMBIGUOUS' and replay['costs']['body']==65536
    assert 'PRIVATE_FSYNC' not in j.path.read_text()+json.dumps(out.report())


def test_file_then_directory_reservation_sync_precedes_connection(tmp_path):
    order=[]
    def sync(fd):
        order.append('directory' if stat.S_ISDIR(os.fstat(fd).st_mode) else 'file')
        os.fsync(fd)
    j=q.AttemptJournal(tmp_path/'attempt.jsonl',expected(),deadline=time.monotonic()+30,sync=sync)
    original,made=factory_for(response())
    def factory(*a,**k):
        assert order[:2]==['file','directory'];order.append('connection')
        return original(*a,**k)
    assert q.exercise_attempt(j,'Bearer fixture',connection_factory=factory).completed
    assert order[:3]==['file','directory','connection']


def test_directory_sync_failure_is_not_a_durable_reservation(tmp_path):
    def sync(fd):
        if stat.S_ISDIR(os.fstat(fd).st_mode):raise OSError('PRIVATE_DIRECTORY_SYNC')
        os.fsync(fd)
    j=q.AttemptJournal(tmp_path/'attempt.jsonl',expected(),deadline=time.monotonic()+30,sync=sync)
    out=q.exercise_attempt(j,'Bearer fixture',connection_factory=lambda *a,**k:pytest.fail('Directory not durable'))
    assert not out.completed and j.poisoned
    assert audit.reconcile(j.path.read_bytes(),j.expected,request_started=True)['status']=='HOLD_AMBIGUOUS'


def test_expected_contract_cannot_drift_after_initial_validation(tmp_path):
    contract=expected();j=q.AttemptJournal(tmp_path/'attempt.jsonl',contract,deadline=time.monotonic()+30)
    contract['url']='https://private.invalid/SECRET'
    copy=j.expected;copy['url']='https://other.invalid/SECRET'
    assert j.expected==expected()
    with pytest.raises(TypeError):j._expected['url']='https://private.invalid/SECRET'
    factory,made=factory_for(response())
    assert q.exercise_attempt(j,'Bearer fixture',connection_factory=factory).completed


def test_framed_http_500_is_accounted_but_cannot_mean_source_success(tmp_path):
    j,out,replay,made=run(tmp_path,response(b'fixture failure',status=b'500 Server Error'))
    assert out.completed and out.status==500 and replay['status']=='SETTLED'
    assert replay['costs']['body']==15 and not out.report()['acquisition_authorized']


@pytest.mark.parametrize('change',['host','point','field','outside_prefix','wrong_hour','month_end','query_duplicate',
    'url_secret','url_control','url_space','url_oversize','blank_duplicate','blank_extra','params',
    'method','private','body_bool','header_float','attempt_secret'])
def test_only_exact_public_prefix_descriptors_can_enter_journal(tmp_path,change):
    e=expected()
    if change=='host': e['url']=e['url'].replace('api.giovanni.earthdata.nasa.gov','evil.invalid')
    elif change=='point': e['url']=e['url'].replace('37.0625','38.0625')
    elif change=='field': e['url']=e['url'].replace('Rainf','Rainf_f_tavg')
    elif change=='outside_prefix': e=expected(month='2021-01',closing='2021-02-01')
    elif change=='wrong_hour': e['url']=e['url'].replace('T01','T06')
    elif change=='month_end': e=expected(closing='1993-02-02')
    elif change=='query_duplicate': e['url']+='&data=PRIVATE_EXTRA'
    elif change=='url_secret': e['url']+='&access_token=PRIVATE_TOKEN'
    elif change=='url_control': e['url']=e['url'].replace('https://','https://\n')
    elif change=='url_space': e['url']=' '+e['url']
    elif change=='url_oversize': e['url']+='a'*1024
    elif change=='blank_duplicate': e['url']+='&data='
    elif change=='blank_extra': e['url']+='&foo='
    elif change=='params': e['url']=e['url'].replace('/timeseries?','/timeseries;PRIVATE_PARAMS?')
    elif change=='method': e['method']='POST'
    elif change=='private': e['private_response']=True
    elif change=='body_bool': e['body_reservation']=True
    elif change=='header_float': e['header_reservation']=16384.0
    else:e['attempt_id']='contains PRIVATE text'
    with pytest.raises(ValueError):q.AttemptJournal(tmp_path/'attempt.jsonl',e,deadline=time.monotonic()+30)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('role',['precipitation','soil'])
def test_final_prefix_partial_month_and_leap_month_contracts_are_supported(tmp_path,role):
    for month,end in [('2020-09','2020-09-26'),('1996-02','1996-03-01')]:
        assert q.expected_request(expected(role,month,end))['task_id']==role


def test_original_transport_globals_and_function_bytes_are_unchanged(tmp_path):
    before=(copy.deepcopy(q.frozen.LIMITS),q.frozen.tasks(),q.frozen.request_once.__code__.co_code)
    run(tmp_path)
    assert before==(q.frozen.LIMITS,q.frozen.tasks(),q.frozen.request_once.__code__.co_code)
