#!/usr/bin/env python3
"""Source-bound entry for one finite, qualified metadata continuation.

No default CLI action, retry, native download or fitting is provided. A distinct
production grant follows the actual owned offline qualification. Existing
records, spending, sources, locks, logical quotas and finite UTC clocks persist.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
from datetime import datetime,timezone,timedelta
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

import gefs_partial_resources as resources
import supervise_gefs_partial_batches as supervision

MIB=1024**2
ROOT=resources.NEW_ROOT
AUTHORITY=ROOT/'resource.authority.json'
_MODULES={}
FLAGS=dict(native_GRIB_GETs=0,source_adopted=False,input_release_promoted=False,
    fitting_authorized=False,model_fits_started=0,automatic_restarts=0,retries_authorized=False,
    article_changed=False,reference_fits_modified=False,old_allowances_reset=False)


def need(ok):
    if not ok:raise ValueError('PARTIAL_ENTRY_REFUSED')


def utc():return datetime.now(timezone.utc)


def control(path):
    until=time.monotonic()+2
    while True:
        try:return supervision.read(path)
        except (ValueError,OSError):
            need(time.monotonic()<until);time.sleep(.01)


def no_network_or_children(*,network):
    def audit(event,args):
        if event in ('subprocess.Popen','os.system','os.posix_spawn','os.fork','os.exec'):
            raise RuntimeError('PARTIAL_CHILD_DESCENDANTS_FORBIDDEN')
        if network and event in ('socket.connect','socket.getaddrinfo','socket.gethostbyname','socket.gethostbyaddr'):
            raise RuntimeError('PARTIAL_OFFLINE_NETWORK_FORBIDDEN')
    sys.addaudithook(audit)


def load(ref,name):
    resources.checked(ref,256*MIB)
    key=(ref['path'],ref['sha256'])
    if key not in _MODULES:
        sys.path.insert(0,str(Path(ref['path']).parent))
        spec=importlib.util.spec_from_file_location(name,ref['path'])
        module=importlib.util.module_from_spec(spec);sys.modules[name]=module
        spec.loader.exec_module(module);_MODULES[key]=module
    return _MODULES[key]


def _stamp(path):
    path=Path(path);s=path.lstat()
    need(path==path.resolve() and stat.S_ISREG(s.st_mode) and s.st_nlink==1)
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)


class Context:
    def __init__(self,authority_path):
        need(Path(authority_path)==AUTHORITY)
        self.authority_ref=resources.identity(AUTHORITY,256*1024)
        self.authority,self.spec=resources._authority(AUTHORITY)
        need(str(Path('/proc/self/exe').resolve())==self.spec['interpreter_ref']['path']
             and str(Path(sys.executable).resolve())==self.spec['interpreter_ref']['path'])
        resources.checked(self.spec['interpreter_ref'],32*MIB)
        self.publish=supervision.ReservedPublisher(ROOT,self.authority['slots'])
        self.copies={Path(ref['path']).name:ref for ref in self.authority['source_copies']}
        self.source=resources.identity(Path(__file__).resolve())
        need(self.source==self.authority['child_source'])
        self.handoff=resources.bound(self.copies['handoff.json'],MIB)
        self.projection=resources.bound(self.copies['projection.json'],MIB)
        need(self.handoff['kind']=='gefs_partial_metadata_handoff_v1'
             and self.projection['status']=='PROJECTED_NOT_AUTHORIZED'
             and self.projection['handoff']==self.spec['handoff_ref']
             and self.projection['full_ancestry_replayed'] is True
             and self.projection['projection_queries']==755)
        self.handoff_hash=hashlib.sha256(resources.canonical(self.handoff)).hexdigest()
        need(self.handoff_hash==self.spec['handoff_ref']['sha256']
             and len(resources.canonical(self.handoff))==self.spec['handoff_ref']['bytes']
             and len(self.projection['projection'])==755
             and hashlib.sha256(resources.canonical(self.projection['projection'])).hexdigest()==self.projection['projection_sha256']
             and all(row['method'] in ('HEAD','GET') and type(row['historical_count']) is int
                     and 0<=row['historical_count']<2 for row in self.projection['projection']))
        self.counts={(row['method'],row['url']):row['historical_count'] for row in self.projection['projection']}
        need(len(self.counts)==755 and set(self.counts)==set(map(tuple,self.handoff['residual_requests'])))
        self.witnesses={path:tuple(value) for path,value in self.projection['immutable_stat_witnesses'].items()}
        refs=[self.authority_ref,*self.authority['source_copies'],*self.spec['source_bindings']]
        for ref in refs:
            resources.checked(ref,256*MIB)
            self.witnesses[ref['path']]=_stamp(ref['path'])
        self.plan=resources.bound(self.handoff['original_plan'],128*1024)

    def check(self,*,observer=False,parent=False,after_review=False):
        deadline=datetime.fromisoformat(self.spec['review_utc'])
        if after_review:deadline=deadline+timedelta(seconds=360)
        need(utc()<deadline and utc()<datetime.fromisoformat(self.spec['expires_utc']))
        for path,witness in self.witnesses.items():need(_stamp(path)==witness)
        if observer:
            launch=control(ROOT/'watch.launch.json')
            need(launch is not None and supervision.live(launch['process']))
            heartbeat=control(ROOT/'watch.heartbeat.json')
            need(heartbeat is not None and heartbeat['status']=='OBSERVING'
                 and 0<=(utc()-datetime.fromisoformat(heartbeat['at_utc'])).total_seconds()<60)
            need(control(ROOT/'watch.final.json') is None)
        if parent:
            owner=control(ROOT/'parent.started.json')
            need(owner is not None and supervision.live(owner['process'])
                 and owner['authority']==self.authority_ref)
        return True

    def modules(self):
        import gefs_partial_batch as core
        need(resources.identity(Path(core.__file__).resolve())==self.copies['gefs_partial_batch.py'])
        worker=load(self.plan['sources']['worker'],'_partial_entry_worker')
        selector=load(self.plan['sources']['selector'],'_partial_entry_selector')
        adapter=load(self.plan['sources']['legacy_adapter'],'_partial_entry_capture')
        compatibility=load(self.plan['sources']['role_compatibility'],'_partial_entry_roles')
        controller=load(self.plan['source'],'_partial_entry_closed_controller')
        return core,worker,selector,adapter,compatibility,controller

    def selected(self,number):
        return [self.handoff['rows'][i] for i in self.handoff['batch_row_indices'][number-1]]

    def contract(self,number):
        return dict(kind='gefs_partial_batch_contract_v1',source=self.copies['gefs_partial_batch.py'],
            handoff_sha256=self.handoff_hash,batch_number=number,output_root=self.spec['output_roots'][number-1],
            review_utc=self.spec['review_utc'],expires_utc=self.spec['expires_utc'],
            acquisition_seconds=7200,qualification_only=False)

    def prior(self,number):
        values=[]
        for ordinal in range(1,number):
            proof=control(ROOT/('batch%02d.accepted.json'%ordinal))
            need(proof is not None and proof['status']=='PASS' and proof['batch_number']==ordinal
                 and proof['source']==self.source and proof['authority']==self.authority_ref)
            launch=control(ROOT/('batch%02d.launch.json'%ordinal))
            exit_value=control(ROOT/('batch%02d.exit.json'%ordinal))
            need(launch is not None and exit_value is not None and exit_value['exit_code']==0
                 and exit_value['launch']==launch and proof['closed_process']==launch['process']
                 and not supervision.live(launch['process']))
            output=Path(self.spec['output_roots'][ordinal-1])
            need(proof['receipt']==resources.identity(output/'receipt.json',128*1024)
                 and proof['ledger']==resources.identity(output/'requests.jsonl',8*MIB)
                 and (output/'cleanup.reserve').read_bytes()==bytes(32768))
            receipt=resources.bound(proof['receipt'],128*1024)
            need(receipt['ledger']==proof['ledger'] and receipt['batch_number']==ordinal)
            values.append(receipt)
        return values


@contextmanager
def ownership(context,worker):
    """Four actual original locks; expose only the three family FD witnesses."""
    manifest=resources.bound(context.plan['resource_manifest'])
    family=Path(manifest['family_claim']['path']).parent.parent
    paths=[resources.META/'.owner.lock',family/'.owner.lock',
           Path(manifest['runtime'])/'.worker.lock',worker.OLD_CAMPAIGN/'.campaign.lock']
    streams=[]
    try:
        for path in paths:
            need(path==path.resolve() and path.is_file() and not path.is_symlink())
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW);stream=os.fdopen(fd,'rb');streams.append(stream)
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            before=os.fstat(fd);current=path.lstat()
            need(before.st_nlink==current.st_nlink==1 and
                 (before.st_dev,before.st_ino)==(current.st_dev,current.st_ino))
        actual=supervision.pinned.process_identity(os.getpid())
        need(actual['alive'] and context.source['path'] in actual['argv'])
        yield dict(pid=os.getpid(),start_ticks=actual['start_ticks'],source=context.source,
            fds={str(path):stream.fileno() for path,stream in zip(paths[1:],streams[1:])})
    finally:
        for stream in reversed(streams):stream.close()


def production_grant(context):
    grant=control(ROOT/'production.grant.json')
    qualification=control(ROOT/'qualification.json')
    observed=control(ROOT/'qualification.exit.json')
    need(grant is not None and grant['kind']=='gefs_partial_production_grant_v1'
         and grant['root_review_approved'] is True and grant['metadata_queries_authorized']==755
         and grant['authority']==context.authority_ref and grant['handoff_sha256']==context.handoff_hash
         and grant['review_utc']==context.spec['review_utc'] and grant['expires_utc']==context.spec['expires_utc']
         and grant['source']==context.source and grant['qualification']==resources.identity(ROOT/'qualification.json')
         and grant['qualification_exit']==resources.identity(ROOT/'qualification.exit.json')
         and observed is not None and observed['kind']=='gefs_partial_qualification_observed_exit_v1'
         and type(observed['exit_code']) is int and observed['exit_code']==0 and observed['process_closed'] is True
         and observed['launch']==control(ROOT/'qualification.launch.json')
         and observed['launch']['process']['source']==context.source
         and observed['launch']['authority']==context.authority_ref
         and observed['launch']['network_prohibited'] is True
         and not supervision.live(observed['launch']['process'])
         and qualification is not None and qualification['status']=='PASS_OWNED_OFFLINE_CAPTURE'
         and qualification['authority']==context.authority_ref and qualification['source']==context.source
         and qualification['rows']==2 and qualification['simulated_requests']==3
         and qualification['new_HTTP_requests']==0 and qualification['scientific_evidence'] is False
         and qualification['actual_metadata_spending_unchanged'] is True
         and qualification['independent_audit']['status']=='PASS'
         and qualification['independent_audit']['parents']==2 and qualification['independent_audit']['requests']==3
         and qualification['session']['fresh_full_inventory_every_guard'] is True
         and qualification['session']['actual_new_source_and_original_FLOCKs_each_guard'] is True
         and all(type(qualification.get(key)) is type(value) and qualification.get(key)==value for key,value in FLAGS.items())
         and all(type(grant.get(key)) is type(value) and grant.get(key)==value for key,value in FLAGS.items()))
    return grant


def qualify(context):
    no_network_or_children(network=True)
    core,worker,selector,adapter,compatibility,_=context.modules()
    module=load(context.copies['qualify_gefs_partial_capture.py'],'_partial_actual_offline_qualification')
    need(control(ROOT/'qualification.json') is None)
    with ownership(context,worker) as owned:
        session=resources.make_session(AUTHORITY,owned,context.spec['output_roots'][0])
        context.check()
        result=module.qualify(context.plan,context.handoff,context.projection,worker,selector,adapter,
            compatibility,lambda incoming=0:session.guard(packet_incoming=incoming),ROOT)
        context.check();session.guard(packet_incoming=64*1024)
        result.update(kind='gefs_partial_owned_offline_qualification_v1',status='PASS_OWNED_OFFLINE_CAPTURE',
            authority=context.authority_ref,source=context.source,finished_utc=utc().isoformat(),
            session=session.qualification_summary(),**FLAGS)
        context.publish('qualification.json',result)
    return 0


def child(context,number):
    no_network_or_children(network=False)
    need(1<=number<=3);production_grant(context)
    core,worker,selector,adapter,compatibility,controller=context.modules()
    until=time.monotonic()+120
    while True:
        launch=control(ROOT/('batch%02d.launch.json'%number))
        if launch is not None:break
        context.check(observer=True,parent=True);need(time.monotonic()<until);time.sleep(.1)
    own=supervision.pinned.process_identity(os.getpid())
    need(launch['process']['pid']==os.getpid() and launch['process']['start_ticks']==own['start_ticks']
         and launch['process']['argv']==own['argv'] and launch['process']['source']==context.source)
    previous=context.prior(number)
    with ownership(context,worker) as owned:
        session=resources.make_session(AUTHORITY,owned,context.spec['output_roots'][number-1])
        def gate(phase,details):
            context.check(observer=True,parent=True)
            need(production_grant(context) is not None)
            current=control(ROOT/('batch%02d.launch.json'%number))
            need(current==launch and context.prior(number)==previous)
            return True
        def publish(path,value):
            raw=resources.canonical(value);resources._write_new(path,raw)
            return resources.identity(path,128*1024)
        def audit(rows,refs,ledger):return controller.audit_records(context.plan,rows,refs,ledger)
        domain=core.evidence.query_domain(context.selected(number))
        result=core.run_batch(context.contract(number),context.handoff,worker=worker,selector=selector,
            capture_adapter=adapter,compatibility=compatibility,source_gate=gate,guard=session.guard,
            transport=worker.request_once,publish=publish,audit_records=audit,
            historical_projection={query:context.counts[query] for query in domain},prior_receipts=previous)
    value,kind=core.receipt_detail(result)
    return 0 if kind=='NORMAL_RECEIPT' and value['status']=='PHASE_COMPLETE' else 2


def closed_batch(context,number,launch,exit_value):
    core,worker,_,_,_,controller=context.modules()
    context.check(observer=True)
    need(exit_value['exit_code']==0 and exit_value['launch']==launch and not supervision.live(launch['process']))
    output=Path(context.spec['output_roots'][number-1]);reserve=output/'cleanup.reserve'
    need(resources.identity(reserve)['bytes']==32768 and reserve.read_bytes()==bytes(32768))
    receipt_ref=resources.identity(output/'receipt.json',128*1024);receipt=resources.bound(receipt_ref,128*1024)
    detail,kind=core.receipt_detail(receipt)
    need(kind=='NORMAL_RECEIPT' and detail['status']=='PHASE_COMPLETE' and detail['error_category'] is None
         and detail['batch_number']==number and detail['source']==context.copies['gefs_partial_batch.py']
         and detail['qualification_only'] is False)
    rows=context.selected(number);domain=core.evidence.query_domain(rows)
    core.scope(context.contract(number),context.handoff,{query:context.counts[query] for query in domain},context.prior(number))
    need(detail['ledger']==resources.identity(output/'requests.jsonl',8*MIB)
         and set(detail['parent_results'])=={row['task']['source_key'] for row in rows})
    audit=controller.audit_records(context.plan,rows,detail['parent_results'],output/'requests.jsonl')
    need(audit['status']=='PASS' and audit['parents']==len(rows) and audit['requests']==len(domain)
         and audit['totals']==detail['new_costs'])
    before=dict(context.handoff['inherited_costs'])
    for previous in context.prior(number):
        for key in before:before[key]+=previous['new_costs'][key]
    need(detail['cumulative_costs']=={key:before[key]+detail['new_costs'][key] for key in before}
         and all(type(detail.get(key)) is type(value) and detail.get(key)==value for key,value in core.FLAGS.items()))
    for row in rows:
        if 'journal_derived_parent_evidence' in row:
            parent=resources.bound(detail['parent_results'][row['task']['source_key']])
            need(parent['journal_derived_parent_evidence']==row['journal_derived_parent_evidence'])
    return dict(kind='gefs_partial_closed_batch_acceptance_v1',status='PASS',batch_number=number,
        receipt=receipt_ref,ledger=detail['ledger'],audit=audit,source=context.source,
        authority=context.authority_ref,closed_process=launch['process'],finished_utc=utc().isoformat(),**FLAGS)


def minimal_environment():
    return dict(PATH='/usr/bin:/bin',LANG='C.UTF-8',PYTHONDONTWRITEBYTECODE='1',
                OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')


def command(mode,*extra):
    return [sys.executable,'-B',str(Path(__file__).resolve()),'--authority',str(AUTHORITY),mode,*map(str,extra)]


def parent(context):
    production_grant(context);context.check()
    resources.check_admission(AUTHORITY)
    actual=supervision.pinned.process_identity(os.getpid());need(actual['alive'])
    owner={key:actual[key] for key in ('pid','start_ticks','argv')};owner['source']=context.source
    context.publish('parent.started.json',dict(kind='gefs_partial_parent_started_v1',process=owner,
        authority=context.authority_ref,started_utc=utc().isoformat(),**FLAGS))
    args=command('--watchdog')
    watcher=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
        start_new_session=True,env=minimal_environment())
    witness=supervision.record(watcher,args,context.source)
    context.publish('watch.launch.json',dict(kind='gefs_partial_watch_launch_v1',process=witness,at_utc=utc().isoformat()))
    until=time.monotonic()+30
    while control(ROOT/'watch.heartbeat.json') is None:
        need(watcher.poll() is None and time.monotonic()<until);time.sleep(.1)
    context.check(observer=True)
    signal.alarm(0)  # The independently recorded watcher now covers the parent.
    contract=dict(kind='gefs_partial_supervisor_contract_v1',
        children=[dict(argv=command('--child',number),source=context.source) for number in (1,2,3)],
        child_wall_seconds=7500,review_utc=context.spec['review_utc'],expires_utc=context.spec['expires_utc'],
        environment=minimal_environment())
    def admission(phase,number):
        context.check(observer=True);resources.check_admission(AUTHORITY);return True
    result=supervision.run(contract,admit=admission,publish=context.publish,
        verify_closed=lambda number,launch,exit_value:closed_batch(context,number,launch,exit_value),
        source_check=lambda:context.check(observer=True))
    return 0 if result['status']=='ALL_THREE_BATCHES_CLOSED' else 2


def watcher(context):
    no_network_or_children(network=True)
    started=control(ROOT/'parent.started.json');need(started is not None)
    contract=dict(kind='gefs_partial_watch_contract_v1',parent=started['process'],control_root=str(ROOT),
        review_utc=context.spec['review_utc'])
    result=supervision.watch(contract,publish=context.publish,source_check=lambda:context.check(after_review=True))
    return 0 if result['status']=='CLOSED_OBSERVATION' else 2


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--authority',required=True)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--qualify',action='store_true');modes.add_argument('--parent',action='store_true')
    modes.add_argument('--child',type=int);modes.add_argument('--watchdog',action='store_true')
    args=parser.parse_args(argv)
    if args.child is not None and not 1<=args.child<=3:
        parser.error('--child must be 1, 2 or 3')
    resource.setrlimit(resource.RLIMIT_FSIZE,(64*MIB,64*MIB))
    # Children inherit hard limits. Keep the parent's own soft ceiling while
    # retaining the exact hard ceiling needed by its declared direct children.
    memory=(2048 if args.child is not None or args.qualify else 512)*MIB
    resource.setrlimit(resource.RLIMIT_AS,(memory,2048*MIB))
    cpu=7200 if args.child is not None else 1800 if args.qualify else 600
    resource.setrlimit(resource.RLIMIT_CPU,(cpu,7200))
    def wall(signum,frame):raise TimeoutError('PARTIAL_ENTRY_WALL_BOUNDARY')
    signal.signal(signal.SIGALRM,wall)
    if args.child is not None or args.qualify:signal.signal(signal.SIGTERM,wall)
    signal.alarm(7500 if args.child is not None else 1800 if args.qualify else 300 if args.parent else 0)
    context=None
    try:
        context=Context(args.authority)
        if args.qualify:return qualify(context)
        if args.child is not None:return child(context,args.child)
        if args.parent:return parent(context)
        return watcher(context)
    except BaseException as caught:
        if context is not None:
            name='qualification.json' if args.qualify else 'parent.final.json' if args.parent else None
            if name:
                context.publish(name,dict(kind='gefs_partial_entry_failure_v1',status='HOLD',
                    error_category=type(caught).__name__,finished_utc=utc().isoformat(),**FLAGS))
        return 2


if __name__=='__main__':sys.exit(main())
