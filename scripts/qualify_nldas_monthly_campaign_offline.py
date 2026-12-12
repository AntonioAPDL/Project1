#!/usr/bin/env python3
"""Bounded fictional monthly integration; no provider/credential entry point.

Three representative months pass through the real new components using local
in-memory HTTP connections. A separate full-calendar fold is metadata fiction,
not physical-data qualification. Small actual fixture artifacts are embedded.
"""
from __future__ import annotations

import base64
import csv
from datetime import datetime,timedelta
import hashlib
import io
import json
from pathlib import Path
import socket
import tempfile
import time
from types import SimpleNamespace

import audit_nldas_monthly_campaign as independent
import nldas_monthly_campaign as campaign
import nldas_monthly_native as native

SELECTED=(0,37,332)
FIXTURE_BYTES_CAP=2*1024**2


def sha(raw): return hashlib.sha256(raw).hexdigest()


def reference(raw,path):
    return dict(path=str(path),bytes=len(raw),sha256=sha(raw))


def monthly_csv(expected,row):
    rain=expected['task_id']=='precipitation'
    first=datetime.fromisoformat((row[4] if rain else row[7]).removesuffix('Z'))
    closing=(row[5] if rain else row[8]).removesuffix('Z')
    metadata=dict(prod_name='NLDAS_FORA0125_H.2.0' if rain else 'NLDAS_NOAH0125_H.2.0',
        doi='10.5067/THUF4J1RLSYG' if rain else '10.5067/T4OW83T8EXDO',
        param_short_name='Rainf' if rain else 'SoilM_0_10cm',unit='kg m-2',undef='-9999',
        begin_time=first.strftime('%Y-%m-%d %H:%M:%S'),end_time=closing.replace('T',' '),
        lat='37.0625',lon='-122.0625',lat_resolution='.125',lon_resolution='.125')
    text=io.StringIO(newline='');writer=csv.writer(text,lineterminator='\n')
    writer.writerows(metadata.items());text.write('\n');writer.writerow(['Timestamp (UTC)','Data'])
    for index in range(row[6 if rain else 9]):
        writer.writerow([(first+timedelta(hours=index)).strftime('%Y-%m-%d %H:%M:%S'),'.5' if rain else '20'])
    return text.getvalue().encode()


class Connection:
    def __init__(self,wire):self.stream=io.BytesIO(wire);self.closed=False
    def makefile(self,*args,**kwargs):return self.stream
    def settimeout(self,*args,**kwargs):pass
    def request(self,*args,**kwargs):pass
    def getresponse(self):
        response=self.response_class(self);response.begin();return response
    def close(self):self.closed=True


class Fixture:
    def __init__(self,root):self.root=root;self.connections=[];self.paths=[]
    def publish(self,event,category):
        if category=='metadata':
            index=event['index'];month=campaign.calendar()[index//3][0]
            path=self.root/('month='+month)/campaign.ROLES[index%3]/'intent.json'
        else:path=self.root/('month='+event['calendar'][0])/'manifest.json'
        path.parent.mkdir(parents=True,exist_ok=True)
        raw=campaign.canonical(event)
        assert self.measured()+len(raw)<=FIXTURE_BYTES_CAP
        ref=native.save_new(path,raw,1024 if category=='metadata' else 131072)
        self.paths.append(path)
        return dict(identity=ref,durable=True)
    def measured(self):
        return sum(p.stat().st_size for p in self.expected_paths() if p.is_file())
    def expected_paths(self):
        paths=[self.root/'receipt.json']
        for month_index in SELECTED:
            month=campaign.calendar()[month_index][0]
            paths.append(self.root/('month='+month)/'manifest.json')
            for role in campaign.ROLES:
                folder=self.root/('month='+month)/role
                paths += [folder/'intent.json',folder/'attempt.jsonl']
                if role!='earthdata_auth':paths += [folder/'native.response.gz',folder/'public.headers.json']
        return paths
    def guard(self,phase,context):
        maximum=context.get('maximum_derived_bytes',0)+context.get('maximum_native_bytes',0) \
            +context.get('maximum_header_bytes',0)+context.get('maximum_metadata_bytes',0)
        return self.measured()+maximum<=FIXTURE_BYTES_CAP
    def runner(self,expected,row):
        output=self.root/('month='+row[0])/expected['task_id'];output.mkdir(parents=True,exist_ok=True)
        journal=campaign.core.AttemptJournal(output/'attempt.jsonl',expected,deadline=time.monotonic()+30)
        body=b'{"access_token":"SYNTHETIC_PRIVATE_MONTH_TOKEN"}' if expected['private_response'] else monthly_csv(expected,row)
        wire=b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(body)).encode()+b'\r\nContent-Type: text/csv\r\n\r\n'+body
        def factory(*args,**kwargs):
            connection=Connection(wire);self.connections.append(connection);return connection
        return native.run_capture(journal,'Basic SYNTHETIC_PRIVATE_BASIC' if expected['private_response']
            else 'Bearer SYNTHETIC_PRIVATE_MONTH_TOKEN',connection_factory=factory,
            known_secrets=('SYNTHETIC_PRIVATE_MONTH_TOKEN','SYNTHETIC_PRIVATE_BASIC'),output=output)


def metadata_result(expected,row,root):
    """Explicit fictional declarations for state arithmetic, never native evidence."""
    base=dict(schema_version=1,at_utc='2026-12-12T04:00:00+00:00',
        attempt_id=expected['attempt_id'],task_id=expected['task_id'])
    events=[dict(base,event='request',**{k:expected[k] for k in ('method','url','body_reservation','header_reservation','private_response')}),
        dict(base,event='response_headers',status=200,headers={}),
        dict(base,event='request_settled',clean=True,body_wire_bytes=10,header_bytes=50,
            uncertain_body_bytes=0,uncertain_header_bytes=0)]
    raw=b''.join(campaign.canonical(event) for event in events)
    account=campaign.audit.reconcile(raw,expected,request_started=None)
    private=expected['private_response'];folder=root/('month='+row[0])/expected['task_id']
    derived=None if private else dict(variable=expected['task_id'],strict_all_nonblank_two_column_precheck=True,
        source_adopted=False,historical_publication_proven=False,
        daily=[{'fictional_metadata_only':True} for _ in range(row[3])],
        service_rows=row[6 if expected['task_id']=='precipitation' else 9])
    descriptor=None if private else dict(complete=True,representation='decoded_http_entity',http_status=200,
        raw_bytes=10,raw_sha256='c'*64,gzip=reference(b'fiction',folder/'native.response.gz'))
    data=dict(kind='nldas_monthly_public_native_capture_v1',accounting=account,
        core_outcome=campaign.core.AttemptOutcome(True,None,False,True,200,{},b'x'*10).report(),
        retention=dict(native_bytes=0 if private else 7,header_bytes=0 if private else 7,
            derived_bytes=0,metadata_bytes=len(raw),files=1 if private else 3),
        journal=reference(raw,folder/'attempt.jsonl'),
        status='PASS_PRIVATE_ACCOUNTING' if private else 'PASS_PUBLIC_CAPTURE',native=descriptor,
        safe_headers=None if private else reference(b'fiction',folder/'public.headers.json'),derived=derived,
        private_authentication_validated=private,acquisition_authorized=False,fitting_authorized=False,
        scientific_source_adopted=False,historical_publication_proven=False,live_acquisition_authorized=False,
        model_fits_started=0,error_category=None,partial_native_withheld_reason=None)
    return SimpleNamespace(journal_raw=raw,report=lambda:data)


def metadata_fold(root):
    publications=[]
    def publish(event,category):
        path=root/('month='+event['calendar'][0])/'manifest.json' if category=='derived' else \
            root/(event['expected']['attempt_id']+'.intent.json')
        raw=campaign.canonical(event);publications.append((category,len(raw)))
        return dict(identity=reference(raw,path),durable=True) # Fictional acknowledgement only.
    state=campaign.Campaign(artifact_root=root,publish=publish,guard=lambda *args:True,
        selected_months=tuple(range(333)),fixed_control_bytes=0)
    while state.snapshot()['status']=='OPEN':
        state.step(lambda expected,row:metadata_result(expected,row,root))
    receipt=state.receipt();summary=receipt['state']
    assert summary['status']=='OFFLINE_SELECTED_SCOPE_COMPLETE' and summary['attempts']==999
    assert summary['completed_months']==333 and summary['costs']==dict(
        attempts=999,body=9990,header=49950,uncertain_body=0,uncertain_header=0)
    assert len(campaign.canonical(receipt))<=32768 and len(publications)==1332
    return dict(kind='FICTIONAL_METADATA_ONLY_CALENDAR_FOLD',months=333,attempt_slots=999,
        publications_simulated=len(publications),costs=summary['costs'],
        receipt_bytes=len(campaign.canonical(receipt)),publication_mode='IN_MEMORY_ACKNOWLEDGEMENTS_ONLY',
        physical_native_responses_generated=0,physical_native_replay_performed=False,
        full_prefix_native_history_qualified=False,production_executor_ready=False)


def build():
    def forbidden(*args,**kwargs):raise AssertionError('Offline fixture forbids real sockets')
    old_socket,old_connect=socket.socket,socket.create_connection
    socket.socket=socket.create_connection=forbidden
    try:
        with tempfile.TemporaryDirectory(prefix='nldas_monthly_fixture_') as temporary:
            root=Path(temporary);fixture=Fixture(root)
            state=campaign.Campaign(artifact_root=root,publish=fixture.publish,guard=fixture.guard,
                selected_months=SELECTED,fixed_control_bytes=0)
            while state.snapshot()['status']=='OPEN':state.step(fixture.runner)
            receipt=state.receipt();assert receipt['state']['status']=='OFFLINE_SELECTED_SCOPE_COMPLETE'
            replay=independent.verify_receipt(receipt,root,selected_months=SELECTED)
            assert replay['status']=='PASS' and replay['attempts']==9 and replay['completed_months']==3
            assert replay['daily_partitions_checked']==170 and replay['native_artifacts_checked']==6
            assert all(c.closed and c.stream.closed for c in fixture.connections)
            raw_receipt=campaign.canonical(receipt)
            native.save_new(root/'receipt.json',raw_receipt,32768)
            artifacts=[];hourly=0
            for path in fixture.expected_paths():
                raw=path.read_bytes()
                assert not any(s in raw for s in (b'SYNTHETIC_PRIVATE_MONTH_TOKEN',b'SYNTHETIC_PRIVATE_BASIC'))
                artifacts.append(dict(relative_path=str(path.relative_to(root)),bytes=len(raw),sha256=sha(raw),
                    raw_base64=base64.b64encode(raw).decode()))
                if path.name=='manifest.json':
                    for record in json.loads(raw)['attempts']:
                        daily=record['daily']
                        if daily is not None:
                            hourly+=daily['service_rows'];value='12.0' if daily['variable']=='precipitation' else '0.2'
                            assert all(item['physical_value']==value for item in daily['daily'])
            assert hourly==4065 and fixture.measured()<=FIXTURE_BYTES_CAP
            fold=metadata_fold(root/'metadata_fiction')
            report=dict(kind='nldas_monthly_campaign_actual_offline_qualification_v1',status='PASS',
                selected_month_indices=list(SELECTED),temporary_artifact_root=str(root),receipt=receipt,
                independent_replay=replay,artifacts=artifacts,artifact_content_bytes=fixture.measured(),
                fixture_retention_cap_bytes=FIXTURE_BYTES_CAP,disk_scratch_cap_bytes=256*1024,
                hourly_values_checked=hourly,daily_partitions_checked=170,actual_fake_HTTP_attempts=9,
                metadata_only_calendar_fold=fold,temporary_artifacts_removed=True,
                real_network_requests=0,credentials_read=False,scientific_data_read=False,
                project_runtime_files_written=0,source_adopted=False,acquisition_authorized=False,
                full_prefix_native_history_qualified=False,production_executor_ready=False,model_fits_started=0)
    finally:
        socket.socket,socket.create_connection=old_socket,old_connect
    names=['qualify_nldas_monthly_campaign_offline.py','nldas_monthly_campaign.py','nldas_monthly_native.py',
        'audit_nldas_monthly_campaign.py','nldas_coalesced_attempt.py','audit_nldas_coalesced_attempt.py',
        'inventory_shared_history_acquisition.py','prepare_first_origin_acquisition_envelope.py',
        'qualify_nldas_boundary_profiles.py','qualify_nldas_giovanni_pilot.py','qualify_usgs_modern_overlap.py']
    report['source_bindings']=[]
    for name in names:
        path=Path(__file__).with_name(name);raw=path.read_bytes()
        report['source_bindings'].append(dict(path='scripts/'+name,bytes=len(raw),sha256=sha(raw)))
    assert len(json.dumps(report,allow_nan=False).encode())<=256*1024
    return report


if __name__=='__main__':print(json.dumps(build(),sort_keys=True,separators=(',',':'),allow_nan=False))
