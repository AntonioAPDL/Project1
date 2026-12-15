#!/usr/bin/env python3
"""Checkpointed finite controller for the selected NWM point-data campaign.

Local and Slurm batches have disjoint native keys. Successful returns are
independently verified before credit. Unknown batch ownership is held, never
automatically duplicated. No inference or source-acceptance mutation exists.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
from datetime import datetime,timezone
import fcntl
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shlex
import shutil
import signal
import sqlite3
import statistics
import subprocess
import sys
import time

import nwm_recovery_engine as engine
import audit_nwm_recovery as audit

ROOT=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/nwm_recovery_20261214_r01')
INPUT=Path('/home/jaguir26/project1_ucsc_phd_nwm_gauge_candidate_20261214_r02')
QUAL=Path('/home/jaguir26/project1_ucsc_phd_nwm_parallel_20261214_r01')
REMOTE='/mnt/beegfs/home/jaguir26/nwm_recovery_20261214_r01'
PYTHON='/home/jaguir26/python39/bin/python3'
SSH=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','jaguir26@hb.ucsc.edu']
SCP=['scp','-q','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10']
STOP=False


def need(ok,message):
    if not ok:raise ValueError(message)


def sha(p):return audit.sha(p)
def read(p):return json.loads(Path(p).read_bytes())
def put(p,obj):engine.atomic(p,obj)
def shell(args):return ' '.join(shlex.quote(str(x)) for x in args)
def run(args,timeout=45):return subprocess.run(args,text=True,capture_output=True,timeout=timeout,check=True).stdout.strip()
def ssh(args,timeout=45):return run(SSH+[shell(args)],timeout)


def db(root):
    c=sqlite3.connect(root/'state.sqlite',timeout=30);c.row_factory=sqlite3.Row
    c.execute('PRAGMA journal_mode=WAL');c.execute('PRAGMA synchronous=FULL');return c


def source_directory(root,config):
    name=config.get('source_directory','sources')
    need(name in ('sources','sources_r02','sources_r03'),'EXPLICIT_SOURCE_REVISION_REQUIRED')
    return root/name


def initialize(root=ROOT):
    root=Path(root);need(not root.exists(),'FRESH_CAMPAIGN_ROOT_REQUIRED')
    need(shutil.disk_usage(root.parent).free>=40*1024**3,'PRESERVE_DATA_RESERVE')
    inv=read(INPUT/'inventory.json')
    for ref in inv['inventory']:
        need(Path(ref['path']).stat().st_size==ref['bytes'] and sha(ref['path'])==ref['sha256'],'INPUT_INVENTORY_CHANGED')
    root.mkdir(mode=0o700);(root/'sources').mkdir();(root/'batches').mkdir();(root/'products').mkdir()
    names=['nwm_recovery_engine.py','audit_nwm_recovery.py','run_nwm_parallel_recovery.py','verify_nwm_candidate_release.py']
    for name in names:shutil.copyfile(Path(__file__).with_name(name),root/'sources'/name)
    c=db(root)
    c.executescript('''CREATE TABLE tasks(key TEXT PRIMARY KEY,priority INTEGER,state TEXT,attempts INTEGER DEFAULT 0,batch TEXT,record TEXT,not_before REAL DEFAULT 0,control INTEGER DEFAULT 0);
    CREATE TABLE uses(key TEXT,role TEXT,origin TEXT,target TEXT,member INTEGER,hour INTEGER);
    CREATE INDEX uses_key ON uses(key);CREATE INDEX uses_origin ON uses(role,origin);CREATE INDEX uses_target ON uses(role,target,member);
    CREATE INDEX tasks_queue ON tasks(state,priority,not_before);
    CREATE TABLE batches(id TEXT PRIMARY KEY,site TEXT,phase TEXT,level INTEGER,state TEXT,manifest TEXT,pid INTEGER,start_ticks TEXT,job TEXT,created REAL,closed REAL,report TEXT);
    CREATE TABLE events(stamp REAL,category TEXT,detail TEXT);''')
    for role,name in [('forecast','forecast_tasks.jsonl.gz'),('history','history_fill_tasks.jsonl.gz')]:
        with gzip.open(INPUT/name,'rt') as f:
            for line in f:
                row=json.loads(line);key=row['key']
                c.execute('INSERT OR IGNORE INTO tasks(key,priority,state,control) VALUES(?,?,?,?)',(key,0 if role=='forecast' else 1,'PENDING',int(int(hashlib.sha256(key.encode()).hexdigest()[:8],16)%512==0)))
                if role=='forecast':c.execute('UPDATE tasks SET priority=0 WHERE key=?',(key,))
                c.execute('INSERT INTO uses VALUES(?,?,?,?,?,?)',(key,role,row.get('origin',''),row['target'],row['member'],row['target_hour_utc']))
    c.execute('UPDATE tasks SET priority=-1 WHERE key IN (SELECT key FROM uses GROUP BY key HAVING COUNT(DISTINCT role)=2)')
    c.execute("UPDATE tasks SET priority=-2 WHERE key IN (SELECT key FROM uses WHERE role='forecast' AND origin='2021-01-23')")
    for row in c.execute("SELECT origin,MIN(key) AS key FROM uses WHERE role='forecast' GROUP BY origin").fetchall():c.execute('UPDATE tasks SET control=1 WHERE key=?',(row['key'],))
    need(c.execute('SELECT COUNT(*) FROM tasks').fetchone()[0]==197416,'EXACT_UNIQUE_DOMAIN')
    c.commit()
    config=dict(kind='nwm_parallel_campaign_v1',created_utc=engine.now(),input_inventory=dict(path=str(INPUT/'inventory.json'),sha256=sha(INPUT/'inventory.json')),
        qualification_root=str(QUAL),remote_root=REMOTE,python=PYTHON,engine_sha256=sha(root/'sources/nwm_recovery_engine.py'),
        sources={name:sha(root/'sources'/name) for name in names},max_body_bytes=512*1024**3,max_header_bytes=16*1024**3,
        max_requests=8000000,max_retained_bytes=12*1024**3,free_reserve_bytes=20*1024**3,
        campaign_seconds=72*3600,remote_retained_cap=16*1024**3,max_global_workers=64,
        stop_after_qualification=True,
        hints={'v1.2':1809384,'v2.0':1809384,'v2.1':1809122,'v2.2':1809122},
        qualification_body_prior=read(QUAL/'v12_pilot.json')['body']+read(QUAL/'v12_pilot.r02.json')['body']+65536,
        qualification_passed=False,source_adopted=False,fitting_authorized=False,model_fits_started=0)
    put(root/'campaign.json',config);seed_controls(c,root);c.close();return config


def seed_controls(c,root):
    # Reuse the retained, independently checked three controls without requests.
    old=read(INPUT/'pilot/receipt.json')
    for item in old['results']:
        key=item['selected']['key'] if 'key' in item['selected'] else item['selected']['url'].split('/national-water-model/')[1]
        if c.execute('SELECT 1 FROM tasks WHERE key=?',(key,)).fetchone() is None:continue
        p=item;s=engine.selection(key)
        point=dict(**s,native_attributes=p['native_attributes'],index=p['feature_index'],feature_id=17682474,
            packed_value=p['packed_value'],scale=p['scale_factor'],offset=p['add_offset'],value_cms=p['discharge_cms'],
            log1p_value=p['log1p_discharge'],units=p['units'])
        record=dict(key=key,status='PASS_NATIVE_POINT',point=point,parent=dict(generation=p['generation'],etag='"'+'0'*32+'"'),
            reused_evidence=dict(path=str(INPUT/'pilot/receipt.json'),sha256=sha(INPUT/'pilot/receipt.json')),
            body=0,header=0,uncertain_body=0,uncertain_header=0,requests=[],model_fits_started=0,source_adopted=False,accepted_for_model_inputs=False,fitting_authorized=False)
        # Use the actual old object ETag, never a fabricated identity.
        originals=read('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_evidence_resolution_20261210_r01/nwm/native_r01/receipt.json')['records']
        parents=originals+[old['extended_parent']]
        parent=next(r for r in parents if r['generation']==p['generation'])
        record['parent']=dict(generation=parent['generation'],etag=parent['etag'],length=parent['object_bytes'],last_modified=None)
        audit.verify_point(record)
        c.execute("UPDATE tasks SET state='COMPLETE',record=? WHERE key=?",(json.dumps(record,separators=(',',':')),key))
    # Reuse the separately captured v1.2 qualification point, accounting its
    # already spent network traffic in qualification rather than production.
    v12=read(QUAL/'v12_pilot.r02.json');audit.verify_point(v12);control=v12.pop('control')
    with gzip.open(root/'products/v12.control.jsonl.gz','xb') as f:f.write(engine.encoded(control))
    c.execute("UPDATE tasks SET state='COMPLETE',record=? WHERE key=?",(json.dumps(v12,separators=(',',':')),v12['key']))
    c.commit()


def event(c,category,detail):c.execute('INSERT INTO events VALUES(?,?,?)',(time.time(),category,json.dumps(detail)));c.commit()


def qualification_domain(c,site):
    groups=[('2019-01-01' if site=='local' else '2019-01-02','history',''),('2021-01-24','forecast','2021-01-23'),('2021-04-24','forecast','2021-04-23'),('2022-07-03','forecast','2022-07-02')]
    wanted=[]
    for target,role,origin in groups:
        member=1 if site=='local' or role=='history' else 2
        wanted.extend(r[0] for r in c.execute('SELECT key FROM uses WHERE target=? AND role=? AND origin=? AND member=? ORDER BY hour',(target,role,origin,member)))
    return wanted


def qualification_remaining(c,site):
    wanted=qualification_domain(c,site)
    return c.execute('SELECT COUNT(*) FROM tasks WHERE state!=\'COMPLETE\' AND key IN ('+','.join('?' for _ in wanted)+')',wanted).fetchone()[0]


def choose_keys(c,phase,n,site='local'):
    where="state='PENDING' AND not_before<=?"
    if phase=='qualification':
        wanted=qualification_domain(c,site)
        placeholders=','.join('?' for _ in wanted)
        return c.execute(f'SELECT * FROM tasks WHERE {where} AND key IN ({placeholders}) ORDER BY key LIMIT ?', [time.time(),*wanted,n]).fetchall()
    return c.execute(f'SELECT * FROM tasks WHERE {where} ORDER BY priority,key LIMIT ?',(time.time(),n)).fetchall()


def reserve_batch(c,root,config,site,phase,level,n):
    rows=choose_keys(c,phase,n,site)
    if not rows:return None
    batch_body=len(rows)*8*1024**2
    if phase=='qualification':
        spent=config.get('qualification_body_prior',0)+sum(json.loads(r[0])['costs']['body'] for r in c.execute("SELECT report FROM batches WHERE phase='qualification' AND state='CLOSED'"))
        reserved=sum(read(r[0])['max_body_bytes'] for r in c.execute("SELECT manifest FROM batches WHERE phase='qualification' AND state IN ('RESERVED','RUNNING','HOLD_OWNERSHIP')"))
        batch_body=min(256*1024**2,512*1024**2-spent-reserved)
        if batch_body<min(level,16,len(rows))*8*1024**2:return None
    ident=f"b{c.execute('SELECT COUNT(*) FROM batches').fetchone()[0]+1:05d}";folder=root/'batches'/ident;folder.mkdir()
    tasks=[]
    for row in rows:
        version=engine.selection(row['key'])['expected_version']
        tasks.append(dict(key=row['key'],index=config['hints'][version],control=bool(row['control']) or phase=='qualification'))
    manifest=dict(kind='nwm_point_batch_v1',batch_id=ident,site=site,tasks=tasks,workers=min(level,16),
        engine_sha256=config['engine_sha256'],deadline_epoch=config['deadline_epoch'],wall_seconds=3300,
        free_reserve_bytes=config['free_reserve_bytes'],max_body_bytes=batch_body)
    put(folder/'manifest.json',manifest)
    c.execute('INSERT INTO batches(id,site,phase,level,state,manifest,created) VALUES(?,?,?,?,?,?,?)',(ident,site,phase,level,'RESERVED',str(folder/'manifest.json'),time.time()))
    c.executemany("UPDATE tasks SET state='RUNNING',attempts=attempts+1,batch=? WHERE key=?",[(ident,t['key']) for t in tasks]);c.commit()
    return dict(id=ident,folder=folder,manifest=manifest)


def dispatch(c,root,config,b):
    ident=b['id'];folder=b['folder'];m=b['manifest']
    if m['site']=='local':
        env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'}
        out=(folder/'worker.stdout').open('ab');err=(folder/'worker.stderr').open('ab')
        process=subprocess.Popen([config['python'],'-B',str(source_directory(root,config)/'nwm_recovery_engine.py'),'batch','--manifest',str(folder/'manifest.json'),'--output',str(folder/'out')],stdout=out,stderr=err,env=env,start_new_session=True)
        out.close();err.close();ticks=Path(f'/proc/{process.pid}/stat').read_text().split()[21]
        c.execute("UPDATE batches SET state='RUNNING',pid=?,start_ticks=? WHERE id=?",(process.pid,ticks,ident));c.commit();return
    remote=config['remote_root']+'/batches/'+ident
    ssh(['mkdir','-m','700',remote]);run(SCP+[str(folder/'manifest.json'),'jaguir26@hb.ucsc.edu:'+remote+'/manifest.json'],60)
    q=shlex.quote;script='\n'.join(['#!/bin/bash',f'#SBATCH --job-name=nwm-{ident}', '#SBATCH --partition=128x24','#SBATCH --account=128x24',
        '#SBATCH --nodes=1','#SBATCH --ntasks=1',f"#SBATCH --cpus-per-task={m['workers']}",f"#SBATCH --mem={max(4,2*m['workers'])}G",'#SBATCH --time=01:00:00','#SBATCH --no-requeue','#SBATCH --mail-type=NONE',
        f'#SBATCH --chdir={remote}',f'#SBATCH --output={remote}/slurm.out',f'#SBATCH --error={remote}/slurm.err','set -euo pipefail','umask 077',
        'export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1',
        f"exec {q(config['remote_root']+'/venv/bin/python')} -I -B {q(config['remote_root']+'/sources/nwm_recovery_engine.py')} batch --manifest {q(remote+'/manifest.json')} --output {q(remote+'/out')}",''])
    (folder/'job.sbatch').write_text(script);run(SCP+[str(folder/'job.sbatch'),'jaguir26@hb.ucsc.edu:'+remote+'/job.sbatch'],60)
    # Verify exact staged source and manifest bytes using basic remote tools.
    expected=sha(folder/'manifest.json');actual=ssh(['sha256sum',remote+'/manifest.json']).split()[0];need(actual==expected,'REMOTE_MANIFEST_CHANGED')
    job=ssh(['sbatch','--parsable',remote+'/job.sbatch']);need(job.isdecimal(),'SLURM_JOB_ID')
    c.execute("UPDATE batches SET state='RUNNING',job=? WHERE id=?",(job,ident));c.commit()


def finish(c,root,b):
    folder=root/'batches'/b['id'];rows,report=audit.verify_batch(folder/'manifest.json',folder/'out');close=read(folder/'out/closeout.json')
    expected=read(folder/'manifest.json')['tasks'];attempted=set(rows)
    cooldown=0
    for key,r in rows.items():
        state='COMPLETE' if r['status']=='PASS_NATIVE_POINT' else 'HOLD'
        transient=r.get('error') and any(x in r['error'] for x in ('TRANSIENT_HTTP_','TimeoutError','ConnectionResetError','RemoteDisconnected'))
        attempts=c.execute('SELECT attempts FROM tasks WHERE key=?',(key,)).fetchone()[0]
        if state=='HOLD' and transient and attempts<3:state='PENDING'
        if transient:
            delays=[x.get('headers',{}).get('Retry-After') for x in r.get('requests',[])]
            cooldown=max(cooldown,60,*(min(3600,int(x)) for x in delays if x and x.isdecimal()))
        c.execute('UPDATE tasks SET state=?,record=?,not_before=? WHERE key=? AND batch=?',(state,json.dumps(r,separators=(',',':')),time.time()+60*2**max(0,attempts-1) if transient else 0,key,b['id']))
    for t in expected:
        if t['key'] not in attempted:c.execute("UPDATE tasks SET state='PENDING',batch=NULL,attempts=attempts-1 WHERE key=? AND batch=?",(t['key'],b['id']))
    report['retry_after_seconds']=cooldown
    report['validated_points']=close['counts']['pass_count']
    c.execute("UPDATE batches SET state='CLOSED',closed=?,report=? WHERE id=?",(time.time(),json.dumps(dict(**report,elapsed_seconds=close['elapsed_seconds'],started_epoch=close['started_epoch'],finished_epoch=close['finished_epoch'])),b['id']))
    c.commit();put(folder/'independent.json',report)


def poll(c,root,config,b,children):
    folder=root/'batches'/b['id']
    if b['site']=='local':
        if (folder/'out/closeout.json').exists():
            if b['id'] in children:children.pop(b['id']).poll()
            finish(c,root,b);return True
        try:
            fields=Path(f"/proc/{b['pid']}/stat").read_text().split();live=fields[21]==b['start_ticks'] and fields[2]!='Z'
        except OSError:live=False
        if not live:c.execute("UPDATE batches SET state='HOLD_OWNERSHIP' WHERE id=?",(b['id'],));c.commit();event(c,'INTERRUPTED_LOCAL_BATCH',dict(batch=b['id']))
        return False
    status=ssh(['sacct','-n','-P','-j',b['job'],'--format=JobID,State,ExitCode'],30)
    line=next((x for x in status.splitlines() if x.split('|')[0]==b['job']),None)
    if line is None or line.split('|')[1] in ('PENDING','RUNNING','CONFIGURING','COMPLETING','REQUEUED'):return False
    if line.split('|')[1]!='COMPLETED' or line.split('|')[2]!='0:0':
        c.execute("UPDATE batches SET state='HOLD_OWNERSHIP' WHERE id=?",(b['id'],));c.commit();event(c,'INTERRUPTED_REMOTE_BATCH',dict(batch=b['id'],status=line));return False
    remote=config['remote_root']+'/batches/'+b['id']+'/out';out=folder/'out';out.mkdir(exist_ok=True)
    names=['closeout.json','points.jsonl.gz','controls.jsonl.gz','objects.journal.jsonl','heartbeat.json','capacity.json']
    # Finite enumerated returns, no recursive archive, no private files.
    for name in names:
        target=out/name
        if target.exists():
            if name=='closeout.json':continue
            expected=read(out/'closeout.json')['files'][name]
            if target.stat().st_size==expected['bytes'] and sha(target)==expected['sha256']:continue
            raise ValueError('PREVIOUS_RETURN_IDENTITY_CHANGED')
        temporary=out/(name+'.part')
        run(SCP+['jaguir26@hb.ucsc.edu:'+remote+'/'+name,str(temporary)],180)
        if name!='closeout.json':
            expected=read(out/'closeout.json')['files'][name]
            need(temporary.stat().st_size==expected['bytes'] and sha(temporary)==expected['sha256'],'TRANSFER_HASH_MISMATCH')
        os.replace(temporary,target)
    finish(c,root,b);return True


def summary(c,root,config):
    states=dict(c.execute('SELECT state,COUNT(*) FROM tasks GROUP BY state').fetchall())
    costs={k:0 for k in ('body','header','uncertain_body','uncertain_header')};attempts=0
    for row in c.execute("SELECT report FROM batches WHERE state='CLOSED'"):
        r=json.loads(row[0]);attempts+=r['http_attempts']
        for k in costs:costs[k]+=r['costs'][k]
    completed=[]
    for row in c.execute("SELECT u.origin,COUNT(DISTINCT u.key) AS n FROM uses u JOIN tasks t USING(key) WHERE u.role='forecast' AND t.state='COMPLETE' GROUP BY u.origin"):
        total=c.execute("SELECT COUNT(*) FROM uses WHERE role='forecast' AND origin=?",(row['origin'],)).fetchone()[0]
        if row['n']==total:completed.append(row['origin'])
    bstates=dict(c.execute('SELECT state,COUNT(*) FROM batches GROUP BY state').fetchall())
    remaining=197416-states.get('COMPLETE',0)
    recent=[]
    for row in c.execute("SELECT created,closed,report FROM batches WHERE state='CLOSED' ORDER BY closed DESC LIMIT 12"):
        r=json.loads(row['report']);recent.append((row['created'],row['closed'],r.get('validated_points',r['points'])))
    rate=sum(x[2] for x in recent)/(max(x[1] for x in recent)-min(x[0] for x in recent)) if len(recent)>=3 and max(x[1] for x in recent)>min(x[0] for x in recent) else None
    from zoneinfo import ZoneInfo
    finish_time=datetime.fromtimestamp(time.time()+remaining/rate,ZoneInfo('America/Los_Angeles')).isoformat() if rate and not states.get('HOLD',0) else None
    obj=dict(kind='nwm_parallel_campaign_health_v1',utc=engine.now(),phase=config.get('phase','qualification'),states=states,
        total_unique_objects=197416,remaining_objects=remaining,complete_forecast_origins=len(completed),forecast_origins_total=51,
        batches=bstates,costs=costs,http_attempts=attempts,validated_rate_per_second=rate,eta_pacific=finish_time,
        unsettled_body_reservation_bytes=active_reservation(c),
        eta_is_provisional=bool(rate),model_fits_started=0,source_adopted=False,accepted_for_model_inputs=False)
    put(root/'health.json',obj);return obj


def active_reservation(c):
    count=0
    for row in c.execute("SELECT manifest FROM batches WHERE state IN ('RESERVED','RUNNING','HOLD_OWNERSHIP')"):
        count+=len(read(row[0])['tasks'])
    return count*8*1024**2


def stop_owned_batch(root,config,b):
    if b['site']=='local':
        try:
            fields=Path(f"/proc/{b['pid']}/stat").read_text().split()
            need(fields[21]==b['start_ticks'],'LOCAL_PROCESS_IDENTITY_CHANGED')
            if fields[2]!='Z':os.kill(b['pid'],signal.SIGTERM)
        except FileNotFoundError:pass
    else:
        observation=ssh(['squeue','-h','-j',b['job'],'-o','%u|%j|%Z'],30)
        if not observation:return
        rows=observation.splitlines();need(len(rows)==1,'SLURM_IDENTITY_AMBIGUOUS')
        need(rows[0].split('|')==['jaguir26','nwm-'+b['id'],config['remote_root']+'/batches/'+b['id']],'SLURM_OWNERSHIP_MISMATCH')
        ssh(['scancel','--',b['job']],30)


def stages(c,config,site):
    qualification=c.execute("SELECT COUNT(*) FROM batches WHERE phase='qualification' AND state!='CLOSED'").fetchone()[0]
    if not config.get('qualification_passed'):return 'qualification',4,1
    best_level=4;best_rate=0
    for level in (4,8,16,32):
        rows=c.execute("SELECT state,report FROM batches WHERE site=? AND phase='benchmark' AND level=?",(site,level)).fetchall()
        if any(r['state']=='HOLD_OWNERSHIP' for r in rows):return 'held',level,0
        closed=[json.loads(r['report']) for r in rows if r['state']=='CLOSED']
        if len(closed)<3:return 'benchmark',level,2 if level==32 else 1
        rate=sum(r.get('validated_points',r['points']) for r in closed)/(max(r['finished_epoch'] for r in closed)-min(r['started_epoch'] for r in closed))
        if rate>=1.15*best_rate:best_level=level;best_rate=rate
    return 'production',best_level,2 if best_level==32 else 1


def controller(root=ROOT):
    global STOP
    root=Path(root);lock=(root/'controller.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    config=read(root/'campaign.json');c=db(root)
    for name,expected in config['sources'].items():need(sha(source_directory(root,config)/name)==expected,'FROZEN_SOURCE_CHANGED')
    if 'deadline_epoch' not in config:config.update(deadline_epoch=time.time()+config['campaign_seconds'],phase='qualification');put(root/'campaign.json',config)
    signal.signal(signal.SIGTERM,lambda *_:globals().__setitem__('STOP',True))
    # Existing remote software was qualified on Slurm; stage only explicit public code.
    remote_available=True;remote_retry=0
    try:
        software=json.loads(ssh(['cat',config['remote_root']+'/software.json']));need(software['status']=='PASS_SLURM_NWM_SOFTWARE','REMOTE_ENVIRONMENT_NOT_QUALIFIED')
        ssh(['mkdir','-p',config['remote_root']+'/sources',config['remote_root']+'/batches'])
        run(SCP+[str(source_directory(root,config)/'nwm_recovery_engine.py'),'jaguir26@hb.ucsc.edu:'+config['remote_root']+'/sources/nwm_recovery_engine.py'],60)
        need(ssh(['sha256sum',config['remote_root']+'/sources/nwm_recovery_engine.py']).split()[0]==config['engine_sha256'],'REMOTE_ENGINE_IDENTITY')
    except subprocess.SubprocessError as exc:
        if not config['qualification_passed']:raise
        remote_available=False;remote_retry=time.time()+300;event(c,'QUALIFIED_REMOTE_TEMPORARILY_UNAVAILABLE',dict(error=type(exc).__name__))
    put(root/'controller.identity.json',dict(pid=os.getpid(),start_ticks=Path(f'/proc/{os.getpid()}/stat').read_text().split()[21],source_sha256=sha(__file__),started_utc=engine.now()))
    children={};last_status=0;last_reduce=0
    while time.time()<config['deadline_epoch'] and not STOP:
        active=c.execute("SELECT * FROM batches WHERE state='RUNNING'").fetchall()
        for b in active:
            if b['site']=='hummingbird' and not remote_available:continue
            try:poll(c,root,config,b,children)
            except Exception as exc:
                event(c,'POLL_OR_RETURN_HOLD',dict(batch=b['id'],error=type(exc).__name__+': '+str(exc)[:240]))
                if b['site']=='hummingbird' and isinstance(exc,subprocess.SubprocessError):remote_available=False;remote_retry=time.time()+300
        if not remote_available and time.time()>=remote_retry:
            try:remote_available=ssh(['sha256sum',config['remote_root']+'/sources/nwm_recovery_engine.py']).split()[0]==config['engine_sha256']
            except subprocess.SubprocessError:pass
            remote_retry=time.time()+300
        if not config['qualification_passed']:
            qualrows=c.execute("SELECT * FROM batches WHERE phase='qualification' AND state='CLOSED'").fetchall()
            sites={r['site'] for r in qualrows}
            if any(r['state']=='HOLD_OWNERSHIP' for r in c.execute("SELECT state FROM batches WHERE phase='qualification'")):
                config['phase']='HOLD_QUALIFICATION_OWNERSHIP';put(root/'campaign.json',config);break
            if sites=={'local','hummingbird'} and qualification_remaining(c,'local')==qualification_remaining(c,'hummingbird')==0:
                failed=sum(json.loads(r['report'])['points'] for r in qualrows)==0 or c.execute("SELECT COUNT(*) FROM tasks WHERE state='HOLD'").fetchone()[0]>0
                if failed:config['phase']='HOLD_QUALIFICATION';put(root/'campaign.json',config);break
                config['qualification_passed']=True;config['phase']='benchmark';put(root/'campaign.json',config)
                if config.get('stop_after_qualification'):
                    config['phase']='QUALIFICATION_COMPLETE_READY_FOR_BENCHMARK';put(root/'campaign.json',config);break
        health=summary(c,root,config)
        if health['costs']['body']+active_reservation(c)>=config['max_body_bytes'] or health['costs']['header']>=config['max_header_bytes'] or health['http_attempts']>=config['max_requests']:
            config['phase']='HOLD_CAMPAIGN_BUDGET';put(root/'campaign.json',config);break
        cooldown_until=max([0]+[r['closed']+json.loads(r['report']).get('retry_after_seconds',0) for r in c.execute("SELECT closed,report FROM batches WHERE state='CLOSED' ORDER BY closed DESC LIMIT 8")])
        if not config['qualification_passed']:
            spent=config.get('qualification_body_prior',0)+sum(json.loads(r[0])['costs']['body'] for r in c.execute("SELECT report FROM batches WHERE phase='qualification' AND state='CLOSED'"))
            if spent>=512*1024**2:config['phase']='HOLD_QUALIFICATION_BUDGET';put(root/'campaign.json',config);break
        for site in (() if time.time()<cooldown_until else ('local','hummingbird')):
            if site=='hummingbird' and not remote_available:continue
            phase,level,slots=stages(c,config,site)
            running=c.execute("SELECT COUNT(*) FROM batches WHERE site=? AND state IN ('RESERVED','RUNNING')",(site,)).fetchone()[0]
            for _ in range(max(0,slots-running)):
                if time.time()>config['deadline_epoch']-600:break
                if site=='hummingbird':
                    try:account_queue=ssh(['squeue','-h','-u','jaguir26','-t','R,CG,CF','-o','%C'],30)
                    except subprocess.SubprocessError as exc:
                        remote_available=False;remote_retry=time.time()+300
                        event(c,'SCHEDULER_UNAVAILABLE_LOCAL_CONTINUES',dict(error=type(exc).__name__))
                        break
                    if sum(int(x) for x in account_queue.split() if x.isdecimal())+min(level,16)>72:break
                if phase=='qualification':
                    # Split the fixed qualification domain, so both sites prove
                    # real compute-node HTTP without downloading the same keys.
                    n=128
                elif phase=='benchmark':
                    count=c.execute("SELECT COUNT(*) FROM batches WHERE site=? AND phase='benchmark' AND level=?",(site,level)).fetchone()[0]
                    if count>=3:break
                    n=256
                elif phase=='production':n=1024;config['phase']='production'
                else:break
                n=min(n,c.execute("SELECT COUNT(*) FROM tasks WHERE state='PENDING' AND not_before<=?",(time.time(),)).fetchone()[0])
                if n==0:break
                if health['costs']['body']+active_reservation(c)+n*8*1024**2>config['max_body_bytes']:break
                active_parents=active_reservation(c)//(8*1024**2)
                if health['costs']['header']+(active_parents+n)*128*16384>config['max_header_bytes'] or health['http_attempts']+(active_parents+n)*128>config['max_requests']:break
                b=reserve_batch(c,root,config,site,phase,level,n)
                if b is None:break
                try:dispatch(c,root,config,b)
                except Exception as exc:
                    # A submission timeout may have started a job: keep exact
                    # batch ownership held rather than duplicate it elsewhere.
                    c.execute("UPDATE batches SET state='HOLD_OWNERSHIP' WHERE id=?",(b['id'],));c.commit();event(c,'DISPATCH_OWNERSHIP_HOLD',dict(batch=b['id'],error=str(exc)[:300]))
        if time.time()-last_status>60:
            put(root/'campaign.json',config);summary(c,root,config);last_status=time.time()
        if time.time()-last_reduce>300:
            retained=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
            need(retained<config['max_retained_bytes'] and shutil.disk_usage(root).free>config['free_reserve_bytes'],'CAMPAIGN_STORAGE_CAP')
            try:
                remote_kib=int(ssh(['du','-sk',config['remote_root']+'/batches'],60).split()[0])
                need(remote_kib*1024<config['remote_retained_cap'],'REMOTE_RETENTION_CAP')
            except subprocess.SubprocessError as exc:event(c,'REMOTE_CAPACITY_OBSERVATION_UNAVAILABLE',dict(error=type(exc).__name__))
            reduce_products(c,root,partial=True);last_reduce=time.time()
        pending=c.execute("SELECT COUNT(*) FROM tasks WHERE state IN ('PENDING','RUNNING')").fetchone()[0]
        if pending==0:break
        if c.execute("SELECT COUNT(*) FROM tasks WHERE state='PENDING'").fetchone()[0]==0 and c.execute("SELECT COUNT(*) FROM batches WHERE state='RUNNING'").fetchone()[0]==0:break
        time.sleep(10)
    # Close already issued batches before publishing the campaign closeout.
    drain_deadline=time.monotonic()+180
    while c.execute("SELECT COUNT(*) FROM batches WHERE state='RUNNING'").fetchone()[0] and time.monotonic()<drain_deadline:
        for b in c.execute("SELECT * FROM batches WHERE state='RUNNING'").fetchall():
            try:poll(c,root,config,b,children)
            except Exception as exc:event(c,'DRAIN_OBSERVATION_HOLD',dict(batch=b['id'],error=type(exc).__name__))
        time.sleep(5)
    for b in c.execute("SELECT * FROM batches WHERE state='RUNNING'").fetchall():
        try:stop_owned_batch(root,config,b)
        except Exception as exc:event(c,'CLEANUP_OWNERSHIP_HOLD',dict(batch=b['id'],error=type(exc).__name__))
        c.execute("UPDATE batches SET state='HOLD_OWNERSHIP' WHERE id=?",(b['id'],));c.commit()
    health=summary(c,root,config);reduce_products(c,root,partial=False)
    config['phase']='COMPLETE_NUMERICAL_SOURCE_HELD' if health['states'].get('COMPLETE',0)==197416 else config['phase'] if config['phase'].startswith(('HOLD','QUALIFICATION_COMPLETE')) else 'CLOSED_PARTIAL'
    put(root/'campaign.json',config);put(root/'closeout.json',dict(status=config['phase'],health=summary(c,root,config),utc=engine.now(),model_fits_started=0,source_adopted=False))


def reduce_products(c,root,partial):
    import csv
    expected=defaultdict(int);sums=defaultdict(float);present=defaultdict(int)
    for u in c.execute('SELECT role,origin,target,member,COUNT(*) AS n FROM uses GROUP BY role,origin,target,member'):
        expected[(u['role'],u['origin'],u['target'],u['member'])]=u['n']
    for u in c.execute("SELECT u.role,u.origin,u.target,u.member,t.record FROM uses u JOIN tasks t USING(key) WHERE t.state='COMPLETE' ORDER BY u.role,u.origin,u.target,u.member,u.hour"):
        g=(u['role'],u['origin'],u['target'],u['member']);sums[g]+=json.loads(u['record'])['point']['value_cms'];present[g]+=1
    forecast=[];history=defaultdict(list);history_expected=defaultdict(int)
    for g,n in expected.items():
        role,origin,target,member=g
        if role=='history':history_expected[target]+=1
        if present[g]!=n:continue
        value=sums[g]/n
        if role=='forecast':forecast.append(dict(origin=origin,date=target,member=member,value_cms=value,log1p_value=math.log1p(value),native_samples=n,feature_id=17682474))
        else:history[target].append(value)
    history_rows=[dict(date=day,value_cms=sum(values)/len(values),log1p_value=math.log1p(sum(values)/len(values)),members=len(values),feature_id=17682474) for day,values in sorted(history.items()) if len(values)==history_expected[day]]
    for name,rows,fields in [('forecast_daily.csv',forecast,['origin','date','member','value_cms','log1p_value','native_samples','feature_id']),('history_fill_daily.csv',history_rows,['date','value_cms','log1p_value','members','feature_id'])]:
        p=root/'products'/name;tmp=p.with_suffix('.new')
        with tmp.open('w') as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
        os.replace(tmp,p)
    by_origin=defaultdict(list)
    for row in forecast:by_origin[row['origin']].append(row)
    complete_origins=[]
    for origin,rows in sorted(by_origin.items()):
        if len(rows)!=56:continue
        dates=sorted({r['date'] for r in rows});need(len(dates)==8 and {(r['date'],r['member']) for r in rows}=={(d,m) for d in dates for m in range(1,8)},'COMPLETE_MATRIX_DOMAIN')
        target=root/'products'/('origin='+origin);target.mkdir(exist_ok=True)
        values={(r['date'],r['member']):r['value_cms'] for r in rows}
        for name,fn in [('nwm_members_cms.csv',lambda x:x),('nwm_members_log1p.csv',math.log1p)]:
            p=target/name;temporary=p.with_suffix('.new')
            with temporary.open('w') as f:
                w=csv.writer(f);w.writerow(['date']+[f'member_{i}' for i in range(1,8)])
                for day in dates:w.writerow([day]+[fn(values[(day,m)]) for m in range(1,8)])
            os.replace(temporary,p)
        complete_origins.append(origin)
    if len(history_rows)==1455:
        fills={r['date']:r['value_cms'] for r in history_rows}
        registration=read('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/calibration_preparation_20261207_r01/inputs/history_registration.json')
        components=defaultdict(list)
        for origin,view in registration['origins'].items():components[view['policies']['version_matched_synthetic']['nwm_component']].append(origin)
        refs=[]
        for name,origins in sorted(components.items()):
            base=registration['components'][name];need(sha(base['path'])==base['sha256'],'PRESERVED_RETROSPECTIVE_COMPONENT_CHANGED')
            p=root/'products'/(name+'.candidate.csv');temporary=p.with_suffix('.new')
            with Path(base['path']).open() as source,temporary.open('w') as f:
                w=csv.DictWriter(f,fieldnames=['date','value','source_id','feature_id']);w.writeheader()
                for row in csv.DictReader(source):
                    if not ('1993-01-01'<=row['date']<=max(origins)):continue
                    value=fills[row['date']] if 'forecast' in row['source_id'] else float(row['value'])
                    w.writerow(dict(date=row['date'],value=value,source_id=row['source_id']+'_reach17682474_candidate' if 'forecast' in row['source_id'] else row['source_id'],feature_id=17682474))
            os.replace(temporary,p);refs.append(dict(component=name,path=str(p),sha256=sha(p),base=base))
        put(root/'products/history_candidate_overlay.json',dict(kind='nwm_reach_specific_history_overlay_v1',components=refs,source_adopted=False,accepted_for_model_inputs=False,fitting_authorized=False))
    put(root/'products/status.json',dict(complete_forecast_member_days=len(forecast),required_forecast_member_days=2856,
        complete_forecast_origins=len(complete_origins),complete_history_fill_days=len(history_rows),required_history_fill_days=1455,partial=partial,
        source_adopted=False,fitting_authorized=False,model_fits_started=0))


def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['initialize','run','health']);p.add_argument('--root',type=Path,default=ROOT);a=p.parse_args()
    if a.mode=='initialize':print(json.dumps(initialize(a.root)))
    elif a.mode=='run':
        try:controller(a.root)
        except BaseException as exc:
            put(a.root/'controller.fatal.json',dict(status='HOLD_CONTROLLER_EXCEPTION',error=type(exc).__name__+': '+str(exc)[:500],utc=engine.now(),automatic_reassignment=False,model_fits_started=0))
            raise
    else:
        c=db(a.root);print(json.dumps(summary(c,a.root,read(a.root/'campaign.json'))))


if __name__=='__main__':main()
