#!/usr/bin/env python3
"""Bounded NWM native-point extraction shared by local and Slurm workers.

Only public generation-pinned range reads; no models, credentials or source
adoption. Compact object records retain accounting; selected native controls
retain every fetched block. Other native blocks are transient, explicitly.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
from datetime import datetime, timedelta, timezone
from email.parser import BytesHeaderParser
import gzip
import hashlib
import http.client
import io
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import ssl
import sys
import time

HOST='storage.googleapis.com'; PREFIX='/national-water-model/'; BLOCK=65536; MIB=1024**2
LIMITS=dict(response_header_bytes=16384,response_body_wire_bytes=65536,timeout_seconds=20)
KEY=re.compile(r'nwm\.(\d{8})/(medium_range(?:_mem([1-7]))?)/nwm.t(\d{2})z.medium_range.channel_rt(?:_([1-7]))?\.f(\d{3})\.conus.nc')
STOP=False


def require(ok,message):
    if not ok:raise ValueError(message)


def encoded(obj):return (json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()


def atomic(path,obj):
    path=Path(path);temporary=path.with_name(path.name+'.new')
    with temporary.open('wb') as f:f.write(encoded(obj));f.flush();os.fsync(f.fileno())
    os.replace(temporary,path)


def version_on(day):
    return 'v1.2' if day<'2019-06-19' else 'v2.0' if day<'2021-04-20' else 'v2.1' if day<'2022-06-28' else 'v2.2'


def selection(key):
    m=KEY.fullmatch(key);require(m is not None,'CANONICAL_KEY_REQUIRED')
    issue=datetime.strptime(m[1],'%Y%m%d').replace(hour=int(m[4]),tzinfo=timezone.utc)
    member=int(m[3] or 1);require(member==int(m[5] or 1),'FILENAME_MEMBER_MISMATCH')
    return dict(issue_utc=issue.isoformat(),valid_utc=(issue+timedelta(hours=int(m[6]))).isoformat(),
                member=member,expected_version=version_on(issue.date().isoformat()))


class WireReader:
    # Qualified unbuffered reader arithmetic reused from the retained USGS/NWM
    # transport. Limits here apply independently to each native response.
    def __init__(self,stream,budget,sock=None):self.stream=stream;self.budget=budget;self.sock=sock;self.header=True;self.header_n=0;self.body_n=0
    def _read(self,method,n=-1):
        require(time.monotonic()<self.budget['deadline'],'REQUEST_DEADLINE')
        cap=LIMITS['response_header_bytes'] if self.header else LIMITS['response_body_wire_bytes']
        used=self.header_n if self.header else self.body_n
        require(used<cap,'RESPONSE_WIRE_CAP')
        n=min(cap-used,n) if n>=0 else cap-used
        if self.sock is not None:self.sock.settimeout(min(LIMITS['timeout_seconds'],max(.001,self.budget['deadline']-time.monotonic())))
        try:raw=getattr(self.stream,method)(n)
        except BaseException:
            part='header' if self.header else 'body';self.budget['uncertain_'+part]+=cap-used;self.budget[part]+=cap-used;raise
        if self.header:self.header_n+=len(raw);self.budget['header']+=len(raw)
        else:self.body_n+=len(raw);self.budget['body']+=len(raw)
        return raw
    def readline(self,n=-1):return self._read('readline',n)
    def read(self,n=-1):
        cap=LIMITS['response_header_bytes'] if self.header else LIMITS['response_body_wire_bytes']
        used=self.header_n if self.header else self.body_n;require(used<cap,'RESPONSE_WIRE_CAP')
        target=min(n,cap-used) if n>=0 else cap-used;out=bytearray()
        while len(out)<target:
            raw=self._read('read',target-len(out))
            if not raw:break
            out.extend(raw)
        return bytes(out)
    def readinto(self,target):
        raw=self.read(len(target));target[:len(raw)]=raw;return len(raw)
    def __getattr__(self,key):return getattr(self.stream,key)


class Transport:
    def __init__(self,key,deadline,connection_factory=None):
        selection(key);self.key=key;self.deadline=deadline;self.factory=connection_factory or http.client.HTTPSConnection
        self.connection=None;self.requests=[];self.body=0;self.header=0
    def close(self):
        if self.connection:self.connection.close();self.connection=None
    def request(self,method,generation=None,etag=None,start=0,end=0,length=None):
        cap=0 if method=='HEAD' else end-start+1
        require(len(self.requests)<128 and self.body+cap<=8*MIB and 0<=cap<=BLOCK,'OBJECT_WIRE_CAP')
        require(time.monotonic()<self.deadline,'OBJECT_DEADLINE')
        b=dict(deadline=min(self.deadline,time.monotonic()+30),body=0,header=0,uncertain_body=0,uncertain_header=0)
        capture=bytearray();headers_complete=False;status=None;data=b'';error=None;h={};response=None
        class Capture:
            def __init__(self,stream):self.stream=stream
            def readline(self,n=-1):
                raw=self.stream.readline(n);capture.extend(raw);return raw
            def __getattr__(self,k):return getattr(self.stream,k)
        def response_class(sock,**kwargs):
            class Raw:
                def makefile(self,mode):return sock.makefile(mode,buffering=0)
            obj=http.client.HTTPResponse(Raw(),**kwargs);begin=obj.begin
            def wrapped():
                nonlocal headers_complete
                obj.fp=WireReader(Capture(obj.fp),b,sock)
                try:
                    value=begin();headers_complete=True;return value
                finally:
                    if obj.fp is not None:obj.fp.header=False
            obj.begin=wrapped;return obj
        try:
            if self.connection is None:
                self.connection=self.factory(HOST,timeout=20,context=ssl.create_default_context())
            self.connection.response_class=response_class
            headers={'Accept-Encoding':'identity','User-Agent':'UCSC-NWM-point-recovery/1.0'}
            if method=='GET':
                require(generation and generation.isdecimal() and etag,'PINNED_GENERATION_REQUIRED')
                headers.update(Range=f'bytes={start}-{end}',**{'If-Match':etag})
            path=PREFIX+self.key+('?'+'generation='+generation if generation else '')
            self.connection.request(method,path,headers=headers);response=self.connection.getresponse();status=response.status
            require(len(capture)<=16384,'HEADER_CAP')
            msg=BytesHeaderParser().parsebytes(bytes(capture).split(b'\r\n',1)[1])
            for name in ('Content-Length','Content-Range','ETag','x-goog-generation','Last-Modified','Content-Encoding','Transfer-Encoding','Location','Retry-After'):
                values=msg.get_all(name,[]);require(len(values)<=1,'DUPLICATE_HTTP_HEADER');h[name]=values[0] if values else None
            require(h['Content-Encoding'] in (None,'identity') and h['Transfer-Encoding'] is None and not h['Location'],'ENCODING_REDIRECT_REFUSED')
            if status in (429,500,502,503,504):raise RuntimeError('TRANSIENT_HTTP_'+str(status))
            require(status==(200 if method=='HEAD' else 206),'HTTP_'+str(status))
            require(h['Content-Length'] is not None and h['Content-Length'].isdecimal(),'CONTENT_LENGTH_REQUIRED')
            if method=='HEAD':
                require(0<int(h['Content-Length'])<=64*MIB and h['x-goog-generation'] and h['x-goog-generation'].isdecimal()
                        and re.fullmatch(r'"[0-9a-fA-F]{32}"',h['ETag'] or ''),'PARENT_IDENTITY')
            else:
                require(h['x-goog-generation']==generation and h['ETag']==etag and int(h['Content-Length'])==cap
                        and h['Content-Range']==f'bytes {start}-{end}/{length}','RANGE_IDENTITY_MISMATCH')
                data=response.read(cap);require(len(data)==cap,'TRUNCATED_RANGE')
        except Exception as exc:
            error=type(exc).__name__+': '+str(exc)[:240];self.close()
            if b['body']<cap:b['uncertain_body']+=cap-b['body'];b['body']=cap
            if not headers_complete:b['uncertain_header']+=16384-b['header'];b['header']=16384
        finally:
            self.body+=b['body'];self.header+=b['header']
            self.requests.append(dict(method=method,start=start if method=='GET' else None,end=end if method=='GET' else None,
                status=status,headers=h,header_sha256=digest(bytes(capture)),data_sha256=digest(data),body=b['body'],header=b['header'],
                uncertain_body=b['uncertain_body'],uncertain_header=b['uncertain_header'],error=error))
            if response:response.close()
        if error:raise RuntimeError(error)
        return h,data


class Ranges(io.RawIOBase):
    def __init__(self,transport,parent,seed=None):self.transport=transport;self.parent=parent;self.pos=0;self.cache=dict(seed or {})
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.pos
    def seek(self,n,whence=0):
        p=n if whence==0 else self.pos+n if whence==1 else self.parent['length']+n
        require(0<=p<=self.parent['length'],'NATIVE_SEEK');self.pos=p;return p
    def read(self,n=-1):
        n=min(self.parent['length']-self.pos,n) if n>=0 else self.parent['length']-self.pos
        require(0<=n<=64*MIB,'NATIVE_READ_CAP');out=bytearray()
        while len(out)<n:
            start=self.pos//BLOCK*BLOCK
            if start not in self.cache:
                require(self.transport is not None,'OFFLINE_CACHE_MISS')
                _,data=self.transport.request('GET',generation=self.parent['generation'],etag=self.parent['etag'],
                    start=start,end=min(start+BLOCK,self.parent['length'])-1,length=self.parent['length']);self.cache[start]=data
            block=self.cache[start];part=block[self.pos-start:self.pos-start+n-len(out)]
            require(part,'MISSING_NATIVE_BYTES');out.extend(part);self.pos+=len(part)
        return bytes(out)
    def readinto(self,target):
        raw=self.read(len(target));target[:len(raw)]=raw;return len(raw)


def text_attr(value):
    import numpy as np
    a=np.asarray(value);require(a.size==1,'SCALAR_ATTRIBUTE');v=a.item();return v.decode() if isinstance(v,bytes) else str(v)


def utc(value):
    d=datetime.fromisoformat(value.replace('_','T').replace(' UTC','+00:00').replace('Z','+00:00'))
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)


def native_version_for(task, selected, parent):
    """A pinned numerical candidate exception never changes the public calendar."""
    exception=task.get('native_version_exception')
    if exception is None:return selected['expected_version']
    require(exception.get('kind')=='nwm_pinned_native_edition_candidate_v1'
            and exception.get('key')==task['key']
            and selected['issue_utc']=='2022-06-01T12:00:00+00:00'
            and selected['valid_utc'].startswith('2022-06-02T')
            and selected['expected_version']==exception.get('calendar_version')=='v2.1'
            and exception.get('native_version')=='v2.2'
            and exception.get('scientific_acceptance') is False,'NATIVE_EXCEPTION_SCOPE')
    require(parent is not None and exception.get('parent')==parent,'NATIVE_EXCEPTION_PARENT')
    evidence=exception.get('evidence',{});p=Path(evidence.get('path',''))
    require(p.is_file() and not p.is_symlink() and p.stat().st_size==evidence.get('bytes')
            and p.stat().st_size<=2*MIB and digest(p.read_bytes())==evidence.get('sha256'),
            'NATIVE_EXCEPTION_EVIDENCE')
    return exception['native_version']


def decode(reader,task):
    import h5py
    import numpy as np
    s=selection(task['key']);index=task.get('index');actual={}
    native_version=native_version_for(task,s,getattr(reader,'parent',None))
    with h5py.File(reader,'r',rdcc_nbytes=MIB) as h:
        ids,flow=h['feature_id'],h['streamflow']
        require(ids.ndim==flow.ndim==1 and ids.shape==flow.shape and 0<ids.size<=4000000
                and ids.dtype.kind in 'iu' and flow.dtype.kind in 'ifu','NATIVE_DIMENSIONS')
        require([v.name for v in flow.dims[0].values()]==[ids.name],'FLOW_DIMENSION_IDENTITY')
        for ds in (ids,flow):require(ds.chunks is None or math.prod(ds.chunks)*ds.dtype.itemsize<=64*MIB,'DECOMPRESSION_CAP')
        if index is None:
            require(task.get('allow_scan') is True,'INDEX_REQUIRED')
            found=np.flatnonzero(ids[:]==17682474);require(len(found)==1,'NATIVE_ID_NOT_UNIQUE');index=int(found[0])
        require(0<=index<ids.size and int(ids[index])==17682474,'NATIVE_ID_INDEX_MISMATCH')
        for name,expected in [('model_initialization_time',s['issue_utc']),('model_output_valid_time',s['valid_utc'])]:
            require(name in h.attrs and utc(text_attr(h.attrs[name])).isoformat()==expected,'NATIVE_TIME_MISMATCH')
        if s['expected_version']=='v1.2':
            require('model_version' in h.attrs and text_attr(h.attrs['model_version'])=='NWM 1.2','V12_NATIVE_MODEL_VERSION')
            actual=dict(model_version=text_attr(h.attrs['model_version']),NWM_version_number='v1.2',
                        configuration_evidence='canonical_medium_range_channel_rt_object_key')
        else:
            for name in ('NWM_version_number','model_configuration','model_output_type'):
                require(name in h.attrs,'NATIVE_VERSION_CONFIGURATION_REQUIRED');actual[name]=text_attr(h.attrs[name])
            require(actual['NWM_version_number']==native_version and actual['model_configuration']=='medium_range'
                    and actual['model_output_type']=='channel_rt','NATIVE_VERSION_CONFIGURATION_MISMATCH')
        if 'ensemble_member_number' in h.attrs:require(int(text_attr(h.attrs['ensemble_member_number']))==s['member'],'NATIVE_MEMBER_MISMATCH')
        else:require(s['expected_version']=='v1.2' and s['member']==1,'NATIVE_MEMBER_REQUIRED')
        for name,expected in [('reference_time',s['issue_utc']),('time',s['valid_utc'])]:
            if name in h:
                ds=h[name];units=text_attr(ds.attrs['units']);m=re.fullmatch(r'(seconds|minutes|hours) since (\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})(?: ?(?:UTC|\+00:00))?',units)
                require(m is not None and ds.size==1,'CF_TIME_UNITS');stamp=utc(m[2])+timedelta(seconds=float(np.asarray(ds[()]).item())*dict(seconds=1,minutes=60,hours=3600)[m[1]])
                require(stamp.isoformat()==expected,'CF_TIME_MISMATCH')
        unit=text_attr(flow.attrs['units']);require(unit in ('m3 s-1','m3/s','m^3 s^-1'),'FLOW_UNITS')
        raw=np.asarray(flow[index]).item();require(math.isfinite(float(raw)),'NONFINITE_PACKED')
        require('_Unsigned' not in flow.attrs or text_attr(flow.attrs['_Unsigned']).lower()=='false','UNSIGNED_UNSUPPORTED')
        for field in ('_FillValue','missing_value'):require(field not in flow.attrs or not np.any(np.asarray(flow.attrs[field])==raw),'MISSING_FLOW')
        for field,op in [('valid_min',lambda x,y:x>=y),('valid_max',lambda x,y:x<=y)]:require(field not in flow.attrs or op(raw,np.asarray(flow.attrs[field]).item()),'PACKED_RANGE')
        if 'valid_range' in flow.attrs:
            bounds=np.asarray(flow.attrs['valid_range']).reshape(-1);require(len(bounds)==2 and all(math.isfinite(float(x)) for x in bounds) and bounds[0]<=raw<=bounds[1],'PACKED_RANGE')
        scale=float(np.asarray(flow.attrs.get('scale_factor',1)).item());offset=float(np.asarray(flow.attrs.get('add_offset',0)).item())
        value=float(raw)*scale+offset;require(math.isfinite(scale) and scale>0 and math.isfinite(offset) and math.isfinite(value) and value>=0,'PHYSICAL_FLOW')
        result=dict(**s,native_attributes=actual,index=index,feature_id=17682474,packed_value=raw,scale=scale,offset=offset,
                    value_cms=value,log1p_value=math.log1p(value),units=unit,shape=list(flow.shape),dtype=str(flow.dtype),chunks=flow.chunks)
        if task.get('native_version_exception'):result['native_version_exception']=task['native_version_exception']
        return result


def independent_scalar(reader,index):
    """Second cache-only scalar interpretation; no producer packing function."""
    import h5py
    import numpy as np
    with h5py.File(reader,'r',rdcc_nbytes=MIB) as h:
        require(int(h['feature_id'][index])==17682474,'INDEPENDENT_ID')
        v=h['streamflow'];raw=v[index].item()
        scale=np.asarray(v.attrs['scale_factor']).item() if 'scale_factor' in v.attrs else 1
        bias=np.asarray(v.attrs['add_offset']).item() if 'add_offset' in v.attrs else 0
        return float(raw)*float(scale)+float(bias)


def extract(task):
    started=time.monotonic();transport=Transport(task['key'],started+120);parent=None;result=None;error=None;control=None;reader=None
    try:
        h,_=transport.request('HEAD');parent=dict(generation=h['x-goog-generation'],etag=h['ETag'],length=int(h['Content-Length']),last_modified=h['Last-Modified'])
        if task.get('pinned_parent') is not None:require(parent==task['pinned_parent'],'RETRY_PARENT_CHANGED')
        reader=Ranges(transport,parent);result=decode(reader,task)
        check=independent_scalar(Ranges(None,parent,reader.cache),result['index']);require(check==result['value_cms'],'INDEPENDENT_SCALAR_MISMATCH')
        require(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024<=768*MIB,'WORKER_RSS_CAP')
    except Exception as e:error=type(e).__name__+': '+str(e)[:500]
    finally:
        transport.close()
        if task.get('control') and reader is not None:
            import base64
            control=dict(parent=parent,task=task,point=result,blocks={str(k):base64.b64encode(v).decode() for k,v in reader.cache.items()})
    return dict(key=task['key'],status='PASS_NATIVE_POINT' if error is None else 'HOLD',point=result,parent=parent,
        requests=transport.requests,body=sum(r['body'] for r in transport.requests),header=sum(r['header'] for r in transport.requests),
        uncertain_body=sum(r['uncertain_body'] for r in transport.requests),uncertain_header=sum(r['uncertain_header'] for r in transport.requests),
        elapsed_seconds=time.monotonic()-started,error=error,control=control,
        accepted_for_model_inputs=False,source_adopted=False,fitting_authorized=False,model_fits_started=0)


def batch(manifest_path,output):
    global STOP
    STOP=False;started_epoch=time.time();started_monotonic=time.monotonic()
    manifest=json.loads(Path(manifest_path).read_bytes());output=Path(output);output.mkdir()
    require(digest(Path(__file__).read_bytes())==manifest['engine_sha256'],'ENGINE_IDENTITY')
    require(1<=manifest['workers']<=32 and len(manifest['tasks'])<=2048,'BATCH_BOUNDS')
    require(len({t['key'] for t in manifest['tasks']})==len(manifest['tasks']),'DUPLICATE_BATCH_TASK')
    if manifest['site']=='hummingbird':require(os.environ.get('SLURM_JOB_ID'),'SLURM_ALLOCATION_REQUIRED')
    deadline=min(time.time()+manifest.get('wall_seconds',1800),manifest['deadline_epoch'])
    require(shutil_disk_free(output)>=manifest.get('free_reserve_bytes',20*1024**3)+64*MIB,'BATCH_FREE_SPACE')
    proof=output/'capacity.test';block=b'\0'*MIB
    with proof.open('xb') as f:
        for _ in range(64):f.write(block)
        f.flush();os.fsync(f.fileno())
    h=hashlib.sha256()
    with proof.open('rb') as f:
        for raw in iter(lambda:f.read(MIB),b''):h.update(raw)
    require(h.hexdigest()==digest(block*64),'CAPACITY_READBACK');proof.unlink()
    atomic(output/'capacity.json',dict(status='PASS_BOUNDED_WRITE_FSYNC_READBACK',bytes=64*MIB,quota_established=False))
    counts=dict(pass_count=0,hold_count=0,started=0,body=0,header=0,attempts=0,uncertain_body=0,uncertain_header=0)
    signal.signal(signal.SIGTERM,lambda *_:globals().__setitem__('STOP',True))
    signal.signal(signal.SIGINT,lambda *_:globals().__setitem__('STOP',True))
    journal=(output/'objects.journal.jsonl').open('xb',buffering=0)
    stream=gzip.open(output/'points.jsonl.gz','xb');controls=gzip.open(output/'controls.jsonl.gz','xb')
    pending={};todo=iter(manifest['tasks']);exhausted=False
    atomic(output/'heartbeat.json',dict(counts=counts,active=0,utc=now(),site=manifest['site']))
    try:
        with ProcessPoolExecutor(max_workers=manifest['workers']) as pool:
            while pending or not exhausted:
                while not exhausted and not STOP and time.time()<deadline-130 and len(pending)<manifest['workers']:
                    if counts['body']+(len(pending)+1)*8*MIB>manifest.get('max_body_bytes',len(manifest['tasks'])*8*MIB):
                        exhausted=True;break
                    if (shutil_disk_free(output)<manifest.get('free_reserve_bytes',20*1024**3)):
                        STOP=True;break
                    task=next(todo,None)
                    if task is None:exhausted=True;break
                    journal.write(encoded(dict(event='start',key=task['key'],body_reservation=8*MIB,request_reservation=128,utc=now())));os.fsync(journal.fileno())
                    pending[pool.submit(extract,task)]=task;counts['started']+=1
                if STOP or time.time()>=deadline-130:exhausted=True
                if not pending:break
                done,_=wait(pending,timeout=1,return_when=FIRST_COMPLETED)
                for f in done:
                    task=pending.pop(f)
                    try:record=f.result()
                    except Exception as e:record=dict(key=task['key'],status='HOLD',error='WORKER_INTERRUPTED: '+type(e).__name__,requests=[],body=8*MIB,header=128*16384,uncertain_body=8*MIB,uncertain_header=128*16384)
                    control=record.pop('control',None)
                    stream.write(encoded(record));stream.flush()
                    if control:controls.write(encoded(control));controls.flush()
                    journal.write(encoded(dict(event='settled',key=task['key'],status=record['status'],utc=now())));os.fsync(journal.fileno())
                    counts['pass_count' if record['status']=='PASS_NATIVE_POINT' else 'hold_count']+=1
                    if record.get('error') and 'TRANSIENT_HTTP_' in record['error']:STOP=True
                    for key in ('body','header','uncertain_body','uncertain_header'):counts[key]+=record[key]
                    counts['attempts']+=len(record['requests'])
                atomic(output/'heartbeat.json',dict(counts=counts,active=len(pending),utc=now(),site=manifest['site']))
    finally:stream.close();controls.close();journal.close()
    files={p.name:dict(bytes=p.stat().st_size,sha256=digest(p.read_bytes())) for p in output.iterdir() if p.is_file()}
    receipt=dict(kind='nwm_point_batch_closeout_v1',batch_id=manifest['batch_id'],site=manifest['site'],counts=counts,
        files=files,manifest_sha256=digest(Path(manifest_path).read_bytes()),engine_sha256=digest(Path(__file__).read_bytes()),
        status='CLOSED',utc=now(),job_id=os.environ.get('SLURM_JOB_ID'),model_fits_started=0,source_adopted=False)
    receipt.update(started_epoch=started_epoch,finished_epoch=time.time(),elapsed_seconds=time.monotonic()-started_monotonic)
    atomic(output/'closeout.json',receipt);return receipt


def shutil_disk_free(path):
    import shutil
    return shutil.disk_usage(path).free


def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['batch','point']);p.add_argument('--manifest');p.add_argument('--output');p.add_argument('--key');p.add_argument('--index',type=int);a=p.parse_args()
    if a.mode=='batch':r=batch(a.manifest,a.output);print(json.dumps(r['counts']))
    else:
        r=extract(dict(key=a.key,index=a.index,allow_scan=a.index is None,control=True));atomic(a.output,r);print(json.dumps({k:r[k] for k in ('key','status','body','header','error')}))


if __name__=='__main__':main()
