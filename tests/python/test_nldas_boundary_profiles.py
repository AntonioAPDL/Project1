"""Offline exact boundary calendars, native metadata, privacy and independent replay."""
from contextlib import nullcontext
from datetime import datetime,timedelta,timezone
import io
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import qualify_nldas_boundary_profiles as m
import audit_nldas_boundary_profiles as audit


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Boundary test attempted network'))


def native_csv(profile,name):
    rain=name=='precipitation';first=datetime.combine(profile.start,datetime.min.time(),timezone.utc)+timedelta(hours=1 if rain else 6)
    count=profile.days*24-(0 if rain else 5)
    rows=dict(prod_name='NLDAS_FORA0125_H.2.0' if rain else 'NLDAS_NOAH0125_H.2.0',
        doi='10.5067/THUF4J1RLSYG' if rain else '10.5067/T4OW83T8EXDO',
        param_short_name='Rainf' if rain else 'SoilM_0_10cm',unit='kg m-2',undef='-9999',
        lat='37.0625',lon='-122.0625',lat_resolution='0.125',lon_resolution='0.125',
        begin_time=first.strftime('%Y-%m-%d %H:%M:%S'),
        end_time=(profile.end+timedelta(days=1)).isoformat()+' 00:00:00',**{'Timestamp (UTC)':'Data'})
    # Nonconstant values detect permutation/arithmetic bugs in both quantities.
    return (''.join(k+','+v+'\n' for k,v in rows.items())+''.join(
        (first+timedelta(hours=h)).isoformat()+','+str((h%7+1)/10 if rain else 20+h%7)+'\n'
        for h in range(count))).encode()


@pytest.mark.parametrize('profile,rain,soil,days',[('january1993',744,739,31),('september2020',600,595,25)])
def test_exact_scope_calendar_daily_arithmetic_and_distinct_parity(profile,rain,soil,days):
    p=m.Boundary(profile);plan=p.plan()
    assert plan['expected_hourly_rows']==dict(precipitation=rain,soil=soil)
    assert plan['native_references']==[] and plan['native_parity_assessment']==m.PARITY
    assert not plan['source_adopted'] and not plan['historical_publication_proven']
    for name,count in [('precipitation',rain),('soil',soil)]:
        raw=native_csv(p,name);result=p.compare(raw,name)
        meta,values,daily=audit.read_native(raw,name,p.start,p.end)
        assert result['metadata']==meta and result['daily']==daily
        assert len(values)==count and len(daily)==days and result['status']==m.CAPTURED
        assert result['boundary_native_reference_count']==0
    if profile=='september2020':
        assert '2020-09-26T00' in p.tasks()[2]['url']
        assert result['daily'][-1]['date']=='2020-09-25'


@pytest.mark.parametrize('profile',['january1993','september2020'])
@pytest.mark.parametrize('change',['gap','duplicate','point','doi','unit','range','missing','negative','soil_exceeds_layer','duplicate_header','nonUTC','reordered'])
def test_producer_and_independent_native_reader_both_refuse(change,profile):
    p=m.Boundary(profile);name='soil' if change=='soil_exceeds_layer' else 'precipitation';raw=native_csv(p,name)
    lines=raw.splitlines()
    if change=='gap':raw=b'\n'.join(lines[:-1])+b'\n'
    elif change=='duplicate':raw+=lines[-1]+b'\n'
    elif change=='point':raw=raw.replace(b'lat,37.0625',b'lat,37.1875')
    elif change=='doi':raw=raw.replace(b'10.5067/THUF4J1RLSYG',b'10.5067/WRONG')
    elif change=='unit':raw=raw.replace(b'unit,kg m-2',b'unit,mm')
    elif change=='range':raw=raw.replace(b'begin_time,1993-01-01',b'begin_time,1993-01-02').replace(b'begin_time,2020-09-01',b'begin_time,2020-09-02')
    elif change=='duplicate_header':raw=b'unit,kg m-2\n'+raw
    elif change=='nonUTC':raw=raw.replace(b'+00:00',b'+01:00')
    elif change=='reordered':lines[-1],lines[-2]=lines[-2],lines[-1];raw=b'\n'.join(lines)+b'\n'
    else:
        value=b'101' if change=='soil_exceeds_layer' else b'-9999' if change=='missing' else b'-1'
        lines[-1]=lines[-1].split(b',')[0]+b','+value;raw=b'\n'.join(lines)+b'\n'
    with pytest.raises((ValueError,KeyError)):p.compare(raw,name)
    with pytest.raises((ValueError,KeyError)):audit.read_native(raw,name,p.start,p.end)


def test_frozen_transport_sources_and_globals_are_preserved():
    before=(m.frozen.ROOT,m.frozen.tasks(),m.resources.identity(m.frozen.__file__))
    p=m.Boundary('january1993');transport,save=p.transport()
    assert transport.__code__ is m.frozen.request_once.__code__
    assert save.__code__ is m.frozen.save_raw.__code__
    assert transport.__globals__ is save.__globals__ and transport.__globals__['ROOT']==p.root
    assert (m.frozen.ROOT,m.frozen.tasks(),m.resources.identity(m.frozen.__file__))==before


class Sock:
    def __init__(self,wire):self.wire=wire
    def makefile(self,*a,**k):return io.BytesIO(self.wire)


class Connection:
    wire=b''
    def __init__(self,*a,**k):pass
    def request(self,*a,**k):pass
    def getresponse(self):
        response=self.response_class(Sock(self.wire));response.begin();return response
    def close(self):pass


def prepare(tmp_path,monkeypatch,name):
    monkeypatch.setattr(m.resources,'ROOT',tmp_path)
    monkeypatch.setattr(m.resources,'packet_lock',lambda:nullcontext())
    monkeypatch.setattr(m.resources,'guard',lambda *a,**k:None)
    def save(path,value,**kw):
        Path(path).parent.mkdir(parents=True,exist_ok=True);Path(path).write_text(json.dumps(value))
        return m.resources.identity(path)
    monkeypatch.setattr(m.resources,'save',save)
    (tmp_path/'resource.authorization.json').write_text('{}')
    p=m.Boundary(name);plan=tmp_path/'plan.json';plan.write_text(json.dumps(p.plan()))
    authority=tmp_path/'authority.json';authority.write_text(json.dumps(dict(kind=p.kind,root_review_approved=True,
        plan=m.resources.identity(plan),source_bindings=p.sources(),limits=m.LIMITS,output=str(p.root),
        fitting_authorized=False,source_adoption_authorized=False,
        expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat())))
    return p,plan,authority


@pytest.mark.parametrize('name,count,parts',[('january1993',1483,62),('september2020',1195,50)])
def test_isolated_secure_capture_and_independent_actual_body_replay(tmp_path,monkeypatch,name,count,parts):
    p,plan,authority=prepare(tmp_path,monkeypatch,name);transport,_=p.transport()
    def send(task,budget,authorization):
        raw=b'{"access_token":"fixture-boundary-secret-token"}' if task['private_response'] else native_csv(p,task['name'])
        Connection.wire=b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
        return transport(task,budget,authorization,Connection)
    r=p.execute(plan,authority,transport=send,credentials=lambda:('boundary-fixture-user','boundary-fixture-password'))
    assert r['status']==m.CAPTURED and r['attempts']==3
    result=audit.verify(p.root/'receipt.json')
    assert result['status']=='PASS' and result['hourly_values_checked']==count and result['daily_variable_partitions_checked']==parts
    assert result['boundary_native_reference_count']==0 and result['native_parity_assessment']==m.PARITY
    assert all(b'fixture-boundary-secret-token' not in x.read_bytes() for x in p.root.iterdir())
    # Producer-reported metadata cannot replace independent native inspection.
    receipt=p.root/'receipt.json';modified=json.loads(receipt.read_text());modified['comparisons'][0]['metadata']['unit']='mm'
    receipt.write_text(json.dumps(modified))
    with pytest.raises(ValueError):audit.verify(receipt)


@pytest.mark.parametrize('change',['expiry','plan','scope','sources'])
def test_changed_authority_refuses_before_credentials_or_transport(tmp_path,monkeypatch,change):
    p,plan,authority=prepare(tmp_path,monkeypatch,'september2020');a=json.loads(authority.read_text())
    if change=='expiry':a['expires_utc']='2020-01-01T00:00:00+00:00'
    elif change=='plan':a['plan']['sha256']='0'*64
    elif change=='scope':a['source_adoption_authorized']=True
    else:a['source_bindings']=[]
    authority.write_text(json.dumps(a))
    with pytest.raises(ValueError):p.execute(plan,authority,credentials=lambda:pytest.fail('Credentials accessed after refusal'))


@pytest.mark.parametrize('failure',['wrong_metadata','private_echo','http_error'])
def test_stopped_failure_settles_costs_without_followup_or_private_capture(tmp_path,monkeypatch,failure):
    p,plan,authority=prepare(tmp_path,monkeypatch,'january1993');transport,_=p.transport()
    def send(task,budget,authorization):
        if task['private_response']:raw=b'{"access_token":"fixture-boundary-secret-token"}';status=b'200 OK'
        else:
            raw=native_csv(p,task['name']);status=b'503 Unavailable' if failure=='http_error' else b'200 OK'
            if failure=='wrong_metadata':raw=raw.replace(b'unit,kg m-2',b'unit,mm')
            elif failure=='private_echo':raw+=b'fixture-boundary-secret-token'
        Connection.wire=b'HTTP/1.1 '+status+b'\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
        return transport(task,budget,authorization,Connection)
    result=p.execute(plan,authority,transport=send,credentials=lambda:('boundary-fixture-user','boundary-fixture-password'))
    assert result['status']=='HOLD' and result['attempts']==2
    replay=audit.verify(p.root/'receipt.json')
    assert replay['status']=='PASS' and replay['pilot_status']=='HOLD'
    assert replay['costs']['uncertain_body_bytes']==0 and not (p.root/'soil.response.gz').exists()
    assert all(b'fixture-boundary-secret-token' not in x.read_bytes() for x in p.root.iterdir())
