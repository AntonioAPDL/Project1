#!/usr/bin/env python3
"""Finite pre-v4 GloFAS fixed-cell packet. Regional routing is offline only.

No retries, remote-library I/O, whole-file fallback, adoption or model fitting.
The wire reader is reused unchanged in a private, source-bound module instance.
"""
from __future__ import annotations
import argparse
import ast
from datetime import datetime, timezone
import fcntl
import hashlib
import http.client
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import ssl
import struct
import sys
import time
import types
from urllib.parse import parse_qs, urljoin, urlparse

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
STAGE=BASE/'common_input_release_20261209_r01/source_qualification_20261210_r01'
WIRE=BASE/'common_input_release_20261209_r01/independent_input_20261209_r01/gauge_sources.r01/expand_usgs_utc_coverage.py'
WIRE_SHA='23bc31fc7b116392639e6f6b3d51f27c052f84998f6510d1d1b17320f10b1a39'
HOST='confluence.ecmwf.int'
PAGE='242067380'
FILES=('glofas_upArea.nc','ldd_glofas.nc')
CELL=(37.05,-122.05)
LIMITS=dict(attempts=12,body_wire_bytes=104*1024,header_bytes=192*1024,
    response_header_bytes=16*1024,retained_bytes=384*1024,execution_seconds=180,timeout_seconds=30,workers=1)
FLAGS=dict(source_adopted=False,model_fits_started=0,article_changed=False,reference_results_modified=False,
    regional_native_downloads_authorized=False,historical_edition_certified=False,source_eligibility=False)
TYPES={1:('b',1),2:('c',1),3:('h',2),4:('i',4),5:('f',4),6:('d',8)}
HEADERS=('Content-Length','Content-Range','ETag','Last-Modified','Content-Encoding',
    'Content-Type','Transfer-Encoding','Location','Retry-After','Date')

class Hold(ValueError): pass

def require(ok,message):
    if not ok: raise Hold(message)

def now():return datetime.now(timezone.utc).isoformat()
def identity(path):
    p=Path(path);require(p.is_file() and not p.is_symlink(),'Regular source file required')
    raw=p.read_bytes();require(len(raw)<=1024**2,'Source metadata exceeds finite 1 MiB read limit')
    return dict(path=str(p.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def checked(ref):
    require(identity(ref['path'])==ref,'Bound source/evidence changed');return Path(ref['path'])
def read(path):return json.loads(Path(path).read_bytes())
def source_bindings():
    require(identity(WIRE)['sha256']==WIRE_SHA,'Previously qualified wire source changed')
    return [identity(p) for p in (__file__,WIRE,WIRE.with_name('qualify_usgs_utc_daily.py'),WIRE.with_name('audit_usgs_qualifier_policy.py'))]
def retained(root):
    total=0
    for p in Path(root).rglob('*'):
        require(not p.is_symlink(),'Packet symlinks forbidden')
        if p.is_file():total+=p.stat().st_size
    return total
def save(root,name,value,reserve=16384):
    data=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    return save_bytes(root,name,data,reserve)
def save_bytes(root,name,data,reserve=16384):
    root=Path(root);p=root/name
    require(p.parent==root and not p.exists(),'Exclusive direct packet output required')
    require(retained(root)+len(data)+reserve<=LIMITS['retained_bytes'],'Packet retained allowance exhausted')
    with p.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    return identity(p)

def metadata_url(filename):
    require(filename in FILES,'Unexpected static product')
    return f'https://{HOST}/rest/api/content/{PAGE}/child/attachment?filename={filename}&expand=version&limit=1'

def plan():
    return dict(kind='glofas_fixed_native_packet_v1',schema_version=1,limits=LIMITS,
        source_bindings=source_bindings(),stage=str(STAGE),output=str(STAGE/'glofas_r01'),
        scope=identity(STAGE/'scope.r01.json'),products=[dict(filename=f,metadata_url=metadata_url(f)) for f in FILES],
        fixed_cell=list(CELL),metadata_body_cap=16384,prefix_body_cap=32768,tiny_range_cap=32,
        supported_containers=['CDF1','CDF2'],no_whole_file_fallback=True,no_automatic_retry=True,
        stop_at_first_hold=True,regional_scope='not_authorized',**FLAGS)

def attachment(payload,filename):
    require(isinstance(payload,dict) and len(payload.get('results',[]))==1 and payload.get('size',1)==1,
        'Sole matching attachment metadata required')
    require(not payload.get('_links',{}).get('next'),'Attachment metadata pagination unsupported in fixed packet')
    item=payload['results'][0]
    require(item.get('type')=='attachment' and item.get('title')==filename,'Attachment title/type mismatch')
    version=item.get('version',{}).get('number')
    require(type(version) is int and version>0,'Positive native attachment version required')
    parent=item.get('_expandable',{}).get('container')
    if parent is not None:require(parent==f'/rest/api/content/{PAGE}','Attachment parent differs')
    href=item.get('_links',{}).get('download');require(isinstance(href,str),'Attachment download link absent')
    url=urljoin(f'https://{HOST}/',href);parts=urlparse(url);q=parse_qs(parts.query)
    require(parts.scheme=='https' and parts.netloc==HOST and not parts.fragment and
        parts.path==f'/download/attachments/{PAGE}/{filename}' and q.get('version')==[str(version)] and
        set(q)<={'version','modificationDate','api'} and len(url)<=512,'Unqualified attachment URL/version')
    return dict(filename=filename,url=url,attachment_id=item.get('id'),attachment_version=version,
        numerical_historical_edition_certified=False)

def strong_etag(headers):
    tag=headers.get('ETag')
    require(isinstance(tag,str) and re.fullmatch(r'"[^"\r\n]{1,256}"',tag) is not None,
        'Stable strong ETag required; weak/absent object identity held')
    return tag

def object_from_head(headers):
    length=headers.get('Content-Length')
    require(isinstance(length,str) and re.fullmatch(r'[1-9][0-9]*',length) is not None,
        'Exact positive static object length required')
    size=int(length);require(32768<size<=64*1024**2,'Unexpected object size; no full-file fallback')
    return dict(size=size,etag=strong_etag(headers),last_modified=headers.get('Last-Modified'))

def check_range(headers,start,end,obj):
    require(headers.get('Content-Range')==f'bytes {start}-{end}/{obj["size"]}', 'Exact Content-Range required')
    require(headers.get('Content-Length')==str(end-start+1),'Range length differs')
    require(strong_etag(headers)==obj['etag'],'Native object generation changed')
    require(headers.get('Transfer-Encoding') is None,'Chunked native range refused')

class Budget:
    def __init__(self,root,guard,deadline):
        self.root=Path(root);self.guard=guard;self.deadline=deadline
        self.c=dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0)
        self.keys=set();self.current=None
    def event(self,event,**fields):
        # Durable request reservations cover interruption; per-read charges stay
        # in memory until the single final cumulative settlement is durable.
        if event=='wire_charge':return
        data=(json.dumps(dict(event=event,**fields),sort_keys=True,separators=(',',':'))+'\n').encode()
        require(retained(self.root)+len(data)+16384<=LIMITS['retained_bytes'],'Ledger retained ceiling reached')
        with (self.root/'requests.jsonl').open('ab') as f:f.write(data);f.flush();os.fsync(f.fileno())
    def before(self,task):
        require(time.monotonic()<self.deadline,'Packet wall time reached')
        key=(task['method'],task['url'],task.get('start'),task.get('end'))
        require(key not in self.keys,'Exact request already attempted; no retry')
        require(self.c['attempts']<12 and self.c['body']+task['body_cap']<=LIMITS['body_wire_bytes'] and
            self.c['header']+16384<=LIMITS['header_bytes'],'Cumulative packet allowance reached')
        self.guard(incoming=16*1024**2+max(0,LIMITS['retained_bytes']-retained(self.root)))
        self.c['attempts']+=1;self.keys.add(key);self.current=self.c['attempts']
        self.event('request',request=self.current,method=task['method'],url=task['url'],
            start=task.get('start'),end=task.get('end'),body_reservation=task['body_cap'],header_reservation=16384)


def private_wire_reader():
    # All three old dependency files were already frozen and qualified; no copy
    # of their larger source trees is created in the new packet.
    text=WIRE.read_text();tree=ast.parse(text)
    nodes=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='WireReader']
    require(len(nodes)==1,'Qualified wire reader class missing/ambiguous')
    source=ast.get_source_segment(text,nodes[0])
    module=types.ModuleType('_glofas_private_qualified_wire')
    module.__dict__.update(time=time,require=require,LIMITS={})
    exec(compile(source,str(WIRE),'exec'),module.__dict__)
    return module

def request_once(task,budget,connection_factory=None):
    parsed=urlparse(task['url'])
    require(parsed.scheme=='https' and parsed.netloc==HOST and not parsed.fragment and task['method'] in ('GET','HEAD'),
        'Only exact public ECMWF HTTPS packet requests permitted')
    if task['kind']=='metadata':
        require(task['method']=='GET' and task['url'] in [metadata_url(f) for f in FILES] and task['body_cap']==16384,
            'Metadata URL/cap differs')
    else:
        query=parse_qs(parsed.query)
        require(parsed.path in [f'/download/attachments/{PAGE}/{f}' for f in FILES] and
            set(query)<={'version','modificationDate','api'} and len(query.get('version',[]))==1 and
            re.fullmatch('[1-9][0-9]*',query['version'][0]) is not None and len(task['url'])<=512 and
            task['kind'] in ('head','range'),'Native selector differs')
        if task['kind']=='head':require(task['method']=='HEAD' and task['body_cap']==0,'HEAD scope differs')
        else:require(task['method']=='GET' and type(task['start']) is int and type(task['end']) is int and
            0<=task['start']<=task['end'] and task['body_cap']==task['end']-task['start']+1<=32768,'Range/cap differs')
    budget.before(task)
    old=private_wire_reader()
    old.LIMITS=dict(response_header_bytes=16384,response_body_wire_bytes=task['body_cap'],timeout_seconds=30)
    charges=dict(body=0,header=0,uncertain_body=0,uncertain_header=0,deadline=budget.deadline)
    def event(name,**fields):
        if name=='wire_charge':
            part=fields['part'];budget.c[part]+=fields['observed_bytes']+fields['uncertain_bytes']
            budget.c['uncertain_'+part]+=fields['uncertain_bytes']
        budget.event(name,request=budget.current,**fields)
    charges['event']=event
    connection=response=reader=None;clean=False;header_complete=False
    try:
        def response_class(sock,**kwargs):
            class RawSocket:
                def makefile(self,mode):return sock.makefile(mode,buffering=0)
            obj=http.client.HTTPResponse(RawSocket(),**kwargs);original=obj.begin
            def begin():
                nonlocal reader,header_complete
                reader=old.WireReader(obj.fp,charges,sock);obj.fp=reader
                try:
                    value=original();header_complete=True;return value
                finally:reader.header=False
            obj.begin=begin;return obj
        connection=(connection_factory or http.client.HTTPSConnection)(HOST,
            timeout=min(30,max(.001,budget.deadline-time.monotonic())),context=ssl.create_default_context())
        connection.response_class=response_class
        outgoing={'Accept-Encoding':'identity','Connection':'close','User-Agent':'Project1-GloFAS-finite-static/1.0'}
        if task['kind']=='range':outgoing.update(Range=f'bytes={task["start"]}-{task["end"]}',**{'If-Match':task['object']['etag']})
        require(time.monotonic()<budget.deadline,'Packet deadline reached before HTTP request')
        connection.request(task['method'],parsed.path+('?' + parsed.query if parsed.query else ''),headers=outgoing)
        response=connection.getresponse()
        require(all(len(response.headers.get_all(k,[]))<=1 for k in HEADERS),'Duplicate framing/object header')
        headers={k:response.headers.get(k) for k in HEADERS}
        require(all(v is None or len(v)<=256 for v in headers.values()),'Selected response header exceeds256bytes')
        budget.event('response_headers',request=budget.current,status=response.status,headers=headers)
        require(response.status==(206 if task['kind']=='range' else 200) and
            not headers['Location'] and not headers['Retry-After'],'Unsuccessful/redirect/rate-limited response; no retry')
        require(headers['Content-Encoding'] in (None,'','identity'),'Compressed response refused')
        require(headers['Transfer-Encoding'] in (None,'chunked') and not
            (headers['Transfer-Encoding'] and headers['Content-Length']),'Unsupported or ambiguous HTTP framing')
        if task['kind']=='range':check_range(headers,task['start'],task['end'],task['object'])
        body=bytearray()
        if task['method']!='HEAD':
            advertised=headers['Content-Length']
            if advertised is not None:
                require(re.fullmatch('[0-9]+',advertised) is not None and int(advertised)<=task['body_cap'],'Body length exceeds declared cap')
                target=int(advertised)
                while len(body)<target:
                    raw=response.read(min(16384,target-len(body)));require(bool(raw),'Truncated response')
                    body.extend(raw)
            else:
                require(task['kind']=='metadata' and headers['Transfer-Encoding']=='chunked','Exact length or chunked metadata required')
                while True:
                    raw=response.read(16384)
                    if not raw:break
                    body.extend(raw)
            require(bool(body),'Empty native/metadata body')
        clean=True
        return bytes(body),headers
    finally:
        try:
            if not clean:
                remainder=max(0,task['body_cap']-charges['body'])
                if remainder:event('wire_charge',part='body',observed_bytes=0,uncertain_bytes=remainder,reason='nonclean_reserved_remainder')
            if not header_complete:
                remainder=max(0,16384-charges['header'])
                if remainder:event('wire_charge',part='header',observed_bytes=0,uncertain_bytes=remainder,reason='unknown_header_remainder')
            budget.event('request_settled',request=budget.current,clean=clean,cumulative=dict(budget.c))
        finally:
            if response:response.close()
            if connection:connection.close()

class CDF:
    """Bounded independent CDF1/CDF2 header reader; no data/network library I/O."""
    def __init__(self,raw,size):
        require(raw[:4] in (b'CDF\x01',b'CDF\x02'),'Unsupported native container: only qualified CDF1/CDF2')
        self.raw=raw;self.size=size;self.pos=4;self.version=raw[3]
        require(self.u32()==0,'Static file must have zero records')
        self.dims=self.list(10,self.dimension);require(self.dims and all(d['length']>0 for d in self.dims),'Unlimited/empty dimensions unsupported')
        require(len({d['name'] for d in self.dims})==len(self.dims),'Duplicate dimension names')
        self.attrs=self.attributes();self.variables=self.list(11,self.variable)
        require(len({v['name'] for v in self.variables})==len(self.variables),'Duplicate variable names')
        for v in self.variables:
            required=math.prod(self.dims[d]['length'] for d in v['dims'])*TYPES[v['type']][1]
            require(v['begin']>=self.pos and v['vsize']>=required and v['begin']+required<=size,'Variable data bounds invalid')
    def take(self,n):
        require(type(n) is int and 0<=n<=32768 and self.pos+n<=len(self.raw),'Header exceeds qualified prefix')
        raw=self.raw[self.pos:self.pos+n];self.pos+=n;return raw
    def u32(self):return struct.unpack('>I',self.take(4))[0]
    def name(self):
        n=self.u32();require(0<n<=128,'Bounded nonempty NetCDF name required')
        raw=self.take(n);self.take((-n)%4)
        return raw.decode('ascii')
    def list(self,tag,fn):
        marker,count=self.u32(),self.u32()
        require((marker==tag and count<=64) or (marker==count==0),'Malformed or excessive NetCDF list')
        return [fn() for _ in range(count)]
    def dimension(self):return dict(name=self.name(),length=self.u32())
    def attribute(self):
        name=self.name();kind,n=self.u32(),self.u32()
        require(kind in TYPES and n<=4096,'Unsupported attribute type/count')
        code,width=TYPES[kind];raw=self.take(width*n);self.take((-width*n)%4)
        value=raw.decode('ascii') if kind==2 else list(struct.unpack('>'+code*n,raw))
        return name,value
    def attributes(self):
        rows=self.list(12,self.attribute);require(len(dict(rows))==len(rows),'Duplicate attribute name');return dict(rows)
    def variable(self):
        name=self.name();n=self.u32();require(n<=8,'Excessive dimensions')
        dims=[self.u32() for _ in range(n)];require(all(d<len(self.dims) for d in dims),'Variable dimension ID invalid')
        attrs=self.attributes();kind=self.u32();require(kind in TYPES and kind!=2,'Unsupported static variable type')
        size=self.u32();begin=struct.unpack('>Q' if self.version==2 else '>I',self.take(8 if self.version==2 else 4))[0]
        return dict(name=name,dims=dims,attrs=attrs,type=kind,vsize=size,begin=begin)
    def variable_named(self,name):
        rows=[v for v in self.variables if v['name']==name];require(len(rows)==1,'Required unique static variable absent');return rows[0]
    def scalar(self,v,raw):
        code,width=TYPES[v['type']];require(len(raw)==width,'Native scalar byte count differs')
        if v['type']==1 and v['attrs'].get('_Unsigned','').lower()=='true':code='B'
        value=struct.unpack('>'+code,raw)[0]
        for key in ('_FillValue','missing_value'):
            require(value not in v['attrs'].get(key,[]),'Native missing/fill scalar')
        factor=v['attrs'].get('scale_factor',[1]);offset=v['attrs'].get('add_offset',[0])
        require(len(factor)==len(offset)==1,'Scalar scale/offset required')
        value=value*factor[0]+offset[0];require(math.isfinite(value),'Nonfinite native scalar');return value
    def offset(self,v,indices):
        require(len(indices)==len(v['dims']),'Dimension/index rank mismatch')
        index=0
        for d,i in zip(v['dims'],indices):
            length=self.dims[d]['length'];require(type(i) is int and 0<=i<length,'Native index outside variable')
            index=index*length+i
        return v['begin']+index*TYPES[v['type']][1]


def coordinate_precision(value,kind):
    """Two native ULPs plus arithmetic rounding, never a grid-size tolerance."""
    require(kind in (5,6) and math.isfinite(value),'Finite float coordinate required')
    if kind==5:
        magnitude=abs(value)
        ulp=2.**-149 if magnitude<2.**-126 else 2.**(math.frexp(magnitude)[1]-24)
    else:ulp=math.ulp(value)
    return 2*ulp+2*math.ulp(value)


def fixed_native(cdf,filename,fetch):
    """Fetch only first coordinate pair, selected coordinates and one scalar."""
    coords={};reads=[]
    for axis,target,aliases,expected in [('latitude',CELL[0],('latitude','lat'),1500),('longitude',CELL[1],('longitude','lon'),3600)]:
        candidates=[v for v in cdf.variables if v['name'] in aliases]
        require(len(candidates)==1,'Static coordinate variable ambiguous')
        v=candidates[0];require(len(v['dims'])==1 and cdf.dims[v['dims'][0]]['length']==expected and v['type'] in (5,6),
            'Static coordinate dimensions/type differ from pre-v4 grid')
        require(v['attrs'].get('units') in ('degrees_north','degree_north') if axis=='latitude' else
            v['attrs'].get('units') in ('degrees_east','degree_east'),'Coordinate units differ')
        width=TYPES[v['type']][1];raw=fetch(v['begin'],v['begin']+2*width-1)
        first,second=cdf.scalar(v,raw[:width]),cdf.scalar(v,raw[width:]);observed_step=second-first
        require(v['attrs'].get('scale_factor',[1])==[1] and v['attrs'].get('add_offset',[0])==[0],
            'Packed/scaled coordinates require a separate precision qualification')
        step=.1 if observed_step>0 else -.1
        first_precision=coordinate_precision(first,v['type'])
        second_precision=coordinate_precision(second,v['type'])
        require(abs(observed_step-step)<=first_precision+second_precision+2*math.ulp(.1),'Static coordinate increment differs')
        native_target=target if axis=='latitude' or first<0 else target%360
        position=(native_target-first)/step;index=round(position)
        require(abs(position-index)*abs(step)<=first_precision+4*math.ulp(native_target) and 0<=index<expected,
            'Frozen cell not on static grid')
        where=cdf.offset(v,[index]);value=cdf.scalar(v,fetch(where,where+width-1))
        selected_precision=coordinate_precision(value,v['type'])
        require(abs(value-native_target)<=selected_precision,'Selected static coordinate differs')
        coords[axis]=dict(index=index,dimension=v['dims'][0],value=value,first=first,step=step,
            actual_first_pair_step=observed_step,first_native_precision_bound=first_precision,
            selected_native_precision_bound=selected_precision)
    variable=cdf.variable_named('uparea' if filename==FILES[0] else 'ldd')
    require(len(variable['dims'])==2 and set(variable['dims'])=={coords[k]['dimension'] for k in coords},'Static field axes differ')
    index=[next(v['index'] for v in coords.values() if v['dimension']==d) for d in variable['dims']]
    where=cdf.offset(variable,index);width=TYPES[variable['type']][1];value=cdf.scalar(variable,fetch(where,where+width-1))
    if filename==FILES[0]:require(variable['attrs'].get('units') in ('m2','m^2','m**2') and value>0,'Upstream area unit/value invalid')
    else:require(variable['type'] in (1,3,4) and variable['attrs'].get('units') in ('-','1') and
        value==int(value) and 1<=value<=9,'Invalid/missing LDD type, unit or code')
    return dict(filename=filename,container='CDF'+str(cdf.version),native_coordinate_support=coords,
        native_variable=variable['name'],native_value=value,native_units=variable['attrs'].get('units'),
        field_indices=index,pit_code=value==5 if filename==FILES[1] else None,
        native_scalar_extraction='PASS',routed_catchment_correspondence='UNKNOWN',**FLAGS)


def contributors(window,target):
    """Offline-only finite LDD graph validation; missing neighbors hold closure."""
    rows=len(window);cols=len(window[0]) if rows else 0
    require(rows and cols and rows<=9 and cols<=9 and all(len(r)==cols for r in window),'Finite rectangular LDD fixture required')
    require(type(target[0]) is int and type(target[1]) is int and 0<=target[0]<rows and 0<=target[1]<cols,'Target outside LDD window')
    delta={1:(1,-1),2:(1,0),3:(1,1),4:(0,-1),6:(0,1),7:(-1,-1),8:(-1,0),9:(-1,1)}
    graph={};missing=set()
    for r,row in enumerate(window):
        for c,code in enumerate(row):
            require(code is None or type(code) is int,'Malformed LDD code')
            if code in (None,0):missing.add((r,c));continue
            require(type(code) is int and 1<=code<=9,'Malformed LDD code')
            if code==5:graph[r,c]=None
            else:dr,dc=delta[code];graph[r,c]=(r+dr,c+dc)
    require(target not in missing,'Frozen target LDD missing')
    for start in graph:
        seen=set();node=start
        while node in graph and graph[node] is not None:
            require(node not in seen,'LDD directed cycle invalid');seen.add(node);node=graph[node]
    selected={target};changed=True
    while changed:
        new={node for node,nxt in graph.items() if nxt in selected};changed=not new.issubset(selected);selected|=new
    boundary=any(r in (0,rows-1) or c in (0,cols-1) for r,c in selected)
    adjacent=any(abs(r-x)<=1 and abs(c-y)<=1 for r,c in selected for x,y in missing)
    return dict(status='INCOMPLETE_MISSING_OR_BOUNDARY' if boundary or adjacent else 'CLOSED_WITHIN_REGION',
        contributors=sorted([list(v) for v in selected]),reachable_boundary=boundary,unknown_adjacent_missing=adjacent,
        source_adopted=False,regional_native_downloads_executed=False)


def reconcile_ledger(path):
    """A durable open request retains its full body AND header reservation."""
    path=Path(path)
    raw=path.read_bytes() if path.exists() else b''
    require(len(raw)<=LIMITS['retained_bytes'],'Ledger exceeds own finite retained limit')
    incomplete=bool(raw and not raw.endswith(b'\n'))
    lines=raw.splitlines();lines=lines[:-1] if incomplete else lines
    costs=dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0)
    active=None;keys=set()
    for line in lines:
        row=json.loads(line);event=row['event']
        if event=='request':
            require(active is None,'Multiple open requests forbidden')
            key=(row['method'],row['url'],row.get('start'),row.get('end'))
            require(key not in keys and row['request']==costs['attempts']+1,'Duplicate request/sequence')
            require(type(row['body_reservation']) is int and 0<=row['body_reservation']<=32768 and
                row['header_reservation']==16384,'Reservation outside packet')
            keys.add(key);costs['attempts']+=1;active=row
        elif event=='response_headers':
            require(active is not None and row['request']==active['request'],'Unowned response metadata')
        elif event=='request_settled':
            require(active is not None and row['request']==active['request'],'Unowned settlement')
            new=row['cumulative'];require(set(new)==set(costs) and new['attempts']==costs['attempts'],'Malformed cumulative settlement')
            for part in ('body','header'):
                delta=new[part]-costs[part]
                uncertain=new['uncertain_'+part]-costs['uncertain_'+part]
                require(type(delta) is int and type(uncertain) is int and 0<=uncertain<=delta<=active[part+'_reservation'],
                    'Invalid cumulative settled exposure')
            require(row['clean'] or new['body']-costs['body']==active['body_reservation'],'Nonclean body not fully reserved')
            costs=dict(new);active=None
        else:raise Hold('Unknown durable accounting event')
    if active:
        for part in ('body','header'):
            costs[part]+=active[part+'_reservation'];costs['uncertain_'+part]+=active[part+'_reservation']
    require(costs['attempts']<=12 and costs['body']<=104*1024 and costs['header']<=192*1024,'Reconciled packet cap exceeded')
    return dict(costs=costs,unsettled_request_fully_reserved=active is not None,trailing_incomplete_record=incomplete)


def execute(plan_path,authorization_path,output,resource_guard,transport=request_once):
    p=read(plan_path);a=read(authorization_path);output=Path(output)
    require(p==plan(),'Frozen plan/source/scope changed')
    require(a.get('kind')=='glofas_fixed_native_authorization_v1' and a.get('root_review_approved') is True and
        a.get('network_token')=='root_serial_glofas_r01' and a.get('plan')==identity(plan_path) and
        a.get('source_bindings')==source_bindings() and a.get('limits')==LIMITS and
        a.get('output')==str(output.resolve()),'Exact root source-bound serial network authority required')
    require(a.get('external_timeout_seconds')==180 and a.get('external_cleanup_seconds')==15,
        'External180second hard deadline and15second cleanup supervision required')
    expiry=datetime.fromisoformat(a['expires_utc'].replace('Z','+00:00'))
    require(datetime.now(timezone.utc)<expiry,'Root network authority expired')
    require(output.absolute()==output.resolve()==STAGE/'glofas_r01' and output.is_dir(),'Exact existing packet root required')
    lock=(STAGE/'packet.lock').open('a+b');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    try:
        require(not (output/'authorization_used.json').exists() and not (output/'requests.jsonl').exists(),'Packet authority already consumed')
        resource_guard(incoming=16*1024**2+max(0,LIMITS['retained_bytes']-retained(output)))
        save(output,'authorization_used.json',dict(plan=identity(plan_path),authorization=identity(authorization_path),started_utc=now()))
        budget=Budget(output,resource_guard,time.monotonic()+min(180,(expiry-datetime.now(timezone.utc)).total_seconds()))
        products=[];status='HOLD';error=None
        def get(task,label):
            raw,headers=transport(task,budget)
            ref=save_bytes(output,label+'.response',raw)
            return raw,headers,ref
        try:
            for item in p['products']:
                filename=item['filename'];label='uparea' if filename==FILES[0] else 'ldd'
                raw,headers,ref=get(dict(kind='metadata',method='GET',url=item['metadata_url'],body_cap=16384),label+'.metadata')
                obj=attachment(json.loads(raw),filename);products.append(dict(attachment=obj,metadata=ref,status='METADATA_CAPTURED'))
                _,headers=transport(dict(kind='head',method='HEAD',url=obj['url'],body_cap=0),budget)
                object_meta=object_from_head(headers);products[-1]['object']=object_meta
                end=min(object_meta['size']-1,32767)
                raw,headers,ref=get(dict(kind='range',method='GET',url=obj['url'],start=0,end=end,body_cap=end+1,object=object_meta),label+'.prefix')
                products[-1]['prefix']=ref
                cdf=CDF(raw,object_meta['size']);counter=[0];cached=[(0,raw)]
                def fetch(start,end):
                    require(start>=0 and end<object_meta['size'],'Scalar range outside native object')
                    for offset,payload in cached:
                        if offset<=start and end<offset+len(payload):return payload[start-offset:end-offset+1]
                    require(end-start+1<=32,'Tiny coordinate/value range exceeds32bytes')
                    counter[0]+=1
                    value,_,ref=get(dict(kind='range',method='GET',url=obj['url'],start=start,end=end,
                        body_cap=end-start+1,object=object_meta),label+'.scalar'+str(counter[0]))
                    products[-1].setdefault('scalar_ranges',[]).append(ref);cached.append((start,value));return value
                products[-1].update(result=fixed_native(cdf,filename,fetch),status='FIXED_NATIVE_CELL_VERIFIED')
            status='FIXED_NATIVE_CELL_VERIFIED_ROUTING_AND_EDITION_HELD'
        except Exception as exc:error=dict(type=type(exc).__name__,message=str(exc))
        accounting=reconcile_ledger(output/'requests.jsonl')
        if accounting['unsettled_request_fully_reserved'] or accounting['trailing_incomplete_record']:
            status='HOLD';error=error or dict(type='UnsettledAccounting',message='Full open request reservation retained')
        else:require(accounting['costs']==budget.c,'Durable costs differ from in-memory exposure')
        receipt=dict(kind='glofas_fixed_native_receipt_v1',status=status,error=error,
            plan=identity(plan_path),authorization=identity(authorization_path),source_bindings=source_bindings(),
            finished_utc=now(),costs=accounting['costs'],accounting=accounting,products=products,
            gauge_drainage_area_capture='NOT_REQUESTED_REQUIRES_SEPARATELY_ACCOUNTED_CAPTURE_OR_RETAINED_EVIDENCE',
            regional_next_step='Separate finite routing budget and root approval required',**FLAGS)
        try:resource_guard(incoming=16*1024**2+max(0,LIMITS['retained_bytes']-retained(output)))
        except Exception as exc:receipt.update(status='HOLD',resource_failure=str(exc))
        save(output,'receipt.json',receipt,reserve=0)
        return receipt
    finally:fcntl.flock(lock,fcntl.LOCK_UN);lock.close()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--write-plan',type=Path,required=True)
    args=parser.parse_args(argv);value=plan();save(args.write_plan.parent,args.write_plan.name,value)
    print(json.dumps(identity(args.write_plan),sort_keys=True));return 0

if __name__=='__main__':raise SystemExit(main())
