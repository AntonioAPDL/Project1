#!/usr/bin/env python3
"""One bounded wet-day Giovanni interface pilot; never a historical input release.

One private Earthdata authentication POST and two exact public time-series GETs.
Credentials and token remain in memory. Authentication payloads are never saved.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import gzip
import hashlib
import http.client
import io
import json
import logging
import math
import netrc
import os
from pathlib import Path
import ssl
import stat
import time
from urllib.parse import urlencode, urlparse

import qualify_usgs_modern_overlap as wire
import shared_release_resources as resources

ROOT = resources.ROOT/'history/giovanni_pilot_r01'
REFERENCE = resources.BASE/'nldas_daily_comparison_20261207_r01/receipt.json'
KIND = 'nldas_giovanni_wet_day_interface_pilot_v1'
AUTH_URL = 'https://urs.earthdata.nasa.gov/api/users/find_or_create_token'
SERVICE = 'https://api.giovanni.earthdata.nasa.gov/timeseries'
LIMITS = dict(attempts=3, auth_attempts=1, scientific_gets=2, body_wire_bytes=144*1024,
              response_header_bytes=16*1024, header_bytes=48*1024, retained_bytes=512*1024,
              execution_seconds=360, request_seconds=120, retries=0, redirects=0, workers=1)
FIELDS = [('precipitation','NLDAS_FORA0125_H_2_0_Rainf','2021-01-02T01:00:00'),
          ('soil','NLDAS_NOAH0125_H_2_0_SoilM_0_10cm','2021-01-02T06:00:00')]
require = resources.require


def now():
    return datetime.now(timezone.utc).isoformat()


def tasks():
    rows = [dict(name='earthdata_auth', method='POST', url=AUTH_URL, max_body_bytes=16*1024, private_response=True)]
    rows += [dict(name=name, method='GET', url=SERVICE+'?'+urlencode(dict(
        data=identifier, location='[37.0625,-122.0625]', time=start+'/2021-01-03T00:00:00')),
        max_body_bytes=64*1024, private_response=False) for name,identifier,start in FIELDS]
    return rows


def sources():
    return [resources.identity(p) for p in (__file__,resources.__file__,wire.__file__,
                                          Path(__file__).with_name('audit_nldas_giovanni_pilot.py'))]


def references():
    receipt = json.loads(REFERENCE.read_text()); result = []
    for record in receipt['records']:
        if record['target_day'] != '2021-01-02':
            continue
        ref = resources.identity(record['subset_file'])
        require(ref['bytes'] == record['body_identity']['bytes'] and ref['sha256'] == record['body_identity']['sha256'],
                'Retained DAP native subset changed')
        require(record['status'] == 200 and record['outcome'] == 'qualified', 'Qualified DAP reference required')
        result.append(dict(product=record['product'], field=record['field'], endpoint_utc=record['endpoint_utc'],
                           native_subset=ref, native_numeric_record=record['numeric']))
    require(len(result) == 28 and sum(r['product'] == 'FORA' for r in result) == 24,
            'Existing wet-day reference must contain24 rain and4 soil samples')
    return result


def plan():
    return dict(kind=KIND, limits=LIMITS, tasks=tasks(), source_bindings=sources(),
        reference_receipt=resources.identity(REFERENCE), native_references=references(),
        point=[37.0625,-122.0625], diagnostic_day='2021-01-02',
        interpretation='Previously decoded wet-day point as interface diagnostic; outside adopted older prefix',
        authentication='Existing private.netrc; same single find_or_create_token POST used by pinned earthaccess0.17',
        official_tutorial='https://github.com/nasa/gesdisc-tutorials/blob/main/notebooks/How_to_Access_GiC_Time_Series_Service.ipynb',
        source_adopted=False, spatial_definition_changed=False, historical_publication_proven=False,
        full_history_acquisition_authorized=False, fitting_authorized=False,
        credential_retention=False, auth_body_retention=False, article_changed=False)


def credential_pair(path=None, environ=None):
    env = os.environ if environ is None else environ
    require(not any(k in env for k in ('NETRC','EARTHDATA_USERNAME','EARTHDATA_PASSWORD','EARTHDATA_TOKEN')),
            'Resolve private authentication environment overrides before this fixed pilot')
    p = Path.home()/'.netrc' if path is None else Path(path)
    s = p.lstat()
    require(stat.S_ISREG(s.st_mode) and stat.S_IMODE(s.st_mode) == 0o600 and s.st_uid == os.geteuid(),
            'Private owned mode600.netrc required')
    pair = netrc.netrc(str(p)).authenticators('urs.earthdata.nasa.gov')
    require(pair is not None and pair[0] and pair[2], 'Earthdata private credentials unavailable')
    require(all('\n' not in x and '\r' not in x for x in (pair[0],pair[2])), 'Invalid private credential encoding')
    return pair[0], pair[2]


def request_once(task, budget, authorization, connection_factory=None):
    """Count native HTTP framing without recording Authorization or private payloads."""
    require(task in tasks() and task['name'] not in budget['attempted'], 'Exact unattempted pilot task required')
    require(time.monotonic() < budget['deadline'], 'Pilot deadline reached')
    require(isinstance(authorization,str) and '\r' not in authorization and '\n' not in authorization,
            'Memory-only private authorization required')
    is_auth = task['private_response']
    require(authorization.startswith('Basic ' if is_auth else 'Bearer '), 'Wrong private authorization type')
    cap = task['max_body_bytes']; budget['attempted'].add(task['name'])
    require(len(budget['attempted']) <= 3, 'Pilot attempt ceiling')
    b = dict(body=0, header=0, uncertain_body=0, uncertain_header=0,
             deadline=min(budget['deadline'],time.monotonic()+LIMITS['request_seconds']),
             event=lambda kind,**fields:budget['event'](kind,name=task['name'],**fields))
    budget['event']('request', name=task['name'], method=task['method'], url=task['url'],
                    body_reservation=cap, header_reservation=LIMITS['response_header_bytes'], private_response=is_auth)
    clean = headers_complete = False; response = connection = None
    parsed = urlparse(task['url'])
    try:
        def response_class(sock,**kwargs):
            class Unbuffered:
                def makefile(self,mode):return sock.makefile(mode,buffering=0)
            obj = http.client.HTTPResponse(Unbuffered(),**kwargs); original = obj.begin
            def begin():
                nonlocal headers_complete
                reader = wire.WireReader(obj.fp,b,cap,sock); obj.fp=reader
                try:
                    result=original();headers_complete=True;return result
                finally:reader.header=False
            obj.begin=begin;return obj
        connection=(connection_factory or http.client.HTTPSConnection)(parsed.hostname,
            timeout=min(30,max(.001,b['deadline']-time.monotonic())),context=ssl.create_default_context())
        connection.response_class=response_class
        if hasattr(connection,'connect'):connection.connect()
        require(time.monotonic()<b['deadline'],'Pilot deadline before send')
        connection.request(task['method'],parsed.path+('?' + parsed.query if parsed.query else ''),
            body=b'' if is_auth else None,headers=dict(Authorization=authorization,Accept='application/json' if is_auth else 'text/csv',
            **{'Accept-Encoding':'identity','Connection':'close','User-Agent':'Project1-bounded-Giovanni-diagnostic/1.0'}))
        response=connection.getresponse()
        headers={k:v for k,v in response.headers.items() if k.lower() in
                 ('content-type','content-length','transfer-encoding','content-encoding','date','etag','last-modified')}
        private_header_value=authorization.split(' ',1)[1]
        headers={k:('[redacted]' if private_header_value in v else v) for k,v in headers.items()}
        # Set-Cookie, Location, authentication challenge and Authorization are
        # deliberately absent from all persisted records, including failures.
        budget['event']('response_headers',name=task['name'],status=response.status,headers=headers)
        require(not response.headers.get('Location') and not response.headers.get('Retry-After'),
                'Redirect or rate limit; stop without follow-up')
        require(response.headers.get('Content-Encoding') in (None,'','identity'),'Compression refused')
        require(all(len(response.headers.get_all(k,[]))<=1 for k in
            ('Content-Length','Transfer-Encoding','Content-Encoding','Location','Retry-After')),'Ambiguous response framing')
        transfer=response.headers.get('Transfer-Encoding'); declared=response.headers.get('Content-Length')
        require(transfer in (None,'chunked') and not(transfer and declared),'Unsupported framing')
        require(declared is None or declared.isdecimal() and 0<int(declared)<=cap,'Response exceeds finite cap')
        body=bytearray()
        while True:
            require(time.monotonic()<b['deadline'],'Pilot request deadline reached')
            block=response.read(8192)
            if not block:break
            body.extend(block)
        require(body and (declared is None or len(body)==int(declared)),'Empty/truncated response')
        clean=True
        return response.status,headers,bytes(body)
    finally:
        if not clean:
            missing=max(0,cap-b['body']);b['body']+=missing;b['uncertain_body']+=missing
            if missing:budget['event']('wire_charge',name=task['name'],part='body',observed_bytes=0,uncertain_bytes=missing)
        if not headers_complete:
            missing=max(0,LIMITS['response_header_bytes']-b['header']);b['header']+=missing;b['uncertain_header']+=missing
            if missing:budget['event']('wire_charge',name=task['name'],part='header',observed_bytes=0,uncertain_bytes=missing)
        budget['event']('request_settled',name=task['name'],clean=clean,
                        body_wire_bytes=b['body'],header_bytes=b['header'],
                        uncertain_body_bytes=b['uncertain_body'],uncertain_header_bytes=b['uncertain_header'])
        try:
            if response:response.close()
        finally:
            if connection:connection.close()


def token_from(raw):
    value=json.loads(raw)
    token=value.get('access_token')
    require(isinstance(token,str) and 0<len(token)<8192 and token.isascii() and
            all(32<ord(c)<127 for c in token),'Unreviewed Earthdata token response')
    return token


def safe_public_body(raw,secrets):
    require(all(secret.encode() not in raw for secret in secrets if secret),
            'Response contained private material; not retained')
    return raw


def parse_csv(raw):
    """Inspect actual variable-length metadata; no fixed thirteen-header assumption."""
    import csv
    text=raw.decode('utf-8-sig');lines=text.splitlines(); metadata={};rows=[]
    for fields in csv.reader(lines):
        if len(fields)<2:continue
        key=fields[0].strip()
        try:
            when=datetime.fromisoformat(key.replace('Z','+00:00'))
        except ValueError:
            if key and fields[1:]:metadata[key]=','.join(fields[1:]).strip()
            continue
        require(len(fields)==2 and len(fields[1])<=64,'One value per timestamp required')
        # NASA tutorial explicitly defines timestamp strings as UTC; preserve
        # that declared convention when service CSV omits an offset.
        when=when.replace(tzinfo=timezone.utc) if when.tzinfo is None else when
        require(when.utcoffset()==timedelta(0),'UTC service timestamps required')
        try:value=Decimal(fields[1])
        except InvalidOperation:raise ValueError('Unreviewed CSV numerical encoding') from None
        require(value.is_finite(),'Finite pilot value required')
        rows.append((when.isoformat(),value))
    require(rows and len(dict(rows))==len(rows) and rows==sorted(rows),'Unique increasing CSV timestamps required')
    return metadata,dict(rows)


def compare(raw,name,native_refs):
    import netCDF4
    import numpy as np
    metadata,values=parse_csv(raw)
    product,field=('FORA','Rainf') if name=='precipitation' else ('NOAH','SoilM_0_10cm')
    selected=[r for r in native_refs if r['product']==product]; comparisons=[]
    for r in selected:
        p=Path(r['native_subset']['path']);require(resources.identity(p)==r['native_subset'],'Native comparison reference changed')
        with netCDF4.Dataset('retained_pilot',memory=p.read_bytes()) as data:
            require(data[field].shape==(1,3,3) and float(data['lat'][1])==37.0625 and
                    float(data['lon'][1])==-122.0625,'Retained native point differs')
            raw_value=data[field][0,1,1]
            require(not np.ma.is_masked(raw_value),'Retained native point is missing')
            native=float(raw_value);units=data[field].units
        timestamp=datetime.fromisoformat(r['endpoint_utc']).isoformat()
        require(timestamp in values,'Giovanni missing required native endpoint')
        observed=values[timestamp];difference=abs(observed-Decimal.from_float(native))
        resolution=Decimal(1).scaleb(observed.as_tuple().exponent)
        comparisons.append(dict(endpoint_utc=timestamp,native=native,service_reported_decimal=str(observed),
                                absolute_difference=str(difference),reported_decimal_resolution=str(resolution),
                                native_units=units,exactly_equal=difference==0,
                                consistent_with_round_to_nearest_last_decimal=difference<=resolution/2))
    require(len(selected)==(24 if name=='precipitation' else 4),'Complete native-day reference cardinality')
    exact=all(c['exactly_equal'] for c in comparisons)
    rounding=all(c['consistent_with_round_to_nearest_last_decimal'] for c in comparisons)
    status=('EXACT_NUMERIC_INTERFACE_MATCH' if exact else 'CONSISTENT_WITH_ROUNDING_CONDITIONAL' if rounding
            else 'NUMERIC_INTERFACE_DIFFERENCE_REQUIRES_REVIEW')
    return dict(status=status,
                variable=name,metadata=metadata,service_rows=len(values),required_endpoints=len(selected),
                comparison=comparisons,maximum_absolute_difference=str(max(Decimal(c['absolute_difference']) for c in comparisons)),
                rounding_interpretation='Conditional on round-to-nearest at the literal last reported decimal; service rounding method unproven',
                byte_equivalence_proven=False,units_support_lineage_accepted=False,
                historical_publication_proven=False,source_adopted=False)


def save_raw(path,raw):
    require(sum(p.stat().st_size for p in ROOT.rglob('*') if p.is_file())+len(raw)
            <=LIMITS['retained_bytes']-64*1024,'Preserve local final receipt reserve')
    with Path(path).open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return resources.identity(path)


def execute(plan_path,authority_path,transport=request_once,credentials=credential_pair):
    current=plan();plan_ref=resources.identity(plan_path)
    require(json.loads(Path(plan_path).read_text())==current,'Exact frozen pilot plan required')
    authority=json.loads(Path(authority_path).read_text())
    require(authority.get('kind')==KIND and authority.get('root_review_approved') is True and
            authority.get('plan')==plan_ref and authority.get('source_bindings')==sources() and
            authority.get('limits')==LIMITS and authority.get('output')==str(ROOT) and
            authority.get('fitting_authorized') is False and authority.get('source_adoption_authorized') is False,
            'Exact root-reviewed pilot authority required')
    expiry=datetime.fromisoformat(authority['expires_utc']);require(datetime.now(timezone.utc)<expiry,'Expired pilot authority')
    require(not ROOT.exists(),'One fresh pilot; existing attempts are never reset')
    username,password=credentials() # Local metadata/parse preflight precedes every HTTP request.
    with resources.packet_lock():
        resources.guard(LIMITS['retained_bytes'],packet='history')
        require(not ROOT.exists(),'Another pilot owner already started');ROOT.mkdir(parents=True)
        deadline=time.monotonic()+min(LIMITS['execution_seconds'],(expiry-datetime.now(timezone.utc)).total_seconds())
        report=dict(kind=KIND,status='STARTED',plan=plan_ref,authority=resources.identity(authority_path),
                    resource_authorization=resources.identity(resources.ROOT/'resource.authorization.json'),
                    source_bindings=sources(),started_utc=now(),records=[],comparisons=[],
                    source_adopted=False,spatial_definition_changed=False,historical_publication_proven=False,
                    fitting_authorized=False,model_fits_started=0,article_changed=False,full_history_acquired=False,
                    auth_body_retained=False,credentials_retained=False,token_retained=False)
        events=[];ledger_bytes=0
        def event(kind,**fields):
            nonlocal ledger_bytes
            row=dict(event=kind,recorded_at_utc=now(),**fields);encoded=(json.dumps(row,sort_keys=True)+'\n').encode()
            cap=64*1024 if kind=='request_settled' or (kind=='wire_charge' and fields.get('uncertain_bytes',0)>0) else 52*1024
            require(ledger_bytes+len(encoded)<=cap,'Bounded durable pilot ledger with settlement reserve')
            with (ROOT/'requests.jsonl').open('ab') as stream:
                stream.write(encoded);stream.flush();os.fsync(stream.fileno())
            ledger_bytes+=len(encoded)
            events.append(row)
        budget=dict(deadline=deadline,attempted=set(),event=event)
        token=None
        try:
            encoded=base64.b64encode((username+':'+password).encode()).decode()
            status,_,raw=transport(tasks()[0],budget,'Basic '+encoded)
            require(status==200,'Earthdata authentication did not complete')
            token=token_from(raw);del raw,encoded
            report['authentication']='COMPLETED_PRIVATE_RESPONSE_DISCARDED'
            for task in tasks()[1:]:
                status,headers,raw=transport(task,budget,'Bearer '+token)
                raw=safe_public_body(raw,(token,username,password))
                archive=gzip.compress(raw,compresslevel=9,mtime=0)
                reference=save_raw(ROOT/(task['name']+'.response.gz'),archive)
                record=dict(name=task['name'],status=status,headers=headers,native_gzip=reference,
                            uncompressed_bytes=len(raw),uncompressed_sha256=hashlib.sha256(raw).hexdigest())
                report['records'].append(record)
                require(status==200,'Giovanni source status stopped this pilot')
                # Preserve full source response first, then interpret the CSV.
                assessment=compare(raw,task['name'],current['native_references'])
                report['comparisons'].append(assessment)
                require(assessment['status'] in ('EXACT_NUMERIC_INTERFACE_MATCH','CONSISTENT_WITH_ROUNDING_CONDITIONAL'),
                        'Service/native numerical difference requires review')
            report['status']='PILOT_CAPTURED_REQUIRES_SOURCE_METADATA_REVIEW'
        except BaseException as error:
            # Exception messages can contain transport/private provider details.
            report['status']='HOLD';report['error_category']=type(error).__name__
        finally:
            token=username=password=None
            settled=[e for e in events if e['event']=='request_settled']
            report['attempts']=len(budget['attempted'])
            report['costs']={key:sum(e[key] for e in settled) for key in
                ('body_wire_bytes','header_bytes','uncertain_body_bytes','uncertain_header_bytes')}
            report['accounting_scope']='Durable UTC-stamped reservation, per-fragment wire-charge and settlement witnesses; private body bytes never retained'
            report['finished_utc']=now()
            report['ledger']=resources.identity(ROOT/'requests.jsonl') if events else None
            resources.save(ROOT/'receipt.json',report,packet='history')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path);parser.add_argument('--authority',type=Path)
    args=parser.parse_args()
    if args.plan is None:print(json.dumps(plan(),indent=2,sort_keys=True))
    else:
        try:
            require(args.authority is not None,'Separate reviewed authority required')
            result=execute(args.plan,args.authority)
            print(json.dumps({k:result[k] for k in ('status','attempts','costs','model_fits_started')}))
        except Exception as error:
            # A netrc parser/transport exception can contain credential text.
            # Never let an unattended CLI render that exception or traceback.
            print(json.dumps(dict(status='PREFLIGHT_OR_FINALIZATION_REFUSED',error_category=type(error).__name__)))
            raise SystemExit(2) from None
