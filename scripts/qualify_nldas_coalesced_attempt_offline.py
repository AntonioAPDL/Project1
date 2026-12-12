#!/usr/bin/env python3
"""Synthetic single-attempt qualification only; never a provider request.

Temporary journals are independently replayed and embedded in sanitized stdout.
No credentials, scientific files, runtime authority or real socket are used.
"""
from __future__ import annotations

import hashlib
import io
import json
import socket
import tempfile
from pathlib import Path
import time
from urllib.parse import urlencode

import audit_nldas_coalesced_attempt as audit
import nldas_coalesced_attempt as core


class FixtureConnection:
    def __init__(self, raw):
        self.stream=io.BytesIO(raw)
        self.closed=False

    def makefile(self,*args,**kwargs): return self.stream
    def settimeout(self,*args,**kwargs): pass
    def request(self,*args,**kwargs): pass

    def getresponse(self):
        response=self.response_class(self)
        response.begin()
        return response

    def close(self): self.closed=True


class RefuseSettlement(core.AttemptJournal):
    def _append(self,event,fields):
        if event=='request_settled': raise OSError('Synthetic settlement refusal')
        return super()._append(event,fields)


class RefuseReservation(core.AttemptJournal):
    def _append(self,event,fields):
        if event=='request': raise OSError('Synthetic reservation refusal')
        return super()._append(event,fields)


def expected(name,private=False):
    return dict(attempt_id='offline-'+name,task_id='earthdata_auth' if private else 'precipitation',
        method='POST' if private else 'GET',
        url=core.frozen.AUTH_URL if private else core.frozen.SERVICE+'?'+urlencode(dict(
            data='NLDAS_FORA0125_H_2_0_Rainf',location='[37.0625,-122.0625]',
            time='1993-01-01T01:00:00/1993-02-01T00:00:00')),
        body_reservation=16384 if private else 65536,header_reservation=16384,
        private_response=private)


def build():
    def forbidden(*args,**kwargs): raise AssertionError('Offline fixture forbids real sockets')
    old_socket,old_connect=socket.socket,socket.create_connection
    socket.socket=socket.create_connection=forbidden
    cases=[]
    payload=b'{"access_token":"synthetic-private-token"}'
    ordinary=b'HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\nabc'
    chunk=b'3\r\nabc\r\n0\r\nX-Test: value\r\n\r\n'
    specifications=[
        ('content_length',ordinary,core.AttemptJournal,False,True,'SETTLED'),
        ('chunked_trailer',b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n'+chunk,
            core.AttemptJournal,False,True,'SETTLED'),
        ('interim_100',b'HTTP/1.1 100 Continue\r\n\r\n'+ordinary,
            core.AttemptJournal,False,True,'SETTLED'),
        ('private_auth',b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(payload)).encode()+b'\r\n\r\n'+payload,
            core.AttemptJournal,True,True,'SETTLED'),
        ('http_500',ordinary.replace(b'200 OK',b'500 Internal Server Error'),
            core.AttemptJournal,False,True,'SETTLED'),
        ('truncated_entity',ordinary.replace(b'Length: 3',b'Length: 8'),
            core.AttemptJournal,False,False,'SETTLED'),
        ('settlement_refused',ordinary,RefuseSettlement,False,False,'HOLD_AMBIGUOUS'),
        ('reservation_refused',ordinary,RefuseReservation,False,False,'HOLD_AMBIGUOUS'),
    ]
    try:
        with tempfile.TemporaryDirectory(prefix='nldas_attempt_offline_') as temporary:
            for name,wire,kind,private,complete,replayed in specifications:
                connections=[]
                def factory(*args,**kwargs):
                    connection=FixtureConnection(wire); connections.append(connection); return connection
                contract=expected(name,private)
                journal=kind(Path(temporary)/(name+'.jsonl'),contract,deadline=time.monotonic()+30)
                outcome=core.exercise_attempt(journal,'Basic synthetic-private-basic' if private
                    else 'Bearer synthetic-private-token',connection_factory=factory)
                raw=journal.path.read_bytes() if journal.path.exists() else None
                account=audit.reconcile(raw,contract,request_started=outcome.attempt_marked)
                assert outcome.completed is complete and account['status']==replayed
                assert all(c.closed and c.stream.closed for c in connections)
                assert len(connections)==(0 if name=='reservation_refused' else 1)
                if outcome.completed:
                    expected_wire_body=len(chunk) if name=='chunked_trailer' else len(payload) if private else 3
                    assert account['costs']['body']==expected_wire_body
                    assert account['costs']['uncertain_body']==account['costs']['uncertain_header']==0
                if name=='http_500': assert outcome.status==500 and account['source_adopted'] is False
                if name=='truncated_entity': assert account['costs']['body']==contract['body_reservation']
                if raw:
                    assert len(raw)<=8192 and max(map(len,raw.splitlines(keepends=True)))<=1024
                    assert b'synthetic-private' not in raw and payload not in raw
                    assert all(row.get('headers')=={} for row in map(json.loads,raw.splitlines())
                        if row['event']=='response_headers')
                cases.append(dict(name=name,expected=contract,outcome=outcome.report(),accounting=account,
                    connections_created=len(connections),all_created_resources_closed=True,
                    journal_raw_utf8=None if raw is None else raw.decode()))
    finally:
        socket.socket, socket.create_connection=old_socket,old_connect
    paths=[Path(__file__),Path(core.__file__),Path(audit.__file__),
        Path(core.frozen.__file__),Path(core.frozen.wire.__file__)]
    sources=[]
    for path in paths:
        raw=path.read_bytes(); sources.append(dict(path='scripts/'+path.name,bytes=len(raw),
            sha256=hashlib.sha256(raw).hexdigest()))
    return dict(kind='nldas_coalesced_attempt_actual_offline_qualification_v1',status='PASS',
        source_bindings=sources,cases=cases,case_count=len(cases),
        real_network_requests=0,credentials_read=False,scientific_data_read=False,
        runtime_files_written=0,temporary_journals_removed=True,source_adopted=False,
        acquisition_authorized=False,full_history_executor_implemented=False,model_fits_started=0)


if __name__=='__main__':
    print(json.dumps(build(),indent=2,sort_keys=True,allow_nan=False))
