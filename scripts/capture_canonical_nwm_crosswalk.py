#!/usr/bin/env python3
"""One explicitly admitted canonical-URL follow-up to a retained HTTP301.

The old request and source remain immutable. No redirect is followed by the
transport; this new request is bound to the server's exact trailing-slash URL.
"""
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urljoin

import capture_targeted_nwm_crosswalk as transport
import shared_release_resources as resources

KIND='targeted_nwm_crosswalk_canonical_capture_v1'
OLD=resources.ROOT/'nwm/crosswalk_r01/receipt.json'
OUTPUT=resources.ROOT/'nwm/crosswalk_canonical_r01'
URL=f'https://www.hydroshare.org/resource/{transport.RESOURCE}/data/contents/RouteLinks.tar.gz/'


def authority():
    old=json.loads(OLD.read_text())
    headers={k.lower():v for k,v in old['response']['headers'].items()}
    require=resources.require
    require(old['response']['status']==301 and old['accounting_settled'] is True and
        bool(headers.get('location')) and urljoin(URL,headers['location'])==URL and old['costs']['body']==0 and
        not old['costs']['uncertain_body'] and not old['costs']['uncertain_header'],
        'Retained settled canonical redirect required')
    a=transport.authority(URL,'crosswalk_r01',body_cap=600*1024)
    a.update(kind=KIND,source=resources.identity(__file__),transport_source=resources.identity(transport.__file__),
        prior_redirect=resources.identity(OLD),output=str(OUTPUT),
        changed_precondition='Exact server-provided canonical trailing slash; original attempt remains spent')
    return a


def execute(path):
    a=json.loads(Path(path).read_text());resources.require(a==authority(),'Exact canonical follow-up authority required')
    resources.require(datetime.now(timezone.utc)<datetime.fromisoformat(a['expires_utc']),'Authority expired')
    resources.require(not OUTPUT.exists(),'Canonical packet already attempted')
    with resources.packet_lock():
        resources.guard(a['retained_cap'],packet='nwm');OUTPUT.mkdir()
        ledger=OUTPUT/'requests.jsonl'
        with ledger.open('xb'):pass
        def event(kind,**fields):
            raw=(json.dumps(dict(event=kind,at_utc=datetime.now(timezone.utc).isoformat(),**fields),sort_keys=True)+'\n').encode()
            resources.require(ledger.stat().st_size+len(raw)<=a['ledger_cap'],'Finite durable ledger exceeded')
            with ledger.open('ab') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        result=None;failure=None
        try:result=transport.fetch(a,event)
        except Exception as exc:failure=type(exc).__name__
        capture=result['capture'] if result else dict(body=b'',status=None,headers={})
        raw=capture.pop('body');packed=gzip.compress(raw,mtime=0)
        if result:failure=result['failure']
        resources.require(len(packed)<=a['body_cap']+1024,'Native gzip bound exceeded')
        p=OUTPUT/'response.gz'
        with p.open('xb') as f:f.write(packed);f.flush();os.fsync(f.fileno())
        receipt=dict(kind=KIND,status='CAPTURED' if result and not failure and capture['status']==200 else 'HOLD',
            authority=resources.identity(path),native=resources.identity(p),body_bytes=len(raw),response=capture,
            ledger=resources.identity(ledger),failure=failure,
            costs={k:result[k] for k in ('body','header','uncertain_body','uncertain_header')} if result else None,
            accounting_settled=result is not None,
            unsettled_cap_exposure=None if result else dict(body=a['body_cap'],header=a['header_cap']),
            full_native_response_retained=result is not None and not failure,
            source_adopted=False,model_fits_started=0,no_following=True)
        encoded=(json.dumps(receipt,indent=2,sort_keys=True)+'\n').encode()
        resources.require(sum(p.stat().st_size for p in OUTPUT.iterdir())+len(encoded)<=a['retained_cap'],'Packet retention bound exceeded')
        resources.save(OUTPUT/'receipt.json',receipt,packet='nwm')
        return receipt
