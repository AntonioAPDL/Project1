#!/usr/bin/env python3
"""Finite mean/control candidate; separate from the running member inventory.

Default is offline. Frozen source, exact tasks and root authorization precede
each network phase. No original inputs, contracts, fits or article are edited.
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

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
RUNTIME = BASE/'gefs_mean_control_qualification_20261209_r01'
ORIGINAL = BASE/'gefs_recovery_20261208_r01'
PILOT = BASE/'gefs_prior_cycle_preparation_20261207_r01/pilot'
HTTP = 'https://noaa-gefs-pds.s3.amazonaws.com/'
LIMITS = {'source_body_bytes': 64*1024**2, 'index_body_bytes': 2*1024**2,
          'retained_bytes': 128*1024**2, 'workers': 1,
          'maximum_attempts_per_request': 2, 'maximum_total_attempts': 180,
          'minimum_free_bytes': 30*1024**3}
SAMPLE_DAYS = ['2021-01-24','2021-01-27','2021-02-06','2021-02-07','2021-02-12','2021-02-20']


def require(ok, reason):
    if not ok: raise ValueError(reason)


def now(): return datetime.now(timezone.utc).isoformat()


def identity(path, length=None):
    path = Path(path); require(path.is_file() and not path.is_symlink(), 'Bound regular file required')
    digest = hashlib.sha256(); total = 0
    with path.open('rb') as f:
        goal = path.stat().st_size if length is None else length
        while total < goal:
            block = f.read(min(1024**2, goal-total)); require(block, 'Truncated bound file')
            digest.update(block); total += len(block)
    return {'path':str(path.resolve()), 'bytes':total, 'sha256':digest.hexdigest()}


def read(path): return json.loads(Path(path).read_bytes())


def checked(record):
    require(identity(record['path']) == record, 'Bound identity changed: '+record['path'])
    return Path(record['path'])


def write(path, value, *, immutable=True):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
    path = Path(path)
    if immutable and path.exists():
        require(path.read_bytes() == raw, 'Immutable result differs: '+str(path)); return
    guard(len(raw))
    temp = path.with_name(path.name+'.tmp.'+str(os.getpid()))
    with temp.open('xb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    temp.replace(path)
    guard()


def select_sample(daily_rows):
    require(len(daily_rows) == 28 and len({x['date'] for x in daily_rows}) == 28,
            'Complete original 28-day pilot required')
    maximum = max(daily_rows, key=lambda x:(float(x['ppt_mm']), x['date']))['date']
    minimum = min(daily_rows, key=lambda x:(float(x['ppt_mm']), x['date']))['date']
    days = sorted({'2021-01-24','2021-02-06','2021-02-07','2021-02-20',maximum,minimum})
    require(days == SAMPLE_DAYS,
            'Preserved preselected forecast-weather sample changed')
    return days


def task(origin, role, lead, case, day=None):
    require(role in ('provider_mean','control') and type(lead) is int and lead in range(54,721,6),
            'Exact supported role and lead required')
    issue = (datetime.fromisoformat(origin)-timedelta(days=1)).date().isoformat()
    stem = 'geavg' if role == 'provider_mean' else 'gec00'
    key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{lead:03d}'
    return {'origin':origin,'issue':issue,'role':role,'lead':lead,'case':case,
            'target_day':day,'key':key,'url':HTTP+key}


def selected_tasks(days):
    result=[]; issue=datetime(2021,1,22)
    for day in days:
        for hour in (6,12,18,24):
            lead=int(((datetime.fromisoformat(day)+timedelta(hours=hour))-issue).total_seconds()/3600)
            result.append(task('2021-01-23','provider_mean',lead,'pilot_parity',day))
    result.extend(task('2021-10-05',role,588,'quarantine_structure') for role in ('provider_mean','control'))
    result.extend(task('2022-12-25',role,lead,'late_structure') for lead in (54,720) for role in ('provider_mean','control'))
    require(len(result)==30 and len({x['url'] for x in result})==30, 'Exact 30-parent sample required')
    return result


def index_ranges(raw, item, objects, legacy):
    require(item == task(item['origin'],item['role'],item['lead'],item['case'],item['target_day']),
            'Task URL/identity changed')
    entries=legacy.parse_idx(raw.decode('utf-8', errors='strict'))
    require(all(':d='+item['issue'].replace('-','')+'00:' in x['raw'] for x in entries), 'Wrong index issue')
    ranges=legacy.select_ranges(entries,item['lead']); parent=objects[item['key']]
    require(len(ranges)==2 and {x['short_name'] for x in ranges}=={'SOILW','APCP'}, 'Two exact fields required')
    for x in ranges:
        require(type(x['start']) is int and type(x['end']) is int
                and 0<=x['start']<=x['end']<parent['size'], 'Selected range exceeds native parent')
        require(x['end']-x['start']+1<=2*1024**2, 'Selected field exceeds unchanged 2 MiB cap')
    ordered=sorted(ranges,key=lambda x:x['start'])
    require(ordered[0]['end']<ordered[1]['start'], 'Selected fields overlap')
    return {'task':item,'index_sha256':hashlib.sha256(raw).hexdigest(),'ranges':ranges,
            'selected_bytes':sum(x['end']-x['start']+1 for x in ranges)}


def guard(incoming=0):
    free=shutil.disk_usage(RUNTIME).free
    require(free>=40*1024**3+LIMITS['retained_bytes']+LIMITS['minimum_free_bytes'],
            'Joint old forecast reservation, candidate retention and free reserve do not fit')
    require(sum(p.stat().st_size for p in RUNTIME.rglob('*') if p.is_file())+incoming<=LIMITS['retained_bytes'],
            'Candidate retention allowance exhausted')


def prepare():
    guard(); require(not (RUNTIME/'manifest.json').exists(), 'Candidate already frozen')
    report=RUNTIME/'storage/reference_and_storage.r01.json'; catalogue=read(report)
    with (PILOT/'daily_means.csv').open() as f: days=select_sample(list(csv.DictReader(f)))
    tasks=selected_tasks(days); origins={x['origin']:x for x in catalogue['catalogue']}
    required={x['origin'] for x in tasks}
    inventories={origin:{'objects':origins[origin]['objects'], 'inventory':origins[origin]['inventory'],
                         'raw_xml_pages':origins[origin]['raw_xml_pages']} for origin in required}
    for item in tasks:
        require(item['key'] in inventories[item['origin']]['objects'] and
                item['key']+'.idx' in inventories[item['origin']]['objects'], 'Missing retained inventory object')
    folder=RUNTIME/'sources';folder.mkdir(exist_ok=True)
    sources=[]
    for name in (Path(__file__).name,'gefs_mean_control_math.py','gefs_mean_control_transport.py'):
        source=Path(__file__).parent/name; dest=folder/name
        guard(source.stat().st_size)
        with dest.open('xb') as f:f.write(source.read_bytes());f.flush();os.fsync(f.fileno())
        sources.append({'original':identity(source),'frozen':identity(dest)})
    value={'kind':'gefs_mean_control_finite_manifest','created_utc':now(),'limits':LIMITS,
           'sample_days':days,'tasks':tasks,'inventories':inventories,'catalogue':identity(report),
           'preservation':identity(RUNTIME/'preservation_baseline.r01.json'),
           'reference':{name:identity(PILOT/name) for name in ('receipt.json','native_points.csv','daily_means.csv')},
           'original_transport_binding':identity(ORIGINAL/'source_binding.json'),'sources':sources,
           'expected_indexes':30,'expected_new_native_fields':60,'source_adopted':False,
           'original_contract_changed':False,'model_fits_started':0}
    write(RUNTIME/'manifest.json',value)
    with (RUNTIME/'requests.jsonl').open('xb') as f:f.flush();os.fsync(f.fileno())
    return value


def verify(*, executed=False):
    m=read(RUNTIME/'manifest.json')
    require(m['kind']=='gefs_mean_control_finite_manifest' and m['limits']==LIMITS
            and m['sample_days']==SAMPLE_DAYS and set(m['inventories'])=={'2021-01-23','2021-10-05','2022-12-25'}
            and m['expected_indexes']==30 and m['expected_new_native_fields']==60
            and m['tasks']==selected_tasks(m['sample_days']) and m['source_adopted'] is False
            and m['original_contract_changed'] is False and m['model_fits_started']==0,'Candidate scope changed')
    for row in m['sources']: checked(row['original']);checked(row['frozen'])
    if executed:require(Path(__file__).resolve()==RUNTIME/'sources'/Path(__file__).name,'Execute frozen candidate source')
    for row in m['reference'].values():checked(row)
    checked(m['catalogue']);checked(m['original_transport_binding'])
    baseline=read(checked(m['preservation']))
    for row in baseline['protected_immutable']:checked(row)
    prefix=baseline['original_ledger_prefix']
    require(identity(prefix['path'],prefix['bytes'])==prefix,'Original ledger prefix changed')
    for inv in m['inventories'].values():
        checked(inv['inventory'])
        for row in inv['raw_xml_pages']:checked(row)
    require((RUNTIME/'requests.jsonl').is_file(),'Candidate lifetime ledger missing; no fresh allowance')
    guard();return m


def load_original():
    path=ORIGINAL/'sources/qualify_gefs_transport_recovery.py'
    spec=importlib.util.spec_from_file_location('mean_candidate_original_runner',path)
    runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
    return runner.load_collector(ORIGINAL)


def auth(phase):
    v=read(RUNTIME/(phase+'_authorization.json'))
    require(v['root_review_approved'] is True and v['phase']==phase
            and v['manifest']==identity(RUNTIME/'manifest.json')
            and v['source']==identity(Path(__file__)) and v['maximum_lifetime_body_bytes']==LIMITS['source_body_bytes'],
            'Exact frozen root authorization required')
    if phase=='native':
        require(v['indices_receipt']==identity(RUNTIME/'indices_receipt.json'), 'Authorized index receipt changed')
    else:
        require(v['ledger_before']==identity(RUNTIME/'requests.jsonl'), 'Authorized initial candidate ledger changed')


def validate_index_plan(m, receipt, legacy):
    require(receipt['status']=='complete' and receipt['phase']=='indices'
            and receipt['manifest']==identity(RUNTIME/'manifest.json')
            and receipt['source']==identity(Path(__file__)), 'Complete matching frozen index receipt required')
    require(identity(RUNTIME/'requests.jsonl')==receipt['ledger'], 'Index-phase ledger changed before native phase')
    frozen=read(checked(receipt['index_plan']))
    require(frozen['kind']=='gefs_mean_control_indices'
            and [x['task'] for x in frozen['parents']]==m['tasks'], 'Complete exact index task calendar required')
    total=0
    for row in frozen['parents']:
        item=row['task']; raw=checked(row['retained_index']).read_bytes()
        current=index_ranges(raw,item,m['inventories'][item['origin']]['objects'],legacy)
        require(current=={k:v for k,v in row.items() if k!='retained_index'}, 'Bound index/range plan changed')
        total+=current['selected_bytes']
    require(total==frozen['selected_native_bytes'] and total+receipt['counters']['bytes']<=LIMITS['source_body_bytes'],
            'Exact selected fields exceed remaining candidate body allowance')
    return frozen


def start_phase(phase):
    marker=RUNTIME/(phase+'_started.json')
    raw=(json.dumps({'started_utc':now(),'manifest':identity(RUNTIME/'manifest.json'),'phase':phase},sort_keys=True)+'\n').encode()
    # O_EXCL covers simultaneous invocations as well as later restarts.
    with marker.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())


def acquire(phase):
    require(phase in ('indices','native'),'Only the two finite acquisition phases are permitted')
    m=verify(executed=True);auth(phase)
    module,core=load_original();prior_receipt=None
    if phase=='native':
        prior_receipt=read(RUNTIME/'indices_receipt.json')
        frozen=validate_index_plan(m,prior_receipt,module.legacy)
    start_phase(phase)
    storage=module.Storage(RUNTIME,LIMITS)
    budget=module.Budget(RUNTIME,LIMITS,storage,phase,60 if phase=='indices' else 120)
    if prior_receipt is not None:
        require(all(getattr(budget,k)==prior_receipt['counters'][k] for k in
                    ('bytes','observed_bytes','uncertain_bytes','request_attempts','index_bytes')),
                'Restored candidate accounting differs from completed index receipt')
    records=[];error=None;fresh=None
    try:
        from gefs_mean_control_transport import transport
        with transport(module,core,m['tasks'],m['inventories']) as payload:
            plans=m['tasks'] if phase=='indices' else frozen['parents']
            for item_or_plan in plans:
                item=item_or_plan if phase=='indices' else item_or_plan['task']
                inv=m['inventories'][item['origin']]['objects']
                directory=RUNTIME/'cache'/hashlib.sha256(item['url'].encode()).hexdigest()
                directory.mkdir(parents=True,exist_ok=True)
                for name in ('indexes','native_messages','responses'): (directory/name).mkdir(exist_ok=True)
                guard(inv[item['key']+'.idx']['size']+65536)
                raw,headers=payload(item['url']+'.idx',budget,directory,inv[item['key']+'.idx'])
                current=index_ranges(raw,item,inv,module.legacy)
                current['retained_index']=identity(directory/'indexes'/(hashlib.sha256(raw).hexdigest()+'.idx'))
                if phase=='indices':records.append(current)
                else:
                    require(current==item_or_plan,'Index differs from frozen exact range plan')
                    for selected in current['ranges']:
                        guard(selected['end']-selected['start']+1+65536)
                        piece,h=payload(item['url'],budget,directory,inv[item['key']],start=selected['start'],end=selected['end'])
                        path=directory/'native_messages'/(hashlib.sha256(piece).hexdigest()+'.grib')
                        import gefs_mean_control_math as arithmetic
                        decoded=arithmetic.decode_grib_field(piece,
                            role='provider_perturbed_mean' if item['role']=='provider_mean' else 'control',
                            variable=selected['short_name'],issue_date=item['issue'],lead_hours=item['lead'],
                            surface_decoder=module.prior.decode_surface_evidence)
                        records.append({'task':item,'variable':selected['short_name'],'message':identity(path),
                                        'range':selected,'headers':h,'decoded':decoded})
                write(RUNTIME/'progress.json',{'phase':phase,'completed_parents':len(records) if phase=='indices' else len(records)//2,
                      'body_bytes':budget.bytes,'attempts':budget.request_attempts,'updated_utc':now(),
                      'source_adopted':False,'model_fits_started':0},immutable=False)
    except BaseException as caught:error={'type':type(caught).__name__,'message':str(caught)}
    require(not budget.pending and not budget.reservations,'Unsettled candidate request accounting')
    output=None
    if error is None:
        require(len(records)==(30 if phase=='indices' else 60),'Incomplete exact candidate acquisition')
        output=RUNTIME/(phase+'_plan.json')
        value={'kind':'gefs_mean_control_'+phase,'parents' if phase=='indices' else 'fields':records}
        if phase=='indices':value['selected_native_bytes']=sum(x['selected_bytes'] for x in records)
        write(output,value)
    receipt={'kind':'gefs_mean_control_acquisition_receipt','phase':phase,'status':'complete' if error is None else 'failed',
             'finished_utc':now(),'error':error,'manifest':identity(RUNTIME/'manifest.json'),
             'source':identity(Path(__file__)),
             'ledger':identity(RUNTIME/'requests.jsonl'),'counters':{k:getattr(budget,k) for k in
             ('bytes','observed_bytes','uncertain_bytes','request_attempts','new_requests','index_bytes')},
             'index_plan':identity(output) if output else None,'source_adopted':False,'model_fits_started':0}
    write(RUNTIME/(phase+'_receipt.json'),receipt);verify(executed=True)
    return receipt


def analyze(*, replay=False):
    # Refuse all network, including accidental requests from imported helpers.
    def refused(*args,**kwargs):raise RuntimeError('Mean/control analysis is offline')
    originals=[(socket.socket,'connect',socket.socket.connect),(socket.socket,'connect_ex',socket.socket.connect_ex),
               (socket,'create_connection',socket.create_connection),(socket,'getaddrinfo',socket.getaddrinfo)]
    try:
        for owner,name,_ in originals:setattr(owner,name,refused)
        return _analyze(replay=replay)
    finally:
        for owner,name,method in originals:setattr(owner,name,method)


def _analyze(*, replay=False):
    m=verify(executed=True);receipt=read(RUNTIME/'native_receipt.json')
    require(receipt['status']=='complete' and receipt['phase']=='native'
            and receipt['manifest']==identity(RUNTIME/'manifest.json')
            and receipt['source']==identity(Path(__file__))
            and receipt['ledger']==identity(RUNTIME/'requests.jsonl'),'Complete bound numerical acquisition required')
    native=read(checked(receipt['index_plan']))
    require(native['kind']=='gefs_mean_control_native' and len(native['fields'])==60
            and [(x['task'],x['variable']) for x in native['fields']]==
                [(item,variable) for item in m['tasks'] for variable in ('SOILW','APCP')],
            'All 60 exact ordered finite numerical fields required')
    module,_=load_original()
    import gefs_mean_control_math as arithmetic
    fresh={};fields=[]
    for row in native['fields']:
        item=row['task'];piece=checked(row['message']).read_bytes()
        decoded=arithmetic.decode_grib_field(piece,
            role='provider_perturbed_mean' if item['role']=='provider_mean' else 'control',
            variable=row['variable'],issue_date=item['issue'],lead_hours=item['lead'],
            surface_decoder=module.prior.decode_surface_evidence)
        require(decoded==row['decoded'],'Native replay differs from retained decoded field')
        key=(item['origin'],item['role'],item['lead'],row['variable'])
        require(key not in fresh,'Duplicate candidate field');fresh[key]=decoded;fields.append(row['message'])
    with checked(m['reference']['native_points.csv']).open() as f:
        original=list(csv.DictReader(f))
    lookup={(int(x['lead_hours']),x['short_name'],int(x['member'])):x for x in original}
    require(len(lookup)==len(original)==6944,'Original complete unique pilot reference required')
    decoded_reference={};reference_bindings=[]
    def reference(lead,variable,member):
        key=(lead,variable,member)
        if key not in decoded_reference:
            row=lookup[key];path=Path(row['retained_message_path']);binding=identity(path)
            require(binding['sha256']==row['message_sha256'] and binding['bytes']==int(row['message_bytes']),
                    'Original selected pilot message changed')
            decoded=arithmetic.decode_grib_field(path.read_bytes(),role='control' if member==0 else 'perturbed_member',
                variable=variable,issue_date='2021-01-22',lead_hours=lead,member=None if member==0 else member,
                surface_decoder=module.prior.decode_surface_evidence)
            require(decoded['value']==float(row['value']),'Re-decoded original point differs from retained CSV')
            decoded_reference[key]=decoded;reference_bindings.append(binding)
        return decoded_reference[key]
    comparisons=[];combined={};structural=[]
    for item in m['tasks']:
        if item['role']!='provider_mean':continue
        for variable in ('SOILW','APCP'):
            mean=fresh[(item['origin'],'provider_mean',item['lead'],variable)]
            control=(reference(item['lead'],variable,0) if item['case']=='pilot_parity'
                     else fresh[(item['origin'],'control',item['lead'],variable)])
            value=arithmetic.combine_mean_control(mean,control)
            if item['case']=='pilot_parity':
                check=arithmetic.compare_native_mean(mean,control,
                    [reference(item['lead'],variable,k) for k in range(1,31)],producer_precision='float32')
                check.update(target_day=item['target_day']);comparisons.append(check)
                combined[(item['target_day'],variable,item['lead'])]=value
            else:structural.append({'case':item['case'],'origin':item['origin'],'variable':variable,
                                    'lead':item['lead'],'typed_combination':value,'full31_parity_assessed':False})
    with checked(m['reference']['daily_means.csv']).open() as f: daily_reference={x['date']:x for x in csv.DictReader(f)}
    days=[]
    gamma=256*sys.float_info.epsilon/(1-256*sys.float_info.epsilon)
    for day in m['sample_days']:
        for variable in ('SOILW','APCP'):
            rows=[x for x in comparisons if x['target_day']==day and x['identity']['variable']==variable]
            require(len(rows)==4,'Complete-day comparison requires four exact endpoints')
            start=min(x['identity']['lead_hours'] for x in rows)-6
            check=arithmetic.aggregate_comparisons(rows,variable=variable,start_lead=start)
            candidate=arithmetic.aggregate_daily([combined[(day,variable,x['identity']['lead_hours'])] for x in rows],
                variable=variable,start_lead=start)
            from math import fsum
            recalculated=fsum(x['decoded_member_mean31'] for x in rows)/(4 if variable=='SOILW' else 1)
            cached=float(daily_reference[day]['soil_m3_m3' if variable=='SOILW' else 'ppt_mm'])
            bound=gamma*max(1.,abs(cached))
            require(abs(recalculated-cached)<=bound,'Original daily CSV cannot be reproduced within prespecified float bound')
            check.update(target_day=day,candidate_mean31=candidate['value'],cached_mean31=cached,
                         replayed_reference_mean31=recalculated,cached_export_roundoff_bound=bound)
            days.append(check)
    require(len(comparisons)==48 and len(days)==12 and len(structural)==6,'Exact finite comparison scope required')
    original_bytes=sum(x['bytes'] for x in reference_bindings)
    mean_bytes=sum(x['message_bytes'] for k,x in fresh.items() if k[0]=='2021-01-23')
    control_bytes=sum(x['message_bytes'] for (lead,var,member),x in decoded_reference.items() if member==0)
    strict=all(x['strict_pass'] for x in comparisons) and all(x['strict_qualified_conditionally'] for x in days)
    result={'kind':'gefs_mean_control_finite_analysis','status':'strict_conditional_pass' if strict else 'completed_with_numerical_discrepancy',
        'manifest':identity(RUNTIME/'manifest.json'),'native_acquisition':identity(RUNTIME/'native_receipt.json'),
        'endpoint_comparisons':comparisons,'daily_comparisons':days,'structural_probes':structural,
        'original_selected_messages':reference_bindings,'candidate_message_identities':fields,
        'measured_selected_pilot_native_bytes':{'individual31':original_bytes,'mean_plus_control':mean_bytes+control_bytes,
            'provider_mean_only_new_bytes':mean_bytes,'cached_control_bytes':control_bytes,
            'reduction_fraction':1-(mean_bytes+control_bytes)/original_bytes,
            'scope':'same_six_pilot_days_native_bodies_only_not_all_origins_or_allocated_storage'},
        'actual_historical_algorithm_proven':False,'all_origin_native_coverage_proven':False,
        'member_level_paths_reconstructed':False,'quarantined_individual_forecast_repaired':False,
        'source_adopted':False,'original_contract_changed':False,'model_fits_started':0}
    if replay:
        require(read(RUNTIME/'analysis.json')==result,'Independent offline replay differs from retained analysis')
        write(RUNTIME/'replay_receipt.json',{'status':'passed','finished_utc':now(),
            'analysis':identity(RUNTIME/'analysis.json'),'network_requests':0,'source_adopted':False})
        return {'status':'replay_passed','analysis':identity(RUNTIME/'analysis.json'),'network_requests':0}
    write(RUNTIME/'analysis.json',result);return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=('plan','prepare','verify','indices','native','analyze','replay'),nargs='?',default='plan')
    args=p.parse_args(argv)
    if args.phase=='plan':value={'limits':LIMITS,'network_requests':0,'source_adopted':False}
    elif args.phase=='prepare':value=prepare()
    elif args.phase=='verify':value={'status':'verified','manifest':identity(RUNTIME/'manifest.json')} if verify(executed=True) else None
    elif args.phase in ('indices','native'):value=acquire(args.phase)
    else:value=analyze(replay=args.phase=='replay')
    if args.phase=='prepare':value={'status':'prepared','manifest':identity(RUNTIME/'manifest.json'),'network_requests':0}
    if args.phase=='analyze':
        value={'status':value['status'],'endpoint_comparisons':len(value['endpoint_comparisons']),
               'daily_comparisons':len(value['daily_comparisons']),
               'strict_endpoint_failures':sum(not x['strict_pass'] for x in value['endpoint_comparisons']),
               'measured_native_bytes':value['measured_selected_pilot_native_bytes'],
               'analysis':identity(RUNTIME/'analysis.json'),'source_adopted':False}
    print(json.dumps(value,indent=2,sort_keys=True))
    return 2 if value.get('status') in ('failed','completed_with_numerical_discrepancy') else 0


if __name__=='__main__':raise SystemExit(main())
