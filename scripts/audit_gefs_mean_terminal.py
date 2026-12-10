#!/usr/bin/env python3
"""One-shot offline GEFS terminal assessment; default plan/status never acquires.

Waits for the existing collector to stop, preserves its lifetime accounting,
uses its frozen native replay, and verifies existing compact outputs. No
prepare/recover/restart, model fit, source promotion, or numerical substitute.
"""
from __future__ import annotations
import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime,timedelta,timezone
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
import time

RUNTIME=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_recovery_20261209_r01/future_mean')
GIB=1024**3
CAPS=dict(body=8*GIB,index=2*GIB,attempts=68634,per_request=2,retention=4*GIB,
    ancillary=64*1024**2,summaries=16*1024**2,free=74*GIB+320*1024**2)
SETTLED={'complete','phase_complete','checkpoint','finished_with_holds','deferred_service','fatal'}
CHARGE_EVENTS={'body_charge','uncertain_body_bound_charge','interrupted_request_bound_charge'}
LEDGER_EVENTS=CHARGE_EVENTS|{'request','request_complete','request_error','response','response_headers',
    'interrupted_request_settled','transport_recovery_decision','http503_response_evidence','http503_retry_decision',
    'gefs_mean_deferred503_decision','gefs_mean_deferred503_policy_fatal'}

class Hold(ValueError):pass

def require(ok,reason):
    if not ok:raise Hold(reason)

def utc(value=None):
    result=datetime.now(timezone.utc) if value is None else datetime.fromisoformat(value.replace('Z','+00:00'))
    require(result.tzinfo is not None,'Aware UTC timestamp required');return result.astimezone(timezone.utc)

def now():return utc().isoformat()

def read(path):return json.loads(Path(path).read_bytes())

def within(path,root):
    path,root=Path(path).resolve(),Path(root).resolve()
    return path==root or root in path.parents

def finalization_open(auth):
    require(utc()<=utc(auth['audit_until_utc']),'Bounded terminal-finalization deadline reached')

def identity(path,limit=None):
    path=Path(path);require(path.is_file() and not path.is_symlink(),'Regular bound local file required: '+str(path))
    with path.open('rb') as stream:raw=stream.read() if limit is None else stream.read(limit)
    require(limit is None or len(raw)==limit,'Ledger prefix is shorter than bound identity')
    return dict(path=str(path.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def checked(ref,*,prefix=False):
    require(identity(ref['path'],ref['bytes'] if prefix else None)==ref,'Bound '+('prefix' if prefix else 'file')+' changed')
    return Path(ref['path'])

def put(path,value,*,immutable=True):
    path=Path(path);raw=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    require(len(raw)<=256*1024,'Terminal receipt exceeds256KiB')
    if immutable:
        with path.open('xb') as out:out.write(raw);out.flush();os.fsync(out.fileno())
    else:
        temporary=path.with_name(path.name+'.tmp.'+str(os.getpid()))
        with temporary.open('xb') as out:out.write(raw);out.flush();os.fsync(out.fileno())
        temporary.replace(path)
    return identity(path)

def request_key(url,start,end):
    return hashlib.sha256((json.dumps([url,start,end],sort_keys=True,separators=(',',':'))+'\n').encode()).hexdigest()

def reconcile_ledger(raw,*,allow_pending=False):
    """Independent accounting implementation, not a call to the collector Budget.

    request_id may legitimately recur after settlement; only active reuse is
    invalid. Exact-request attempts count every request event, including errors.
    """
    require(not raw or raw.endswith(b'\n'),'Truncated lifetime ledger record')
    counts=dict(bytes=0,observed_bytes=0,uncertain_bytes=0,request_attempts=0,index_bytes=0)
    pending={};attempts=Counter();events=Counter();occurrences=Counter()
    for number,line in enumerate(raw.splitlines(),1):
        row=json.loads(line);event=row['event'];events[event]+=1;rid=row.get('request_id')
        require(event in LEDGER_EVENTS,'Unknown lifetime ledger event')
        require('charged_bytes' not in row or event in CHARGE_EVENTS,'Unknown charged event form')
        require('read_bytes' not in row or event in ('body_charge','response'),'Unknown observed-charge event form')
        if event=='request':
            require(isinstance(rid,str) and rid not in pending,'Duplicate active request identity')
            amount=row['reserved_bytes'];require(type(amount) is int and amount>0,'Invalid request reservation')
            start,end=row.get('byte_start'),row.get('byte_end')
            require((start is None and end is None) or (type(start) is int and type(end) is int and 0<=start<=end),
                'Invalid exact request range')
            if start is not None:require(amount==end-start+1,'Native reservation differs from exact range')
            else:require(row['url'].endswith('.idx') and amount<=128*1024,'Invalid bounded index reservation')
            pending[rid]=dict(reserved=amount,charged=0,index=row['url'].endswith('.idx'))
            attempts[request_key(row['url'],start,end)]+=1;occurrences[rid]+=1;counts['request_attempts']+=1
        elif event in ('body_charge','uncertain_body_bound_charge','interrupted_request_bound_charge'):
            amount=row['read_bytes'] if event=='body_charge' else row['charged_bytes']
            require(type(amount) is int and amount>0 and rid in pending,'Unbound or invalid body charge')
            slot=pending[rid];slot['charged']+=amount
            require(slot['charged']<=slot['reserved'],'Body charges exceed reservation')
            counts['bytes']+=amount;counts['observed_bytes' if event=='body_charge' else 'uncertain_bytes']+=amount
            if slot['index']:counts['index_bytes']+=amount
            if event=='interrupted_request_bound_charge':pending.pop(rid)
        elif event in ('request_complete','request_error','response','interrupted_request_settled'):
            # Old qualified producers permit a supplementary response event
            # after settlement; it cannot create or erase a body charge.
            pending.pop(rid,None)
    require(allow_pending or not pending,'Unsettled lifetime request accounting')
    require(counts['bytes']==counts['observed_bytes']+counts['uncertain_bytes'],'Charge reconciliation failed')
    require(counts['bytes']<=CAPS['body'] and counts['index_bytes']<=CAPS['index']
        and counts['request_attempts']<=CAPS['attempts'] and max(attempts.values(),default=0)<=CAPS['per_request'],
        'Inherited lifetime cap exceeded')
    return dict(counters=counts,pending_requests=len(pending),active_reservations=len(pending),
        exact_request_keys=len(attempts),maximum_exact_attempts=max(attempts.values(),default=0),
        repeated_exact_keys={k:v for k,v in attempts.items() if v>1},
        attempt_map_sha256=hashlib.sha256(json.dumps(dict(attempts),sort_keys=True,separators=(',',':')).encode()).hexdigest(),
        reused_settled_request_ids=sum(v-1 for v in occurrences.values()),event_counts=dict(events))

def module_from_file(path,name):
    path=Path(path);sys.path.insert(0,str(path.parent))
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module);return module

@contextmanager
def no_network():
    def refused(*a,**k):raise RuntimeError('Terminal assessment forbids network')
    saved=[(socket,'create_connection',socket.create_connection),(socket,'getaddrinfo',socket.getaddrinfo),
        (socket.socket,'connect',socket.socket.connect),(socket.socket,'connect_ex',socket.socket.connect_ex)]
    try:
        for owner,name,_ in saved:setattr(owner,name,refused)
        yield
    finally:
        for owner,name,value in saved:setattr(owner,name,value)

def validate_authorization(path):
    auth=read(path)
    require(auth['kind']=='gefs_mean_terminal_audit_authorization' and auth['schema_version']==1
        and auth['root_review_approved'] is True and auth['auditor']==identity(__file__),'Root-bound one-shot terminal authorization required')
    require(sys.executable==auth['python_executable'],'Qualified Python interpreter changed')
    require(Path(auth['output_root']).is_absolute() and Path(auth['runtime']).is_absolute(),'Absolute bounded runtime/output paths required')
    runtime=Path(auth['runtime'])
    require(checked(auth['manifest'])==runtime/'manifest.json' and checked(auth['collector'])==runtime/'sources/continue_gefs_mean_future.py',
        'Actual frozen collector/manifest required')
    checked(auth['frozen_monitor']);checked(auth['consumer_authorization']);checked(auth['producer_qualification'])
    consumer=read(auth['consumer_authorization']['path']);manifest=read(auth['manifest']['path'])
    require(consumer['producer_qualification']==auth['producer_qualification']==manifest['producer_qualification'],
        'Consumer and producer qualification differ')
    require(consumer['monitor']==auth['frozen_monitor'],'Actual frozen consumer monitor differs')
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}',auth['active_window_id']) is not None,
        'Invalid existing window identity')
    require(checked(auth['active_window_authorization'])==runtime/'windows'/auth['active_window_id']/'authorization.json',
        'Existing bound collection window required')
    window_auth=read(auth['active_window_authorization']['path'])
    require(window_auth['phase']=='collect' and window_auth['window_id']==auth['active_window_id'] and
        window_auth['manifest']==auth['manifest'] and window_auth['source']==auth['collector'],
        'Terminal assessment must refer to the existing collection window')
    output=Path(auth['output_root']).resolve()
    require(not within(output,runtime.parent) and all(Path(p).is_absolute() for key in
        ('additional_retention_roots','additional_ancillary_roots','additional_summary_roots') for p in auth[key]),
        'Additional audit outputs must remain outside the existing collector stage')
    require(any(within(output,p) for p in auth['additional_retention_roots']) and
        any(within(output,p) for p in auth['additional_ancillary_roots']),
        'Terminal outputs must count in shared candidate and ancillary storage')
    require(all(not within(p,runtime.parent) and not within(runtime.parent,p) for key in
        ('additional_retention_roots','additional_ancillary_roots','additional_summary_roots') for p in auth[key]),
        'New audit roots cannot overlap or replace the preserved collector family')
    for pair in auth['source_bindings']:
        checked(pair['original']);checked(pair['frozen'])
        require(pair['original']['bytes']==pair['frozen']['bytes'] and pair['original']['sha256']==pair['frozen']['sha256'],
            'Audit source closure is not an exact frozen copy')
    require(auth['auditor'] in [pair['frozen'] for pair in auth['source_bindings']],
        'Executed terminal auditor must be a member of its frozen source closure')
    checked(auth['ledger_prefix_before_watch'],prefix=True)
    clock=read(checked(auth['execution_clock']));deadline=utc(clock['deadline_utc'])
    require(utc(auth['wait_until_utc'])<=deadline+timedelta(seconds=300)
        and utc(auth['audit_until_utc'])<=deadline+timedelta(seconds=3600)
        and utc(auth['audit_until_utc'])>=utc(auth['wait_until_utc'])
        and 0<auth['replay_timeout_seconds']<=1800 and 0<auth['maximum_output_bytes']<=16*1024**2,
        'Existing deadline and bounded finalization must be retained')
    require(auth['source_adopted'] is False and auth['fitting_authorized'] is False and auth['model_fits_started']==0,
        'Terminal audit cannot authorize source adoption or fitting')
    return auth

def process_record(pid,expected):
    path=Path('/proc')/str(pid)
    if not path.exists():return dict(pid=pid,alive=False)
    try:
        stat=(path/'stat').read_text();state=stat[stat.rfind(')')+2:].split()[0]
        command=(path/'cmdline').read_bytes().split(b'\0')
    except (FileNotFoundError,ProcessLookupError):return dict(pid=pid,alive=False)
    if state=='Z':return dict(pid=pid,alive=False,zombie=True)
    actual=[x.decode(errors='replace') for x in command if x]
    matching=expected in actual
    return dict(pid=pid,alive=matching,pid_reused=not matching)

def observation(auth):
    runtime=Path(auth['runtime']);window=runtime/'windows'/auth['active_window_id'];status=window/'monitor/status.json'
    value=read(status) if status.exists() else {}
    processes=[]
    for key,expected in (('monitor_pid',auth['frozen_monitor']['path']),('child_pid',auth['collector']['path'])):
        if value.get(key):processes.append(dict(role=key,**process_record(value[key],expected)))
    progress=read(runtime/'progress.json') if (runtime/'progress.json').exists() else None
    return dict(observed_utc=now(),processes=processes,running=any(p['alive'] for p in processes),
        progress=progress,window_receipt_exists=(window/'receipt.json').is_file(),
        monitor_receipt_exists=(window/'monitor/receipt.json').is_file(),monitor_failure_exists=(window/'monitor/failure.json').is_file())

def probe_owner(auth,manifest):
    """Probe and RELEASE; frozen replay later acquires this same lock itself."""
    runtime=Path(auth['runtime']);family=Path(manifest['family_claim']['path']).parent.parent
    opened=[]
    try:
        for path in (family/'.owner.lock',runtime/'.worker.lock'):
            require(path.is_file(),'Existing accounting-owner lock required')
            stream=path.open('r');opened.append(stream)
            try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise Hold('Accounting family still owned by a live operation')
    finally:
        for stream in reversed(opened):stream.close()

def ancestry_proof(manifest,ledger_raw):
    rows=[]
    for node in manifest['ancestry']:
        for key in ('manifest','receipt','ledger'):checked(node[key])
        raw=Path(node['ledger']['path']).read_bytes();require(ledger_raw.startswith(raw),'Current ledger lost an ancestor prefix')
        counts=reconcile_ledger(raw);record=read(node['receipt']['path'])
        require(counts['counters']==record['counters'],'Closed ancestor counters differ')
        rows.append(dict(manifest=node['manifest'],receipt=node['receipt'],ledger=node['ledger'],counters=counts['counters']))
    require(manifest['parent_ledger']==rows[-1]['ledger'],'Latest closed ancestor differs')
    return rows

def completed_origin_scope_proof(window_origins,generation_origins):
    """Compare checked origin identities; serialization order is not scope.

    Every reference is still hash-checked and its completion identifies its
    origin. Duplicate, missing, changed and relabelled references remain errors.
    This proof does not substitute for native replay or compact validation.
    """
    require(isinstance(window_origins,dict) and isinstance(generation_origins,list),
        'Window completion map and generation completion list required')
    window={};generation={}
    for label,items,result in (
            ('Window',window_origins.items(),window),
            ('Generation',((None,ref) for ref in generation_origins),generation)):
        for claimed,ref in items:
            require(isinstance(ref,dict) and set(ref)=={'path','bytes','sha256'},
                label+' completion reference shape differs')
            completion=read(checked(ref));origin=completion.get('origin')
            require(isinstance(origin,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',origin) is not None
                and completion.get('status')=='complete','Referenced complete origin identity missing')
            try:datetime.strptime(origin,'%Y-%m-%d')
            except ValueError:raise Hold('Referenced origin date invalid')
            require(claimed is None or claimed==origin,'Window key and referenced origin differ')
            require(origin not in result,label+' duplicates a completed origin')
            result[origin]=ref
    require(window==generation,'Window and generation origin identities differ')
    digest=hashlib.sha256(json.dumps(window,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return dict(kind='checked_origin_identity_equivalence_v1',origin_count=len(window),
        origins=sorted(window),identity_map_sha256=digest,
        serialized_order_differed=generation_origins!=list(window_origins.values()),
        numerical_validation_performed=False)

def terminal_receipts(auth,manifest_ref,ledger_ref,counts):
    runtime=Path(auth['runtime']);window=runtime/'windows'/auth['active_window_id'];path=window/'receipt.json'
    require(path.is_file(),'Missing core terminal receipt; preserve monitor failure and diagnose startup accounting')
    value=read(path);require(value['status'] in SETTLED and value['manifest']==manifest_ref,'Unknown or mismatched terminal state')
    require(value['phase']=='collect' and value['window_id']==auth['active_window_id'] and
        value['authorization']==auth['active_window_authorization'],'Terminal receipt belongs to another execution window')
    require(value['pending_requests']==value['active_reservations']==0 and value['counters']==counts,'Terminal accounting differs')
    require(value['ledger_prefix']==ledger_ref,'Terminal receipt does not bind the stopped full ledger')
    require(value['source_adopted'] is False and value['fitting_authorized'] is False and value['model_fits_started']==0,
        'Unexpected source or fitting permission')
    records=dict(window=identity(path),state=value['status'],value=value)
    generation=runtime/'campaign_receipt.json';closed=runtime/'GENERATION_CLOSED.json'
    if generation.exists() or closed.exists():
        require(generation.is_file() and closed.is_file(),'Incomplete generation closure')
        record=read(generation);require(read(closed)['receipt']==identity(generation) and record['ledger']==ledger_ref
            and record['manifest']==manifest_ref and record['closed'] is True and record['status']==value['status'],
            'Closed-generation receipt differs')
        require(all(record.get(k)==v for k,v in value.items() if k not in ('kind','completed_origins')),
            'Window and generation scopes differ')
        proof=completed_origin_scope_proof(value['completed_origins'],record['completed_origins'])
        records.update(generation=identity(generation),generation_closed=identity(closed),completion_scope_proof=proof)
    elif value['status']!='checkpoint':raise Hold('Non-checkpoint collection lacks its closed-generation receipt')
    monitor=window/'monitor/receipt.json';failure=window/'monitor/failure.json'
    require(monitor.is_file() or failure.is_file(),'Stopped monitor has no terminal evidence')
    if monitor.exists():
        record=read(monitor);require(record['status']==value['status'] and record['window_receipt']==identity(path),
            'Monitor and core terminal receipts disagree')
        require(record['manifest']==manifest_ref and record['phase']=='collect' and record['window_id']==auth['active_window_id']
            and record['child_exit_code']==(2 if value['status']=='fatal' else 0)
            and record['source_adopted'] is False and record['fitting_authorized'] is False and record['model_fits_started']==0
            and record['automatic_restarts']==record['network_requests_made_by_monitor']==0,'Invalid settled monitor receipt')
        records['monitor']=identity(monitor)
    if failure.exists():records['monitor_failure']=identity(failure)
    return records

def resource_report(auth,manifest,consumer,*,incoming=0):
    def dedup_roots(values):
        roots=sorted({str(Path(p).resolve()) for p in values},key=len);kept=[]
        for text in roots:
            p=Path(text)
            if not any(q==p or q in p.parents for q in kept):kept.append(p)
        return kept
    def usage(roots):
        logical=allocated=0
        for root in dedup_roots(roots):
            files=list(root.rglob('*')) if root.is_dir() else [root] if root.exists() else []
            for p in files:
                if p.is_file():s=p.stat();logical+=s.st_size;allocated+=s.st_blocks*512
        return dict(logical_bytes=logical,allocated_bytes=allocated)
    candidate=usage([*manifest['retention_roots'],*auth['additional_retention_roots']])
    ancillary_roots=[*consumer['ancillary_roots'],*auth['additional_ancillary_roots']]
    for row in consumer.get('ancillary_stages',[]):
        p=Path(row['path'])
        if p.exists():ancillary_roots.extend(str(x) for x in p.iterdir() if x.name not in row['excluded_children'])
    for root in consumer.get('converter_log_runtimes',[]):ancillary_roots.extend(str(p) for p in Path(root).glob('origin=*/converter.log'))
    expected_device=Path(auth['runtime']).stat().st_dev
    for text in [*manifest['retention_roots'],*auth['additional_retention_roots'],*ancillary_roots,
            *consumer['summary_roots'],*auth['additional_summary_roots'],auth['output_root']]:
        path=Path(text)
        while not path.exists():path=path.parent
        require(path.stat().st_dev==expected_device,'Participating storage roots must share the runtime filesystem')
    ancillary=usage(ancillary_roots);summaries=usage([*consumer['summary_roots'],*auth['additional_summary_roots']])
    disk=Path(auth['output_root'])
    while not disk.exists():disk=disk.parent
    free=shutil.disk_usage(disk).free
    require(candidate['logical_bytes']+incoming<=CAPS['retention'],'Shared candidate4GiB retention exceeded')
    require(ancillary['logical_bytes']+incoming<=CAPS['ancillary'],'Shared ancillary64MiB retention exceeded')
    require(summaries['logical_bytes']<=CAPS['summaries'],'Shared compact summaries16MiB exceeded')
    require(free>=CAPS['free']+incoming,'Joint free-space reserve reached')
    require(usage([auth['output_root']])['logical_bytes']<=auth['maximum_output_bytes'],'One-shot terminal output bound exceeded')
    runtime=Path(auth['runtime']);logs=[]
    for p in runtime.glob('windows/*/monitor/worker.log'):logs.append((p,1024**2))
    for p in runtime.glob('origin=*/converter.log'):logs.append((p,65536))
    for p in Path(auth['output_root']).glob('*.log'):logs.append((p,1024**2))
    require(all(p.stat().st_size<=cap for p,cap in logs),'Bounded runtime/audit log exceeded')
    return dict(candidate=candidate,ancillary=ancillary,summaries=summaries,free_bytes=free,
        checked_logs=len(logs),snapshot_utc=now(),extra_audit_roots=auth['additional_retention_roots'])

def replay_child(auth):
    with no_network():
        core=module_from_file(checked(auth['collector']),'_gefs_terminal_frozen_core')
        result=core.replay(core.Context(auth['runtime']))
    require(result['status']=='passed' and result['network_requests']==result['model_fits_started']==0,
        'Actual frozen replay did not pass offline')
    return result

def run_replay(auth,output):
    finalization_open(auth)
    result=output/'actual_frozen_replay.json';log=output/'replay_stderr.log'
    command=[sys.executable,'-B',str(Path(__file__).resolve()),'--_replay-child','--authorization',auth['_authorization_path'],
        '--child-result',str(result)]
    start=time.monotonic();timeout=min(auth['replay_timeout_seconds'],max(0,(utc(auth['audit_until_utc'])-utc()).total_seconds()))
    require(timeout>0,'Bounded terminal-finalization deadline reached')
    with log.open('xb') as stderr:
        child=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=stderr,start_new_session=True)
        try:
            while child.poll() is None:
                put(output/'status.json',dict(kind='gefs_terminal_audit_status',phase='frozen_replay',updated_utc=now(),
                    child_pid=child.pid,automatic_restarts=0),immutable=False)
                require(time.monotonic()-start<=timeout,'Bounded frozen replay wall-time exceeded')
                require(log.stat().st_size<=1024**2,'Frozen replay stderr exceeds1MiB')
                time.sleep(15)
            require(child.returncode==0 and result.is_file(),'Actual frozen replay failed; preserve its bounded stderr')
            return read(result)
        finally:
            if child.poll() is None:
                os.killpg(child.pid,signal.SIGTERM)
                try:child.wait(timeout=35)
                except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=10)

def compact_proof(core,monitor,auth,manifest,terminal):
    consumer=read(checked(auth['consumer_authorization']));monitor.source_environment(consumer)
    actual=core.origin_refs(core.Context(auth['runtime']),manifest)
    registered={t['origin'] for t in manifest['tasks']};require(len(registered)==51 and set(actual)<=registered,'Registered origin scope changed')
    claimed=terminal['completed_origins'];require(isinstance(claimed,dict) and claimed==actual,'Terminal and actual origin maps differ')
    require(isinstance(terminal['held_origins'],dict) and set(terminal['held_origins'])<=registered
        and not set(terminal['held_origins'])&set(actual),'Held and complete origin scopes contradict')
    outputs=monitor.complete_assets(terminal,consumer)
    require(set(outputs)==set(actual),'Complete native and compact origin scopes differ')
    require(terminal['registered_scope_complete']==(len(actual)==51),'50 plus a hold cannot become51 complete')
    rows=[]
    for origin,ref in sorted(actual.items()):
        completion=read(checked(ref));require(completion['mean_control_parents']==224 and completion['native_fields']==448 and completion['daily_rows']==28,
            'Complete origin shape changed')
        validation=read(checked(outputs[origin]))
        rows.append(dict(origin=origin,completion=ref,validation_receipt=outputs[origin],weather_summary=validation['weather_summary'],
            producer_source=completion['producer_source'],manifest=completion['manifest']))
    return dict(registered_origins=51,complete_origins=len(rows),held_origins=terminal['held_origins'],
        incomplete_origins=sorted(registered-set(actual)),registered_scope_complete=len(rows)==51,prepared=rows)

def retained_diagnostics(auth,manifest):
    """Preserve hash-only retained evidence even if startup/terminal closure fails.

    This is deliberately not a second conversion validator or native replay.
    Every encountered completion remains visible; missing or malformed assets
    are reported beside it and never converted into numerical acceptance.
    """
    consumer=read(checked(auth['consumer_authorization']));runtime=Path(auth['runtime'])
    origins=sorted({task['origin'] for task in manifest['tasks']})
    require(len(origins)==51,'Diagnostic inventory requires the registered51-origin scope')
    inherited={};global_errors=[]
    for item in consumer.get('inherited_conversions',[]):
        try:
            origin=read(checked(item['completion']))['origin']
            require(origin in origins and origin not in inherited,'Malformed or duplicate inherited origin')
            inherited[origin]=item
        except (Hold,OSError,ValueError,KeyError,TypeError) as error:
            global_errors.append(dict(type=type(error).__name__,message=str(error)[:512]))
    rows=[]
    for origin in origins:
        path=Path(inherited[origin]['completion']['path']) if origin in inherited else runtime/('origin='+origin)/'completion.json'
        if not path.exists() and origin not in inherited:continue
        row=dict(origin=origin,integrity_only=True,errors=[])
        try:
            row['completion']=identity(path);completion=read(path)
            if origin in inherited:checked(inherited[origin]['completion'])
            require(completion['origin']==origin and completion['status']=='complete','Retained completion is malformed')
            for key in ('daily_means','native_provenance','manifest','producer_source'):checked(completion[key])
            if origin in inherited:
                validation=inherited[origin]['validation_receipt'];summary=inherited[origin]['weather_summary']
            else:
                conversion_path=path.parent/'conversion.json';row['conversion']=identity(conversion_path)
                conversion=read(conversion_path);require(conversion['completion']==row['completion'],'Retained conversion binds another completion')
                validation=conversion['validation_receipt'];summary=conversion['weather_summary']
            checked(validation);checked(summary);require(read(validation['path'])['weather_summary']==summary,'Retained summary references disagree')
            row.update(validation_receipt=validation,weather_summary=summary)
        except (Hold,OSError,ValueError,KeyError,TypeError) as error:
            row['errors'].append(dict(type=type(error).__name__,message=str(error)[:512]))
        rows.append(row)
    execution_evidence={}
    for name in ('failure.json','receipt.json','worker.log'):
        path=runtime/'windows'/auth['active_window_id']/'monitor'/name
        if path.is_file():execution_evidence[name]=identity(path)
    return dict(kind='gefs_retained_asset_diagnostic_inventory',integrity_only=True,numerical_acceptance=False,
        registered_origins=51,encountered_origins=len(rows),origins=rows,errors=global_errors,
        execution_evidence=execution_evidence,
        source_adopted=False,fitting_authorized=False,model_fits_started=0,network_requests=0)

def final_artifacts(auth,output,manifest,result):
    """Only completion.json commits an assessment; draft receipts never pass.

    Write all candidate bytes first, measure them, then atomically rename the
    pending sentinel. The commit adds no logical file bytes. PASS is never
    published and subsequently invalidated by another guard.
    """
    consumer=read(auth['consumer_authorization']['path'])
    try:result['resources_before_final']=resource_report(auth,manifest,consumer,incoming=512*1024)
    except (Hold,OSError,KeyError) as error:
        result.update(status='HOLD',numerical_terminal_accepted=False,resource_reason=str(error))
    draft=dict(result,status='DRAFT',proposed_status=result['status'],numerical_terminal_accepted=False)
    put(output/'assessment_candidate.json',draft)
    try:
        resources=resource_report(auth,manifest,consumer,incoming=256*1024)
        put(output/'resources_after_receipt.json',resources)
        resource_report(auth,manifest,consumer)
    except (Hold,OSError,KeyError) as error:
        result.update(status='HOLD',numerical_terminal_accepted=False,resource_reason=str(error))
    final=put(output/'assessment.json',result)
    sentinel=dict(kind='gefs_mean_terminal_audit_completion',status=result['status'],assessment=final,
        numerical_terminal_accepted=result['numerical_terminal_accepted'],
        registered_scope_complete=result['registered_scope_complete'],network_requests=0,model_fits_started=0,
        source_adopted=False,fitting_authorized=False,finished_utc=now())
    pending=output/'completion.pending.json';committed=output/'completion.json'
    try:
        resource_report(auth,manifest,consumer,incoming=4096)
        put(pending,sentinel)
        resource_report(auth,manifest,consumer,incoming=4096)
        finalization_open(auth)
    except (Hold,OSError,KeyError) as error:
        sentinel.update(status='HOLD',numerical_terminal_accepted=False,reason=str(error))
        put(output/'resource_failure.json',dict(status='HOLD',reason=str(error),invalidates=final))
        put(pending,sentinel,immutable=not pending.exists())
    require(not committed.exists(),'Terminal acceptance can be committed only once')
    pending.rename(committed)
    return dict(status=sentinel['status'],assessment=final,completion=identity(committed),
        numerical_terminal_accepted=sentinel['numerical_terminal_accepted'])

def assess(auth,output):
    manifest=read(checked(auth['manifest']));before=identity(Path(auth['runtime'])/'requests.jsonl')
    checked(auth['ledger_prefix_before_watch'],prefix=True)
    result=dict(kind='gefs_mean_terminal_assessment',status='HOLD',started_utc=now(),
        source_adopted=False,fitting_authorized=False,model_fits_started=0,network_requests=0,
        numerical_terminal_accepted=False,registered_scope_complete=False,automatic_restarts=0)
    try:result['retained_diagnostics']=retained_diagnostics(auth,manifest)
    except (Hold,OSError,ValueError,KeyError,TypeError) as error:
        result['retained_diagnostics']=dict(integrity_only=True,numerical_acceptance=False,error=dict(type=type(error).__name__,message=str(error)[:512]))
    try:
        finalization_open(auth)
        require(not observation(auth)['running'],'Existing monitor/worker still running')
        probe_owner(auth,manifest)
        raw=Path(before['path']).read_bytes();independent=reconcile_ledger(raw)
        result['independent_accounting']=independent;result['ancestry']=ancestry_proof(manifest,raw)
        result['ledger_before']=before
        with no_network():core=module_from_file(checked(auth['collector']),'_gefs_terminal_parent_core')
        ctx=core.Context(auth['runtime']);core.verify(ctx,executed=True)
        budget=core.future.original.Budget(ctx.runtime,core.LIMITS,core.future.original.Storage(ctx.runtime,core.LIMITS),'native',settle_abandoned=False)
        require(core.future.counters(budget)==independent['counters'] and not budget.pending and not budget.reservations,
            'Independent and qualified Budget counters differ')
        receipts=terminal_receipts(auth,auth['manifest'],before,independent['counters'])
        result['terminal_receipts']={k:v for k,v in receipts.items() if k!='value'}
        if independent['counters']['uncertain_bytes']:
            review=read(checked(auth['uncertain_charge_review']))
            require(review['status']=='approved' and review['ledger']==before,'Uncertain charges need explicit bound review')
        require(receipts['state']!='fatal' and 'monitor_failure' not in receipts,'Fatal terminal state requires diagnosis, not automatic acceptance')
        result['actual_replay']=run_replay(auth,output)
        require(result['actual_replay']['ledger_prefix']==before,'Replay used a different closed ledger')
        # The replay itself builds the full unique-field set from complete and
        # standalone partial records. The terminal count independently binds it.
        require(result['actual_replay']['checked_native_fields']==receipts['value']['retained_native_fields'],
            'Raw partial/complete field count differs from terminal inventory')
        monitor=module_from_file(checked(auth['frozen_monitor']),'_gefs_terminal_frozen_monitor')
        result['compact_outputs']=compact_proof(core,monitor,auth,manifest,receipts['value'])
        finalization_open(auth)
        probe_owner(auth,manifest)
        require(not observation(auth)['running'] and identity(before['path'])==before,'Accounting changed or acquisition resumed during audit')
        result['ledger_after']=identity(before['path']);result['registered_scope_complete']=result['compact_outputs']['registered_scope_complete']
        result.update(status='PASS',numerical_terminal_accepted=True,
            scope_disposition='full_registered_scope' if result['registered_scope_complete'] else 'partial_scope_with_explicit_holds')
    except (Hold,ValueError,KeyError,OSError,TypeError,RuntimeError,subprocess.SubprocessError) as error:
        result['reason']=dict(type=type(error).__name__,message=str(error))
    result['finished_utc']=now()
    return final_artifacts(auth,output,manifest,result)

def execute(auth,*,watch=False):
    output=Path(auth['output_root']);require(not output.exists(),'Use a new exclusive one-shot output directory')
    manifest=read(checked(auth['manifest']))
    resource_report(auth,manifest,read(auth['consumer_authorization']['path']),incoming=64*1024)
    output.mkdir(parents=True,exist_ok=False);put(output/'started.json',dict(started_utc=now(),authorization=identity(auth['_authorization_path']),auditor=identity(__file__)))
    while True:
        current=observation(auth)
        try:
            resource_report(auth,manifest,read(auth['consumer_authorization']['path']),incoming=64*1024)
            put(output/'status.json',dict(kind='gefs_terminal_audit_status',phase='waiting' if current['running'] else 'terminal_probe',**current),immutable=False)
            resource_report(auth,manifest,read(auth['consumer_authorization']['path']))
        except (Hold,OSError,KeyError) as error:
            value=dict(kind='gefs_mean_terminal_audit_completion',status='HOLD',numerical_terminal_accepted=False,
                reason='Waiting resource guard failed: '+str(error),finished_utc=now(),automatic_restarts=0,
                network_requests=0,model_fits_started=0,source_adopted=False,fitting_authorized=False)
            return dict(status='HOLD',completion=put(output/'completion.json',value))
        if not current['running']:
            try:probe_owner(auth,manifest);break
            except Hold as error:current['owner_hold']=str(error)
        if not watch or utc()>=utc(auth['wait_until_utc']):
            value=dict(status='HOLD',reason='Existing collector still running; no stop/restart attempted',observation=current,
                network_requests=0,model_fits_started=0,source_adopted=False,fitting_authorized=False)
            return dict(status='HOLD',waiting=put(output/'waiting_disposition.json',value))
        time.sleep(min(15,max(0,(utc(auth['wait_until_utc'])-utc()).total_seconds())))
    return assess(auth,output)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--status',action='store_true');p.add_argument('--execute',action='store_true')
    p.add_argument('--watch',action='store_true');p.add_argument('--authorization',type=Path);p.add_argument('--runtime',type=Path,default=RUNTIME)
    p.add_argument('--_replay-child',action='store_true');p.add_argument('--child-result',type=Path);args=p.parse_args(argv)
    if args._replay_child:
        auth=validate_authorization(args.authorization)
        require(args.child_result is not None and args.child_result.resolve()==Path(auth['output_root'])/'actual_frozen_replay.json',
            'Replay child output must remain inside the exclusive audit output')
        finalization_open(auth)
        result=replay_child(auth);put(args.child_result,result);return 0
    if not args.execute:
        if args.status:
            print(json.dumps(dict(kind='gefs_terminal_readonly_status',runtime=str(args.runtime),
                progress=read(args.runtime/'progress.json') if (args.runtime/'progress.json').is_file() else None,
                network_requests=0,model_fits_started=0),indent=2,sort_keys=True))
        else:print(json.dumps(dict(status='plan_only',network_requests=0,model_fits_started=0,automatic_restarts=0)))
        return 0
    auth=validate_authorization(args.authorization);auth['_authorization_path']=str(args.authorization.resolve())
    def terminate(signum,frame):raise InterruptedError('One-shot terminal audit interrupted; no restart')
    signal.signal(signal.SIGTERM,terminate)
    result=execute(auth,watch=args.watch);print(json.dumps(result,indent=2,sort_keys=True));return 0 if result['status']=='PASS' else 2

if __name__=='__main__':raise SystemExit(main())
