#!/usr/bin/env python3
"""One explicit continuation, offline replay and typed-summary conversion, without restart.

Default is offline plan. Execution needs a separate root-bound authorization;
this wrapper never restarts a child or grants another request/body allowance.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import time

STAGE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_input_recovery_20261209_r01')
RUNTIME = STAGE/'future_mean'
STATUS = STAGE/'continuation_controller'
ENTRY = RUNTIME/'sources/continue_gefs_mean_future.py'
PARENT_STAGE = STAGE.parent/'weather_inputs_completion_20261209_r01'
MEAN_PARENT = STAGE.parent/'gefs_mean_control_qualification_20261209_r01'
OUTPUT = STAGE/'shared_mean_weather/continued_summaries'


def require(ok, reason):
    if not ok: raise ValueError(reason)


def now(): return datetime.now(timezone.utc).isoformat()


def read(path): return json.loads(Path(path).read_bytes())


def identity(path):
    path=Path(path);require(path.is_file() and not path.is_symlink(),'Regular bound file required')
    raw=path.read_bytes()
    return dict(path=str(path.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def write(path,value):
    raw=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    require(len(raw)<=65536,'Wrapper receipt exceeds64KiB')
    with Path(path).open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())


def status(value):
    temporary=STATUS/('outer_status.tmp.'+str(os.getpid()))
    write(temporary,dict(kind='gefs_future_mean_continuation_outer_status',updated_utc=now(),
        wrapper_pid=os.getpid(),automatic_restarts=0,source_adopted=False,fitting_authorized=False,**value))
    temporary.replace(STATUS/'outer_status.json')


def invoke(phase, command=None):
    """Run once, with a separate process group and bounded durable monitoring."""
    log=STATUS/('outer_'+phase+'.log')
    with log.open('xb') as output:
        # Continue's full structured result already lives in its immutable
        # receipt. Avoid a second unbounded copy; preserve only bounded stderr.
        child=subprocess.Popen(command or [sys.executable,'-B',str(ENTRY),phase],
                               stdout=subprocess.DEVNULL if phase=='continue' else output,
                               stderr=output if phase=='continue' else subprocess.STDOUT,
                               start_new_session=True)
        try:
            while True:
                code=child.poll()
                status(dict(phase=phase,status='running' if code is None else 'finished',
                    child_pid=child.pid,child_exit_code=code,
                    progress=read(RUNTIME/'progress.json') if (RUNTIME/'progress.json').is_file() else None))
                cap=65536 if phase.startswith('convert_') else 1024**2
                require(log.stat().st_size<=cap,'Unexpectedly large frozen-child output; stopping group')
                if code is not None:return code
                time.sleep(15)
        finally:
            if child.poll() is None:
                os.killpg(child.pid,signal.SIGTERM)
                try:child.wait(timeout=35)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=10)


def checked(ref):
    require(identity(ref['path'])==ref,'Bound conversion source changed');return Path(ref['path'])


def conversion_sources(auth):
    require(Path(auth['repo_root']).is_absolute() and Path(auth['rscript_path']).is_absolute()
        and Path(auth['rscript_path']).is_file(),'Absolute frozen R paths required')
    converter=checked(auth['converter']);validator=checked(auth['r_validator'])
    repository=Path(auth['repo_root'])
    require(validator==repository/'R/calibration/shared_inputs_v2.R', 'Bound reader repository differs')
    require(auth['converter_repository_source']==identity(repository/'scripts/prepare_continued_weather_summary.R'),
            'Bound converter repository source differs')
    require(converter.read_bytes()==checked(auth['converter_repository_source']).read_bytes(),
            'Frozen converter differs from repository source')
    require(len(auth['r_dependencies'])>=1,'Bound reader dependencies required')
    for ref in auth['r_dependencies']:checked(ref)
    require(auth['legacy_converter'] in auth['r_dependencies']
        and checked(auth['legacy_converter'])==repository/'scripts/prepare_mean_weather_summary.R',
        'Qualified original converter engine must remain bound')
    require(auth['r_validator'] in auth['r_dependencies'],'Reader must belong to dependency bindings')
    return converter


def r_environment(auth):
    # Only package metadata is inspected; no installation or network access.
    expected=read(checked(auth['r_environment']))
    require(expected.get('kind')=='continued_mean_weather_r_environment'
        and set(expected['packages'])=={'digest','jsonlite'},'Bound R package environment required')
    script='cat(jsonlite::toJSON(list(R_version=R.version.string, packages=list(digest=as.character(utils::packageVersion("digest")),jsonlite=as.character(utils::packageVersion("jsonlite")))),auto_unbox=TRUE))'
    actual=subprocess.run([auth['rscript_path'],'--vanilla','-e',script],capture_output=True,text=True,check=True,timeout=30)
    value=json.loads(actual.stdout)
    require(value=={k:expected[k] for k in ('R_version','packages')},'Bound R version or package version changed')


def probe_qualification(auth):
    proof=read(checked(auth['probe_reconciliation']))
    require(proof['status']=='passed' and proof['network_requests']==0
        and proof['ledger']==identity(RUNTIME/'requests.jsonl'),'Reconciled closed probe ledger required')
    probe=read(checked(proof['probe_receipt']))
    require(probe['status']=='checkpoint' and probe['error'] is None
        and 0<=probe['new_wire_attempts']<=25 and 0<=probe['additional_body_bytes']<=16*1024**2
        and probe['ledger']==proof['ledger'],'Finite successful recovery probe required')
    execution=read(checked(auth['execution_authorization']))
    require(execution['probe_receipt']==proof['probe_receipt'],'Continuation authorization must bind same closed probe')
    return proof


def conversion_receipt(path, completion_ref, manifest_ref, auth):
    value=read(path);completion=read(checked(completion_ref));manifest=read(checked(manifest_ref))
    require(value['kind']=='shared_mean_weather_summary_preparation' and value['status']=='prepared_unqualified'
        and value['daily_rows']==28 and value['native_field_references']==448,
        'Complete28-day448-native typed conversion required')
    require(all(value[key] is False for key in ('source_adopted','source_editions_qualified',
        'historical_availability_qualified','fitting_authorized','history_or_response_columns_read',
        'conditional_bounds_are_forecast_uncertainty','native_decoding_repeated'))
        and value['model_fits_started']==0 and value['network_requests']==0,
        'Conversion must remain offline unqualified and fitting-free')
    expected=dict(completion=completion_ref,manifest=manifest_ref,producer_source=completion['producer_source'],
        daily_means=completion['daily_means'],native_provenance=completion['native_provenance'],
        catalogue=manifest['catalogue'],validator=auth['r_validator'],converter=auth['converter'],
        converter_repository_source=auth['converter_repository_source'])
    for key,ref in expected.items():require(value[key]==ref,'Converted lineage differs: '+key);checked(ref)
    for key in ('fixed_point','weather_summary','lineage'):checked(value[key])
    chain=value['continuation_lineage']
    require(chain['ancestor_manifest']==manifest['ancestor_manifest']
        and chain['ancestor_receipt']==manifest['ancestor_receipt']
        and chain['inherited_ledger']==manifest['inherited_ledger']
        and chain['recovery_ancestor']==completion['recovery_ancestor']
        and chain['ancestor_status']=='failed'
        and chain['numerical_validator_engine']==auth['legacy_converter'],
        'Continued conversion ancestor lineage differs')
    for key in ('ancestor_manifest','ancestor_receipt','inherited_ledger','numerical_validator_engine'):checked(chain[key])
    require(value['validator_adapter']['kind']=='exact_four_literal_lineage_adapter_v1'
        and value['validator_adapter']['numerical_expressions_changed'] is False
        and len(value['validator_adapter']['changed_literal_counts'])==4
        and all(n==1 for n in value['validator_adapter']['changed_literal_counts'].values()),
        'Exact supported unchanged numerical-engine adapter required')
    return value


def logical(root):
    if not root.exists():return 0
    return sum(p.stat().st_size for p in root.rglob('*') if p.is_file()) if root.is_dir() else root.stat().st_size


def ancillary_guard(incoming=0):
    # Candidate capacity is family-wide; the failed ancestor is not ancillary.
    extras=sum(logical(p) for root,excluded in ((STAGE,{RUNTIME}),
        (PARENT_STAGE,{PARENT_STAGE/'future_mean',PARENT_STAGE/'jan28'}))
        if root.exists() for p in root.iterdir() if p not in excluded)
    require(extras+incoming<=64*1024**2,'Ancillary64MiB bound reached')
    require(logical(STAGE)+logical(PARENT_STAGE)+logical(MEAN_PARENT)+incoming<=4*1024**3,
        'Aggregate candidate4GiB retention bound reached')
    require(shutil.disk_usage(STAGE).free>=74*1024**3+320*1024**2+incoming,
            'Joint original/candidate/scratch/shared and30GiB free reserve reached')


def convert(receipt, manifest_ref, auth, results=None):
    require(not OUTPUT.is_symlink(),'Typed output root cannot be a symbolic link')
    ancillary_guard(16*1024**2+51*65536+1024**2)
    OUTPUT.mkdir(parents=True,exist_ok=True);results=[] if results is None else results
    origins=[read(checked(ref))['origin'] for ref in receipt['completed_origins']]
    require(len(origins)==len(set(origins))==51,'Exactly51 distinct origin completions required')
    expected={task['origin'] for task in read(checked(manifest_ref))['tasks']}
    require(set(origins)==expected,'Origin completions differ from frozen manifest calendar')
    for ref in receipt['completed_origins']:
        ancillary_guard()
        converter=conversion_sources(auth);completion=read(checked(ref));origin=completion['origin']
        require(completion['manifest']==manifest_ref and len(origin)==10
            and origin[4]==origin[7]=='-' and origin.replace('-','').isdigit(),'Bound origin/manifest required')
        out=OUTPUT/('origin='+origin)
        command=[auth['rscript_path'],str(converter),'--completion',str(checked(ref)),
            '--manifest',str(checked(manifest_ref)),'--output-dir',str(out),'--repo-root',auth['repo_root']]
        if out.exists():
            require((out/'validation_receipt.json').is_file(),'Incomplete retained conversion; explicit resolution required: '+origin)
        else:
            code=invoke('convert_'+origin,command)
            require(code==0,'One-shot typed conversion failed; no retry: '+origin)
        conversion_receipt(out/'validation_receipt.json',ref,manifest_ref,auth)
        results.append(identity(out/'validation_receipt.json'))
        require(sum(p.stat().st_size for p in OUTPUT.rglob('*') if p.is_file())<=16*1024**2,
                'Typed summary16MiB retention bound reached')
        ancillary_guard()
    require(len(results)==51,'All51 typed summaries required')
    return results


def conversion_only():
    """Explicit local recovery: never invokes acquisition and never renews limits."""
    global STATUS
    def terminate(signum,frame):raise InterruptedError('Conversion-only monitor received termination')
    signal.signal(signal.SIGTERM,terminate)
    STATUS=STAGE/'continuation_conversion_controller'
    auth_path=STAGE/'continuation_conversion_authorization.r01.json';auth=read(auth_path)
    require(auth['root_review_approved'] is True and auth['wrapper']==identity(__file__)
        and auth['entry']==identity(ENTRY) and auth['manifest']==identity(RUNTIME/'manifest.json')
        and auth['continuation_invocations']==0 and auth['automatic_restarts']==0
        and auth['output_root']==str(OUTPUT),'Bound conversion-only root authorization required')
    require(sys.executable==auth['python_executable'],'Authorized interpreter changed')
    conversion_sources(auth);r_environment(auth)
    ledger=identity(RUNTIME/'requests.jsonl');receipt=read(checked(auth['closed_campaign_receipt']))
    replay=read(checked(auth['complete_replay']))
    require(receipt['status']=='complete' and receipt['ledger']==ledger
        and len(receipt['completed_origins'])==51 and receipt['source_adopted'] is False
        and receipt['fitting_authorized'] is False and receipt['model_fits_started']==0
        and replay['status']=='passed' and replay['checked_native_fields']==22848
        and replay['network_requests']==0 and auth['replay_ledger']==ledger,
        'Closed complete campaign and replay required')
    STATUS.mkdir(exist_ok=True);write(STATUS/'outer_started.json',dict(authorization=identity(auth_path),started_utc=now()))
    error=None;results=[]
    try:
        convert(receipt,identity(RUNTIME/'manifest.json'),auth,results)
        require(identity(RUNTIME/'requests.jsonl')==ledger,'Conversion-only recovery changed ledger')
    except BaseException as caught:error=dict(type=type(caught).__name__,message=str(caught))
    result=dict(kind='gefs_mean_continuation_conversion_only_receipt',status='failed' if error else 'complete',
        finished_utc=now(),authorization=identity(auth_path),ledger=ledger,typed_summary_receipts=results,
        error=error,network_requests=0,continuation_invocations=0,automatic_restarts=0,
        source_adopted=False,fitting_authorized=False,model_fits_started=0)
    write(STATUS/'outer_receipt.json',result);return 2 if error else 0


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');parser.add_argument('--conversion-only',action='store_true');args=parser.parse_args()
    if not args.execute:
        print(json.dumps(dict(continuation_invocations=0 if args.conversion_only else 1,
            offline_replay_invocations_on_complete_success=0 if args.conversion_only else 1,
            typed_origin_conversions_on_success=51,automatic_restarts=0,network_requests=0,
            source_adopted=False,fitting_authorized=False)));return 0
    if args.conversion_only:return conversion_only()
    def terminate(signum, frame):raise InterruptedError('One-shot outer wrapper received termination')
    signal.signal(signal.SIGTERM,terminate)
    # The scientific authorization continues to bind every exact source task,
    # cumulative ledger, limit and representation/feature proof independently.
    auth_path=STAGE/'continuation_outer_authorization.r01.json';auth=read(auth_path)
    require(auth['root_review_approved'] is True and auth['wrapper']==identity(__file__)
        and auth['entry']==identity(ENTRY) and auth['manifest']==identity(RUNTIME/'manifest.json')
        and auth['execution_authorization']==identity(RUNTIME/'continue_authorization.json')
        and auth['continuation_invocations']==1 and auth['offline_replay_invocations_on_success']==1
        and auth['automatic_restarts']==0 and auth['typed_origin_conversions_on_success']==51
        and auth['output_root']==str(OUTPUT),'Bound one-shot root authorization required')
    conversion_sources(auth)
    r_environment(auth)
    probe_qualification(auth)
    STATUS.mkdir(exist_ok=True)
    write(STATUS/'outer_started.json',dict(started_utc=now(),authorization=identity(auth_path),wrapper=identity(__file__)))
    error=None;controller_code=None;replay_code=None;replay_result=None;ledger_before=None;ledger_after=None;converted=[]
    try:
        require(sys.executable==auth['python_executable'],'Authorized interpreter changed')
        controller_code=invoke('continue')
        require(controller_code==0,'One-shot continuation failed; no restart or replay')
        receipt=read(RUNTIME/'continue_receipt.json')
        require(receipt['status']=='complete' and receipt['historical_requests']==0
            and len(receipt['completed_origins'])==51 and receipt['model_fits_started']==0
            and receipt['source_adopted'] is False and receipt['fitting_authorized'] is False
            and receipt['complete_source_release'] is False,'Closed51-origin candidate receipt required')
        ledger_before=identity(RUNTIME/'requests.jsonl')
        require(receipt['ledger']==ledger_before,'Closed candidate ledger changed before replay')
        replay_code=invoke('replay')
        require(replay_code==0,'One-shot offline replay failed; no retry')
        log=STATUS/'outer_replay.log';require(log.stat().st_size<=1024**2,'Unexpectedly large replay output')
        replay_result=read(log)
        require(replay_result['status']=='passed' and replay_result['checked_native_fields']==22848
            and replay_result['network_requests']==0 and replay_result['model_fits_started']==0
            and replay_result['source_adopted'] is False and replay_result['fitting_authorized'] is False,
            'Complete offline replay proof required')
        ledger_after=identity(RUNTIME/'requests.jsonl');require(ledger_after==ledger_before,'Offline replay changed acquisition ledger')
        convert(receipt,identity(RUNTIME/'manifest.json'),auth,converted)
        require(identity(RUNTIME/'requests.jsonl')==ledger_after,'Offline conversion changed acquisition ledger')
    except BaseException as caught:
        error=dict(type=type(caught).__name__,message=str(caught))
    result=dict(kind='gefs_future_mean_continuation_outer_receipt',status='failed' if error else 'complete',
        finished_utc=now(),wrapper=identity(__file__),authorization=identity(auth_path),entry=identity(ENTRY),
        manifest=identity(RUNTIME/'manifest.json'),controller_exit_code=controller_code,replay_exit_code=replay_code,
        replay_result=replay_result,closed_ledger_before_replay=ledger_before,closed_ledger_after_replay=ledger_after,
        typed_summary_receipts=converted,
        error=error,automatic_restarts=0,source_adopted=False,fitting_authorized=False,model_fits_started=0)
    status(dict(phase='finished',status=result['status'],error=error,
        controller_exit_code=controller_code,replay_exit_code=replay_code))
    write(STATUS/'outer_receipt.json',result);print(json.dumps(result,indent=2,sort_keys=True))
    return 2 if error else 0


if __name__=='__main__':raise SystemExit(main())
