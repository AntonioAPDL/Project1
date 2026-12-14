"""Independent replay/export of one candidate batch; no transport or adoption."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import zlib

import audit_nldas_monthly_campaign as monthly
import audit_nldas_coalesced_attempt as attempts
import prepare_verification_gauge as gauge

KEYS=('attempts','body','header','uncertain_body','uncertain_header')


def need(ok):
    if not ok:raise ValueError('INDEPENDENT_PROVISIONAL_HISTORY_REFUSED')


def checked(ref, cap=5*1024**2):
    p=Path(ref['path']);need(p.stat().st_size==ref['bytes']<=cap and p.resolve()==p)
    raw=p.read_bytes();need(hashlib.sha256(raw).hexdigest()==ref['sha256']);return raw


def unpack(ref,cap):
    packed=checked(ref);d=zlib.decompressobj(31);raw=d.decompress(packed,cap+1)
    need(len(raw)<=cap and d.eof and not d.unconsumed_tail and not d.unused_data)
    return raw


def physical_gauge(raw, task):
    """Independent native Decimal trapezoids, actual endpoints and <=1 h gaps."""
    obj=json.loads(raw)
    need(obj['type']=='FeatureCollection' and not any(x.get('rel')=='next' for x in obj.get('links',[])))
    points={}
    for f in obj['features']:
        p=f['properties'];stamp=datetime.fromisoformat(p['time'].replace('Z','+00:00'))
        need(stamp.utcoffset()==timedelta(0) and stamp not in points and
             p['time_series_id']=='81fdf73e98614040959b5c3b2dcc7423' and
             p['monitoring_location_id']=='USGS-11160500' and p['parameter_code']=='00060'
             and p['statistic_id']=='00011')
        unit=p['unit_of_measure'];need(unit in ('ft3/s','ft^3/s','cfs','m3/s','m^3/s','cubic feet per second','cubic meters per second'))
        factor=Decimal('1') if unit in ('m3/s','m^3/s','cubic meters per second') else Decimal('0.0283168466')
        try:v=Decimal(p['value']);valid=v.is_finite() and v>=0
        except Exception:v=None;valid=False
        points[stamp]=(v*factor if valid else None,p)
    first=datetime.fromisoformat(task['start_day']).replace(tzinfo=timezone.utc)
    end=datetime.fromisoformat(task['end_exclusive']).replace(tzinfo=timezone.utc)
    need(all(first<=t<=end for t in points))
    ordered=sorted(points);out=[];day=first
    while day<end:
        closing=day+timedelta(days=1);stamps=[t for t in ordered if day<=t<=closing]
        complete=bool(stamps and stamps[0]==day and stamps[-1]==closing and
            all(points[t][0] is not None for t in stamps) and all(
                (b-a).total_seconds()<=3600 for a,b in zip(stamps,stamps[1:])))
        mean=None
        if complete:
            mean=sum((Decimal(int((b-a).total_seconds()))*(points[a][0]+points[b][0])/2
                for a,b in zip(stamps,stamps[1:])),Decimal(0))/86400
        out.append(dict(date=day.date().isoformat(),mean_discharge_cms=None if mean is None else str(mean),
            log1p_discharge=None if mean is None else math.log1p(float(mean)),numerically_complete=complete))
        day=closing
    return out


def verify(root, component, selection, preparation):
    root=Path(root);need(root.resolve()==root)
    req=json.loads((root/'worker.request.json').read_bytes());spec=req['spec']
    need(spec['component']==component and spec['selection']==selection and
         spec['mode']=='provider' and 'collection_policy' in spec)
    supervisor=json.loads((root/'supervisor.result.json').read_bytes())
    need(supervisor['provisional_collection'] is True and
         all(supervisor[k] is False for k in ('source_adopted','training_use_permitted','fitting_authorized',
                                              'historical_availability_established','article_changed')))
    cost={k:0 for k in KEYS};days=[];complete=False;issues=[];native=[];boundaries={}
    child_path=root/'child.result.json';child=json.loads(child_path.read_bytes()) if child_path.exists() else None
    if component=='nldas':
        if child is not None and child['result']['session']['campaign_receipt'] is not None:
            r=child['result'];receipt=r['session']['campaign_receipt']
            replay=monthly.verify_receipt(receipt,root/'batch/session',selected_months=tuple(selection))
            cost=replay['costs']
            complete=r['status']=='TECHNICAL_BATCH_COMPLETE' and supervisor['cleanup_proven']
        else:
            # Without a complete child closeout, absence of a published intent
            # is not proof of no attempt. Retain full selected-scope exposure.
            for i in selection:
                for j,role in enumerate(monthly.ROLES):
                    p=root/'batch/session'/('month='+monthly.inventory.monthly_chunks()[i][0])/role/'attempt.jsonl'
                    a=attempts.reconcile(p.read_bytes() if p.exists() else None,
                        monthly.expected_request(3*i+j),request_started=None)
                    for k in KEYS:cost[k]+=a['costs'][k]
        if complete:
            for i in selection:
                row=monthly.inventory.monthly_chunks()[i];start=datetime.fromisoformat(row[1]).date();end=datetime.fromisoformat(row[2]).date()
                variables={}
                for role in ('precipitation','soil'):
                    p=root/'batch/session'/('month='+row[0])/role/'native.response.gz'
                    ref=dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                    raw=unpack(ref,65536)
                    meta,values,daily,blanks=monthly.native_reader.read_native(raw,role,start,end)
                    variables[role]=daily;native.append(ref)
                for k in range(row[3]):
                    date=(start+timedelta(days=k)).isoformat()
                    p=variables['precipitation'][k];s=variables['soil'][k]
                    # The independent monthly reader returns explicit date/value
                    # rows; preserve its declared physical values in the export.
                    need(p['date']==s['date']==date)
                    days.append(dict(date=date,ppt_mm=p['physical_value'],soil_m3_m3=s['physical_value'],
                        log1p_ppt_mm=math.log1p(float(p['physical_value'])),
                        log1p_soil_m3_m3=math.log1p(float(s['physical_value']))))
    else:
        if child is None:
            for i in selection:
                t=preparation['gauge']['requests'][i];p=root/'batch'/('window=%04d'%i)/'requests.jsonl'
                a=gauge.pilot.reconcile(p,t,True)
                for k in KEYS:cost[k]+=a['costs'][k]
        else:
            r=child['result'];complete=r['complete'] and supervisor['cleanup_proven']
            for i,row in zip(selection,r['results']):
                task=preparation['gauge']['requests'][i];folder=root/'batch'/('window=%04d'%i)
                if row.get('request_not_started') is True:
                    issues.append('REQUEST_NOT_STARTED');continue
                a=gauge.pilot.reconcile(folder/'requests.jsonl',task,True)
                for k in KEYS:cost[k]+=a['costs'][k]
                if row['status']!='GAUGE_HISTORY_CANDIDATE_CAPTURED':
                    issues.append('GAUGE_CAPTURE_HELD');continue
                archive=row['archive'];raw=unpack(archive['gzip'],task['max_body_bytes'])
                need(len(raw)==archive['uncompressed_bytes'] and hashlib.sha256(raw).hexdigest()==archive['uncompressed_sha256'])
                independently=physical_gauge(raw,task)
                saved=list(csv.DictReader(io.StringIO(checked(row['daily']).decode())))
                need(len(saved)==len(independently))
                for a,b in zip(saved,independently):
                    need(a['date']==b['date'] and (a['numerically_complete']=='True')==b['numerically_complete'])
                    need((not a['mean_discharge_cms'])==(b['mean_discharge_cms'] is None))
                    if b['mean_discharge_cms'] is not None:
                        need(math.isclose(float(a['mean_discharge_cms']),float(b['mean_discharge_cms']),rel_tol=5e-14,abs_tol=1e-12))
                    b.update(approved_no_other_flag_candidate_complete=a['approved_no_other_flag_candidate_complete']=='True')
                days.extend(independently);native.append(archive['gzip']);boundaries.update(row['boundaries'])
    return dict(kind='provisional_history_batch_independent_readback_v1',component=component,selection=selection,
        status='CANDIDATE_BATCH_REPLAYED' if complete and not issues else 'HOLD',costs=cost,daily=days,
        native_references=native,boundaries=boundaries,issues=issues,source_adopted=False,
        training_use_permitted=False,fitting_authorized=False,historical_availability_established=False)
