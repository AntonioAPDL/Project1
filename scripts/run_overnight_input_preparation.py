#!/usr/bin/env python3
"""Finite source-preparation supervisor; no fits, adoption or existing job control.

Only root-bound new packet children can be launched. Existing collectors are
observed, never signalled or restarted. Historical metadata uses its unchanged
qualified worker and a new post-settlement authority, not a reset waiter.
"""
from __future__ import annotations
import argparse
import csv
from datetime import datetime, timezone
import fcntl
import hashlib
import gzip
import importlib.util
import json
import io
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import time

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT=BASE/'overnight_input_preparation_20261210_r01'
COMMON=BASE/'common_input_release_20261209_r01'
OLD_META=COMMON/'qualification_implementation_r01/rolling_gefs_metadata'
OLD_AUTH=OLD_META/'deferred_authorization.r03.json'
FINAL=datetime(2026,12,11,20,tzinfo=timezone.utc)
REVIEW=datetime(2026,12,11,16,tzinfo=timezone.utc)
FLAGS=dict(source_adopted=False,input_release_promoted=False,model_fits_started=0,
           fitting_authorized=False,article_changed=False,reference_fits_modified=False,
           existing_controllers_changed=False,existing_processes_signalled=0,
           automatic_restarts=0)
_RESOURCE_CACHE={}

def require(ok, reason):
    if not ok: raise ValueError(reason)

def now():return datetime.now(timezone.utc)
def aware(value):
    value=datetime.fromisoformat(value.replace('Z','+00:00'))
    require(value.tzinfo is not None,'Timezone-aware deadline required')
    return value
def read(path):return json.loads(Path(path).read_bytes())
def identity(path):
    path=Path(path);require(path.is_file() and not path.is_symlink(),'Bound regular file required')
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for raw in iter(lambda:stream.read(65536),b''):digest.update(raw)
    return dict(path=str(path.resolve()),bytes=path.stat().st_size,sha256=digest.hexdigest())
def checked(ref):
    require(identity(ref['path'])==ref,'Bound source/evidence changed')
    return Path(ref['path'])
def load(path, name):
    spec=importlib.util.spec_from_file_location(name,path);result=importlib.util.module_from_spec(spec)
    sys.modules[name]=result;spec.loader.exec_module(result);return result
def save(path,value,*,replace=False,maximum=16384):
    path=Path(path);raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    require(len(raw)<=maximum,'Bounded report limit exceeded')
    if ROOT in path.parents and not any((ROOT/child) in path.parents for child in ('nwm_headers_r01','usgs_month_r01')):
        used=sum(p.stat().st_size for p in ROOT.rglob('*') if p.is_file() and
            not any((ROOT/child) in p.parents for child in ('nwm_headers_r01','usgs_month_r01')))
        require(used+len(raw)<=512*1024,'New stage512KiB local source/report ceiling reached')
    target=path.with_name(path.name+'.pending') if replace else path
    with target.open('xb') as out:out.write(raw);out.flush();os.fsync(out.fileno())
    if replace:target.replace(path)
    return identity(path)
def alive(pid, source):
    try:return str(source).encode() in (Path('/proc')/str(pid)/'cmdline').read_bytes().split(b'\0')
    except FileNotFoundError:return False

def validate(path):
    a=read(path)
    require(a['kind']=='overnight_input_preparation_authorization_v1' and a['root_review_approved'] is True,
            'Exact root-reviewed preparation authority required')
    require(a['runtime']==str(ROOT) and a['source']==identity(__file__),'Fixed runtime/source required')
    require(aware(a['until_utc'])==FINAL and aware(a['review_utc'])==REVIEW,'Finite fixed supervision bounds required')
    require(now()<aware(a['until_utc']),'Finite supervisor/task authority expired')
    require(a['poll_seconds']==300 and a['metadata_maximum_new_attempts']==18 and a['metadata_maximum_parents']==9,
            'Finite local polling and metadata sample scope required')
    require(all(a[k]==v for k,v in FLAGS.items()),'Preparation-only flags changed')
    require(a['old_metadata_authorization']==identity(OLD_AUTH),'Old waiter lineage changed')
    for ref in a['sources'].values():checked(ref)
    for ref in a['dependencies']:checked(ref)
    checked(a['old_metadata_launch'])
    require(a['python_executable']==sys.executable,'Bound interpreter required')
    return a

def old_metadata_outcome(base, *, time_now=None):
    """Only a fully stopped, demonstrably zero-acquisition waiter can hand off."""
    current=time_now or now();root=Path(base['watch_root'])
    # The launch reference is explicitly supplied in the new authority; no PID search.
    launch=base['_launch'];pid=launch['pid']
    if alive(pid,base['watcher']['path']):return dict(status='WAITING_OLD_WAITER')
    if current<=aware(base['wait_until_utc']):return dict(status='WAITING_OLD_DEADLINE')
    runs=list(OLD_META.glob('run=*'))
    auths=list(OLD_META.glob('watch_*/pilot_authorization.json'))+list(OLD_META.glob('watch_*/inventory_authorization.json'))
    if runs or auths:
        return dict(status='HOLD_PRIOR_ACQUISITION_REQUIRES_SCOPED_REVIEW',runs=[str(x) for x in runs])
    refs={}
    for name in ('status.json','receipt.json'):
        p=root/name
        if p.exists():refs[name]=identity(p)
    require(refs,'Old waiter closed without observable outcome')
    return dict(status='CLOSED_ZERO_ACQUISITION',authorization=identity(OLD_AUTH),pid=pid,
                outcome=refs,old_wait_until_utc=base['wait_until_utc'],new_deadline_does_not_rewrite_old=True)

def choose_wave(keys, completed, headroom, *, maximum=8):
    """Reserve512KiB worker closure plus256KiB per previously unseen parent."""
    count=max(0,min(maximum,(headroom-512*1024)//(256*1024)))
    return [key for key in keys if key not in completed][:count]

def metadata_authority(base, worker, root, terminal, settled, older, *, phase, keys, prior, seconds, attempts, pilot=None):
    fields=('plan','source_binding','python_executable','selector_source','resource_auditor','resource_manifest',
            'consumer_authorization','inventory_root','limits','partial_index_support')
    a={k:base[k] for k in fields}
    a.update(kind='rolling_gefs_metadata_authorization',schema_version=1,root_review_approved=True,
             source=base['controller'],terminal_audit_completion=terminal,settled_parent_ledger=settled,
             settled_partial_index=older,phase=phase,prior_runs=prior,task_keys=keys,
             maximum_new_attempts=attempts,maximum_seconds=seconds,
             output_root=str(OLD_META/('run=overnight_'+phase+'_r01')),
             additional_preparation_roots=sorted(set(base['additional_preparation_roots']+[str(root)])),**worker.FLAGS)
    rows=[]
    for row in base['historical_ledger_ancestry']:
        ref=row['identity']
        replacement=settled if ref['path']==settled['path'] else older['ledger'] if ref['path']==older['ledger']['path'] else None
        rows.append(dict(identity=replacement,prefix=False) if replacement else row)
    a['historical_ledger_ancestry']=rows
    if pilot is not None:a['pilot_assessment']=pilot
    return a

def metadata_ready(a, resources):
    base=read(checked(a['old_metadata_authorization']));base['_launch']=read(checked(a['old_metadata_launch']))
    require(base['_launch']['authorization']==a['old_metadata_authorization'] and
            base['_launch']['watcher']==base['watcher'],'Exact old waiter launch-to-authority binding required')
    outcome=old_metadata_outcome(base)
    if outcome['status']!='CLOSED_ZERO_ACQUISITION':return None,outcome
    completion=COMMON/'terminal_audit_r01/completion.json'
    if not completion.exists():return None,dict(status='WAITING_TERMINAL_COMPLETION')
    record=read(completion)
    if record.get('status')!='PASS' or record.get('numerical_terminal_accepted') is not True:
        return None,dict(status='HOLD_TERMINAL_NOT_NUMERICALLY_ACCEPTED',completion=identity(completion))
    worker=load(checked(base['controller']),'_overnight_original_metadata_worker')
    auditor=worker.module(worker.checked(base['resource_auditor']),'_overnight_original_resource_auditor')
    older=worker.partial_settlement(base['partial_index_support'],auditor)
    if older is None:return None,dict(status='WAITING_OLDER_SETTLEMENT')
    assessment=read(worker.checked(record['assessment']));settled=assessment['ledger_after'];worker.checked(settled)
    require(assessment['status']=='PASS' and assessment['numerical_terminal_accepted'] is True,
            'Actual bound terminal assessment must pass')
    return dict(base=base,worker=worker,older=older,terminal=identity(completion),settled=settled,outcome=outcome),dict(status='READY')

def invoke(command, log, *, seconds, maximum_log=4096, popen=subprocess.Popen):
    """Supervise only our own single-use new child; never an existing collector."""
    with Path(log).open('xb') as out:
        child=popen(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
        deadline=time.monotonic()+seconds;peak=0;captured=0;reader=selectors.DefaultSelector()
        reader.register(child.stdout,selectors.EVENT_READ)
        try:
            while reader.get_map() or child.poll() is None:
                require(time.monotonic()<deadline,'New packet deadline reached')
                for key,_ in reader.select(timeout=min(.2,max(.001,deadline-time.monotonic()))):
                    block=os.read(key.fileobj.fileno(),4096)
                    if not block:reader.unregister(key.fileobj);continue
                    remaining=maximum_log-captured
                    if remaining>0:out.write(block[:remaining]);out.flush();captured+=min(len(block),remaining)
                    require(len(block)<=remaining,'New packet log limit reached')
                try:
                    for line in (Path('/proc')/str(child.pid)/'status').read_text().splitlines():
                        if line.startswith(('VmRSS:','VmHWM:')):peak=max(peak,int(line.split()[1]))
                except FileNotFoundError:pass
            return dict(returncode=child.returncode,peak_rss_sampled_kib=peak,
                        peak_measurement='sampled /proc VmRSS/VmHWM, not guaranteed lifetime maximum')
        finally:
            if child.poll() is None:
                os.killpg(child.pid,signal.SIGTERM)
                try:child.wait(timeout=15)
                except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=10)
            reader.close();child.stdout.close()

def resource_module(a):
    ref=a['sources']['resources'];checked(ref)
    if ref['sha256'] not in _RESOURCE_CACHE:
        _RESOURCE_CACHE[ref['sha256']]=load(ref['path'],'_overnight_bound_resources')
    return _RESOURCE_CACHE[ref['sha256']]
def packet_guard(a, incoming=0):
    require(now()<aware(a['until_utc']),'Finite packet authority expired')
    for ref in a['dependencies']:checked(ref)
    resources=resource_module(a);snapshot=resources.resource_snapshot(ROOT,force_deep=True)
    decision=resources.admit_follow_on(snapshot,incoming)
    require(decision['allowed'],'Shared admission refused: '+str(decision.get('reasons',decision)))
    return decision

def resource_guard(incoming=0):
    """Source-bound adapter for the standalone gauge CLI, under the same policy."""
    return packet_guard(validate(ROOT/'authorization.json'),incoming)

def emergency_hold(reason):
    """Consume a preallocated local reserve; never delete scientific evidence."""
    reserve=ROOT/'emergency.output.reserve'
    require(reserve.is_file() and not reserve.is_symlink() and reserve.stat().st_size==16384,
            'Emergency local-report reservation unavailable')
    with reserve.open('wb') as stream:stream.truncate(0)
    result=dict(kind='overnight_input_preparation_failure_v1',status='HOLD',reason=str(reason)[:1500],
                finished_utc=now().isoformat(),**FLAGS)
    return save(ROOT/'failure.json',result,maximum=4096)

def run_metadata(a, ready, resources):
    require(now()<REVIEW,'Metadata supervisory review bound reached before pilot')
    packet_guard(a,1024**2)
    root=ROOT/'metadata_handoff_r01';require(not root.exists(),'Metadata handoff is single use')
    root.mkdir();save(root/'old_waiter_closure.json',ready['outcome'])
    base=ready['base'];worker=ready['worker'];plan=read(checked(base['plan']))
    pilot_keys=base['pilot_task_keys'];require(len(pilot_keys)==1,'Existing one-parent pilot required')
    pilot=metadata_authority(base,worker,ROOT,ready['terminal'],ready['settled'],ready['older'],
        phase='pilot',keys=pilot_keys,prior=[],seconds=120,attempts=2)
    pilot_path=root/'pilot.authorization.json';save(pilot_path,pilot,maximum=131072)
    command=[base['python_executable'],'-B',base['controller']['path'],'--execute','--authorization',str(pilot_path)]
    result=invoke(command,root/'pilot.log',seconds=145)
    receipt_path=Path(pilot['output_root'])/'receipt.json'
    require(result['returncode']==0 and receipt_path.exists(),'Metadata pilot did not close successfully; no next wave')
    assessment=worker.assess_pilot(worker.identity(receipt_path),pilot)
    assessment_ref=worker.identity(Path(pilot['output_root'])/'pilot_assessment.json')
    require(read(assessment_ref['path'])==assessment,'Independent pilot assessment differs')
    receipt=read(receipt_path);completed=set(receipt['parent_results'])
    sample=dict(status='PILOT_PASS_COSTED_REMAINDER_HELD',pilot_receipt=worker.identity(receipt_path),
        pilot_assessment=assessment_ref,registered_parents=960,parents_completed=len(completed),**FLAGS)
    # At most8 further parents. This is a feasibility sample, not a960-parent campaign.
    snapshot=resources.resource_snapshot(ROOT);decision=resources.admit_follow_on(snapshot,0)
    keys=[t['task']['source_key'] for t in plan['tasks']]
    headroom=decision.get('minimum_headroom_bytes',0) if decision['allowed'] else 0
    wave=choose_wave(keys,completed,headroom,maximum=a['metadata_maximum_parents']-len(completed))
    if wave and now()<REVIEW:
        packet_guard(a,512*1024+len(wave)*256*1024)
        prior=[dict(receipt=worker.identity(receipt_path),ledger=receipt['ledger'])]
        auth=metadata_authority(base,worker,ROOT,ready['terminal'],ready['settled'],ready['older'],
            phase='inventory',keys=wave,prior=prior,seconds=600,attempts=min(2*len(wave),16),pilot=assessment_ref)
        path=root/'inventory.authorization.json';save(path,auth,maximum=131072)
        outcome=invoke([base['python_executable'],'-B',base['controller']['path'],'--execute','--authorization',str(path)],
                       root/'inventory.log',seconds=625)
        final=Path(auth['output_root'])/'receipt.json'
        valid=False
        if final.exists():
            record=read(final)
            sample.update(inventory_receipt=worker.identity(final),parents_completed=len(completed|set(record['parent_results'])),
                new_attempts=receipt['new_attempts']+record['new_attempts'],inventory_status=record['status'])
            require(sample['new_attempts']<=18 and sample['parents_completed']<=9,'Metadata sample ceiling exceeded')
            valid=record['status'] in ('phase_complete','metadata_complete') and record['error'] is None
        sample['status']='BOUNDED_METADATA_SAMPLE_FINISHED' if outcome['returncode']==0 and valid else 'HOLD_INVENTORY_CHILD'
    sample['full_historical_metadata_complete']=False
    sample['next_action']='Cost full960-parent remainder against actual retained evidence; no native acquisition authorized'
    return save(root/'receipt.json',sample)

def task_child(a,name):
    module=load(checked(a['sources'][name]),'_overnight_'+name+'_packet')
    path=ROOT/(name+'.authorization.json');plan=ROOT/(name+'.plan.json')
    guard=lambda incoming=0:packet_guard(a,incoming)
    # Exact adapter signatures are fixed by integration; no dynamic command strings.
    result=module.execute(plan,path,guard=guard)
    receipt=ROOT/('nwm_headers_r01' if name=='nwm' else 'usgs_month_r01')/'receipt.json'
    if name=='nwm' and receipt.exists():
        save(ROOT/'nwm.closed_evidence_replay.json',module.replay(receipt))
    elif name=='usgs' and result.get('native_archive'):
        archive=result['native_archive'];packed=checked(archive['gzip']).read_bytes();raw=gzip.decompress(packed)
        require(hashlib.sha256(raw).hexdigest()==archive['uncompressed_sha256'] and len(raw)==archive['uncompressed_bytes'],
                'Closed gauge archive raw identity differs')
        days,summary=module.analyze(json.loads(raw),read(plan))
        buffer=io.StringIO(newline='');writer=csv.DictWriter(buffer,fieldnames=list(days[0]));writer.writeheader();writer.writerows(days)
        if result.get('daily_table'):
            require(buffer.getvalue().encode()==checked(result['daily_table']).read_bytes(),'Closed gauge daily table differs')
            require(summary==result['summary'],'Closed gauge summary differs')
        save(ROOT/'usgs.closed_evidence_replay.json',dict(status='CLOSED_ARCHIVE_AND_BOUND_ANALYZER_REPLAY_PASS',
            receipt=identity(receipt),archive=archive['gzip'],daily_rows=len(days),
            replay_method='Independent gzip/SHA checks plus unchanged bound analyzer, not independent scientific source qualification',**FLAGS))
    return result

def existing_job_summary():
    paths=dict(future=BASE/'gefs_service_recovery_20261209_r01/future_mean/progress.json',
        older=BASE/'gefs_partial_index_inventory_20261209_r01/progress.json',
        glofas=COMMON/'source_qualification_20261210_r01/glofas_coherent_r01/queue.status.json',
        terminal=COMMON/'terminal_audit_r01/status.json')
    keep={'status','phase','updated_utc','updated_at_utc','observed_utc','completed_origins','total_origins',
          'held_origins','visited_tasks','total_tasks','complete_origins','native_started'}
    result={}
    for key,path in paths.items():
        try:
            require(path.stat().st_size<=32768,'Existing status exceeds compact bound')
            value=read(path);result[key]={k:v for k,v in value.items() if k in keep}
        except (OSError,ValueError) as error:result[key]=dict(status='UNKNOWN_STATUS',reason=str(error)[:160])
    return result

def packet_outcome(name, process_result):
    output=ROOT/('nwm_headers_r01' if name=='nwm' else 'usgs_month_r01')
    path=output/'receipt.json'
    if not path.exists():return dict(status='HOLD_MISSING_PACKET_RECEIPT',**process_result)
    report=read(path)
    require(report['source_adopted'] is False and report['model_fits_started']==0,'Packet cannot adopt sources or fit models')
    successful=report['status'] in ('DIAGNOSTIC_MONTH_CAPTURED','HEAD_PACKET_COMPLETE_SOURCE_QUALIFICATION_HELD')
    return dict(status='COMPLETED_SCOPED_PREPARATION' if process_result['returncode']==0 and successful else 'HOLD_PACKET_RESULT',
        packet_status=report['status'],receipt=identity(path),source_acceptance=False,
        diagnostic_full_month_complete=report.get('full_month_numerically_complete'),**process_result)

def supervise(a):
    require(now()<aware(a['until_utc']),'Finite supervisor authority expired')
    with (ROOT/'.owner.lock').open('a') as owner:
        fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (ROOT/'.used').open('xb') as used:used.write(b'single-use supervisor\n')
        resources=resource_module(a);tasks={name:dict(status='WAITING_DEPENDENCIES') for name in ('nwm','usgs','metadata')}
        while True:
            moment=now();snapshot=resources.resource_snapshot(ROOT)
            report=resources.admit_report(snapshot,16384)
            require(report['allowed'],'Actual hard resource cap reached; no new work')
            for name,retention,seconds in (('nwm',128*1024,145),('usgs',512*1024,205)):
                if tasks[name]['status']!='WAITING_DEPENDENCIES':continue
                if (aware(a['until_utc'])-now()).total_seconds()<seconds+30:continue
                admission=resources.admit_follow_on(snapshot,retention+16384)
                if not admission['allowed']:
                    tasks[name]['reason']=str(admission.get('reasons',[]))[:1000];continue
                marker=ROOT/(name+'.started');marker.touch(exist_ok=False)
                try:
                    result=invoke([sys.executable,'-B',str(__file__),'--task',name,'--authorization',str(ROOT/'authorization.json')],
                                  ROOT/(name+'.child.log'),seconds=seconds)
                    tasks[name]=packet_outcome(name,result)
                except Exception as error:tasks[name]=dict(status='HOLD_CHILD',reason=str(error)[:1000])
                snapshot=resources.resource_snapshot(ROOT)
            if tasks['metadata']['status']=='WAITING_DEPENDENCIES' and now()<REVIEW:
                admission=resources.admit_follow_on(snapshot,1024**2)
                if admission['allowed']:
                    try:
                        ready,state=metadata_ready(a,resources)
                        if ready:
                            (ROOT/'metadata.started').touch(exist_ok=False)
                            receipt=run_metadata(a,ready,resources)
                            tasks['metadata']=dict(status=read(receipt['path'])['status'],receipt=receipt)
                        elif state['status'].startswith('HOLD'):tasks['metadata']=state
                        else:tasks['metadata']['reason']=state['status']
                    except Exception as error:tasks['metadata']=dict(status='HOLD_METADATA',reason=str(error)[:1000])
                else:tasks['metadata']['reason']=str(admission.get('reasons',[]))[:1000]
            if now()>=REVIEW and tasks['metadata']['status']=='WAITING_DEPENDENCIES':
                tasks['metadata']=dict(status='HOLD_SUPERVISORY_REVIEW_BOUND',reason='No automatic stop/restart of older index controller')
            status=dict(kind='overnight_input_preparation_status_v1',updated_utc=now().isoformat(),until_utc=a['until_utc'],
                review_utc=a['review_utc'],tasks=tasks,resources=snapshot,existing_jobs=existing_job_summary(),**FLAGS)
            save(ROOT/'status.json',status,replace=True,maximum=16384)
            done=all(v['status']!='WAITING_DEPENDENCIES' for v in tasks.values())
            if done or now()>=aware(a['until_utc']):
                for entry in tasks.values():
                    if entry['status']=='WAITING_DEPENDENCIES':entry['status']='HOLD_FINITE_SUPERVISION_DEADLINE'
                status.update(status='BOUNDED_PREPARATION_FINISHED' if done else 'FINISHED_WITH_DEPENDENCY_HOLDS')
                return save(ROOT/'receipt.json',status,maximum=16384)
            time.sleep(min(a['poll_seconds'],max(.01,(aware(a['until_utc'])-now()).total_seconds())))

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--authorization',type=Path)
    parser.add_argument('--execute',action='store_true');parser.add_argument('--task',choices=('nwm','usgs'))
    args=parser.parse_args()
    if not(args.execute or args.task):print(json.dumps(dict(status='PLAN_ONLY',**FLAGS)));return
    a=validate(args.authorization)
    if args.task:result=task_child(a,args.task)
    else:
        try:result=supervise(a)
        except (BlockingIOError,FileExistsError):raise
        except Exception as error:result=emergency_hold(type(error).__name__+': '+str(error))
    print(json.dumps(dict(kind='overnight_preparation_child_or_supervisor_result',
        result_reference=result if isinstance(result,dict) and set(result)<={'path','bytes','sha256'} else None,
        status=result.get('status','RECEIPT_WRITTEN') if isinstance(result,dict) else 'RECEIPT_WRITTEN',**FLAGS),sort_keys=True))
if __name__=='__main__':main()
