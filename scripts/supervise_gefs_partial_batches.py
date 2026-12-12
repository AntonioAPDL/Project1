#!/usr/bin/env python3
"""Finite direct-child supervision; no provider or model interface.

All publication uses already reserved, identity-bound control inodes. The caller
must supply real admission and closed-batch verification. The independent watcher
uses descriptor-pinned signals and only the declared child/overall deadlines.
"""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import stat
import subprocess
import time

import guard_gefs_existing_parent as pinned


def need(ok):
    if not ok:
        raise ValueError('PARTIAL_SUPERVISION_REFUSED')


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def read(path, cap=128*1024):
    raw=pinned.read_file(path,cap)
    return pinned.parse(raw.rstrip(b'\0')) if raw.strip(b'\0') else None


def identity(path, cap=128*1024):
    return pinned.identity(path,cap)


def bound(reference, cap=128*1024):
    need(identity(reference['path'],cap)==reference)
    return read(reference['path'],cap)


class ReservedPublisher:
    """Fill only the fixed owned preallocations; keep every file's full extent."""
    def __init__(self, root, slots):
        self.root=Path(root)
        need(self.root.is_absolute() and self.root.resolve()==self.root)
        need(type(slots) is dict and 1<=len(slots)<=32)
        self.slots={}
        for name, value in slots.items():
            need(type(name) is str and Path(name).name==name and type(value) is dict
                 and set(value)=={'bytes','device','inode'} and type(value['bytes']) is int
                 and 1024<=value['bytes']<=128*1024)
            self.slots[name]=dict(value)

    def __call__(self, name, value):
        need(name in self.slots)
        expected=self.slots[name];path=self.root/name;raw=canonical(value)
        need(len(raw)<=expected['bytes'])
        before=path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1
             and before.st_uid==os.geteuid() and before.st_size==expected['bytes']
             and (before.st_dev,before.st_ino)==(expected['device'],expected['inode']))
        fd=os.open(path,os.O_WRONLY|os.O_NOFOLLOW)
        try:
            current=os.fstat(fd)
            need((current.st_dev,current.st_ino)==(before.st_dev,before.st_ino))
            data=raw+b'\0'*(expected['bytes']-len(raw));offset=0
            while offset<len(data):
                count=os.pwrite(fd,data[offset:],offset);need(count>0);offset+=count
            os.fsync(fd)
            after=os.fstat(fd);observed=path.lstat()
            need((after.st_dev,after.st_ino,after.st_size)==(before.st_dev,before.st_ino,before.st_size)
                 and (observed.st_dev,observed.st_ino)==(before.st_dev,before.st_ino))
        finally:
            os.close(fd)
        return identity(path)


def stamp():
    return datetime.now(timezone.utc).isoformat()


def live(record):
    actual=pinned.process_identity(record['pid'])
    if not actual.get('alive'):
        return False
    need(actual['start_ticks']==record['start_ticks'] and actual['argv']==record['argv'])
    return True


def record(proc, argv, source, *, timeout=5):
    until=time.monotonic()+timeout
    while True:
        actual=pinned.process_identity(proc.pid)
        if actual.get('alive') and actual.get('argv')==argv:
            return dict(pid=proc.pid,start_ticks=actual['start_ticks'],argv=argv,source=source)
        need(proc.poll() is None and time.monotonic()<until)
        time.sleep(.01)


def stop_child(proc, witness, *, term_seconds=30, kill_seconds=10):
    """Only this unreaped Popen child; never a prior or adopted job."""
    if proc.poll() is not None:
        return
    for number, seconds in ((signal.SIGTERM,term_seconds),(signal.SIGKILL,kill_seconds)):
        if witness is not None:
            need(live(witness) and identity(witness['source']['path'])==witness['source'])
        # With no witness, Popen still owns an unreaped direct child. No group
        # or nonchild signal is inferred from that limited ownership proof.
        proc.send_signal(number)
        try:
            proc.wait(timeout=seconds);return
        except subprocess.TimeoutExpired:
            pass
    need(proc.poll() is not None)


class _Terminated(Exception):
    pass


def run(contract, *, admit, publish, verify_closed, source_check, popen=subprocess.Popen,
        clock=time.monotonic, sleep=time.sleep):
    """Supervise three owned children; any failure forbids a later launch."""
    need(all(callable(fn) for fn in (admit,publish,verify_closed,source_check,clock,sleep)))
    need(type(contract) is dict and contract['kind']=='gefs_partial_supervisor_contract_v1'
         and type(contract['children']) is list and len(contract['children'])==3)
    need(type(contract['child_wall_seconds']) in (int,float)
         and math.isfinite(contract['child_wall_seconds']) and 0<contract['child_wall_seconds']<=7500)
    review=datetime.fromisoformat(contract['review_utc']).timestamp()
    expiry=datetime.fromisoformat(contract['expires_utc']).timestamp()
    need(review<expiry and datetime.now(timezone.utc).timestamp()<review)
    end=clock()+max(0,review-datetime.now(timezone.utc).timestamp())
    state=dict(proc=None,witness=None,spawning=False,terminated=False,cleaning=False)
    prior=signal.getsignal(signal.SIGTERM)
    def terminate(signum,frame):
        state['terminated']=True
        if not state['spawning'] and not state['cleaning']:
            raise _Terminated()
    signal.signal(signal.SIGTERM,terminate)
    completed=[];failure=None
    try:
        for ordinal, child in enumerate(contract['children'],1):
            need(source_check() is True and admit('BEFORE_CHILD',ordinal) is True)
            need(clock()+contract['child_wall_seconds']+40<end and not state['terminated'])
            prefix='batch%02d'%ordinal
            command=child['argv'];need(type(command) is list and len(command)>=2)
            publish(prefix+'.intent.json',dict(kind='gefs_partial_child_intent_v1',batch_number=ordinal,
                argv=command,source=child['source'],created_utc=stamp(),automatic_restart=False))
            need(source_check() is True and admit('AFTER_INTENT',ordinal) is True)
            need(clock()+contract['child_wall_seconds']+40<end and not state['terminated'])
            state.update(proc=None,witness=None,spawning=True)
            started=clock()
            try:
                state['proc']=popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,start_new_session=True,env=contract['environment'])
            finally:
                state['spawning']=False
            proc=state['proc'];state['witness']=record(proc,command,child['source'])
            launch=dict(kind='gefs_partial_child_launch_v1',batch_number=ordinal,
                process=state['witness'],started_utc=stamp(),started_monotonic=started,
                end_to_end_wall_seconds=contract['child_wall_seconds'])
            publish(prefix+'.launch.json',launch)
            need(not state['terminated'])
            while proc.poll() is None:
                if clock()>=min(started+contract['child_wall_seconds'],end):
                    raise TimeoutError('CHILD_END_TO_END_BOUNDARY')
                need(source_check() is True)
                sleep(.5)
            code=proc.wait(timeout=1)
            result=dict(kind='gefs_partial_child_exit_v1',batch_number=ordinal,
                launch=launch,exit_code=code,finished_utc=stamp(),elapsed_seconds=clock()-started)
            publish(prefix+'.exit.json',result)
            need(code==0 and not live(state['witness']))
            proof=verify_closed(ordinal,launch,result)
            need(type(proof) is dict and proof.get('status')=='PASS')
            publish(prefix+'.accepted.json',proof);completed.append(ordinal)
            state.update(proc=None,witness=None)
    except BaseException as caught:
        failure=type(caught).__name__
    finally:
        state['cleaning']=True
        try:
            if state['proc'] is not None:
                stop_child(state['proc'],state['witness'])
        except BaseException:
            failure='OWNED_CLEANUP_UNPROVEN'
        finally:
            signal.signal(signal.SIGTERM,prior)
    result=dict(kind='gefs_partial_supervisor_receipt_v1',
        status='ALL_THREE_BATCHES_CLOSED' if failure is None and len(completed)==3 else 'HOLD',
        completed_batch_numbers=completed,error_category=failure,finished_utc=stamp(),
        model_fits_started=0,native_GRIB_GETs=0,source_adopted=False,automatic_restarts=0)
    publish('parent.final.json',result)
    return result


def watch(contract, *, publish, source_check, sleep=time.sleep, clock=time.monotonic,
          utc_clock=lambda:datetime.now(timezone.utc)):
    """Independent read-only observer with deadline-only pinned signalling."""
    need(contract['kind']=='gefs_partial_watch_contract_v1' and source_check() is True)
    parent=contract['parent'];root=Path(contract['control_root'])
    review=datetime.fromisoformat(contract['review_utc']).timestamp()
    end=clock()+max(0,review+300-utc_clock().timestamp())
    events=[];observations=0;failure=None
    def consistent(path):
        until=clock()+2
        while True:
            try:
                return read(path)
            except (ValueError,OSError):
                need(clock()<until)
                sleep(.01)
    def overall_due():
        return clock()>=end or utc_clock().timestamp()>=review+300
    try:
        while True:
            need(source_check() is True)
            observations+=1;latest=None
            for number in range(1,4):
                value=consistent(root/('batch%02d.launch.json'%number))
                if value is not None:
                    need(value['batch_number']==number);latest=value
            parent_live=live(parent)
            child_live=latest is not None and live(latest['process'])
            final=consistent(root/'parent.final.json')
            # A completed receipt is not process closure: a parent can still
            # hang in publication or cleanup after writing it.
            if not parent_live and not child_live:
                break
            boundary=end
            if child_live:
                boundary=min(boundary,latest['started_monotonic']+latest['end_to_end_wall_seconds'])
            if clock()>=boundary or overall_due():
                targets=[latest['process']] if child_live else []
                if overall_due() and parent_live:
                    targets.append(parent)
                for target in targets:
                    for number, pause in ((signal.SIGTERM,30),(signal.SIGKILL,10)):
                        if not live(target):
                            break
                        def check():
                            need(source_check() is True and (clock()>=boundary or overall_due()))
                            current=consistent(root/('batch%02d.launch.json'%latest['batch_number'])) if child_live else None
                            need(target==parent or current==latest)
                            events.append(dict(pid=target['pid'],start_ticks=target['start_ticks'],
                                signal=number,status='INTENT_DELIVERY_UNKNOWN',at_utc=stamp()))
                            publish('watch.heartbeat.json',dict(kind='gefs_partial_watch_heartbeat_v1',
                                observations=observations,signal_events=events,status='DEADLINE_ACTION'))
                        try:
                            pinned._send_pinned(target,number,check)
                        except (FileNotFoundError,ProcessLookupError,ValueError):
                            # Natural exit between the observation and pinned
                            # signal is harmless only when absence is proved.
                            # A live changed identity remains a hard refusal.
                            if live(target):
                                raise
                            if events and events[-1]['status']=='INTENT_DELIVERY_UNKNOWN':
                                events[-1]['status']='TARGET_CLOSED_BEFORE_SIGNAL_RETURN'
                            break
                        events[-1]['status']='SIGNAL_CALL_RETURNED'
                        until=clock()+pause
                        while live(target) and clock()<until:
                            sleep(.25)
                        need(not live(target) or number!=signal.SIGKILL)
                if overall_due():
                    break
            publish('watch.heartbeat.json',dict(kind='gefs_partial_watch_heartbeat_v1',
                observations=observations,signal_events=events,status='OBSERVING',at_utc=stamp()))
            sleep(5)
    except BaseException as caught:
        failure=type(caught).__name__
    result=dict(kind='gefs_partial_watch_receipt_v1',status='CLOSED_OBSERVATION' if failure is None else 'HOLD',
        error_category=failure,observations=observations,signal_events=events,finished_utc=stamp(),
        new_HTTP_requests=0,model_fits_started=0,source_adopted=False)
    publish('watch.final.json',result)
    return result
