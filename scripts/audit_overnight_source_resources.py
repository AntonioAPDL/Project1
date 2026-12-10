#!/usr/bin/env python3
"""Read-only shared storage forecasting and conservative follow-on admission.

This module never downloads, writes, signals, restarts or adopts a source.  A
projection is a reservation for new work, not enforcement over old producers.
"""
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil

GIB=1024**3
MIB=1024**2
CAPS=dict(candidate=4*GIB,ancillary=64*MIB,summaries=16*MIB,free=74*GIB+320*MIB)
FREE_COMPONENTS=dict(untouched_free_reserve_bytes=30*GIB,
    older_fullmember_forecast_obligation_bytes=40*GIB,shared_candidate_headroom_bytes=4*GIB,scratch_bytes=320*MIB)
COMMON=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01')
EXTRA_ROOT=COMMON.parent/'overnight_input_preparation_20261210_r01'
AUDITOR=COMMON/'terminal_audit_source_r01.py'
AUDITOR_SHA='f70419daf59ac064f5b5d9b5f3fd3e1cbe1eb3a792c6424e04f071ca60c75815'
HELPER=COMMON/'source_qualification_20261210_r01/root_sources.r04/prepare_source_qualification_handoff.py'
HELPER_SHA='8b0cab3286b4a31e304352bdd2fb80388c81ea507ca38d19827c2a016fe69e48'
AUTH=COMMON/'terminal_audit_authorization.r01.json'
AUTH_SHA='c9d108187c30d129d8275ddb42d9f1edce1afd77ea9b8bc0112a16cf438e9a06'
FUTURE=COMMON.parent/'gefs_service_recovery_20261209_r01/future_mean'
LAUNCH=FUTURE.parent/'detached_collection_launch.r01.json'
LAUNCH_SHA='b9c2ffe38f643048954fcdce4f6799adad30bc521e22a62fb996781201642652'
GLOFAS=COMMON/'source_qualification_20261210_r01/glofas_coherent_r01'
GLOFAS_LAUNCH_SHA='6ec50556e401f6bdf7b0dd03884d30b22423c3c3a20a287d52673a964fad5844'
FLAGS=dict(network_requests=0,model_fits_started=0,source_adopted=False,
    process_control=False,existing_controllers_modified=False)
_DOCUMENT_CACHE={}
_CLOSURE_CACHE=None


def require(ok,message):
    if not ok:raise ValueError(message)


def bounded_bytes(path,maximum):
    p=Path(path);require(p.is_file() and not p.is_symlink(),'Small regular file required')
    with p.open('rb') as f:raw=f.read(maximum+1)
    require(len(raw)<=maximum,'Bounded local read exceeded')
    return raw


def identity(path,maximum=1024**2):
    p=Path(path);raw=bounded_bytes(p,maximum)
    return dict(path=str(p.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def checked(ref,maximum=8*MIB):
    require(identity(ref['path'],maximum)==ref,'Bound source/evidence changed')
    return Path(ref['path'])


def read_json_status(path,maximum=256*1024):
    p=Path(path);raw=bounded_bytes(p,maximum)
    return json.loads(raw),dict(path=str(p.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def aware(value):
    d=datetime.fromisoformat(value.replace('Z','+00:00'))
    require(d.tzinfo is not None,'Aware UTC time required')
    return d.astimezone(timezone.utc)


def file_stamp(path):
    p=Path(path)
    if not p.exists():return None
    require(p.is_file() and not p.is_symlink(),'Regular cached evidence required')
    s=p.stat();return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)


def verified_json(ref,maximum=8*MIB,force_deep=False):
    """Reuse an immutable verified JSON only while its exact stat stamp holds."""
    key=(ref['path'],ref['bytes'],ref['sha256']);stamp=file_stamp(ref['path'])
    require(stamp is not None,'Missing bound JSON')
    cached=_DOCUMENT_CACHE.get(key)
    if not force_deep and cached and cached[0]==stamp:return cached[1]
    raw=bounded_bytes(ref['path'],maximum)
    require(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'] and file_stamp(ref['path'])==stamp,'Bound JSON changed during verification')
    value=json.loads(raw);_DOCUMENT_CACHE[key]=(stamp,value);return value


def process_observation(pid,expected_command,proc_root=Path('/proc')):
    """Exact command identity plus bounded RSS; never reveal another command."""
    require(type(pid) is int and pid>0 and expected_command and all(isinstance(x,str) for x in expected_command),'Exact process identity required')
    row=dict(pid=pid,alive=None,identity='UNKNOWN',rss_bytes=None,peak_rss_bytes=None)
    root=Path(proc_root)/str(pid)
    try:
        def proc_read(name):
            with (root/name).open('rb') as f:data=f.read(16385)
            require(len(data)<=16384,'Bounded /proc read exceeded');return data
        stat=proc_read('stat').decode();state=stat[stat.rfind(')')+2:].split()[0]
        actual=proc_read('cmdline').rstrip(b'\0').split(b'\0')
        matching=actual==[x.encode() for x in expected_command]
        row.update(alive=matching and state!='Z',identity='MATCH' if matching else 'PID_REUSED',state=state)
        fields=proc_read('status').decode().splitlines()
        for key,dest in [('VmRSS:','rss_bytes'),('VmHWM:','peak_rss_bytes')]:
            values=[v.split() for v in fields if v.startswith(key)]
            if values:
                require(len(values)==1 and len(values[0])==3 and values[0][1].isdigit() and values[0][2]=='kB','Malformed RSS units')
                row[dest]=int(values[0][1])*1024
    except (FileNotFoundError,ProcessLookupError):row.update(alive=False,identity='ABSENT')
    except (OSError,ValueError,IndexError,UnicodeError) as error:row.update(alive=None,identity='UNKNOWN',error=type(error).__name__)
    return row


def resource_profile(auth,extra_root,common=COMMON):
    """Add every new byte to candidate AND ancillary; no exclusions/adoption."""
    extra=Path(extra_root);require(extra.is_absolute() and not extra.is_symlink(),'Absolute unsymlinked extra root required')
    roots=[str(common),str(common.parent/'common_input_qualification_20261209_r01'),str(extra)]
    return dict(auth,
        additional_retention_roots=sorted(set(auth['additional_retention_roots']+roots)),
        additional_ancillary_roots=sorted(set(auth['additional_ancillary_roots']+roots)))


def dedup_roots(values):
    kept=[]
    for value in sorted({str(Path(x).resolve()) for x in values},key=len):
        p=Path(value)
        if not any(p==q or q in p.parents for q in kept):kept.append(p)
    return kept


def measure_usage(roots):
    logical=allocated=files=0
    for root in dedup_roots(roots):
        require(not root.is_symlink(),'Root symlink cannot hide allocation')
        for p in root.rglob('*') if root.is_dir() else [root] if root.exists() else []:
            require(not p.is_symlink(),'Symlink in counted resources')
            if p.is_file():
                s=p.stat();logical+=s.st_size;allocated+=s.st_blocks*512;files+=1
    return dict(logical_bytes=logical,allocated_bytes=allocated,files=files)


def measured_resources(profile,manifest,consumer):
    ancillary=[*consumer['ancillary_roots'],*profile['additional_ancillary_roots']]
    for row in consumer.get('ancillary_stages',[]):
        p=Path(row['path'])
        if p.exists():ancillary.extend(str(x) for x in p.iterdir() if x.name not in row['excluded_children'])
    for root in consumer.get('converter_log_runtimes',[]):ancillary.extend(str(p) for p in Path(root).glob('origin=*/converter.log'))
    groups=dict(candidate=[*manifest['retention_roots'],*profile['additional_retention_roots']],ancillary=ancillary,
        summaries=[*consumer['summary_roots'],*profile['additional_summary_roots']])
    device=Path(profile['runtime']).stat().st_dev
    for paths in groups.values():
        for text in paths:
            p=Path(text)
            while not p.exists():p=p.parent
            require(p.stat().st_dev==device,'Participating resource roots must share filesystem')
    output=Path(profile['output_root'])
    while not output.exists():output=output.parent
    return dict(**{key:measure_usage(paths) for key,paths in groups.items()},free_bytes=shutil.disk_usage(output).free)


def frozen_modules():
    modules=[]
    for path,expected,name in [(AUDITOR,AUDITOR_SHA,'_overnight_bound_auditor'),(HELPER,HELPER_SHA,'_overnight_bound_helper')]:
        require(identity(path)['sha256']==expected,'Qualified resource source changed')
        spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);modules.append(module)
    return modules


def verified_future_state(auth,manifest,auditor,force_deep=False):
    """Zero remaining-growth reservation requires stopped owners and closure."""
    require(identity(LAUNCH)['sha256']==LAUNCH_SHA,'Original future launch changed')
    launch,_=read_json_status(LAUNCH);require(launch['manifest']==auth['manifest'] and launch['consumer_authorization']==auth['consumer_authorization'],'Future launch lineage differs')
    monitor_auth,_=read_json_status(checked(launch['authorization']))
    require(monitor_auth['monitor']==auth['frozen_monitor'] and monitor_auth['entry']==auth['collector'] and monitor_auth['window_authorization']==auth['active_window_authorization'],'Future monitor lineage differs')
    window=Path(auth['runtime'])/'windows'/auth['active_window_id']
    status,status_ref=read_json_status(window/'monitor/status.json')
    require(status['monitor_pid']==launch['monitor_pid'],'Future monitor PID changed')
    child_command=[monitor_auth['python_executable'],'-B',auth['collector']['path'],'collect','--runtime',auth['runtime'],'--window-id',auth['active_window_id']]
    processes=[dict(role='monitor',**process_observation(launch['monitor_pid'],launch['command'])),
        dict(role='child',**process_observation(status['child_pid'],child_command))]
    state=dict(processes=processes,processes_stopped_verified=all(r['alive'] is False for r in processes),
        closed_and_settled=False,status_evidence=status_ref,closure_evidence=[],reason='Future producer still active or process identity uncertain')
    if not state['processes_stopped_verified']:return state
    try:
        global _CLOSURE_CACHE
        paths=[window/'receipt.json',Path(auth['runtime'])/'requests.jsonl',Path(auth['runtime'])/'campaign_receipt.json',Path(auth['runtime'])/'GENERATION_CLOSED.json']
        def stamp():return [(str(p),file_stamp(p)) for p in paths]
        key=json.dumps({k:auth[k] for k in ('runtime','active_window_id','manifest','collector','frozen_monitor','active_window_authorization')},sort_keys=True)
        cache=_CLOSURE_CACHE
        if not force_deep and cache and cache['key']==key and cache['stamp']==stamp():
            auditor.probe_owner(auth,manifest)
            state.update(closed_and_settled=True,reason='Stopped original owners; unchanged verified closed evidence; accounting locks free',
                closure_evidence=cache['evidence'],closure_verified_from_cache=True)
            return state
        receipt,receipt_ref=read_json_status(window/'receipt.json',MIB)
        require(receipt['status'] in auditor.SETTLED and receipt['pending_requests']==receipt['active_reservations']==0,'Missing settled future receipt')
        # Hash the stopped ledger in chunks; never apply the small-file helper.
        ledger=Path(auth['runtime'])/'requests.jsonl';before=ledger.stat();sha=hashlib.sha256();length=0
        with ledger.open('rb') as f:
            while True:
                raw=f.read(65536)
                if not raw:break
                sha.update(raw);length+=len(raw)
        after=ledger.stat();require((before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns),'Future ledger still changing')
        ref=dict(path=str(ledger.resolve()),bytes=length,sha256=sha.hexdigest())
        result=auditor.terminal_receipts(auth,auth['manifest'],ref,receipt['counters'])
        auditor.probe_owner(auth,manifest)
        require(all(process_observation(r['pid'],launch['command'] if r['role']=='monitor' else child_command)['alive'] is False for r in processes),'Future owner reappeared')
        state.update(closed_and_settled=True,reason='Both original owners stopped, exact closed ledger/receipts verified and accounting locks free',
            closure_evidence=[receipt_ref,ref,*[v for k,v in result.items() if k in ('generation','generation_closed')]],closure_verified_from_cache=False)
        _CLOSURE_CACHE=dict(key=key,stamp=stamp(),evidence=state['closure_evidence'])
    except (OSError,ValueError,KeyError,TypeError) as error:state['reason']='HOLD_CLOSURE: '+str(error)[:240]
    return state


def forecast_existing_growth(progress,future_state,observed_plan_max=0):
    require(type(progress.get('total_origins')) is int and progress['total_origins']==51,'Expected registered51-origin future scope')
    complete=progress.get('complete_origin_dates');require(isinstance(complete,list) and len(set(complete))==len(complete) and progress.get('completed_origins')==len(complete),'Complete-origin counts differ')
    held=progress.get('held_origins');require(isinstance(held,dict) and not set(held).intersection(complete),'Held/complete scope overlaps')
    remaining=51-len(complete);require(0<=len(held)<=remaining,'Invalid remaining-origin scope')
    require(type(observed_plan_max) is int and observed_plan_max>=0,'Invalid observed plan size')
    closed=future_state.get('closed_and_settled') is True and future_state.get('processes_stopped_verified') is True
    reserve=0 if closed else max(1,remaining)*MIB
    return dict(remaining_registered_origins_including_held=remaining,held_origin_count=len(held),
        reservation_bytes=reserve,reservation_policy='1MiB_per_remaining_registered_origin_including_held_minimum1MiB_until_verified_closure',
        empirical_plan_only_estimate_bytes=0 if closed else remaining*observed_plan_max,
        empirical_estimate_is_not_the_reservation=True,observed_plan_max_bytes=observed_plan_max,
        summary_reservation_bytes=0 if closed else max(1,remaining)*65536,
        future_writer_closed_and_settled=closed,candidate_native_growth_bound_known=closed,
        candidate_native_growth_upper_bound_bytes=0 if closed else None,
        existing_producer_enforcement=False,
        limitation='Admission reserves ancillary growth; active native candidate growth is unknown and independently blocks new HTTP',
        metadata_future_retention_cost='UNKNOWN_NOT_AN_AVAILABLE24MiB_ALLOCATION')


def glofas_reservation_state(retained_bytes,*,sources_verified,process_stopped,lock_free,
        queue_state,native_started,native_marker,native_receipt_verified,child_settled,expired):
    """Closed execution releases unused bytes even when scientific result is HOLD."""
    require(type(retained_bytes) is int and retained_bytes>=0,'Measured GloFAS retention required')
    terminal=queue_state in ('NATIVE_FINISHED','HOLD_NATIVE','HOLD','HOLD_DEADLINE')
    never_started=(native_started is False and not native_marker)
    evidence_closed=(never_started and (terminal or expired)) or native_receipt_verified or (terminal and native_started is True and child_settled)
    closed=bool(sources_verified and process_stopped and lock_free and evidence_closed and retained_bytes<=128*1024)
    return dict(closed_and_stopped_verified=closed,retained_bytes=retained_bytes,
        reservation_bytes=0 if closed else max(0,128*1024-retained_bytes),
        maximum_retained_bytes=128*1024,queue_state=queue_state,
        execution_closed_does_not_imply_scientific_acceptance=True,scientific_source_acceptance=False,
        reason='Source-bound queue/native execution stopped and closed; unused reservation released' if closed else 'GloFAS pending, active, uncertain or over own retention bound; priority preserved')


def glofas_execution_state():
    retained=measure_usage([GLOFAS])['logical_bytes']
    fallback=dict(retained_bytes=retained,reservation_bytes=max(0,128*1024-retained),
        closed_and_stopped_verified=False,maximum_retained_bytes=128*1024,scientific_source_acceptance=False)
    try:
        launch,launch_ref=read_json_status(GLOFAS/'queue_launch.r01.json')
        require(launch_ref['sha256']==GLOFAS_LAUNCH_SHA,'Bound GloFAS launch changed')
        qa=verified_json(launch['authorization']);checked(launch['source']);checked(launch['native_worker'])
        require(qa['queue_source']==launch['source'] and qa['native_worker']==launch['native_worker'] and qa['maximum_retained_bytes']==128*1024,'GloFAS scope changed')
        command=['python3','-B',launch['source']['path'],'--authorization',launch['authorization']['path']]
        process=process_observation(launch['pid'],command)
        status,status_ref=read_json_status(GLOFAS/'queue.status.json')
        require(status['authorization_sha256']==launch['authorization']['sha256'] and status['until_utc']==qa['until_utc'],'GloFAS queue status lineage differs')
        lock_free=False
        with (GLOFAS.parent/'packet.lock').open('rb') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);lock_free=True
            except BlockingIOError:pass
        child=status.get('child');child_settled=False
        if child is not None:
            require(type(child.get('exit_code')) is int,'Missing settled owned-child return code')
            log=checked(child['log']);require(log.parent==GLOFAS and child['log']['bytes']<=4096,'Unbounded or unrelated GloFAS child log');child_settled=True
        native_marker=any((GLOFAS/name).exists() for name in ('queue.native.used.json','network.used.json','requests.jsonl'))
        receipt_verified=False;receipt_ref=None;scientific_status='NOT_CAPTURED_OR_NOT_REVIEWED'
        receipt_path=GLOFAS/'receipt.json'
        if receipt_path.exists():
            record,receipt_ref=read_json_status(receipt_path,16384);native_auth=verified_json(qa['native_authorization'])
            require(record['kind']=='glofas_coherent_response_receipt_v1' and record['authorization']==qa['native_authorization'] and record['plan']==native_auth['plan'] and
                record['source_adopted'] is False and record['model_fits_started']==0 and record['source_eligibility'] is False,'GloFAS native receipt lineage/scope differs')
            for ref in record['sources']:checked(ref)
            source=checked(native_auth['native_source']);spec=importlib.util.spec_from_file_location('_bound_glofas_closed_native',source)
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
            accounting=module.reconcile(GLOFAS/'requests.jsonl',module.parent()['costs'])
            require(record['accounting']==accounting and record['costs']==accounting['costs'],'GloFAS native durable accounting differs')
            receipt_verified=True;scientific_status=record['status']
        result=glofas_reservation_state(retained,sources_verified=True,process_stopped=process['alive'] is False,
            lock_free=lock_free,queue_state=status['status'],native_started=status['native_started'],native_marker=native_marker,
            native_receipt_verified=receipt_verified,child_settled=child_settled,expired=datetime.now(timezone.utc)>=aware(qa['until_utc']))
        result.update(queue_process=process,queue_status_evidence=status_ref,native_receipt=receipt_ref,native_result_status=scientific_status)
        return result
    except (OSError,ValueError,KeyError,TypeError,ImportError) as error:return dict(fallback,error=type(error).__name__+': '+str(error)[:240])


def hard_cap_reasons(resources,incoming=0):
    require(type(incoming) is int and incoming>=0,'Nonnegative incoming bytes required')
    reasons=[]
    for key in ('candidate','ancillary','summaries'):
        amount=resources[key]['logical_bytes'];require(type(amount) is int and amount>=0,'Invalid measured resource amount')
        if amount+(incoming if key!='summaries' else 0)>CAPS[key]:reasons.append('HOLD_HARD_'+key.upper())
    require(type(resources['free_bytes']) is int and resources['free_bytes']>=0,'Invalid physical free bytes')
    if resources['free_bytes']<CAPS['free']+incoming:reasons.append('HOLD_FREE_SPACE_RESERVE')
    return reasons


def admit_follow_on(snapshot,incoming_retained_bytes):
    """Incoming worst-case retained bytes include all proposed final artifacts."""
    require(type(incoming_retained_bytes) is int and incoming_retained_bytes>=0,'Nonnegative complete follow-on retention required')
    r=snapshot['resources'];growth=snapshot['growth'];terminal=snapshot['terminal_reservation_bytes']
    require(type(terminal) is int and terminal in (0,16*MIB),'Qualified terminal reservation required')
    require(all(type(growth[k]) is int and growth[k]>=0 for k in ('reservation_bytes','summary_reservation_bytes')),'Nonnegative existing-growth reservations required')
    glofas=snapshot['glofas'];require(type(glofas['reservation_bytes']) is int and glofas['reservation_bytes']>=0,'Nonnegative GloFAS reservation required')
    reserved=growth['reservation_bytes']+terminal+glofas['reservation_bytes']+incoming_retained_bytes
    projected={key:r[key]['logical_bytes']+reserved for key in ('candidate','ancillary')}
    projected['summaries']=r['summaries']['logical_bytes']+growth['summary_reservation_bytes']
    reasons=hard_cap_reasons(r)
    if not growth['future_writer_closed_and_settled']:reasons.append('HOLD_FUTURE_OWNER_UNCLOSED_NATIVE_GROWTH_UNKNOWN')
    if not glofas['closed_and_stopped_verified']:reasons.append('HOLD_GLOFAS_CAPTURE_PENDING_OR_ACTIVE')
    for key,amount in projected.items():
        if amount>CAPS[key]:reasons.append('HOLD_PROJECTED_'+key.upper())
    if r['free_bytes']<CAPS['free']+reserved:reasons.append('HOLD_PROJECTED_FREE_SPACE')
    reasons.extend(snapshot.get('errors',[]))
    headroom={key:CAPS[key]-projected[key] for key in ('candidate','ancillary')}
    headroom['free']=r['free_bytes']-CAPS['free']-reserved
    return dict(status='ALLOW' if not reasons else 'HOLD',allowed=not reasons,reasons=sorted(set(reasons)),
        incoming_retained_bytes=incoming_retained_bytes,existing_growth_reservation_bytes=growth['reservation_bytes'],
        terminal_reservation_bytes=terminal,projected_bytes=projected,limits=CAPS,
        glofas_reservation_bytes=glofas['reservation_bytes'],
        minimum_headroom_bytes=max(0,min(headroom.values())) if not reasons else 0,
        signed_headroom_bytes=headroom,summary_headroom_bytes=max(0,CAPS['summaries']-projected['summaries']),
        headroom_scope='After all reservations and proposed incoming bytes; summary allowance is separate and not transferable',
        free_space_required_bytes=CAPS['free']+reserved,
        incoming_classification='candidate_and_ancillary_including_finalization',source_acceptance=False,**FLAGS)


def admit_report(snapshot,incoming_bytes):
    require(type(incoming_bytes) is int and 0<=incoming_bytes<=16384,'Local report at most16KiB')
    reasons=hard_cap_reasons(snapshot['resources'],incoming_bytes)
    return dict(status='ALLOW_REPORT_ONLY' if not reasons else 'HOLD',allowed=not reasons,reasons=reasons,
        incoming_bytes=incoming_bytes,follow_on_HTTP_authorized=False,**FLAGS)


def resource_snapshot(extra_root,*,force_deep=False):
    require(Path(extra_root)==EXTRA_ROOT,'Exact overnight preparation root required')
    auditor,helper=frozen_modules();auth,auth_ref=read_json_status(AUTH)
    require(auth_ref['sha256']==AUTH_SHA,'Frozen terminal authority changed')
    manifest=verified_json(auth['manifest'],force_deep=force_deep)
    consumer=verified_json(auth['consumer_authorization'],force_deep=force_deep)
    checked(auth['collector']);checked(auth['frozen_monitor'])
    profile=resource_profile(auth,extra_root)
    errors=[]
    try:state=verified_future_state(auth,manifest,auditor,force_deep=force_deep)
    except (OSError,ValueError,KeyError,TypeError) as error:
        state=dict(processes=[],processes_stopped_verified=False,closed_and_settled=False,reason=str(error)[:240]);errors.append('HOLD_FUTURE_STATE_EVIDENCE')
    try:
        progress,progress_ref=read_json_status(Path(auth['runtime'])/'progress.json')
        sizes=[p.stat().st_size for p in (Path(auth['runtime'])/'windows').glob('*/origin=*/index_plan.json')]
        growth=forecast_existing_growth(progress,state,max(sizes,default=0))
    except (OSError,ValueError,KeyError,TypeError) as error:
        progress_ref=None;growth=dict(reservation_bytes=51*MIB,summary_reservation_bytes=51*65536,
            future_writer_closed_and_settled=False,candidate_native_growth_bound_known=False,error=str(error)[:240]);errors.append('HOLD_FUTURE_GROWTH_EVIDENCE')
    try:terminal=helper.remaining_terminal_reservation()
    except (OSError,ValueError,KeyError,TypeError):terminal=16*MIB;errors.append('HOLD_TERMINAL_RESERVATION_EVIDENCE')
    glofas=glofas_execution_state()
    # Measure AFTER closed-writer proofs: otherwise a just-written terminal or
    # native receipt could disappear from both measured usage and reservation.
    resources=measured_resources(profile,manifest,consumer)
    return dict(kind='overnight_source_resource_snapshot_v1',observed_utc=datetime.now(timezone.utc).isoformat(),
        resources=resources,limits=CAPS,errors=errors,hard_cap_reasons=hard_cap_reasons(resources),
        physical_free_reserve_components=FREE_COMPONENTS,
        older_fullmember_scope='Separate original40GiB retention; its entire40GiB obligation remains reserved in physical free space, never released from index progress',
        terminal_reservation_bytes=terminal,future_state=state,growth=growth,glofas=glofas,
        progress_evidence=progress_ref,source_evidence=[identity(AUDITOR),identity(HELPER),auth_ref],
        extra_roots=[str(COMMON),str(COMMON.parent/'common_input_qualification_20261209_r01'),str(extra_root)],
        storage_classification='All extra runtime bytes counted as both candidate and ancillary; no exclusions',
        scientific_source_acceptance=False,**FLAGS)
