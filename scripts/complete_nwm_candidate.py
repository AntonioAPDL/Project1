#!/usr/bin/env python3
"""Recover only the closed campaign's 169 exceptions; preserve the parent.

New requests run locally with four workers. All new native blocks are kept.
The original 197,247 successes and 213 batch receipts are referenced once.
Unknown in-progress ownership is never retried by a second invocation.
"""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import time

import nwm_recovery_engine as engine
import audit_nwm_recovery as audit
import nwm_candidate_checkpoint as checkpoint
import run_nwm_parallel_recovery as products
import verify_nwm_candidate_release as final_audit

DEFAULT_ROOT=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/nwm_completion_20261215_r01')
PARENT=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/nwm_recovery_20261214_r01')
GIB=1024**3


def need(ok,message):
    if not ok:raise ValueError(message)


def ref(path):
    path=Path(path).resolve();return dict(path=str(path),bytes=path.stat().st_size,sha256=audit.sha(path))


def read(path):return json.loads(Path(path).read_bytes())
def save(path,value):engine.atomic(path,value);return value


def reviewed_tasks(parent,evidence):
    c=sqlite3.connect((parent/'state.sqlite').as_uri()+'?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    need(c.execute("SELECT COUNT(*) FROM batches WHERE state!='CLOSED'").fetchone()[0]==0,'PARENT_NOT_CLOSED')
    rows=c.execute("SELECT * FROM tasks WHERE state='HOLD' ORDER BY key").fetchall()
    need(len(rows)==169 and c.execute("SELECT COUNT(*) FROM tasks WHERE state='COMPLETE'").fetchone()[0]==197247,
        'EXACT_REVIEWED_PARENT_COUNTS')
    tasks=[]
    for row in rows:
        old=json.loads(row['record']);s=engine.selection(row['key'])
        task=dict(key=row['key'],index=1809122,control=True)
        if old['error']=='ValueError: NATIVE_VERSION_CONFIGURATION_MISMATCH':
            need(s['issue_utc']=='2022-06-01T12:00:00+00:00' and s['valid_utc'].startswith('2022-06-02T')
                and old['parent'] is not None,'ONLY_REVIEWED_NATIVE_EXCEPTION')
            task['pinned_parent']=old['parent']
            task['native_version_exception']=dict(kind='nwm_pinned_native_edition_candidate_v1',key=row['key'],
                calendar_version='v2.1',native_version='v2.2',parent=old['parent'],evidence=evidence,
                scientific_acceptance=False)
        else:
            need(row['key']=='nwm.20220511/medium_range_mem7/nwm.t12z.medium_range.channel_rt_7.f103.conus.nc'
                and 'handshake operation timed out' in old['error'],'ONLY_REVIEWED_TIMEOUT')
        tasks.append(task)
    c.close();return tasks


def transient(record):
    text=record.get('error') or ''
    return any(s in text for s in ('timed out','TimeoutError','TRANSIENT_HTTP_','RemoteDisconnected','ConnectionResetError'))


def adopt_closed_replay(root):
    """Explicit offline recovery of the first all-control batch, without requests."""
    with (Path(root)/'targeted.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return _adopt_closed_replay(root)


def _adopt_closed_replay(root):
    root=Path(root)
    witness=read(root/'inflight.json')
    need(not Path('/proc/'+str(witness['pid'])).exists(),'RECOVERY_PROCESS_STILL_EXISTS')
    need(witness['batch_id']=='fix001' and len(list((root/'batches').iterdir()))==1,
        'EXACT_CLOSED_BATCH_RECOVERY_SCOPE')
    plan=read(root/'execution.plan.json')
    for reference in plan['source_files'].values():checkpoint.checked(reference)
    checkpoint.checked(plan['parent_checkpoint'])
    folder=root/'batches/fix001'
    manifest=read(folder/'manifest.json');close=read(folder/'out/closeout.json')
    need({t['key'] for t in manifest['tasks']}=={t['key'] for t in plan['tasks']}
        and len(manifest['tasks'])==169 and close['counts']['pass_count']==169
        and close['counts']['hold_count']==0 and close['counts']['started']==169,
        'COMPLETE_CLOSED_BATCH_REQUIRED')
    rows,report=audit.verify_batch(folder/'manifest.json',folder/'out')
    need(len(rows)==report['native_controls']==169 and all(r['status']=='PASS_NATIVE_POINT' for r in rows.values()),
        'ALL_NEW_NATIVE_CONTROLS_REQUIRED')
    delta=sqlite3.connect(root/'state.delta.sqlite')
    need(delta.execute("SELECT COUNT(*) FROM tasks WHERE state='HOLD'").fetchone()[0]==169
        and delta.execute('SELECT COUNT(*) FROM batches').fetchone()[0]==0,'UNMODIFIED_DELTA_REQUIRED')
    for key,r in rows.items():
        delta.execute("UPDATE tasks SET state='COMPLETE',record=?,batch='fix001',attempts=attempts+1 WHERE key=?",
            (json.dumps(r,separators=(',',':')),key))
    delta.execute('INSERT INTO batches(id,site,phase,level,state,manifest,created,closed,report) VALUES(?,?,?,?,?,?,?,?,?)',
        ('fix001','local','targeted_completion',4,'CLOSED',str(folder/'manifest.json'),close['started_epoch'],close['finished_epoch'],json.dumps(report)))
    delta.commit();delta.close()
    save(root/'closed_batch_replay.json',dict(status='PASS_OFFLINE_ALL_CONTROL_REPLAY',report=report,
        executing_auditor=ref(Path(audit.__file__)),original_engine_sha256=manifest['engine_sha256'],
        control_decompressed_limit_bytes=169*12*1024**2,per_control_line_limit_bytes=20*1024**2,
        network_requests_here=0,source_adopted=False,fitting_authorized=False,model_fits_started=0))
    (root/'inflight.json').rename(root/'inflight.closed.json')


def run(root):
    root=Path(root);root.mkdir(mode=0o700,exist_ok=True)
    lock=(root/'targeted.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if (root/'completion.json').exists():return read(root/'completion.json')
    need(not (root/'inflight.json').exists(),'UNKNOWN_PREVIOUS_EXECUTION_OWNERSHIP')
    need(shutil.disk_usage(root).free>=22*GIB,'PRESERVE_DATA_RESERVE')
    evidence=ref(root/'diagnosis.metadata.json');meta=read(evidence['path'])
    need(meta['attributes']['NWM_version_number']=='v2.2' and meta['attributes']['model_configuration']=='medium_range'
        and meta['attributes']['model_output_type']=='channel_rt','NATIVE_DIAGNOSIS_REQUIRED')
    tasks=reviewed_tasks(PARENT,evidence);by_key={t['key']:t for t in tasks}
    if not (root/'execution.plan.json').exists():
        original=sqlite3.connect((PARENT/'state.sqlite').as_uri()+'?mode=ro',uri=True)
        original.row_factory=sqlite3.Row
        delta=sqlite3.connect(root/'state.delta.sqlite')
        for name in ('tasks','batches'):
            delta.execute(original.execute('SELECT sql FROM sqlite_master WHERE name=?',(name,)).fetchone()[0])
        rows=original.execute("SELECT * FROM tasks WHERE state='HOLD' ORDER BY key").fetchall()
        delta.executemany('INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?)',[tuple(r) for r in rows])
        delta.commit();delta.close();original.close()
        save(root/'execution.plan.json',dict(kind='targeted_nwm_completion_plan_v1',parent_checkpoint=ref(PARENT/'state.sqlite'),
            parent_closeout=ref(PARENT/'closeout.json'),parent_independent=ref(PARENT/'independent.final.json'),
            deadline_epoch=time.time()+6*3600,workers=4,tasks=tasks,max_body_bytes=4*GIB,
            max_header_bytes=GIB,max_requests=100000,max_retained_bytes=2*GIB,
            source_files={n:ref(Path(__file__).with_name(n)) for n in
                ('complete_nwm_candidate.py','nwm_recovery_engine.py','audit_nwm_recovery.py','nwm_candidate_checkpoint.py',
                 'run_nwm_parallel_recovery.py','verify_nwm_candidate_release.py')},
            source_adopted=False,fitting_authorized=False,model_fits_started=0))
    plan=read(root/'execution.plan.json')
    for reference in plan['source_files'].values():checkpoint.checked(reference)
    checkpoint.checked(plan['parent_checkpoint']);checkpoint.checked(plan['parent_closeout'])
    delta=sqlite3.connect(root/'state.delta.sqlite');delta.row_factory=sqlite3.Row
    used=dict(body=read(root/'diagnosis.native.json')['body'],header=read(root/'diagnosis.native.json')['header'],
        requests=len(read(root/'diagnosis.native.json')['requests']))
    pending=list(tasks);attempts={k:0 for k in by_key};receipts=[]
    # Each completed batch is retained; restart replays it instead of requesting it.
    batch_root=root/'batches';batch_root.mkdir(exist_ok=True)
    for batch_dir in sorted(batch_root.iterdir()):
        need((batch_dir/'out/closeout.json').exists(),'UNSETTLED_BATCH_REQUIRES_MANUAL_REVIEW')
        rows,report=audit.verify_batch(batch_dir/'manifest.json',batch_dir/'out')
        for r in rows.values():
            attempts[r['key']]+=1
            for k in ('body','header'):used[k]+=r[k]
            used['requests']+=len(r['requests'])
        receipts.append(report)
    for row in delta.execute('SELECT key,state FROM tasks'):
        if row['state']=='COMPLETE':pending=[t for t in pending if t['key']!=row['key']]
    while pending:
        need(time.time()<plan['deadline_epoch']-130,'FINITE_COMPLETION_DEADLINE')
        need(shutil.disk_usage(root).free>=20*GIB,'PRESERVE_DATA_RESERVE')
        need(used['body']+len(pending)*8*1024**2<=plan['max_body_bytes']
            and used['header']+len(pending)*128*16384<=plan['max_header_bytes']
            and used['requests']+len(pending)*128<=plan['max_requests'],'TARGETED_COST_BOUNDS')
        need(all(attempts[t['key']]<3 for t in pending),'BOUNDED_ATTEMPTS_EXHAUSTED')
        ident='fix%03d'%(len(receipts)+1);folder=batch_root/ident;folder.mkdir()
        manifest=dict(kind='nwm_point_batch_v1',batch_id=ident,site='local',tasks=pending,workers=4,
            engine_sha256=audit.sha(Path(engine.__file__)),deadline_epoch=plan['deadline_epoch'],wall_seconds=3600,
            free_reserve_bytes=20*GIB,max_body_bytes=len(pending)*8*1024**2)
        save(folder/'manifest.json',manifest)
        save(root/'inflight.json',dict(batch_id=ident,pid=__import__('os').getpid(),source=ref(Path(__file__)),utc=engine.now()))
        close=engine.batch(folder/'manifest.json',folder/'out')
        rows,report=audit.verify_batch(folder/'manifest.json',folder/'out')
        next_pending=[]
        for task in pending:
            key=task['key'];r=rows.get(key)
            if r is None:next_pending.append(task);continue
            attempts[key]+=1
            for k in ('body','header'):used[k]+=r[k]
            used['requests']+=len(r['requests'])
            if r['status']=='PASS_NATIVE_POINT':
                delta.execute("UPDATE tasks SET state='COMPLETE',record=?,batch=?,attempts=attempts+1 WHERE key=?",
                    (json.dumps(r,separators=(',',':')),ident,key))
            elif transient(r) and attempts[key]<3:next_pending.append(task)
            else:raise ValueError('UNRESOLVED_TARGETED_POINT: '+key+' '+r.get('error',''))
        delta.execute('INSERT INTO batches(id,site,phase,level,state,manifest,created,closed,report) VALUES(?,?,?,?,?,?,?,?,?)',
            (ident,'local','targeted_completion',4,'CLOSED',str(folder/'manifest.json'),close['started_epoch'],close['finished_epoch'],json.dumps(report)))
        delta.commit();receipts.append(report);pending=next_pending
        (root/'inflight.json').unlink()
        save(root/'health.json',dict(phase='TARGETED_RECOVERY' if pending else 'NUMERICAL_REDUCTION',
            recovered=169-len(pending),remaining=len(pending),costs=used,utc=engine.now(),model_fits_started=0))
    delta.close()
    save(root/'candidate.delta.json',dict(kind='nwm_closed_campaign_correction_v1',parent_checkpoint=plan['parent_checkpoint'],
        delta_checkpoint=ref(root/'state.delta.sqlite'),replacement_keys=sorted(by_key),source_adopted=False,fitting_authorized=False))
    parent_config=read(PARENT/'campaign.json')
    save(root/'campaign.json',dict(parent_config,phase='TARGETED_COMPLETE',parent_campaign=str(PARENT),
        new_request_costs=used,old_campaign_costs=read(PARENT/'health.json')['costs']))
    (root/'products').mkdir(exist_ok=True)
    c=checkpoint.connect(root);products.reduce_products(c,root,partial=False);c.close()
    save(root/'health.json',dict(phase='INDEPENDENT_FINAL_READBACK',recovered=169,remaining=0,costs=used,utc=engine.now(),model_fits_started=0))
    independent=final_audit.verify(root);need(independent['status']=='PASS_COMPLETE_NUMERICAL_CANDIDATE_SOURCE_HELD','COMPLETE_INDEPENDENT_READBACK_REQUIRED')
    save(root/'independent.final.json',independent)
    need(sum(p.stat().st_size for p in root.rglob('*') if p.is_file())<=plan['max_retained_bytes'],'TARGETED_RETENTION_CAP')
    result=dict(status='COMPLETE_NUMERICAL_CANDIDATE_SOURCE_HELD',recovered_objects=169,
        reused_original_objects=197247,independent=ref(root/'independent.final.json'),
        delta=ref(root/'candidate.delta.json'),new_costs=used,original_campaign_preserved=True,
        source_adopted=False,fitting_authorized=False,model_fits_started=0,finished_utc=engine.now())
    save(root/'completion.json',result);save(root/'health.json',result);return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=DEFAULT_ROOT)
    p.add_argument('--adopt-closed-replay',action='store_true');args=p.parse_args()
    try:
        if args.adopt_closed_replay:adopt_closed_replay(args.root)
        print(json.dumps(run(args.root),sort_keys=True))
    except Exception as e:
        save(args.root/'failure.json',dict(status='HOLD',error=type(e).__name__+': '+str(e),model_fits_started=0))
        raise
