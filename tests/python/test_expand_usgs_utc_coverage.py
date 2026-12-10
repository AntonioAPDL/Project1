"""Finite coverage/calendar, unchanged quadrature and bounded wire tests."""
import copy
from datetime import date, datetime, timedelta, timezone
import io
import http.client
import json
from pathlib import Path
import socket
import sys
import time

import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import expand_usgs_utc_coverage as expand

@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Test attempted network'))

def payload(start='2021-01-01',hours=25,qualifiers=('A',),missing=()):
    base=expand.gauge.midnight(start)
    return dict(value=dict(timeSeries=[dict(sourceInfo=dict(siteCode=[dict(value='11160500')]),
        variable=dict(variableCode=[dict(value='00060')],unit=dict(unitCode='ft3/s')),
        values=[dict(qualifier=[dict(qualifierCode='A',qualifierDescription=expand.quality.APPROVED_DESCRIPTION)],
        value=[dict(dateTime=(base+timedelta(hours=h)).isoformat(),value=str(h+1),qualifiers=list(qualifiers))
               for h in range(hours) if h not in missing])])]))

def window(tmp_path,name='a',raw=None,start='2021-01-01',end='2021-01-02'):
    p=tmp_path/(name+'.json');p.write_text(json.dumps(payload() if raw is None else raw))
    return dict(name=name,start_day=start,end_exclusive=end,response=expand.identity(p))

def budget():
    return dict(deadline=time.monotonic()+30,header=0,body=0,uncertain_header=0,uncertain_body=0)

def test_actual_offline_plan_is_exact_fixed_scope_and_calendar():
    p=expand.make_plan()
    assert p['calendar_start']=='1993-01-01' and p['calendar_end_inclusive']=='2023-01-22'
    assert p['calendar_days']==(date(2023,1,22)-date(1993,1,1)).days+1
    assert len(p['origins'])==51 and len(p['tasks'])==2
    assert p['limits']['body_wire_bytes']==2*1024**2 and p['limits']['attempts']==2
    assert [(r['start_day'],r['end_exclusive']) for r in p['tasks']]==[('1993-01-01','1993-02-01'),('2021-01-01','2021-02-01')]
    assert not p['source_policy_adopted'] and p['model_fits_started']==0

def test_actual_retained_five_windows_reproduce_masks_without_gets():
    days,windows=expand.evaluate_windows(expand.retained_windows())
    assert len(days)==15 and len(windows)==5
    assert sum(row['baseline_complete'] for row in days.values())==12
    assert sum(row['candidate_quality_complete'] for row in days.values())==9
    assert not any(row['overlap_conflict'] for row in days.values())
    assert days['1993-01-01']['qualifiers']=='A,[91]'

def test_calendar_never_claims_unretrieved_days_or_publication(tmp_path):
    p=dict(calendar_start='2021-01-01',calendar_end_inclusive='2021-01-03')
    days,_=expand.evaluate_windows([window(tmp_path)])
    rows=list(expand.calendar_rows(p,days))
    assert len(rows)==3 and rows[0]['baseline_complete']
    assert [r['reason'] for r in rows[1:]]==['not_yet_retrieved','not_yet_retrieved']
    assert not any(r['eligible_for_asof_input_release'] for r in rows)
    assert {r['historical_publication_status'] for r in rows}=={'UNKNOWN'}

def test_duplicate_overlap_is_counted_once_without_silent_double_counting(tmp_path):
    a=window(tmp_path,'a');b=window(tmp_path,'b')
    days,_=expand.evaluate_windows([a,b])
    assert len(days)==1 and days['2021-01-01']['source_windows']==2
    assert days['2021-01-01']['baseline_complete'] and not days['2021-01-01']['overlap_conflict']

def test_conflicting_overlap_masks_native_values_and_never_selects_favorable_edition(tmp_path):
    raw=payload();raw['value']['timeSeries'][0]['values'][0]['value'][7]['value']='999'
    days,_=expand.evaluate_windows([window(tmp_path,'a'),window(tmp_path,'b',raw)])
    row=days['2021-01-01']
    assert row['overlap_conflict'] and row['mean_discharge_cms'] is None
    assert not row['baseline_complete'] and not row['candidate_quality_complete']
    assert len(row['native_conflicting_timestamps'])==1

def test_unknown_quality_flag_is_retained_and_candidate_only_masks(tmp_path):
    days,details=expand.evaluate_windows([window(tmp_path,raw=payload(qualifiers=('A','[91]')))])
    assert days['2021-01-01']['baseline_complete'] and not days['2021-01-01']['candidate_quality_complete']
    assert details[0]['quality_excluded_samples']==25

def test_original_raw_corruption_is_refused(tmp_path):
    ref=window(tmp_path);Path(ref['response']['path']).write_text('{}')
    with pytest.raises(ValueError,match='changed'):expand.evaluate_windows([ref])

def test_wire_reader_bounds_header_then_counts_chunk_body_metadata():
    b=budget();r=expand.WireReader(io.BytesIO(b'HTTP/1.1 200 OK\r\n\r\n4\r\ndata\r\n0\r\n\r\n'),b)
    assert r.readline()==b'HTTP/1.1 200 OK\r\n' and r.readline()==b'\r\n'
    assert b['header']==19
    r.header=False
    assert r.read()==b'4\r\ndata\r\n0\r\n\r\n'
    assert b['body']==14 and b['header']==19

def test_oversized_header_cannot_be_parsed_past_finite_exposure():
    b=budget();r=expand.WireReader(io.BytesIO(b'x'*20000),b)
    assert len(r.readline())==16384
    with pytest.raises(ValueError,match='allowance'):r.readline()
    assert b['header']==16384

def test_wire_body_cap_counts_framing_and_stops_before_next_byte():
    b=budget();r=expand.WireReader(io.BytesIO(b'x'*(1024**2+1)),b);r.header=False
    assert len(r.read())==1024**2
    with pytest.raises(ValueError,match='allowance'):r.read(1)
    assert b['body']==1024**2

def test_partial_read_exception_charges_remaining_uncertain_bound():
    class Broken:
        def read(self,n):raise OSError('partial read unavailable')
    b=budget();r=expand.WireReader(Broken(),b);r.header=False
    with pytest.raises(OSError):r.read(1024)
    assert b['body']==b['uncertain_body']==1024**2

def test_wire_deadline_prevents_further_read():
    b=budget();b['deadline']=0;r=expand.WireReader(io.BytesIO(b'data'),b)
    with pytest.raises(ValueError,match='wall-time'):r.read()
    assert b['header']==0

class FakeSocket:
    def __init__(self,wire):self.wire=wire
    def makefile(self,*a,**k):return io.BytesIO(self.wire)

class FakeConnection:
    wire=b'';requests=[]
    def __init__(self,*a,**k):pass
    def request(self,*a,**k):self.requests.append((a,k))
    def getresponse(self):
        response=self.response_class(FakeSocket(self.wire));response.begin();return response
    def close(self):pass

def run_wire(wire):
    task=expand.make_plan()['tasks'][0];b=budget()
    b.update(tasks=[task],attempt_urls=set(),attempts=0,event=lambda *a,**k:None)
    FakeConnection.wire=wire;FakeConnection.requests=[]
    return expand.request_once(task,b,FakeConnection),b

def test_real_http_parser_with_bounded_chunked_wire():
    (body,headers),b=run_wire(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n4\r\ndata\r\n0\r\n\r\n')
    assert body==b'data' and b['body']==14 and b['attempts']==1
    assert FakeConnection.requests[0][1]['headers']['Accept-Encoding']=='identity'

@pytest.mark.parametrize('wire',[
    b'HTTP/1.1 301 Moved\r\nLocation: https://example.org\r\nContent-Length: 0\r\n\r\n',
    b'HTTP/1.1 503 Busy\r\nRetry-After: 30\r\nContent-Length: 0\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nContent-Length: 0\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nContent-Length: 14\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\nContent-Length: 7\r\n\r\n'])
def test_redirect_service_failure_compression_and_ambiguous_framing_refused(wire):
    with pytest.raises(ValueError):run_wire(wire)
    assert len(FakeConnection.requests)==1

def test_repeated_exact_url_is_refused_even_with_remaining_total_budget():
    task=expand.make_plan()['tasks'][0];b=budget()
    b.update(tasks=[task],attempt_urls={task['url']},attempts=1,event=lambda *a,**k:None)
    with pytest.raises(ValueError,match='retry'):expand.request_once(task,b,FakeConnection)

def test_missing_authorization_never_creates_output(tmp_path):
    plan=tmp_path/'plan.json';auth=tmp_path/'auth.json';expand.save(plan,expand.make_plan());expand.save(auth,{})
    out=tmp_path/'fixture_runtime'/'out'
    with pytest.raises(ValueError,match='authorization'):expand.execute(plan,auth,out,lambda **k:pytest.fail('Guard beforevalidity'))
    assert not out.exists()

def authorized_fixture(tmp_path):
    plan=tmp_path/'plan.json';auth=tmp_path/'auth.json';expand.save(plan,expand.make_plan())
    parent=tmp_path/'fixture_runtime';parent.mkdir();out=parent/'capture'
    expand.save(auth,dict(kind='usgs_utc_month_probe_authorization_v1',root_review_approved=True,
        plan=expand.identity(plan),limits=expand.LIMITS,output=str(out.resolve()),campaign_root=str(out.parent.resolve()),
        source_bindings=expand.source_bindings(),expires_utc='2099-01-01T00:00:00Z'))
    return plan,auth,out

def test_authorized_fake_capture_replays_unchanged_science_and_is_single_use(tmp_path):
    plan,auth,out=authorized_fixture(tmp_path);calls=[];guards=[]
    def transport(task,b):
        calls.append(task['url']);b['attempts']+=1
        return json.dumps(payload(task['start_day'],hours=745)).encode(),{}
    receipt=expand.execute(plan,auth,out,lambda **k:guards.append(k),transport)
    assert receipt['status']=='captured' and len(calls)==2
    assert [r['baseline_complete_days'] for r in receipt['windows']]==[31,31]
    assert receipt['model_fits_started']==0 and not receipt['source_policy_adopted']
    p=expand.read(plan);p['_identity']=expand.identity(plan)
    report=expand.audit(p,out.parent/'audit',[out/'receipt.json'])
    assert report['unique_observed_days']==71 and report['duplicate_window_days']==6
    assert report['counts']['baseline_complete']==59
    # Six overlaps plus their three adjacent shared-boundary days are masked.
    assert len(report['conflicting_days'])==9
    with pytest.raises(FileExistsError):expand.execute(plan,auth,out,lambda **k:None,transport)
    with pytest.raises(ValueError,match='binding'):expand.execute(plan,auth,out.parent/'alias',lambda **k:None,transport)

def test_resource_failure_has_receipt_and_makes_no_request(tmp_path):
    plan,auth,out=authorized_fixture(tmp_path);calls=[]
    def fail(**k):raise ValueError('Fixture shared free-space boundary')
    result=expand.execute(plan,auth,out,fail,lambda *a:calls.append(a))
    assert result['status']=='HOLD' and not calls and result['request_attempts']==0
    assert 'resource_error' in result and (out/'receipt.json').is_file()

def test_expired_authorization_is_refused_before_output_or_requests(tmp_path):
    plan,auth,out=authorized_fixture(tmp_path);obj=expand.read(auth)
    obj['expires_utc']='2000-01-01T00:00:00Z';auth.write_text(json.dumps(obj))
    with pytest.raises(ValueError,match='expired'):expand.execute(plan,auth,out,lambda **k:None)
    assert not out.exists()

@pytest.mark.parametrize('field,value',[('body',1024**2+1),('header',16385),('attempts',2)])
def test_cumulative_budget_refuses_request_before_open(field,value):
    task=expand.make_plan()['tasks'][0];b=budget()
    b.update(tasks=[task],attempt_urls=set(),attempts=0,event=lambda *a,**k:None);b[field]=value
    with pytest.raises(ValueError,match='allowance'):expand.request_once(task,b,lambda *a,**k:pytest.fail('Opened overbudget'))

def test_timeout_is_limited_to_remaining_global_wall_time():
    class Sock:
        def settimeout(self,value):self.timeout=value
    b=budget();b['deadline']=time.monotonic()+.2;sock=Sock()
    r=expand.WireReader(io.BytesIO(b'data'),b,sock)
    assert r.read(4)==b'data' and 0<sock.timeout<=.2

def test_new_output_and_authorization_cannot_reset_used_campaign(tmp_path):
    plan,auth,out=authorized_fixture(tmp_path)
    def fail(**k):raise ValueError('Fixture hold')
    expand.execute(plan,auth,out,fail)
    alias=out.parent/'alias';newauth=out.parent/'alias_authorization.json';obj=expand.read(auth);obj['output']=str(alias)
    expand.save(newauth,obj)
    with pytest.raises(FileExistsError):expand.execute(plan,newauth,alias,lambda **k:None)

@pytest.mark.parametrize('wire,header_unknown',[
    (b'HTTP/1.1 301 Moved\r\nLocation: https://example.org\r\nContent-Length: 4\r\n\r\ndata',False),
    (b'HTTP/1.1 503 Busy\r\nRetry-After: 30\r\nContent-Length: 4\r\n\r\ndata',False),
    (b'not an HTTP status\r\n\r\ndata',True),
    (b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n8\r\npartial',False)])
def test_nonclean_response_conservatively_charges_reserved_remainder_once(wire,header_unknown):
    task=expand.make_plan()['tasks'][0];b=budget();events=[]
    b.update(tasks=[task],attempt_urls=set(),attempts=0,event=lambda event,**k:events.append(dict(event=event,**k)))
    FakeConnection.wire=wire;FakeConnection.requests=[]
    with pytest.raises((ValueError,http.client.HTTPException)):
        expand.request_once(task,b,FakeConnection)
    assert b['body']==1024**2 and 0<b['uncertain_body']<=1024**2
    if header_unknown:assert b['header']==16384 and b['uncertain_header']>0
    assert events[-1]['event']=='request_settled'
    assert events[-1]['cumulative_body_wire_bytes']==1024**2
    assert sum(e.get('observed_bytes',0)+e.get('uncertain_bytes',0) for e in events if e.get('part')=='body')==1024**2

def test_unbuffered_socket_tcp_fragments_do_not_cause_spurious_incomplete_chunk():
    class Fragments(io.BytesIO):
        def read(self,n=-1):return super().read(min(3,n) if n>=0 else 3)
    class FragmentSocket:
        def makefile(self,mode,buffering=None):
            assert buffering==0
            return Fragments(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n8\r\nabcdefgh\r\n0\r\n\r\n')
    class FragmentConnection(FakeConnection):
        def getresponse(self):
            obj=self.response_class(FragmentSocket());obj.begin();return obj
    task=expand.make_plan()['tasks'][0];b=budget()
    b.update(tasks=[task],attempt_urls=set(),attempts=0,event=lambda *a,**k:None)
    body,_=expand.request_once(task,b,FragmentConnection)
    assert body==b'abcdefgh' and b['body']==18 and b['uncertain_body']==0

def test_authorization_expiry_also_bounds_execution_deadline(tmp_path):
    plan,auth,out=authorized_fixture(tmp_path);obj=expand.read(auth)
    obj['expires_utc']=(datetime.now(timezone.utc)+timedelta(seconds=3)).isoformat();auth.write_text(json.dumps(obj))
    remaining=[]
    def inspect(task,b):
        remaining.append(b['deadline']-time.monotonic());raise ValueError('Stop fake transport after deadline inspection')
    result=expand.execute(plan,auth,out,lambda **k:None,inspect)
    assert result['status']=='HOLD' and 0<remaining[0]<=3
