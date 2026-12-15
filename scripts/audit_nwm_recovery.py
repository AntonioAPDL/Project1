#!/usr/bin/env python3
"""Independent compact NWM return verification and retained-control decoding.

Does not import the acquisition engine or contact upstream services. All point
records receive metadata/accounting checks; retained controls receive an
independent native re-decode. Other native chunks were transient at acquisition.
"""
import argparse
import base64
from datetime import datetime,timedelta,timezone
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import re


def insist(ok,message):
    if not ok:raise ValueError(message)


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for raw in iter(lambda:f.read(1024**2),b''):h.update(raw)
    return h.hexdigest()


def lines(path,limit=128*1024**2):
    total=0
    with gzip.open(path,'rb') as f:
        for line in f:
            total+=len(line);insist(total<=limit and len(line)<=20*1024**2,'DECOMPRESSED_RETURN_CAP')
            yield json.loads(line)


def key_times(key):
    m=re.fullmatch(r'nwm\.(\d{8})/medium_range(?:_mem([1-7]))?/nwm.t(\d{2})z.medium_range.channel_rt(?:_([1-7]))?\.f(\d{3})\.conus.nc',key)
    insist(m is not None and int(m[2] or '1')==int(m[4] or '1'),'RETURN_KEY_MEMBER')
    issue=datetime.strptime(m[1],'%Y%m%d').replace(hour=int(m[3]),tzinfo=timezone.utc)
    valid=issue+timedelta(hours=int(m[5]))
    day=issue.date().isoformat();version='v1.2' if day<'2019-06-19' else 'v2.0' if day<'2021-04-20' else 'v2.1' if day<'2022-06-28' else 'v2.2'
    return issue.isoformat(),valid.isoformat(),int(m[2] or '1'),version


def verify_point(row):
    issue,valid,member,version=key_times(row['key'])
    if row['status']!='PASS_NATIVE_POINT':return
    p=row['point'];parent=row['parent']
    insist(p['issue_utc']==issue and p['valid_utc']==valid and p['member']==member and p['expected_version']==version,'RETURN_TIME_VERSION')
    insist(p['feature_id']==17682474 and isinstance(p['index'],int) and 0<=p['index']<4000000,'RETURN_FEATURE')
    insist(p['native_attributes']['NWM_version_number']==version,'RETURN_NATIVE_VERSION')
    insist(p['units'] in ('m3 s-1','m3/s','m^3 s^-1') and p['scale']>0 and math.isfinite(p['offset']),'RETURN_UNITS_PACKING')
    insist(float(p['packed_value'])*p['scale']+p['offset']==p['value_cms'] and p['value_cms']>=0 and math.isfinite(p['value_cms']),'RETURN_PHYSICAL_FLOW')
    insist(math.log1p(p['value_cms'])==p['log1p_value'],'RETURN_LOG1P')
    insist(parent['generation'].isdecimal() and re.fullmatch(r'"[0-9a-fA-F]{32}"',parent['etag']) is not None,'RETURN_PARENT_IDENTITY')
    if row.get('reused_evidence'):return
    requests=row['requests'];insist(requests and requests[0]['method']=='HEAD','RETURN_HEAD')
    for r in requests:
        insist(r['error'] is None and r['uncertain_body']==r['uncertain_header']==0,'RETURN_UNSETTLED_SUCCESS')
        h=r['headers'];insist(h['x-goog-generation']==parent['generation'] and h['ETag']==parent['etag'],'RETURN_GENERATION')
        if r['method']=='GET':
            length=r['end']-r['start']+1
            insist(r['status']==206 and r['start']%65536==0 and 0<length<=65536 and r['body']==length
                and h['Content-Range']==f"bytes {r['start']}-{r['end']}/{parent['length']}" and int(h['Content-Length'])==length,'RETURN_RANGE')
    for k in ('body','header','uncertain_body','uncertain_header'):insist(row[k]==sum(r[k] for r in requests),'RETURN_ACCOUNTING')


class Cached(io.RawIOBase):
    def __init__(self,parent,blocks):self.length=parent['length'];self.blocks=blocks;self.pos=0
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.pos
    def seek(self,n,whence=0):
        p=n if whence==0 else self.pos+n if whence==1 else self.length+n;insist(0<=p<=self.length,'CONTROL_SEEK');self.pos=p;return p
    def read(self,n=-1):
        n=min(self.length-self.pos,n) if n>=0 else self.length-self.pos;insist(0<=n<=64*1024**2,'CONTROL_READ_CAP');out=bytearray()
        while len(out)<n:
            start=self.pos//65536*65536;insist(start in self.blocks,'CONTROL_UNFETCHED_BYTES')
            b=self.blocks[start][self.pos-start:self.pos-start+n-len(out)];insist(b,'CONTROL_SHORT_BLOCK');out.extend(b);self.pos+=len(b)
        return bytes(out)
    def readinto(self,target):
        b=self.read(len(target));target[:len(b)]=b;return len(b)


def verify_control(control,row):
    import h5py
    import numpy as np
    blocks={int(k):base64.b64decode(v,validate=True) for k,v in control['blocks'].items()}
    insist(sum(len(v) for v in blocks.values())<=8*1024**2,'CONTROL_BLOCK_CAP')
    requests={r['start']:r for r in row['requests'] if r['method']=='GET'}
    for start,body in blocks.items():
        insist(start in requests and hashlib.sha256(body).hexdigest()==requests[start]['data_sha256'],'CONTROL_BODY_IDENTITY')
    with h5py.File(Cached(control['parent'],blocks),'r') as f:
        p=row['point'];pos=p['index'];insist(int(f['feature_id'][pos])==17682474,'CONTROL_ID')
        ds=f['streamflow'];raw=ds[pos].item();a=float(np.asarray(ds.attrs.get('scale_factor',1)).item());b=float(np.asarray(ds.attrs.get('add_offset',0)).item())
        insist(raw==p['packed_value'] and a==p['scale'] and b==p['offset'] and float(raw)*a+b==p['value_cms'],'CONTROL_NATIVE_DECODE')
        for name,expected in [('model_initialization_time',p['issue_utc']),('model_output_valid_time',p['valid_utc'])]:
            v=np.asarray(f.attrs[name]).item();v=v.decode() if isinstance(v,bytes) else str(v)
            d=datetime.fromisoformat(v.replace('_','T').replace('Z','+00:00').replace(' UTC','+00:00'))
            if d.tzinfo is None:d=d.replace(tzinfo=timezone.utc)
            insist(d.isoformat()==expected,'CONTROL_NATIVE_TIME')
    return row['key']


def verify_batch(manifest_path,output):
    output=Path(output);manifest=json.loads(Path(manifest_path).read_bytes());close=json.loads((output/'closeout.json').read_bytes())
    insist(close['kind']=='nwm_point_batch_closeout_v1' and close['batch_id']==manifest['batch_id'] and close['site']==manifest['site'],'BATCH_IDENTITY')
    insist(close['manifest_sha256']==sha(manifest_path) and close['engine_sha256']==manifest['engine_sha256'],'BATCH_SOURCE_IDENTITY')
    insist(set(close['files'])=={'objects.journal.jsonl','points.jsonl.gz','controls.jsonl.gz','heartbeat.json','capacity.json'},'BATCH_FILE_DOMAIN')
    for name,ref in close['files'].items():
        p=output/name;insist(p.is_file() and not p.is_symlink() and p.stat().st_size==ref['bytes'] and sha(p)==ref['sha256'],'BATCH_FILE_HASH')
    expected={t['key']:t for t in manifest['tasks']};rows={};totals={k:0 for k in ('body','header','uncertain_body','uncertain_header')}
    for r in lines(output/'points.jsonl.gz'):
        insist(r['key'] in expected and r['key'] not in rows,'BATCH_UNEXPECTED_DUPLICATE_POINT');verify_point(r);rows[r['key']]=r
        for k in totals:totals[k]+=r[k]
    insist(len(rows)==close['counts']['started'] and sum(r['status']=='PASS_NATIVE_POINT' for r in rows.values())==close['counts']['pass_count'],'BATCH_COUNTS')
    for k,v in totals.items():insist(close['counts'][k]==v,'BATCH_AGGREGATE_ACCOUNTING')
    active=set();settled=set()
    for raw in (output/'objects.journal.jsonl').read_bytes().splitlines():
        ev=json.loads(raw);key=ev['key']
        if ev['event']=='start':insist(key in expected and key not in active and key not in settled,'JOURNAL_START');active.add(key)
        else:insist(ev['event']=='settled' and key in active,'JOURNAL_SETTLEMENT');active.remove(key);settled.add(key)
    insist(not active and settled==set(rows),'JOURNAL_UNSETTLED')
    controls=[]
    for c in lines(output/'controls.jsonl.gz',256*1024**2):
        key=c['task']['key'];insist(key in rows and expected[key].get('control') is True,'UNEXPECTED_CONTROL')
        if rows[key]['status']=='PASS_NATIVE_POINT':controls.append(verify_control(c,rows[key]))
    return rows,dict(status='PASS_INDEPENDENT_BATCH',points=len(rows),native_controls=len(controls),costs=totals,
                     http_attempts=close['counts']['attempts'],model_fits_started=0,source_adopted=False)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('manifest');p.add_argument('output');a=p.parse_args();rows,report=verify_batch(a.manifest,a.output);print(json.dumps(report))
