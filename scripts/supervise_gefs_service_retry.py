#!/usr/bin/env python3
"""Single-use deployment: exact retry, small qualification, finite background jobs.

Run with the original qualified interpreter. No model fit, source adoption or
historical native-weather GET is available through this command.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

import resume_gefs_service_indices as runner
import monitor_gefs_service_indices as monitor
import gefs_service_retry_resources as resources

SCRIPTS=Path(__file__).resolve().parent
ROOT_PLAN=SCRIPTS.parent/'docs/model_audit/gefs_service_continuation_plan_20261211.md'
PREVIOUS_PROTECTION=Path('/tmp/project1_gefs_flexible_space_20261211_r01/preservation.before.json')
ROOT=runner.RUNTIME
PYTHON='/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python'
need,identity,checked,read=runner.require,runner.identity,runner.checked,runner.read


def window():
    need(runner.stamp()<datetime.fromisoformat(runner.LATEST),'Latest deployment launch boundary reached')


def preservation():
    old=read(PREVIOUS_PROTECTION);checks=[]
    for row in old['protected_identity_checks']:
        expected=row['expected'];actual=identity(expected['path'])
        need(actual==expected,'Protected article/reference/user object changed')
        checks.append(dict(expected=expected,actual=actual,unchanged=True))
    article=SCRIPTS.parent.parent.parent/'project1_ucsc_phd/Evironmetrics----Corrected-3'
    need(subprocess.check_output(['git','status','--short'],cwd=article,text=True).strip()=='',
        'Article worktree changed')
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=article,text=True).strip()
    need(head==old['article_head'],'Article head changed')
    return dict(protected_identity_checks=checks,objects=len(checks),
        bytes=sum(x['expected']['bytes'] for x in checks),article_head=head,article_clean=True)


def record(path,value,packet='control',immutable=True):
    return resources.save(path,value,packet=packet,immutable=immutable)


def intent(qualification):
    return dict(kind='gefs_service_deployment_intent_v1',root_review_approved=True,
        runtime=str(ROOT),python_executable=PYTHON,
        sources={name:identity(SCRIPTS/name) for name in ('supervise_gefs_service_retry.py',
            'resume_gefs_service_indices.py','monitor_gefs_service_indices.py','gefs_service_retry_resources.py',
            'gefs_index_http503.py','gefs_mean_http503.py','gefs_mean_control_transport.py')},
        root_plan=identity(ROOT_PLAN),offline_timing_report=identity(qualification),
        latest_launch_utc=runner.LATEST,review_utc=runner.REVIEW,expires_utc=runner.EXPIRY,
        startup_acknowledgement_seconds=300,child_address_space_bytes=2*1024**3,
        child_file_bytes=256*1024**2,automatic_restarts=0,model_fits_started=0,
        metadata_HTTP_authorized=False)


def validate_intent(value):
    window();need(value['python_executable']==sys.executable==PYTHON,'Qualified original interpreter required')
    need(value==intent(value['offline_timing_report']['path']),'Deployment source/intent changed')
    for ref in value['sources'].values():checked(ref)


def verify_stage(stage):
    p=ROOT/'control'/(stage+'.receipt.json');value=read(p)
    need(value['kind']=='gefs_service_index_stage_v1' and value['stage']==stage,'Actual stage receipt required')
    need(value['status'] in (('STAGE_COMPLETED',) if stage=='retry' else
        ('QUALIFICATION_WINDOW_COMPLETED','STAGE_COMPLETED')),'Bounded stage failed; no continuation')
    count=value['new_network_attempts'];need(type(count) is int and
        (count==1 if stage=='retry' else 0<=count<=63),'Stage attempt window differs')
    need(not value['ledger_attempt_summary']['unresolved_request_ids'],'Unresolved stage request')
    before,after=value['lifetime_counters_before'],value['lifetime_counters_after']
    need(after['request_attempts']-before['request_attempts']==count
        and after['bytes']-before['bytes']==after['index_bytes']-before['index_bytes']
        and after['bytes']==after['observed_bytes']+after['uncertain_bytes']
        and after['uncertain_bytes']==0,'Stage lifetime arithmetic differs')
    need(value['diagnostic_totals_added_once']==dict(attempts=5,charged=10076160,observed=10076160,uncertain=0),
        'Diagnostic seed differs');checked(value['ledger_after']);checked(runner.PREFIX,prefix=True)
    return identity(p)


def child_limits(value):
    resource.setrlimit(resource.RLIMIT_AS,(value['child_address_space_bytes'],value['child_address_space_bytes']))
    _,hard=resource.getrlimit(resource.RLIMIT_FSIZE)
    need(hard==resource.RLIM_INFINITY or hard>=value['child_file_bytes'],'Child ledger file limit cannot fit')
    resource.setrlimit(resource.RLIMIT_FSIZE,(value['child_file_bytes'],hard))


def spawn(value,role):
    validate_intent(value);resources.guard(65536)
    window()
    source='monitor_gefs_service_indices.py' if role=='monitor' else 'resume_gefs_service_indices.py'
    args=['--authority',str(monitor.AUTHORITY)] if role=='monitor' else ['controller']
    command=[PYTHON,'-B',str(SCRIPTS/source),*args]
    record(ROOT/'control'/(role+'.launch.intent.json'),dict(role=role,command=command,
        source=value['sources'][source],intent_recorded_utc=runner.stamp().isoformat(),automatic_restarts=0))
    window()
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    process=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
        start_new_session=True,env=env,preexec_fn=lambda:child_limits(value))
    result=dict(role=role,pid=process.pid,start_ticks=None,command=command,
        source=value['sources'][source],launched_utc=runner.stamp().isoformat())
    try:
        ticks=int(Path(f'/proc/{process.pid}/stat').read_text().split(') ',1)[1].split()[19])
        result['start_ticks']=ticks
        record(ROOT/'control'/(role+'.launch.started.json'),result)
        marker=ROOT/('monitor/started.json' if role=='monitor' else 'control/controller.started.json')
        deadline=time.monotonic()+value['startup_acknowledgement_seconds']
        while time.monotonic()<deadline:
            need(process.poll() is None,'Owned child exited before acknowledgement; inspect receipts')
            if marker.exists():
                ack=read(marker);pid=ack['pid'] if role=='monitor' else ack['controller_pid']
                start=ack['start_ticks'] if role=='monitor' else ack['controller_start_ticks']
                need((pid,start)==(process.pid,ticks),'Startup process identity differs')
                expected=monitor.AUTHORITY if role=='monitor' else runner.AUTHORITY
                need(ack['authority']==identity(expected),'Startup authority differs')
                need(Path(f'/proc/{pid}/cmdline').read_bytes().rstrip(b'\0').split(b'\0')==
                    [x.encode() for x in command],'Live startup command differs')
                result['startup_acknowledgement']=identity(marker)
                record(ROOT/'control'/(role+'.launch.json'),result);return result
            time.sleep(.25)
        raise ValueError('Owned child startup acknowledgement timed out; no automatic restart')
    except Exception as error:
        error.owned_launch=result
        raise


def deploy(qualification):
    window();need(sys.executable==PYTHON,'Use qualified original interpreter')
    need(not ROOT.exists(),'Deployment runtime already exists; no automatic restart')
    snapshot=runner.build_plan();protected=preservation();value=intent(qualification);validate_intent(value)
    resource_ref=resources.admit(ROOT_PLAN)
    try:
        timing=ROOT/'monitor/metadata_timing.diagnostic.json'
        record(timing,read(qualification),packet='monitor')
        value=intent(timing);validate_intent(value)
        record(ROOT/'control/deployment.intent.json',value)
        record(ROOT/'control/preservation.before.json',protected)
        path=ROOT/'control/plan.json';record(path,snapshot)
        authority=runner.make_authority(path,SCRIPTS/'gefs_service_retry_resources.py',ROOT_PLAN)
        record(runner.AUTHORITY,authority)
        runner.prepare();validate_intent(value)
        runner.execute_stage('retry');retry=verify_stage('retry');validate_intent(value)
        runner.execute_stage('qualification');qualification_ref=verify_stage('qualification');validate_intent(value)
        authority=monitor.make_authority(ROOT_PLAN,SCRIPTS/'gefs_service_retry_resources.py',timing)
        record(monitor.AUTHORITY,authority)
        observer=spawn(value,'monitor');owner=spawn(value,'collector')
        result=dict(kind='gefs_service_deployment_v1',status='LAUNCHED_ONCE',resource_authority=resource_ref,
            retry=retry,qualification=qualification_ref,monitor=observer,collector=owner,
            automatic_restarts=0,model_fits_started=0,finished_utc=runner.stamp().isoformat())
        record(ROOT/'control/deployment.receipt.json',result);return result
    except Exception as error:
        result=dict(kind='gefs_service_deployment_v1',status='HOLD_INDEPENDENT_REVIEW',
            error_type=type(error).__name__,error=str(error)[:2048],
            owned_launch=getattr(error,'owned_launch',None),
            automatic_restarts=0,model_fits_started=0,finished_utc=runner.stamp().isoformat())
        resources.cleanup_save(ROOT/'deployment.failure.json',result);return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--timing-report',type=Path,required=True)
    args=p.parse_args();result=deploy(args.timing_report);print(json.dumps(result,sort_keys=True))
    return 0 if result['status']=='LAUNCHED_ONCE' else 2


if __name__=='__main__':raise SystemExit(main())
