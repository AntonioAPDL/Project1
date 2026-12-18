#!/usr/bin/env python3
"""One bounded saved-output closeout after the existing Gaussian batch ends."""
import argparse
import fcntl
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time

from qualify_precalibration import checked, need, read, ref, write, timestamp

REPO = Path(__file__).resolve().parents[1]


def make_plan(repo):
    pointer = read(repo/'config/current_gaussian_screen_execution.json')
    batch = read(checked(pointer['manifest'])['path'])
    launch = checked(pointer['launch'])
    screen = read(checked(batch['screen_proposal'])['path'])
    need(batch['kind']=='approved_gaussian_screen_manifest_v1' and
         len(batch['cases'])==17 and len(screen['jobs'])==18 and
         batch['scoring_authorized'] is False and batch['article_changes_authorized'] is False,
         'BATCH_SCOPE_CHANGED')
    cases = {x['case_id']:x for x in batch['cases']}
    expected = {x['case_id'] for x in screen['jobs'] if x['action']=='proposed_new_fit'}
    need(set(cases)==expected and len(cases)==17, 'INCOMPLETE_OR_DUPLICATE_CASE_REGISTER')
    rows=[]
    for entry in screen['jobs']:
        reused = entry['action']=='reuse_completed'
        case = cases.get(entry['case_id'])
        if reused:
            run_id=batch['reuse']['original_run_id'];record_dir=batch['reuse']['record_dir']
            receipt_path=batch['reuse']['execution_receipt']['path']
        else:
            run_id=Path(case['runtime']).name;record_dir=str(Path(case['runtime'])/'results/compact')
            receipt_path=str(Path(case['runtime'])/'execution_receipt.json')
        rows.append(dict(case_id=entry['case_id'],candidate=f"N-M-T1-P0-L{int(entry['lambda']*100):02d}",
            origin=entry['origin'],lambda_=entry['lambda'],variant='N-M-T1',reused=reused,
            run_id=run_id,record_dir=record_dir,receipt_path=receipt_path,
            case_manifest=None if reused else ref(Path(case['runtime'])/'manifest.json'),
            proposal=None if reused else case['proposal']))
    for row in rows:row['lambda']=row.pop('lambda_')
    need(sum(x['reused'] for x in rows)==1 and len({x['case_id'] for x in rows})==18,
         'REUSE_OR_CASE_COUNT_CHANGED')
    return dict(kind='gaussian_screen_closeout_plan_v1',batch_manifest=pointer['manifest'],
        batch_launch=launch,batch_runtime=pointer['runtime'],reuse=batch['reuse'],rows=rows,
        closeout_repo=str(repo),maximum_wait_seconds=42*3600,poll_seconds=60,
        new_model_fits_authorized=False,scoring_authorized=False,
        code=[ref(repo/p) for p in ('scripts/gaussian_screen_closeout.py',
            'scripts/close_gaussian_screen.R','R/calibration/gaussian_screen_closeout.R',
            'scripts/qualify_precalibration.py')])


def batch_state(plan):
    root=Path(plan['batch_runtime'])
    if (root/'execution_receipt.json').exists():
        receipt=read(root/'execution_receipt.json')
        need(receipt['manifest']==plan['batch_manifest'], 'BATCH_RECEIPT_IDENTITY_CHANGED')
        return dict(terminal=True,phase=receipt['phase'],counts=receipt,
                    receipt=ref(root/'execution_receipt.json'))
    launch=read(checked(plan['batch_launch'])['path'])
    try:alive=str(root).encode() in (Path('/proc')/str(launch['controller_pid'])/'cmdline').read_bytes()
    except FileNotFoundError:alive=False
    status=read(root/'status.json') if (root/'status.json').exists() else {}
    return dict(terminal=not alive,phase=status.get('phase','STARTING') if alive else
        'STALE_CONTROLLER_REQUIRES_REVIEW',counts=status,receipt=None)


def readback_environment(output):
    env=os.environ.copy()
    env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
        R_ENVIRON_USER='/dev/null',R_PROFILE_USER='/dev/null',TMPDIR=str(output))
    return env


def readback_limits():
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def watch(output):
    plan=read(output/'plan.json')
    for item in plan['code']:checked(item)
    checked(plan['batch_manifest'])
    start=time.monotonic()
    with (output/'monitor.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        while True:
            state=batch_state(plan)
            write(output/'status.json',dict(phase='WAITING_FOR_BATCH' if not state['terminal'] else
                'READING_SAVED_RESULTS',updated_utc=timestamp(),batch_phase=state['phase'],
                qualified_total=state['counts'].get('qualified_total',1),
                active_jobs=state['counts'].get('active_jobs'),queued_new=state['counts'].get('queued_new'),
                new_fits_started=0,scoring_performed=False))
            if state['terminal']:break
            if time.monotonic()-start>=plan['maximum_wait_seconds']:
                write(output/'status.json',dict(phase='WAIT_LIMIT_REQUIRES_REVIEW',
                    updated_utc=timestamp(),batch_untouched=True));return
            time.sleep(plan['poll_seconds'])
        for item in plan['code']:checked(item)
        need(shutil.disk_usage(output).free>=20*1024**3,'DISK_RESERVE_UNAVAILABLE')
        with (output/'readback.log').open('x') as log:
            result=subprocess.run(['Rscript','--vanilla',str(REPO/'scripts/close_gaussian_screen.R'),
                str(output/'plan.json'),state['phase'],str(output/'results')],cwd=REPO,
                env=readback_environment(output),stdout=log,stderr=subprocess.STDOUT,
                timeout=600,preexec_fn=readback_limits)
        need(result.returncode==0,'CLOSEOUT_READBACK_FAILED')
        report=read(output/'results/report.json')
        retained=sum(x.stat().st_size for x in output.rglob('*') if x.is_file())
        need(retained<=16*1024**2,'CLOSEOUT_RETENTION_LIMIT')
        final=dict(phase=report['status'],updated_utc=timestamp(),
            qualified_cases=report['qualified_cases'],expected_cases=18,
            report=ref(output/'results/report.json'),batch_receipt=state['receipt'],
            retained_bytes=retained,new_fits_started=0,scoring_performed=False)
        write(output/'status.json',final)
        write(output/'execution_receipt.json',dict(kind='gaussian_screen_closeout_execution_v1',
            plan=ref(output/'plan.json'),**final),exclusive=True)


def launch(output):
    need(not output.exists(),'PRESERVE_EXISTING_CLOSEOUT')
    plan=make_plan(REPO);output.mkdir()
    write(output/'plan.json',plan,exclusive=True)
    with (output/'monitor.log').open('x') as log:
        child=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'watch',
            '--output',str(output)],cwd=REPO,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    write(output/'launch.json',dict(pid=child.pid,started_utc=timestamp()),exclusive=True)
    return dict(output=str(output),pid=child.pid,expected_cases=18,new_fits_started=0)


def status(output):
    value=read(output/'status.json') if (output/'status.json').exists() else dict(phase='STARTING')
    launch=read(output/'launch.json')
    try:alive=str(output).encode() in (Path('/proc')/str(launch['pid'])/'cmdline').read_bytes()
    except FileNotFoundError:alive=False
    value['monitor_alive']=alive
    if value['phase'] in ('STARTING','WAITING_FOR_BATCH','READING_SAVED_RESULTS') and not alive:
        value['phase']='STALE_CLOSEOUT_REQUIRES_REVIEW'
    return value


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['launch','watch','status']);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();output=args.output.resolve()
    try:
        result=launch(output) if args.action=='launch' else status(output) if args.action=='status' else watch(output)
        if result is not None:print(result)
    except Exception as exc:
        if args.action=='watch':write(output/'status.json',dict(phase='CLOSEOUT_REQUIRES_REVIEW',
            error=str(exc),updated_utc=timestamp(),batch_untouched=True))
        raise
