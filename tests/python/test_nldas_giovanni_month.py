"""Explicit derivative scope, full January calendars and independent no-network replay."""
from contextlib import nullcontext
from datetime import datetime,timedelta,timezone
import io
import json
from pathlib import Path
import socket
import sys
import time

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import qualify_nldas_giovanni_month as m
import audit_nldas_giovanni_month as audit


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Month test attempted live network'))


def native_csv(name,refs):
    first=datetime(2021,1,1,1 if name=='precipitation' else 6,tzinfo=timezone.utc)
    count=744 if name=='precipitation' else 739;product='FORA' if name=='precipitation' else 'NOAH'
    actual={datetime.fromisoformat(r['endpoint_utc']).isoformat():str(r['native_numeric_record']['native_value'])
            for r in refs if r['product']==product}
    field='Rainf' if name=='precipitation' else 'SoilM_0_10cm'
    metadata=f'prod_name,NLDAS_{product}0125_H.2.0\nparam_short_name,{field}\nunit,kg m-2\nundef,-9999\nlat,37.0625\nlon,-122.0625\nlat_resolution,0.125\nlon_resolution,0.125\nTimestamp (UTC),Data\n'
    return (metadata+''.join((first+timedelta(hours=h)).isoformat()+','+
        actual.get((first+timedelta(hours=h)).isoformat(),'0' if name=='precipitation' else '20')+'\n'
        for h in range(count))).encode()


def test_explicit_profile_preserves_original_globals_and_transport_bytes():
    before=(m.frozen.ROOT,m.frozen.tasks(),m.resources.identity(m.frozen.__file__))
    worker,transport=m.profile()
    assert worker.__globals__['ROOT']==m.ROOT and worker.__globals__ is transport.__globals__
    assert transport.__globals__['tasks']()==m.tasks()
    assert (m.frozen.ROOT,m.frozen.tasks(),m.resources.identity(m.frozen.__file__))==before
    assert '2021-02-01' in m.tasks()[1]['url'] and len(m.references())==56


@pytest.mark.parametrize('name,count,refs',[('precipitation',744,48),('soil',739,8)])
def test_full_month_partitions_and_retained_overlap_are_checked(name,count,refs):
    native=m.references();result=m.compare(native_csv(name,native),name,native)
    assert result['service_rows']==count and result['required_endpoints']==refs and len(result['daily'])==31
    assert result['daily'][0]['date']=='2021-01-01' and result['daily'][-1]['date']=='2021-01-31'
    assert result['status'] in ('EXACT_NUMERIC_INTERFACE_MATCH','CONSISTENT_WITH_ROUNDING_CONDITIONAL')


@pytest.mark.parametrize('change',['gap','duplicate','point','unit','missing','negative'])
def test_calendar_support_quantity_and_missingness_refuse_instead_of_silently_adapting(change):
    refs=m.references();raw=native_csv('precipitation',refs)
    if change=='gap':raw=b'\n'.join(raw.splitlines()[:-1])+b'\n'
    elif change=='duplicate':raw+=raw.splitlines()[-1]+b'\n'
    elif change=='point':raw=raw.replace(b'lat,37.0625',b'lat,37.1875')
    elif change=='unit':raw=raw.replace(b'unit,kg m-2',b'unit,mm')
    else:raw=raw.replace(b'2021-01-31T01:00:00+00:00,0',b'2021-01-31T01:00:00+00:00,'+(b'-9999' if change=='missing' else b'-1'))
    with pytest.raises(ValueError):m.compare(raw,'precipitation',refs)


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


def test_full_isolated_profile_capture_and_independent1483_value_replay(tmp_path,monkeypatch):
    root=tmp_path/'month';monkeypatch.setattr(m,'ROOT',root)
    proof=tmp_path/'spatial.json';proof.write_text(json.dumps(dict(same_regional_rule=True,status='SAMPLED_FIXED_REGIONAL_RULE_CONFORMS',
        selected_node=dict(global_row=96,global_column=23))));monkeypatch.setattr(m,'SPATIAL',proof)
    monkeypatch.setattr(m.resources,'packet_lock',lambda:nullcontext());monkeypatch.setattr(m.resources,'guard',lambda *a,**k:None)
    def save(path,value,**kwargs):
        Path(path).write_text(json.dumps(value));return m.resources.identity(path)
    monkeypatch.setattr(m.resources,'save',save)
    plan=tmp_path/'plan.json';plan.write_text(json.dumps(m.plan()))
    authority=tmp_path/'authority.json';authority.write_text(json.dumps(dict(kind=m.KIND,root_review_approved=True,
        plan=m.resources.identity(plan),source_bindings=m.sources(),limits=m.LIMITS,output=str(root),
        fitting_authorized=False,source_adoption_authorized=False,
        expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat())))
    _,transport=m.profile();refs=m.references()
    def send(task,budget,authorization):
        raw=b'{"access_token":"private-month-fixture-token"}' if task['private_response'] else native_csv(task['name'],refs)
        Connection.wire=b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
        return transport(task,budget,authorization,Connection)
    result=m.execute(plan,authority,transport=send,credentials=lambda:('private-user-x','private-password-x'))
    assert result['status']=='PILOT_CAPTURED_REQUIRES_SOURCE_METADATA_REVIEW' and result['attempts']==3
    report=audit.verify(root/'receipt.json')
    assert report['status']=='PASS' and report['hourly_values_checked']==1483 and report['native_endpoint_comparisons_checked']==56
    assert report['daily_variable_partitions_checked']==62
    assert all(b'private-month-fixture-token' not in p.read_bytes() for p in root.iterdir())
