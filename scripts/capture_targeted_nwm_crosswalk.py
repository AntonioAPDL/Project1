#!/usr/bin/env python3
"""Single exact NWM crosswalk metadata/file acquisition; no implicit following.

Uses the established finite wire reader in a private namespace. Each new URL
requires its own reviewed authority, exclusive output and durable ledger.
"""
from datetime import datetime, timezone
import gzip
import http.client
import importlib.util
import json
import os
from pathlib import Path
import ssl
import time
from urllib.parse import urlparse

import shared_release_resources as resources

WIRE = resources.BASE/'common_input_release_20261209_r01/source_correspondence_20261209_r01/gauge_sources.r01/expand_usgs_utc_coverage.py'
WIRE_SHA = '23bc31fc7b116392639e6f6b3d51f27c052f84998f6510d1d1b17320f10b1a39'
RESOURCE = 'd154f19f762c4ee9b74be55f504325d3'
INVENTORY_URL = f'https://www.hydroshare.org/hsapi/resource/{RESOURCE}/files/'
KIND = 'targeted_nwm_crosswalk_single_capture_v1'


def require(value, message):
    if not value:
        raise ValueError(message)


def wire_class(a):
    require(resources.identity(WIRE)['sha256'] == WIRE_SHA, 'Frozen wire helper changed')
    spec = importlib.util.spec_from_file_location('_targeted_nwm_wire', WIRE)
    mod = importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    mod.LIMITS = dict(mod.LIMITS, response_header_bytes=a['header_cap'],
        response_body_wire_bytes=a['body_cap'], timeout_seconds=30)
    return mod.WireReader


def valid_url(url):
    p = urlparse(url)
    require(p.scheme == 'https' and p.netloc == 'www.hydroshare.org' and
        not p.query and not p.fragment and not any(v in p.path for v in ('..','%','//')),
        'Exact canonical HydroShare URL required')
    require(url == INVENTORY_URL or p.path.startswith(f'/resource/{RESOURCE}/data/contents/'),
        'URL outside exact published resource')
    return p


def authority(url, output_name, *, body_cap=256*1024):
    valid_url(url)
    require(output_name in ('inventory_r01','crosswalk_r01'), 'Named exclusive packet required')
    require(type(body_cap) is int and 0 < body_cap <= 2*1024**2, 'Finite body bound required')
    return dict(kind=KIND, root_review_approved=True, url=url, method='GET',
        source=resources.identity(__file__), wire=resources.identity(WIRE),
        resource_authority=resources.identity(resources.ROOT/'resource.authorization.json'),
        output=str(resources.ROOT/'nwm'/output_name), attempts=1, body_cap=body_cap,
        header_cap=16384, ledger_cap=128*1024, retained_cap=body_cap+258*1024,
        workers=1, seconds=90, expires_utc='2026-12-11T20:00:00+00:00',
        redirects=False, retries=False, source_adopted=False, fitting_authorized=False)


def fetch(a, event, connection_factory=None):
    p = valid_url(a['url'])
    remaining=(datetime.fromisoformat(a['expires_utc'])-datetime.now(timezone.utc)).total_seconds()
    require(remaining>0,'Authority expired before transport')
    budget = dict(body=0, header=0, uncertain_body=0, uncertain_header=0,
        deadline=time.monotonic()+min(a['seconds'],remaining), event=event)
    WireReader = wire_class(a)
    connection=response=reader=None
    clean=header_complete=False
    body=bytearray();status=None;headers={};failure=None
    event('request',url=a['url'],method='GET',body_wire_reservation=a['body_cap'],header_reservation=a['header_cap'])
    try:
        def response_class(sock, **kwargs):
            class Unbuffered:
                def makefile(self, mode):return sock.makefile(mode,buffering=0)
            obj=http.client.HTTPResponse(Unbuffered(),**kwargs);original=obj.begin
            def begin():
                nonlocal reader,header_complete
                reader=WireReader(obj.fp,budget,sock)
                obj.fp=reader
                try:
                    result=original();header_complete=True;return result
                finally:reader.header=False
            obj.begin=begin;return obj
        connection=(connection_factory or http.client.HTTPSConnection)(p.hostname,timeout=30,context=ssl.create_default_context())
        connection.response_class=response_class
        if callable(getattr(connection,'connect',None)):connection.connect()
        require(time.monotonic()<budget['deadline'],'Deadline reached after connection; no GET sent')
        connection.request('GET',p.path,headers={'Accept-Encoding':'identity','Connection':'close',
            'Accept':'application/json,text/csv,application/octet-stream,*/*','User-Agent':'Project1-targeted-NWM/1.0'})
        response=connection.getresponse();status=response.status;headers=dict(response.headers)
        event('response_headers',status=status,headers=headers)
        for key in ('Content-Length','Content-Encoding','Transfer-Encoding','Location'):
            require(len(response.headers.get_all(key,[])) <= 1,'Ambiguous response framing')
        length=response.headers.get('Content-Length');transfer=response.headers.get('Transfer-Encoding')
        require(response.headers.get('Content-Encoding') in (None,'','identity'),'Encoded response refused')
        require(transfer in (None,'chunked') and not (length and transfer),'Unsupported response framing')
        require(length is None or length.isdecimal() and int(length)<=a['body_cap'],'Response length exceeds cap')
        while True:
            require(time.monotonic()<budget['deadline'],'Finite body deadline reached')
            raw=response.read(65536)
            if not raw:break
            body.extend(raw)
        require(length is None or len(body)==int(length),'Truncated body')
        clean=True
    except Exception as exc:
        if header_complete and isinstance(exc,http.client.IncompleteRead):
            require(len(body)+len(exc.partial)<=a['body_cap'],'Partial response exceeds body bound')
            body.extend(exc.partial)
        failure=type(exc).__name__+': '+str(exc)[:300]
    finally:
        if not clean:
            charge=max(0,a['body_cap']-budget['body']);budget['body']+=charge;budget['uncertain_body']+=charge
            if charge:event('wire_charge',part='body',observed_bytes=0,uncertain_bytes=charge)
        if not header_complete:
            charge=max(0,a['header_cap']-budget['header']);budget['header']+=charge;budget['uncertain_header']+=charge
            if charge:event('wire_charge',part='header',observed_bytes=0,uncertain_bytes=charge)
        event('settled',body=budget['body'],header=budget['header'],uncertain_body=budget['uncertain_body'],uncertain_header=budget['uncertain_header'])
        if response:response.close()
        if connection:connection.close()
        budget['capture']=dict(body=bytes(body),status=status,headers=headers)
        budget['failure']=failure
    return budget


def execute(authority_path):
    a=json.loads(Path(authority_path).read_text())
    expected=authority(a['url'],Path(a['output']).name,body_cap=a['body_cap'])
    require(a==expected,'Exact reviewed crosswalk authority required')
    require(datetime.now(timezone.utc)<datetime.fromisoformat(a['expires_utc']),'Authority expired')
    root=Path(a['output']);require(not root.exists(),'Packet already attempted; no retry')
    with resources.packet_lock():
        resources.guard(a['retained_cap'],packet='nwm');root.mkdir(parents=True)
        ledger=root/'requests.jsonl'
        with ledger.open('xb'):pass
        def event(kind,**fields):
            raw=(json.dumps(dict(event=kind,at_utc=datetime.now(timezone.utc).isoformat(),**fields),sort_keys=True)+'\n').encode()
            require(ledger.stat().st_size+len(raw)<=a['ledger_cap'],'Durable ledger bound exhausted')
            with ledger.open('ab') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        failure=None
        try:
            result=fetch(a,event)
        except Exception as exc:
            # An incomplete acquisition retains the full ledger reservation.
            result=None;failure=type(exc).__name__+': '+str(exc)[:300]
        capture=result['capture'] if result else dict(body=b'',status=None,headers={})
        raw=capture.pop('body');compressed=gzip.compress(raw,mtime=0)
        require(len(compressed)<=a['body_cap']+1024,'Native compression bound exceeded')
        with (root/'response.gz').open('xb') as f:f.write(compressed);f.flush();os.fsync(f.fileno())
        if result:failure=result['failure']
        native_path=root/'response.gz'
        import hashlib
        native_ref=dict(path=str(native_path.resolve()),bytes=len(compressed),sha256=hashlib.sha256(compressed).hexdigest())
        receipt=dict(kind=KIND,status='CAPTURED' if result and not failure and capture['status']==200 else 'HOLD',
            authority=resources.identity(authority_path),native=native_ref,
            body_bytes=len(raw),response=capture,ledger=resources.identity(ledger),failure=failure,
            costs={k:result[k] for k in ('body','header','uncertain_body','uncertain_header')} if result else None,
            accounting_settled=result is not None,
            unsettled_cap_exposure=None if result else dict(body=a['body_cap'],header=a['header_cap']),
            full_native_response_retained=result is not None and not failure,
            no_following=True,source_adopted=False,model_fits_started=0)
        encoded=(json.dumps(receipt,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
        retained=sum(p.stat().st_size for p in root.iterdir() if p.is_file())
        require(retained+len(encoded)<=a['retained_cap'],'Packet retained cap exceeded')
        resources.save(root/'receipt.json',receipt,packet='nwm')
        return receipt
