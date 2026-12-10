#!/usr/bin/env python3
"""Finite HEAD/index-only rolling GEFS inventory; default is offline plan.

Current object metadata is not proof of historical publication. Native GRIB
GETs, retries, source adoption, model fitting and live-controller writes are
unavailable. Each execution needs an exact root authorization.
"""
from __future__ import annotations
import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import date,datetime,timedelta,timezone
from email.utils import parsedate_to_datetime
import csv
import fcntl
import hashlib
import http.client
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import socket
import ssl
import sys
import time
from urllib.parse import urlparse

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
STAGE=BASE/'common_input_release_20261209_r01'
IMPLEMENTATION_STAGE=BASE/'common_input_qualification_20261209_r01'
PACKET=STAGE/'first_origin_source_packet.r02/packet.json'
SERVICE=BASE/'gefs_service_recovery_20261209_r01'
SELECTOR=SERVICE/'future_mean/sources/prepare_weather_mean_campaign.py'
AUDITOR=STAGE/'terminal_audit_source_r01.py'
PARTIAL=BASE/'gefs_partial_index_inventory_20261209_r01'
OLD_CAMPAIGN=BASE/'gefs_remaining_origins_20261208_r01'
PARTIAL_SHA='afcfcf63963c7a154e04f0bba239e71dcbf333ae5d0981ac93b12ab7bac96484'
PARTIAL_BINDING_SHA='e6efc5ec5dc5fdf712e161868c922adceca45fd47555ba42d1ea4a81d2bc7a54'
_PARTIAL_SETTLEMENT_CACHE={}
MIB=1024**2
LIMITS=dict(body_bytes=128*MIB,header_bytes=32*MIB,retained_bytes=24*MIB,scratch_bytes=32*MIB,
    total_attempts=1896,exact_attempts=2,index_bytes=128*1024,response_header_bytes=16*1024,timeout_seconds=30,execution_seconds=7200,workers=1)
FLAGS=dict(source_adopted=False,input_release_promoted=False,fitting_authorized=False,model_fits_started=0,
    native_GRIB_GETs=0,controller_mutated=False,historical_publication_proven=False,source_editions_qualified=False,
    future_allowances_transferred=False)
LEDGERS=(
 'gefs_daily_comparison_20261207_r01/requests.jsonl','stage1_weather_qualification_20261207_r01/capture/ledger.jsonl',
 'gefs_prior_cycle_preparation_20261207_r01/inventory/requests.jsonl','gefs_prior_cycle_preparation_20261207_r01/pilot/requests.jsonl',
 'gefs_mean_control_qualification_20261209_r01/requests.jsonl','source_readiness_prior_cycle_pointprobe_20261207_r01/requests.jsonl',
 'source_readiness_prior_cycle_pointprobe_20261207_r02/requests.jsonl','source_readiness_prior_cycle_inventory_20261207_r01/requests.jsonl',
 'gefs_remaining_origins_20261208_r01/requests.jsonl','weather_inputs_completion_20261209_r01/jan28/requests.jsonl',
 'weather_inputs_completion_20261209_r01/future_mean/requests.jsonl','weather_input_recovery_20261209_r01/future_mean/requests.jsonl',
 'gefs_service_recovery_20261209_r01/future_mean/requests.jsonl','gefs_parent_recovery_20261209_r01/requests.jsonl',
 'gefs_parent_recovery_20261209_r01/mirror_metadata/requests.jsonl')

class Hold(ValueError):pass
class ServiceHold(Hold):pass
class Boundary(Hold):pass

def require(ok,message):
    if not ok:raise Hold(message)

def now():return datetime.now(timezone.utc).isoformat()
def read(path):return json.loads(Path(path).read_bytes())
def identity(path,n=None):
    path=Path(path);require(path.is_file() and not path.is_symlink(),'Bound regular local file required')
    size=path.stat().st_size if n is None else n;digest=hashlib.sha256();count=0
    with path.open('rb') as h:
        while count<size:
            raw=h.read(min(65536,size-count));require(bool(raw),'Bound prefix truncated');digest.update(raw);count+=len(raw)
    return dict(path=str(path.resolve()),bytes=count,sha256=digest.hexdigest())
def checked(ref,prefix=False):
    require(identity(ref['path'],ref['bytes'] if prefix else None)==ref,'Bound source/evidence changed');return Path(ref['path'])
def save(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode();require(len(raw)<=8*MIB,'Finite JSON bound exceeded')
    with Path(path).open('xb') as h:h.write(raw);h.flush();os.fsync(h.fileno())
    return identity(path)
def progress(root,budget,**fields):
    value=dict(kind='rolling_gefs_metadata_progress',updated_utc=now(),new_attempts=budget.new,
        body_bytes=budget.body,header_bytes=budget.header,**fields,**FLAGS)
    raw=(json.dumps(value,sort_keys=True)+'\n').encode();require(len(raw)<16384,'Bounded metadata heartbeat exceeded')
    path=Path(root)/'progress.json';temporary=path.with_name('progress.tmp')
    with temporary.open('xb') as h:h.write(raw);h.flush();os.fsync(h.fileno())
    temporary.replace(path)
def module(path,name):
    path=Path(path);sys.path.insert(0,str(path.parent));spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec);sys.modules[name]=obj;spec.loader.exec_module(obj);return obj

def exact(method,url,start=None,end=None):return json.dumps([method,url,start,end],separators=(',',':'))

def request_events(raw):
    """Normalize existing ledger variants; count copied event prefixes once later."""
    require(not raw or raw.endswith(b'\n'),'Unfinished ancestry line')
    counts=Counter()
    for line in raw.splitlines():
        row=json.loads(line)
        if row.get('event') not in ('request','request_started','metadata_request'):continue
        task=row.get('task',row);url=task.get('url');require(isinstance(url,str),'Ancestral request URL missing')
        method=row.get('method',task.get('method','GET'));start,end=row.get('byte_start'),row.get('byte_end')
        value=task.get('headers',{}).get('Range')
        if value:
            match=re.fullmatch(r'bytes=([0-9]+)-([0-9]+)',value);require(match is not None,'Unknown ancestral range')
            start,end=map(int,match.groups())
        counts[exact(method,url,start,end)]+=1
    return counts

def common_prefix_lines(a,b,limit):
    position=last_line=0
    with Path(a).open('rb') as left,Path(b).open('rb') as right:
        while position<limit:
            x,y=left.read(min(65536,limit-position)),right.read(min(65536,limit-position))
            require(x and y,'Bound ancestry stream truncated')
            same=min(len(x),len(y))
            if x!=y:
                same=next((i for i,(u,v) in enumerate(zip(x,y)) if u!=v),same)
            boundary=x.rfind(b'\n',0,same)
            if boundary>=0:last_line=position+boundary+1
            position+=same
            if x!=y:break
    return last_line

def ancestry_counts(refs):
    streams=[]
    for row in refs:
        ref=row['identity'];checked(ref,prefix=row['prefix']);streams.append(ref)
    counts=Counter();covered=[]
    for ref in sorted(streams,key=lambda r:r['bytes'],reverse=True):
        overlap=0
        for previous in covered:
            overlap=max(overlap,common_prefix_lines(ref['path'],previous['path'],min(ref['bytes'],previous['bytes'])))
        with Path(ref['path']).open('rb') as h:
            h.seek(overlap);remaining=ref['bytes']-overlap
            while remaining:
                line=h.readline(min(256*1024,remaining));require(line.endswith(b'\n'),'Oversized or truncated ancestry record')
                counts.update(request_events(line));remaining-=len(line)
        covered.append(ref)
    return counts

def default_ancestry():
    rows=[]
    for name in LEDGERS:
        p=BASE/name
        if p.is_file():
            size=p.stat().st_size
            with p.open('rb') as h:
                start=max(0,size-256*1024);h.seek(start);tail=h.read(size-start);n=start+tail.rfind(b'\n')+1
            live=name in ('gefs_service_recovery_20261209_r01/future_mean/requests.jsonl','gefs_remaining_origins_20261208_r01/requests.jsonl')
            require(live or n==size,'Closed ancestry has unfinished record')
            rows.append(dict(identity=identity(p,n),prefix=live))
    return rows

def validate_ancestry_refs(rows):
    appendable={str(OLD_CAMPAIGN/'requests.jsonl'),str(SERVICE/'future_mean/requests.jsonl')}
    require(all(type(row['prefix']) is bool and (not row['prefix'] or row['identity']['path'] in appendable) for row in rows),
        'Only the two explicitly supported writer ledgers may be appendable')

def validate_partial_support(support):
    require(support['runtime']==str(PARTIAL) and support['campaign']==str(OLD_CAMPAIGN),'Exact older index controller scope required')
    for key in ('source','source_binding','authorization','launch'):checked(support[key])
    require(support['source']['path']==str(PARTIAL/'sources/gefs_quarantined_index_inventory.py') and support['source']['sha256']==PARTIAL_SHA
        and support['source_binding']['sha256']==PARTIAL_BINDING_SHA,'Qualified older index writer changed')
    launch=read(support['launch']['path']);wire=read(support['authorization']['path']);binding=read(support['source_binding']['path'])
    require(launch['authorization']==support['authorization'] and launch['controller_pid']==support['controller_pid']
        and support['source']['path'] in launch['command'] and '--controller' in launch['command'],'Older controller launch identity changed')
    require(wire['kind']=='gefs_partial_index_execution_authorization' and wire['root_review_approved'] is True and wire['mode']=='controller'
        and wire['source']==support['source'] and wire['source_binding']==support['source_binding'] and wire['native_authorized'] is False
        and binding['campaign']==support['campaign'],'Older writer authorization differs')

def default_partial_support(child_pid):
    require(type(child_pid) is int and child_pid>0,'Explicit observed older child PID required')
    launch=read(PARTIAL/'launch.r01.json')
    value=dict(runtime=str(PARTIAL),campaign=str(OLD_CAMPAIGN),source=identity(PARTIAL/'sources/gefs_quarantined_index_inventory.py'),
        source_binding=identity(PARTIAL/'source_binding.json'),authorization=identity(PARTIAL/'controller_authorization.json'),
        launch=identity(PARTIAL/'launch.r01.json'),controller_pid=launch['controller_pid'],child_pid=child_pid)
    validate_partial_support(value);return value

def partial_settlement(support,resource):
    """None means still waiting; malformed/failed closure refuses the pipeline."""
    validate_partial_support(support)
    for key in ('controller_pid','child_pid'):
        if resource.process_record(support[key],support['source']['path'])['alive']:return None
    root=Path(support['runtime']);final_path=root/'controller_final_receipt.json';phase_path=root/'controller_indices.receipt.json'
    if not final_path.exists() or not phase_path.exists():return None
    final=read(final_path);phase=read(phase_path)
    require(final['kind']=='gefs_partial_index_controller' and final['status']=='inventory_complete_with_quarantine'
        and final['completed_phases']==['indices'] and final['child_return_code']==0,'Older index failure/incomplete closure needs review')
    require(final['source_binding']==phase['source_binding']==support['source_binding'] and phase['kind']=='gefs_quarantined_index_invocation_receipt'
        and phase['status']=='PHASE_COMPLETED' and phase['qualified'] is True and phase['error'] is None
        and final['native_authorized'] is False and phase['native_authorized'] is False
        and final['model_fits_started']==phase['model_fits_started']==0,'Older settled index permissions/accounting differ')
    ledger=phase['ledger_after'];checked(ledger);require(ledger['path']==str(OLD_CAMPAIGN/'requests.jsonl'),'Older final ledger path changed')
    proof=dict(final_receipt=identity(final_path),invocation_receipt=identity(phase_path),ledger=ledger,pending_requests=0)
    key=json.dumps(proof,sort_keys=True)
    if key in _PARTIAL_SETTLEMENT_CACHE:return _PARTIAL_SETTLEMENT_CACHE[key]
    pending={};counts=dict(bytes=0,observed_bytes=0,uncertain_bytes=0,index_bytes=0,request_attempts=0);attempts=Counter()
    charges={'body_charge','uncertain_body_bound_charge','interrupted_request_bound_charge'}
    settlements={'request_complete','request_error','response','interrupted_request_settled'}
    metadata={'response_headers','transport_recovery_decision','http503_response_evidence','http503_retry_decision'}
    with Path(ledger['path']).open('rb') as h:
        for line in h:
            require(len(line)<=256*1024 and line.endswith(b'\n'),'Truncated older final accounting')
            event=json.loads(line);kind=event['event'];rid=event.get('request_id')
            require(kind in charges|settlements|metadata|{'request'},'Unknown older accounting event')
            require('charged_bytes' not in event or kind in charges,'Unknown older charged event form')
            require('read_bytes' not in event or kind in ('body_charge','response'),'Unknown older observed-charge event form')
            if kind=='request':
                require(rid not in pending and type(event['reserved_bytes']) is int and event['reserved_bytes']>0,'Duplicate or invalid older pending request')
                pending[rid]=[event['reserved_bytes'],0,event['url'].endswith('.idx')];counts['request_attempts']+=1
                attempts[exact('GET',event['url'],event.get('byte_start'),event.get('byte_end'))]+=1
            elif kind in charges:
                charge=event['read_bytes'] if kind=='body_charge' else event['charged_bytes']
                require(type(charge) is int and charge>0 and rid in pending,'Unbound older body charge');pending[rid][1]+=charge
                require(pending[rid][1]<=pending[rid][0],'Older charge exceeds reservation')
                counts['bytes']+=charge;counts['observed_bytes' if kind=='body_charge' else 'uncertain_bytes']+=charge
                if pending[rid][2]:counts['index_bytes']+=charge
                if kind=='interrupted_request_bound_charge':pending.pop(rid)
            elif kind in settlements:pending.pop(rid,None)
    require(not pending,'Older index ledger has pending accounting')
    binding=read(support['source_binding']['path']);diagnostics=binding['diagnostic_totals']
    require(phase['diagnostic_totals_added_once']==diagnostics,'Older external diagnostics changed or counted differently')
    for field,extra in (('request_attempts','attempts'),('bytes','charged'),('observed_bytes','observed'),('uncertain_bytes','uncertain')):
        require(type(diagnostics[extra]) is int and diagnostics[extra]>=0,'Invalid older external diagnostic count');counts[field]+=diagnostics[extra]
    counts['new_requests']=phase['new_network_attempts'];require(counts==phase['lifetime_counters_after'],'Older lifetime receipt counters differ from actual ledger plus diagnostics')
    limits=binding['limits_unchanged'];require(counts['bytes']<=limits['source_body_bytes'] and counts['index_bytes']<=limits['index_body_bytes']
        and counts['request_attempts']<=limits['maximum_total_attempts'] and max(attempts.values(),default=0)<=limits['maximum_attempts_per_request'],
        'Older lifetime cap exceeded')
    proof['counters']=counts
    _PARTIAL_SETTLEMENT_CACHE.clear();_PARTIAL_SETTLEMENT_CACHE[key]=proof
    return proof

def archive_metadata(row,size=None):
    size=int(row['object_size']) if size is None else int(size)
    require(size>0 and isinstance(row['etag'],str) and 0<len(row['etag'])<=256,'Parent identity incomplete')
    stamp=parsedate_to_datetime(row['last_modified']);require(stamp.tzinfo is not None,'Undated object metadata')
    return dict(size=size,etag=row['etag'],last_modified=row['last_modified'])

def plan(packet_path=PACKET,selector_path=SELECTOR):
    packet=read(packet_path);require(packet['kind']=='first_origin_source_preparation_packet_v1' and packet['origin']=='2021-01-23'
        and packet['source_adopted'] is False and packet['fitting_authorized'] is False,'Bound first-origin candidate packet required')
    outputs={Path(ref['path']).name:ref for ref in packet['outputs']}
    cache=read(checked(outputs['cache_inventory.json']));rows=list(csv.DictReader(checked(outputs['rolling_dependencies.csv']).read_text().splitlines()))
    require(len(rows)==len(cache['tasks'])==960,'Fixed960-parent calendar required')
    cached={r['source_key']:r for r in cache['tasks']};known={};known_refs=[];wanted={r['parent_url'] for r in rows}
    for ref in packet['cache_bindings']:
        if not ref['path'].endswith(('gefs_result.json','native_points.csv')):continue
        path=checked(ref);known_refs.append(ref)
        native=read(path)['native_rows'] if path.suffix=='.json' else csv.DictReader(io.StringIO(path.read_text()))
        for row in native:
            if row.get('object_url') not in wanted or not row.get('object_size'):continue
            value=archive_metadata(row);old=known.setdefault(row['object_url'],value);require(old==value,'Conflicting retained parent identity')
    selector=module(selector_path,'_rolling_metadata_selector');tasks=[]
    for row in rows:
        item=selector.source_task(row['issue'],row['role'],int(row['lead_hours']))
        target=date.fromisoformat(row['target_date']);require(date(2020,9,26)<=target<=date(2021,1,23)
            and row['issue']==(target-timedelta(days=2)).isoformat() and item['lead_hours'] in (54,60,66,72)
            and row['source_key']==item['source_key'] and row['parent_url']==item['url'] and row['index_url']==item['url']+'.idx',
            'Rolling issue/role/lead/calendar identity changed')
        old=cached[row['source_key']];index=old['verified_index'];parent=known.get(item['url'])
        require(bool(parent)==old['metadata_available'],'Retained parent metadata count differs from packet')
        if index:checked(index['payload'])
        for field in old['verified_native_fields']:
            checked(field['payload']);require(field['bytes']==field['payload']['bytes'],'Retained native cache cost differs from bound payload')
        tasks.append(dict(task=item,target_date=row['target_date'],parent=parent,index_payload=index['payload'] if index else None,
            native_cache_bytes=sum(f['bytes'] for f in old['verified_native_fields'])))
    require(len({t['task']['source_key'] for t in tasks})==960,'Duplicate rolling source task')
    requests=sum((t['parent'] is None)+(t['index_payload'] is None) for t in tasks)
    require(requests==1896,'Fixed discovery gap differs from952HEAD+944indexGET snapshot')
    return dict(kind='rolling_gefs_metadata_inventory_plan',schema_version=1,packet=identity(packet_path),selector_source=identity(selector_path),
        producer=identity(__file__),
        cache_bindings=[outputs['cache_inventory.json'],outputs['rolling_dependencies.csv'],*known_refs],tasks=tasks,
        counts=dict(parents=960,cached_indexes=16,missing_parent_HEADs=952,missing_index_GETs=944,one_pass_attempts=requests),
        limits=LIMITS,metadata_current_retrieval_only=True,**FLAGS)

class HeaderReader:
    """Bound HTTP status/header bytes before parsing; body reads are separate."""
    def __init__(self,stream,budget):self.stream=stream;self.budget=budget;self.active=True;self.count=0
    def readline(self,n=-1):
        if not self.active:return self.stream.readline(n)
        if time.monotonic()>=self.budget.deadline:raise Boundary('Finite header-read wall-time reached')
        remaining=LIMITS['response_header_bytes']-self.count
        if remaining<=0:raise Boundary('Per-response header exposure exhausted')
        requested=min(remaining,n) if n>=0 else remaining
        try:raw=self.stream.readline(requested)
        except BaseException:
            self.budget.header_uncertain(remaining);raise
        self.count+=len(raw);self.budget.headers(len(raw));return raw
    def __getattr__(self,key):return getattr(self.stream,key)

class Budget:
    def __init__(self,root,prior_counts,prior_spend,guard,maximum_new_attempts,deadline):
        self.root=root;self.ledger=root/'requests.jsonl';self.attempts=Counter(prior_counts);self.prior=prior_spend
        self.guard=guard;self.maximum_new_attempts=maximum_new_attempts;self.deadline=deadline;self.new=0;self.body=0;self.header=0
        self.uncertain_body=0;self.uncertain_header=0;self.request_id=None
    def event(self,event,**fields):
        with self.ledger.open('ab') as h:
            h.write((json.dumps(dict(at_utc=now(),event=event,**fields),sort_keys=True)+'\n').encode());h.flush();os.fsync(h.fileno())
    def before(self,method,url):
        if time.monotonic()>=self.deadline:raise Boundary('Finite inventory wall-time reached')
        key=exact(method,url)
        require(self.attempts[key]<2,'Exhausted exact request; third attempt forbidden')
        if self.new>=self.maximum_new_attempts or self.prior['attempts']+self.new>=LIMITS['total_attempts']:
            raise Boundary('Finite attempt allowance exhausted')
        # This controller never retries a request from an earlier inventory run.
        require(key not in self.prior['attempt_keys'],'Earlier inventory request cannot be retried by a new run alias')
        allowance=LIMITS['index_bytes'] if method=='GET' else 0
        if self.prior['body_bytes']+self.body+allowance>LIMITS['body_bytes'] or self.prior['header_bytes']+self.header+LIMITS['response_header_bytes']>LIMITS['header_bytes']:
            raise Boundary('Cumulative metadata response/header allowance reached')
        self.guard(incoming=allowance+512*1024)
        self.new+=1;self.attempts[key]+=1;self.request_id=str(self.new)
        self.event('metadata_request',request_id=self.request_id,method=method,url=url,body_reservation=allowance,header_reservation=LIMITS['response_header_bytes'])
        progress(self.root,self,status='requesting',method=method,url=url,automatic_restarts=0)
    def headers(self,n):
        if n:self.header+=n;self.event('metadata_header_charge',request_id=self.request_id,observed_bytes=n,uncertain_bytes=0)
    def header_uncertain(self,n):
        self.header+=n;self.uncertain_header+=n;self.event('metadata_header_charge',request_id=self.request_id,observed_bytes=0,uncertain_bytes=n)
    def body_charge(self,n,uncertain=0):
        self.body+=n+uncertain;self.uncertain_body+=uncertain
        if n or uncertain:self.event('metadata_body_charge',request_id=self.request_id,observed_bytes=n,uncertain_bytes=uncertain)


def request_once(method,url,budget,connection_factory=None):
    parsed=urlparse(url);require(parsed.scheme=='https' and parsed.netloc=='noaa-gefs-pds.s3.amazonaws.com' and not parsed.query
        and not parsed.fragment and ((method=='HEAD' and not parsed.path.endswith('.idx')) or (method=='GET' and parsed.path.endswith('.idx'))),
        'Only exact public parent HEAD and index GET are permitted')
    budget.before(method,url);connection=None;response=None;body=bytearray();reader=None
    clean=False;header_complete=False;started_body=budget.body;started_header=budget.header
    try:
        def response_class(sock,**kwargs):
            obj=http.client.HTTPResponse(sock,**kwargs);original=obj.begin
            def begin():
                nonlocal reader,header_complete
                reader=HeaderReader(obj.fp,budget);obj.fp=reader
                try:
                    result=original();header_complete=True;return result
                finally:reader.active=False
            obj.begin=begin;return obj
        connection=(connection_factory or http.client.HTTPSConnection)(parsed.hostname,
            timeout=min(LIMITS['timeout_seconds'],max(0.01,budget.deadline-time.monotonic())),context=ssl.create_default_context())
        connection.response_class=response_class
        connection.request(method,parsed.path,headers={'Accept-Encoding':'identity','User-Agent':'Project1-rolling-GEFS-metadata/1.0','Connection':'close'})
        response=connection.getresponse();headers={k:response.headers.get(k) for k in
            ('Content-Length','ETag','Last-Modified','Content-Encoding','Content-Type','Date','Retry-After','Location','Transfer-Encoding','x-amz-version-id')}
        budget.event('metadata_response',request_id=budget.request_id,status=response.status,headers=headers)
        if response.status in (429,503) or headers['Retry-After'] is not None:
            raise ServiceHold('Service/rate-limit response; body left unread and no retry')
        require(response.status==200 and headers['Location'] is None,'Metadata status/redirect refused; body left unread')
        require(all(len(response.headers.get_all(k,[]))<=1 for k in headers),'Ambiguous duplicate object metadata header')
        require(headers['Transfer-Encoding'] is None and headers['Content-Encoding'] in (None,'','identity'),'Encoded or chunked metadata refused')
        require(headers['Content-Length'] is not None and re.fullmatch(r'[0-9]+',headers['Content-Length']) is not None,'Exact Content-Length required')
        meta=archive_metadata(dict(object_size=int(headers['Content-Length']),etag=headers['ETag'],last_modified=headers['Last-Modified']))
        if method=='GET':
            require(meta['size']<=LIMITS['index_bytes'],'Index exceeds128KiB bound')
            try:
                while len(body)<meta['size']:
                    if time.monotonic()>=budget.deadline:raise Boundary('Finite inventory body-read wall-time reached')
                    raw=response.read(min(16384,meta['size']-len(body)))
                    require(bool(raw),'Truncated bounded index')
                    budget.body_charge(len(raw));body.extend(raw)
            except BaseException:
                budget.body_charge(0,meta['size']-len(body));raise
        clean=True
        return dict(url=url,method=method,status=200,metadata=meta,response_headers=headers,body_bytes=len(body),body=bytes(body))
    finally:
        # HTTPResponse.fp may prefetch body bytes while parsing headers. On
        # every non-clean GET, keep its full finite reservation charged even
        # when the refused body was never returned to the caller. Previously
        # charged partial/uncertain bytes are included, never charged twice.
        if method=='GET' and not clean:
            remainder=max(0,LIMITS['index_bytes']-(budget.body-started_body))
            if remainder:budget.body_charge(0,remainder)
        if not header_complete:
            remainder=max(0,LIMITS['response_header_bytes']-(budget.header-started_header))
            if remainder:budget.header_uncertain(remainder)
        budget.event('metadata_settled',request_id=budget.request_id)
        if response:response.close()
        if connection:connection.close()


def validate_ranges(selector,item,raw,parent):
    ranges=selector.selected_ranges(item,raw,parent)
    for row in ranges:
        expected=f"{item['lead_hours']} hour fcst" if row['short_name']=='SOILW' else f"{item['lead_hours']-6}-{item['lead_hours']} hour acc fcst"
        require(row['description']==expected,'Index interval differs from selected daily operator')
        marker='ENS=ens mean' if item['role']=='provider_mean' else 'ENS=low-res ctl'
        require(row['raw'].endswith(':'+marker),'Index ensemble role differs from exact parent')
    return ranges


def load_prior(inventory_root,auth):
    ledgers=sorted(inventory_root.glob('run=*/requests.jsonl'))
    expected=auth['prior_runs'];require({str(p.resolve()) for p in ledgers}=={r['ledger']['path'] for r in expected},'Every previous inventory ledger must remain bound')
    counts=Counter();spend=dict(attempts=0,body_bytes=0,header_bytes=0,attempt_keys=set());results={}
    for row in expected:
        receipt=read(checked(row['receipt']));checked(row['ledger']);require(receipt['ledger']==row['ledger'],'Previous inventory lineage differs')
        require(receipt['plan']==auth['plan'] and all(receipt[k]==v for k,v in FLAGS.items()),'Previous metadata scope/flags changed')
        require(receipt['status'] in ('metadata_complete','phase_complete','service_hold','checkpoint_limit','fatal'),'Unknown previous metadata state')
        raw=Path(row['ledger']['path']).read_bytes();counts.update(request_events(raw));pending={};local=dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0)
        for line in raw.splitlines():
            event=json.loads(line);kind=event['event']
            if kind=='metadata_request':
                require(event['request_id'] not in pending and event['method'] in ('HEAD','GET'),'Duplicate or malformed prior metadata request')
                require(event['body_reservation']==(LIMITS['index_bytes'] if event['method']=='GET' else 0)
                    and event['header_reservation']==LIMITS['response_header_bytes'],'Prior metadata reservations changed')
                pending[event['request_id']]=dict(body=0,header=0,body_reservation=event['body_reservation'])
                spend['attempts']+=1;local['attempts']+=1;spend['attempt_keys'].add(exact(event['method'],event['url']))
            elif kind in ('metadata_header_charge','metadata_body_charge'):
                require(event['request_id'] in pending,'Unbound prior metadata charge')
                observed,uncertain=event['observed_bytes'],event['uncertain_bytes']
                require(type(observed) is int and type(uncertain) is int and observed>=0 and uncertain>=0 and observed+uncertain>0,'Invalid prior charge')
                part='header' if kind=='metadata_header_charge' else 'body';slot=pending[event['request_id']];slot[part]+=observed+uncertain
                require(slot[part]<=(LIMITS['response_header_bytes'] if part=='header' else slot['body_reservation']),'Prior charge exceeds reserved exposure')
                spend[part+'_bytes']+=observed+uncertain;local[part]+=observed+uncertain;local['uncertain_'+part]+=uncertain
            elif kind=='metadata_settled':
                require(event['request_id'] in pending,'Unbound prior metadata settlement');pending.pop(event['request_id'])
            else:require(kind=='metadata_response','Unknown prior metadata ledger event')
        require(not pending,'Previous metadata execution is unsettled; review without restart')
        require(local==dict(attempts=receipt['new_attempts'],body=receipt['body_bytes'],header=receipt['header_bytes'],
            uncertain_body=receipt['uncertain_body_bytes'],uncertain_header=receipt['uncertain_header_bytes']),'Prior metadata counters differ from immutable ledger')
        for key,ref in receipt['parent_results'].items():
            value=read(checked(ref));old=results.setdefault(key,dict(value=value,reference=ref));require(old['value']==value,'Conflicting previous parent metadata')
    return counts,spend,results


def authorize(path):
    auth=read(path);require(auth['kind']=='rolling_gefs_metadata_authorization' and auth['schema_version']==1 and auth['root_review_approved'] is True
        and checked(auth['source'])==Path(__file__).resolve() and auth['python_executable']==sys.executable,'Exact root authorization required')
    require(auth['limits']==LIMITS and all(auth[k]==v for k,v in FLAGS.items()),'Fixed metadata-only limits/flags changed')
    require(0<auth['maximum_new_attempts']<=1896 and 0<auth['maximum_seconds']<=LIMITS['execution_seconds'],'Finite root wave required')
    p=read(checked(auth['plan']));require(p['kind']=='rolling_gefs_metadata_inventory_plan' and p['limits']==LIMITS,'Bound metadata plan required')
    binding=auth['source_binding'];checked(binding['original']);checked(binding['frozen'])
    require(binding==dict(original=p['producer'],frozen=auth['source']) and binding['original']['bytes']==auth['source']['bytes']
        and binding['original']['sha256']==auth['source']['sha256'],'Actual plan producer/frozen controller binding differs')
    require(all(p[k]==v for k,v in FLAGS.items()) and len(p['tasks'])==960,'Changed metadata-only plan scope')
    checked(p['packet']);checked(p['selector_source'])
    require(auth['selector_source']==p['selector_source'],'Exact existing range selector required')
    manifest=read(checked(auth['resource_manifest']));consumer=read(checked(auth['consumer_authorization']))
    require(any(pair['frozen']==auth['selector_source'] for pair in manifest['sources']),'Selector outside frozen original source closure')
    for pair in manifest['sources']:checked(pair['original']);checked(pair['frozen'])
    checked(auth['resource_auditor'])
    require(auth['resource_auditor']['sha256']=='f70419daf59ac064f5b5d9b5f3fd3e1cbe1eb3a792c6424e04f071ca60c75815','Qualified shared resource guard changed')
    inventory=Path(auth['inventory_root']).resolve();output=Path(auth['output_root']).resolve()
    require(inventory==STAGE/'qualification_implementation_r01/rolling_gefs_metadata' and output.parent==inventory
        and re.fullmatch(r'run=[A-Za-z0-9][A-Za-z0-9_.-]{0,79}',output.name),'Fixed isolated inventory output required')
    require({str(STAGE),str(IMPLEMENTATION_STAGE)}<=set(auth['additional_preparation_roots'])
        and all(Path(p).is_absolute() for p in auth['additional_preparation_roots']),
        'Both original and new preparation stages must count in shared resource guards')
    require(len(auth['task_keys'])==len(set(auth['task_keys']))>0 and set(auth['task_keys'])<={t['task']['source_key'] for t in p['tasks']},'Finite exact task wave required')
    required_ledgers={str((BASE/name).resolve()) for name in LEDGERS if (BASE/name).is_file()}
    require(required_ledgers<={r['identity']['path'] for r in auth['historical_ledger_ancestry']},'Known historical request ancestry cannot be omitted')
    validate_ancestry_refs(auth['historical_ledger_ancestry'])
    validate_partial_support(auth['partial_index_support'])
    require(auth['phase'] in ('pilot','inventory'),'Explicit pilot or qualified inventory phase required')
    if auth['phase']=='pilot':require(len(auth['task_keys'])<=2 and auth['maximum_new_attempts']<=4,'Pilot limited to two parents/four requests')
    else:
        pilot=read(checked(auth['pilot_assessment']))
        require(pilot['kind']=='rolling_gefs_metadata_pilot_assessment' and pilot['status']=='PASS'
            and pilot['plan']==auth['plan'] and pilot['source']==auth['source'],'Real-interface pilot must pass before inventory')
        checked(pilot['receipt']);require(assess_pilot(pilot['receipt'],auth)==pilot,'Pilot assessment differs from retained actual interfaces')
    return auth,p,manifest,consumer

def settled_boundary(auth,manifest,consumer,resource,*,locks_owned=False):
    terminal=read(checked(auth['terminal_audit_completion']))
    require(terminal['kind']=='gefs_mean_terminal_audit_completion' and terminal['status']=='PASS'
        and terminal['numerical_terminal_accepted'] is True,'Stopped-parent numerical audit PASS required before metadata acquisition')
    assessment=read(checked(terminal['assessment']))
    require(assessment['status']=='PASS' and assessment['numerical_terminal_accepted'] is True
        and assessment['ledger_before']==assessment['ledger_after']==auth['settled_parent_ledger']
        and assessment['source_adopted'] is False and assessment['fitting_authorized'] is False,'Exact retained parent audit scope required')
    require(not (Path(auth['terminal_audit_completion']['path']).parent/'resource_failure.json').exists(),'Parent terminal audit resource refusal')
    checked(auth['settled_parent_ledger'])
    require(auth['settled_parent_ledger']['path']==str(Path(manifest['runtime'])/'requests.jsonl'),'Settled ledger must be the actual parent runtime')
    profile=dict(runtime=manifest['runtime'],active_window_id='collect_r01',frozen_monitor=consumer['monitor'],
        collector=next(b['frozen'] for b in manifest['sources'] if Path(b['frozen']['path']).name=='continue_gefs_mean_future.py'))
    require(not resource.observation(profile)['running'],'Parent collector/monitor still running; no competing acquisition')
    settled=partial_settlement(auth['partial_index_support'],resource)
    require(settled is not None and settled==auth['settled_partial_index'],'Older partial index controller must remain settled and unchanged')
    if not locks_owned:resource.probe_owner(profile,manifest)

@contextmanager
def parent_ownership(manifest):
    """Hold, without rewriting, the original family and worker owner locks.

    Unlike the frozen numerical replay, metadata HTTP does not self-lock. These
    locks therefore remain owned for the entire wave, preventing another family
    operation from entering between a boundary check and a request.
    """
    family=Path(manifest['family_claim']['path']).parent.parent;opened=[]
    try:
        for path in (family/'.owner.lock',Path(manifest['runtime'])/'.worker.lock',OLD_CAMPAIGN/'.campaign.lock'):
            require(path.is_file(),'Existing parent owner lock required');stream=path.open('r');opened.append(stream)
            try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise Hold('Original weather family still owned; no metadata HTTP permitted')
        yield
    finally:
        for stream in reversed(opened):stream.close()

def assess_pilot(receipt_ref,auth):
    receipt=read(checked(receipt_ref));require(receipt['status']=='phase_complete' and receipt['error'] is None
        and receipt['plan']==auth['plan'] and 0<len(receipt['parent_results'])<=2 and receipt['new_attempts']<=4
        and receipt['source']==auth['source'] and all(receipt[k]==v for k,v in FLAGS.items())
        and receipt['uncertain_body_bytes']==receipt['uncertain_header_bytes']==0,'Real-interface pilot incomplete, uncertain or failed')
    methods=set();attempts=0
    for line in checked(receipt['ledger']).read_bytes().splitlines():
        row=json.loads(line)
        if row['event']=='metadata_request':methods.add(row['method']);attempts+=1
    require(methods=={'HEAD','GET'},'Pilot must exercise actual parent HEAD and index GET interfaces')
    require(attempts==receipt['new_attempts'],'Pilot wire-attempt count differs from actual ledger')
    for ref in receipt['parent_results'].values():
        value=read(checked(ref));checked(value['index_payload'])
        require(value['selected_native_bytes']>0 and len(value['ranges'])==2,'Pilot lacks selected interval/range evidence')
    return dict(kind='rolling_gefs_metadata_pilot_assessment',status='PASS',source=auth['source'],plan=auth['plan'],receipt=receipt_ref,
        actual_methods=sorted(methods),**FLAGS)

def execute(auth,p,manifest,consumer,transport=request_once):
    inventory=Path(auth['inventory_root']);inventory.mkdir(parents=True,exist_ok=True)
    with (inventory/'.owner.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise Hold('Existing metadata inventory owner; concurrent run forbidden')
        with parent_ownership(manifest):
            return execute_owned(auth,p,manifest,consumer,transport=transport,parent_locks_owned=True)

def execute_owned(auth,p,manifest,consumer,transport=request_once,*,parent_locks_owned=False):
    inventory=Path(auth['inventory_root']);output=Path(auth['output_root']);require(not output.exists(),'Use a fresh explicitly bound run; no restarts')
    historical=ancestry_counts(auth['historical_ledger_ancestry']);prior_counts,spend,previous=load_prior(inventory,auth)
    historical.update(prior_counts)
    # Old exact-request spending is reported and preserved, never charged as a
    # newly granted future allowance. Metadata's own128MiB/1896 limits accumulate.
    resource=module(checked(auth['resource_auditor']),'_rolling_metadata_resources')
    settled_boundary(auth,manifest,consumer,resource,locks_owned=parent_locks_owned)
    profile=dict(runtime=manifest['runtime'],output_root=str(output),additional_retention_roots=auth['additional_preparation_roots'],
        additional_ancillary_roots=auth['additional_preparation_roots'],additional_summary_roots=[],maximum_output_bytes=LIMITS['retained_bytes'])
    def guard(incoming=0):
        settled_boundary(auth,manifest,consumer,resource,locks_owned=parent_locks_owned)
        resource.resource_report(profile,manifest,consumer,incoming=incoming)
        retained=sum(x.stat().st_size for x in inventory.rglob('*') if x.is_file()) if inventory.exists() else 0
        require(retained+incoming<=LIMITS['retained_bytes'],'Cumulative incremental24MiB retention reached')
    guard(incoming=512*1024);output.mkdir(parents=True,exist_ok=False);(output/'parents').mkdir();(output/'indexes').mkdir();(output/'requests.jsonl').touch(exist_ok=False)
    selector=module(checked(auth['selector_source']),'_rolling_metadata_execution_selector')
    budget=Budget(output,historical,spend,guard,auth['maximum_new_attempts'],time.monotonic()+auth['maximum_seconds'])
    complete={};status='phase_complete';error=None
    try:
        for task in p['tasks']:
            item=task['task'];key=item['source_key']
            if key not in auth['task_keys']:continue
            if key in previous:
                value=previous[key]['value'];checked(value['index_payload']);ranges=validate_ranges(selector,item,Path(value['index_payload']['path']).read_bytes(),value['parent']);complete[key]=previous[key]['reference'];continue
            parent=task['parent']
            parent_retrieval=dict(kind='retained_bound_parent_identity')
            if parent is None:
                result=transport('HEAD',item['url'],budget);parent=result['metadata']
                parent_retrieval=dict(kind='current_HEAD',request_id=budget.request_id,response_headers=result['response_headers'])
            index=task['index_payload']
            index_retrieval=dict(kind='retained_bound_index_payload')
            if index is None:
                result=transport('GET',item['url']+'.idx',budget);raw=result.pop('body');path=output/'indexes'/(hashlib.sha256(item['url'].encode()).hexdigest()+'.idx')
                index_retrieval=dict(kind='current_index_GET',request_id=budget.request_id,metadata=result['metadata'],response_headers=result['response_headers'])
                guard(incoming=len(raw)+512*1024);path.write_bytes(raw);index=identity(path)
            else:raw=checked(index).read_bytes()
            ranges=validate_ranges(selector,item,raw,parent);guard(incoming=512*1024)
            require(task['native_cache_bytes']<=sum(r['end']-r['start']+1 for r in ranges),'Retained native cost exceeds exact selected ranges')
            value=dict(kind='rolling_gefs_parent_metadata_inventory',source_key=key,task=item,parent=parent,index_payload=index,
                parent_retrieval=parent_retrieval,index_retrieval=index_retrieval,request_ledger_path=str(budget.ledger),
                ranges=ranges,selected_native_bytes=sum(r['end']-r['start']+1 for r in ranges),native_cache_bytes=task['native_cache_bytes'],
                source_edition_basis='Current-or-retained-object-identity;historical-edition-eligibility-unqualified',**FLAGS)
            ref=save(output/'parents'/(hashlib.sha256(key.encode()).hexdigest()+'.json'),value);complete[key]=ref
            progress(output,budget,status='running',completed_this_wave=len(complete),previous_complete_parents=len(previous),source_key=key)
        if len(set(previous)|set(complete))==960:status='metadata_complete'
    except ServiceHold as caught:status='service_hold';error=dict(type=type(caught).__name__,message=str(caught))
    except Boundary as caught:status='checkpoint_limit';error=dict(type=type(caught).__name__,message=str(caught))
    except Exception as caught:status='fatal';error=dict(type=type(caught).__name__,message=str(caught))
    progress(output,budget,status=status,completed_this_wave=len(complete),previous_complete_parents=len(previous),error=error)
    guard(incoming=512*1024)
    receipt=dict(kind='rolling_gefs_metadata_inventory_receipt',schema_version=1,status=status,error=error,finished_utc=now(),
        source=identity(__file__),plan=auth['plan'],ledger=identity(budget.ledger),
        new_attempts=budget.new,body_bytes=budget.body,header_bytes=budget.header,uncertain_body_bytes=budget.uncertain_body,
        uncertain_header_bytes=budget.uncertain_header,cumulative_metadata_attempts=spend['attempts']+budget.new,
        cumulative_metadata_body_bytes=spend['body_bytes']+budget.body,cumulative_metadata_header_bytes=spend['header_bytes']+budget.header,
        parent_results=complete,previous_complete_parents=len(previous),registered_parents=960,native_download_authorized=False,**FLAGS)
    pending=output/'receipt.pending.json';save(pending,receipt);guard(incoming=65536);pending.rename(output/'receipt.json');ref=identity(output/'receipt.json')
    assessment=None
    if auth['phase']=='pilot' and status=='phase_complete':
        assessment=save(output/'pilot_assessment.json',assess_pilot(ref,auth));guard(incoming=4096)
    return dict(status=status,receipt=ref,pilot_assessment=assessment,completed_this_wave=len(complete),network_attempts=budget.new,**FLAGS)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');parser.add_argument('--authorization',type=Path)
    parser.add_argument('--packet',type=Path,default=PACKET);parser.add_argument('--selector-source',type=Path,default=SELECTOR)
    parser.add_argument('--write-plan',type=Path);parser.add_argument('--ancestry',action='store_true');parser.add_argument('--partial-child-pid',type=int);args=parser.parse_args(argv)
    if not args.execute:
        value=plan(args.packet,args.selector_source)
        if args.write_plan:result=dict(plan=save(args.write_plan,value),counts=value['counts'],**FLAGS)
        else:result=dict(status='plan_only',counts=value['counts'],limits=LIMITS,**FLAGS)
        if args.ancestry:result['historical_ledger_ancestry']=default_ancestry()
        if args.partial_child_pid is not None:result['partial_index_support']=default_partial_support(args.partial_child_pid)
    else:
        auth,p,manifest,consumer=authorize(args.authorization);result=execute(auth,p,manifest,consumer)
    print(json.dumps(result,indent=2,sort_keys=True));return 2 if result.get('status') in ('fatal','service_hold','checkpoint_limit') else 0

if __name__=='__main__':raise SystemExit(main())
