#!/usr/bin/env python3
"""Finite non-acquisition guardian of an existing, orphaned metadata parent.

Only the originally declared deadline permits signals. No producer is spawned,
restarted or reaped; no source, cap, ledger, inventory or old authority is edited.
SIGKILL/host loss can stop this observer; it is not an operating-system sandbox.
"""
from __future__ import annotations

import argparse
from datetime import datetime,timedelta,timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import stat
import sys
import threading
import time

KIB=1024
REVIEW=datetime(2026,12,12,20,tzinfo=timezone.utc)
DEADLINE=REVIEW+timedelta(seconds=300)
HARD_END=DEADLINE+timedelta(seconds=60)
FLAGS=dict(new_acquisition_requests=0,collectors_started=0,automatic_restarts=0,
    retries_started=0,old_sources_changed=False,old_authorities_changed=False,
    old_caps_changed=False,old_pool_credit_taken=False,nonchild_reaping_claimed=False,
    source_adopted=False,model_fits_started=0,all_960_independently_accepted=False)


def need(ok):
    if not ok:raise ValueError('EXISTING_PARENT_GUARD_REFUSED')


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def _path(value):
    need(type(value) is str and 0<len(value)<=4096 and '\x00' not in value)
    path=Path(value);need(path.is_absolute() and '..' not in path.parts)
    return path


def _stamp(s):return(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)


def read_file(path,maximum=128*KIB):
    p=_path(str(path));a=p.lstat()
    need(p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=maximum)
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        need(_stamp(a)==_stamp(os.fstat(fd)));raw=os.read(fd,maximum+1)
        need(len(raw)==a.st_size and _stamp(a)==_stamp(os.fstat(fd))==_stamp(p.lstat()))
    finally:os.close(fd)
    return raw


def identity(path,maximum=128*KIB):
    raw=read_file(path,maximum)
    return dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def parse(raw):
    def pairs(rows):
        result={}
        for key,value in rows:need(key not in result);result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:need(False))


def _ref(value):
    need(type(value) is dict and set(value)=={'path','bytes','sha256'}
        and type(value['bytes']) is int and 0<value['bytes']<=128*KIB
        and type(value['sha256']) is str and re.fullmatch('[0-9a-f]{64}',value['sha256']))
    _path(value['path']);return value


def _bound(ref,maximum=128*KIB):
    _ref(ref);raw=read_file(ref['path'],maximum)
    need(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'])
    return raw


def _open_process_handle(pid):
    need(type(pid) is int and pid>0)
    return os.open('/proc/'+str(pid),os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)


def _from_handle(handle,pid):
    def read(name,maximum):
        fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=handle)
        try:raw=os.read(fd,maximum+1);need(len(raw)<=maximum);return raw
        finally:os.close(fd)
    raw=read('stat',8192);argv=read('cmdline',16384)
    fields=raw[raw.rfind(b')')+2:].split()
    return dict(pid=pid,exists=True,alive=fields[0] not in (b'Z',b'X'),
        ppid=int(fields[1]),start_ticks=int(fields[19]),
        argv=[p.decode() for p in argv.rstrip(b'\0').split(b'\0') if p])


def process_identity(pid):
    try:handle=_open_process_handle(pid)
    except FileNotFoundError:return dict(pid=pid,exists=False,alive=False)
    try:return _from_handle(handle,pid)
    except (FileNotFoundError,ProcessLookupError):return dict(pid=pid,exists=False,alive=False)
    finally:os.close(handle)


def _send_pinned(record,number,check):
    """Signal a descriptor-pinned task after a caller's fresh durable checks.

    This is a private seam, not authority. The public coordinator supplies the
    deadline/source/latest-child proof and persisted intent in ``check``.
    """
    handle=_open_process_handle(record['pid'])
    try:
        def matching():
            actual=_from_handle(handle,record['pid'])
            need(actual['alive'] is True and actual['start_ticks']==record['start_ticks']
                and actual['argv']==record['argv'])
        matching();check();matching()
        signal.pidfd_send_signal(handle,number,None,0)
    finally:os.close(handle)


def _record(value):
    need(type(value) is dict and set(value)=={'pid','start_ticks','argv','source'}
        and type(value['pid']) is int and value['pid']>0
        and type(value['start_ticks']) is int and value['start_ticks']>=0
        and type(value['argv']) is list and 1<=len(value['argv'])<=12
        and all(type(s) is str and 0<len(s)<=4096 for s in value['argv']))
    _ref(value['source']);need(value['source']['path'] in value['argv'])


def _live(record,process):
    actual=process(record['pid'])
    need(type(actual) is dict and actual['pid']==record['pid']
        and type(actual.get('exists')) is bool and type(actual.get('alive')) is bool)
    if not actual['exists']:return False
    need(type(actual.get('start_ticks')) is int and actual['start_ticks']==record['start_ticks'])
    if actual['alive']:need(actual.get('argv')==record['argv'])
    return actual['alive']


def validate(path):
    path=_path(str(path));raw=read_file(path,12*KIB);a=parse(raw)
    keys={'kind','root_review_approved','source','output_root','original_review_utc','deadline_utc',
        'poll_seconds','cleanup_seconds','kill_wait_seconds','parent','old_outer','original_outer_intent',
        'original_parent_launch','original_authority','bindings','control_root','child_launch_paths','parent_receipt_path'}
    need(type(a) is dict and set(a)==keys and a['kind']=='gefs_existing_parent_guard_authority_v1'
        and a['root_review_approved'] is True and a['original_review_utc']==REVIEW.isoformat()
        and a['deadline_utc']==DEADLINE.isoformat() and type(a['poll_seconds']) is int and a['poll_seconds']==60
        and type(a['cleanup_seconds']) is int and a['cleanup_seconds']==30
        and type(a['kill_wait_seconds']) is int and a['kill_wait_seconds']==10)
    root=_path(a['output_root']);control=_path(a['control_root'])
    need(path==root/'authority.json' and a['source']['path']==str(root/'guard.source.py')
        and Path(__file__).resolve()==root/'guard.source.py'
        and identity(__file__,24*KIB)==a['source'])
    for name in ('parent','old_outer'):_record(a[name])
    need(a['parent']['pid']!=a['old_outer']['pid'])
    for name in ('original_outer_intent','original_parent_launch','original_authority'):_ref(a[name])
    need(a['original_authority']['path']==str(control/'production.authority.json')
        and a['original_outer_intent']['path']==str(control/'production.outer.intent.json')
        and a['original_parent_launch']['path']==str(control/'production.outer.launch.json')
        and a['parent_receipt_path']==str(control/'production.parent.receipt.json')
        and a['child_launch_paths']==[str(control/('batch%02d.launch.json'%i)) for i in range(1,8)])
    need(type(a['bindings']) is list and 1<=len(a['bindings'])<=24)
    for ref in a['bindings']:_ref(ref)
    s=root.lstat();need(root.resolve()==root and stat.S_ISDIR(s.st_mode)
        and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700)
    need(a['source']['bytes']+len(raw)+4096+4096+16384<=60*KIB)
    return a,dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def _proof(a,authority_ref):
    _bound(authority_ref,12*KIB)
    for ref in [a['source'],a['parent']['source'],a['old_outer']['source'],*a['bindings']]:_bound(ref)
    intent=parse(_bound(a['original_outer_intent']));launch=parse(_bound(a['original_parent_launch']))
    original=parse(_bound(a['original_authority']))
    outer=a['old_outer'];parent=a['parent'];auth=a['original_authority']
    need(intent['kind']=='gefs_successor_outer_intent_v1' and intent['mode']=='production'
        and intent['source']==parent['source'] and intent['supervisor_source']==outer['source']
        and intent['authority']==auth and type(intent['cleanup_after_review_seconds']) is int
        and intent['cleanup_after_review_seconds']==300
        and all(intent['process'][k]==outer[k] for k in ('pid','start_ticks','argv')))
    need(launch['kind']=='gefs_successor_outer_parent_launch_v1'
        and launch['source']==parent['source'] and launch['supervisor_source']==outer['source']
        and launch['authority']==auth and launch['pid']==parent['pid']
        and launch['start_ticks']==parent['start_ticks'] and launch['command']==parent['argv'])
    need(original['kind']=='gefs_successor_execution_authority_v1' and original['mode']=='production'
        and original['source']==parent['source'] and original['review_utc']==REVIEW.isoformat()
        and original['runtime']==a['control_root'])


def _child(a,process):
    latest=None;gap=False
    for n,text in enumerate(a['child_launch_paths'],1):
        path=Path(text)
        if not path.exists():gap=True;continue
        need(not gap);value=parse(read_file(path))
        expected=[a['parent']['argv'][0],'-B',a['parent']['source']['path'],'--authority',
            a['original_authority']['path'],'--batch-child',str(n)]
        need(value['kind']=='gefs_successor_child_launch_v1' and value['qualification_only'] is False
            and type(value['batch_number']) is int and value['batch_number']==n
            and value['source']==a['parent']['source'] and value['authority']==a['original_authority']
            and value['command']==expected)
        latest=dict(pid=value['pid'],start_ticks=value['start_ticks'],argv=value['command'],source=value['source'])
        _record(latest)
    return latest if latest is not None and _live(latest,process) else None


def _new(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb',closefd=False) as f:need(f.write(raw)==len(raw));f.flush();os.fsync(fd)
        s=os.fstat(fd)
        directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(directory)
        finally:os.close(directory)
    finally:os.close(fd)
    return(s.st_dev,s.st_ino)


def _fill(path,inode,value,maximum):
    raw=canonical(value);need(len(raw)<=maximum)
    s=path.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and(s.st_dev,s.st_ino)==inode)
    fd=os.open(path,os.O_WRONLY|os.O_NOFOLLOW)
    try:
        need((os.fstat(fd).st_dev,os.fstat(fd).st_ino)==inode)
        with os.fdopen(fd,'wb',closefd=False) as f:
            need(f.write(raw)==len(raw));f.flush();os.ftruncate(fd,len(raw));os.fsync(fd)
    finally:os.close(fd)
    return dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


class _Stop(Exception):pass


def run(authority_path,*,clock=lambda:datetime.now(timezone.utc),sleep=time.sleep,
        process=process_identity,send=None,monotonic=time.monotonic):
    """Adopt observation only; injected seams support isolated fake-PID tests."""
    need(threading.current_thread() is threading.main_thread())
    a,ref=validate(authority_path);root=Path(a['output_root'])
    result=dict(kind='gefs_existing_parent_guard_receipt_v1',status='HOLD',reason=None,
        authority=ref,source=a['source'],parent=a['parent'],deadline_utc=DEADLINE.isoformat(),
        hard_expiry_utc=HARD_END.isoformat(),
        signal_events=[],observations=0,parent_receipt_status=None,final_identity=None,
        control_reservation_bytes=0,retained_control_bytes=None,**FLAGS)
    slots={};previous=signal.getsignal(signal.SIGTERM);stopping=False
    monotonic_end=hard_monotonic_end=None
    def stop(signum,frame):
        nonlocal stopping
        if not stopping:stopping=True;raise _Stop()
    signal.signal(signal.SIGTERM,stop)
    def now():
        value=clock();need(isinstance(value,datetime) and value.tzinfo is not None and value.utcoffset()==timedelta(0))
        return value
    def mono():
        value=monotonic();need(type(value) in (int,float) and math.isfinite(value));return value
    def reached():return now()>=DEADLINE or mono()>=monotonic_end
    def before_hard():return now()<HARD_END and mono()<hard_monotonic_end
    def observe():
        _proof(a,ref);parent_live=_live(a['parent'],process);child=_child(a,process)
        result['observations']+=1
        path=Path(a['parent_receipt_path'])
        if path.exists():
            value=parse(read_file(path));need(value['kind']=='gefs_successor_parent_receipt_v1'
                and value['source']==a['parent']['source'] and value['authority']==a['original_authority']
                and value['status'] in ('ALL_960_METADATA_COMPLETE_NOT_SOURCE_ADOPTION','HOLD_INDEPENDENT_REVIEW'))
            result['parent_receipt_status']=value['status']
        return parent_live,child
    def sig(record,number):
        def fresh():
            need(reached() and before_hard());_proof(a,ref);need(_live(record,process))
            if record['pid']!=a['parent']['pid']:
                need(_child(a,process)==record)
                if _live(a['parent'],process):need(process(record['pid']).get('ppid')==a['parent']['pid'])
        fresh();event=None
        def prepare():
            nonlocal event
            fresh()
            event=dict(pid=record['pid'],start_ticks=record['start_ticks'],signal=int(number),
                at_utc=now().isoformat(),delivery='INTENT',boundary='UTC' if now()>=DEADLINE else 'MONOTONIC',
                observed_monotonic=mono())
            result['signal_events'].append(event)
            _fill(root/'heartbeat.json',slots['heartbeat'],result,4*KIB)
            fresh()
        try:
            if send is None:_send_pinned(record,number,prepare)
            else:prepare();send(record['pid'],number)
            event['delivery']='CONFIRMED'
        except BaseException:
            if event is not None:event['delivery']='UNKNOWN'
            raise
    try:
        _proof(a,ref)
        need(process(a['old_outer']['pid'])['exists'] is False)
        _live(a['parent'],process)
        adopted_at=now();start_mono=mono()
        monotonic_end=start_mono+max(0,(DEADLINE-adopted_at).total_seconds())
        hard_monotonic_end=start_mono+max(0,(HARD_END-adopted_at).total_seconds())
        result.update(adopted_at_utc=adopted_at.isoformat(),fixed_monotonic_deadline=monotonic_end,
            fixed_monotonic_hard_expiry=hard_monotonic_end,
            signal_transport='PINNED_PROC_DIRECTORY' if send is None else 'INJECTED_TEST_SEND')
        own=process(os.getpid());need(own['exists'] is True and own['alive'] is True
            and own['pid']==os.getpid() and type(own['start_ticks']) is int
            and a['source']['path'] in own['argv'])
        result['control_reservation_bytes']=24*KIB
        slots['heartbeat']=_new(root/'heartbeat.json',bytes(4*KIB))
        slots['final']=_new(root/'final.json',bytes(16*KIB))
        launch=dict(kind='gefs_existing_parent_guard_launch_v1',source=a['source'],authority=ref,
            process=own,parent=a['parent'],old_outer_absent=True,deadline_utc=DEADLINE.isoformat(),**FLAGS)
        raw=canonical(launch);need(len(raw)<=4*KIB);_new(root/'launch.json',raw)
        if send is None:
            need(callable(getattr(signal,'pidfd_send_signal',None)))
            handle=_open_process_handle(os.getpid())
            try:signal.pidfd_send_signal(handle,0,None,0)
            finally:os.close(handle)
        result['signal_capability_checked']=True
        while True:
            alive,child=observe()
            if not alive:
                result['status']='COMPLETE_PARENT_CLOSED' if child is None else 'HOLD'
                result['reason']=None if child is None else 'PARENT_CLOSED_WITH_LIVE_CHILD';break
            _fill(root/'heartbeat.json',slots['heartbeat'],dict(result,current_child=child),4*KIB)
            if reached():break
            sleep(min(60,max(0,(DEADLINE-now()).total_seconds())))
        if alive:
            need(reached());sig(a['parent'],signal.SIGTERM)
            until=mono()+30;utc_until=min(HARD_END,now()+timedelta(seconds=30))
            while mono()<until and now()<utc_until:
                alive,child=observe()
                if not alive and child is None:break
                sleep(min(1,max(0,(utc_until-now()).total_seconds())))
            alive,child=observe()
            if child is not None:
                sig(child,signal.SIGKILL);until=mono()+10;utc_until=min(HARD_END,now()+timedelta(seconds=10))
                while _live(child,process) and mono()<until and now()<utc_until:sleep(.25)
                need(not _live(child,process))
            if _live(a['parent'],process):
                sig(a['parent'],signal.SIGKILL);until=mono()+10;utc_until=min(HARD_END,now()+timedelta(seconds=10))
                while _live(a['parent'],process) and mono()<until and now()<utc_until:sleep(.25)
            need(not _live(a['parent'],process) and _child(a,process) is None)
            result['status']='DEADLINE_STOPPED'
    except _Stop:result.update(status='HOLD',reason='GUARDIAN_STOPPED_WITHOUT_EARLY_COLLECTOR_SIGNAL')
    except BaseException:result.update(status='HOLD',reason='IDENTITY_SOURCE_OR_PUBLICATION_REFUSED')
    finally:
        stopping=True
        if 'final' in slots:
            try:
                value=dict(result,final_identity=None,retained_control_bytes=None)
                final=_fill(root/'final.json',slots['final'],value,16*KIB)
                result['final_identity']=final
                # Measured named owned controls only, never an old-pool credit
                # or a claim to inventory the running collector's outputs.
                result['retained_control_bytes']=sum((root/n).stat().st_size
                    for n in ('guard.source.py','authority.json','launch.json','heartbeat.json','final.json'))
                need(result['retained_control_bytes']<=64*KIB)
            except BaseException:
                result['status']='HOLD';result['reason']='FINAL_PUBLICATION_REFUSED'
        signal.signal(signal.SIGTERM,previous)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--authority',required=True)
    args=parser.parse_args()
    need(set(os.environ)<= {'PATH','LANG','LC_ALL','PYTHONDONTWRITEBYTECODE'})
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(120,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(64*KIB,)*2)
    def offline(event,args):
        if event in ('socket.__new__','socket.connect','socket.getaddrinfo','subprocess.Popen','os.exec','os.system'):
            raise RuntimeError('GUARDIAN_NETWORK_OR_SPAWN_REFUSED')
    sys.addaudithook(offline)
    report=run(args.authority)
    return 0 if report['status'] in ('COMPLETE_PARENT_CLOSED','DEADLINE_STOPPED') else 2


if __name__=='__main__':raise SystemExit(main())
