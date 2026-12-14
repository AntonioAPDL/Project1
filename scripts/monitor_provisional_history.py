#!/usr/bin/env python3
"""Finite read-only campaign monitor and independent final replay; no requests."""
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import time

import provisional_history_controller as controller

ROOT=controller.ROOT
OUT=controller.CONTROL/'provisional_history_20261214_r01'


def publish(path,value):
    raw=controller.runtime.canonical(value)
    controller.runtime.need(len(raw)<=4*1024**2,'Monitor record exceeded bound')
    temporary=path.with_suffix('.pending')
    with temporary.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.replace(temporary,path)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def alive(witness):
    p=controller.runtime.owned._proc(witness['pid'])
    return p is not None and p['state'] not in ('Z','X') and all(
        p[k]==witness[k] for k in ('pid','start_ticks','pgid'))


def replay():
    prep=controller.read(controller.PREPARATION);rows=[];cost={k:0 for k in controller.independent.KEYS}
    for item in controller.read(ROOT/'schedule.json')['items']:
        closed=ROOT/(item['id']+'.closeout.json')
        if not closed.exists():continue
        expected=controller.read(closed)
        try:
            actual=controller.independent.verify(ROOT/item['id'],item['component'],item['selection'],prep)
            controller.runtime.need(all(actual[k]==expected[k] for k in ('status','costs','daily',
                'native_references','boundaries','issues')),'Saved closeout differs from independent replay')
            for k in cost:cost[k]+=actual['costs'][k]
            rows.append(dict(id=item['id'],status='PASS',candidate_status=actual['status'],days=len(actual['daily'])))
        except Exception as error:
            rows.append(dict(id=item['id'],status='HOLD',failure_type=type(error).__name__))
    catalogs=[]
    for p in ROOT.glob('candidate.catalog.*.json'):
        c=controller.read(p)
        for ref in c['outputs'].values():
            path=Path(ref['path']);raw=path.read_bytes()
            controller.runtime.need(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],
                 'Candidate shared table changed')
            fd=os.open(path,os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
        catalogs.append(dict(path=str(p),weather_days=c['weather_days'],gauge_query_days=c['gauge_query_days'],
            gauge_numerically_complete_days=c['gauge_numerically_complete_days'],origin_views=len(c['origin_views']),
            boundary_conflicts=c['adjacent_captured_gauge_boundary_conflicts']))
    state=controller.state()
    return dict(kind='provisional_history_final_independent_replay_v1',observed_utc=controller.now(),
        status='PASS' if rows and all(x['status']=='PASS' for x in rows) else 'HOLD',
        collection_complete=state['completed_units']==state['total_units'],
        replayed_batches=len(rows),batch_results=rows,costs=cost,shared_catalogs=catalogs,
        progress=state,provider_requests_here=0,**controller.FLAGS)


def main():
    OUT.mkdir(mode=0o700)
    witness=controller.read(ROOT/'background.launch.json')['wrapper']
    expiry=datetime.fromisoformat(controller.read(ROOT/'permission.json')['expires_utc'])
    controller.save(OUT/'monitor.launch.json',dict(started_utc=controller.now(),
        monitor=controller.runtime.owned._proc(os.getpid()),watched_wrapper=witness,
        source=controller.runtime.owned.identity(Path(__file__).resolve()),**controller.FLAGS))
    while True:
        running=alive(witness);state=controller.state()
        publish(OUT/'health.latest.json',dict(controller_running=running,progress=state,
            observed_utc=controller.now(),provider_requests_here=0,**controller.FLAGS))
        if not running:break
        if datetime.now(timezone.utc)>=expiry:
            controller.save(OUT/'monitor.expired.json',dict(status='MONITOR_LIFETIME_EXPIRED',**controller.FLAGS))
            return
        time.sleep(30)
    try:result=replay()
    except BaseException as error:
        result=dict(status='HOLD',failure_type=type(error).__name__,observed_utc=controller.now(),**controller.FLAGS)
    controller.save(OUT/'independent.final.json',result)


if __name__=='__main__':main()
