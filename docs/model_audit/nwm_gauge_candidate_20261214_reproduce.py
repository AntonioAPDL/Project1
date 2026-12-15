#!/usr/bin/env python3
"""Read-only inventory/native replay; no producer import or network requests.

Checks daily support and retained block decoding. Does not reparse the original
scalar dictionary or independently certify the mixed-cycle archive selection.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import sys

REPO=Path(__file__).resolve().parents[2]


def check(ok,message):
    if not ok:raise ValueError(message)


def read(path):return json.loads(Path(path).read_bytes())


def bound(ref):
    p=Path(ref['path']);check(p.is_file() and not p.is_symlink() and p.stat().st_size==ref['bytes'],'Input size')
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024**2),b''):h.update(block)
    check(h.hexdigest()==ref['sha256'],'Input hash')
    return p


def tasks(path):
    total=0
    with gzip.open(path,'rb') as f:
        for line in f:
            total+=len(line);check(total<=64*1024**2 and len(line)<=4096,'Task decode bounds')
            yield json.loads(line)


def verify(root):
    inv=read(root/'inventory.json');pilot=read(root/'pilot/receipt.json')
    for ref in [inv['decision'],inv['source'],inv['calendar'],inv['registration'],*inv['historical_components'],*inv['inventory']]:bound(ref)
    check(read(bound(inv['decision']))['selected_feature_id']==17682474,'Owner choice')
    versions=read(bound(inv['calendar']))['expected_calendar_version_by_origin']
    pattern=re.compile(r'nwm\.(\d{8})/(medium_range(?:_mem(\d+))?)/nwm.t(\d{2})z.medium_range.channel_rt(?:_(\d+))?\.f(\d{3})\.conus.nc')
    future,history=set(),set(); fg=defaultdict(set);hg=defaultdict(set)
    days={r['date']:r for r in read(root/'historical_fill_days.json')}
    for name,keys,groups in [('forecast_tasks.jsonl.gz',future,fg),('history_fill_tasks.jsonl.gz',history,hg)]:
        for row in tasks(root/name):
            match=pattern.fullmatch(row['key']);check(match is not None,'Canonical key')
            issue=datetime.strptime(match[1],'%Y%m%d').date();cycle=int(match[4]);lead=int(match[6])
            member=int(match[3] or '1');check(member==row['member']==int(match[5] or '1'),'Member identity')
            instant=datetime.combine(issue,datetime.min.time())+timedelta(hours=cycle+lead)
            check(instant.date().isoformat()==row['target'] and instant.hour==row['target_hour_utc'],'Actual UTC target')
            check(row['key'] not in keys,'Duplicate object');keys.add(row['key'])
            if 'origin' in row:
                check(row['origin']==issue.isoformat() and cycle==12 and row['expected_version']==versions[row['origin']],'Forecast issue/version')
                check(1<=(instant.date()-issue).days<=8 and member in range(1,8),'Forecast horizon/member')
                groups[(row['origin'],row['target'],member)].add(instant.hour)
            else:
                check(row['target'] in days and days[row['target']]['issue_date']==issue.isoformat(),'Historical issue')
                check(str(cycle) in days[row['target']]['source_issue_hours_utc'].split(';'),'Historical cycle')
                groups[(row['target'],member)].add(instant.hour)
    for (origin,target,member),hours in fg.items():
        check(hours==set(range(0,24,3 if versions[origin]=='v2.0' else 1)),'Forecast sample completeness')
    check(len(fg)==2856 and len(future)==inv['forecast_native_objects']==63168,'51-origin forecast inventory')
    expected_groups=0
    for day,row in days.items():
        counts=[int(x) for x in row['daily_native_hour_counts'].split(';')];expected_groups+=len(counts)
        for member,count in enumerate(counts,1):check(hg[(day,member)]==set(range(0,24,24//count)),'Fill sample completeness')
    check(len(hg)==expected_groups and len(history)==inv['historical_fill_native_objects'],'Fill counts')
    check(len(future|history)==inv['unique_native_objects'] and len(future&history)==inv['overlap_native_objects'],'Deduplication')
    check(len(days)==1455 and len(inv['historical_exceptions'])==4,'History day/exception counts')
    spec=importlib.util.spec_from_file_location('independent_retained',REPO/'scripts/replay_nwm_native_attribution.py')
    replay=importlib.util.module_from_spec(spec);spec.loader.exec_module(replay)
    plan=read(bound(pilot['plan']))
    for k in ('inventory','producer','transport','offline_replay','native_receipt','boundary_receipt'):bound(plan[k])
    check(pilot['status']=='PILOT_COMPLETE_SOURCE_HELD' and len(pilot['results'])==3,'Pilot completion')
    old=read(bound(plan['native_receipt']))['records']
    parents=[old[0],old[1],pilot['extended_parent']]
    import h5py
    import numpy as np
    native=[]
    for result,parent in zip(pilot['results'],parents):
        with h5py.File(replay.RetainedReader(parent),'r') as h:
            position=result['feature_index'];check(int(h['feature_id'][position])==17682474,'Native selector')
            version=replay.attr_text(h.attrs['NWM_version_number'])
            check(version==result['native_attributes']['NWM_version_number'],'Native version')
            replay.verify_times(h,result['selected'])
            flow=h['streamflow'];raw=np.asarray(flow[position]).item()
            scale=float(np.asarray(flow.attrs.get('scale_factor',1)).item());offset=float(np.asarray(flow.attrs.get('add_offset',0)).item())
            value=raw*scale+offset
            check(raw==result['packed_value'] and value==result['discharge_cms'] and math.log1p(value)==result['log1p_discharge'],'Independent physical decode')
            native.append(dict(version=version,discharge_cms=value,generation=parent['generation']))
    check({r['version'] for r in native}=={'v2.0','v2.1','v2.2'},'Three native cohorts')
    replay.ledger_check(pilot)
    for obj in (inv,pilot,*pilot['results']):
        check(obj['source_adopted'] is False and obj['fitting_authorized'] is False and obj['model_fits_started']==0,'No adoption/fits')
    return dict(status='PASS_INDEPENDENT_INVENTORY_AND_NATIVE_REPLAY',origins=51,
        forecast_objects=len(future),history_fill_objects=len(history),unique_objects=len(future|history),
        forecast_member_days=len(fg),history_fill_days=len(days),native_samples=native,
        new_pilot_costs=pilot['costs'],network_requests_here=0,model_fits_started=0,
        complete_forecast_matrices=0,full_source_acceptance=False,
        mixed_cycle_archive_selection_independently_reparsed=False)


def audit(event,args):
    if event in ('socket.__new__','socket.connect','subprocess.Popen','os.system'):raise RuntimeError('Read-only replay')
    if event=='open' and len(args)>2 and isinstance(args[2],int):
        import os
        if args[2]&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC):raise RuntimeError('No file writes')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args()
    # h5py's platform discovery can launch uname during library initialization.
    # Finish that bootstrap before prohibiting subprocesses for the actual replay.
    import h5py
    import numpy
    sys.dont_write_bytecode=True;sys.addaudithook(audit)
    print(json.dumps(verify(a.root),sort_keys=True))
