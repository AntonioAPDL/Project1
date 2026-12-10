#!/usr/bin/env python3
"""Explicit bounded coherent-response revision; old ETag authority stays closed."""
from datetime import datetime,timezone
import fcntl
import gc
import hashlib
import http.client
import importlib.util
import json
import math
from pathlib import Path
import ssl
import struct
import time
from urllib.parse import urlparse

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/source_qualification_20261210_r01')
PARENT=BASE/'glofas_r01'
OUTPUT=BASE/'glofas_coherent_r01'
OLD=PARENT/'sources/qualify_glofas_native_routing.py'
OLD_SHA='edc3095c2f6568dd790dbcabd6d4fa58e93964334f2b73928878455aebdbdc05'
LIMITS=dict(total_attempts=5,body_wire_bytes=32*1024**2,header_bytes=80*1024,
    response_header_bytes=16384,retained_bytes=128*1024,workers=1,execution_seconds=300,
    timeout_seconds=30,working_buffer_bytes=128*1024**2,metadata_body_bytes=8192)
POLICY='version_pinned_single_complete_HTTP_response_with_full_entity_SHA256'
FLAGS=dict(source_adopted=False,model_fits_started=0,article_changed=False,reference_results_modified=False,
    historical_edition_certified=False,historical_publication_certified=False,source_eligibility=False,
    native_whole_file_saved=False,range_GETs=False)

def require(ok,msg):
    if not ok:raise ValueError(msg)
def identity(path):
    p=Path(path);require(p.is_file() and not p.is_symlink() and p.stat().st_size<=1024**2,'Bound small regular file required')
    raw=p.read_bytes();return dict(path=str(p.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def checked(ref):
    require(identity(ref['path'])==ref,'Source/evidence changed');return Path(ref['path'])
def read(path):return json.loads(Path(path).read_bytes())
def load_old():
    require(identity(OLD)['sha256']==OLD_SHA,'Qualified old native parser/wire source changed')
    spec=importlib.util.spec_from_file_location('_coherent_bound_old',OLD);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
old=load_old()
def sources():return [identity(__file__),*old.source_bindings()]
def retained(root):return old.retained(root)
def write(root,name,raw,reserve=16384):
    root=Path(root);p=root/name;require(p.parent==root and not p.exists(),'Exclusive direct output required')
    require(retained(root)+len(raw)+reserve<=LIMITS['retained_bytes'],'Own128KiB retained ceiling')
    with p.open('xb') as f:f.write(raw);f.flush();__import__('os').fsync(f.fileno())
    return identity(p)
def save(root,name,value,reserve=16384):return write(root,name,(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode(),reserve)

def parent():
    p=PARENT/'receipt.json';require(identity(p)['sha256']=='8fe06ee4fd269df1d4305b89fb5f21dc1ccb49ab372d533dc6c987b835ba9662','Exact old HOLD required')
    r=read(p);ledger=old.reconcile_ledger(PARENT/'requests.jsonl')
    require(r['status']=='HOLD' and ledger==r['accounting'] and r['costs']==dict(attempts=2,body=2044,header=1758,uncertain_body=0,uncertain_header=0),'Old cost/settlement differs')
    for ref in r['source_bindings']:checked(ref)
    metadata_ref=r['products'][0]['metadata'];metadata=read(checked(metadata_ref))
    selector=old.attachment(metadata,old.FILES[0]);require(selector==r['products'][0]['attachment'],'Old attachment selector differs')
    events=[json.loads(v) for v in (PARENT/'requests.jsonl').read_text().splitlines()]
    requests=[v for v in events if v['event']=='request'];heads=[v for v in events if v['event']=='response_headers']
    require([v['method'] for v in requests]==['GET','HEAD'] and requests[1]['url']==selector['url'] and
        heads[1]['headers']['ETag'] is None and heads[1]['headers']['Content-Length']=='21642012','Parent request/native identity changed')
    return dict(receipt=identity(p),ledger=identity(PARENT/'requests.jsonl'),metadata=metadata_ref,costs=r['costs'],
        attachment=selector,uparea_size=21642012,prior_keys=[[v['method'],v['url']] for v in requests])

def spatial_definition():
    ref=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/basin_evidence.r03.json')
    require(identity(ref)['sha256']=='aa5941f9298a6a4827ba57a8fc641ed993993b5b0d59ca28acf59d276b0cd20b','Retained context differs')
    payload=read(ref);points=[]
    def visit(value):
        if len(value)>=2 and type(value[0]) in (int,float):points.append(value[:2])
        else:
            for child in value:visit(child)
    visit(payload['geometry']['coordinates'])
    bounds=[min(p[0] for p in points),min(p[1] for p in points),max(p[0] for p in points),max(p[1] for p in points)]
    needed=[bounds[0]-.1,bounds[1]-.1,bounds[2]+.1,bounds[3]+.1]
    fixed=[old.CELL[1]-.45,old.CELL[0]-.45,old.CELL[1]+.45,old.CELL[0]+.45]
    require(fixed[0]<=needed[0]<needed[2]<=fixed[2] and fixed[1]<=needed[1]<needed[3]<=fixed[3],'Fixed9x9 does not cover context+margin; no automatic expansion')
    return dict(context=identity(ref),context_bbox=bounds,required_context_one_cell_margin=needed,
        fixed_region_bbox=fixed,shape=[9,9],offsets=list(range(-4,5)),scope='fixed_physical_support_no_candidate_search')

def plan():
    return dict(kind='glofas_coherent_response_plan_v1',limits=LIMITS,sources=sources(),parent=parent(),
        spatial=spatial_definition(),policy=POLICY,output=str(OUTPUT),
        new_request_order=['uparea_version_pinned_GET','unattempted_LDD_attachment_metadata_GET','LDD_version_pinned_GET'],
        no_automatic_fallback=True,no_retry=True,independent_decoder='scipy.io.netcdf_file on bounded memory view',**FLAGS)

class Budget:
    def __init__(self,root,guard,deadline,p):
        self.root=Path(root);self.guard=guard;self.deadline=deadline;self.c=dict(p['costs']);self.keys=set(map(tuple,p['prior_keys']));self.current=None
    def event(self,event,**fields):
        if event=='wire_charge':return
        raw=(json.dumps(dict(event=event,**fields),sort_keys=True,separators=(',',':'))+'\n').encode()
        require(len(raw)<=4096 and retained(self.root)+len(raw)+16384<=LIMITS['retained_bytes'],'Bounded durable ledger space')
        path=self.root/'requests.jsonl'
        require((path.stat().st_size if path.exists() else 0)+len(raw)<=16384,'Finite16KiB ledger ceiling')
        with path.open('ab') as f:f.write(raw);f.flush();__import__('os').fsync(f.fileno())
    def before(self,task):
        require(time.monotonic()<self.deadline,'Packet deadline')
        key=(task['method'],task['url']);require(key not in self.keys,'Previously attempted exact method/URL; no retry')
        require(self.c['attempts']<5 and self.c['body']+task['body_cap']<=32*1024**2 and self.c['header']+16384<=80*1024,'Revised cumulative allowance exhausted')
        self.guard(incoming=16*1024**2+max(0,128*1024-retained(self.root)))
        self.c['attempts']+=1;self.current=self.c['attempts'];self.keys.add(key)
        self.event('request',request=self.current,method='GET',url=task['url'],body_reservation=task['body_cap'],header_reservation=16384,policy=POLICY)

def request_once(task,budget,connection_factory=None):
    parts=urlparse(task['url']);require(parts.scheme=='https' and parts.netloc==old.HOST and not parts.fragment and task['method']=='GET','Exact public ECMWF GET required')
    if task['kind']=='metadata':require(task['url']==old.metadata_url(old.FILES[1]) and task['body_cap']==8192,'Only unattempted LDD metadata allowed')
    else:
        require(task['kind']=='whole' and task['body_cap']==task['expected_size'] and 32768<task['body_cap']<=32*1024**2,'Finite explicit whole entity size required')
        old.attachment(dict(results=[dict(type='attachment',title=task['filename'],version=dict(number=task['version']),_links=dict(download=task['url']))]),task['filename'])
    budget.before(task);wire=old.private_wire_reader()
    wire.LIMITS=dict(response_header_bytes=16384,response_body_wire_bytes=task['body_cap'],timeout_seconds=30)
    charges=dict(body=0,header=0,uncertain_body=0,uncertain_header=0,deadline=budget.deadline)
    def event(name,**fields):
        if name=='wire_charge':
            part=fields['part'];budget.c[part]+=fields['observed_bytes']+fields['uncertain_bytes'];budget.c['uncertain_'+part]+=fields['uncertain_bytes']
        budget.event(name,request=budget.current,**fields)
    charges['event']=event;connection=response=reader=None;clean=False;header_complete=False
    entity=bytearray();sha=hashlib.sha256()
    try:
        def response_class(sock,**kw):
            class RawSocket:
                def makefile(self,mode):return sock.makefile(mode,buffering=0)
            obj=http.client.HTTPResponse(RawSocket(),**kw);original=obj.begin
            def begin():
                nonlocal reader,header_complete
                reader=wire.WireReader(obj.fp,charges,sock);obj.fp=reader
                try:value=original();header_complete=True;return value
                finally:reader.header=False
            obj.begin=begin;return obj
        connection=(connection_factory or http.client.HTTPSConnection)(old.HOST,timeout=min(30,max(.001,budget.deadline-time.monotonic())),context=ssl.create_default_context());connection.response_class=response_class
        require(time.monotonic()<budget.deadline,'Deadline immediately before HTTP send')
        connection.request('GET',parts.path+'?'+parts.query,headers={'Accept-Encoding':'identity','Connection':'close','User-Agent':'Project1-GloFAS-explicit-coherent-entity/1.0'})
        response=connection.getresponse();require(all(len(response.headers.get_all(k,[]))<=1 for k in old.HEADERS),'Duplicate framing/header')
        headers={k:response.headers.get(k) for k in old.HEADERS};require(all(v is None or len(v)<=256 for v in headers.values()),'Oversized selected header')
        budget.event('response_headers',request=budget.current,status=response.status,headers=headers)
        require(response.status==200 and not headers['Location'] and not headers['Retry-After'],'Non200/redirect/rate-limit; no retry')
        require(headers['Content-Encoding'] in (None,'','identity') and headers['Transfer-Encoding'] is None,'Only uncompressed exact-length coherent entity')
        length=headers['Content-Length'];require(isinstance(length,str) and length.isdigit() and 0<int(length)<=task['body_cap'],'Finite exact entity length required')
        target=int(length)
        if task['kind']=='whole':require(target==task['expected_size'],'Native object length changed')
        while len(entity)<target:
            require(time.monotonic()<budget.deadline,'Finite coherent body deadline')
            raw=response.read(min(65536,target-len(entity)));require(bool(raw),'Truncated coherent entity')
            sha.update(raw);entity.extend(raw)
        payload=bytes(entity);require(hashlib.sha256(payload).hexdigest()==sha.hexdigest(),'Independent whole-entity hash differs')
        clean=True;return payload,headers,sha.hexdigest()
    finally:
        try:
            if not clean:
                rest=max(0,task['body_cap']-charges['body'])
                if rest:event('wire_charge',part='body',observed_bytes=0,uncertain_bytes=rest)
            if not header_complete:
                rest=max(0,16384-charges['header'])
                if rest:event('wire_charge',part='header',observed_bytes=0,uncertain_bytes=rest)
            budget.event('request_settled',request=budget.current,clean=clean,cumulative=dict(budget.c))
        finally:
            if response:response.close()
            if connection:connection.close()

class MemoryViewFile:
    """SciPy independent parser sees the original entity without a BytesIO copy."""
    def __init__(self,raw):self.view=memoryview(raw);self.pos=0;self.closed=False
    def seek(self,offset,whence=0):
        target=offset+(self.pos if whence==1 else len(self.view) if whence==2 else 0)
        require(0<=target<=len(self.view),'Independent decoder seek outside entity');self.pos=target;return target
    def tell(self):return self.pos
    def read(self,n=-1):
        n=len(self.view)-self.pos if n<0 else min(n,len(self.view)-self.pos)
        value=self.view[self.pos:self.pos+n];self.pos+=n
        return value.tobytes() if n<=65536 else value
    def close(self):self.closed=True

def decode(raw,filename,root,label):
    import scipy.io
    cdf=old.CDF(raw,len(raw));require(cdf.pos<=8192,'Actual CDF header exceeds8KiB retention profile')
    header=write(root,label+'.header.bin',raw[:cdf.pos]);cuts=bytearray();offsets=[]
    coordinates={};coordinate_vectors={}
    for axis,target,names,count in [('latitude',old.CELL[0],('latitude','lat'),1500),('longitude',old.CELL[1],('longitude','lon'),3600)]:
        rows=[v for v in cdf.variables if v['name'] in names];require(len(rows)==1,'Unique coordinate vector required');v=rows[0]
        require(len(v['dims'])==1 and cdf.dims[v['dims'][0]]['length']==count and v['type'] in (5,6),'Pre-v4 coordinate dimensions/type differ')
        require(v['attrs'].get('scale_factor',[1])==[1] and v['attrs'].get('add_offset',[0])==[0],'Packed coordinate profile unsupported')
        require(v['attrs'].get('units') in (('degrees_north','degree_north') if axis=='latitude' else ('degrees_east','degree_east')),'Coordinate unit mismatch')
        width=old.TYPES[v['type']][1];vector=raw[v['begin']:v['begin']+count*width]
        values=[cdf.scalar(v,vector[i*width:(i+1)*width]) for i in range(count)]
        step=.1 if values[1]>values[0] else -.1
        for i,value in enumerate(values):
            expected=values[0]+i*step
            tolerance=old.coordinate_precision(values[0],v['type'])+old.coordinate_precision(value,v['type'])+2*math.ulp(i*step)+2*math.ulp(expected)
            require(abs(value-expected)<=tolerance and (i==0 or (value-values[i-1])*step>0),'Full coordinate vector is not regular/monotone')
        native_target=target if axis=='latitude' or values[0]<0 else target%360
        position=(native_target-values[0])/step;index=round(position)
        require(abs(position-index)*.1<=old.coordinate_precision(values[0],v['type'])+4*math.ulp(native_target) and 4<=index<count-4,'Frozen cell unsupported by fixed9x9 grid')
        require(abs(values[index]-native_target)<=old.coordinate_precision(values[index],v['type']),'Frozen coordinate differs')
        chosen=sorted({0,1,count-1,index,*range(index-4,index+5)})
        entries=[]
        for i in chosen:
            sample=vector[i*width:(i+1)*width];entries.append([i,len(cuts),width]);cuts.extend(sample)
        coordinates[axis]=dict(name=v['name'],dimension=v['dims'][0],index=index,value=values[index],step=step,
            vector_SHA256=hashlib.sha256(vector).hexdigest(),native_begin=v['begin'],native_bytes=len(vector),native_type=v['type'],count=count,
            first=values[0],last=values[-1],all_values_regular=True,retained_raw_cuts=entries)
        coordinate_vectors[axis]=(v,values)
    field=cdf.variable_named('uparea' if filename==old.FILES[0] else 'ldd')
    require(len(field['dims'])==2 and set(field['dims'])=={v['dimension'] for v in coordinates.values()},'Native field axes differ')
    if filename==old.FILES[0]:require(field['attrs'].get('units') in ('m2','m^2','m**2'),'Area units invalid')
    else:require(field['type'] in (1,3,4) and field['attrs'].get('units') in ('-','1'),'LDD native type/unit invalid')
    ys=sorted(range(coordinates['latitude']['index']-4,coordinates['latitude']['index']+5),key=lambda i:coordinate_vectors['latitude'][1][i],reverse=True)
    xs=sorted(range(coordinates['longitude']['index']-4,coordinates['longitude']['index']+5),key=lambda i:coordinate_vectors['longitude'][1][i])
    region=[];native_bytes=bytearray();central=None
    for y in ys:
        row=[]
        for x in xs:
            idx=[y if d==coordinates['latitude']['dimension'] else x for d in field['dims']];at=cdf.offset(field,idx);width=old.TYPES[field['type']][1];chunk=raw[at:at+width];native_bytes.extend(chunk)
            try:value=cdf.scalar(field,chunk)
            except ValueError:value=None
            if value is not None:
                if filename==old.FILES[0]:value=value if value>0 else None
                else:require(value==int(value) and 1<=value<=9,'Malformed regional LDD code');value=int(value)
            row.append(value)
            if (y,x)==(coordinates['latitude']['index'],coordinates['longitude']['index']):central=value
        region.append(row)
    require(central is not None,'Frozen native scalar is missing/invalid')
    # Independent parser, same original response. It copies at most one native
    # field; the custom file view avoids a second full BytesIO/read-buffer copy.
    require(3*len(raw)+1024**2<=LIMITS['working_buffer_bytes'],'Conservative independent-decoder working-buffer bound')
    with scipy.io.netcdf_file(MemoryViewFile(raw),'r',mmap=False) as independent:
        for axis,(variable,values) in coordinate_vectors.items():
            decoded=independent.variables[variable['name']].data
            require(decoded.shape==(len(values),) and all(float(a)==b for a,b in zip(decoded,values)),'Independent coordinate decode differs')
        native=independent.variables[field['name']]
        for iy,y in enumerate(ys):
            for ix,x in enumerate(xs):
                idx=tuple(y if d==coordinates['latitude']['dimension'] else x for d in field['dims'])
                value=float(native.data[idx]);missing=any(value in field['attrs'].get(k,[]) for k in ('_FillValue','missing_value'))
                if not missing:
                    value=value*float(getattr(native,'scale_factor',1))+float(getattr(native,'add_offset',0))
                    missing=filename==old.FILES[0] and value<=0
                require((region[iy][ix] is None and missing) or (not missing and value==region[iy][ix]),'Independent regional scalar decode differs')
    cuts_ref=write(root,label+'.coordinate_cuts.bin',bytes(cuts));region_ref=write(root,label+'.region.bin',bytes(native_bytes))
    return dict(native_header=header,coordinate_support=coordinates,coordinate_raw_cuts=cuts_ref,region_raw=region_ref,
        fixed_scalar=central,region_values=region,region_order='north_to_south_rows_west_to_east_columns',
        region_latitudes=[coordinate_vectors['latitude'][1][i] for i in ys],
        region_longitudes=[(coordinate_vectors['longitude'][1][i]+180)%360-180 for i in xs],
        independent_decoder='scipy.io.netcdf_file',independent_values_checked=81,source_field_type=field['type'],
        working_buffer_bound_bytes=3*len(raw)+1024**2,whole_native_body_retained=False)

def reconcile(path,prior):
    costs=dict(prior);active=None;tail=False;lines=[];keys=set(map(tuple,parent()['prior_keys']))
    if Path(path).exists():
        raw=Path(path).read_bytes();require(len(raw)<=16384,'Bounded durable ledger')
        tail=bool(raw and not raw.endswith(b'\n'));lines=raw.splitlines();lines=lines[:-1] if tail else lines
    for line in lines:
        r=json.loads(line)
        if r['event']=='request':
            require(active is None and r['request']==costs['attempts']+1 and r.get('method')=='GET' and
                r.get('policy')==POLICY and type(r.get('body_reservation')) is int and
                0<r['body_reservation']<=LIMITS['body_wire_bytes'] and r.get('header_reservation')==16384,
                'Invalid request reservation/sequence')
            key=(r['method'],r['url']);parts=urlparse(r['url'])
            require(key not in keys and parts.scheme=='https' and parts.netloc==old.HOST and not parts.fragment,'Duplicate/unqualified durable selector')
            keys.add(key)
            active=r;costs['attempts']+=1
        elif r['event']=='response_headers':require(active is not None and r['request']==active['request'],'Unowned headers')
        elif r['event']=='request_settled':
            require(active is not None and r['request']==active['request'],'Unowned settlement');new=r['cumulative']
            require(set(new)==set(costs) and all(type(v) is int and v>=0 for v in new.values()) and type(r.get('clean')) is bool,'Invalid cumulative settlement')
            for part in ('body','header'):
                delta=new[part]-costs[part];uncertain=new['uncertain_'+part]-costs['uncertain_'+part]
                require(0<=uncertain<=delta<=active[part+'_reservation'],'Settled exposure outside reservation')
                if part=='body' and not r['clean']:require(delta==active['body_reservation'],'Nonclean body must carry full reservation')
            require(new['attempts']==costs['attempts'],'Attempt total differs');costs=dict(new);active=None
        else:raise ValueError('Unknown accounting event')
    if active:
        for part in ('body','header'):costs[part]+=active[part+'_reservation'];costs['uncertain_'+part]+=active[part+'_reservation']
    require(costs['attempts']<=5 and costs['body']<=32*1024**2 and costs['header']<=80*1024,'Cumulative revised cap exceeded')
    return dict(costs=costs,unsettled=active is not None,incomplete_tail=tail)

def execute(plan_path,authorization_path,guard,transport=request_once):
    p=read(plan_path);a=read(authorization_path);require(p==plan(),'Exact frozen revised plan required')
    require(a.get('kind')=='glofas_coherent_authorization_v1' and a.get('root_review_approved') is True and
        a.get('network_token')=='root_serial_glofas_coherent_r01' and a.get('plan')==identity(plan_path) and
        a.get('sources')==sources() and a.get('limits')==LIMITS and a.get('policy')==POLICY and a.get('output')==str(OUTPUT) and
        a.get('external_timeout_seconds')==300 and a.get('external_cleanup_seconds')==15,'Explicit revised source-bound authority required')
    expires=datetime.fromisoformat(a['expires_utc'].replace('Z','+00:00'));require(expires.tzinfo and datetime.now(timezone.utc)<expires,'Expired authority')
    require(OUTPUT.resolve()==OUTPUT and OUTPUT.is_dir(),'Exact prepared output root')
    lock=(BASE/'packet.lock').open('a+b');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    try:
        require(not (OUTPUT/'network.used.json').exists() and not (OUTPUT/'requests.jsonl').exists(),'No automatic restart')
        guard(incoming=16*1024**2+max(0,128*1024-retained(OUTPUT)))
        save(OUTPUT,'network.used.json',dict(plan=identity(plan_path),authorization=identity(authorization_path),started_utc=datetime.now(timezone.utc).isoformat()))
        b=Budget(OUTPUT,guard,time.monotonic()+min(300,(expires-datetime.now(timezone.utc)).total_seconds()),p['parent'])
        results=[];fatal=None;status='HOLD'
        try:
            selector=p['parent']['attachment'];size=p['parent']['uparea_size'];metadata_ref=p['parent']['metadata']
            for filename,label in zip(old.FILES,('uparea','ldd')):
                if filename==old.FILES[1]:
                    meta,headers,sha=transport(dict(kind='metadata',method='GET',url=old.metadata_url(filename),body_cap=8192),b)
                    metadata_ref=write(OUTPUT,'ldd.metadata.response',meta);payload=json.loads(meta);selector=old.attachment(payload,filename)
                    size=payload['results'][0].get('extensions',{}).get('fileSize')
                    require(type(size) is int and 32768<size<=32*1024**2,'Exact finite LDD metadata fileSize required')
                task=dict(kind='whole',method='GET',url=selector['url'],filename=filename,version=selector['attachment_version'],expected_size=size,body_cap=size)
                raw,headers,sha=transport(task,b)
                require(len(raw)==size and hashlib.sha256(raw).hexdigest()==sha,'Whole response evidence differs')
                row=dict(filename=filename,url=selector['url'],attachment=selector,metadata=metadata_ref,entity_bytes=len(raw),entity_SHA256=sha,
                    identity_policy=POLICY,no_ETag_assumption=True,native_full_file_saved=False,status='COHERENT_ENTITY_CAPTURED')
                results.append(row)
                try:row['native']=decode(raw,filename,OUTPUT,label);row['status']='NATIVE_FIXED_CELL_AND_REGION_VERIFIED'
                except Exception:
                    row['diagnostic_prefix']=write(OUTPUT,label+'.unsupported_prefix.bin',raw[:64]);raise
                raw=None;gc.collect()
            status='FIXED_NATIVE_SUPPORT_VERIFIED_PHYSICAL_AND_EDITION_REVIEW_REQUIRED'
        except Exception as error:fatal=dict(type=type(error).__name__,message=str(error)[:300])
        accounting=reconcile(OUTPUT/'requests.jsonl',p['parent']['costs'])
        if accounting['unsettled'] or accounting['incomplete_tail']:status='HOLD'
        else:require(accounting['costs']==b.c,'Final durable costs differ')
        routing=None
        if len(results)==2 and 'native' in results[1]:
            try:
                routing=old.contributors(results[1]['native']['region_values'],(4,4))
                routing.update(native_region_values_extracted=True,regional_HTTP_requests_executed=False,
                    scientific_catchment_correspondence='UNKNOWN',drainage_area_acceptance_threshold=None)
            except Exception as error:status='HOLD';fatal=dict(type=type(error).__name__,message=str(error)[:300])
        receipt=dict(kind='glofas_coherent_response_receipt_v1',status=status,error=fatal,policy=POLICY,
            plan=identity(plan_path),authorization=identity(authorization_path),sources=sources(),parent=p['parent'],
            products=results,accounting=accounting,costs=accounting['costs'],routing=routing,
            original_whole_file_prohibition_preserved_for_old_authority=True,
            this_phase_is_explicitly_revised_not_automatic_fallback=True,finished_utc=datetime.now(timezone.utc).isoformat(),**FLAGS)
        try:guard(incoming=16*1024**2+max(0,128*1024-retained(OUTPUT)))
        except Exception as error:receipt.update(status='HOLD_RESOURCE_BOUNDARY',resource_error=str(error)[:200])
        encoded=(json.dumps(receipt,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        require(len(encoded)<=16384,'Final receipt exceeds reserved16KiB; no unaccounted output')
        write(OUTPUT,'receipt.json',encoded,reserve=0);return receipt
    finally:fcntl.flock(lock,fcntl.LOCK_UN);lock.close()
