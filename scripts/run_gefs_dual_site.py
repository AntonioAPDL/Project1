#!/usr/bin/env python3
"""Owned, finite dual-site GEFS campaign after accepted metadata closeout.

Preparation and waiting do not issue archive requests. The immutable source
package, actual offline qualification and fresh two-filesystem admission precede
acquisition. The existing article and model fits are outside this interface.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import fcntl
import hashlib
import importlib.util
import io
import itertools
import json
import math
import os
from pathlib import Path
import resource
import shlex
import shutil
import select
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone

import gefs_parallel_native as engine
import prepare_gefs_dual_site as planning

MIB=1024**2; GIB=1024**3
METADATA=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_recovery_20261212_r01')
SOURCES=('run_gefs_dual_site.py','gefs_parallel_native.py','prepare_gefs_dual_site.py',
         'gefs_hummingbird.py','qualify_gefs_dual_site.py','qualify_gefs_native_daily.py',
         'gefs_mean_control_math.py','run_gefs_native_packet.py',
         'gefs_hummingbird_sftp.py','prepare_gefs_dual_site_handoff.py',
         'gefs_hummingbird_capacity.py','prepare_gefs_failed_preparation_handoff.py',
         'qualify_gefs_dual_site_preparation.py')
POLICY_REASON=('The new numerical packet is stored on the separately measured /home filesystem. '
    'Its finite payload/control reservation is additional to closed metadata and native evidence; '
    'a prospective 5 GiB joint logical ceiling preserves all closed 4 GiB checks and spent allowances.')
DUAL_POLICY_REASON=('The dual-site continuation prices the full permitted 2 GiB native body quote, '
    'derived/control records, a 320 MiB bounded incoming packet and the preserved zero-issuance '
    'predecessor. Its prospective 6 GiB joint logical ceiling retains every closed 4/5 GiB '
    'check, spent allowance and both measured filesystem reserves; no old authority is changed.')
STOP=False
COMMAND_ROOT=None
COMMAND_NUMBER=itertools.count(1)


def need(ok, reason='DUAL_SITE_CAMPAIGN_REFUSED'):
    if not ok: raise ValueError(reason)


def now(): return datetime.now(timezone.utc).isoformat()


def identity(path, maximum=32*MIB):
    path=Path(path).absolute();raw=engine.bound_bytes(path,maximum)
    return dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def checked(ref):
    need(identity(ref['path'])==ref,'BOUND_FILE_CHANGED');return Path(ref['path'])


def read(path): return engine.read_json(Path(path).absolute())


def new(path,value):
    engine.write_new(Path(path),engine.canonical(value));return identity(path)


def state(root,value):
    p=Path(root)/'campaign.heartbeat.json';tmp=p.with_suffix('.pending')
    need(not tmp.exists(),'HEARTBEAT_PUBLICATION_ALREADY_PENDING')
    new(tmp,dict(utc=now(),**value,**engine.FLAGS));tmp.replace(p)


def monitor_guard(root):
    ready=read(Path(root)/'campaign.watch.ready.json')
    need(alive(ready['watcher']),'INDEPENDENT_CAMPAIGN_WATCHER_ABSENT')


def process(pid):
    p=Path('/proc')/str(pid)
    try:
        s=(p/'stat').read_text().rsplit(')',1)[1].split()
        return dict(pid=pid,start_ticks=int(s[19]),state=s[0],
                    argv=(p/'cmdline').read_bytes().decode().strip('\0').split('\0'))
    except (FileNotFoundError,ProcessLookupError):return dict(pid=pid,absent=True)


def alive(witness):
    actual=process(witness['pid'])
    return (not actual.get('absent') and actual.get('state')!='Z'
            and actual['start_ticks']==witness['start_ticks']
            and actual['argv'] in witness.get('allowed_argv',[witness['argv']]))


def bounded_run(argv,timeout=30):
    """Small public command output only; child lifetime remains finite."""
    parent=process(os.getpid())
    env=dict(os.environ,GEFS_DUAL_SITE_OWNER_PID=str(os.getpid()),
             GEFS_DUAL_SITE_OWNER_START=str(parent['start_ticks']),PYTHONDONTWRITEBYTECODE='1')
    wrapped=[sys.executable,'-B',str(Path(__file__).resolve()),'--command-worker',
             '--command',json.dumps(argv)]
    child=subprocess.Popen(wrapped,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL,start_new_session=True,env=env)
    raw=bytearray();deadline=time.monotonic()+timeout
    try:
        if COMMAND_ROOT is not None:
            witness=process(child.pid);need(not witness.get('absent'),'COMMAND_CHILD_DISAPPEARED')
            witness['allowed_argv']=[wrapped,argv]
            new(Path(COMMAND_ROOT)/('command-%d-%05d.launch.json'%(os.getpid(),next(COMMAND_NUMBER))),
                dict(worker=witness,deadline_epoch=time.time()+timeout))
        while True:
            need(time.monotonic()<deadline,'COMMAND_TIMEOUT')
            ready,_,_=select.select([child.stdout],[],[],min(.25,max(.001,deadline-time.monotonic())))
            if ready:
                block=os.read(child.stdout.fileno(),min(4096,128*1024+1-len(raw)))
                if not block:break
                raw.extend(block);need(len(raw)<=128*1024,'COMMAND_OUTPUT_CAP')
            elif child.poll() is not None:break
        child.wait(timeout=max(.001,deadline-time.monotonic()))
        return child.returncode,raw.decode(errors='replace')
    finally:
        if child.poll() is None:
            os.killpg(child.pid,signal.SIGTERM)
            try:child.wait(timeout=2)
            except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=2)
        child.stdout.close()


def source_refs(directory):
    return [dict(path=name,bytes=(ref:=identity(Path(directory)/name))['bytes'],
                 sha256=ref['sha256']) for name in SOURCES]


def predecessor_usage(a):
    """Preserved, physically closed bytes are part of the joint logical scope."""
    ref=a.get('zero_issuance_handoff')
    if ref is None:return dict(logical_bytes=0,allocated_bytes=0)
    import prepare_gefs_dual_site_handoff as handoff
    checked(ref)
    if read(ref['path']).get('kind')=='gefs_closed_preparation_failure_handoff_v1':
        import prepare_gefs_failed_preparation_handoff as handoff
    return handoff.verify_handoff(ref)['aggregate']


def capacity_evidence(proof,requested):
    """Accept literal allocation or complete writes, fsync and verified reads.

    BeeGFS may report zero blocks after a successful fallocate. Such a report
    can pass only through the stronger complete-I/O evidence, while retaining
    the literal unavailable block accounting in its receipt.
    """
    return ((proof.get('block_accounting_available') is True
             and proof.get('evidence_method')=='posix_block_allocation'
             and proof.get('allocated_blocks_bytes',0)>=requested)
            or (proof.get('block_accounting_available') is False
                and proof.get('evidence_method')=='full_write_fsync_readback'
                and proof.get('actual_bytes_written',0)>=requested
                and proof.get('actual_bytes_read_verified')==requested
                and proof.get('full_write_readback_verified') is True))


def remote_connection(a):
    """A private, already authenticated session; no password fallback."""
    config=read(checked(a['remote_configuration']))
    import gefs_hummingbird_sftp as transport
    need(config.get('transfer_host')=='hb.ucsc.edu','QUALIFIED_DIRECT_SFTP_ENDPOINT_REQUIRED')
    need(config.get('control_socket')==config.get('control_socket_binding',{}).get('path'),
         'BOUND_PRIVATE_CONTROL_SOCKET_REQUIRED')
    transport.validate_control_socket(config['control_socket_binding'])
    for key,status in (('software_report','PASS_OFFLINE_SOFTWARE'),
                       ('qualified_storage','PASS_REMOTE_RESOURCE_ADMISSION')):
        need(key in config,'BOUND_REMOTE_SOFTWARE_AND_STORAGE_EVIDENCE_REQUIRED')
        report=read(checked(config[key]))
        need(report.get('status')==status or (key=='qualified_storage'
             and report.get('status')=='PASS_BOUNDED_CAPACITY_PROTOCOL'),
             'REMOTE_SOFTWARE_OR_STORAGE_HOLD')
        if key=='software_report':
            need(report.get('actual_HTTP_requests')==0
                 and report.get('interpreter_invocation',report.get('interpreter',{}).get('path'))
                     ==config['python_executable']
                 and all(name in report.get('dependencies',{}) for name in ('requests','eccodes')),
                 'QUALIFIED_PRODUCTION_INTERPRETER_REQUIRED')
        else:
            need(report.get('native_retention_cap_bytes',report.get('native_retention_reserved_bytes',0))>=4*GIB
                 and report.get('native_inode_reservation',0)>=30000
                 and report.get('free_bytes_after_reservation',0)>=10*GIB
                 and report.get('root')==config['remote_root'],
                 'REMOTE_NATIVE_QUOTA_HEADROOM_REQUIRED')
            if report['status']=='PASS_REMOTE_RESOURCE_ADMISSION':
                need(report.get('user_quota_checked') is True,'REMOTE_NATIVE_QUOTA_HEADROOM_REQUIRED')
            else:
                probe=read(checked(report['capacity_qualification']))
                need(report.get('quota_query_available') is False
                     and report.get('per_batch_capacity_probe_required') is True
                     and probe.get('status')=='PASS_BATCH_WRITE_CAPACITY'
                     and probe.get('requested_bytes',0)>=32*MIB
                     and probe.get('demonstrated_bytes')==probe.get('requested_bytes')
                     and capacity_evidence(probe,probe.get('requested_bytes',0))
                     and probe.get('requested_inodes',0)>=265
                     and probe.get('demonstrated_inodes')==probe.get('requested_inodes')
                     and probe.get('actual_HTTP_requests')==0
                     and probe.get('quota_query_available') is False
                     and probe.get('work_removed') is True,
                     'QUALIFIED_PER_BATCH_CAPACITY_PROTOCOL_REQUIRED')
                probe_source=probe['source']
                actual=identity(Path(__file__).resolve().parent/'gefs_hummingbird_capacity.py')
                need((actual['bytes'],actual['sha256'])==(probe_source['bytes'],probe_source['sha256']),
                     'QUALIFIED_CAPACITY_IMPLEMENTATION_CHANGED')
    return config


def authority(path):
    a=read(path);need(a['kind']=='gefs_dual_site_campaign_v1')
    root=Path(a['root']);store=Path(a['store'])
    need(root==root.resolve() and store==store.resolve() and root!=store)
    need({Path(ref['path']).name for ref in a['sources']}==set(SOURCES)
         and len(a['sources'])==len(SOURCES),'EXACT_FROZEN_SOURCE_REGISTRY_REQUIRED')
    for ref in a['sources']:
        need(Path(ref['path'])==root/'sources'/Path(ref['path']).name,'SOURCE_OUTSIDE_FROZEN_PACKAGE')
        checked(ref)
    checked(a['metadata_authority']);checked(a['qualification'])
    need(root.stat().st_dev==a['data_device'] and store.stat().st_dev==a['home_device']
         and a['data_device']!=a['home_device'],'TWO_DISTINCT_BOUND_FILESYSTEMS_REQUIRED')
    need(a['metadata_root']==str(METADATA) and a['maximum_requests']==10416
         and a['maximum_combined_workers']==8 and a['joint_logical_cap_bytes']==(
             6*GIB if a.get('remote_configuration') is not None else 5*GIB)
         and a['old_allowances_reset'] is False,'CAMPAIGN_SCOPE_CHANGED')
    predecessor_usage(a)
    if a.get('remote_configuration') is not None:checked(a['remote_configuration'])
    need(a.get('requires_composed_preflight') is True,'COMPOSED_PREFLIGHT_POLICY_REQUIRED')
    return a,root,store


def prepare(root,store,qualification,remote_config=None,zero_issuance_handoff=None):
    root=Path(root).absolute();store=Path(store).absolute()
    need(root.parent.resolve()==root.parent and store.parent.resolve()==store.parent
         and not root.exists() and not store.exists(),'NEW_CAMPAIGN_NAMESPACES_REQUIRED')
    predecessor=None
    if zero_issuance_handoff is not None:
        predecessor=identity(zero_issuance_handoff)
        predecessor_usage(dict(zero_issuance_handoff=predecessor))
    if remote_config is not None:
        need(predecessor is not None,'CLOSED_ZERO_ISSUANCE_PREDECESSOR_REQUIRED_FOR_REMOTE_EXTENSION')
    q=read(qualification)
    need(q['status']=='PASS_OFFLINE_FIXTURE' and q['actual_HTTP_requests']==0
         and q['daily_equal'] is True and q['fields']==32
         and q['accepted_original_daily_equal'] is True
         and q['network_and_subprocess_audit_block'] is True
         and q['source_identity_pre_post_equal'] is True,'ACTUAL_OFFLINE_QUALIFICATION_REQUIRED')
    qualified_names={'qualify_gefs_dual_site.py','gefs_parallel_native.py','run_gefs_native_packet.py',
                     'qualify_gefs_native_daily.py','gefs_mean_control_math.py'}
    need({Path(ref['path']).name for ref in q['source_refs']}==qualified_names
         and len(q['source_refs'])==5,'QUALIFIED_SOURCE_SET_CHANGED')
    for ref in q['source_refs']:
        actual=identity(Path(__file__).resolve().parent/Path(ref['path']).name)
        need({k:actual[k] for k in ('bytes','sha256')}=={k:ref[k] for k in ('bytes','sha256')},
             'ACTUAL_SOURCE_DIFFERS_FROM_QUALIFICATION')
    need(root.parent.stat().st_dev!=store.parent.stat().st_dev,
         'TWO_DISTINCT_FILESYSTEMS_REQUIRED')
    need(shutil.disk_usage(root.parent).free>=70*GIB+320*MIB+128*MIB
         and shutil.disk_usage(store.parent).free>=30*GIB+320*MIB+64*MIB,
         'PREPARATION_VOLUME_RESERVE_FAILED')
    root.mkdir(mode=0o700);store.mkdir(mode=0o700);(root/'sources').mkdir()
    for name in SOURCES:
        engine.write_new(root/'sources'/name,engine.bound_bytes(Path(__file__).resolve().parent/name,MIB))
    refs=[identity(root/'sources'/name) for name in SOURCES]
    spec=importlib.util.spec_from_file_location('_prepared_frozen_hummingbird',root/'sources'/'gefs_hummingbird.py')
    hb=importlib.util.module_from_spec(spec);spec.loader.exec_module(hb)
    fixture=read(checked(q['fixture']))
    fixture_parent=Path(q['fixture']['path']).parent
    fixture_refs=[q['fixture']]+[identity(fixture_parent/item['native']['path']) for item in fixture['rows']]
    fixture_package=hb.prepare_remote_package(refs,root/'hummingbird.fixture.package',
        fixture_refs=fixture_refs,entrypoint='qualify_gefs_dual_site.py',
        arguments=['--fixture','{PACKAGE_ROOT}/fixtures/fixture.json','--output','{OUTPUT_ROOT}'])
    remote=None
    if remote_config is not None:
        remote=read(remote_config)
        need(remote.get('status')=='PASS_REMOTE_FIXTURE'
             and remote.get('actual_fixture_HTTP_requests')==0,
             'REMOTE_FIXTURE_QUALIFICATION_REQUIRED')
        # A caller's status string is insufficient: bind the returned fixture
        # inventory and the five actually tested numerical source identities.
        need('fixture_output' in remote and 'fixture_package' in remote,
             'REMOTE_FIXTURE_EVIDENCE_REQUIRED')
        package_ref=remote['fixture_package'];checked(package_ref)
        hb.validate_fixture_return(Path(remote['fixture_output']),
            expected_package_sha256=package_ref['sha256'])
        remote_q=read(Path(remote['fixture_output'])/'qualification.final.json')
        need(remote_q.get('daily_sha256')==q['daily_sha256']
             and remote_q.get('accepted_original_daily_equal') is True
             and remote_q.get('source_identity_pre_post_equal') is True
             and {Path(x['path']).name:(x['bytes'],x['sha256']) for x in remote_q['source_refs']}
                 =={Path(x['path']).name:(x['bytes'],x['sha256']) for x in q['source_refs']},
             'REMOTE_NUMERICAL_SOURCE_OR_RESULT_CHANGED')
        remote_connection(dict(remote_configuration=identity(remote_config)))
        new(root/'remote.configuration.json',remote)
    value=dict(kind='gefs_dual_site_campaign_v1',root=str(root),store=str(store),
        metadata_root=str(METADATA),metadata_authority=identity(METADATA/'recovery.authority.json'),
        sources=refs,qualification=identity(qualification),created_utc=now(),
        expires_epoch=time.time()+12*3600,maximum_requests=10416,maximum_combined_workers=8,
        maximum_batch_fields=128,incoming_reservation_bytes=320*MIB if remote else 0,
        maximum_body_bytes=2*GIB,maximum_header_bytes=10416*engine.HEADER_RESERVE,
        joint_logical_cap_bytes=(6 if remote else 5)*GIB,
        data_device=root.stat().st_dev,home_device=store.stat().st_dev,
        control_allocated_cap_bytes=128*MIB,scratch_reservation_bytes=320*MIB,
        data_free_floor_bytes=70*GIB,home_free_floor_bytes=30*GIB,
        prospective_joint_cap_reason=DUAL_POLICY_REASON if remote else POLICY_REASON,
        zero_issuance_handoff=predecessor,
        remote_configuration=None if remote is None else identity(root/'remote.configuration.json'),
        remote_disposition='UNAVAILABLE_AUTHENTICATION_OR_CONFIGURATION' if remote is None else 'QUALIFIED',
        remote_preparation_implemented=True,scientific_source_adoption_authorized=False,
        requires_composed_preflight=True,
        remote_fixture_package=identity(root/'hummingbird.fixture.package'/'package.json'),
        **engine.FLAGS)
    return new(root/'campaign.authority.json',value)


def limits(worker):
    resource.setrlimit(resource.RLIMIT_AS,(4*GIB,)*2)
    cpu=(21600,21720) if worker else (1200,1260)
    inherited_hard=resource.getrlimit(resource.RLIMIT_CPU)[1]
    if inherited_hard!=resource.RLIM_INFINITY:
        cpu=tuple(min(value,inherited_hard) for value in cpu)
    # The independent watcher has a lower CPU ceiling. Its cleanup command
    # child must retain that ceiling rather than attempting to raise it.
    resource.setrlimit(resource.RLIMIT_CPU,cpu)
    resource.setrlimit(resource.RLIMIT_FSIZE,(32*MIB,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE,(256,)*2)


def _stopped(*_):
    global STOP
    STOP=True


def owned_child(args,root,name,deadline):
    """Own/reap only this new child; no shell, no broad process cancellation."""
    out=(root/(name+'.stdout.log')).open('xb');err=(root/(name+'.stderr.log')).open('xb')
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',
             OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',
             GEFS_DUAL_SITE_OWNER_PID=str(os.getpid()),
             GEFS_DUAL_SITE_OWNER_START=str(process(os.getpid())['start_ticks']))
    child=None;witness=None
    try:
        child=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=out,stderr=err,
            start_new_session=True,env=env)
        witness=process(child.pid);need(not witness.get('absent'),'CHILD_DISAPPEARED')
        new(root/(name+'.launch.json'),dict(worker=witness,deadline_epoch=deadline,utc=now()))
        while child.poll() is None:
            if (root/'campaign.watch.ready.json').exists():monitor_guard(root)
            if STOP or time.time()>=deadline:
                if alive(witness):os.killpg(child.pid,signal.SIGTERM)
                try:child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    if alive(witness):os.killpg(child.pid,signal.SIGKILL)
                    child.wait(timeout=5)
                need(False,'OWNED_CHILD_DEADLINE_OR_STOP')
            time.sleep(.25)
        need(child.returncode==0,'OWNED_CHILD_FAILED')
        return witness
    finally:
        if child is not None and child.poll() is None:
            if witness is not None and alive(witness):os.killpg(child.pid,signal.SIGTERM)
            try:child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                if witness is not None and alive(witness):os.killpg(child.pid,signal.SIGKILL)
                child.wait(timeout=5)
        out.close();err.close()


def batch_for(a,fields,name,site,workers,deadline):
    need(0<len(fields)<=128,'FINITE_EIGHT_DAY_BATCH_REQUIRED')
    for ref in a.get('sources',[]):checked(ref)
    if site=='hummingbird':remote_connection(a)
    batch=dict(kind='gefs_parallel_native_batch_v1',batch_id=name,site=site,fields=fields,
               deadline_epoch=deadline,source_refs=source_refs(Path(a['root'])/'sources'),
               campaign_authority_sha256=identity(Path(a['root'])/'campaign.authority.json')['sha256'],
               **engine.FLAGS)
    batch['caps']=dict(requests=len(fields),body_bytes=sum(
        f['range']['end']-f['range']['start']+1 for f in fields),
        header_bytes=len(fields)*engine.HEADER_RESERVE,maximum_workers=workers,
        wall_seconds=max(1,min(1800,int(deadline-time.time()))),
        free_floor_bytes=a['home_free_floor_bytes'],**engine.minimum_storage(batch))
    engine.validate_batch(batch,workers)
    return batch


def usage(root):
    if not Path(root).exists():return dict(logical_bytes=0,allocated_bytes=0)
    value=engine._tree_usage(Path(root))
    return {k:value[k] for k in ('logical_bytes','allocated_bytes')}


def admit(a,root,store,closed_usage,remaining_allocated,remaining_logical):
    need(root.stat().st_dev==a['data_device'] and store.stat().st_dev==a['home_device']
         and a['data_device']!=a['home_device'],'BOUND_VOLUME_CHANGED')
    control=usage(root);native=usage(store)
    predecessor=predecessor_usage(a)
    need(control['allocated_bytes']<=a['control_allocated_cap_bytes'],'CONTROL_CAP_EXCEEDED')
    data_required=a['data_free_floor_bytes']+a['scratch_reservation_bytes']+max(
        0,a['control_allocated_cap_bytes']-control['allocated_bytes'])
    home_required=a['home_free_floor_bytes']+a['scratch_reservation_bytes']+remaining_allocated
    data_free=shutil.disk_usage(root).free;home_free=shutil.disk_usage(store).free
    need(data_free>=data_required and home_free>=home_required,'JOINT_VOLUME_RESERVE_FAILED')
    need(closed_usage['logical_bytes']+predecessor['logical_bytes']+control['logical_bytes']+native['logical_bytes']
         +remaining_logical<=a['joint_logical_cap_bytes'],'PROSPECTIVE_JOINT_LOGICAL_CAP_FAILED')
    return dict(data_free_bytes=data_free,data_required_bytes=data_required,
        home_free_bytes=home_free,home_required_bytes=home_required,control=control,native=native,
        closed_candidate=closed_usage,old_closed_logical_cap_bytes=4*GIB,
        preserved_zero_issuance_predecessor=predecessor,
        prospective_joint_logical_cap_bytes=a['joint_logical_cap_bytes'],
        reason=a['prospective_joint_cap_reason'],**engine.FLAGS)


def load_closed_resources(manifest):
    ref=manifest['closed_metadata_resource_profile'];profile=read(checked(ref))
    path=Path(ref['path']).parent/'sources'/'gefs_expanded_recovery_resources.py'
    spec=importlib.util.spec_from_file_location('_dual_site_closed_resources',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    locks=[]
    try:
        for text in module.lock_paths(profile):
            p=Path(text);need(p.resolve()==p and not p.is_symlink(),'UNSAFE_OWNER_LOCK')
            handle=p.open('rb');fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(handle)
        observed=module.guard(profile,full=True)
        return module,profile,locks,observed
    except BaseException:
        for handle in locks:handle.close()
        raise


def preparation_layout(partition,byid,remote):
    """One pure layout/reservation calculation shared by preflight and worker."""
    jobs=[];deferred=[]
    for item in partition['pilots']:
        if not item['enabled']:
            deferred.append(dict(name='fallback-'+item['name'],field_ids=item['field_ids']))
        else:
            for site in ('local','hummingbird'):
                ids=item['sites'][site]
                if ids:
                    jobs.append(dict(name=item['name']+'-'+site,site=site,ids=ids,trial=item['name'],
                        workers=item['local_workers'] if site=='local' else item['remote_workers'],pilot=True))
    tails=partition['production']+deferred
    estimates=[engine.minimum_storage(dict(fields=[byid[k] for k in item['ids']]))
               for item in jobs+[{**x,'ids':x['field_ids']} for x in tails]]
    margin=128*MIB+(320*MIB if remote else 0)
    return jobs,deferred,tails,sum(x['allocated_bytes'] for x in estimates)+margin,\
        sum(x['logical_bytes'] for x in estimates)+margin


def composed_preflight(a,root):
    """No native grant without a real, source-bound whole-domain preparation."""
    proof=read(root/'campaign.preflight.json')
    need(proof.get('status')=='PASS_COMPOSED_NATIVE_PREPARATION'
         and proof.get('authority')==identity(root/'campaign.authority.json')
         and proof.get('sources')==a['sources'] and proof.get('composed_preparation_passed') is True
         and type(proof.get('actual_HTTP_requests')) is int and proof['actual_HTTP_requests']==0
         and proof.get('network_and_child_audit_block') is True
         and proof.get('source_adopted') is False and proof.get('model_fits_started')==0,
         'ACTUAL_COMPOSED_PREFLIGHT_REQUIRED')
    checked(proof['source'])
    expected=next(ref for ref in a['sources']
                  if Path(ref['path']).name=='qualify_gefs_dual_site_preparation.py')
    need(proof['source']==expected,'COMPOSED_PREFLIGHT_IMPLEMENTATION_CHANGED')
    return proof


def error_category(error):
    if isinstance(error,KeyError):
        key=error.args[0] if error.args else None
        import re
        return 'PREPARATION_MISSING_FIELD:'+key if (type(key) is str
            and re.fullmatch('[A-Za-z_][A-Za-z0-9_]{0,63}',key)) else 'PREPARATION_MISSING_FIELD'
    return str(error) if isinstance(error,ValueError) else 'CAMPAIGN_EXECUTION_FAILURE'


def choose_workers(pilots,site='local'):
    clean=[p for p in pilots if p['site']==site and p['fields']>0
           and p['elapsed_seconds']>0 and p['status']=='PASS_TECHNICAL_NATIVE_BATCH'
           and not p.get('trial','').startswith('M')]
    need(clean,'NO_CLEAN_PILOT')
    best=max(p['fields']/p['elapsed_seconds'] for p in clean)
    return min(p['workers'] for p in clean if p['fields']/p['elapsed_seconds']>=.9*best)


def run_local(a,batch,root,store):
    started=time.monotonic()
    name=batch['batch_id'];ref=new(root/'batches'/(name+'.json'),batch)
    owned_child([sys.executable,'-B',str(root/'sources'/'run_gefs_dual_site.py'),'--batch-worker',
        '--batch',ref['path'],'--output',str(store/name),'--workers',str(batch['caps']['maximum_workers'])],
        root,name,min(batch['deadline_epoch'],time.time()+batch['caps']['wall_seconds']+60))
    result=engine.audit_batch(batch,store/name)
    need(result['status']=='PASS_TECHNICAL_NATIVE_BATCH','LOCAL_INDEPENDENT_ACCEPTANCE_FAILED')
    return dict(batch_id=name,site='local',workers=batch['caps']['maximum_workers'],
        fields=len(batch['fields']),elapsed_seconds=time.monotonic()-started,
        status=result['status'],batch=ref,output=str(store/name),result=result,
        final=identity(store/name/'batch.final.json'))


def stage_verify(package_root,script_path,remote_root,user,control_socket=None):
    """Verify literal uploaded bytes with basic remote utilities before sbatch."""
    import gefs_hummingbird as hb
    package=hb.verify_package(package_root)
    expected={remote_root+'/package.json':identity(package_root/'package.json')['sha256'],
              remote_root+'.sbatch':identity(script_path)['sha256']}
    expected.update({remote_root+'/'+m['path']:m['sha256'] for m in package['members']})
    command=shlex.join(['sha256sum','--',*expected])
    code,text=bounded_run(['timeout','30','ssh',*hb.ssh_options(control_socket),
        user+'@hb.ucsc.edu',command],35)
    need(code==0,'REMOTE_STAGE_HASH_VERIFICATION_FAILED')
    actual={}
    for line in text.splitlines():
        pieces=line.split(maxsplit=1)
        need(len(pieces)==2,'REMOTE_STAGE_HASH_PARSE_FAILED')
        name=pieces[1].lstrip(' *')
        need(name not in actual,'DUPLICATE_REMOTE_STAGE_HASH');actual[name]=pieces[0]
    need(actual==expected,'REMOTE_STAGE_HASH_VERIFICATION_FAILED')


def remote_cleanup(record,root,name,control_socket=None):
    """Fresh ownership check before cancelling, followed by terminal evidence."""
    import gefs_hummingbird as hb
    result=dict(status='UNRESOLVED_HOLD',record=record,signals=[],started_utc=now())
    try:
        code,text=bounded_run(hb.remote_scheduler_command(hb.job_status_commands(record)[0],
            user=record['user'],owned_record=record,control_socket=control_socket),35)
        need(code==0,'REMOTE_CLEANUP_STATUS_UNAVAILABLE')
        lines=[x for x in text.splitlines() if x]
        if lines:
            need(len(lines)==1,'AMBIGUOUS_REMOTE_OWNERSHIP')
            cells=lines[0].split('|')
            need(len(cells)==5 and cells[0]==record['job_id'] and cells[1]==record['user']
                 and cells[2]==record['job_name'] and cells[4]==record['remote_root'],
                 'REMOTE_CLEANUP_OWNERSHIP_CHANGED')
            observation=dict(job_id=cells[0],user=cells[1],job_name=cells[2],
                             state=cells[3],remote_root=cells[4])
            code,_=bounded_run(hb.remote_scheduler_command(hb.owned_cancel_command(record,observation),
                user=record['user'],owned_record=record,observation=observation,
                control_socket=control_socket),35)
            need(code==0,'REMOTE_OWNED_CANCELLATION_FAILED');result['signals'].append('SCANCEL')
        deadline=time.time()+90
        while time.time()<deadline:
            code,text=bounded_run(hb.remote_scheduler_command(hb.job_status_commands(record)[1],
                user=record['user'],owned_record=record,control_socket=control_socket),35)
            need(code==0,'REMOTE_TERMINAL_STATUS_UNAVAILABLE')
            primary=[x.split('|') for x in text.splitlines() if x.split('|')[0]==record['job_id']]
            if primary and len(primary[0])>=8:
                cells=primary[0]
                need(cells[1]==record['user'] and cells[2]==record['job_name']
                     and cells[7]==record['remote_root'],'REMOTE_TERMINAL_OWNERSHIP_CHANGED')
                if cells[3].split()[0].rstrip('+') in ('COMPLETED','CANCELLED','FAILED','TIMEOUT',
                    'OUT_OF_MEMORY','PREEMPTED','NODE_FAIL','BOOT_FAIL','DEADLINE'):
                    result.update(status='PASS_OWNED_REMOTE_CLOSURE',terminal_state=cells[3]);break
            time.sleep(2)
    except BaseException as exc:
        result['category']=str(exc) if isinstance(exc,ValueError) else 'REMOTE_CLEANUP_FAILURE'
    result['finished_utc']=now();new(root/(name+'.remote.cleanup.json'),result)
    return result


def verify_return_inventory(sidecar,batch):
    """Bound expected inbound membership before transferring native payloads."""
    import gefs_hummingbird as hb
    receipt=read(sidecar);fields=sorted(f['field_id'] for f in batch['fields'])
    need(receipt.get('kind')=='gefs_hummingbird_return_v1' and receipt.get('site')=='hummingbird'
         and receipt.get('closed') is True
         and receipt.get('batch_sha256')==engine.digest(batch) and receipt.get('field_ids')==fields,
         'REMOTE_RETURN_INVENTORY_BINDING_FAILED')
    allowed={'batch.json','batch.start.json','requests.jsonl','daily.json','batch.final.json'}
    allowed.update('native/'+f+'.grib2' for f in fields)
    allowed.update('qualified/'+f+'.json' for f in fields)
    rows=receipt['members'];need(len(rows)==len(allowed),'REMOTE_RETURN_INVENTORY_COUNT_FAILED')
    names=[];total=0;byid={f['field_id']:f for f in batch['fields']}
    for row in rows:
        name=hb.relative(row['path']);need(name in allowed and name not in names,
                                         'REMOTE_RETURN_INVENTORY_MEMBERSHIP_FAILED')
        need(type(row['bytes']) is int and 0<=row['bytes']<=32*MIB
             and isinstance(row['sha256'],str) and len(row['sha256'])==64
             and all(c in '0123456789abcdef' for c in row['sha256']),
             'REMOTE_RETURN_INVENTORY_SIZE_FAILED')
        if name.startswith('native/'):
            field=byid[Path(name).stem]
            need(row['bytes']==field['range']['end']-field['range']['start']+1,
                 'REMOTE_RETURN_NATIVE_EXACT_LENGTH_FAILED')
        if name.startswith('qualified/'):
            need(row['bytes']<=24*1024,'REMOTE_RETURN_QUALIFIED_CAP_FAILED')
        names.append(name);total+=row['bytes']
    need(total<=batch['caps']['logical_bytes'],'REMOTE_RETURN_INVENTORY_BYTE_CAP_FAILED')
    return names


def verify_capacity_receipt(a,batch,path,job_id):
    """Bind the remote pre-request write test without claiming a quota query."""
    proof=read(path)
    expected=next(ref for ref in a['sources']
                  if Path(ref['path']).name=='gefs_hummingbird_capacity.py')
    actual=proof.get('source',{})
    need(proof.get('status')=='PASS_BATCH_WRITE_CAPACITY'
         and proof.get('batch_sha256')==engine.digest(batch)
         and proof.get('slurm_job_id')==job_id
         and proof.get('requested_bytes')==batch['caps']['allocated_bytes']
         and proof.get('demonstrated_bytes')==batch['caps']['allocated_bytes']
         and capacity_evidence(proof,batch['caps']['allocated_bytes'])
         and proof.get('requested_inodes')==2*len(batch['fields'])+9
         and proof.get('demonstrated_inodes')==2*len(batch['fields'])+9
         and proof.get('work_removed') is True and proof.get('actual_HTTP_requests')==0
         and proof.get('quota_query_available') is False
         and (actual.get('bytes'),actual.get('sha256'))==(expected['bytes'],expected['sha256']),
         'REMOTE_PRE_REQUEST_CAPACITY_PROOF_FAILED')
    return identity(path)


def run_remote(a,batch,root,store):
    """Only a separately fixture-qualified remote configuration may submit jobs."""
    import gefs_hummingbird as hb
    import gefs_hummingbird_sftp as transfer
    started=time.monotonic();record=None;completed=False
    need(not STOP and time.time()<batch['deadline_epoch'],'REMOTE_BATCH_EXPIRED')
    config=remote_connection(a);need(config['status']=='PASS_REMOTE_FIXTURE')
    socket_path=config['control_socket']
    name=batch['batch_id'];batchref=new(root/'batches'/(name+'.json'),batch)
    package_root=root/'packages'/name;package_root.parent.mkdir(exist_ok=True)
    manifest=hb.prepare_remote_package(a['sources'],package_root,batch_path=Path(batchref['path']),
        entrypoint='gefs_parallel_native.py',arguments=['--batch','{PACKAGE_ROOT}/batch.json',
            '--output','{OUTPUT_ROOT}','--workers',str(batch['caps']['maximum_workers'])])
    remote_root=config['remote_root'].rstrip('/')+'/'+name
    script=hb.render_sbatch(manifest,remote_root=remote_root,
        python_executable=config['python_executable'],partition=config['partition'],
        account=config['account'],cpus=config.get('cpus',2),memory_mib=4096,
        wall_seconds=min(3600,batch['caps']['wall_seconds']+120),job_name='gefs-'+name)
    script_path=root/(name+'.sbatch');engine.write_new(script_path,script.encode())
    user=config['user'];hb.token(user,'user');hb.remote_path(remote_root)
    upload=root/(name+'.upload.sftp')
    engine.write_new(upload,transfer.render_upload(package_root,remote_root,script_path,
        expected_package_sha256=identity(package_root/'package.json')['sha256']).encode())
    code,_=bounded_run(transfer.sftp_command(upload,user,socket_path,timeout_seconds=120),125)
    need(code==0,'REMOTE_PACKAGE_OR_SCRIPT_TRANSFER_FAILED')
    stage_verify(package_root,script_path,remote_root,user,socket_path)
    need(not STOP and time.time()<batch['deadline_epoch'],'REMOTE_BATCH_EXPIRED_BEFORE_SUBMISSION')
    new(root/(name+'.submission.intent.json'),dict(job_name='gefs-'+name,remote_root=remote_root,
        package_sha256=hashlib.sha256(hb.canonical(manifest)).hexdigest(),deadline_epoch=batch['deadline_epoch']))
    try:
        code,text=bounded_run(hb.remote_scheduler_command(hb.submit_command(remote_root+'.sbatch'),
            user=user,control_socket=socket_path),35)
        raw=text.strip();job_id=raw.split(';')[0]
        if job_id.isdigit():
            record=hb.owned_job_record(job_id,user=user,job_name='gefs-'+name,remote_root=remote_root,
                package_sha256=hashlib.sha256(hb.canonical(manifest)).hexdigest())
            new(root/(name+'.slurm.json'),record)
        need(code==0 and record is not None and (';' not in raw or
             raw.split(';',1)[1]==config.get('cluster')),'REMOTE_SUBMISSION_UNSETTLED')
        while time.time()<batch['deadline_epoch'] and not STOP:
            # squeue is the normal monitor; sacct is a terminal reconciliation,
            # not a high-frequency accounting-daemon polling loop.
            code,queued=bounded_run(hb.remote_scheduler_command(hb.job_status_commands(record)[0],
                user=user,owned_record=record,control_socket=socket_path),35)
            need(code==0,'REMOTE_STATUS_UNAVAILABLE')
            if queued.strip():
                cells=queued.strip().split('|')
                need(len(cells)==5 and cells[0]==record['job_id'] and cells[1]==user
                     and cells[2]=='gefs-'+name and cells[4]==remote_root,'REMOTE_JOB_IDENTITY_CHANGED')
                time.sleep(min(60,max(0,batch['deadline_epoch']-time.time())))
                continue
            command=hb.job_status_commands(record)[1]
            code,text=bounded_run(hb.remote_scheduler_command(command,user=user,owned_record=record,
                control_socket=socket_path),35)
            need(code==0,'REMOTE_STATUS_UNAVAILABLE')
            primary=[line for line in text.splitlines() if line.split('|')[0]==record['job_id']]
            if primary:
                cells=primary[0].split('|')
                need(len(cells)>=8 and cells[1]==user and cells[2]=='gefs-'+name
                     and cells[7]==remote_root,'REMOTE_JOB_IDENTITY_CHANGED')
                if cells[3]=='COMPLETED':
                    need(cells[4]=='0:0','REMOTE_EXIT_FAILED');completed=True;break
                need(cells[3] in ('PENDING','RUNNING','CONFIGURING','COMPLETING'),'REMOTE_JOB_FAILED')
            time.sleep(min(60,max(0,batch['deadline_epoch']-time.time())))
        else:need(False,'REMOTE_DEADLINE_OR_STOP_REQUIRES_OWNED_RECONCILIATION')
        local_output=store/name
        need(not local_output.exists(),'SPENT_REMOTE_IMPORT_NAMESPACE')
        sidecar=Path(str(local_output)+'.return.json')
        capacity=root/(name+'.capacity.json')
        receipt_batch=root/(name+'.receipt.sftp')
        engine.write_new(receipt_batch,transfer.render_download([
            (remote_root+'.storage.capacity.json',str(capacity)),
            (remote_root+'.output.return.json',str(sidecar))]).encode())
        code,_=bounded_run(transfer.sftp_command(receipt_batch,user,socket_path),305)
        need(code==0,'REMOTE_RETURN_RECEIPT_FAILED')
        capacity_ref=verify_capacity_receipt(a,batch,capacity,record['job_id'])
        names=verify_return_inventory(sidecar,batch)
        local_output.mkdir(mode=0o700)
        for parent in sorted({str(Path(n).parent) for n in names if str(Path(n).parent)!='.'}):
            (local_output/parent).mkdir(mode=0o700,parents=True,exist_ok=True)
        download=root/(name+'.return.sftp')
        engine.write_new(download,transfer.render_download([
            (remote_root+'.output/'+n,str(local_output/n)) for n in names]).encode())
        code,_=bounded_run(transfer.sftp_command(download,user,socket_path),305)
        need(code==0,'REMOTE_RETURN_TRANSFER_FAILED')
        hb.validate_return(local_output,expected_batch_sha256=engine.digest(batch),
                           expected_field_ids=[f['field_id'] for f in batch['fields']])
        result=engine.audit_batch(batch,local_output)
        need(result['status']=='PASS_TECHNICAL_NATIVE_BATCH','REMOTE_INDEPENDENT_LOCAL_ACCEPTANCE_FAILED')
        return dict(batch_id=name,site='hummingbird',workers=batch['caps']['maximum_workers'],
            fields=len(batch['fields']),elapsed_seconds=time.monotonic()-started,status=result['status'],
            batch=batchref,output=str(local_output),result=result,final=identity(local_output/'batch.final.json'),
            slurm=record,capacity=capacity_ref,remote_retained=True)
    finally:
        if record is not None and not completed:remote_cleanup(record,root,name,socket_path)


def dispatch_group(a,jobs,root,store):
    """Execute at most one batch per site, with one shared eight-request cap."""
    need(1<=len(jobs)<=2 and all(b['site'] in ('local','hummingbird')
         and type(b['caps']['maximum_workers']) is int and 1<=b['caps']['maximum_workers']<=8 for b in jobs)
         and len({b['site'] for b in jobs})==len(jobs)
         and sum(b['caps']['maximum_workers'] for b in jobs)<=8,'COMBINED_WORKER_CAP_FAILED')
    if len(jobs)==1:
        b=jobs[0];return [(run_local if b['site']=='local' else run_remote)(a,b,root,store)]
    global STOP
    results=[];error=None
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(run_local if b['site']=='local' else run_remote,a,b,root,store) for b in jobs]
        # Poll both so a failure stops its peer before it consumes more tasks.
        pending=set(futures)
        while pending:
            for f in list(pending):
                if not f.done():continue
                pending.remove(f)
                try:results.append(f.result())
                except BaseException as exc:error=exc;STOP=True
            if pending:time.sleep(.1)
    if error is not None:raise error
    return results


def select_allocation(records,trials,remaining_fields):
    bytrial={t['name']:t for t in trials}
    # A component measured during simultaneous operation is not a single-site
    # experiment. Include durable trial acceptance consistently for both sites.
    measurements=[dict(p,elapsed_seconds=bytrial.get(p.get('trial'),p)['elapsed_seconds'])
                  for p in records if not p.get('trial','').startswith('M')]
    local=choose_workers(measurements,'local')
    remote_records=[p for p in measurements if p['site']=='hummingbird']
    remote=choose_workers(measurements,'hummingbird') if remote_records else 0
    singles=[p for p in measurements if p['workers']==(local if p['site']=='local' else remote)
             and p['elapsed_seconds']>0]
    best=max(singles,key=lambda p:p['fields']/p['elapsed_seconds'])
    single_rate=best['fields']/best['elapsed_seconds']
    mixed=[p for p in trials if p['name'] in ('M4','M8') and p['elapsed_seconds']>0]
    candidate=max(mixed,key=lambda p:p['fields']/p['elapsed_seconds']) if mixed else None
    single_seconds=remaining_fields/single_rate
    mixed_seconds=remaining_fields/(candidate['fields']/candidate['elapsed_seconds']) if candidate else None
    benefit=candidate is not None and single_seconds-mixed_seconds>=max(900,.1*single_seconds)
    workers=(candidate['combined_workers']//2) if benefit else 0
    return dict(local_workers=workers if benefit else local,remote_workers=workers if benefit else remote,
        mixed_production_enabled=benefit,production_site='mixed' if benefit else best['site'],
        predicted_single_seconds=single_seconds,predicted_mixed_seconds=mixed_seconds,
        prospective_minimum_benefit_seconds=max(900,.1*single_seconds),
        reason='Measured end-to-end accepted throughput, including queue and return; smallest near-best worker count.')


def split_production(item,byid,allocation):
    if not allocation['mixed_production_enabled']:
        site=allocation['production_site']
        return [dict(name=item['name']+'-'+site,site=site,ids=item['field_ids'],
                     workers=allocation['local_workers' if site=='local' else 'remote_workers'])]
    byday={}
    for key in item['field_ids']:byday.setdefault(byid[key]['target_date'],[]).append(key)
    ordered=sorted(byday)
    if len(ordered)==1:
        return [dict(name=item['name']+'-local',site='local',ids=item['field_ids'],
                     workers=allocation['local_workers'])]
    # Equal selected counts are adequate for the measured symmetric mixedpilot;
    # complete days preserve parent ownership and independent daily acceptance.
    return [dict(name=item['name']+'-'+site,site=site,
        ids=[key for day in ordered[offset::2] for key in byday[day]],
        workers=allocation['local_workers' if site=='local' else 'remote_workers'])
        for offset,site in enumerate(('local','hummingbird'))]


def bind_owner():
    """Protect the interval between Popen and the durable launch receipt."""
    import ctypes
    parent=int(os.environ['GEFS_DUAL_SITE_OWNER_PID'])
    start=int(os.environ['GEFS_DUAL_SITE_OWNER_START'])
    need(os.getppid()==parent and process(parent).get('start_ticks')==start,'OWNER_PARENT_CHANGED')
    need(ctypes.CDLL(None,use_errno=True).prctl(1,signal.SIGTERM,0,0,0)==0,'PARENT_DEATH_SIGNAL_FAILED')
    need(os.getppid()==parent and process(parent).get('start_ticks')==start,'OWNER_PARENT_CHANGED')
    limits(True)


def batch_worker(batch_path,output,workers):
    """Apply limits after exec, never preexec_fn in a threaded coordinator."""
    bind_owner()
    result=engine.run_batch(read(batch_path),output,workers)
    need(result['status']=='PASS_TECHNICAL_NATIVE_BATCH','BATCH_WORKER_HOLD')
    return {k:result[k] for k in ('status','qualified_fields','elapsed_seconds')}


def worker(path):
    global COMMAND_ROOT
    signal.signal(signal.SIGTERM,_stopped);signal.signal(signal.SIGINT,_stopped)
    a,root,store=authority(path);COMMAND_ROOT=root;deadline=a['expires_epoch']-300;locks=[];closed=None
    accepted=[];manifest=None;phase='WAITING_METADATA';started=time.monotonic()
    try:
        while not (root/'campaign.watch.ready.json').exists():
            need(time.monotonic()-started<30 and not STOP,'CAMPAIGN_WATCHER_HANDSHAKE_FAILED')
            time.sleep(.1)
        while not (METADATA/'recovery.accepted.json').exists() or not (METADATA/'recovery.watch.final.json').exists():
            need(not STOP and time.time()<deadline,'WAIT_DEADLINE_OR_STOP')
            monitor_guard(root)
            if (METADATA/'recovery.final.json').exists():
                need(read(METADATA/'recovery.final.json')['status']=='PASS','METADATA_HOLD')
            if (METADATA/'recovery.watch.final.json').exists():
                need(read(METADATA/'recovery.watch.final.json')['status']=='PASS','METADATA_WATCHER_HOLD')
            state(root,dict(phase=phase,accepted_fields=0,metadata_requests_started_by_campaign=0))
            time.sleep(30)
        while any(alive(read(METADATA/name)[key]) for name,key in (
            ('recovery.launch.json','worker'),('recovery.watch.launch.json','watcher'))):
            need(time.time()<deadline and not STOP,'METADATA_CLOSURE_DEADLINE');time.sleep(5)
        phase='PREPARING_EXACT_NATIVE_DOMAIN';state(root,dict(phase=phase,accepted_fields=0))
        preflight=composed_preflight(a,root) if a.get('requires_composed_preflight') else None
        if preflight is not None:
            need(read(root/'campaign.launch.json')['preflight']==identity(root/'campaign.preflight.json'),
                 'LAUNCHED_PREFLIGHT_CHANGED')
        manifest=planning.build_manifest(METADATA)
        need(len(manifest['fields'])==a['maximum_requests']
             and manifest['summary']['selected_native_body_bytes']<=a['maximum_body_bytes'],
             'EXACT_NATIVE_DOMAIN_OR_BODY_RESERVATION_EXCEEDS_AUTHORITY')
        if preflight is not None:
            raw=engine.canonical(manifest)
            need(dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())==preflight['manifest']
                 and manifest['summary']==preflight['summary'],'COMPOSED_PREFLIGHT_MANIFEST_CHANGED')
        new(root/'native.manifest.json',manifest)
        remote=a['remote_configuration'] is not None
        partition=planning.partition_manifest(manifest,remote)
        new(root/'partition.json',partition)
        module,profile,locks,closed=load_closed_resources(manifest)
        closed_usage=closed['candidate']
        need(closed_usage['logical_bytes']<=4*GIB,'CLOSED_OLD_CAP_FAILED')
        (root/'batches').mkdir()
        byid={f['field_id']:f for f in manifest['fields']}
        # All pilot packets remain separate. Unavailable remote packets have
        # never been granted and receive an explicit zero-issuance disposition.
        jobs,deferred,tails,remaining_a,remaining_l=preparation_layout(partition,byid,remote)
        trials=[]
        if deferred:
            new(root/'remote.unissued.json',dict(status='NO_REMOTE_GRANT_OR_JOB_CREATED',
                reason=a['remote_disposition'],field_ids=[k for x in deferred for k in x['field_ids']],
                native_requests=0,reassigned_after_proof_of_zero_issuance=True))
        observation=admit(a,root,store,closed_usage,remaining_a,remaining_l)
        new(root/'admission.initial.json',observation)
        phase='PILOTS'
        for trial_name in dict.fromkeys(j['trial'] for j in jobs):
            need(not STOP and time.time()<deadline,'CAMPAIGN_DEADLINE_OR_STOP')
            monitor_guard(root)
            members=[j for j in jobs if j['trial']==trial_name]
            batches=[batch_for(a,[byid[k] for k in j['ids']],j['name'],j['site'],j['workers'],
                               min(deadline,time.time()+1800)) for j in members]
            admit(a,root,store,closed_usage,remaining_a,remaining_l)
            trial_started=time.monotonic();records=dispatch_group(a,batches,root,store)
            for record,batch in [(r,next(b for b in batches if b['batch_id']==r['batch_id'])) for r in records]:
                record['trial']=trial_name
                new(root/(record['batch_id']+'.accepted.json'),record);accepted.append(record)
                size=engine.minimum_storage(batch)
                remaining_a-=size['allocated_bytes'];remaining_l-=size['logical_bytes']
            trial=dict(name=trial_name,fields=sum(r['fields'] for r in records),
                elapsed_seconds=time.monotonic()-trial_started,
                combined_workers=sum(b['caps']['maximum_workers'] for b in batches),records=records)
            new(root/(trial_name+'.trial.json'),trial);trials.append(trial)
            state(root,dict(phase=phase,accepted_fields=sum(p['fields'] for p in accepted),
                            total_fields=10416,last_trial=trial_name))
        allocation=select_allocation(accepted,trials,sum(len(x['field_ids']) for x in tails))
        allocation['remote_qualified']=remote
        new(root/'pilot.selection.json',allocation)
        phase='PRODUCTION'
        for item in tails:
            need(not STOP and time.time()<deadline,'CAMPAIGN_DEADLINE_OR_STOP')
            monitor_guard(root)
            members=split_production(item,byid,allocation)
            batches=[batch_for(a,[byid[k] for k in j['ids']],j['name'],j['site'],j['workers'],
                               min(deadline,time.time()+1800)) for j in members]
            admit(a,root,store,closed_usage,remaining_a,remaining_l)
            records=dispatch_group(a,batches,root,store)
            for record,batch in [(r,next(b for b in batches if b['batch_id']==r['batch_id'])) for r in records]:
                new(root/(record['batch_id']+'.accepted.json'),record);accepted.append(record)
                size=engine.minimum_storage(batch)
                remaining_a-=size['allocated_bytes'];remaining_l-=size['logical_bytes']
            state(root,dict(phase=phase,accepted_fields=sum(p['fields'] for p in accepted),
                total_fields=10416,last_batch=item['name'],allocation=allocation))
        phase='INDEPENDENT_FINAL_REPLAY';state(root,dict(phase=phase,accepted_fields=10416))
        seen=set();days=[];requests=body=header=0
        for entry in accepted:
            batch=read(checked(entry['batch']));result=engine.audit_batch(batch,Path(entry['output']))
            need(result['status']=='PASS_TECHNICAL_NATIVE_BATCH','FINAL_BATCH_REPLAY_FAILED')
            ids={f['field_id'] for f in batch['fields']};need(not seen.intersection(ids),'DUPLICATE_ACQUIRED_FIELD')
            seen.update(ids);days.extend(read(Path(entry['output'])/'daily.json'))
            requests+=result['requests'];body+=result['body_reserved_or_observed_bytes']
            header+=result['header_reserved_or_observed_bytes']
        need(seen==set(byid) and requests==10416 and len(days)==651
             and body==manifest['summary']['selected_native_body_bytes'],'WHOLE_NATIVE_UNION_FAILED')
        need(body<=a['maximum_body_bytes']
             and header<=a['maximum_header_bytes'],'BODY_OR_HEADER_CAP_EXCEEDED')
        module.guard(profile,full=True)
        days=sorted(days,key=lambda d:(d['interval_start_utc'],d['weather_issue_date']))
        new(root/'historical.daily.json',days)
        table=io.StringIO();columns=['target_date','weather_issue_date','interval_start_utc',
            'interval_end_utc','ppt_mm','soil_m3_m3','log1p_ppt_mm','log1p_soil_m3_m3']
        writer=csv.DictWriter(table,fieldnames=columns);writer.writeheader()
        for day in days:
            need(math.isclose(day['log1p_ppt_mm'],math.log1p(day['ppt_mm']),rel_tol=0,abs_tol=1e-14)
                 and math.isclose(day['log1p_soil_m3_m3'],math.log1p(day['soil_m3_m3']),rel_tol=0,abs_tol=1e-14),
                 'LOG1P_DAILY_VALUES_CHANGED')
            writer.writerow(dict(target_date=day['interval_start_utc'][:10],
                **{k:day[k] for k in columns if k!='target_date'}))
        engine.write_new(root/'historical.daily.csv',table.getvalue().encode())
        result=dict(status='PASS_TECHNICAL_EXPANDED_NATIVE_UNION',manifest=identity(root/'native.manifest.json'),
            partition=identity(root/'partition.json'),accepted=accepted,requests=requests,
            observed_body_bytes=body,charged_header_bytes=header,fields=10416,days=651,
            inherited_verified_fields=24768,complete_required_fields=35184,
            inherited_daily_definitions=1548,complete_daily_definitions=2199,
            remote_disposition=a['remote_disposition'],remote_route_pending=not remote,
            final_resources=admit(a,root,store,closed_usage,0,0),**engine.FLAGS)
    except BaseException as error:
        result=dict(status='HOLD',phase=phase,error_type=type(error).__name__,
            category=error_category(error),
            accepted=accepted,accepted_fields=sum(x['fields'] for x in accepted),
            remote_disposition=a['remote_disposition'],**engine.FLAGS)
    finally:
        for handle in locks:handle.close()
    result.update(finished_utc=now(),elapsed_seconds=time.monotonic()-started,
                  process_usage=dict(cpu_user=resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                  cpu_system=resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                  peak_resident_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    new(root/'campaign.final.json',result)
    return result


def launch(path):
    a,root,store=authority(path)
    need(time.time()<a['expires_epoch'] and not (root/'campaign.launch.json').exists(),
         'SPENT_OR_EXPIRED_CAMPAIGN')
    proof=composed_preflight(a,root) if a.get('requires_composed_preflight') else None
    checked(a['qualification']);args=[sys.executable,'-B',str(root/'sources'/'run_gefs_dual_site.py'),
                                     '--authority',str(path),'--worker']
    out=(root/'campaign.stdout.log').open('xb');err=(root/'campaign.stderr.log').open('xb')
    child=watcher=None
    try:
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',
                 OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
        child=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=out,stderr=err,
            start_new_session=True,env=env,preexec_fn=lambda:limits(True))
        witness=process(child.pid)
        new(root/'campaign.launch.json',dict(worker=witness,utc=now(),deadline_epoch=a['expires_epoch'],
            preflight=identity(root/'campaign.preflight.json') if proof is not None else None))
        watcher=subprocess.Popen([sys.executable,'-B',str(root/'sources'/'run_gefs_dual_site.py'),
            '--authority',str(path),'--watch'],stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True,env=env,
            preexec_fn=lambda:limits(False))
        new(root/'campaign.watch.launch.json',dict(watcher=process(watcher.pid),utc=now()))
        return dict(status='LAUNCHED_WAITING_ACCEPTED_METADATA',worker=witness,
                    watcher=process(watcher.pid),root=str(root),store=str(store))
    except BaseException:
        for owned in (watcher,child):
            if owned is not None and owned.poll() is None:
                os.killpg(owned.pid,signal.SIGTERM)
                try:owned.wait(timeout=5)
                except subprocess.TimeoutExpired:os.killpg(owned.pid,signal.SIGKILL);owned.wait(timeout=5)
        raise
    finally:out.close();err.close()


def watch(path):
    global COMMAND_ROOT
    a,root,_=authority(path);launch=read(root/'campaign.launch.json');target=launch['worker']
    COMMAND_ROOT=root
    new(root/'campaign.watch.ready.json',dict(watcher=process(os.getpid()),utc=now()))
    signals=[];children=[];remote=[]
    while alive(target) and time.time()<a['expires_epoch']:
        time.sleep(10)
    if alive(target):
        os.killpg(target['pid'],signal.SIGTERM);signals.append('TERM')
        for _ in range(240):
            if not alive(target):break
            time.sleep(1)
        if alive(target):os.killpg(target['pid'],signal.SIGKILL);signals.append('KILL')
    need(not alive(target),'OWNED_CAMPAIGN_DID_NOT_CLOSE')
    # Separately sessioned batch children also close after an abrupt coordinator
    # exit. Their own parent-death signal covers the pre-receipt spawn window.
    records=sorted(root.glob('*.launch.json'));need(len(records)<=4096,'CHILD_REGISTRY_CAP')
    for path in records:
        if path.name.startswith('campaign.'):continue
        witness=read(path)['worker'];sent=[]
        if alive(witness):
            os.killpg(witness['pid'],signal.SIGTERM);sent.append('TERM')
            for _ in range(5):
                if not alive(witness):break
                time.sleep(1)
            if alive(witness):os.killpg(witness['pid'],signal.SIGKILL);sent.append('KILL')
        for _ in range(5):
            if not alive(witness):break
            time.sleep(1)
        need(not alive(witness),'OWNED_BATCH_DID_NOT_CLOSE')
        children.append(dict(process=witness,closed=True,signals=sent))
    if a.get('remote_configuration'):
        for path in sorted(root.glob('*.slurm.json')):
            name=path.name[:-len('.slurm.json')]
            completed=(root/(name+'.accepted.json')).exists()
            previous=root/(name+'.remote.cleanup.json')
            if completed:continue
            if previous.exists():
                remote.append(read(previous));continue
            config=read(checked(a['remote_configuration']))
            remote.append(remote_cleanup(read(path),root,name,config.get('control_socket')))
    final=root/'campaign.final.json'
    value=read(final) if final.exists() else dict(status='HOLD',category='FINAL_ABSENT')
    clean=not signals and not any(c['signals'] for c in children) and all(
        r['status']=='PASS_OWNED_REMOTE_CLOSURE' for r in remote)
    return new(root/'campaign.watch.final.json',dict(status=value['status'] if clean else 'HOLD',
        worker_physically_closed=True,signals=signals,final=identity(final) if final.exists() else None,
        children=children,remote_cleanup=remote,finished_utc=now(),**engine.FLAGS))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepare',action='store_true');p.add_argument('--root',type=Path)
    p.add_argument('--store',type=Path);p.add_argument('--qualification',type=Path)
    p.add_argument('--remote-config',type=Path);p.add_argument('--authority',type=Path)
    p.add_argument('--zero-issuance-handoff',type=Path)
    p.add_argument('--batch-worker',action='store_true');p.add_argument('--batch',type=Path)
    p.add_argument('--command-worker',action='store_true');p.add_argument('--command')
    p.add_argument('--output',type=Path);p.add_argument('--workers',type=int)
    g=p.add_mutually_exclusive_group();g.add_argument('--launch',action='store_true')
    g.add_argument('--worker',action='store_true');g.add_argument('--watch',action='store_true')
    a=p.parse_args()
    if a.command_worker:
        command=json.loads(a.command)
        need(type(command) is list and 0<len(command)<=80 and all(type(s) is str
             and '\x00' not in s and len(s)<=32768 for s in command),'COMMAND_VECTOR_INVALID')
        bind_owner();os.execvp(command[0],command)
    elif a.batch_worker:result=batch_worker(a.batch,a.output,a.workers)
    elif a.prepare:
        result=prepare(a.root,a.store,a.qualification,a.remote_config,a.zero_issuance_handoff)
    elif a.launch:result=launch(a.authority)
    elif a.worker:result=worker(a.authority)
    elif a.watch:result=watch(a.authority)
    else:p.error('Choose prepare, launch, worker or watch')
    print(json.dumps(result if not a.worker else {k:result[k] for k in ('status','finished_utc')},sort_keys=True))


if __name__=='__main__':main()
