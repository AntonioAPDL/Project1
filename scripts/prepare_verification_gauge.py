#!/usr/bin/env python3
"""Finite current-vintage gauge outcomes for verification only, never training.

Uses the established UTC integration, opaque qualifier adapter and durable
wire-accounting machinery. No source adoption, scoring, fitting or pagination.
"""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import csv
import gzip
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import ssl
import time
from urllib.parse import urlencode,urlparse

import prepare_usgs_contrasting_months as pilot
import reconcile_usgs_array_qualifiers as qualifiers
import physical_input_resources as resources
import weather_input_release_handoff as handoff

ROOT=resources.ROOT/'gauge'
OUTPUT=ROOT/'verification_r01'
KIND='current_vintage_gauge_verification_only_v1'
LIMITS=dict(attempts=24,response_body_wire_bytes=4*1024**2,body_wire_bytes=96*1024**2,
    response_header_bytes=16*1024,header_bytes=24*16*1024,retained_bytes=7*1024**2//2,
    maximum_features=10000,workers=1,execution_seconds=45*60,timeout_seconds=30)
MAXIMUM_MONTHLY_RECEIPT=32*1024
FINAL_RECEIPT_RESERVE=32*1024
FLAGS=dict(verification_only=True,training_use_permitted=False,source_adopted=False,
    quality_policy_adopted=False,historical_publication_reconstructed=False,
    full_1993_training_history_prepared=False,model_fits_started=0,fitting_authorized=False,
    article_changed=False,reference_results_modified=False,legacy_91_meaning_resolved=False)
require,read,identity,checked,now=pilot.require,pilot.read,pilot.identity,pilot.checked,pilot.now


def source_bindings():
    paths=[Path(__file__),Path(qualifiers.__file__),Path(resources.__file__),Path(handoff.__file__),
           Path(handoff.gate.__file__),*[Path(row['path']) for row in pilot.sources()]]
    return [identity(path) for path in dict.fromkeys(paths)]


def calendar():
    roles=handoff.roles()
    pairs=[dict(origin=origin,study_role=role,forecast_day=k,
        target_date=(date.fromisoformat(origin)+timedelta(days=k)).isoformat())
        for origin,role in roles.items() for k in range(1,29)]
    dates=sorted({pair['target_date'] for pair in pairs})
    require(len(pairs)==1428 and len(dates)==729 and dates[0]=='2021-01-24' and dates[-1]=='2023-01-22',
            'Frozen verification calendar changed')
    require(dates==[(date.fromisoformat(dates[0])+timedelta(days=k)).isoformat() for k in range(729)],
            'Verification union must be continuous')
    chunks=[];point=date.fromisoformat(dates[0]);end=date.fromisoformat(dates[-1])+timedelta(days=1)
    while point<end:
        following=date(point.year+1,1,1) if point.month==12 else date(point.year,point.month+1,1)
        following=min(following,end)
        chunks.append(dict(month=point.strftime('%Y%m'),start_day=point.isoformat(),
                           end_exclusive=following.isoformat(),days=(following-point).days))
        point=following
    require(len(chunks)==25 and sum(c['days'] for c in chunks)==729,'Fixed25-chunk calendar required')
    return dict(origin_roles=roles,origin_target_pairs=pairs,dates=dates,chunks=chunks)


def task(chunk):
    return dict(name=chunk['month'],method='GET',start_day=chunk['start_day'],end_exclusive=chunk['end_exclusive'],
        max_body_bytes=LIMITS['response_body_wire_bytes'],url=pilot.modern.ROOT+'continuous/items?'+urlencode(dict(
            f='json',time_series_id='81fdf73e98614040959b5c3b2dcc7423',
            datetime=chunk['start_day']+'T00:00:00Z/'+chunk['end_exclusive']+'T00:00:00Z',limit=10000)))


def make_plan():
    c=calendar();reuse_path=ROOT/'202212/receipt.json';reuse=read(reuse_path)
    require(reuse['status']=='DIAGNOSTIC_MONTH_CAPTURED' and reuse['summary']['numerically_complete_days']==31,
            'Exact retained December2022 diagnostic required')
    checked(reuse['native_archive']['gzip']);checked(reuse['daily_table'])
    tasks=[task(chunk) for chunk in c['chunks'] if chunk['month']!='202212']
    return dict(kind=KIND,created_utc=now(),limits=LIMITS,source_bindings=source_bindings(),
        calendar=c,request_tasks=tasks,reused_december_receipt=identity(reuse_path),parent=pilot.prior.parent(),
        raw_retention='Lossless gzip9 mtime0 before interpretation; raw and compressed hashes',
        edition_interpretation='Later observed current numerical edition: candidate verification outcomes only',
        publication_interpretation='Verification targets need not have been published at forecast issuance; training use forbidden',
        quality_interpretation='Approved and no opaque additional flag is an unadopted diagnostic mask',
        no_retry_or_pagination=True,all_prior_gauge_allowances_preserved=True,**FLAGS)


def retained():
    paths=list(OUTPUT.rglob('*'))
    require(not any(path.is_symlink() for path in paths),'No hidden symlinked retention')
    return sum(path.stat().st_size for path in paths if path.is_file())


def request_once(item,budget,connection_factory=None):
    require(item==budget['task'] and item in budget['allowed_tasks'] and budget['attempts']==0,
            'Exact unattempted verification task required')
    require(time.monotonic()<budget['deadline'],'Finite verification deadline reached')
    parsed=urlparse(item['url']);cap=item['max_body_bytes']
    require(parsed.scheme=='https' and parsed.netloc=='api.waterdata.usgs.gov' and
        parsed.path=='/ogcapi/v1/collections/continuous/items' and not parsed.fragment and
        cap==LIMITS['response_body_wire_bytes'],'Qualified fixed modern source required')
    budget['attempts']=1;budget['event']('request',method='GET',url=item['url'],body_reservation=cap,
        header_reservation=LIMITS['response_header_bytes'])
    clean=headers_complete=False;response=connection=None
    try:
        def response_class(sock,**kwargs):
            class Unbuffered:
                def makefile(self,mode):return sock.makefile(mode,buffering=0)
            obj=http.client.HTTPResponse(Unbuffered(),**kwargs);original=obj.begin
            def begin():
                nonlocal headers_complete
                reader=pilot.modern.WireReader(obj.fp,budget,cap,sock);obj.fp=reader
                try:result=original();headers_complete=True;return result
                finally:reader.header=False
            obj.begin=begin;return obj
        connection=(connection_factory or http.client.HTTPSConnection)(parsed.hostname,
            timeout=min(30,max(.001,budget['deadline']-time.monotonic())),context=ssl.create_default_context())
        connection.response_class=response_class
        if hasattr(connection,'connect'):connection.connect()
        require(time.monotonic()<budget['deadline'],'Verification deadline before HTTP send')
        connection.request('GET',parsed.path+'?'+parsed.query,headers={'Accept-Encoding':'identity',
            'Accept':'application/geo+json, application/json','Connection':'close',
            'User-Agent':'Project1-bounded-verification-gauge/1.0'})
        response=connection.getresponse();headers=dict(response.headers)
        selected={k:v for k,v in headers.items() if k.lower() in {'content-type','content-length',
            'transfer-encoding','content-encoding','date','last-modified','etag','retry-after','location',
            'x-ratelimit-limit','x-ratelimit-remaining','x-ratelimit-reset'}}
        budget['event']('response_headers',url=item['url'],status=response.status,headers=selected)
        require(response.status==200 and not response.headers.get('Location') and
            not response.headers.get('Retry-After'),'HTTP failure, redirect or rate limit; stop without retry')
        require(response.headers.get('Content-Encoding') in (None,'','identity'),'No server compression')
        require(all(len(response.headers.get_all(k,[]))<=1 for k in
            ('Content-Length','Transfer-Encoding','Content-Encoding','Location','Retry-After')),'Ambiguous framing')
        transfer,declared=response.headers.get('Transfer-Encoding'),response.headers.get('Content-Length')
        require(transfer in (None,'chunked') and not(transfer and declared),'Unsupported framing')
        require(declared is None or declared.isdecimal() and 0<int(declared)<=cap,'Declared body exceeds finite cap')
        body=bytearray()
        while True:
            require(time.monotonic()<budget['deadline'],'Verification packet deadline reached')
            block=response.read(16384)
            if not block:break
            body.extend(block)
        require(body and (declared is None or len(body)==int(declared)),'Empty or truncated native response')
        clean=True;return bytes(body),headers
    finally:
        try:
            if not clean:
                remaining=max(0,cap-budget['body']);budget['body']+=remaining;budget['uncertain_body']+=remaining
            if not headers_complete:
                remaining=max(0,LIMITS['response_header_bytes']-budget['header'])
                budget['header']+=remaining;budget['uncertain_header']+=remaining
            budget['event']('request_settled',url=item['url'],attempts=budget['attempts'],clean=clean,
                cumulative_body_wire_bytes=budget['body'],cumulative_header_bytes=budget['header'],
                uncertain_body_bytes=budget['uncertain_body'],uncertain_header_bytes=budget['uncertain_header'])
        finally:
            try:
                if response:response.close()
            finally:
                if connection:connection.close()


def analyze(raw,plan,item):
    native=json.loads(raw);prepared,encoding=qualifiers.adapt(native)
    days,summary=pilot.analyze_month(prepared,plan,item)
    # Full native archive is authoritative; avoid duplicating every flag in receipts.
    compact={k:v for k,v in encoding.items() if k!='changes'}
    compact['original_native_qualifier_counts']=dict(Counter(qualifiers.canonical(
        f['properties'].get('qualifier')) for f in native['features']))
    require(len(compact['original_native_qualifier_counts'])<=100,'Unreviewed flag vocabulary size')
    boundaries={}
    for feature in native['features']:
        prop=feature['properties'];stamp=pilot.modern.gauge.utc_stamp(prop['time']).isoformat()
        if stamp in (pilot.modern.gauge.midnight(item['start_day']).isoformat(),
                     pilot.modern.gauge.midnight(item['end_exclusive']).isoformat()):
            keys=('time_series_id','monitoring_location_id','parameter_code','statistic_id','value',
                  'unit_of_measure','approval_status','qualifier','last_modified')
            boundaries[stamp]={key:prop.get(key) for key in keys}
    return days,summary,compact,boundaries


def combine(chunks,cal):
    all_days={};boundary_checks=[];previous=None
    for chunk in chunks:
        if previous:
            key=pilot.modern.gauge.midnight(chunk['task']['start_day']).isoformat()
            a,b=previous['boundaries'].get(key),chunk['boundaries'].get(key)
            require(a is None or b is None or a==b,'Conflicting shared-midnight native observations; retain both editions')
            boundary_checks.append(dict(timestamp_utc=key,status='MATCH' if a is not None and b is not None else 'MISSING_ENDPOINT'))
        for row in chunk['days']:
            require(row['date'] not in all_days,'Duplicate daily verification value cannot be overwritten')
            all_days[row['date']]=dict(date=row['date'],discharge_cms=row['mean_discharge_cms'],
                numerically_complete=row['numerically_complete'],
                unadopted_quality_candidate_complete=row['approved_no_other_flag_candidate_complete'],
                source_month=chunk['task']['name'],native_content_sha256=chunk['native_sha256'],
                use_role='verification_only',training_use_permitted=False)
        previous=chunk
    require(sorted(all_days)==cal['dates'],'Exact729-day verification union required')
    pairs=[dict(row,verification_numerically_complete=all_days[row['target_date']]['numerically_complete'],
        unadopted_quality_candidate_complete=all_days[row['target_date']]['unadopted_quality_candidate_complete'],
        training_use_permitted=False) for row in cal['origin_target_pairs']]
    require(len(pairs)==1428,'Exact1428 forecast-target pairs required')
    return [all_days[key] for key in sorted(all_days)],pairs,boundary_checks


def table_bytes(rows):
    stream=io.StringIO(newline='');writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
    writer.writeheader();writer.writerows(rows);return stream.getvalue().encode()


def json_bytes(value):
    return (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()


def save_monthly_receipt(path,row,own_guard):
    raw=json_bytes(row)
    if len(raw)>MAXIMUM_MONTHLY_RECEIPT:
        # Opaque native flags are already retained losslessly. A huge value must
        # not inflate a derived receipt or silently remove the scientific HOLD.
        kept={key:row[key] for key in ('month','task','archive','native_content_seen','accounting') if key in row}
        row=dict(kept,status='HOLD',error_type='ReceiptSizeLimit',
            error='Scientific metadata exceeds32KiB; inspect retained native response; no later requests',
            oversized_scientific_metadata_omitted=True,**FLAGS)
        raw=json_bytes(row)
    require(len(raw)<=MAXIMUM_MONTHLY_RECEIPT,'Bounded monthly receipt required')
    own_guard(len(raw)+FINAL_RECEIPT_RESERVE)
    return row,pilot.modern.save_raw(path,raw)


def execute(plan_path,authority_path,guard,transport=request_once):
    p,a=read(plan_path),read(authority_path)
    require(a.get('kind')==KIND and a.get('root_review_approved') is True and a.get('plan')==identity(plan_path) and
        a.get('source_bindings')==source_bindings() and a.get('limits')==LIMITS and a.get('output')==str(OUTPUT) and
        a.get('training_use_permitted') is False and a.get('source_adoption_authorized') is False and
        a.get('verification_only') is True and a.get('fitting_authorized') is False and
        a.get('full_history_acquisition_authorized') is False and
        a.get('automatic_retries')==0,'Exact finite verification-only authority required')
    fresh=make_plan();require({k:v for k,v in p.items() if k!='created_utc'}==
        {k:v for k,v in fresh.items() if k!='created_utc'},'Verification scope or source changed')
    expires=pilot.modern.gauge.utc_stamp(a['expires_utc'])
    require(datetime.now(timezone.utc)<expires and not OUTPUT.exists(),'Fresh unexpired verification packet required')
    guard(incoming=LIMITS['retained_bytes'])
    pilot.save(ROOT/'verification.used.json',dict(plan=identity(plan_path),authority=identity(authority_path),
        started_utc=now(),limits=LIMITS,all_prior_allowances_preserved=True,**FLAGS))
    OUTPUT.mkdir();chunks=[];month_refs=[];total={k:0 for k in ('attempts','body','header','uncertain_body','uncertain_header')}
    def own_guard(incoming):
        require(retained()+incoming<=LIMITS['retained_bytes'],'Verification3.5MiB retention cap reached')
        guard(incoming=incoming)
    deadline=time.monotonic()+min(LIMITS['execution_seconds'],max(0,(expires-datetime.now(timezone.utc)).total_seconds()))
    report=dict(kind=KIND,status='HOLD',plan=identity(plan_path),authority=identity(authority_path),limits=LIMITS,**FLAGS)
    try:
        for spec in p['calendar']['chunks']:
            require(time.monotonic()<deadline,'Finite verification packet deadline')
            item=task(spec)
            if spec['month']=='202212':
                reuse=read(checked(p['reused_december_receipt']));archive=reuse['native_archive']
                raw=gzip.decompress(checked(archive['gzip']).read_bytes())
                require(len(raw)==archive['uncompressed_bytes'] and hashlib.sha256(raw).hexdigest()==archive['uncompressed_sha256'],
                    'Reused December native identity changed')
                days,summary,encoding,boundaries=analyze(raw,p,item)
                row=dict(month=spec['month'],task=item,status='REUSED_NATIVE_VERIFICATION_DIAGNOSTIC',
                    archive=archive,days=days,summary=summary,qualifier_encoding=encoding,
                    reuse_receipt=p['reused_december_receipt'],new_request_attempts=0,**FLAGS)
            else:
                directory=OUTPUT/spec['month'];directory.mkdir()
                def event(name,**fields):
                    if name=='wire_charge':return
                    value=(json.dumps(dict(at_utc=now(),event=name,**fields),sort_keys=True)+'\n').encode()
                    ledger=directory/'requests.jsonl'
                    require(len(value)<=32768 and (ledger.stat().st_size if ledger.exists() else 0)+len(value)<=65536,
                        'Compact durable ledger ceiling reached')
                    own_guard(len(value)+MAXIMUM_MONTHLY_RECEIPT+FINAL_RECEIPT_RESERVE)
                    with ledger.open('ab') as stream:stream.write(value);stream.flush();os.fsync(stream.fileno())
                b=dict(task=item,allowed_tasks=p['request_tasks'],attempts=0,body=0,header=0,
                    uncertain_body=0,uncertain_header=0,deadline=deadline,event=event)
                row=dict(month=spec['month'],task=item,status='HOLD',**FLAGS)
                try:
                    require(source_bindings()==p['source_bindings'],'Source changed before verification request')
                    raw,_=transport(item,b);packed=gzip.compress(raw,compresslevel=9,mtime=0)
                    require(gzip.decompress(packed)==raw,'Lossless native gzip roundtrip differs')
                    row['native_content_seen']=dict(uncompressed_bytes=len(raw),
                        uncompressed_sha256=hashlib.sha256(raw).hexdigest(),full_archive_retained=False)
                    own_guard(len(packed)+MAXIMUM_MONTHLY_RECEIPT+FINAL_RECEIPT_RESERVE)
                    archive=dict(gzip=pilot.modern.save_raw(directory/'native.response.json.gz',packed),
                        uncompressed_bytes=len(raw),uncompressed_sha256=hashlib.sha256(raw).hexdigest())
                    row['archive']=archive;row['native_content_seen']['full_archive_retained']=True
                    days,summary,encoding,boundaries=analyze(raw,p,item)
                    row.update(status='VERIFICATION_NATIVE_DIAGNOSTIC_CAPTURED',summary=summary,qualifier_encoding=encoding)
                except Exception as exc:row.update(error_type=type(exc).__name__,error=str(exc)[:512])
                accounting=pilot.reconcile(directory/'requests.jsonl',item,b['attempts']>0);row['accounting']=accounting
                for key,value in accounting['costs'].items():total[key]+=value
                row,ref=save_monthly_receipt(directory/'receipt.json',row,own_guard)
                month_refs.append(ref)
                require(row['status']=='VERIFICATION_NATIVE_DIAGNOSTIC_CAPTURED' and accounting['within_limits'],
                    'Monthly verification HOLD; stop without retry or later requests')
            chunks.append(dict(task=item,days=days,boundaries=boundaries,native_sha256=archive['uncompressed_sha256']))
        daily,pairs,boundaries=combine(chunks,p['calendar'])
        for name,rows in [('daily_outcomes.csv',daily),('origin_targets.csv',pairs)]:
            raw=table_bytes(rows);own_guard(len(raw)+FINAL_RECEIPT_RESERVE);report[name]=pilot.modern.save_raw(OUTPUT/name,raw)
        report.update(status='VERIFICATION_NUMERICAL_PREPARATION_COMPLETE' if
            all(row['numerically_complete'] for row in daily) else 'VERIFICATION_CAPTURED_WITH_NUMERICAL_GAPS',calendar_days=len(daily),
            numerically_complete_days=sum(row['numerically_complete'] for row in daily),
            unadopted_quality_candidate_days=sum(row['unadopted_quality_candidate_complete'] for row in daily),
            origin_target_pairs=len(pairs),numerically_eligible_pairs=sum(row['verification_numerically_complete'] for row in pairs),
            shared_midnight_checks=boundaries)
    except Exception as exc:report.update(error_type=type(exc).__name__,error=str(exc)[:512])
    require(total['attempts']<=24 and total['body']<=LIMITS['body_wire_bytes'] and total['header']<=LIMITS['header_bytes'],
        'Finite aggregate verification allowance exceeded')
    report.update(finished_utc=now(),costs=total,monthly_receipts=month_refs,
        reused_december_receipt=p['reused_december_receipt'],captured_or_reused_chunks=len(chunks),
        native_retention_policy='Full native gzip before interpretation; failed captures remain explicitly held',
        quality_flag_retention_policy='Opaque native flags retained losslessly in each successfully stored native archive',
        accounting_interpretation='Qualified online wire reader counts framing and native bytes; durable replay validates request reservations and settlements, not an independent re-sum of omitted wire-charge fragments',
        verification_truth_adopted=False,all_prior_gauge_allowances_preserved=True)
    raw=json_bytes(report);require(len(raw)<=FINAL_RECEIPT_RESERVE,'Bounded final receipt required')
    own_guard(len(raw));pilot.modern.save_raw(OUTPUT/'receipt.json',raw)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--write-plan',type=Path)
    parser.add_argument('--authority',type=Path);args=parser.parse_args()
    require(bool(args.write_plan)!=bool(args.authority),'Choose plan or exact authorized execution')
    if args.write_plan:pilot.save(args.write_plan,make_plan());print(str(args.write_plan))
    else:
        a=read(args.authority);resource_authority=checked(a['resource_authority'])
        with resources.packet_lock():
            result=execute(checked(a['plan']),args.authority,
                guard=lambda incoming:resources.guard(incoming,packet='gauge',authority=resource_authority))
        print(json.dumps({key:result.get(key) for key in ('status','calendar_days','numerically_complete_days',
            'origin_target_pairs','costs','training_use_permitted')}))
