#!/usr/bin/env python3
"""One authorized service-recovery window and settled-boundary R conversion.

The default is an offline plan. This monitor never allocates another budget,
restarts an interrupted process, changes source policy, or fits a model.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

STAGE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_recovery_20261209_r01')
GIB=1024**3
ORACLE_SHA='60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb'
CAPS=dict(candidate_retained_bytes=4*GIB,ancillary_bytes=64*1024**2,summary_bytes=16*1024**2,
    child_log_bytes=1024**2,converter_log_bytes=65536,joint_free_bytes=74*GIB+320*1024**2)
STATES={'complete','phase_complete','checkpoint','finished_with_holds','deferred_service','fatal'}


def require(ok,reason):
    if not ok:raise ValueError(reason)


def now():return datetime.now(timezone.utc).isoformat()


def read(path):return json.loads(Path(path).read_bytes())


def identity(path):
    path=Path(path);require(path.is_file() and not path.is_symlink(),'Regular bound local file required')
    raw=path.read_bytes();return dict(path=str(path.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def checked(ref):
    require(identity(ref['path'])==ref,'Bound local identity changed');return Path(ref['path'])


def put(path,value,*,immutable=True):
    path=Path(path);raw=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    require(len(raw)<=65536,'Compact monitor receipt exceeds64KiB')
    if immutable:
        if path.exists():require(path.read_bytes()==raw,'Immutable monitor output differs');return identity(path)
        with path.open('xb') as out:out.write(raw);out.flush();os.fsync(out.fileno())
    else:
        temporary=path.with_name(path.name+'.tmp.'+str(os.getpid()))
        with temporary.open('xb') as out:out.write(raw);out.flush();os.fsync(out.fileno())
        temporary.replace(path)
    return identity(path)


def prefix(ref):
    path=Path(ref['path']);require(path.is_file() and not path.is_symlink(),'Regular ledger required')
    require(type(ref['bytes']) is int and ref['bytes']>=0 and path.stat().st_size>=ref['bytes'],'Invalid ledger prefix')
    with path.open('rb') as stream:raw=stream.read(ref['bytes'])
    require(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],'Closed ledger prefix changed')
    return ref


def logical(root):
    root=Path(root)
    if not root.exists():return 0
    return sum(p.stat().st_size for p in root.rglob('*') if p.is_file()) if root.is_dir() else root.stat().st_size


def resource_guard(auth,*,incoming=0,summary_incoming=0):
    roots=[Path(p) for p in auth['candidate_roots']]
    require(bool(roots) and all(p.is_absolute() and not p.is_symlink() for p in roots),'Absolute family storage roots required')
    summaries=[Path(p) for p in auth['summary_roots']]
    require(bool(summaries) and all(p.is_absolute() and not p.is_symlink() for p in summaries),'Absolute shared summary roots required')
    output=Path(auth['output_root']).resolve()
    require(any(output==p.resolve() or p.resolve() in output.parents for p in summaries),
        'Actual summary output absent from storage roots')
    require(len({str(p.resolve()) for p in roots})==len(roots),'Duplicate candidate storage root')
    require(not any(a!=b and a.resolve() in b.resolve().parents for a in roots for b in roots),'Overlapping candidate storage roots')
    require(sum(logical(p) for p in roots)+incoming<=CAPS['candidate_retained_bytes'],'Family candidate4GiB cap reached')
    ancillary=sum(logical(p) for p in auth['ancillary_roots'])
    for row in auth.get('ancillary_stages',[]):
        stage=Path(row['path'])
        if stage.exists():ancillary+=sum(logical(p) for p in stage.iterdir() if p.name not in row['excluded_children'])
    for runtime in auth.get('converter_log_runtimes',[]):
        ancillary+=sum(p.stat().st_size for p in Path(runtime).glob('origin=*/converter.log') if p.is_file())
    require(ancillary+incoming<=CAPS['ancillary_bytes'],'Shared ancillary64MiB cap reached')
    require(sum(logical(p) for p in auth['summary_roots'])+summary_incoming<=CAPS['summary_bytes'],'Shared summaries16MiB cap reached')
    require(shutil.disk_usage(auth['repo_root']).free>=CAPS['joint_free_bytes']+incoming,'Joint free-space reserve reached')


def source_environment(auth):
    require(auth['kind']=='gefs_versioned_weather_consumer_authorization' and auth['schema_version']==1
        and auth['root_review_approved'] is True and auth['monitor']==identity(__file__),
        'Bound root consumer authorization required')
    repo=Path(auth['repo_root']);require(repo.is_absolute() and Path(auth['rscript_path']).is_absolute(),'Absolute frozen R paths required')
    require(checked(auth['converter'])==repo/'scripts/prepare_versioned_weather_summary.R','Wrong versioned converter path')
    require(checked(auth['numerical_oracle'])==repo/'scripts/prepare_mean_weather_summary.R'
        and auth['numerical_oracle']['sha256']==ORACLE_SHA,'Qualified numerical oracle changed')
    require(checked(auth['r_validator'])==repo/'R/calibration/shared_inputs_v2.R','Wrong existing model-reader path')
    for pair in auth['sources']:
        checked(pair['original']);checked(pair['frozen'])
        require(pair['original']['sha256']==pair['frozen']['sha256'],'Frozen source is not original byte copy')
    bound=[p['frozen'] for p in auth['sources']]
    require(all(auth[key] in bound for key in ('converter','numerical_oracle','r_validator')),'Incomplete R source closure')
    q=read(checked(auth['producer_qualification']))
    require(q['kind']=='gefs_weather_producer_qualification' and q['schema_version']==1
        and q['status']=='qualified' and q['root_review_approved'] is True
        and q['numerical_engine_sha256']==ORACLE_SHA,'Root producer qualification required')
    checked(q['root_manifest'])
    for ref in q['producer_sources']:checked(ref)
    env=read(checked(auth['r_environment']))
    require(env['kind']=='versioned_weather_r_environment' and set(env['packages'])=={'digest','jsonlite'},'R environment identity required')
    script='cat(jsonlite::toJSON(list(R_version=R.version.string, packages=list(digest=as.character(utils::packageVersion("digest")),jsonlite=as.character(utils::packageVersion("jsonlite")))),auto_unbox=TRUE))'
    result=subprocess.run([auth['rscript_path'],'--vanilla','-e',script],check=True,capture_output=True,text=True,timeout=30)
    require(json.loads(result.stdout)=={k:env[k] for k in ('R_version','packages')},'R environment changed')
    return q


def producer_profile(completion,manifest,auth):
    q=read(checked(auth['producer_qualification']))
    require(any(p['manifest_kind']==manifest['kind'] and p['manifest_schema_version']==manifest.get('schema_version',1)
        and p['completion_kind']==completion['kind'] and p['completion_schema_version']==completion.get('schema_version',1)
        and p['producer_sha256']==completion['producer_source']['sha256'] for p in q['supported_schemas']),
        'Producer is not qualified for actual schema')
    actual=completion['producer_source'];checked(actual)
    def bits(a,b):return a['bytes']==b['bytes'] and a['sha256']==b['sha256']
    require(any(bits(actual,qualified) for qualified in q['producer_sources']),'Actual producer outside qualified code identities')
    require(any(pair['frozen']==actual and any(bits(actual,qualified) and qualified in (pair['original'],pair['frozen'])
        for qualified in q['producer_sources']) for pair in manifest['sources']),
        'Actual producer outside qualified original-to-frozen binding')


def false_output(value):
    require(value['status']=='prepared_unqualified' and value['daily_rows']==28 and value['native_field_references']==448,
        'Complete28-day448-field typed summary required')
    require(all(value[k] is False for k in ('source_adopted','source_editions_qualified','historical_availability_qualified',
        'fitting_authorized','history_or_response_columns_read','conditional_bounds_are_forecast_uncertainty','native_decoding_repeated'))
        and value['network_requests']==value['model_fits_started']==0,'Summary must remain offline/source-unqualified/fitting-free')


def verify_conversion(ref,completion_ref,manifest_ref,auth,*,legacy=False):
    value=read(checked(ref));completion=read(checked(completion_ref));manifest=read(checked(manifest_ref));false_output(value)
    producer_profile(completion,manifest,auth)
    expected=dict(completion=completion_ref,manifest=manifest_ref,producer_source=completion['producer_source'],
        daily_means=completion['daily_means'],native_provenance=completion['native_provenance'],catalogue=manifest['catalogue'])
    for k,v in expected.items():require(value[k]==v,'Actual producer conversion lineage differs: '+k);checked(v)
    for k in ('weather_summary','fixed_point','lineage','converter','converter_repository_source','validator'):checked(value[k])
    if not legacy:
        require(value['converter']==auth['converter'] and value['validator']==auth['r_validator']
            and value['producer_qualification']==auth['producer_qualification']
            and value['numerical_validator_engine']==auth['numerical_oracle'],'Versioned numerical converter differs')
        require(value['schema_lineage']['manifest']==manifest_ref
            and value['schema_lineage']['producer_source']==completion['producer_source'],'Actual versioned producer differs')
    return value


def inherited(auth):
    result=[];seen=set()
    for item in auth['inherited_conversions']:
        completion=read(checked(item['completion']));origin=completion['origin']
        require(origin not in seen,'Duplicate inherited origin');seen.add(origin)
        value=verify_conversion(item['validation_receipt'],item['completion'],item['manifest'],auth,legacy=True)
        require(value['weather_summary']==item['weather_summary'],'Inherited summary changed')
        result.append(item)
    return result


def invoke(command,log,*,progress=None,max_log=1024**2,maximum_seconds=24*3600+300):
    log=Path(log);require(not log.exists(),'Use a fresh explicit monitor window/log')
    started=time.monotonic()
    with log.open('xb') as out:
        child=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=out,start_new_session=True)
        try:
            while True:
                code=child.poll()
                if progress is not None:
                    payload=dict(kind='gefs_service_monitor_heartbeat',updated_utc=now(),monitor_pid=os.getpid(),child_pid=child.pid,
                        child_exit_code=code,automatic_restarts=0,source_adopted=False,fitting_authorized=False)
                    source=Path(progress['source']);payload['progress']=read(source) if source.is_file() else None
                    put(progress['target'],payload,immutable=False)
                require(log.stat().st_size<=max_log,'Bounded child stderr exceeded')
                require(time.monotonic()-started<=maximum_seconds,'Bounded child wall-time exceeded')
                if code is not None:return code
                time.sleep(15)
        finally:
            if child.poll() is None:
                os.killpg(child.pid,signal.SIGTERM)
                try:child.wait(timeout=35)
                except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=10)


def origin_hook(args):
    auth=read(args.consumer_authorization);source_environment(auth);resource_guard(auth,incoming=256*1024,summary_incoming=65536)
    completion_ref=identity(args.completion);manifest_ref=identity(args.manifest);proof_ref=identity(args.replay_proof)
    completion=read(args.completion);proof=read(args.replay_proof)
    require(completion['manifest']==manifest_ref and completion['status']=='complete'
        and proof['status']=='passed' and proof['checked_native_fields']==448
        and proof['completion']==completion_ref and proof['manifest']==manifest_ref
        and proof['producer_source']==completion['producer_source'] and proof['network_requests']==0
        and proof['pending_requests']==proof['active_reservations']==proof['model_fits_started']==0
        and proof['source_adopted'] is False and proof['fitting_authorized'] is False,
        'Settled complete-origin replay proof required')
    ledger=prefix(proof['ledger_prefix']);before=identity(ledger['path'])
    require(before['bytes']==ledger['bytes'] and before['sha256']==ledger['sha256'],'Origin conversion requires paused settled ledger')
    output=Path(auth['output_root'])/('origin='+completion['origin']);output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists():
        require((output/'validation_receipt.json').is_file(),'Incomplete retained conversion requires explicit resolution')
    else:
        code=invoke([auth['rscript_path'],'--vanilla',str(checked(auth['converter'])),'--completion',str(args.completion),
            '--manifest',str(args.manifest),'--qualification',str(checked(auth['producer_qualification'])),
            '--output-dir',str(output),'--repo-root',auth['repo_root']],Path(args.completion).parent/'converter.log',max_log=65536,maximum_seconds=180)
        require(code==0,'One-shot per-origin R conversion failed')
    converted=identity(output/'validation_receipt.json');value=verify_conversion(converted,completion_ref,manifest_ref,auth)
    require(identity(ledger['path'])==before,'Per-origin conversion changed settled acquisition ledger')
    resource_guard(auth)
    result=dict(kind='gefs_service_origin_conversion',status='prepared_unqualified',completion=completion_ref,replay=proof_ref,
        validation_receipt=converted,weather_summary=value['weather_summary'],ledger_prefix=ledger,
        network_requests=0,model_fits_started=0,source_adopted=False,fitting_authorized=False)
    put(Path(args.completion).parent/'conversion.json',result)
    return result


def complete_assets(receipt,consumer):
    manifest=read(checked(receipt['manifest']));expected={t['origin'] for t in manifest['tasks']}
    require(len(expected)==51,'Registered51-origin calendar required')
    completed=receipt.get('completed_origins',{})
    require(isinstance(completed,dict) and set(completed)<=expected,'Completed origin map outside registered scope')
    require(receipt['registered_scope_complete']==(len(completed)==51),'Registered coverage flag contradicts actual origins')
    legacy={read(checked(item['completion']))['origin']:item for item in inherited(consumer)}
    outputs={}
    for origin,ref in completed.items():
        value=read(checked(ref));require(value['origin']==origin and value['status']=='complete','Complete origin identity differs')
        if origin in legacy:
            require(ref==legacy[origin]['completion'],'Inherited producer replaced without explicit new closure')
            outputs[origin]=legacy[origin]['validation_receipt'];continue
        path=Path(ref['path']).parent/'conversion.json'
        conversion=read(path);require(conversion['completion']==ref and conversion['status']=='prepared_unqualified',
            'Completed native origin lacks validated conversion')
        verify_conversion(conversion['validation_receipt'],ref,value['manifest'],consumer)
        checked(conversion['replay']);checked(conversion['weather_summary']);outputs[origin]=conversion['validation_receipt']
    return outputs


def validate_window(receipt,manifest,code):
    require(receipt['status'] in STATES,'Unknown terminal collector state')
    require(receipt['manifest']==manifest and receipt.get('pending_requests')==0 and receipt.get('active_reservations')==0,
        'Missing or unsettled terminal receipt')
    require(receipt['historical_requests']==0 and receipt['source_adopted'] is False
        and receipt['fitting_authorized'] is False and receipt['model_fits_started']==0,'Unexpected source/fitting permission')
    require((code==2)==(receipt['status']=='fatal') and code in (0,2),'Exit code contradicts typed terminal state')
    if receipt['status']=='complete':require(receipt['registered_scope_complete'] is True,'Complete status requires full registered scope')
    prefix(receipt['ledger_prefix']);return receipt['status']


def execute(args):
    require(isinstance(args.window_id,str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}',args.window_id),
        'Finite safe window identifier required')
    runtime=Path(args.runtime);window=runtime/'windows'/args.window_id;auth=read(args.authorization)
    consumer=read(args.consumer_authorization);source_environment(consumer);legacy=inherited(consumer)
    entry=runtime/'sources/continue_gefs_mean_future.py';manifest=identity(runtime/'manifest.json')
    require(auth['kind']=='gefs_service_window_monitor_authorization' and auth['root_review_approved'] is True
        and auth['monitor']==identity(__file__) and auth['entry']==identity(entry) and auth['manifest']==manifest
        and auth['phase']==args.phase and auth['window_id']==args.window_id
        and auth['consumer_authorization']==identity(args.consumer_authorization)
        and auth['window_authorization']==identity(window/'authorization.json')
        and auth['automatic_restarts']==0,'Exact root window monitor authorization required')
    require(sys.executable==auth['python_executable'],'Authorized Python interpreter changed')
    if args.phase=='collect':
        pilot=read(checked(auth['pilot_receipt']))
        require(pilot['status']=='phase_complete' and pilot['phase']=='pilot'
            and auth['pilot_origin_conversion'] in pilot['conversions'],'Long collection requires completed qualified pilot')
        converted=read(checked(auth['pilot_origin_conversion']));pilot_completion=read(checked(converted['completion']))
        require(pilot_completion['origin']=='2021-02-07' and converted['status']=='prepared_unqualified',
            'Long collection requires exact February7 pilot')
        verify_conversion(converted['validation_receipt'],converted['completion'],pilot_completion['manifest'],consumer)
    resource_guard(consumer,incoming=1024**2)
    monitor=window/'monitor';monitor.mkdir(exist_ok=False)
    put(monitor/'started.json',dict(authorization=identity(args.authorization),started_utc=now()))
    try:
        code=invoke([sys.executable,'-B',str(entry),args.phase,'--runtime',str(runtime),'--window-id',args.window_id],
            monitor/'worker.log',progress=dict(source=runtime/'progress.json',target=monitor/'status.json'))
        receipt_ref=identity(window/'receipt.json');receipt=read(checked(receipt_ref));state=validate_window(receipt,manifest,code)
        conversions=[]
        for ref in receipt.get('conversions',[]):
            value=read(checked(ref));require(value['status']=='prepared_unqualified' and value['network_requests']==value['model_fits_started']==0,
                'Invalid closed per-origin conversion')
            checked(value['completion']);checked(value['replay']);checked(value['validation_receipt']);checked(value['weather_summary']);conversions.append(ref)
        prepared=complete_assets(receipt,consumer) if state!='fatal' else {}
    except BaseException as error:
        put(monitor/'failure.json',dict(kind='gefs_service_monitor_failure',status='fatal',finished_utc=now(),
            error=dict(type=type(error).__name__,message=str(error)),manifest=manifest,
            source_adopted=False,fitting_authorized=False,model_fits_started=0,automatic_restarts=0))
        raise

    result=dict(kind='gefs_service_window_monitor_receipt',status=state,phase=args.phase,window_id=args.window_id,
        finished_utc=now(),window_receipt=receipt_ref,manifest=manifest,child_exit_code=code,
        inherited_conversions=legacy,conversions=conversions,prepared_origin_receipts=prepared,
        native_complete_origins=len(receipt.get('completed_origins',{})),typed_complete_origins=len(prepared),
        registered_scope_complete=receipt['registered_scope_complete'],
        network_requests_made_by_monitor=0,model_fits_started=0,source_adopted=False,fitting_authorized=False,automatic_restarts=0)
    put(monitor/'receipt.json',result);return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--execute',action='store_true');p.add_argument('--origin-hook',action='store_true')
    p.add_argument('--runtime',type=Path,default=STAGE/'future_mean');p.add_argument('--consumer-authorization',type=Path)
    p.add_argument('--authorization',type=Path);p.add_argument('--phase',choices=('index_probe','native_probe','pilot','collect'))
    p.add_argument('--window-id');p.add_argument('--completion',type=Path);p.add_argument('--manifest',type=Path);p.add_argument('--replay-proof',type=Path)
    args=p.parse_args(argv)
    if not args.execute and not args.origin_hook:
        print(json.dumps(dict(status='plan_only',automatic_restarts=0,network_requests=0,model_fits_started=0,
            per_origin_conversion=True,registered_scope=51,source_adopted=False,fitting_authorized=False)));return 0
    def terminate(signum,frame):raise InterruptedError('Explicit service monitor interrupted')
    signal.signal(signal.SIGTERM,terminate)
    if args.origin_hook:result=origin_hook(args)
    else:result=execute(args)
    print(json.dumps(result,indent=2,sort_keys=True));return 2 if result.get('status')=='fatal' else 0


if __name__=='__main__':raise SystemExit(main())
