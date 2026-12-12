#!/usr/bin/env python3
"""Owned, finite OFFLINE child seam; no transport, live grant or acquisition CLI.

Parent admission callbacks are trusted bounded local operations, not interruptible
by this in-process function. Once spawned, the child has independent real wall
and kernel limits. A zero exit certifies process completion only, never a child
scientific receipt, retained native history, input adoption or fitting authority.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import re
import shlex
import signal
import stat
import subprocess
import threading
import time
from collections.abc import Mapping

FLAGS = dict(acquisition_authorized=False, live_acquisition_authorized=False,
             source_adopted=False, production_executor_ready=False,
             fitting_authorized=False, model_fits_started=0)
RESERVE = 16384
OVERRIDES = ('NETRC','EARTHDATA_USERNAME','EARTHDATA_PASSWORD','EARTHDATA_TOKEN')


class _ParentTerminated(Exception):
    """Fixed private-free control flow for an owned parent's SIGTERM."""


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def need(ok):
    if not ok: raise ValueError('OWNED_WORKER_CONTRACT_REFUSED')


def _path(value):
    need(type(value) is str and 0 < len(value) <= 4096 and '\x00' not in value)
    p=Path(value)
    need(p.is_absolute() and '..' not in p.parts)
    return p


def identity(path, *, maximum=1024**2):
    """Bounded streaming identity of one explicitly named canonical file."""
    p=_path(str(path)); before=p.lstat()
    need(p.resolve()==p and stat.S_ISREG(before.st_mode) and before.st_size<=maximum)
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        initial=os.fstat(fd);need(_stamp(initial)==_stamp(before))
        digest=hashlib.sha256();count=0
        while True:
            block=os.read(fd,min(65536,maximum+1-count))
            if not block:break
            count+=len(block);need(count<=maximum);digest.update(block)
        need(count==initial.st_size and _stamp(initial)==_stamp(os.fstat(fd))==_stamp(p.lstat()))
        return dict(path=str(p),bytes=count,sha256=digest.hexdigest())
    finally:os.close(fd)


def _stamp(s):
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def load_credentials(path, *, environ):
    """Read one explicit owned0600/nlink1 snapshot; never consult HOME/defaults.

    The bounded private parser accepts ordinary machine/login/password entries,
    including quoted tokens and comments. Defaults, macros, duplicate hosts or
    fields are refused. Only the fixed Earthdata machine's pair is returned.
    Call this through Session's post-admission credential callback, never before
    a gate. Dropping references is not secure memory erasure.
    """
    fd=None
    try:
        need(isinstance(environ,Mapping) and not any(k in environ for k in OVERRIDES))
        p=_path(str(path)); initial=p.lstat()
        need(p.parent.resolve()==p.parent and stat.S_ISREG(initial.st_mode)
            and initial.st_uid==os.geteuid() and stat.S_IMODE(initial.st_mode)==0o600
            and initial.st_nlink==1 and 0<initial.st_size<=16384)
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        opened=os.fstat(fd);need(_stamp(initial)==_stamp(opened))
        raw=os.read(fd,16385)
        need(len(raw)==opened.st_size and _stamp(opened)==_stamp(os.fstat(fd))==_stamp(p.lstat())
            and os.fstat(fd).st_nlink==1 and stat.S_IMODE(os.fstat(fd).st_mode)==0o600)
        tokens=shlex.split(raw.decode('utf-8'),comments=True,posix=True)
        machines={};i=0
        while i<len(tokens):
            need(tokens[i]=='machine' and i+1<len(tokens));host=tokens[i+1];i+=2
            need(host not in machines and host.isascii() and re.fullmatch(r'[A-Za-z0-9.-]+',host))
            fields={}
            while i<len(tokens) and tokens[i]!='machine':
                key=tokens[i];i+=1
                need(key in ('login','user','password','account') and i<len(tokens))
                key='login' if key=='user' else key
                need(key not in fields);fields[key]=tokens[i];i+=1
            need(fields.get('login') and fields.get('password'))
            machines[host]=fields
        values=machines['urs.earthdata.nasa.gov']
        pair=(values['login'],values['password'])
        need(all(0<len(s)<=1024 and not any(c in s for c in '\r\n\x00') for s in pair)
             and ':' not in pair[0])
        return pair
    except BaseException:
        raise ValueError('PRIVATE_CREDENTIALS_REFUSED') from None
    finally:
        if fd is not None:
            try:os.close(fd)
            except BaseException:raise ValueError('PRIVATE_CREDENTIALS_REFUSED') from None


def validate(contract):
    """Configuration-only validation; no file, source or private read."""
    keys={'kind','artifact_root','interpreter','entry','sources','selected_months','child_payload',
          'review_deadline','closeout_deadline','limits'}
    need(type(contract) is dict and set(contract)==keys
         and contract['kind']=='nldas_owned_offline_worker_contract_v1')
    c=json.loads(canonical(contract));root=_path(c['artifact_root'])
    months=c['selected_months']
    need(type(months) is list and months and all(type(i) is int and 0<=i<333 for i in months)
         and sorted(set(months))==months)
    need(type(c['sources']) is list and 1<=len(c['sources'])<=32)
    refs=[c['interpreter'],c['entry'],*c['sources']]
    for ref in refs:
        need(type(ref) is dict and set(ref)=={'path','bytes','sha256'}
             and type(ref['bytes']) is int and 0<ref['bytes']<=32*1024**2
             and type(ref['sha256']) is str and re.fullmatch('[0-9a-f]{64}',ref['sha256']))
        _path(ref['path'])
    need(len({r['path'] for r in refs})==len(refs))
    need(str(Path(__file__).resolve()) in {r['path'] for r in c['sources']})
    for ref in refs[1:]:need(ref['bytes']<=1024**2)
    limits=c['limits'];need(type(limits) is dict and set(limits)=={'address_space_bytes','cpu_seconds',
        'file_size_bytes','wall_seconds','term_seconds','kill_seconds'})
    for key,lo,hi in [('address_space_bytes',64*1024**2,512*1024**2),('cpu_seconds',1,120),
                       ('file_size_bytes',1024,256*1024)]:
        need(type(limits[key]) is int and lo<=limits[key]<=hi)
    for key,hi in [('wall_seconds',180),('term_seconds',2),('kill_seconds',2)]:
        need(type(limits[key]) in (int,float) and math.isfinite(limits[key]) and 0<limits[key]<=hi)
    need(all(type(c[k]) in (int,float) and math.isfinite(c[k])
        for k in ('review_deadline','closeout_deadline')) and c['review_deadline']<c['closeout_deadline'])
    payload=c['child_payload']
    need(type(payload) is dict and set(payload)=={'kind','scenario','credential_path','selected_month_indices','output_root'}
        and payload['kind']=='nldas_owned_offline_child_fixture_v1'
        and type(payload['scenario']) is str and re.fullmatch('[a-z][a-z0-9_]{0,63}',payload['scenario'])
        and type(payload['selected_month_indices']) is list
        and all(type(i) is int for i in payload['selected_month_indices'])
        and payload['selected_month_indices']==months)
    for key in ('credential_path','output_root'):
        p=_path(payload[key]);need(p.is_relative_to(root) and (key=='output_root' or p!=root))
    need(len(canonical(payload))<=4096)
    return c


_BOOTSTRAP = r'''
import hashlib,json,os,resource,runpy,stat,sys,time
request_path,wanted=sys.argv[1:]
fd=os.open(request_path,os.O_RDONLY|os.O_NOFOLLOW)
try:
 s=os.fstat(fd); raw=os.read(fd,8193)
 assert stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and s.st_nlink==1 and stat.S_IMODE(s.st_mode)==0o600
 assert len(raw)==s.st_size<=8192 and hashlib.sha256(raw).hexdigest()==wanted
finally:os.close(fd)
r=json.loads(raw);limits=r['limits']
assert time.monotonic()<r['review_deadline_real']<r['closeout_deadline_real']
resource.setrlimit(resource.RLIMIT_AS,(limits['address_space_bytes'],)*2)
resource.setrlimit(resource.RLIMIT_CPU,(limits['cpu_seconds'],)*2)
resource.setrlimit(resource.RLIMIT_FSIZE,(limits['file_size_bytes'],)*2)
for ref in [r['interpreter'],r['entry']]+r['sources']:
 assert os.path.realpath(ref['path'])==ref['path']
 fd=os.open(ref['path'],os.O_RDONLY|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd);h=hashlib.sha256();n=0
  assert stat.S_ISREG(a.st_mode) and a.st_size==ref['bytes']
  while True:
   b=os.read(fd,65536)
   if not b:break
   n+=len(b);assert n<=ref['bytes'];h.update(b)
  z=os.fstat(fd);p=os.lstat(ref['path'])
  fields=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
  assert fields(a)==fields(z)==fields(p) and n==ref['bytes'] and h.hexdigest()==ref['sha256']
 finally:os.close(fd)
assert os.path.realpath(sys.executable)==r['interpreter']['path']
assert time.monotonic()<r['review_deadline_real']
def offline(event,args):
 if event in ('socket.__new__','socket.connect','socket.connect_ex','socket.getaddrinfo',
              'socket.gethostbyname','subprocess.Popen','os.exec','os.posix_spawn','os.system'):
  raise RuntimeError('OFFLINE_CHILD_IO_REFUSED')
 if event=='open' and isinstance(args[0],(str,bytes)):
  p=os.fsdecode(args[0])
  if os.path.basename(p)=='.netrc' and os.path.abspath(p)!=r['payload']['credential_path']:
   raise RuntimeError('OFFLINE_CHILD_PRIVATE_IO_REFUSED')
sys.addaudithook(offline)
sys.argv=[r['entry']['path'],'--owned-child',request_path]
sys.path.insert(0,os.path.dirname(r['entry']['path']))
runpy.run_path(r['entry']['path'],run_name='__main__')
'''


def _new(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb',closefd=False) as out:
            need(out.write(raw)==len(raw));out.flush();os.fsync(fd)
        stamp=_stamp(os.fstat(fd))
        directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(directory)
        finally:os.close(directory)
    finally:os.close(fd)
    return stamp


def _proc(pid):
    try:raw=(Path('/proc')/str(pid)/'stat').read_bytes()
    except FileNotFoundError:return None
    need(len(raw)<=8192)
    fields=raw[raw.rfind(b')')+2:].split()
    return dict(pid=pid,state=fields[0].decode(),ppid=int(fields[1]),pgid=int(fields[2]),start_ticks=int(fields[19]))


def _same(pid,witness):
    current=_proc(pid)
    need(current is not None and all(current[k]==witness[k] for k in ('pid','ppid','pgid','start_ticks')))
    return current


def _live_group(witness):
    # Do not reap the leader until cleanup: its reserved PID/start identity then
    # cannot be recycled between group verification and signalling.
    _same(witness['pid'],witness)
    entries=list(Path('/proc').iterdir());need(len(entries)<=65536)
    live=[]
    for entry in entries:
        if not entry.name.isdecimal():continue
        try:record=_proc(int(entry.name))
        except (FileNotFoundError,ProcessLookupError):continue
        if record and record['pgid']==witness['pgid']:
            need(record['start_ticks']>=witness['start_ticks'])
            if record['state'] not in ('Z','X'):live.append(record['pid'])
    return live


def _cleanup(proc,witness,limits,hard_end):
    method='NONE'
    for sig,key,label in [(signal.SIGTERM,'term_seconds','TERM'),(signal.SIGKILL,'kill_seconds','KILL')]:
        if not _live_group(witness):break
        _same(proc.pid,witness);os.killpg(witness['pgid'],sig);method=label
        until=min(hard_end,time.monotonic()+limits[key])
        while time.monotonic()<until and _live_group(witness):time.sleep(min(.02,max(0,until-time.monotonic())))
    clean=not _live_group(witness)
    # Poll/wait only after owned-group checks/signals; DEVNULL means descendants
    # cannot hold diagnostic pipes open while wait() reaps the leader.
    code=proc.wait(timeout=max(.001,min(limits['kill_seconds'],hard_end-time.monotonic())))
    return clean,method,code


def _unverified_cleanup(proc,limits,until):
    """Boundedly reap an uninspected direct child; never signal its group.

    waitid(WNOWAIT) proves the still-unreaped direct-child relationship before
    each PID-only signal. Group cleanup remains explicitly unproven without the
    captured start/PGID witness, even when this direct child is safely reaped.
    """
    method='NONE'
    for sig,label,span in [(signal.SIGTERM,'TERM',limits['term_seconds']),
                           (signal.SIGKILL,'KILL',limits['kill_seconds'])]:
        result=os.waitid(os.P_PID,proc.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
        if result is not None:break
        os.kill(proc.pid,sig);method=label
        end=min(until,time.monotonic()+span)
        while time.monotonic()<end:
            result=os.waitid(os.P_PID,proc.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
            if result is not None:break
            time.sleep(min(.02,max(0,end-time.monotonic())))
        if result is not None:break
    code=proc.wait(timeout=max(.001,until-time.monotonic()))
    return method,code


def _run_owned(*,contract,qualification_gate,resource_guard,monotonic,_signal_state):
    """Execute one admitted offline child, never retry or infer child success data.

    Gates receive detached public ``(phase,context)`` and must return exactly True.
    Actual private loading belongs only inside the child's unchanged Session.
    Parent callbacks are cooperative; an external owner must bound the parent.
    """
    c=validate(contract);need(callable(qualification_gate) and callable(resource_guard) and callable(monotonic))
    root=Path(c['artifact_root']);digest=hashlib.sha256(canonical(c)).hexdigest()
    report=dict(kind='nldas_owned_offline_worker_report_v1',status='HOLD',failure_category=None,
        spawned=False,child=None,request_identity=None,receipt_identity=None,receipt_bytes=0,
        receipt_reserved_bytes=0,request_reserved_bytes=0,request_retained_bytes=0,
        cleanup_proven=False,selected_month_indices=c['selected_months'],
        contract_sha256=digest,limits=c['limits'],child_outcome_qualified=False,
        parent_private_credentials_read=False,parent_diagnostics_retained=False,**FLAGS)
    context=dict(contract_sha256=digest,selected_month_indices=c['selected_months'],
        maximum_request_bytes=8192,maximum_supervisor_receipt_bytes=RESERVE,scope='OFFLINE_FIXTURE_ONLY')
    proc=witness=slot_stamp=None
    review_end=hard_end=cleanup_end=None
    def read_clock():
        value=monotonic();need(type(value) in (int,float) and math.isfinite(value))
        return value
    def clock(closeout=False):
        value=read_clock()
        if value >= c['closeout_deadline' if closeout else 'review_deadline']:
            raise RuntimeError('CLOSEOUT_EXPIRED' if closeout else 'REVIEW_EXPIRED')
        real_end=hard_end if closeout else review_end
        if real_end is not None and time.monotonic()>=real_end:
            raise RuntimeError('CLOSEOUT_EXPIRED' if closeout else 'REVIEW_EXPIRED')
        return value
    def admit(phase,closeout=False):
        clock(closeout)
        if not closeout:
            need(qualification_gate(phase,json.loads(canonical(context))) is True);clock()
        need(resource_guard(phase,json.loads(canonical(context))) is True);clock(closeout)
        if not closeout:need(qualification_gate(phase,json.loads(canonical(context))) is True);clock()
    try:
        admit('INITIAL')
        review_end=time.monotonic()+c['review_deadline']-clock()
        hard_end=time.monotonic()+c['closeout_deadline']-clock(True)
        st=root.lstat();need(root.resolve()==root and stat.S_ISDIR(st.st_mode)
            and st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o700)
        for ref in [c['interpreter'],c['entry'],*c['sources']]:
            need(identity(ref['path'],maximum=32*1024**2 if ref is c['interpreter'] else 1024**2)==ref)
        admit('BEFORE_PUBLICATION')
        # Reserve/exposure precedes publication: a short write or directory
        # fsync failure must never become an asserted zero retained byte count.
        report['receipt_reserved_bytes']=RESERVE;report['receipt_bytes']=None
        slot_stamp=_new(root/'supervisor.receipt.json',bytes(RESERVE))
        request=dict(kind='nldas_owned_offline_child_request_v1',contract_sha256=digest,
            interpreter=c['interpreter'],entry=c['entry'],sources=c['sources'],
            selected_month_indices=c['selected_months'],payload=c['child_payload'],limits=c['limits'],
            review_deadline_real=review_end,closeout_deadline_real=hard_end,**FLAGS)
        raw=canonical(request);need(len(raw)<=8192)
        report['request_reserved_bytes']=8192;report['request_retained_bytes']=None
        _new(root/'child.request.json',raw)
        report['request_identity']=dict(path=str(root/'child.request.json'),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
        report['request_retained_bytes']=len(raw)
        admit('BEFORE_SPAWN')
        clock();clock(True)
        wall_end=min(time.monotonic()+c['limits']['wall_seconds'],review_end)
        # Do not lose a just-created child to a signal between fork/exec and the
        # assignment of its Popen handle. Act on pending TERM after ownership.
        _signal_state['spawning']=True
        try:
            proc=subprocess.Popen([c['interpreter']['path'],'-I','-B','-c',_BOOTSTRAP,
                str(root/'child.request.json'),report['request_identity']['sha256']],
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                start_new_session=True,env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','PYTHONDONTWRITEBYTECODE':'1'})
            report['spawned']=True
            candidate=_proc(proc.pid)
            need(candidate is not None and candidate['ppid']==os.getpid() and candidate['pgid']==proc.pid)
            witness=candidate
            report['child']={k:witness[k] for k in ('pid','start_ticks','pgid')}
        finally:_signal_state['spawning']=False
        if _signal_state['seen']:raise _ParentTerminated()
        timed=False
        while _same(proc.pid,witness)['state'] not in ('Z','X'):
            if time.monotonic()>=wall_end or read_clock()>=c['review_deadline']:
                timed=True;break
            time.sleep(min(.02,max(0,wall_end-time.monotonic())))
        cleanup_end=min(hard_end,time.monotonic()+c['limits']['term_seconds']+c['limits']['kill_seconds'])
        clean,method,code=_cleanup(proc,witness,c['limits'],cleanup_end)
        report['cleanup_proven']=clean;report['child'].update(exit_code=code,termination=method)
        if timed:report['failure_category']='CHILD_WALL_DEADLINE_REACHED'
        elif not clean:report['failure_category']='OWNED_CLEANUP_UNPROVEN'
        elif code!=0:report['failure_category']='CHILD_EXIT_REFUSED'
        else:report['status']='CHILD_COMPLETED'
    except _ParentTerminated:
        report['failure_category']='SUPERVISOR_TERMINATED'
    except BaseException:
        if report['failure_category'] is None:report['failure_category']='ADMISSION_OR_EXECUTION_REFUSED'
    finally:
        _signal_state['cleanup']=True
        if proc is not None and proc.returncode is None:
            try:
                if cleanup_end is None:
                    cleanup_end=min(hard_end or time.monotonic()+2,
                        time.monotonic()+c['limits']['term_seconds']+c['limits']['kill_seconds'])
                if witness is None:
                    method,code=_unverified_cleanup(proc,c['limits'],cleanup_end)
                    clean=False
                    report['child']=dict(pid=proc.pid,start_ticks=None,pgid=None)
                else:clean,method,code=_cleanup(proc,witness,c['limits'],cleanup_end)
                report['cleanup_proven']=clean
                if report['child'] is not None:report['child'].update(exit_code=code,termination=method)
                if not clean:report['failure_category']='OWNED_CLEANUP_UNPROVEN'
            except BaseException:
                report['cleanup_proven']=False;report['failure_category']='OWNED_CLEANUP_UNPROVEN'
        report['termination_signal_observed']=_signal_state['seen']
        if slot_stamp is not None:
            try:
                admit('BEFORE_CLOSEOUT',True)
                event=json.loads(canonical(report));event['receipt_identity']=None;event['receipt_bytes']=None
                raw=canonical(event);need(len(raw)<=RESERVE)
                path=root/'supervisor.receipt.json';fd=os.open(path,os.O_WRONLY|os.O_NOFOLLOW)
                try:
                    need(_stamp(os.fstat(fd))==slot_stamp and _stamp(path.lstat())==slot_stamp)
                    with os.fdopen(fd,'wb',closefd=False) as out:
                        need(out.write(raw)==len(raw));out.flush();os.ftruncate(fd,len(raw));os.fsync(fd)
                finally:os.close(fd)
                report['receipt_identity']=dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
                report['receipt_bytes']=len(raw)
                clock(True)
            except BaseException:
                report['status']='HOLD';report['failure_category']='SUPERVISOR_CLOSEOUT_REFUSED'
    report['termination_signal_observed']=_signal_state['seen']
    return report


def run_owned(*,contract,qualification_gate,resource_guard,monotonic=time.monotonic):
    """Run the offline seam with scoped main-thread SIGTERM cleanup.

    The first TERM interrupts ordinary work with a fixed control exception.
    Repeated TERM is suppressed during already bounded cleanup/closeout; the
    caller's original handler is restored. SIGKILL, host failure and deliberately
    escaped process groups are outside this guarantee. Parent gate callbacks
    remain cooperative and require a separate external owner/time bound.
    """
    need(threading.current_thread() is threading.main_thread())
    previous=signal.getsignal(signal.SIGTERM)
    state=dict(seen=False,spawning=False,cleanup=False)
    def terminate(signum,frame):
        first=not state['seen'];state['seen']=True
        if first and not state['spawning'] and not state['cleanup']:
            raise _ParentTerminated()
    signal.signal(signal.SIGTERM,terminate)
    try:
        return _run_owned(contract=contract,qualification_gate=qualification_gate,
            resource_guard=resource_guard,monotonic=monotonic,_signal_state=state)
    finally:signal.signal(signal.SIGTERM,previous)
