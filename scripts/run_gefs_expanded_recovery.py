#!/usr/bin/env python3
"""Finite metadata successor preserving a closed partial execution and its costs."""
from __future__ import annotations
import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

import run_gefs_expanded_metadata as e
from run_gefs_native_packet import canonical, identity, checked, read, write_new, replace_state, need, now

MIB=e.MIB
ROOT=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_recovery_20261212_r01')
OLD_ROOT=e.ROOT
FLAGS=e.FLAGS
Budget=e.Budget
selected_ranges=e.selected_ranges
replay_ledger=e.replay_ledger
BODY_CAP=e.BODY_CAP
HEADER_CAP=e.HEADER_CAP
INDEX_CAP=e.INDEX_CAP
RESPONSE_HEADER_CAP=e.RESPONSE_HEADER_CAP
HELPERS=('run_gefs_native_packet.py','run_gefs_expanded_metadata.py',
    'inventory_rolling_gefs_metadata.py','guard_gefs_existing_parent.py',
    'supervise_gefs_partial_batches.py','audit_gefs_expanded_phase.py',
    'gefs_expanded_recovery_resources.py','prepare_gefs_expanded_recovery.py',
    'audit_gefs_expanded_recovery.py')


def strict_flags(value):
    need(all(type(value.get(k)) is type(v) and value[k]==v for k,v in FLAGS.items()),
         'Recovery cannot change fitting, adoption or preservation flags')


def query_order(rows):
    result=[]
    for row in rows:
        task=row['task']; url=task['url']
        # Reuse the qualified source-key and archive selector, without its
        # unconditional paired-request assumption.
        original=dict(parent_key=row['parent_key'],task=task,needed_requests=[
            dict(method=m,url=u,historical_count=0,request_is_first_attempt=True,
                 recovery_review_required=False) for m,u in [('HEAD',url),('GET',url+'.idx')]])
        e.query_order([original])
        methods=row['needed_methods']
        need(methods in (['HEAD','GET'],['GET']), 'Exact paired or inherited-HEAD mode required')
        need((methods==['GET'])==(row['head_reuse'] is not None), 'Inherited HEAD mode differs')
        result.extend((method,url if method=='HEAD' else url+'.idx') for method in methods)
    need(len(result)==len(set(result)), 'Repeated recovery query refused')
    return result


def inherited_head(row):
    witness=row['head_reuse']; need(type(witness) is dict, 'Inherited HEAD witness required')
    checked(witness['source']); path=checked(witness['ledger'])
    with path.open('rb') as stream:
        events=[json.loads(line) for line in stream]
    allowed=[(x['method'],x['url']) for x in events if x['event']=='metadata_request']
    need(len(allowed)==len(set(allowed)), 'Repeated inherited metadata query')
    replay=replay_ledger(path,allowed); costs=replay['costs']
    need(costs['requests']==costs['settled'] and costs['unsettled_requests']==0
         and costs['uncertain_body_bytes']==costs['uncertain_header_bytes']==0,
         'Inherited HEAD ledger has unsettled or uncertain exposure')
    need(set(replay['responses'])=={str(i) for i in range(1,len(allowed)+1)},
         'Every inherited request requires an actual response record')
    rid=witness['request_id']; ordinal=int(rid)
    need(str(ordinal)==rid and 1<=ordinal<=len(allowed)
         and allowed[ordinal-1]==('HEAD',row['task']['url']), 'Inherited HEAD method, URL or ordinal differs')
    response=replay['responses'][rid]
    need(response==witness['response'] and response['status']==200
         and all(x['status']==200 for x in replay['responses'].values()), 'Inherited response changed')
    headers=response['headers']; generation=dict(size=int(headers['Content-Length']),
        etag=headers['ETag'],last_modified=headers['Last-Modified'])
    need(generation==witness['generation'] and generation['size']>0
         and isinstance(generation['etag'],str) and generation['etag'], 'Inherited parent generation differs')
    return generation


def audit_chunk(a,name,rows,receipt):
    strict_flags(receipt); output=Path(a['root'])/'metadata'/('chunk='+name)
    need(receipt['kind']=='gefs_expanded_recovery_chunk_receipt_v1' and receipt['status']=='PASS'
         and receipt['chunk']==name and receipt['source']==a['source']
         and receipt['handoff']==a['plan'] and receipt['scope_plan']==a['scope_plan']
         and receipt['ledger']['path']==str(output/'requests.jsonl'), 'Recovery receipt lineage differs')
    allowed=query_order(rows); replay=replay_ledger(checked(receipt['ledger']),allowed)
    need(replay['order']==allowed and replay['costs']==receipt['costs']
         and replay['costs']['requests']==replay['costs']['settled']==len(allowed)
         and replay['costs']['uncertain_body_bytes']==replay['costs']['uncertain_header_bytes']
         ==replay['costs']['unsettled_requests']==0, 'Recovery request replay incomplete')
    need(len(receipt['parent_results'])==len(rows), 'Incomplete recovery parent domain')
    cursor=0; total=0
    for row,ref in zip(rows,receipt['parent_results']):
        value=read(checked(ref)); strict_flags(value); key=hashlib.sha256(row['parent_key'].encode()).hexdigest()
        need(ref['path']==str(output/'parents'/(key+'.json')) and value['task']==row['task']
             and value['source']==a['source'] and value['handoff']==a['plan']
             and value['scope_plan']==a['scope_plan']
             and value['request_ledger_path']==str(output/'requests.jsonl')
             and value['kind']=='rolling_gefs_parent_metadata_inventory'
             and type(value['native_cache_bytes']) is int and value['native_cache_bytes']==0
             and value['index_retrieval']=='current_index_GET'
             and value['inherited_head']==row['head_reuse'], 'Recovery parent path or lineage differs')
        if row['head_reuse'] is None:
            cursor+=1; head=replay['responses'][str(cursor)]; need(head['status']==200)
            h=head['headers']; generation=dict(size=int(h['Content-Length']),etag=h['ETag'],last_modified=h['Last-Modified'])
            need(value['parent_retrieval']=='current_HEAD')
        else:
            generation=inherited_head(row); need(value['parent_retrieval']=='inherited_closed_HEAD')
        cursor+=1; index=replay['responses'][str(cursor)]; need(index['status']==200)
        raw=checked(value['index_payload']).read_bytes()
        need(value['parent']==generation and len(raw)==int(index['headers']['Content-Length'])
             and value['index_payload']['path']==str(output/'indexes'/(key+'.idx')))
        ranges=selected_ranges(row['task'],raw,generation['size'])
        need(ranges==value['ranges'] and value['selected_native_bytes']==sum(x['end']-x['start']+1 for x in ranges))
        total+=value['selected_native_bytes']
    need(cursor==len(allowed))
    return dict(kind='gefs_expanded_recovery_chunk_acceptance_v1',status='PASS',chunk=name,
        scope_plan=a['scope_plan'],handoff=a['plan'],source=a['source'],receipt=identity(output/'receipt.json'),
        ledger=receipt['ledger'],parents=len(rows),fields=2*len(rows),selected_native_bytes=total,
        costs=replay['costs'],independent_literal_range_replay=True,independent_ledger_replay=True,**FLAGS)


def authority(path,*,check_clock=True):
    a=read(path); strict_flags(a)
    need(a['kind']=='gefs_expanded_recovery_authority_v1' and a['root_review_approved'] is True
         and a['root']==str(ROOT) and Path(a['source']['path'])==Path(__file__).resolve())
    need(a['maximum_requests']==4689 and a['wall_seconds']==28800
         and a['caps']==dict(body_bytes=BODY_CAP,header_bytes=HEADER_CAP,index_bytes=INDEX_CAP,
             response_header_bytes=RESPONSE_HEADER_CAP,chunk_seconds=3600,exact_attempts=1))
    if check_clock:need(datetime.now(timezone.utc)<datetime.fromisoformat(a['expires_utc']), 'Recovery authority expired')
    for ref in a['sources']:checked(ref)
    need(a['source'] in a['sources']); checked(a['source'])
    plan=read(checked(a['plan'])); profile=read(checked(a['resource_profile']))
    need(plan['kind']=='gefs_expanded_recovery_manifest_v1' and plan['scope_plan']==a['scope_plan']
         and a['groups']==plan['groups'] and a['prior_costs']==plan['prior_costs']
         and profile['scope_plan']==a['scope_plan'])
    expected=query_order(plan['rows']); need(len(plan['rows'])==2345 and len(expected)==4689)
    need([(x['method'],x['url']) for x in plan['requests']]==expected
         and all(type(x['ancestral_exact_attempts']) is int and x['ancestral_exact_attempts']==0 for x in plan['requests']))
    indices=[i for g in a['groups'] for i in g['row_indices']]
    need(indices==list(range(2345)) and len(a['groups'])==11
         and [g['name'] for g in a['groups']]==['2022-%02d'%i for i in range(2,13)])
    need(plan['rows'][0]['needed_methods']==['GET']
         and sum(r['head_reuse'] is not None for r in plan['rows'])==1
         and len(plan['completed_parent_records'])==2863)
    need(a['prior_costs']==dict(requests=5727,settled=5727,body_bytes=15773382,header_bytes=2293066,
         uncertain_body_bytes=0,uncertain_header_bytes=0,unsettled_requests=0))
    need(plan['inherited_attempts']==222659 and plan['inherited_distinct_keys']==220556)
    completion=read(checked(a['handoff_completion'])); need(completion['status']=='PASS' and completion['manifest']==a['plan'])
    checked(a['scope_plan'])
    return a,plan,profile


def process(pid):return e.process(pid)


def _lock(text):
    path=Path(text); before=path.lstat()
    need(path.resolve()==path and stat.S_ISREG(before.st_mode) and before.st_nlink==1,
         'Original lock must exist as an unaliased regular file')
    descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    handle=os.fdopen(descriptor,'rb')
    try:
        after=os.fstat(descriptor)
        need((before.st_dev,before.st_ino)==(after.st_dev,after.st_ino))
        fcntl.flock(descriptor,fcntl.LOCK_EX|fcntl.LOCK_NB); return handle
    except BaseException:handle.close();raise


def prepare(root):
    import gefs_expanded_recovery_resources as resources
    root=Path(root); need(root==ROOT and not (root/'recovery.authority.json').exists())
    scope=identity(OLD_ROOT/'scope/metadata_plan.json')
    payloads=[(name,checked(identity(Path(__file__).resolve().parent/name)).read_bytes())
              for name in (*HELPERS,Path(__file__).name)]
    need(sum(len(raw) for _,raw in payloads)<=512*1024,'Frozen source bundle exceeds preparation admission')
    preliminary=resources.prepare_profile(root,scope); resources.guard(preliminary,incoming=512*1024,full=True)
    source_dir=root/'sources'; source_dir.mkdir(exist_ok=False)
    for name,raw in payloads:
        with (source_dir/name).open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    frozen=e._module(source_dir/'gefs_expanded_recovery_resources.py','_frozen_recovery_resource_prepare')
    profile=frozen.prepare_profile(root,scope); frozen.guard(profile,incoming=16*MIB,full=True)
    planner=e._module(source_dir/'prepare_gefs_expanded_recovery.py','_frozen_recovery_handoff_prepare')
    produced=planner.prepare(root/'handoff')
    manifest=read(checked(produced['manifest'])); sources=[identity(p) for p in sorted(source_dir.iterdir())]
    source=next(ref for ref in sources if Path(ref['path']).name==Path(__file__).name)
    profile=frozen.prepare_profile(root,scope); profile_ref=write_new(root/'recovery.resource_profile.json',profile)
    value=dict(kind='gefs_expanded_recovery_authority_v1',root_review_approved=True,root=str(root),
        source=source,sources=sources,plan=produced['manifest'],handoff_completion=produced['completion'],
        scope_plan=scope,resource_profile=profile_ref,groups=manifest['groups'],prior_costs=manifest['prior_costs'],
        maximum_requests=4689,wall_seconds=28800,
        expires_utc=(datetime.now(timezone.utc)+timedelta(seconds=29400)).isoformat(),
        caps=dict(body_bytes=BODY_CAP,header_bytes=HEADER_CAP,index_bytes=INDEX_CAP,
                  response_header_bytes=RESPONSE_HEADER_CAP,chunk_seconds=3600,exact_attempts=1),**FLAGS)
    frozen.guard(profile,incoming=len(canonical(value)),full=True)
    return dict(authority=write_new(root/'recovery.authority.json',value),frozen_source=source,**FLAGS)


def limits(worker_process):e.limits(worker_process)


def usage():
    value=resource.getrusage(resource.RUSAGE_SELF)
    return dict(cpu_user_seconds=value.ru_utime,cpu_system_seconds=value.ru_stime,
                peak_resident_kib=value.ru_maxrss)


def qualify(path):
    limits(False)
    def offline(event,args):
        if event in ('socket.connect','socket.getaddrinfo','subprocess.Popen'):raise RuntimeError('Qualification is offline')
    sys.addaudithook(offline);signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('Finite qualification')))
    signal.setitimer(signal.ITIMER_REAL,900)
    import gefs_expanded_recovery_resources as resources
    a,plan,profile=authority(path); root=Path(a['root']); locks=[]
    try:
        for p in resources.lock_paths(profile):locks.append(_lock(p))
        before=resources.guard(profile,full=True); head=inherited_head(plan['rows'][0])
        for ref in plan['completed_parent_records']:checked(ref)
        result=dict(status='PASS',source=a['source'],authority=identity(path),process=process(os.getpid()),
            inherited_head=head,resource_before=before,resource_after=resources.guard(profile,full=True),
            process_usage=usage(),actual_rlimits={k:list(resource.getrlimit(getattr(resource,k))) for k in
                ('RLIMIT_AS','RLIMIT_CPU','RLIMIT_FSIZE','RLIMIT_NOFILE')},network_requests=0,**FLAGS)
        resources.guard(profile,incoming=len(canonical(result)))
        return write_new(root/'qualification.json',result)
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        for handle in locks:handle.close()


def validate_qualification(path,a):
    q=read(Path(a['root'])/'qualification.json');strict_flags(q)
    need(q['status']=='PASS' and q['authority']==identity(path) and q['source']==a['source'] and q['network_requests']==0)
    witness=q['process'];actual=process(witness['pid'])
    need(not actual.get('alive'), 'Qualification process must physically close')
    need(witness['argv']==[sys.executable,'-B',a['source']['path'],'--authority',str(path),'--qualify'])
    need(q['actual_rlimits']==dict(RLIMIT_AS=[2*1024**3]*2,RLIMIT_CPU=[600,660],
        RLIMIT_FSIZE=[4*MIB]*2,RLIMIT_NOFILE=[128]*2))
    return q


def worker(path):
    import gefs_expanded_recovery_resources as resources
    import inventory_rolling_gefs_metadata as transport
    a,plan,profile=authority(path);root=Path(a['root']);started=time.monotonic()
    while not (root/'recovery.launch.json').exists():
        need(time.monotonic()-started<20,'Recovery launch handshake timeout');time.sleep(.05)
    launched=read(root/'recovery.launch.json')
    need(process(os.getpid())['start_ticks']==launched['worker']['start_ticks'])
    deadline=min(launched['deadline_epoch'],datetime.fromisoformat(a['expires_utc']).timestamp())
    locks=[];chunks=[];reports=[];budget=None;current=None;error=None
    def expired(*_):raise TimeoutError('Finite recovery deadline')
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGTERM,expired)
    signal.setitimer(signal.ITIMER_REAL,max(.01,deadline-time.time()))
    def guard(*,incoming=0,full=False):
        need(time.time()<deadline,'Finite overall recovery deadline')
        watcher=read(root/'recovery.watch.ready.json')['watcher'];actual=process(watcher['pid'])
        need(actual.get('alive') and actual['start_ticks']==watcher['start_ticks']
             and actual['argv']==watcher['argv'],'Independent recovery watcher absent')
        for ref in a['sources']:checked(ref)
        return resources.guard(profile,incoming=incoming,full=full,current_chunk=current)
    try:
        for text in resources.lock_paths(profile):locks.append(_lock(text))
        while not (root/'recovery.watch.ready.json').exists():
            need(time.monotonic()-started<30,'Recovery watcher handshake timeout');time.sleep(.1)
        guard(full=True);(root/'metadata').mkdir(exist_ok=True)
        for group in a['groups']:
            current=group['name'];rows=[plan['rows'][i] for i in group['row_indices']]
            until=min(deadline,time.time()+3600);signal.setitimer(signal.ITIMER_REAL,max(.01,until-time.time()))
            guard(full=True);output=root/'metadata'/('chunk='+current);output.mkdir(exist_ok=False)
            (output/'parents').mkdir();(output/'indexes').mkdir()
            prior=dict(a['prior_costs'])
            for report in reports:
                for key,value in report.items():prior[key]=prior.get(key,0)+value
            budget=Budget(output,query_order(rows),guard,time.monotonic()+until-time.time(),prior)
            replace_state(root/'recovery.heartbeat.json',dict(chunk=current,chunk_deadline_epoch=until,
                authority=identity(path),utc=now(),**FLAGS))
            refs=[]
            for row in rows:
                parent=(transport.request_once('HEAD',row['task']['url'],budget)['metadata']
                        if row['head_reuse'] is None else inherited_head(row))
                response=transport.request_once('GET',row['task']['url']+'.idx',budget)
                raw=response['body'];ranges=selected_ranges(row['task'],raw,parent['size'])
                key=hashlib.sha256(row['parent_key'].encode()).hexdigest();destination=output/'indexes'/(key+'.idx')
                guard(incoming=len(raw))
                with destination.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
                value=dict(kind='rolling_gefs_parent_metadata_inventory',task=row['task'],parent=parent,
                    index_payload=identity(destination),ranges=ranges,selected_native_bytes=sum(x['end']-x['start']+1 for x in ranges),
                    native_cache_bytes=0,parent_retrieval='current_HEAD' if row['head_reuse'] is None else 'inherited_closed_HEAD',
                    index_retrieval='current_index_GET',inherited_head=row['head_reuse'],request_ledger_path=str(budget.ledger),
                    source=a['source'],handoff=a['plan'],scope_plan=a['scope_plan'],**FLAGS)
                guard(incoming=len(canonical(value)));refs.append(write_new(output/'parents'/(key+'.json'),value))
            costs=budget.summary();budget.close();budget=None
            receipt=dict(kind='gefs_expanded_recovery_chunk_receipt_v1',status='PASS',chunk=current,
                source=a['source'],handoff=a['plan'],scope_plan=a['scope_plan'],parent_results=refs,
                ledger=identity(output/'requests.jsonl'),costs=costs,**FLAGS)
            guard(incoming=len(canonical(receipt)),full=True);receipt_ref=write_new(output/'receipt.json',receipt)
            accepted=audit_chunk(a,current,rows,receipt)
            guard(incoming=len(canonical(accepted)));accepted_ref=write_new(output/'accepted.json',accepted)
            profile=resources.close_chunk(profile,current,accepted_ref,len(rows));current=None
            guard(incoming=len(canonical(profile)),full=True)
            profile_ref=write_new(root/('recovery.profile.%02d.json'%(len(chunks)+1)),profile)
            chunks.append(dict(name=group['name'],receipt=receipt_ref,acceptance=accepted_ref));reports.append(costs)
            replace_state(root/'recovery.heartbeat.json',dict(completed_chunks=len(chunks),
                chunk_deadline_epoch=deadline,authority=identity(path),utc=now(),**FLAGS))
        costs={key:sum(x[key] for x in reports) for key in reports[0]}
        need(costs['requests']==costs['settled']==4689 and costs['unsettled_requests']==0)
        result=dict(status='PASS',authority=identity(path),source=a['source'],profile=profile_ref,chunks=chunks,
            costs=costs,wall_seconds=time.monotonic()-started,finished_utc=now(),
            actual_rlimits={k:list(resource.getrlimit(getattr(resource,k))) for k in
                ('RLIMIT_AS','RLIMIT_CPU','RLIMIT_FSIZE','RLIMIT_NOFILE')},**FLAGS)
    except BaseException as exc:
        error=exc;result=dict(status='HOLD',authority=identity(path),source=a['source'],error_type=type(exc).__name__,
            reason=str(exc),chunks=chunks,partial_costs=None if budget is None else budget.summary(),finished_utc=now(),**FLAGS)
    finally:
        if budget is not None:budget.close()
        signal.setitimer(signal.ITIMER_REAL,0);result['process_usage']=usage();write_new(root/'recovery.final.json',result)
        for handle in locks:handle.close()
    if error is not None:raise error
    return result


def launch(path):
    import supervise_gefs_partial_batches as supervision
    import gefs_expanded_recovery_resources as resources
    a,_,profile=authority(path);root=Path(a['root'])
    need(not (root/'recovery.launch.json').exists() and not (root/'recovery.final.json').exists(),
         'Spent recovery namespace cannot be relaunched')
    validate_qualification(path,a);resources.guard(profile,full=True)
    environment=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):environment[key]='1'
    source=identity(Path(__file__).resolve());args=[sys.executable,'-B',source['path'],'--authority',str(path),'--worker']
    stdout=(root/'recovery.stdout.log').open('xb');stderr=(root/'recovery.stderr.log').open('xb')
    child=None;witness=None;observer=None;observed=None
    try:
        child=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,start_new_session=True,
            preexec_fn=lambda:limits(True),env=environment)
        witness=supervision.record(child,args,source)
        write_new(root/'recovery.launch.json',dict(authority=identity(path),worker=witness,launched_utc=now(),
            deadline_epoch=time.time()+a['wall_seconds']))
        watchargs=[sys.executable,'-B',source['path'],'--authority',str(path),'--watch']
        observer=subprocess.Popen(watchargs,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            start_new_session=True,preexec_fn=lambda:limits(False),env=environment)
        observed=supervision.record(observer,watchargs,source);write_new(root/'recovery.watch.launch.json',dict(watcher=observed,utc=now()))
    except BaseException:
        if observer is not None:supervision.stop_child(observer,observed)
        if child is not None:supervision.stop_child(child,witness)
        raise
    finally:stdout.close();stderr.close()
    return dict(status='LAUNCHED',worker=witness,watcher=observed,**FLAGS)


def watch(path):
    import guard_gefs_existing_parent as pinned
    a,_,_=authority(path,check_clock=False);root=Path(a['root']);launched=read(root/'recovery.launch.json');target=launched['worker']
    own=process(os.getpid());own.update(source=a['source'])
    write_new(root/'recovery.watch.ready.json',dict(watcher=own,utc=now()))
    signals=[];audit=None;failure=None;overall=launched['deadline_epoch']
    def expired(*_):raise TimeoutError('Finite recovery watcher lifetime')
    signal.signal(signal.SIGALRM,expired);signal.setitimer(signal.ITIMER_REAL,max(.01,overall-time.time()+600))
    try:
        while pinned._live(target,pinned.process_identity):
            deadline=overall;heartbeat=root/'recovery.heartbeat.json'
            if heartbeat.exists():
                state=read(heartbeat);need(state['authority']==identity(path));deadline=min(deadline,state['chunk_deadline_epoch'])
            if time.time()>=deadline:
                for number,pause in ((signal.SIGTERM,15),(signal.SIGKILL,5)):
                    if not pinned._live(target,pinned.process_identity):break
                    def permitted():checked(target['source']);need(time.time()>=deadline)
                    replace_state(root/'recovery.watch.signal.json',dict(pid=target['pid'],signal=number,utc=now()))
                    pinned._send_pinned(target,number,permitted);signals.append(number);until=time.monotonic()+pause
                    while time.monotonic()<until and pinned._live(target,pinned.process_identity):time.sleep(.2)
                break
            time.sleep(5)
        need(not pinned._live(target,pinned.process_identity) and not signals,'Recovery required a forced closure')
        for ref in a['sources']:checked(ref)
        def offline(event,args):
            if event in ('socket.connect','socket.getaddrinfo','subprocess.Popen'):raise RuntimeError('Recovery closeout is offline')
        sys.addaudithook(offline)
        from audit_gefs_expanded_recovery import audit_phase
        audit=audit_phase(path)
    except BaseException as exc:failure=dict(error_type=type(exc).__name__,reason=str(exc))
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        result=dict(status='PASS' if audit is not None and failure is None else 'HOLD',
            process_closed=not pinned._live(target,pinned.process_identity),signals=signals,audit=audit,failure=failure,
            finished_utc=now(),process_usage=usage(),actual_rlimits={k:list(resource.getrlimit(getattr(resource,k))) for k in
                ('RLIMIT_AS','RLIMIT_CPU','RLIMIT_FSIZE','RLIMIT_NOFILE')},**FLAGS)
        write_new(root/'recovery.watch.final.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root');parser.add_argument('--authority')
    modes=parser.add_mutually_exclusive_group(required=True)
    for name in ('prepare','qualify','launch','worker','watch','audit'):modes.add_argument('--'+name,action='store_true')
    args=parser.parse_args()
    if args.prepare:need(args.root);result=prepare(args.root)
    else:
        need(args.authority)
        if args.audit:
            from audit_gefs_expanded_recovery import audit_phase
            result=audit_phase(args.authority)
        else:result=qualify(args.authority) if args.qualify else launch(args.authority) if args.launch else worker(args.authority) if args.worker else watch(args.authority)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
