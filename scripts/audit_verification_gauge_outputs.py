#!/usr/bin/env python3
"""Independent offline Decimal/calendar replay of verification-only gauge outcomes."""
import argparse
from collections import Counter
import csv
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal,InvalidOperation
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path

import physical_input_resources as resources
import weather_input_release_handoff as handoff

ROOT=resources.ROOT
PACKET=ROOT/'gauge/verification_r01'
MAX_BODY=4*1024**2
FACTOR=Decimal('0.0283168466')


def require(ok,reason):
    if not ok:raise ValueError(reason)


def file_bytes(ref,maximum=MAX_BODY):
    path=Path(ref['path'])
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=maximum,'Bound regular evidence required')
    raw=path.read_bytes()
    require(dict(path=str(path.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())==ref,
        'Verification evidence hash differs')
    return raw


def document(ref):return json.loads(file_bytes(ref))


def stamp(text):
    require(isinstance(text,str) and 'T' in text,'Native full timestamp required')
    value=datetime.fromisoformat(text.replace('Z','+00:00'))
    require(value.tzinfo is not None and value.utcoffset()==timedelta(0),'Native UTC observation required')
    return value.astimezone(timezone.utc)


def midnight(day):return datetime.combine(date.fromisoformat(day),datetime.min.time(),tzinfo=timezone.utc)


def literal_days(raw,start_day,end_day):
    """Literal Decimal trapezoids, without calling the production integration."""
    payload=json.loads(raw);features=payload['features']
    require(payload['type']=='FeatureCollection' and 0<len(features)<=10000 and
        not any(link.get('rel')=='next' for link in payload.get('links',[])) and
        payload.get('numberReturned',len(features))==len(features) and
        payload.get('numberMatched',len(features)) in (None,len(features)),'Complete bounded native page required')
    samples={};start,end=midnight(start_day),midnight(end_day)
    for feature in features:
        p=feature['properties'];when=stamp(p['time'])
        require(start<=when<=end and when not in samples,'Out-of-window or duplicate native timestamp')
        require(p['time_series_id']=='81fdf73e98614040959b5c3b2dcc7423' and
            p['monitoring_location_id']=='USGS-11160500' and p['parameter_code']=='00060' and
            p['statistic_id']=='00011' and p['unit_of_measure'] in ('ft3/s','ft^3/s','cfs','cubic feet per second'),
            'Native discharge identity or unit differs')
        require(p['approval_status'] in ('Approved','Provisional',None),'Unreviewed native approval')
        q=p.get('qualifier');require(q is None or isinstance(q,str) or
            type(q) is list and all(type(value) is str for value in q),'Unreviewed native qualifier type')
        value=p['value'];require(value is None or isinstance(value,str),'Preserve native string discharge precision')
        try:number=Decimal(value);valid=number.is_finite() and number>=0 and math.isfinite(float(number))
        except (TypeError,InvalidOperation):number=None;valid=False
        flagged=q is not None and (type(q) is list or bool(q))
        samples[when]=dict(number=number,valid=valid,quality=p['approval_status']=='Approved' and not flagged,
            fingerprint={key:p.get(key) for key in ('time_series_id','monitoring_location_id','parameter_code',
                'statistic_id','value','unit_of_measure','approval_status','qualifier','last_modified')})
    rows=[];day=start
    while day<end:
        following=day+timedelta(days=1);points=sorted(t for t in samples if day<=t<=following)
        eligible=bool(points and points[0]==day and points[-1]==following and
            all(samples[t]['valid'] for t in points) and
            all(0<(b-a).total_seconds()<=3600 for a,b in zip(points,points[1:])))
        mean=None
        if eligible:
            mean=sum((Decimal(str((b-a).total_seconds()))*(samples[a]['number']+samples[b]['number'])/2
                for a,b in zip(points,points[1:])),Decimal(0))*FACTOR/Decimal(86400)
        rows.append(dict(date=day.date().isoformat(),mean=mean,numerically_complete=eligible,
            quality=eligible and all(samples[t]['quality'] for t in points)))
        day=following
    boundaries={t.isoformat():samples[t]['fingerprint'] for t in (start,end) if t in samples}
    return rows,boundaries


def ledger_check(path,item,decoded_bytes):
    require(path.is_file() and path.stat().st_size<=65536,'Compact complete ledger required')
    raw=path.read_bytes();require(raw.endswith(b'\n'),'Torn ledger')
    rows=[json.loads(line) for line in raw.splitlines()]
    require([row['event'] for row in rows]==['request','response_headers','request_settled'],
        'Exactly one complete durable request required')
    request,headers,settlement=rows
    require(all(row['url']==item['url'] for row in rows) and request['method']=='GET' and
        request['body_reservation']==MAX_BODY and request['header_reservation']==16*1024 and
        headers['status']==200 and settlement['attempts']==1 and settlement['clean'] is True,
        'Exact successful verification request required')
    body,head,ub,uh=[settlement[k] for k in ('cumulative_body_wire_bytes','cumulative_header_bytes',
        'uncertain_body_bytes','uncertain_header_bytes')]
    require(all(type(n) is int for n in (body,head,ub,uh)) and decoded_bytes<=body<=MAX_BODY and
        0<head<=16*1024 and ub==uh==0,'Native-size lower bound or durable settlement charge differs')
    return dict(attempts=1,body=body,header=head,uncertain_body=0,uncertain_header=0)


def aggregate_check(receipt,numerical,quality,eligible_pairs,boundary_checks):
    expected_status=('VERIFICATION_NUMERICAL_PREPARATION_COMPLETE' if numerical==729
                     else 'VERIFICATION_CAPTURED_WITH_NUMERICAL_GAPS')
    require(receipt['calendar_days']==729 and receipt['origin_target_pairs']==1428 and
        receipt['numerically_complete_days']==numerical and
        receipt['unadopted_quality_candidate_days']==quality and
        receipt['numerically_eligible_pairs']==eligible_pairs and
        receipt['captured_or_reused_chunks']==25 and receipt['status']==expected_status and
        receipt['shared_midnight_checks']==boundary_checks,
        'Producer aggregate counters, boundary checks or completion status differ from independent replay')


def verify():
    receipt_ref=resources.identity(PACKET/'receipt.json');receipt=document(receipt_ref)
    require(receipt['status'] in ('VERIFICATION_NUMERICAL_PREPARATION_COMPLETE','VERIFICATION_CAPTURED_WITH_NUMERICAL_GAPS') and
        receipt['verification_only'] is True and receipt['training_use_permitted'] is False and
        receipt['source_adopted'] is False and receipt['model_fits_started']==0,'Closed verification-only packet required')
    plan=document(receipt['plan']);roles=handoff.roles()
    expected=[(origin,roles[origin],k,(date.fromisoformat(origin)+timedelta(days=k)).isoformat())
        for origin in roles for k in range(1,29)]
    dates=sorted({row[3] for row in expected})
    require(len(expected)==1428 and len(dates)==729 and plan['calendar']['dates']==dates and
        plan['calendar']['origin_roles']==roles,'Registered verification calendar differs')
    monthly={document(ref)['month']:(ref,document(ref)) for ref in receipt['monthly_receipts']}
    require(len(monthly)==24 and '202212' not in monthly,'Exactly24 new monthly captures required')
    reuse=document(receipt['reused_december_receipt']);all_days={};boundaries=[];boundary_checks=[]
    totals={key:0 for key in ('attempts','body','header','uncertain_body','uncertain_header')};native_refs=[]
    for chunk in plan['calendar']['chunks']:
        month=chunk['month'];old=month=='202212'
        record=reuse if old else monthly[month][1];archive=record['native_archive'] if old else record['archive']
        packed=file_bytes(archive['gzip']);stream=io.BytesIO(packed)
        with gzip.GzipFile(fileobj=stream) as native:raw=native.read(MAX_BODY+1)
        require(len(raw)==archive['uncompressed_bytes']<=MAX_BODY and
            hashlib.sha256(raw).hexdigest()==archive['uncompressed_sha256'],'Native compressed or raw identity differs')
        values,ends=literal_days(raw,chunk['start_day'],chunk['end_exclusive']);native_refs.append(archive['gzip'])
        if not old:
            require(record['status']=='VERIFICATION_NATIVE_DIAGNOSTIC_CAPTURED','Monthly native diagnostic held')
            costs=ledger_check(Path(monthly[month][0]['path']).parent/'requests.jsonl',record['task'],len(raw))
            require(costs==record['accounting']['costs'],'Independent ledger replay differs from monthly receipt')
            for key,value in costs.items():totals[key]+=value
        if boundaries:
            key=midnight(chunk['start_day']).isoformat();before=boundaries[-1].get(key);after=ends.get(key)
            require(before is None or after is None or before==after,'Shared-midnight native edition conflict')
            boundary_checks.append(dict(timestamp_utc=key,status='MATCH' if before is not None and after is not None
                                        else 'MISSING_ENDPOINT'))
        boundaries.append(ends)
        for value in values:
            require(value['date'] not in all_days,'Duplicate daily outcome')
            value.update(source_month=month,native_sha256=archive['uncompressed_sha256']);all_days[value['date']]=value
    require(sorted(all_days)==dates and totals==receipt['costs'],'Complete calendar or aggregate charges differ')
    rows=list(csv.DictReader(io.StringIO(file_bytes(receipt['daily_outcomes.csv']).decode())))
    require([row['date'] for row in rows]==dates,'Daily output union differs');checked_means=0
    for row in rows:
        actual=all_days[row['date']]
        require(row['numerically_complete']==str(actual['numerically_complete']) and
            row['unadopted_quality_candidate_complete']==str(actual['quality']) and
            row['training_use_permitted']=='False' and row['use_role']=='verification_only' and
            row['source_month']==actual['source_month'] and row['native_content_sha256']==actual['native_sha256'],
            'Daily numerical/quality/role mask differs')
        if actual['mean'] is None:require(row['discharge_cms']=='','Masked daily mean must stay absent')
        else:
            require(math.isclose(float(row['discharge_cms']),float(actual['mean']),rel_tol=5e-14,abs_tol=1e-12),
                'Independent Decimal daily integral differs');checked_means+=1
    pairs=list(csv.DictReader(io.StringIO(file_bytes(receipt['origin_targets.csv']).decode())))
    require([(r['origin'],r['study_role'],int(r['forecast_day']),r['target_date']) for r in pairs]==expected,
        'Exact1428 registered origin-target rows differ')
    require(all(r['training_use_permitted']=='False' and r['verification_numerically_complete']==
        str(all_days[r['target_date']]['numerically_complete']) and r['unadopted_quality_candidate_complete']==
        str(all_days[r['target_date']]['quality']) for r in pairs),'Origin-target outcome masks differ')
    quality=sum(row['quality'] for row in all_days.values())
    eligible=sum(all_days[row[3]]['numerically_complete'] for row in expected)
    aggregate_check(receipt,checked_means,quality,eligible,boundary_checks)
    return dict(kind='independent_verification_gauge_decimal_replay_v1',status='PASS',
        source=resources.identity(__file__),parent_receipt=receipt_ref,plan=receipt['plan'],native_archives=native_refs,
        unique_days=729,origin_target_pairs=1428,native_months=25,new_native_months=24,reused_months=1,
        independent_decimal_means_checked=checked_means,unadopted_quality_days=quality,
        numerically_eligible_origin_target_pairs=eligible,
        shared_month_boundaries_checked=len(boundary_checks),aggregate_charged_costs=totals,
        accounting_scope='Independent durable reservation/settlement replay and raw-size lower bounds; no re-sum of omitted wire fragments',
        network_requests=0,model_fits_started=0,training_use_permitted=False,source_adopted=False,
        verification_truth_adopted=False,quality_policy_adopted=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();report=verify()
    require(args.output.is_absolute() and args.output.parent==ROOT/'control' and not args.output.exists(),
        'Fresh controlled replay output required')
    report['resource_authorization']=resources.identity(ROOT/'resource.authorization.r02.json')
    raw=(json.dumps(report,indent=2,sort_keys=True)+'\n').encode();require(len(raw)<=64*1024,'Compact replay report required')
    resources.guard(len(raw),packet='control',authority=ROOT/'resource.authorization.r02.json')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('xb') as output:output.write(raw);output.flush();os.fsync(output.fileno())
    print(json.dumps(dict(status=report['status'],unique_days=729,origin_target_pairs=1428,network_requests=0)))
