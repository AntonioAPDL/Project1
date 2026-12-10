#!/usr/bin/env python3
"""Offline UTC calendar audit and a separately authorized two-month USGS probe.

No quality policy, publication vintage, full-history input or model fit is
adopted. The existing parser, quadrature and quality-policy comparison are reused.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import csv
import fcntl
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import ssl
import time
from urllib.parse import urlparse

import qualify_usgs_utc_daily as gauge
import audit_usgs_qualifier_policy as quality

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
CONTRACT = Path(__file__).resolve().parents[1]/'config/weather_to_refit_mean_control_contract_20261209.json'
PARENTS = tuple(BASE/('usgs_utc_daily_qualification_20261207_'+r)/'receipt.json' for r in ('r01','r02','r03'))
MONTHS = (('199301_full_month','1993-01-01','1993-02-01'),
          ('202101_full_month','2021-01-01','2021-02-01'))
MIB = 1024**2
LIMITS = dict(attempts=2, body_wire_bytes=2*MIB, response_body_wire_bytes=MIB,
              header_bytes=32768, response_header_bytes=16384,
              retained_bytes=4*MIB, execution_seconds=180, timeout_seconds=30, workers=1)
FLAGS = dict(source_policy_adopted=False, source_adopted=False, fitting_authorized=False, full_1993_history_qualified=False,
             original_publication_vintage_reconstructed=False,
             historical_source_release=False, existing_gauge_inputs_modified=False,
             reference_results_modified=False, article_modified=False, model_fits_started=0)

def require(ok, message):
    if not ok: raise ValueError(message)

def now(): return datetime.now(timezone.utc).isoformat()

def identity(path):
    path=Path(path)
    require(path.is_file() and not path.is_symlink(), 'Bound regular file required')
    h=hashlib.sha256(); count=0
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(65536), b''): h.update(block); count+=len(block)
    return dict(path=str(path.resolve()), bytes=count, sha256=h.hexdigest())

def checked(ref):
    require(identity(ref['path'])==ref,'Bound source or evidence changed')
    return Path(ref['path'])

def read(path): return json.loads(Path(path).read_bytes())

def save(path, value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as h: h.write(raw);h.flush();os.fsync(h.fileno())
    return identity(path)

def source_bindings():
    return [identity(p) for p in (__file__,gauge.__file__,quality.__file__)]

def make_plan(contract=CONTRACT, parents=PARENTS):
    settings=read(contract)['settled_invariants']; origins=settings['registered_input_origins']
    require(origins==sorted(set(origins)) and len(origins)==51,'Exact registered51-origin calendar required')
    start=date.fromisoformat(settings['historical_calendar_start'])
    end=date.fromisoformat(max(origins))+timedelta(days=max(settings['forecast_target_day_offsets']))
    prior=[];urls=set();responses=[]
    for path in parents:
        obj=read(path);require(obj['kind']=='bounded_usgs_subdaily_utc_qualification' and obj['site_id']==gauge.SITE,'Unexpected parent probe')
        ledger=Path(path).parent/'requests.jsonl'
        prior.append(dict(receipt=identity(path),ledger=identity(ledger)))
        for row in obj['windows']:
            if 'response' in row:
                checked(row['response'])
                responses.append(dict(receipt=identity(path),window=row['name'],capture_status=row['status'],
                                      response=row['response'],selected_for_original_five_window_replay=
                                      (Path(path).parent.name.endswith('r02') and row['name'] in {w[0] for w in gauge.WINDOWS[:3]}) or
                                      Path(path).parent.name.endswith('r03')))
        for line in ledger.read_bytes().splitlines():
            row=json.loads(line)
            if row.get('event')=='request':
                require(row.get('method','GET')=='GET','Unexpected ancestral USGS method')
                urls.add(row['url'])
    tasks=[dict(name=name,start_day=a,end_exclusive=b,padding_seconds=3600,
                method='GET',url=gauge.request_url(a,b,padding_seconds=3600)) for name,a,b in MONTHS]
    require(all(row['url'] not in urls for row in tasks),'Earlier exact request cannot be repeated under a new alias')
    return dict(schema_version=1,kind='usgs_utc_coverage_expansion_plan_v1',created_utc=now(),
                producer=identity(__file__),source_bindings=source_bindings(),contract=identity(contract),
                parents=prior,retained_response_inventory=responses,tasks=tasks,limits=LIMITS,calendar_start=start.isoformat(),
                calendar_end_inclusive=end.isoformat(),calendar_days=(end-start).days+1,
                origins=origins,qualification_maximum_gap_seconds=3600,
                candidate_quality_policy=quality.POLICY,
                scope='fixed_calendar_months_chosen_without_forecast_outcomes_not_full_history',**FLAGS)

def retained_windows(parents=PARENTS):
    """Use the original three r02 and corrected/padded two r03 windows once."""
    receipts={Path(p).parent.name[-3:]:read(p) for p in parents}
    result=[]
    for index,(name,start,end) in enumerate(gauge.WINDOWS):
        revision='r02' if index<3 else 'r03'
        row=next(r for r in receipts[revision]['windows'] if r['name']==name)
        checked(row['response'])
        result.append(dict(name=name,start_day=start,end_exclusive=end,response=row['response']))
    return result

def evaluate_windows(windows):
    by_day=defaultdict(list); audits=[]; native_by_stamp=defaultdict(set)
    for item in windows:
        payload=read(checked(item['response']))
        samples,meta=gauge.parse_samples(payload,item['start_day'],item['end_exclusive'],retain_outside_target=True)
        selected=[row for row in samples if row['within_target_utc_window']]
        result=quality.evaluate_window(selected,item['start_day'],item['end_exclusive'],meta['source_qualifier_definitions'])
        for row in selected:
            native_by_stamp[row['timestamp_utc']].add((row['native_value_text'],row['native_unit'],row['qualifiers'],row['sample_valid']))
        for row in result['days']: by_day[row['date']].append(dict(window=item['name'],**row))
        audits.append(dict(**item,source_metadata=meta,**result))
    merged={}
    for day,rows in by_day.items():
        signatures={json.dumps(dict(baseline=r['baseline'],candidate_quality_masked=r['candidate_quality_masked']),sort_keys=True) for r in rows}
        a,b=gauge.midnight(day),gauge.midnight(day)+timedelta(days=1)
        conflicts=[stamp for stamp,values in native_by_stamp.items() if len(values)>1 and a<=gauge.utc_stamp(stamp)<=b]
        conflict=len(signatures)>1 or bool(conflicts)
        row=rows[0]
        merged[day]=dict(date=day,windows=';'.join(r['window'] for r in rows),source_windows=len(rows),
            overlap_conflict=conflict,native_conflicting_timestamps=conflicts,
            baseline_complete=not conflict and row['baseline']['qualification_complete'],
            candidate_quality_complete=not conflict and row['candidate_quality_masked']['qualification_complete'],
            mean_discharge_cms=None if conflict else row['baseline']['mean_discharge_cms'],
            reasons='conflicting_retained_editions_or_coverage' if conflict else row['baseline']['unqualified_reasons'],
            qualifiers=row['baseline']['qualifiers_present'])
    return merged,audits

def calendar_rows(plan, merged):
    start,end=map(date.fromisoformat,(plan['calendar_start'],plan['calendar_end_inclusive']))
    while start<=end:
        key=start.isoformat();row=merged.get(key)
        yield dict(date=key,retained_native_window=row is not None,
            baseline_complete=bool(row and row['baseline_complete']),
            approved_only_candidate_complete=bool(row and row['candidate_quality_complete']),
            mean_discharge_cms=row['mean_discharge_cms'] if row else None,
            reason=row['reasons'] if row else 'not_yet_retrieved',
            qualifiers=row['qualifiers'] if row else '',
            historical_publication_status='UNKNOWN',eligible_for_asof_input_release=False)
        start+=timedelta(days=1)

def audit(plan, output, additional_receipts=()):
    require('_identity' in plan and {k:v for k,v in plan.items() if k!='_identity'}==read(checked(plan['_identity'])),
            'Audit requires this exact bound plan')
    checked(plan['contract'])
    for ref in plan['source_bindings']: checked(ref)
    for item in plan['parents']: checked(item['receipt']);checked(item['ledger'])
    for item in plan['retained_response_inventory']:checked(item['response'])
    windows=retained_windows([p['receipt']['path'] for p in plan['parents']])
    additions=[]
    for path in additional_receipts:
        receipt=read(path)
        require(receipt['kind']=='bounded_usgs_utc_month_probe_v1' and receipt['plan']==plan.get('_identity'), 'Additional receipt must bind this exact plan')
        for row in receipt['windows']:
            if row.get('status')=='native_window_captured': windows.append({k:row[k] for k in ('name','start_day','end_exclusive','response')})
        additions.append(identity(path))
    merged,details=evaluate_windows(windows)
    output=Path(output);require(any(p.endswith('_runtime') for p in output.parts),'Audit outputs require runtime path')
    output.mkdir(exist_ok=False)
    calendar=output/'coverage_calendar.csv'
    counts=Counter()
    with calendar.open('x',newline='') as h:
        writer=None
        for row in calendar_rows(plan,merged):
            if writer is None:writer=csv.DictWriter(h,fieldnames=list(row));writer.writeheader()
            writer.writerow(row);counts['calendar_days']+=1
            for field in ('retained_native_window','baseline_complete','approved_only_candidate_complete'):counts[field]+=int(row[field])
    report=dict(kind='usgs_utc_full_calendar_coverage_audit_v1',finished_utc=now(),plan=plan.get('_identity'),
        source_bindings=source_bindings(),retained_response_inventory=plan['retained_response_inventory'],additional_receipts=additions,calendar=identity(calendar),
        counts=dict(counts),unique_observed_days=len(merged),duplicate_window_days=sum(r['source_windows']>1 for r in merged.values()),
        conflicting_days=[r for r in merged.values() if r['overlap_conflict']],
        windows=details,quality_policy_adopted=False,network_requests=0,**FLAGS)
    save(output/'audit.json',report)
    return report

class WireReader:
    """Bound native status/header and body bytes before HTTP parsing/decoding."""
    def __init__(self, stream, budget, sock=None):self.stream=stream;self.budget=budget;self.sock=sock;self.header=True;self.header_n=0;self.body_n=0
    def _read(self,method,n=-1):
        require(time.monotonic()<self.budget['deadline'],'Finite wall-time reached')
        cap=LIMITS['response_header_bytes'] if self.header else LIMITS['response_body_wire_bytes']
        used=self.header_n if self.header else self.body_n
        require(used<cap,'Per-response wire allowance exhausted')
        n=min(cap-used,n) if n>=0 else cap-used
        if self.sock is not None and hasattr(self.sock,'settimeout'):
            self.sock.settimeout(min(LIMITS['timeout_seconds'],max(.001,self.budget['deadline']-time.monotonic())))
        try:raw=getattr(self.stream,method)(n)
        except BaseException:
            key='uncertain_header' if self.header else 'uncertain_body'
            self.budget[key]+=cap-used
            self.budget['header' if self.header else 'body']+=cap-used
            if self.budget.get('event'):self.budget['event']('wire_charge',part='header' if self.header else 'body',observed_bytes=0,uncertain_bytes=cap-used)
            raise
        if self.header:self.header_n+=len(raw);self.budget['header']+=len(raw)
        else:self.body_n+=len(raw);self.budget['body']+=len(raw)
        if raw and self.budget.get('event'):self.budget['event']('wire_charge',part='header' if self.header else 'body',observed_bytes=len(raw),uncertain_bytes=0)
        return raw
    def readline(self,n=-1):return self._read('readline',n)
    def read(self,n=-1):
        # HTTPResponse._safe_read expects an exact-sized result or actual EOF;
        # a raw socket can return a short TCP fragment before EOF.
        cap=LIMITS['response_header_bytes'] if self.header else LIMITS['response_body_wire_bytes']
        used=self.header_n if self.header else self.body_n
        require(used<cap,'Per-response wire allowance exhausted')
        target=min(n,cap-used) if n>=0 else cap-used
        result=bytearray()
        while len(result)<target:
            raw=self._read('read',target-len(result))
            if not raw:break
            result.extend(raw)
        return bytes(result)
    def readinto(self,target):
        raw=self.read(len(target));target[:len(raw)]=raw;return len(raw)
    def __getattr__(self,key):return getattr(self.stream,key)

def request_once(task,budget,connection_factory=None):
    require(time.monotonic()<budget['deadline'],'Finite request wall-time reached')
    require(task in budget['tasks'],'Request outside exact frozen plan')
    parsed=urlparse(task['url']);require(parsed.scheme=='https' and parsed.netloc=='nwis.waterservices.usgs.gov' and parsed.path=='/nwis/iv/' and not parsed.fragment,'Only canonical USGS IV host/path allowed')
    require(task['url'] not in budget['attempt_urls'],'No automatic or aliased retry')
    require(budget['attempts']<LIMITS['attempts'] and budget['body']+MIB<=LIMITS['body_wire_bytes'] and budget['header']+16384<=LIMITS['header_bytes'],'Finite cumulative allowance exhausted')
    budget['attempts']+=1;budget['attempt_urls'].add(task['url'])
    budget['event']('request',method='GET',url=task['url'],body_wire_reservation=MIB,header_reservation=16384)
    connection=response=reader=None;clean=False;header_complete=False
    started_body,started_header=budget['body'],budget['header']
    try:
        def response_class(sock,**kwargs):
            class UnbufferedSocket:
                def makefile(self,mode):return sock.makefile(mode,buffering=0)
            obj=http.client.HTTPResponse(UnbufferedSocket(),**kwargs);original=obj.begin
            def begin():
                nonlocal reader,header_complete
                reader=WireReader(obj.fp,budget,sock);obj.fp=reader
                try:
                    result=original();header_complete=True;return result
                finally:reader.header=False
            obj.begin=begin;return obj
        connection=(connection_factory or http.client.HTTPSConnection)(parsed.hostname,timeout=LIMITS['timeout_seconds'],context=ssl.create_default_context())
        connection.response_class=response_class
        connection.request('GET',parsed.path+'?'+parsed.query,headers={'Accept-Encoding':'identity','Accept':'application/json','Connection':'close','User-Agent':'Project1-USGS-finite-month-qualification/1.0'})
        response=connection.getresponse();headers=dict(response.headers)
        budget['event']('response_headers',url=task['url'],status=response.status,headers=headers)
        require(response.status==200 and not response.headers.get('Location') and not response.headers.get('Retry-After'),'Unsuccessful/redirect/rate-limit response; no retry')
        require(response.headers.get('Content-Encoding') in (None,'','identity'),'Compressed response refused')
        require(all(len(response.headers.get_all(k,[]))<=1 for k in ('Content-Length','Transfer-Encoding','Content-Encoding','Location','Retry-After')),'Ambiguous framing header')
        require(response.headers.get('Transfer-Encoding') in (None,'chunked'),'Unsupported transfer encoding')
        require(not(response.headers.get('Transfer-Encoding') and response.headers.get('Content-Length')),'Ambiguous mixed framing')
        body=bytearray()
        while True:
            require(time.monotonic()<budget['deadline'],'Finite body wall-time reached')
            raw=response.read(16384)
            if not raw:break
            body.extend(raw)
        if response.headers.get('Content-Length') is not None:
            require(int(response.headers['Content-Length'])==len(body),'Content-Length differs')
        require(bool(body),'Empty source body')
        clean=True
        return bytes(body),headers
    finally:
        if not clean:
            uncertain=max(0,MIB-(budget['body']-started_body))
            budget['body']+=uncertain;budget['uncertain_body']+=uncertain
            if uncertain:budget['event']('wire_charge',part='body',observed_bytes=0,uncertain_bytes=uncertain,reason='nonclean_response_reserved_body_remainder')
        if not header_complete:
            uncertain=max(0,16384-(budget['header']-started_header))
            budget['header']+=uncertain;budget['uncertain_header']+=uncertain
            if uncertain:budget['event']('wire_charge',part='header',observed_bytes=0,uncertain_bytes=uncertain,reason='unestablished_response_headers_reserved_remainder')
        budget['event']('request_settled',url=task['url'],body_wire_bytes=reader.body_n if reader else 0,
            cumulative_body_wire_bytes=budget['body'],cumulative_header_bytes=budget['header'],
            uncertain_body_bytes=budget['uncertain_body'],uncertain_header_bytes=budget['uncertain_header'])
        if response:response.close()
        if connection:connection.close()

def execute(plan_path, authorization_path, output, resource_guard, transport=request_once):
    plan=read(plan_path);auth=read(authorization_path)
    require(auth.get('kind')=='usgs_utc_month_probe_authorization_v1' and auth.get('root_review_approved') is True,'Exact root authorization required')
    require(auth.get('plan')==identity(plan_path) and auth.get('limits')==LIMITS and auth.get('output')==str(Path(output).resolve()),'Authorization binding differs')
    require(auth.get('source_bindings')==source_bindings(),'Authorization sources differ')
    require(plan['limits']==LIMITS and plan['tasks']==make_plan(plan['contract']['path'],[p['receipt']['path'] for p in plan['parents']])['tasks'],'Request plan differs')
    for ref in plan['source_bindings']:checked(ref)
    checked(plan['contract'])
    for row in plan['parents']:checked(row['receipt']);checked(row['ledger'])
    require(datetime.now(timezone.utc)<gauge.utc_stamp(auth['expires_utc']),'Authorization expired')
    output=Path(output).absolute()
    require(output.resolve()==output and any(p.endswith('_runtime') for p in output.parts),'Runtime output must have no symlink or path traversal')
    require(auth.get('campaign_root')==str(output.parent),'Exact campaign root required for shared single-use lock')
    output.mkdir(exist_ok=False)
    lock=(output.parent/'usgs_month_campaign.lock').open('a+b')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    used_marker=output.parent/'usgs_month_authorization_used.json'
    save(used_marker,dict(authorization=identity(authorization_path),plan=identity(plan_path),started_utc=now()))
    authorization_remaining=(gauge.utc_stamp(auth['expires_utc'])-datetime.now(timezone.utc)).total_seconds()
    budget=dict(tasks=plan['tasks'],attempt_urls=set(),attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0,
                deadline=time.monotonic()+min(LIMITS['execution_seconds'],max(0,authorization_remaining)))
    def event(event,**fields):
        with (output/'requests.jsonl').open('ab') as h:
            h.write((json.dumps(dict(at_utc=now(),event=event,**fields),sort_keys=True)+'\n').encode());h.flush();os.fsync(h.fileno())
    budget['event']=event
    receipt=dict(kind='bounded_usgs_utc_month_probe_v1',started_utc=now(),plan=identity(plan_path),authorization=identity(authorization_path),source_bindings=source_bindings(),limits=LIMITS,windows=[],**FLAGS)
    try:
        for task in plan['tasks']:
            row=dict(task)
            try:
                resource_guard(incoming=2*MIB)
                body,headers=transport(task,budget)
                raw=output/(task['name']+'.response.json')
                with raw.open('xb') as h:h.write(body);h.flush();os.fsync(h.fileno())
                row.update(response=identity(raw),headers=headers)
                samples,meta=gauge.parse_samples(json.loads(body),task['start_day'],task['end_exclusive'],retain_outside_target=True)
                selected=[r for r in samples if r['within_target_utc_window']]
                result=quality.evaluate_window(selected,task['start_day'],task['end_exclusive'],meta['source_qualifier_definitions'])
                row.update(status='native_window_captured',source_metadata=meta,attempted_days=len(result['days']),baseline_complete_days=result['baseline_accepted_days'],approved_only_candidate_complete_days=result['candidate_accepted_days'])
            except Exception as error:
                row.update(status='HOLD',error_type=type(error).__name__,error=str(error))
                receipt['windows'].append(row);break
            receipt['windows'].append(row)
        receipt.update(finished_utc=now(),request_attempts=budget['attempts'],response_body_wire_bytes=budget['body'],response_header_bytes=budget['header'],uncertain_body_bytes=budget['uncertain_body'],uncertain_header_bytes=budget['uncertain_header'],status='captured' if len(receipt['windows'])==2 and all(r['status']=='native_window_captured' for r in receipt['windows']) else 'HOLD')
        try:resource_guard(incoming=16384)
        except Exception as error:
            receipt.update(status='HOLD',resource_error=dict(error_type=type(error).__name__,error=str(error)))
        save(output/'receipt.json',receipt)
        return receipt
    finally:
        fcntl.flock(lock,fcntl.LOCK_UN);lock.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='mode',required=True)
    p=sub.add_parser('plan');p.add_argument('--output',required=True,type=Path)
    a=sub.add_parser('audit');a.add_argument('--plan',required=True,type=Path);a.add_argument('--additional-receipt',type=Path,action='append',default=[]);a.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    if args.mode=='plan':result=make_plan();save(args.output,result);print(json.dumps(identity(args.output),sort_keys=True))
    else:
        result=read(args.plan);result['_identity']=identity(args.plan)
        report=audit(result,args.output,args.additional_receipt);print(json.dumps(report['counts'],sort_keys=True))
    return 0

if __name__=='__main__':raise SystemExit(main())
