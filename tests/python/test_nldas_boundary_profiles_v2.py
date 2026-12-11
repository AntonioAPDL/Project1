"""Versioned separator repair, spent-attempt preservation and no Rainf repeat."""
from contextlib import nullcontext
from datetime import date,datetime,timedelta,timezone
import gzip
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import qualify_nldas_boundary_profiles_v2 as m
import audit_nldas_boundary_profiles_v2 as audit
from test_nldas_boundary_profiles import native_csv,Connection


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Repair test attempted live network'))


def test_retained_actual_january_rainf_with_blank_separator_independently_replays():
    p=m.Boundary('january1993');old=json.loads((p.previous_root/'receipt.json').read_text())
    ref=old['records'][0]['native_gzip']
    assert m.resources.identity(ref['path'])==ref
    raw=gzip.decompress(Path(ref['path']).read_bytes())
    assert b'\n\nTimestamp (UTC),Data' in raw
    result=p.compare(raw,'precipitation')
    meta,values,daily,blank=audit.read_native(raw,'precipitation',date(1993,1,1),date(1993,1,31))
    assert result['metadata']==meta and result['daily']==daily and len(values)==744 and blank==1
    assert result['boundary_native_reference_count']==0 and result['native_parity_assessment']==m.prior.PARITY
    assert [t['name'] for t in p.tasks()]==['earthdata_auth','soil']


@pytest.mark.parametrize('change',['blank','spaces','malformed','missing_value'])
def test_only_blank_physical_rows_are_skipped(change):
    p=m.prior.Boundary('september2020');raw=native_csv(p,'soil')
    addition=b'\n' if change=='blank' else b'  \t\n' if change=='spaces' else b'BAD NONBLANK ROW\n' if change=='malformed' else b''
    raw=raw.replace(b'Timestamp (UTC),Data\n',addition+b'Timestamp (UTC),Data\n')
    if change=='missing_value':
        rows=raw.splitlines();rows[-1]=rows[-1].split(b',')[0]+b',';raw=b'\n'.join(rows)+b'\n'
    if change in ('blank','spaces'):
        result=m.Boundary('september2020').compare(raw,'soil')
        _,values,_,count=audit.read_native(raw,'soil',p.start,p.end)
        assert result['empty_csv_rows_skipped']==count==1 and len(values)==595
    else:
        with pytest.raises((ValueError,KeyError,ArithmeticError)):m.Boundary('september2020').compare(raw,'soil')
        with pytest.raises((ValueError,KeyError,ArithmeticError)):audit.read_native(raw,'soil',p.start,p.end)


def prepare(tmp_path,monkeypatch,name):
    monkeypatch.setattr(m.resources,'ROOT',tmp_path)
    monkeypatch.setattr(m.resources,'packet_lock',lambda:nullcontext())
    monkeypatch.setattr(m.resources,'guard',lambda *a,**k:None)
    def save(path,value,**kw):
        Path(path).parent.mkdir(parents=True,exist_ok=True);Path(path).write_text(json.dumps(value))
        return m.resources.identity(path)
    monkeypatch.setattr(m.resources,'save',save)
    (tmp_path/'resource.authorization.json').write_text('{}')
    old=m.prior.Boundary(name);base=tmp_path/'history/plans';base.mkdir(parents=True)
    plan=base/(name+'.plan.r01.json');plan.write_text(json.dumps(old.plan()))
    authority=base/(name+'.authority.r01.json')
    def write_authority(p,plan,authority,limits):
        authority.write_text(json.dumps(dict(kind=p.kind,root_review_approved=True,plan=m.resources.identity(plan),
            source_bindings=p.sources(),limits=limits,output=str(p.root),fitting_authorized=False,source_adoption_authorized=False,
            expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat())))
    write_authority(old,plan,authority,m.prior.LIMITS)
    if name=='january1993':
        transport,_=old.transport()
        def old_send(task,budget,authorization):
            raw=b'{"access_token":"secret-old-fixture-token"}' if task['private_response'] else native_csv(old,task['name']).replace(
                b'Timestamp (UTC),Data',b'\nTimestamp (UTC),Data')
            Connection.wire=b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
            return transport(task,budget,authorization,Connection)
        result=old.execute(plan,authority,transport=old_send,credentials=lambda:('private-fixture-user','private-fixture-password'))
        assert result['status']=='HOLD' and result['attempts']==2
    p=m.Boundary(name);plan=base/(name+'.plan.r02.json');plan.write_text(json.dumps(p.plan()))
    authority=base/(name+'.authority.r02.json');write_authority(p,plan,authority,p.limits)
    return p,plan,authority


@pytest.mark.parametrize('name,attempts,cumulative,values',[('january1993',2,4,1483),('september2020',3,3,1195)])
def test_full_repaired_capture_and_independent_composite_replay(tmp_path,monkeypatch,name,attempts,cumulative,values):
    p,plan,authority=prepare(tmp_path,monkeypatch,name);transport,_=p.transport();sent=[]
    def send(task,budget,authorization):
        sent.append(task['name'])
        raw=b'{"access_token":"secret-new-fixture-token"}' if task['private_response'] else native_csv(p,task['name']).replace(
            b'Timestamp (UTC),Data',b'\nTimestamp (UTC),Data')
        Connection.wire=b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
        return transport(task,budget,authorization,Connection)
    result=p.execute(plan,authority,transport=send,credentials=lambda:('private-fixture-user','private-fixture-password'))
    assert result['status']==m.prior.CAPTURED and result['attempts']==attempts
    if name=='january1993':assert sent==['earthdata_auth','soil']
    replay=audit.verify(p.root/'receipt.json')
    assert replay['status']=='PASS' and replay['hourly_values_checked']==values and replay['cumulative_attempts']==cumulative
    assert replay['native_parity_assessment']==m.prior.PARITY
    assert all(b'secret-new-fixture-token' not in x.read_bytes() for x in p.root.iterdir())
    if name=='january1993':
        old=json.loads((p.previous_root/'receipt.json').read_text());old['costs']['body_wire_bytes']=0
        (p.previous_root/'receipt.json').write_text(json.dumps(old))
        with pytest.raises(ValueError):audit.verify(p.root/'receipt.json')


def test_repair_never_mutates_frozen_sources_or_worker_globals():
    old=m.resources.identity(m.prior.__file__);transport_old=m.resources.identity(m.prior.frozen.__file__)
    p=m.Boundary('january1993');transport,_=p.transport()
    assert transport.__code__ is m.prior.frozen.request_once.__code__ and transport.__globals__['LIMITS']==p.limits
    assert m.resources.identity(m.prior.__file__)==old and m.resources.identity(m.prior.frozen.__file__)==transport_old
    assert m.prior.LIMITS['attempts']==3 and p.limits['attempts']==2
