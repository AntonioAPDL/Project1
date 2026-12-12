#!/usr/bin/env python3
"""Actual bounded fictional session exercise; never reads private credentials."""
from __future__ import annotations

import base64
import hashlib
import io
import json
from pathlib import Path
import socket
import tempfile
import time

import audit_nldas_monthly_campaign as independent
import nldas_monthly_campaign as campaign
import nldas_monthly_native as native
import nldas_monthly_session as session
import qualify_nldas_monthly_campaign_offline as fixtures

SOURCE_VIEW=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_evidence_resolution_20261210_r01/evidence/source_evidence_view.r02.json')
SOURCE_VIEW_SHA='1c0e12e963266b65a68c748823551e5deba6038ccd920d4f76c927de292fe594'
PROFILES=('nldas_fora_rainf_prefix','nldas_noah_soil0_10_prefix')
SELECTED=fixtures.SELECTED


def sha(raw):return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    def pairs(items):
        result={}
        for key,value in items:
            assert key not in result,'Duplicate fixture/evidence key'
            result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite evidence')))


def held_source():
    assert SOURCE_VIEW.is_file() and not SOURCE_VIEW.is_symlink() and SOURCE_VIEW.stat().st_size<=128*1024
    before=SOURCE_VIEW.stat()
    with SOURCE_VIEW.open('rb') as stream:raw=stream.read(128*1024+1)
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert len(raw)==before.st_size<=128*1024 and stamp(SOURCE_VIEW.stat())==stamp(before) and sha(raw)==SOURCE_VIEW_SHA
    data=strict_json(raw)
    assert data['kind']=='scoped_source_evidence_view_v1' and data['source_adopted'] is False
    facts={}
    for name in PROFILES:
        row=data['profiles'][name]
        assert row['numerical_edition_status']==row['publication_status']=='UNKNOWN'
        assert row['complete_consumed_support'] is False and row['accepted_for_model_inputs'] is False
        facts[name]={key:row[key] for key in ('provider_dataset_id','native_field_id','numerical_edition_status','publication_status')}
    return dict(identity=dict(path=str(SOURCE_VIEW),bytes=len(raw),sha256=sha(raw)),profiles=facts)


class HTTPFixture(fixtures.Fixture):
    """Reuse monthly CSV/publication fixtures, verify actual authorization flow."""
    def __init__(self,root):
        super().__init__(root);self.expected=None;self.index=None;self.authorization_checks=[];self.credential_calls=0
        self.private_values=[]
    def publish(self,event,category):
        if category=='fixed_control':
            raw=campaign.canonical(event);assert self.measured()+len(raw)<=fixtures.FIXTURE_BYTES_CAP
            path=self.root/'session_receipt.json';ref=native.save_new(path,raw,32768)
            return dict(identity=ref,durable=True)
        if category=='metadata':self.expected=dict(event['expected']);self.index=event['index']
        return super().publish(event,category)
    def expected_paths(self):
        return [self.root/'session_receipt.json' if p.name=='receipt.json' else p for p in super().expected_paths()]
    def guard(self,phase,context):
        incoming=sum(context.get('maximum_'+category+'_bytes',0) for category in
            ('derived','native','header','metadata','fixed_control'))
        return self.measured()+incoming<=fixtures.FIXTURE_BYTES_CAP
    def credentials(self):
        self.credential_calls+=1
        pair=('FICTITIOUS_MONTHLY_USERNAME','FICTITIOUS_MONTHLY_PASSWORD')
        self.private_values.extend(pair)
        return pair
    def factory(self,*args,**kwargs):
        expected=dict(self.expected);row=campaign.calendar()[self.index//3]
        token='FICTITIOUS_TOKEN_'+row[0].replace('-','')
        self.private_values.append(token)
        owner=self
        class Connection:
            def __init__(self):self.stream=None;self.closed=False
            def connect(self):pass
            def makefile(self,*args,**kwargs):return self.stream
            def settimeout(self,*args,**kwargs):pass
            def request(self,method,path,body=None,headers=None,**kwargs):
                assert method==expected['method']
                private=expected['private_response']
                wanted='Basic '+base64.b64encode(b'FICTITIOUS_MONTHLY_USERNAME:FICTITIOUS_MONTHLY_PASSWORD').decode() if private else 'Bearer '+token
                assert headers['Authorization']==wanted,'Incorrect month/role authentication'
                owner.private_values.extend((wanted,wanted.split(' ',1)[1]))
                owner.authorization_checks.append(dict(attempt_id=expected['attempt_id'],role=expected['task_id'],scheme='Basic' if private else 'Bearer',matched_current_month=True))
                raw=json.dumps(dict(access_token=token),separators=(',',':')).encode() if private else fixtures.monthly_csv(expected,row)
                wire=b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\nContent-Type: text/csv\r\n\r\n'+raw
                self.stream=io.BytesIO(wire)
            def getresponse(self):
                response=self.response_class(self);response.begin();return response
            def close(self):self.closed=True
        connection=Connection();self.connections.append(connection);return connection


def source_bindings():
    names=['qualify_nldas_session_offline.py','nldas_monthly_session.py',
        'qualify_nldas_monthly_campaign_offline.py','nldas_monthly_campaign.py','nldas_monthly_native.py',
        'audit_nldas_monthly_campaign.py','nldas_coalesced_attempt.py','audit_nldas_coalesced_attempt.py',
        'inventory_shared_history_acquisition.py','prepare_first_origin_acquisition_envelope.py',
        'qualify_nldas_boundary_profiles.py','qualify_nldas_giovanni_pilot.py','qualify_usgs_modern_overlap.py']
    result=[]
    for name in names:
        raw=Path(__file__).with_name(name).read_bytes()
        result.append(dict(path='scripts/'+name,bytes=len(raw),sha256=sha(raw)))
    return result


def build():
    source=held_source()
    def forbidden(*args,**kwargs):raise AssertionError('Offline session forbids real sockets')
    old_socket,old_connect=socket.socket,socket.create_connection
    socket.socket=socket.create_connection=forbidden
    try:
        with tempfile.TemporaryDirectory(prefix='nldas_session_fixture_') as temporary:
            root=Path(temporary);fixture=HTTPFixture(root);started=time.monotonic()
            active=session.Session(artifact_root=root,selected_months=SELECTED,fixed_control_bytes=0,
                qualification_gate=lambda phase,context:True,resource_guard=fixture.guard,
                publisher=fixture.publish,credential_loader=fixture.credentials,
                connection_factory=fixture.factory,monotonic=time.monotonic,
                review_deadline=started+60,closeout_deadline=started+90)
            active.run();safe=active.report();receipt=safe['campaign_receipt']
            assert receipt['state']['status']=='OFFLINE_SELECTED_SCOPE_COMPLETE'
            assert safe['closed'] is True and safe['private_state_present'] is False
            assert safe['production_executor_ready'] is False and safe['source_adopted'] is False
            replay=independent.verify_receipt(receipt,root,selected_months=SELECTED)
            assert replay['status']=='PASS' and replay['attempts']==9 and replay['completed_months']==3
            assert replay['daily_partitions_checked']==170 and replay['native_artifacts_checked']==6
            assert fixture.credential_calls==3 and len(fixture.connections)==9
            assert all(c.closed and c.stream is not None and c.stream.closed for c in fixture.connections)
            assert len(fixture.authorization_checks)==9
            assert [r['scheme'] for r in fixture.authorization_checks]==['Basic','Bearer','Bearer']*3
            artifacts=[];hourly=0
            for path in fixture.expected_paths():
                raw=path.read_bytes()
                if path.name=='session_receipt.json':
                    assert safe['receipt_identity']==dict(path=str(path),bytes=len(raw),sha256=sha(raw))
                    assert safe['fixed_closeout_bytes']==len(raw)<=32768
                assert not any(s.encode() in raw for s in fixture.private_values)
                artifacts.append(dict(relative_path=str(path.relative_to(root)),bytes=len(raw),sha256=sha(raw),
                    raw_base64=base64.b64encode(raw).decode()))
                if path.name=='manifest.json':
                    for record in strict_json(raw)['attempts']:
                        daily=record['daily']
                        if daily is not None:
                            hourly+=daily['service_rows'];wanted='12.0' if daily['variable']=='precipitation' else '0.2'
                            assert all(row['physical_value']==wanted for row in daily['daily'])
            assert len(artifacts)==34 and hourly==4065 and fixture.measured()<=fixtures.FIXTURE_BYTES_CAP
            assert not any(s.encode() in campaign.canonical(safe) for s in fixture.private_values)
            calls=dict(credentials=0,publisher=0,connection_factory=0)
            def canary(name):
                def stop(*args,**kwargs):
                    calls[name]+=1;raise AssertionError('Held source reached prohibited callback')
                return stop
            def actual_held_gate(phase,context):
                return all(row['numerical_edition_status']==row['publication_status']=='QUALIFIED'
                    for row in source['profiles'].values())
            held_root=root/'held_source_must_not_create'
            held=session.Session(artifact_root=held_root,selected_months=(0,),fixed_control_bytes=0,
                qualification_gate=actual_held_gate,resource_guard=lambda phase,context:True,
                publisher=canary('publisher'),credential_loader=canary('credentials'),
                connection_factory=canary('connection_factory'),monotonic=time.monotonic,
                review_deadline=started+60,closeout_deadline=started+90)
            held.run();held_report=held.report()
            assert held_report['campaign_receipt'] is None and not held_root.exists()
            assert calls==dict(credentials=0,publisher=0,connection_factory=0)
            assert held_source()==source
            report=dict(kind='nldas_finite_session_actual_offline_qualification_v1',status='PASS',
                selected_month_indices=list(SELECTED),temporary_artifact_root=str(root),session=safe,
                independent_replay=replay,artifacts=artifacts,artifact_content_bytes=fixture.measured(),
                injected_fictional_credential_calls=fixture.credential_calls,
                authorization_checks=fixture.authorization_checks,
                actual_fake_HTTP_attempts=len(fixture.connections),daily_partitions_checked=170,
                hourly_values_checked=hourly,all_fixture_connections_and_streams_closed=True,
                actual_held_source_canary=dict(source=source,session=held_report,callbacks=calls,session_artifacts_created=0),
                fixture_retention_cap_bytes=fixtures.FIXTURE_BYTES_CAP,disk_scratch_cap_bytes=256*1024,
                temporary_artifacts_removed=True,real_network_requests=0,real_credentials_read=False,
                scientific_data_read=False,small_diagnostic_metadata_read=True,project_runtime_files_written=0,
                source_adopted=False,acquisition_authorized=False,full_prefix_native_history_qualified=False,
                production_executor_ready=False,model_fits_started=0)
    finally:socket.socket,socket.create_connection=old_socket,old_connect
    report['source_bindings']=source_bindings()
    assert len(campaign.canonical(report))<=256*1024
    return report


if __name__=='__main__':print(json.dumps(build(),sort_keys=True,separators=(',',':'),allow_nan=False))
