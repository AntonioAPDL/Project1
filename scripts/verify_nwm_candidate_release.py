#!/usr/bin/env python3
"""Independent final/partial NWM candidate audit from immutable input uses.

No engine import, upstream request, inference or source-adoption operation.
The finite observer waits for this campaign's closeout, then checks point
records, native controls and independently summed daily outputs.
"""
import argparse
from collections import Counter,defaultdict
import csv
from datetime import datetime,timedelta,timezone
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import sys
import time

import audit_nwm_recovery as independent
import nwm_candidate_checkpoint as checkpoint


def check(ok,message):
    if not ok:raise ValueError(message)


def verify(root):
    root=Path(root);config=json.loads((root/'campaign.json').read_bytes())
    check(config['source_adopted'] is False and config['fitting_authorized'] is False,'NO_SOURCE_OR_FIT_APPROVAL')
    c=checkpoint.connect(root);c.execute('BEGIN')
    states=dict(c.execute('SELECT state,COUNT(*) FROM tasks GROUP BY state').fetchall());check(sum(states.values())==197416,'FULL_NATIVE_DOMAIN')
    all_records=0;versions=Counter();calendar_versions=Counter();generation_after_issue=0;edition_exceptions=0
    for row in c.execute("SELECT key,record FROM tasks WHERE state='COMPLETE'"):
        record=json.loads(row['record']);check(row['key']==record['key'],'POINT_KEY_IDENTITY');independent.verify_point(record)
        if record.get('reused_evidence'):
            ref=record['reused_evidence'];check(independent.sha(ref['path'])==ref['sha256'],'REUSED_CONTROL_EVIDENCE')
            old=json.loads(Path(ref['path']).read_bytes());items=old['results']
            item=next(p for p in items if p['selected'].get('key',p['selected'].get('url','').split('/national-water-model/')[-1])==row['key'])
            check(item['discharge_cms']==record['point']['value_cms'] and item['packed_value']==record['point']['packed_value']
                  and item['scale_factor']==record['point']['scale'] and item['generation']==record['parent']['generation'],'REUSED_NATIVE_VALUE')
        versions[record['point']['native_attributes']['NWM_version_number']]+=1
        calendar_versions[record['point']['expected_version']]+=1
        edition_exceptions+=int('native_version_exception' in record['point']);all_records+=1
        created=datetime.fromtimestamp(int(record['parent']['generation'])/1e6,tz=timezone.utc)
        issued=datetime.fromisoformat(record['point']['issue_utc'])
        if created>issued.replace(hour=23,minute=59,second=0):generation_after_issue+=1
    expected=defaultdict(list);values=defaultdict(list)
    for row in c.execute('SELECT role,origin,target,member,key FROM uses ORDER BY role,origin,target,member,hour'):
        expected[(row['role'],row['origin'],row['target'],row['member'])].append(row['key'])
    for row in c.execute("SELECT u.role,u.origin,u.target,u.member,t.record FROM uses u JOIN tasks t USING(key) WHERE t.state='COMPLETE' ORDER BY u.role,u.origin,u.target,u.member,u.hour"):
        values[(row['role'],row['origin'],row['target'],row['member'])].append(json.loads(row['record'])['point']['value_cms'])
    ready={g:math.fsum(v)/len(v) for g,v in values.items() if len(v)==len(expected[g])}
    forecast_expected={g[1:]:v for g,v in ready.items() if g[0]=='forecast'}
    seen=set()
    with (root/'products/forecast_daily.csv').open() as f:
        for row in csv.DictReader(f):
            group=(row['origin'],row['date'],int(row['member']));check(group not in seen and group in forecast_expected,'FORECAST_CASE_DOMAIN');seen.add(group)
            value=float(row['value_cms']);check(math.isclose(value,forecast_expected[group],rel_tol=1e-13,abs_tol=1e-12),'INDEPENDENT_PHYSICAL_MEAN')
            check(math.isclose(float(row['log1p_value']),math.log1p(value),rel_tol=1e-14,abs_tol=1e-14),'INDEPENDENT_LOG1P')
    check(seen==set(forecast_expected),'FORECAST_OUTPUT_COMPLETENESS')
    hm=defaultdict(list);hn=Counter()
    for g in expected:
        if g[0]=='history':hn[g[2]]+=1
    for g,v in ready.items():
        if g[0]=='history':hm[g[2]].append(v)
    hd={day:math.fsum(v)/len(v) for day,v in hm.items() if len(v)==hn[day]};seen_h=set()
    with (root/'products/history_fill_daily.csv').open() as f:
        for row in csv.DictReader(f):
            day=row['date'];check(day in hd and day not in seen_h,'HISTORY_OUTPUT_DOMAIN');seen_h.add(day)
            check(math.isclose(float(row['value_cms']),hd[day],rel_tol=1e-13,abs_tol=1e-12),'INDEPENDENT_HISTORY_MEAN')
            check(math.isclose(float(row['log1p_value']),math.log1p(float(row['value_cms'])),rel_tol=1e-14,abs_tol=1e-14),'HISTORY_LOG1P')
    check(seen_h==set(hd),'HISTORY_OUTPUT_COMPLETENESS')
    overlay=root/'products/history_candidate_overlay.json'
    if len(hd)==1455:
        definition=json.loads(overlay.read_bytes());check(definition['source_adopted'] is False and len(definition['components'])==2,'HISTORY_OVERLAY_SCOPE')
        for component in definition['components']:
            check(independent.sha(component['path'])==component['sha256'] and independent.sha(component['base']['path'])==component['base']['sha256'],'HISTORY_COMPONENT_IDENTITY')
            with Path(component['base']['path']).open() as f:base={r['date']:r for r in csv.DictReader(f)}
            dates=[]
            with Path(component['path']).open() as f:
                for row in csv.DictReader(f):
                    day=row['date'];check(day in base and row['feature_id']=='17682474','HISTORY_COMPONENT_SELECTOR');dates.append(day)
                    original=base[day];expected_value=hd[day] if 'forecast' in original['source_id'] else float(original['value'])
                    check(math.isclose(float(row['value']),expected_value,rel_tol=1e-13,abs_tol=1e-12),'HISTORY_RETRO_FILL_CORRESPONDENCE')
            check(dates and dates[0]=='1993-01-01' and len(dates)==len(set(dates)) and all((datetime.fromisoformat(b)-datetime.fromisoformat(a)).days==1 for a,b in zip(dates,dates[1:])),'HISTORY_CALENDAR')
    controls=0;batches=0
    for row in c.execute("SELECT id,manifest,report FROM batches WHERE state='CLOSED'"):
        _,report=independent.verify_batch(row['manifest'],Path(row['manifest']).parent/'out');controls+=report['native_controls'];batches+=1
    complete_origins=[]
    for origin in sorted({g[0] for g in forecast_expected}):
        subset={g:v for g,v in forecast_expected.items() if g[0]==origin}
        if len(subset)!=56:continue
        complete_origins.append(origin)
        for filename,transform in [('nwm_members_cms.csv',lambda x:x),('nwm_members_log1p.csv',math.log1p)]:
            with (root/'products'/('origin='+origin)/filename).open() as f:
                rows=list(csv.DictReader(f));check(len(rows)==8,'MATRIX_SHAPE')
                for row in rows:
                    for member in range(1,8):check(math.isclose(float(row[f'member_{member}']),transform(subset[(origin,row['date'],member)]),rel_tol=1e-13,abs_tol=1e-12),'MATRIX_VALUE')
    full=all_records==197416
    if full:check(len(forecast_expected)==2856 and len(hd)==1455 and len(complete_origins)==51,'COMPLETE_CANDIDATE_SUPPORT')
    return dict(status='PASS_COMPLETE_NUMERICAL_CANDIDATE_SOURCE_HELD' if full else 'PASS_PARTIAL_NUMERICAL_READBACK',states=states,
        complete_native_points=all_records,total_native_objects=197416,complete_forecast_member_days=len(forecast_expected),
        complete_forecast_origins=len(complete_origins),complete_history_fill_days=len(hd),native_version_counts=dict(versions),
        operational_calendar_counts=dict(calendar_versions),pinned_native_edition_candidate_exceptions=edition_exceptions,
        closed_batches_replayed=batches,native_controls_redecoded=controls,
        generation_after_issue_day_deadline=generation_after_issue,generation_time_is_not_publication_time=True,
        native_retention_scope='All-object metadata/scalar checks plus retained native controls; other national chunks were transient.',
        historical_publication_certified=False,accepted_for_model_inputs=False,source_adopted=False,
        fitting_authorized=False,model_fits_started=0,network_requests_here=0)


def observer(root):
    root=Path(root);config=json.loads((root/'campaign.json').read_bytes());deadline=config['deadline_epoch']+300
    while time.time()<deadline:
        if (root/'closeout.json').exists():
            status=json.loads((root/'closeout.json').read_bytes())['status']
            if not status.startswith('QUALIFICATION_COMPLETE'):
                report=verify(root);target=root/'independent.final.json'
                with target.open('x') as f:json.dump(report,f,sort_keys=True,indent=2)
                return report
        time.sleep(30)
    return dict(status='HOLD_NO_FINAL_CLOSEOUT_WITHIN_FINITE_OBSERVER',model_fits_started=0)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['verify','observe']);p.add_argument('--root',type=Path,required=True);a=p.parse_args()
    try:r=verify(a.root) if a.mode=='verify' else observer(a.root)
    except Exception as e:r=dict(status='HOLD_INDEPENDENT_REPLAY',error=type(e).__name__+': '+str(e)[:400],model_fits_started=0)
    print(json.dumps(r,sort_keys=True));sys.exit(1 if r['status'].startswith('HOLD') else 0)
