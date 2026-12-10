"""Finite public/native extraction and private-auth containment, all offline."""
from datetime import datetime, timedelta, timezone
from contextlib import nullcontext
import io
import json
import os
from pathlib import Path
import socket
import sys
import time

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import qualify_nldas_giovanni_pilot as m
import audit_nldas_giovanni_pilot as audit


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Pilot fixture attempted live network'))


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


def budget():
    events=[]
    return dict(deadline=time.monotonic()+30,attempted=set(),event=lambda kind,**fields:events.append(dict(event=kind,**fields))),events


def respond(body,headers=b'',status=b'200 OK'):
    return b'HTTP/1.1 '+status+b'\r\nContent-Length: '+str(len(body)).encode()+b'\r\n'+headers+b'\r\n'+body


def test_exact_fixed_tasks_never_request_a_month_or_adopt_history():
    tasks=m.tasks()
    assert len(tasks)==3 and tasks[0]['url']==m.AUTH_URL and tasks[0]['method']=='POST'
    assert [t['max_body_bytes'] for t in tasks]==[16384,65536,65536]
    assert all(t['url'].startswith(m.SERVICE+'?') and 'location=%5B37.0625%2C-122.0625%5D' in t['url'] for t in tasks[1:])
    assert m.LIMITS['workers']==1 and m.LIMITS['redirects']==m.LIMITS['retries']==0


def test_private_auth_body_and_cookie_are_absent_from_durable_events():
    raw=b'{"access_token":"private-fixture-token"}'
    FakeConnection.wire=respond(raw,b'Set-Cookie: private-cookie\r\nContent-Type: application/json\r\n')
    b,events=budget();status,headers,body=m.request_once(m.tasks()[0],b,'Basic private-basic',FakeConnection)
    assert status==200 and body==raw and m.token_from(body)=='private-fixture-token'
    persisted=json.dumps(events)
    assert not any(x in persisted for x in ('private-fixture-token','private-basic','private-cookie','Set-Cookie','Authorization'))
    settled=events[-1]
    assert settled['clean'] and settled['body_wire_bytes']==len(raw) and settled['header_bytes']>0
    assert settled['uncertain_body_bytes']==settled['uncertain_header_bytes']==0


def test_native_csv_is_returned_without_decoding_or_secret_persistence_and_second_attempt_refused():
    native=b'param_name,Rainf\nTimestamp,Value\n2021-01-02T01:00:00,1.25\n'
    FakeConnection.wire=respond(native,b'Content-Type: text/csv\r\n')
    b,events=budget();status,headers,body=m.request_once(m.tasks()[1],b,'Bearer fixture-token',FakeConnection)
    assert body==native and status==200
    assert 'fixture-token' not in json.dumps(events)
    with pytest.raises(ValueError,match='unattempted'):m.request_once(m.tasks()[1],b,'Bearer fixture-token',FakeConnection)


@pytest.mark.parametrize('headers,status',[(b'Location: https://other.example/private-token\r\n',b'302 Found'),
    (b'Retry-After: 30\r\n',b'429 Too Many Requests'),(b'Content-Encoding: gzip\r\n',b'200 OK'),
    (b'Content-Length: 3\r\n',b'200 OK')])
def test_redirect_rate_limit_compression_and_ambiguous_framing_stop_without_follow_up(headers,status):
    FakeConnection.wire=respond(b'{}',headers,status);b,events=budget()
    with pytest.raises(ValueError):m.request_once(m.tasks()[1],b,'Bearer fixture-token',FakeConnection)
    assert len(b['attempted'])==1 and events[-1]['event']=='request_settled'
    assert events[-1]['uncertain_body_bytes']>0
    assert 'private-token' not in json.dumps(events)


def test_expired_deadline_and_wrong_authentication_type_precede_request():
    b,events=budget();b['deadline']=time.monotonic()-1
    with pytest.raises(ValueError,match='deadline'):m.request_once(m.tasks()[0],b,'Basic fixture',FakeConnection)
    assert not events
    b,events=budget()
    with pytest.raises(ValueError,match='type'):m.request_once(m.tasks()[1],b,'Basic fixture',FakeConnection)
    assert not events


def test_private_credential_metadata_checked_and_no_interactive_fallback(tmp_path):
    p=tmp_path/'.netrc';p.write_text('machine urs.earthdata.nasa.gov login example password hidden\n');p.chmod(0o600)
    assert m.credential_pair(p,environ={})==('example','hidden')
    p.chmod(0o644)
    with pytest.raises(ValueError,match='mode600'):m.credential_pair(p,environ={})
    p.chmod(0o600)
    with pytest.raises(ValueError,match='overrides'):m.credential_pair(p,environ={'NETRC':'other'})


@pytest.mark.parametrize('token',[None,'','a\nb','a b','é','x'*8192])
def test_unreviewed_token_encodings_never_enter_http_header(token):
    with pytest.raises(ValueError):m.token_from(json.dumps(dict(access_token=token)).encode())


def test_public_capture_refuses_echoed_secret_before_disk_retention():
    with pytest.raises(ValueError,match='private material'):m.safe_public_body(b'error fixture-token',('fixture-token',))
    assert m.safe_public_body(b'public CSV',('fixture-token',))==b'public CSV'


def test_server_echoed_authorization_in_selected_header_is_redacted_before_ledger():
    FakeConnection.wire=respond(b'public',b'ETag: fixture-token\r\n')
    b,events=budget();_,headers,_=m.request_once(m.tasks()[1],b,'Bearer fixture-token',FakeConnection)
    assert headers['ETag']=='[redacted]' and 'fixture-token' not in json.dumps(events)


def test_variable_length_metadata_and_utc_csv_time_are_preserved_without_thirteen_line_assumption():
    metadata,rows=m.parse_csv(b'param_name,Rainf\nunits,kg m-2\n\nTimestamp,Value\n2021-01-02T01:00:00,1.25\n2021-01-02T02:00:00,2.5\n')
    assert metadata['units']=='kg m-2' and rows['2021-01-02T01:00:00+00:00']==1.25
    assert len(rows)==2


@pytest.mark.parametrize('content',[b'Timestamp,Value\n2021-01-02T01:00:00,NaN\n',
    b'Timestamp,Value\n2021-01-02T01:00:00-08:00,2\n',
    b'Timestamp,Value\n2021-01-02T01:00:00,1\n2021-01-02T01:00:00,2\n',
    b'<html>not CSV</html>'])
def test_missing_numerical_values_wrong_time_duplicates_and_html_never_qualify(content):
    with pytest.raises(ValueError):m.parse_csv(content)


@pytest.mark.parametrize('name',['precipitation','soil'])
def test_actual_retained_netcdf_reference_support_is_compared_without_new_acquisition(name):
    refs=m.references();product='FORA' if name=='precipitation' else 'NOAH'
    selected=[r for r in refs if r['product']==product]
    text='units,kg m-2\nTimestamp,Value\n'+''.join(
        r['endpoint_utc']+','+str(r['native_numeric_record']['native_value'])+'\n' for r in selected)
    result=m.compare(text.encode(),name,refs)
    assert result['status'] in ('EXACT_NUMERIC_INTERFACE_MATCH','CONSISTENT_WITH_ROUNDING_CONDITIONAL')
    assert result['required_endpoints']==(24 if name=='precipitation' else 4)
    changed=text.replace(str(selected[0]['native_numeric_record']['native_value'])+'\n','12345\n',1)
    assert m.compare(changed.encode(),name,refs)['status']=='NUMERIC_INTERFACE_DIFFERENCE_REQUIRES_REVIEW'


def test_independent_wire_fragment_replay_refuses_changed_settlement():
    raw=b'{"access_token":"private-fixture-token"}'
    FakeConnection.wire=respond(raw)
    b,events=budget();m.request_once(m.tasks()[0],b,'Basic fixture',FakeConnection)
    for event in events:event['recorded_at_utc']='2026-12-10T23:00:00+00:00'
    encode=lambda:(''.join(json.dumps(row)+'\n' for row in events)).encode()
    attempts,totals=audit.ledger(encode(),m.tasks())
    assert attempts==['earthdata_auth'] and totals['body_wire_bytes']==len(raw)
    events[-1]['body_wire_bytes']+=1
    with pytest.raises(ValueError,match='fragment'):audit.ledger(encode(),m.tasks())


def test_full_offline_capture_preserves_public_csv_and_replays_all_native_endpoints(tmp_path,monkeypatch):
    root=tmp_path/'pilot';monkeypatch.setattr(m,'ROOT',root)
    monkeypatch.setattr(m.resources,'packet_lock',lambda:nullcontext())
    monkeypatch.setattr(m.resources,'guard',lambda *a,**k:None)
    def save(path,value,**kwargs):
        Path(path).write_text(json.dumps(value));return m.resources.identity(path)
    monkeypatch.setattr(m.resources,'save',save)
    plan=tmp_path/'plan.json';plan.write_text(json.dumps(m.plan()))
    authority=tmp_path/'authority.json';authority.write_text(json.dumps(dict(kind=m.KIND,root_review_approved=True,
        plan=m.resources.identity(plan),source_bindings=m.sources(),limits=m.LIMITS,output=str(root),
        fitting_authorized=False,source_adoption_authorized=False,
        expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat())))
    refs=m.references()
    def transport(task,budget,authorization):
        if task['name']=='earthdata_auth':raw=b'{"access_token":"private-fixture-token"}'
        else:
            selected=[r for r in refs if r['product']==('FORA' if task['name']=='precipitation' else 'NOAH')]
            raw=('param_unit,kg m-2\nTimestamp,Value\n'+''.join(r['endpoint_utc']+','+
                str(r['native_numeric_record']['native_value'])+'\n' for r in selected)).encode()
        FakeConnection.wire=respond(raw)
        return m.request_once(task,budget,authorization,FakeConnection)
    result=m.execute(plan,authority,transport=transport,credentials=lambda:('private-user-x','private-password-x'))
    assert result['status']=='PILOT_CAPTURED_REQUIRES_SOURCE_METADATA_REVIEW'
    assert result['attempts']==3 and result['costs']['uncertain_body_bytes']==0
    replay=audit.verify(root/'receipt.json')
    assert replay['status']=='PASS' and replay['endpoint_comparisons_checked']==28
    persisted=b''.join(path.read_bytes() for path in root.iterdir())
    assert not any(secret in persisted for secret in (b'private-fixture-token',b'private-user-x',b'private-password-x'))
