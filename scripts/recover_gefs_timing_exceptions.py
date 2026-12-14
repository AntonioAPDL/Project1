#!/usr/bin/env python3
"""Bounded GEFS mirror evidence and two-day earlier-issue candidate; no adoption."""
from __future__ import annotations
import argparse
from datetime import date, datetime, timedelta, timezone
import gzip
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import resource
import signal
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from shared_gefs_weather import Evidence, canonical, field_id, need
from audit_gefs_archive_timing import utc, parent_metadata
from run_gefs_expanded_metadata import selected_ranges
import qualify_gefs_native_daily as native

ROOT = Path('/home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01')
PRIOR = ROOT/'gefs_source_timing_r01/audit_r01/summary.json'
HOST = 'https://noaa-gefs-pds.s3.amazonaws.com/'
GCS = 'https://storage.googleapis.com/'
BUCKET = 'gfs-ensemble-forecast-system'
MIB = 1024**2
FLAGS = dict(source_adopted=False, input_release_promoted=False,
             historical_publication_proven=False, model_fits_started=0,
             fitting_authorized=False, article_changed=False)


def identity(path):
    p = Path(path); b = p.read_bytes()
    return dict(path=str(p), bytes=len(b), sha256=hashlib.sha256(b).hexdigest())


def allocations(root):
    return sum(p.lstat().st_blocks*512 for p in [root, *root.rglob('*')])


def select_scope(summary):
    e = Evidence(); s, sr = e.document(summary)
    need(s['fields']==35184 and s['fields_modified_after_earliest_deadline']==18
         and not s['source_adopted'], 'Prior exact scope differs')
    ref = next(r for r in s['artifacts'] if Path(r['path']).name=='fields.jsonl.gz')
    raw, _ = e.raw(ref['path'], ref); selected = []; total = 0
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        for line in f:
            total += len(line); need(total<=192*MIB, 'Expanded relation exceeds bound')
            row = json.loads(line)
            if row['timing']['modified_after_deadline']: selected.append(row)
    need(len(selected)==18 and len({r['url'] for r in selected})==9, 'Exception domain differs')
    need({r['target_date'] for r in selected}=={'2021-02-06','2021-03-06'}, 'Target scope differs')
    return dict(kind='gefs_exception_recovery_scope_v1', prior_summary=sr,
                prior_relation=ref, fields=selected, **FLAGS)


def gcs_metadata(doc, key, deadline):
    need(doc['bucket']==BUCKET and doc['name']==key, 'Mirror bucket/key differs')
    need(type(doc['generation']) is str and doc['generation'].isdigit()
         and type(doc['size']) is str and doc['size'].isdigit() and int(doc['size'])>0,
         'Invalid mirror generation/size')
    created = utc(doc['timeCreated']); updated = utc(doc['updated'])
    finalized = utc(doc['timeFinalized']) if doc.get('timeFinalized') else None
    need(updated>=created and (finalized is None or finalized>=created), 'Mirror dates inconsistent')
    return dict(generation=doc['generation'], size=int(doc['size']),
        time_created=doc['timeCreated'], time_finalized=doc.get('timeFinalized'), updated=doc['updated'],
        finalized_before_deadline=finalized is not None and finalized<=utc(deadline),
        created_before_deadline=created<=utc(deadline))


def validate_range(response, raw, start, end, size, *, etag=None, generation=None):
    h = {k.lower():v for k,v in response['headers'].items()}
    need(response['status']==206 and h.get('content-range')==f'bytes {start}-{end}/{size}'
         and len(raw)==end-start+1 and h.get('content-length')==str(len(raw)), 'Exact range refused')
    need(h.get('content-encoding') in (None,'','identity'), 'Encoded byte range refused')
    if etag is not None: need(h.get('etag')==etag, 'Parent ETag changed')
    if generation is not None: need(h.get('x-goog-generation')==generation, 'Mirror generation changed')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl): return None


class Recovery:
    def __init__(self, root):
        self.root = root; self.started = time.monotonic(); self.requests = 0
        self.body_reserved = 0; self.observed_body = 0; self.uncertain_body_reserved = 0
        self.seen = set(); self.outputs = []
        need(root.is_absolute() and root.resolve()==root and root.is_dir()
             and not any(root.iterdir()), 'Fresh empty namespace required')
        self.journal = (root/'requests.jsonl').open('xb'); os.chmod(root/'requests.jsonl',0o600)
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        # Bound the actual HTTP parser's status/header lines as well as receipts.
        http.client._MAXLINE = 1024; http.client._MAXHEADERS = 28

    def write(self, name, value, *, raw=False):
        data = value if raw else canonical(value); p = self.root/name
        need(len(data)<=4*MIB and allocations(self.root)+len(data)+65536<16*MIB,
             'Recovery retained bound exceeded')
        with p.open('xb') as f: f.write(data); f.flush(); os.fsync(f.fileno())
        p.chmod(0o600); ref = identity(p); self.outputs.append(ref); return ref

    def event(self, value):
        b = canonical(value); need(len(b)<=16384,'Oversized journal event')
        self.journal.write(b); self.journal.flush(); os.fsync(self.journal.fileno())

    def fetch(self, method, url, cap, *, headers=None):
        parsed = urllib.parse.urlsplit(url)
        need(method in ('GET','HEAD') and parsed.scheme=='https'
             and parsed.hostname in ('noaa-gefs-pds.s3.amazonaws.com','storage.googleapis.com')
             and not parsed.username and not parsed.fragment, 'Unapproved public request')
        h = dict(headers or {}); key = hashlib.sha256(canonical([method,url,h])).hexdigest()
        need(key not in self.seen, 'Duplicate request has no retry authority')
        need(0<=cap<=2*MIB and self.requests<128 and self.body_reserved+cap+1<=16*MIB
             and time.monotonic()-self.started<1170, 'Finite recovery allowance exhausted')
        free = os.statvfs(self.root).f_bavail*os.statvfs(self.root).f_frsize
        need(free>30*1024**3+4*MIB and allocations(self.root)<15*MIB
             and allocations(self.root.parent)<31*MIB, 'Fresh storage admission refused')
        self.requests += 1; self.body_reserved += cap+1; self.seen.add(key)
        request = dict(number=self.requests,key=key,method=method,url=url,headers=h,
                       body_reservation=cap+1,header_reservation=32768)
        self.event(dict(event='intent',**request)); raw=b''; response=None; error=None
        try:
            req = urllib.request.Request(url,method=method,headers={'Accept-Encoding':'identity',**h})
            try: stream = self.opener.open(req,timeout=20)
            except urllib.error.HTTPError as exc: stream=exc
            with stream:
                safe = {k:v for k,v in stream.headers.items() if k.lower() in {
                    'etag','last-modified','content-length','content-range','content-encoding','date',
                    'content-type','x-goog-generation','x-goog-metageneration','x-goog-hash'}}
                response = dict(status=stream.status,url=url,headers=safe)
                raw = stream.read(cap+1) if method!='HEAD' else b''
                need(len(raw)<=cap, 'Response entity exceeded cap')
        except Exception as exc: error=type(exc).__name__
        self.observed_body += len(raw)
        self.uncertain_body_reserved += cap+1 if error else 0
        payload = self.write(key+'.body',raw,raw=True) if raw else None
        receipt = dict(request=request,response=response,payload=payload,error=error,
                       observed_body_bytes=len(raw),uncertain_body_reservation=cap+1 if error else 0,
                       observed_at_utc=datetime.now(timezone.utc).isoformat())
        ref=self.write(key+'.receipt.json',receipt)
        self.event(dict(event='outcome',key=key,receipt=ref,error=error))
        return dict(raw=raw,response=response,error=error,receipt=ref,payload=payload)


def original_issue_recovery(run, scope):
    groups = {}
    for f in scope['fields']: groups.setdefault(f['url'],[]).append(f)
    result = []
    for url, fields in sorted(groups.items()):
        key=url[len(HOST):]; deadline=min(f['deadline'] for f in fields)
        meta_url=GCS+'storage/v1/b/'+BUCKET+'/o/'+urllib.parse.quote(key,safe='')+'?fields='+urllib.parse.quote(
            'name,bucket,generation,metageneration,size,md5Hash,crc32c,etag,timeCreated,timeFinalized,updated',safe=',')
        got=run.fetch('GET',meta_url,16384); item=dict(url=url,mirror_metadata=got['receipt'],fields=[],status='MIRROR_UNRESOLVED')
        if got['error'] is None and got['response']['status']==200:
            try:
                m=gcs_metadata(json.loads(got['raw']),key,deadline); item['metadata']=m
                if m['finalized_before_deadline']:
                    ix=run.fetch('GET',GCS+BUCKET+'/'+key+'.idx',65536)
                    need(ix['error'] is None and ix['response']['status']==200,'Mirror index unavailable')
                    task=dict(weather_issue_date=fields[0]['issue'],lead_hours=fields[0]['lead'],role=fields[0]['ensemble_role'])
                    ranges=selected_ranges(task,ix['raw'],m['size'])
                    for f in fields:
                        rng=next(r for r in ranges if r['short_name']==f['variable'])
                        target=GCS+BUCKET+'/'+key+'?generation='+m['generation']
                        native_get=run.fetch('GET',target,rng['end']-rng['start']+1,
                            headers={'Range':f"bytes={rng['start']}-{rng['end']}"})
                        need(native_get['error'] is None,'Mirror native request failed')
                        validate_range(native_get['response'],native_get['raw'],rng['start'],rng['end'],m['size'],generation=m['generation'])
                        match=hashlib.sha256(native_get['raw']).hexdigest()==f['native_sha256']
                        item['fields'].append(dict(field_id=f['field_id'],identical_native_bytes=match,receipt=native_get['receipt']))
                    item['status']='PASS_EARLY_MIRROR_IDENTICAL_MESSAGES' if all(x['identical_native_bytes'] for x in item['fields']) else 'HOLD_NATIVE_BYTES_DIFFER'
                else: item['status']='HOLD_MIRROR_GENERATION_NOT_FINALIZED_BEFORE_CUTOFF'
            except (ValueError,KeyError,StopIteration,json.JSONDecodeError) as exc:
                item['status']='HOLD_MIRROR_METADATA_OR_RANGE'; item['error']=type(exc).__name__
        versions=run.fetch('GET',HOST+'?versions&prefix='+urllib.parse.quote(key,safe='')+'&max-keys=5',32768)
        item['s3_versions_receipt']=versions['receipt']; item['s3_versions_status']=versions['response']['status'] if versions['response'] else None
        if versions['error'] is None and versions['response']['status']==200:
            tree=ET.fromstring(versions['raw']); ns={'s':'http://s3.amazonaws.com/doc/2006-03-01/'}
            item['version_listing_truncated']=tree.findtext('s:IsTruncated',namespaces=ns)
            item['listed_versions']=[dict(key=x.findtext('s:Key',namespaces=ns),version=x.findtext('s:VersionId',namespaces=ns),
                last_modified=x.findtext('s:LastModified',namespaces=ns)) for x in tree.findall('s:Version',ns)]
        result.append(item)
    return result


def candidate_task(target,role,lead):
    issue=(date.fromisoformat(target)-timedelta(days=3)).isoformat(); stem='geavg' if role=='provider_mean' else 'gec00'
    key=f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{lead:03d}'
    return dict(weather_issue_date=issue,cycle_hour_utc=0,lead_hours=lead,role=role,source_key=key,url=HOST+key,variables=['SOILW','APCP'])


def earlier_issue_candidate(run,scope):
    rows=[]; issues=[]; earliest={d:min(f['earliest_origin'] for f in scope['fields'] if f['target_date']==d) for d in ('2021-02-06','2021-03-06')}
    for target in sorted(earliest):
        parents=[]; failure=None
        for lead in (78,84,90,96):
            for role in ('provider_mean','control'):
                t=candidate_task(target,role,lead); head=run.fetch('HEAD',t['url'],0)
                try:
                    need(head['error'] is None and head['response']['status']==200,'Candidate HEAD unavailable')
                    h={k.lower():v for k,v in head['response']['headers'].items()}
                    parent=dict(etag=h['etag'],size=int(h['content-length']),last_modified=h['last-modified'])
                    parent_metadata(parent)
                    need(utc(t['weather_issue_date']+'T00:00:00Z')<=utc(parent['last_modified'])<=utc(earliest[target]+'T23:59:00Z'),
                         'Candidate object date outside issue/deadline')
                    ix=run.fetch('GET',t['url']+'.idx',65536)
                    need(ix['error'] is None and ix['response']['status']==200,'Candidate index unavailable')
                    ranges=selected_ranges(t,ix['raw'],parent['size'])
                    for rng in ranges:
                        row=dict(field_id=field_id(t['url'],rng,rng['short_name']),url=t['url'],task=t,parent=parent,
                                 range=rng,parent_record=head['receipt'],index_payload=ix['payload'])
                        need(native.field_identity(row)['target_date']==target,'Candidate target shifted')
                        parents.append(row)
                except (ValueError,KeyError,TypeError) as exc: failure=type(exc).__name__
        if failure is not None or len(parents)!=16:
            issues.append(dict(target=target,status='HOLD_CANDIDATE_METADATA_INCOMPLETE',error=failure)); continue
        manifest=run.write('candidate.'+target+'.manifest.json',dict(fields=parents,earliest_origin=earliest[target],**FLAGS))
        decoded=[]
        for row in parents:
            rng=row['range']; got=run.fetch('GET',row['url'],rng['end']-rng['start']+1,
                headers={'Range':f"bytes={rng['start']}-{rng['end']}",'If-Match':row['parent']['etag']})
            try:
                need(got['error'] is None,'Candidate native request failed')
                validate_range(got['response'],got['raw'],rng['start'],rng['end'],row['parent']['size'],etag=row['parent']['etag'])
                d=native.qualify_field(got['raw'],row,response=got['response']);decoded.append(d)
                run.write(row['field_id']+'.qualified.json',dict(native=d,receipt=got['receipt'],payload=got['payload']))
            except (ValueError,KeyError,TypeError) as exc: failure=type(exc).__name__
        if failure is None and len(decoded)==16:
            daily=native.aggregate_days(decoded);need(len(daily)==1 and daily[0]['target_date']==target,'Candidate aggregation shifted')
            dr=run.write('candidate.'+target+'.daily.json',daily)
            rows.extend(daily);issues.append(dict(target=target,status='PASS_TECHNICAL_EARLIER_ISSUE_DAY',manifest=manifest,daily=dr,fields=16))
        else: issues.append(dict(target=target,status='HOLD_CANDIDATE_NATIVE_INCOMPLETE',manifest=manifest,fields=len(decoded),error=failure))
    return issues,rows


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output-directory',type=Path,required=True);a=p.parse_args()
    resource.setrlimit(resource.RLIMIT_AS,(768*MIB,)*2);resource.setrlimit(resource.RLIMIT_CPU,(180,)*2);signal.alarm(1200)
    scope=select_scope(PRIOR);run=Recovery(a.output_directory);run.write('scope.json',scope)
    run.write('sources.json',[identity(Path(__file__).resolve()),*[identity(Path(__file__).resolve().with_name(n)) for n in
        ('qualify_gefs_native_daily.py','gefs_mean_control_math.py','run_gefs_expanded_metadata.py','shared_gefs_weather.py','audit_gefs_archive_timing.py')]])
    original=original_issue_recovery(run,scope);run.write('original_issue_recovery.json',original)
    candidate,days=([],[]) if all(r['status']=='PASS_EARLY_MIRROR_IDENTICAL_MESSAGES' for r in original) else earlier_issue_candidate(run,scope)
    run.journal.close()
    result=dict(kind='gefs_exception_recovery_v1',status='COMPLETE_EVIDENCE_AND_CANDIDATE_REVIEW',
        recovered_parents=sum(r['status']=='PASS_EARLY_MIRROR_IDENTICAL_MESSAGES' for r in original),
        original_issue_parents=9,original_issue=original,candidate_days=candidate,
        candidate_complete_days=len(days),candidate_native_fields=sum(d['native_field_count'] for d in days),
        actual_requests=run.requests,body_reservations=run.body_reserved,observed_entity_bytes=run.observed_body,
        uncertain_body_reservations=run.uncertain_body_reserved,
        conservative_header_reservations=run.requests*32768,request_journal=identity(run.root/'requests.jsonl'),
        artifacts=run.outputs,authoritative_catalog_changed=False,elapsed_seconds=time.monotonic()-run.started,
        finished_utc=datetime.now(timezone.utc).isoformat(),**FLAGS)
    run.write('final.json',result);print(json.dumps({k:v for k,v in result.items() if k not in ('artifacts','original_issue')},sort_keys=True))


if __name__=='__main__':main()
