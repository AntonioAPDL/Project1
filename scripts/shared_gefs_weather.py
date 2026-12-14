#!/usr/bin/env python3
"""Shared, source-referenced GEFS daily catalog. No network, source adoption or fits."""
from __future__ import annotations
import argparse
import csv
from datetime import date,timedelta
from fractions import Fraction
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
SCOPE=BASE/'gefs_expanded_preparation_20261212_r01/scope/scope.json'
FINAL=BASE/'gefs_exact_residual_20261213_r02/final.json'
MIB=1024**2
FLAGS=dict(source_adopted=False,input_release_promoted=False,historical_publication_proven=False,
           fitting_authorized=False,model_fits_started=0,network_requests=0,article_changed=False)
COLS=('record_id','weather_issue_date','target_date','day_start_lead_hours','ppt_mm','soil_m3_m3',
      'log1p_ppt_mm','log1p_soil_m3_m3','ppt_numerical_bound_mm','soil_numerical_bound_m3_m3',
      'source_fields_sha256')


def need(ok,message):
    if not ok:raise ValueError(message)


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
def digest(value):return hashlib.sha256(canonical(value)).hexdigest()


def strict(raw):
    def pairs(items):
        out={}
        for k,v in items:need(k not in out,'Duplicate JSON key');out[k]=v
        return out
    def finite(value):
        x=float(value);need(math.isfinite(x),'Nonfinite JSON');return x
    return json.loads(raw,object_pairs_hook=pairs,parse_float=finite,
        parse_constant=lambda _:need(False,'Nonfinite JSON'))


class Evidence:
    def __init__(self):self.refs={};self.bytes=0
    def raw(self,path,ref=None):
        p=Path(path);s=p.lstat()
        need(p.is_absolute() and p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1
             and s.st_size<=32*MIB,'Unsafe or oversized catalog input')
        need(self.bytes+s.st_size<=512*MIB,'Catalog input-read bound exceeded')
        b=p.read_bytes();self.bytes+=len(b);z=p.stat()
        stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
        need(stamp(s)==stamp(z) and len(b)==s.st_size,'Input changed during read')
        actual=dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
        need(ref is None or actual==ref,'Catalog input identity changed')
        need(str(p) not in self.refs or self.refs[str(p)]==actual,'Conflicting input identity')
        self.refs[str(p)]=actual;return b,actual
    def document(self,path,ref=None):
        raw,identity=self.raw(path,ref);return strict(raw),identity
    def checked(self,ref):return self.document(ref['path'],ref)[0]


def days(first,end):
    a,b=date.fromisoformat(first),date.fromisoformat(end)
    need(a<b,'Invalid daily interval')
    return [(a+timedelta(days=k)).isoformat() for k in range((b-a).days)]


def field_id(url,rng,variable):
    return hashlib.sha256(json.dumps([url,rng['start'],rng['end'],variable],separators=(',',':')).encode()).hexdigest()


def row(issue,target,ppt,soil,ppt_bound,soil_bound,fields):
    start=(date.fromisoformat(target)-date.fromisoformat(issue)).days*24
    need(start>=48 and start%24==0,'Invalid issue/target relationship')
    need(len(fields)==len({x['field_id'] for x in fields})==16,'Exactly16 unique source fields required')
    for value in (ppt,soil,ppt_bound,soil_bound):
        need(type(value) in (int,float) and math.isfinite(value) and value>=0,'Invalid weather value or bound')
    need(soil<=1,'Soil water outside physical range')
    ordered=sorted(fields,key=lambda x:x['field_id'])
    core=dict(record_id=digest([issue,target]),weather_issue_date=issue,target_date=target,
        day_start_lead_hours=start,ppt_mm=ppt,soil_m3_m3=soil,log1p_ppt_mm=math.log1p(ppt),
        log1p_soil_m3_m3=math.log1p(soil),ppt_numerical_bound_mm=ppt_bound,
        soil_numerical_bound_m3_m3=soil_bound,source_fields_sha256=digest(ordered))
    return dict(core=core,source_fields=ordered,lineage=[])


def history_rows(values,asset):
    result=[]
    for i,v in enumerate(values):
        need(v['source_adopted'] is False and v['input_release_promoted'] is False,
             'Historical technical data cannot promote a source')
        need(v['weather_issue_date']==(date.fromisoformat(v['target_date'])-timedelta(days=2)).isoformat()
             and v['native_endpoints_hours']==[54,60,66,72],'Historical daily calendar differs')
        need(v['cell']['lat']==37 and v['cell']['lon']==238,'Historical fixed cell differs')
        x=row(v['weather_issue_date'],v['target_date'],v['ppt_mm'],v['soil_m3_m3'],
            v['encoding_absolute_bounds']['APCP'],v['encoding_absolute_bounds']['SOILW'],v['source_fields'])
        need(x['core']['log1p_ppt_mm']==v['log1p_ppt_mm'] and
             x['core']['log1p_soil_m3_m3']==v['log1p_soil_m3_m3'],'Saved history transform differs')
        x['lineage']=[dict(role='history',asset=asset,row=i)];result.append(x)
    return result


def forecast_rows(origin,records,values,asset):
    need(len(records)==224 and len(values)==28,'Complete forecast origin required')
    issue=(date.fromisoformat(origin)-timedelta(days=1)).isoformat();lookup={}
    for rec in records:
        t=rec['task'];need(t['origin']==origin and t['issue']==issue,'Forecast issue/origin differs')
        for f in rec['fields']:
            d=f['decoded'];key=(t['role'],t['lead'],f['variable'])
            need(key not in lookup and d['issue_date']==issue and d['lead_hours']==t['lead'],
                 'Duplicate or shifted native forecast field')
            need(d['cell']['lat']==37 and d['cell']['lon']==238,'Forecast fixed cell differs')
            ref=f['evidence']['payload']
            need(d['message_sha256']==ref['sha256'] and d['message_bytes']==ref['bytes'],
                 'Saved decoded/native identity differs')
            lookup[key]=(d,dict(field_id=field_id(t['url'],f['range'],f['variable']),
                bytes=ref['bytes'],sha256=ref['sha256']))
    need(len(lookup)==448,'448 native forecast fields required')
    result=[]
    for k,v in enumerate(values):
        target=(date.fromisoformat(origin)+timedelta(days=k+1)).isoformat()
        need(v['date']==target,'Forecast target shifted')
        totals={};fields=[];support=[]
        for variable,divisor in [('APCP',1),('SOILW',4)]:
            total=Fraction()
            for offset in (6,12,18,24):
                lead=48+24*k+offset
                m,mref=lookup[('provider_mean',lead,variable)];c,cref=lookup[('control',lead,variable)]
                need(m['nominal_perturbed_count']==30,'Mean must describe30 perturbations')
                total+=(30*Fraction(m['value'])+Fraction(c['value']))/31
                fields.extend([mref,cref])
                support.extend(dict(target_date=target,lead_hours=lead,variable=variable,role=role,
                    native_perturbed_count=30,message_sha256=ref['sha256']) for role,ref in
                    [('provider_perturbed_mean',mref),('control',cref)])
            totals[variable]=float(total/divisor)
        need(float(v['ppt_mm'])==totals['APCP'] and float(v['soil_m3_m3'])==totals['SOILW'],
             'Forecast CSV differs from independent rational daily means')
        x=row(issue,target,totals['APCP'],totals['SOILW'],float(v['ppt_conditional_bound_mm']),
              float(v['soil_conditional_bound_m3_m3']),fields)
        x['native_fields']=support
        x['lineage']=[dict(role='forecast',origin=origin,asset=asset,row=k)];result.append(x)
    return result


def assemble(histories,forecasts,origins):
    need(origins==sorted(set(origins)) and bool(origins),'Distinct ordered origins required')
    records={};overlap=0
    for x in histories+forecasts:
        key=x['core']['record_id']
        if key in records:
            old=records[key]
            for name in COLS:
                if 'bound' not in name:need(old['core'][name]==x['core'][name],'Overlapping daily value/native identity differs')
            need(old['source_fields']==x['source_fields'],'Overlapping source fields differ')
            need(len(old['lineage'])==1 and old['lineage'][0]['role']!=x['lineage'][0]['role'],
                 'Duplicate daily role')
            if x['lineage'][0]['role']=='forecast':
                for name in ('ppt_numerical_bound_mm','soil_numerical_bound_m3_m3'):
                    old['core'][name]=x['core'][name]
                if 'native_fields' in x:old['native_fields']=x['native_fields']
            old['lineage']+=x['lineage'];overlap+=1
        else:records[key]=x
    ordered=sorted(records.values(),key=lambda x:(x['core']['weather_issue_date'],x['core']['target_date']))
    indices={x['core']['record_id']:i for i,x in enumerate(ordered)}
    h={x['core']['target_date']:indices[x['core']['record_id']] for x in histories}
    need(len(h)==len(histories),'Duplicate historical date')
    f={}
    for x in forecasts:
        origin=x['lineage'][-1]['origin'];key=(origin,x['core']['target_date'])
        need(key not in f,'Duplicate origin/target');f[key]=indices[x['core']['record_id']]
    start=min(h);need(sorted(h)==days(start,(date.fromisoformat(max(h))+timedelta(days=1)).isoformat()),
                       'Incomplete rolling historical calendar')
    views={}
    for origin in origins:
        hist=days(start,(date.fromisoformat(origin)+timedelta(days=1)).isoformat())
        future=[(date.fromisoformat(origin)+timedelta(days=k)).isoformat() for k in range(1,29)]
        need(all(d in h for d in hist) and all((origin,d) in f for d in future),'Incomplete origin view')
        views[origin]=dict(history_rows=[h[d] for d in hist],forecast_rows=[f[(origin,d)] for d in future],
            gauge_training_last_target=(date.fromisoformat(origin)-timedelta(days=1)).isoformat())
    return ordered,views,overlap


def build():
    e=Evidence();scope,scope_ref=e.document(SCOPE)
    cert=e.checked(scope['required_scope_certificate']);need(cert['numerical']['complete_composite_origins']==51,
        'Accepted51-origin numerical certificate required')
    old=e.checked(scope['current_native_closeout']);need(old['status']=='PASS_COMPLETE_TECHNICAL_NATIVE_PACKET',
        'Accepted120-day history required')
    histories=[]
    for ref in old['daily_products']:
        packet=e.checked(ref)
        need(packet['source_adopted'] is False and packet['input_release_promoted'] is False,
             'Earlier daily packet cannot promote sources')
        histories+=history_rows(packet['days'],ref)
    final,final_ref=e.document(FINAL)
    need(final['status']=='PASS_TECHNICAL_EXACT_NATIVE_UNION','Accepted new651-day history required')
    histories+=history_rows(e.checked(final['daily']),final['daily'])
    generation=e.checked(cert['numerical']['generation']);forecasts=[]
    for ref in generation['completed_origins']:
        c=e.checked(ref);need(c['status']=='complete' and c['source_adopted'] is False,'Unaccepted forecast completion')
        p=e.checked(c['native_provenance']);raw,_=e.raw(c['daily_means']['path'],c['daily_means'])
        forecasts+=forecast_rows(c['origin'],p['records'],list(csv.DictReader(io.StringIO(raw.decode()))),c['native_provenance'])
    last_ref=cert['numerical']['supplemental_completion'];last=e.checked(last_ref)
    raw,_=e.raw(last['daily_means']['path'],last['daily_means'])
    forecasts+=forecast_rows(last['origin'],[e.checked(x) for x in last['parent_records']],
        list(csv.DictReader(io.StringIO(raw.decode()))),last_ref)
    # Fifty first-forecast days also supply the rolling history with identical issue/native fields.
    for x in forecasts:
        c=x['core']
        if c['day_start_lead_hours']==48 and c['target_date']<='2022-12-25':
            y=dict(core=dict(c),source_fields=x['source_fields'],lineage=[dict(x['lineage'][0],role='history')])
            histories.append(y)
    origins=scope['registered_origins'];ordered,views,overlap=assemble(histories,forecasts,origins)
    need((len(origins),len(histories),len(forecasts),len(ordered),overlap)==(51,821,1428,2199,50),
         'Registered shared GEFS union changed')
    field_refs={}
    for x in ordered:
        for ref in x['source_fields']:
            key=ref['field_id'];need(key not in field_refs or field_refs[key]==ref,'Conflicting native field identity')
            field_refs[key]=ref
    need(len(field_refs)==35184,'Complete required native union differs')
    _,producer=e.raw(Path(__file__).resolve())
    for ref in list(e.refs.values()):e.raw(ref['path'],ref)
    catalog=dict(kind='shared_gefs_weather_catalog_v1',origins=origins,views=views,records=ordered,
        input_references=list(e.refs.values()),producer_source=producer,scope=scope_ref,final=final_ref,
        history_dates=821,forecast_origin_target_pairs=1428,unique_daily_records=2199,
        overlapping_daily_records=50,unique_native_fields=35184,raw_native_fields_redecoded_here=0,
        numerical_scope='Inherited source-bound numerical acceptance plus independent rational daily recomputation',
        bound_interpretation='Original conditional forecast bounds or history encoding bounds; lineage retains both sources',
        retained_native_objects_copied=0,**FLAGS)
    need(len(canonical(catalog))<=16*MIB,'Compact catalog exceeded16MiB')
    return catalog


def origin_view(catalog,origin):
    need(catalog['kind']=='shared_gefs_weather_catalog_v1' and origin in catalog['views'],'Unknown catalog/origin')
    need(all(type(catalog.get(k)) is type(v) and catalog[k]==v for k,v in FLAGS.items()),'Catalog scientific promotion forbidden')
    v=catalog['views'][origin];rows=catalog['records']
    def select(indices):
        need(type(indices) is list and all(type(i) is int and 0<=i<len(rows) for i in indices)
             and len(indices)==len(set(indices)),'Invalid shared row indices')
        out=[]
        for i in indices:
            x=rows[i];c=x['core']
            actual=row(c['weather_issue_date'],c['target_date'],c['ppt_mm'],c['soil_m3_m3'],
                c['ppt_numerical_bound_mm'],c['soil_numerical_bound_m3_m3'],x['source_fields'])
            need(c==actual['core'],'Selected catalog record or transform changed')
            out.append(dict(c))
        return out
    h,f=select(v['history_rows']),select(v['forecast_rows'])
    need([x['target_date'] for x in h]==days('2020-09-26',(date.fromisoformat(origin)+timedelta(days=1)).isoformat()),
         'Historical origin view shifted or incomplete')
    need([x['target_date'] for x in f]==[(date.fromisoformat(origin)+timedelta(days=k)).isoformat() for k in range(1,29)],
         'Future origin view shifted or incomplete')
    need(all(x['weather_issue_date']==(date.fromisoformat(origin)-timedelta(days=1)).isoformat() for x in f),
         'Future origin view mixes issues')
    return dict(origin=origin,history=h,future=f,**FLAGS)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();need(not args.output.exists() and args.output.parent.is_dir(),'Fresh admitted output required')
    catalog=build()
    for origin in catalog['origins']:origin_view(catalog,origin)
    raw=canonical(catalog)
    with args.output.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    print(json.dumps(dict(status='PASS_TECHNICAL_SHARED_GEFS_CATALOG',bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),**FLAGS)))


if __name__=='__main__':main()
