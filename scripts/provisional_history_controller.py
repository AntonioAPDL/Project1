#!/usr/bin/env python3
"""Finite candidate collection; one owned batch at a time, never implicit retry."""
from __future__ import annotations
import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time

import history_batch_runtime as runtime
import audit_provisional_history as independent
import export_provisional_history as exporter

ROOT=Path('/home/jaguir26/project1_ucsc_phd_provisional_history_20261214_r01')
CONTROL=Path('/home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01')
VIEW=CONTROL/'final_r02/source_evidence_view.r03.json'
REPO=Path(__file__).resolve().parents[1]
PREPARATION=REPO/'docs/model_audit/remaining_history_preparation_20261213.json'
FLAGS=runtime.FLAGS


def now():return datetime.now(timezone.utc).isoformat()


def save(path,value):
    raw=runtime.canonical(value)
    runtime.need(len(raw)<=4*runtime.MIB,'Public record too large')
    runtime.owned._new(path,raw)
    return runtime.owned.identity(path,maximum=4*runtime.MIB)


def read(path):return json.loads(Path(path).read_bytes())


def tree_bytes(path):
    total=0
    for p in Path(path).rglob('*'):
        runtime.need(not p.is_symlink(),'Candidate alias refused')
        if p.is_file():total+=p.stat().st_blocks*512
    return total


def schedule(prep):
    result=[]
    by={}
    for name,units in [('nldas',prep['nldas']['residual_month_indices']),('gauge',list(range(335)))]:
        selections=[units[:1]]+[units[i:i+2] for i in range(1,len(units),2)]
        by[name]=[dict(id=name+'.%04d'%i,component=name,selection=s,
            plan=runtime.batches.batch_plan(prep,name,s)) for i,s in enumerate(selections)]
    for i in range(max(map(len,by.values()))):
        for name in ('nldas','gauge'):
            if i<len(by[name]):result.append(by[name][i])
    runtime.need(len(result)==334 and sum(x['plan']['request_count'] for x in result)==1328,'Exact residual schedule changed')
    return result


def prepare():
    ROOT.mkdir(mode=0o700)
    prep=read(PREPARATION);basis=REPO/'docs/model_audit/provisional_history_plan_20261214.md'
    start=datetime.now(timezone.utc)
    n=prep['nldas']['fresh_reservation_caps'];g=prep['gauge']
    policy=dict(kind='provisional_history_collection_permission_v1',created_utc=start.isoformat(),
        expires_utc=(start+timedelta(hours=36)).isoformat(),basis=runtime.owned.identity(basis),
        preparation=runtime.owned.identity(PREPARATION,maximum=4*runtime.MIB),source_view=runtime.owned.identity(VIEW),
        candidate_root=str(ROOT),control_root=str(CONTROL),components=['nldas','gauge'],
        maximum_request_slots=1328,maximum_body_reservations=n['body_wire_bytes']+g['prospective_no_retry_body_ceiling'],
        maximum_header_reservations=n['header_bytes']+g['prospective_no_retry_header_ceiling'],
        retained_envelope_bytes=2*runtime.GIB,control_cap_bytes=32*runtime.MIB,
        candidate_cap_bytes=2*runtime.GIB-32*runtime.MIB,collection_only=True,
        historical_availability_established=False,automatic_retries=0,automatic_pagination=False,**FLAGS)
    save(ROOT/'permission.json',policy)
    import prepare_usgs_utc_history_pilot as gauge
    save(ROOT/'gauge.context.json',dict(parent=gauge.parent()))
    schedule_ref=save(ROOT/'schedule.json',dict(kind='finite_provisional_history_schedule_v1',items=schedule(prep),**FLAGS))
    save(ROOT/'source.freeze.json',dict(created_utc=now(),schedule=schedule_ref,sources=runtime.sources()+[
        runtime.owned.identity(Path(__file__).resolve()),runtime.owned.identity(Path(independent.__file__).resolve()),
        runtime.owned.identity(Path(exporter.__file__).resolve()),
        runtime.owned.identity(Path(exporter.overlay.__file__).resolve())],**FLAGS))
    return dict(status='PROVISIONAL_COLLECTION_PREPARED',root=str(ROOT),**FLAGS)


def state():
    records=[];held=set();costs={k:0 for k in independent.KEYS};done=dict(nldas=0,gauge=0)
    frozen=read(ROOT/'source.freeze.json')
    runtime.need(runtime.owned.identity(ROOT/'schedule.json')==frozen['schedule'],'Finite schedule changed')
    for item in read(ROOT/'schedule.json')['items']:
        p=ROOT/(item['id']+'.closeout.json')
        if not p.exists():continue
        r=read(p);records.append(r)
        for k in costs:costs[k]+=r['costs'][k]
        if r['status']=='CANDIDATE_BATCH_REPLAYED':done[item['component']]+=len(item['selection'])
        else:held.add(item['component'])
    return dict(kind='provisional_history_progress_v1',observed_utc=now(),
        completed_units=done,total_units=dict(nldas=331,gauge=335),
        remaining_units=dict(nldas=331-done['nldas'],gauge=335-done['gauge']),
        batches_closed=len(records),held_components=sorted(held),new_costs=costs,
        candidate_allocated_bytes=tree_bytes(ROOT),control_allocated_bytes=tree_bytes(CONTROL),
        prior_costs=read(PREPARATION)['nldas']['historical_spending'],
        prior_gauge_costs=read(PREPARATION)['gauge']['spent_costs'],**FLAGS)


def config(item):
    p=read(ROOT/'permission.json');now_m=time.monotonic()
    remaining=(datetime.fromisoformat(p['expires_utc'])-datetime.now(timezone.utc)).total_seconds()
    runtime.need(remaining>30,'Campaign lifetime exhausted')
    return dict(kind='finite_history_batch_runtime_v1',component=item['component'],selection=item['selection'],
        preparation=p['preparation'],source_view=p['source_view'],
        analysis_context=runtime.owned.identity(ROOT/'gauge.context.json') if item['component']=='gauge' else None,
        credential_path='/home/jaguir26/.netrc' if item['component']=='nldas' else None,
        artifact_root=str(ROOT/item['id']),mode='provider',tls_fixture=None,
        collection_policy=runtime.owned.identity(ROOT/'permission.json'),
        review_deadline=now_m+min(900,remaining-20),closeout_deadline=now_m+min(920,remaining-5),
        limits=dict(retained_bytes=16*runtime.MIB,free_floor_bytes=30*runtime.GIB,
            address_space_bytes=512*runtime.MIB,cpu_seconds=120,file_size_bytes=5*runtime.MIB,
            wall_seconds=850,term_seconds=1,kill_seconds=2))


def run_item(item):
    p=read(ROOT/'permission.json');s=state()
    for ref in read(ROOT/'source.freeze.json')['sources']:
        runtime.need(runtime.owned.identity(ref['path'])==ref,'Frozen running source changed')
    plan=item['plan'];charge=dict(attempts=plan['request_count'],
        body=sum(x.get('body_reservation',x.get('max_body_bytes',0)) for x in plan['requests']),
        header=plan['request_count']*16384)
    runtime.need(s['new_costs']['attempts']+charge['attempts']<=p['maximum_request_slots'] and
        s['new_costs']['body']+charge['body']<=p['maximum_body_reservations'] and
        s['new_costs']['header']+charge['header']<=p['maximum_header_reservations'],'Campaign request caps exhausted')
    runtime.need(s['candidate_allocated_bytes']+16*runtime.MIB<=p['candidate_cap_bytes'] and
        s['control_allocated_bytes']<=p['control_cap_bytes'],'Campaign retained cap exhausted')
    runtime.need(not (ROOT/(item['id']+'.config.json')).exists() and not (ROOT/item['id']).exists(),
                 'Previously claimed item cannot retry')
    c=config(item);save(ROOT/(item['id']+'.config.json'),c)
    started=time.monotonic();result=runtime.supervise(c)
    need_root=ROOT/item['id']
    if need_root.exists() and (need_root/'worker.request.json').exists() and (need_root/'supervisor.result.json').exists():
        try:r=independent.verify(need_root,item['component'],item['selection'],read(PREPARATION))
        except Exception as error:
            r=dict(status='HOLD',failure_type=type(error).__name__,costs=dict(attempts=charge['attempts'],
                body=charge['body'],header=charge['header'],uncertain_body=charge['body'],uncertain_header=charge['header']))
    else:
        # Parent admission before spawn proves no new provider request. Any
        # launched but unclosed process keeps the complete reservation.
        r=dict(status='HOLD',costs=dict(attempts=charge['attempts'] if result['spawned'] else 0,
            body=charge['body'] if result['spawned'] else 0,header=charge['header'] if result['spawned'] else 0,
            uncertain_body=charge['body'] if result['spawned'] else 0,
            uncertain_header=charge['header'] if result['spawned'] else 0))
    r.update(item_id=item['id'],component=item['component'],selection=item['selection'],
        supervisor=result,elapsed_seconds=round(time.monotonic()-started,4),closed_utc=now(),**FLAGS)
    save(ROOT/(item['id']+'.closeout.json'),r)
    return dict(id=item['id'],status=r['status'],elapsed_seconds=r['elapsed_seconds'],costs=r['costs'],
        interrupted=result.get('termination_signal_observed',False))


def run(component=None, pilots=False):
    lock=(ROOT/'controller.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    try:
        save(ROOT/('launch.'+str(os.getpid())+'.json'),dict(pid=os.getpid(),started_utc=now(),pilots=pilots,
            component=component,worker=runtime.owned._proc(os.getpid()),**FLAGS))
        for item in read(ROOT/'schedule.json')['items']:
            s=state()
            if item['component'] in s['held_components'] or (component and item['component']!=component):continue
            if pilots and item['id'] not in ('nldas.0000','gauge.0000'):continue
            if (ROOT/(item['id']+'.closeout.json')).exists():continue
            if (ROOT/(item['id']+'.config.json')).exists():
                raise ValueError('Interrupted claimed batch needs explicit reconciliation; no retry')
            result=run_item(item);print(json.dumps(result),flush=True)
            if result['interrupted']:break
            if pilots:continue
            # Gentle finite cadence; HTTP 429/Retry-After already stops a component.
            time.sleep(.5)
        final=state()
        if not pilots:
            try:
                catalog=exporter.export(ROOT,read(PREPARATION))
                final['candidate_catalog']=save(ROOT/('candidate.catalog.'+str(os.getpid())+'.json'),catalog)
            except Exception as error:
                final['candidate_export_failure_type']=type(error).__name__
        save(ROOT/('closure.'+str(os.getpid())+'.json'),final)
        return final
    finally:
        fcntl.flock(lock,fcntl.LOCK_UN);lock.close()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('prepare','pilots','run','status'))
    p.add_argument('--component',choices=('nldas','gauge'));a=p.parse_args()
    try:
        result=prepare() if a.action=='prepare' else state() if a.action=='status' else run(a.component,a.action=='pilots')
        print(json.dumps(result,sort_keys=True),flush=True)
    except BaseException:
        print('PROVISIONAL_HISTORY_CONTROLLER_REFUSED',file=sys.stderr)
        raise SystemExit(1) from None


if __name__=='__main__':main()
