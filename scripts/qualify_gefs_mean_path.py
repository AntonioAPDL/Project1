#!/usr/bin/env python3
"""Finite complete-January mean-path extension; no adoption or model fitting.

Reuses the qualified exact-task transport and durable accounting. The closed
parent ledger is the immutable prefix of this continuation, not a new allowance.
"""
from __future__ import annotations
import argparse
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import sys
from functools import lru_cache

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
PARENT = BASE/'gefs_mean_control_qualification_20261209_r01'
STAGE = BASE/'weather_inputs_completion_20261209_r01'
RUNTIME = STAGE/'jan28'
LIMITS = dict(source_body_bytes=64*1024**2, index_body_bytes=24*1024**2,
    retained_bytes=128*1024**2, workers=1, maximum_attempts_per_request=2,
    maximum_total_attempts=618, minimum_free_bytes=30*1024**3)

def require(ok, reason):
    if not ok: raise ValueError(reason)

def now(): return datetime.now(timezone.utc).isoformat()

def identity(path, length=None):
    path=Path(path); require(path.is_file() and not path.is_symlink(),'Bound regular file required')
    goal=path.stat().st_size if length is None else length; digest=hashlib.sha256();total=0
    with path.open('rb') as stream:
        while total<goal:
            block=stream.read(min(1024**2,goal-total));require(block,'Truncated bound file')
            digest.update(block);total+=len(block)
    return dict(path=str(path.resolve()),bytes=total,sha256=digest.hexdigest())

def read(path): return json.loads(Path(path).read_bytes())

def checked(row):
    require(identity(row['path'])==row,'Bound identity changed: '+row['path']);return Path(row['path'])

def same_prefix(path, row):
    actual=identity(path,row['bytes'])
    require(all(actual[k]==row[k] for k in ('bytes','sha256')),'Inherited ledger prefix changed')

def guard(incoming=0):
    require(shutil.disk_usage(STAGE).free>=40*1024**3+LIMITS['retained_bytes']+LIMITS['minimum_free_bytes'],
            'Joint original reservation, candidate allocation and free reserve do not fit')
    retained=sum(p.stat().st_size for root in (PARENT,RUNTIME) for p in root.rglob('*') if p.is_file())
    require(retained+incoming<=LIMITS['retained_bytes'],'Aggregate parent/continuation retention exhausted')

def write(path,value,*,immutable=True):
    path=Path(path);raw=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode();guard(len(raw))
    if immutable and path.exists():
        require(path.read_bytes()==raw,'Immutable output differs');return
    temp=path.with_name(path.name+'.tmp.'+str(os.getpid()))
    with temp.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    temp.replace(path);guard()

@lru_cache(None)
def parent():
    spec=importlib.util.spec_from_file_location('closed_mean_parent',PARENT/'sources/qualify_gefs_mean_control.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def days(): return [(datetime(2021,1,24)+timedelta(days=k)).date().isoformat() for k in range(28)]

def all_tasks():
    return [parent().task('2021-01-23','provider_mean',lead,'pilot_parity',
        (datetime(2021,1,22)+timedelta(hours=lead-6)).date().isoformat()) for lead in range(54,721,6)]

def missing_tasks(parent_manifest):
    cached=[x for x in parent_manifest['tasks'] if x['case']=='pilot_parity']
    require(len(cached)==24 and all(x in all_tasks() for x in cached),'Exact parent pilot sample required')
    result=[x for x in all_tasks() if x not in cached]
    require(len(result)==88,'Exactly88 missing mean indexes required');return result

def prepare():
    RUNTIME.mkdir(exist_ok=False);guard()
    p=parent();pm=p.verify(executed=True)
    require(read(PARENT/'analysis.json')['status']=='strict_conditional_pass','Parent numerical qualification required')
    receipt=read(PARENT/'native_receipt.json')
    require(receipt['status']=='complete' and receipt['ledger']==identity(PARENT/'requests.jsonl'),
            'Closed successful parent acquisition required')
    source_dir=RUNTIME/'sources';source_dir.mkdir();bindings=[]
    for name in (Path(__file__).name,'gefs_mean_control_math.py','gefs_mean_control_transport.py'):
        source=Path(__file__).parent/name;dest=source_dir/name;shutil.copyfile(source,dest)
        bindings.append(dict(original=identity(source),frozen=identity(dest)))
    shutil.copyfile(PARENT/'requests.jsonl',RUNTIME/'requests.jsonl')
    manifest=dict(kind='gefs_complete_mean_path_manifest',created_utc=now(),limits=LIMITS,
        days=days(),tasks=missing_tasks(pm),all_mean_tasks=all_tasks(),
        inventories={'2021-01-23':pm['inventories']['2021-01-23']},
        parent_manifest=identity(PARENT/'manifest.json'),parent_analysis=identity(PARENT/'analysis.json'),
        parent_receipt=identity(PARENT/'native_receipt.json'),inherited_ledger=identity(PARENT/'requests.jsonl'),
        sources=bindings,source_adopted=False,model_fits_started=0,original_contract_changed=False)
    write(RUNTIME/'manifest.json',manifest);return dict(status='prepared',network_requests=0)

def verify(*,executed=False):
    m=read(RUNTIME/'manifest.json');pm=parent().verify(executed=True)
    require(m['kind']=='gefs_complete_mean_path_manifest' and m['limits']==LIMITS and m['days']==days()
        and m['tasks']==missing_tasks(pm) and m['all_mean_tasks']==all_tasks()
        and m['inventories']=={'2021-01-23':pm['inventories']['2021-01-23']}
        and m['source_adopted'] is False and m['model_fits_started']==0
        and m['original_contract_changed'] is False,'Complete pilot scope changed')
    for name in ('parent_manifest','parent_analysis','parent_receipt','inherited_ledger'):checked(m[name])
    for binding in m['sources']:checked(binding['original']);checked(binding['frozen'])
    require((RUNTIME/'requests.jsonl').is_file(),'Continuation ledger missing; no fresh allowance')
    same_prefix(RUNTIME/'requests.jsonl',m['inherited_ledger'])
    if executed:require(Path(__file__).resolve()==RUNTIME/'sources'/Path(__file__).name,'Execute frozen continuation')
    guard();return m

def validate_indices(m,receipt,legacy):
    require(receipt['status']=='complete' and receipt['phase']=='indices'
        and receipt['manifest']==identity(RUNTIME/'manifest.json')
        and receipt['source']==identity(Path(__file__))
        and receipt['ledger']==identity(RUNTIME/'requests.jsonl'),'Closed matching index phase required')
    plan=read(checked(receipt['output']));require(plan['kind']=='gefs_mean_path_indices'
        and [x['task'] for x in plan['parents']]==m['tasks'],'Exact88-index calendar required')
    for row in plan['parents']:
        raw=checked(row['retained_index']).read_bytes();current=parent().index_ranges(raw,row['task'],
            m['inventories']['2021-01-23']['objects'],legacy)
        require(current=={k:v for k,v in row.items() if k!='retained_index'},'Retained exact ranges changed')
    total=sum(x['selected_bytes'] for x in plan['parents'])
    require(total==plan['selected_native_bytes'] and receipt['counters']['bytes']+2*total<=LIMITS['source_body_bytes'],
            'Two-attempt exact native plan exceeds cumulative body cap')
    return plan

def authorize(phase):
    a=read(RUNTIME/(phase+'_authorization.json'))
    require(a['root_review_approved'] is True and a['phase']==phase
        and a['manifest']==identity(RUNTIME/'manifest.json') and a['source']==identity(Path(__file__))
        and a['maximum_lifetime_body_bytes']==LIMITS['source_body_bytes'],'Exact phase authorization required')
    key='indices_receipt' if phase=='native' else 'ledger_before'
    path=RUNTIME/'indices_receipt.json' if phase=='native' else RUNTIME/'requests.jsonl'
    require(a[key]==identity(path),'Authorization predecessor changed')

def start_phase(phase):
    require(phase in ('indices','native'),'Only exact finite acquisition phases')
    with (RUNTIME/(phase+'_started.json')).open('xb') as stream:
        stream.write((json.dumps(dict(phase=phase,started_utc=now()))+'\n').encode());stream.flush();os.fsync(stream.fileno())

def acquire(phase):
    require(phase in ('indices','native'),'Exact finite phases only')
    m=verify(executed=True);authorize(phase);module,core=parent().load_original();plan=None
    if phase=='native':plan=validate_indices(m,read(RUNTIME/'indices_receipt.json'),module.legacy)
    start_phase(phase)
    storage=module.Storage(RUNTIME,LIMITS);budget=module.Budget(RUNTIME,LIMITS,storage,phase,176 if phase=='indices' else 352)
    prior=read(PARENT/'native_receipt.json') if phase=='indices' else read(RUNTIME/'indices_receipt.json')
    require(all(getattr(budget,k)==prior['counters'][k] for k in
        ('bytes','observed_bytes','uncertain_bytes','request_attempts','index_bytes')),'Inherited counters differ')
    from gefs_mean_control_transport import transport
    import gefs_mean_control_math as arithmetic
    records=[];error=None
    try:
        with transport(module,core,m['tasks'],m['inventories']) as payload:
            for entry in (m['tasks'] if phase=='indices' else plan['parents']):
                item=entry if phase=='indices' else entry['task'];objects=m['inventories'][item['origin']]['objects']
                directory=RUNTIME/'cache'/hashlib.sha256(item['url'].encode()).hexdigest();directory.mkdir(parents=True,exist_ok=True)
                for name in ('indexes','native_messages','responses'):(directory/name).mkdir(exist_ok=True)
                guard(objects[item['key']+'.idx']['size']+65536)
                raw,_=payload(item['url']+'.idx',budget,directory,objects[item['key']+'.idx'])
                current=parent().index_ranges(raw,item,objects,module.legacy)
                current['retained_index']=identity(directory/'indexes'/(hashlib.sha256(raw).hexdigest()+'.idx'))
                if phase=='indices':records.append(current)
                else:
                    require(current==entry,'Frozen exact index plan changed')
                    for selected in current['ranges']:
                        guard(selected['end']-selected['start']+1+65536)
                        piece,headers=payload(item['url'],budget,directory,objects[item['key']],start=selected['start'],end=selected['end'])
                        decoded=arithmetic.decode_grib_field(piece,role='provider_perturbed_mean',variable=selected['short_name'],
                            issue_date=item['issue'],lead_hours=item['lead'],surface_decoder=module.prior.decode_surface_evidence)
                        records.append(dict(task=item,variable=selected['short_name'],range=selected,headers=headers,decoded=decoded,
                            message=identity(directory/'native_messages'/(hashlib.sha256(piece).hexdigest()+'.grib'))))
                write(RUNTIME/'progress.json',dict(phase=phase,completed_parents=len(records) if phase=='indices' else len(records)//2,
                    total_parents=88,attempts=budget.request_attempts,body_bytes=budget.bytes,updated_utc=now(),
                    source_adopted=False,model_fits_started=0),immutable=False)
    except BaseException as caught:error=dict(type=type(caught).__name__,message=str(caught))
    require(not budget.pending and not budget.reservations,'Unsettled continuation accounting')
    output=None
    if error is None:
        require(len(records)==(88 if phase=='indices' else 176),'Exact complete continuation required')
        output=RUNTIME/(phase+'_plan.json');value=dict(kind='gefs_mean_path_'+phase)
        value['parents' if phase=='indices' else 'fields']=records
        if phase=='indices':value['selected_native_bytes']=sum(x['selected_bytes'] for x in records)
        write(output,value)
    receipt=dict(kind='gefs_mean_path_acquisition',phase=phase,status='failed' if error else 'complete',error=error,
        finished_utc=now(),manifest=identity(RUNTIME/'manifest.json'),source=identity(Path(__file__)),
        ledger=identity(RUNTIME/'requests.jsonl'),output=identity(output) if output else None,
        counters={k:getattr(budget,k) for k in ('bytes','observed_bytes','uncertain_bytes','request_attempts','new_requests','index_bytes')},
        source_adopted=False,model_fits_started=0)
    write(RUNTIME/(phase+'_receipt.json'),receipt);verify(executed=True);return receipt

def analyze(*,replay=False):
    def refused(*args,**kwargs):raise RuntimeError('Complete mean-path analysis is offline')
    saved=[(socket.socket,'connect',socket.socket.connect),(socket.socket,'connect_ex',socket.socket.connect_ex),
        (socket,'create_connection',socket.create_connection),(socket,'getaddrinfo',socket.getaddrinfo)]
    try:
        for owner,key,_ in saved:setattr(owner,key,refused)
        return _analyze(replay=replay)
    finally:
        for owner,key,value in saved:setattr(owner,key,value)

def _analyze(*,replay=False):
    m=verify(executed=True);receipt=read(RUNTIME/'native_receipt.json')
    require(receipt['status']=='complete' and receipt['phase']=='native'
        and receipt['manifest']==identity(RUNTIME/'manifest.json') and receipt['source']==identity(Path(__file__))
        and receipt['ledger']==identity(RUNTIME/'requests.jsonl'),'Closed native extension required')
    module,_=parent().load_original();import gefs_mean_control_math as arithmetic
    new=read(checked(receipt['output']));require(new['kind']=='gefs_mean_path_native'
        and [(x['task'],x['variable']) for x in new['fields']]==[(t,v) for t in m['tasks'] for v in ('SOILW','APCP')],
        'Exact176-field continuation required')
    previous=read(checked(read(checked(m['parent_receipt']))['index_plan']))
    fields=[x for x in previous['fields'] if x['task']['case']=='pilot_parity']+new['fields']
    fields.sort(key=lambda x:(x['task']['lead'],0 if x['variable']=='SOILW' else 1))
    require([(x['task'],x['variable']) for x in fields]==[(t,v) for t in all_tasks() for v in ('SOILW','APCP')],
        'Complete224-mean-field union required')
    with checked(parent().read(PARENT/'manifest.json')['reference']['native_points.csv']).open() as stream:
        rows=list(csv.DictReader(stream))
    lookup={(int(x['lead_hours']),x['short_name'],int(x['member'])):x for x in rows}
    require(len(lookup)==len(rows)==6944,'Full31-member pilot required')
    references=[];comparisons=[];combined={}
    for count,row in enumerate(fields,1):
        task=row['task'];var=row['variable'];raw=checked(row['message']).read_bytes()
        mean=arithmetic.decode_grib_field(raw,role='provider_perturbed_mean',variable=var,
            issue_date=task['issue'],lead_hours=task['lead'],surface_decoder=module.prior.decode_surface_evidence)
        require(mean==row['decoded'],'Retained native mean re-decoding changed')
        members=[]
        for k in range(31):
            old=lookup[(task['lead'],var,k)];binding=identity(old['retained_message_path'])
            require(binding['sha256']==old['message_sha256'] and binding['bytes']==int(old['message_bytes']),
                'Original native reference changed')
            decoded=arithmetic.decode_grib_field(checked(binding).read_bytes(),role='control' if k==0 else 'perturbed_member',
                variable=var,issue_date=task['issue'],lead_hours=task['lead'],member=None if k==0 else k,
                surface_decoder=module.prior.decode_surface_evidence)
            require(decoded['value']==float(old['value']),'Reference native point changed');members.append(decoded)
            references.append(binding)
        check=arithmetic.compare_native_mean(mean,members[0],members[1:],producer_precision='float32')
        check['target_day']=task['target_day'];comparisons.append(check)
        combined[(task['lead'],var)]=arithmetic.combine_mean_control(mean,members[0])
        write(RUNTIME/'analysis_progress.json',dict(completed_mean_fields=count,total_mean_fields=224,
            reference_messages_checked=len(references),updated_utc=now(),network_requests=0),immutable=False)
    pm=parent().read(PARENT/'manifest.json')
    with checked(pm['reference']['daily_means.csv']).open() as stream:daily_reference={x['date']:x for x in csv.DictReader(stream)}
    daily=[];gamma=256*sys.float_info.epsilon/(1-256*sys.float_info.epsilon)
    from math import fsum
    for day in days():
        for var in ('SOILW','APCP'):
            selected=[x for x in comparisons if x['target_day']==day and x['identity']['variable']==var]
            require(len(selected)==4,'Four endpoints required for every variable/day')
            start=min(x['identity']['lead_hours'] for x in selected)-6
            candidate=arithmetic.aggregate_daily([combined[(x['identity']['lead_hours'],var)] for x in selected],variable=var,start_lead=start)
            check=arithmetic.aggregate_comparisons(selected,variable=var,start_lead=start)
            reference=fsum(x['decoded_member_mean31'] for x in selected)/(4 if var=='SOILW' else 1)
            cached=float(daily_reference[day]['soil_m3_m3' if var=='SOILW' else 'ppt_mm'])
            require(abs(reference-cached)<=gamma*max(1.,abs(cached)),'Original daily export replay failed')
            check.update(target_day=day,candidate_mean31=candidate['value'],cached_mean31=cached,
                replayed_reference_mean31=reference);daily.append(check)
    strict=all(x['strict_pass'] for x in comparisons) and all(x['strict_qualified_conditionally'] for x in daily)
    control_bytes=sum(int(x['message_bytes']) for x in rows if int(x['member'])==0)
    original_bytes=sum(x['bytes'] for x in references);mean_bytes=sum(x['message']['bytes'] for x in fields)
    result=dict(kind='gefs_complete_mean_path_analysis',status='strict_conditional_pass' if strict else 'completed_with_numerical_discrepancy',
        manifest=identity(RUNTIME/'manifest.json'),native_acquisition=identity(RUNTIME/'native_receipt.json'),
        endpoint_comparisons=comparisons,daily_comparisons=daily,original_selected_messages=references,
        candidate_message_identities=[x['message'] for x in fields],
        measured_selected_pilot_native_bytes=dict(individual31=original_bytes,provider_mean=mean_bytes,
            control=control_bytes,mean_plus_control=mean_bytes+control_bytes,reduction_fraction=1-(mean_bytes+control_bytes)/original_bytes,
            scope='one_complete_28_day_issue_native_bodies_only'),
        actual_historical_algorithm_proven=False,all_origin_native_coverage_proven=False,
        member_level_paths_reconstructed=False,source_adopted=False,original_contract_changed=False,model_fits_started=0)
    if replay:
        require(read(RUNTIME/'analysis.json')==result,'Offline full-path replay differs')
        write(RUNTIME/'replay_receipt.json',dict(status='passed',finished_utc=now(),analysis=identity(RUNTIME/'analysis.json'),network_requests=0))
        return dict(status='replay_passed',network_requests=0)
    write(RUNTIME/'analysis.json',result)
    return dict(status=result['status'],endpoint_comparisons=len(comparisons),daily_comparisons=len(daily),
        strict_failures=sum(not x['strict_pass'] for x in comparisons),measured_bytes=result['measured_selected_pilot_native_bytes'])

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=('plan','prepare','verify','indices','native','analyze','replay'),nargs='?',default='plan');a=p.parse_args()
    if a.phase=='plan':value=dict(limits=LIMITS,indexes=88,native_fields=176,network_requests=0)
    elif a.phase=='prepare':value=prepare()
    elif a.phase=='verify':verify(executed=True);value=dict(status='verified')
    elif a.phase in ('indices','native'):value=acquire(a.phase)
    else:value=analyze(replay=a.phase=='replay')
    print(json.dumps(value,indent=2,sort_keys=True));return 2 if value.get('status') in ('failed','completed_with_numerical_discrepancy') else 0

if __name__=='__main__':raise SystemExit(main())
