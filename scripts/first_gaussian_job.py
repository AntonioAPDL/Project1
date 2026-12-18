#!/usr/bin/env python3
"""Launch/monitor exactly one approved Gaussian job; never expands a fit queue."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[1]


def need(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text())


def ref(path):
    path = Path(path).resolve()
    return dict(path=str(path), bytes=path.stat().st_size,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def checked(r):
    need(ref(r['path']) == r, 'CHANGED_JOB_DEPENDENCY: ' + r['path'])
    return Path(r['path'])


def write(path, obj, exclusive=False):
    path = Path(path)
    if exclusive:
        with path.open('x') as handle:
            json.dump(obj, handle, indent=2)
            handle.write('\n')
    else:
        temp = path.with_name(path.name + '.new')
        temp.write_text(json.dumps(obj, indent=2) + '\n')
        temp.replace(path)


def now():
    return datetime.now(timezone.utc).isoformat()


def validate(approval_path):
    approval = read(approval_path)
    need(approval['kind'] == 'owner_first_gaussian_job_approval_v1' and
         approval['single_job_fitting_authorized'] is True and approval['maximum_fits'] == 1 and
         approval['broader_calibration_authorized'] is False and
         approval['reference_replacement_authorized'] is False, 'APPROVAL_SCOPE_CHANGED')
    proposal = read(checked(approval['proposal']))
    expected = read(REPO / 'config/current_first_calibration_job.json')['proposal']
    need(approval['proposal'] == expected and proposal['kind'] == 'first_calibration_job_proposal_v1' and
         proposal['variant'] == 'N-M-T1' and proposal['origin'] == '2021-01-23' and
         proposal['expected_state_dates'] == 10250 and proposal['scope']['fits'] == 1 and
         proposal['scope']['automatic_retry'] is False and
         proposal['forecasting']['score_outcomes_in_first_job'] is False, 'UNAPPROVED_JOB_SPECIFICATION')
    need(proposal['resource_limits'] == dict(workers=1,numerical_threads=1,wall_seconds=28800,
         address_space_GiB=8,retained_MiB=64,free_space_reserve_GiB=20,wall_limit_is_ETA=False),
         'RESOURCE_SCOPE_CHANGED')
    frozen_repo = Path(proposal['adopted_input_pointer']['path']).parents[1]
    for item in proposal['code']:
        checked(item)
        relative = Path(item['path']).relative_to(frozen_repo)
        need(ref(REPO / relative)['sha256'] == item['sha256'], 'APPROVED_NUMERICAL_CODE_CHANGED')
    checked(proposal['source_release'])
    return approval, proposal


def retained_bytes(runtime):
    # Status files are atomically renamed while this snapshot is collected.
    # Use one stat per entry; a disappeared entry has no retained bytes here.
    # Other filesystem errors must still reach the resource controller.
    total = 0
    for path in runtime.rglob('*'):
        if 'scratch' in path.relative_to(runtime).parts:
            continue
        try:
            info = path.stat()
        except FileNotFoundError:
            continue
        if stat.S_ISREG(info.st_mode):
            total += info.st_size
    return total


def latest_progress(runtime):
    path = runtime / 'native_progress.log'
    if not path.exists():
        return None
    lines = path.read_text(errors='replace').splitlines()
    for line in reversed(lines):
        if '[gamsig_progress] ' in line:
            return dict(re.findall(r'(\w+)=([^ ]+)', line))
    return None


def clean_environment(proposal, runtime):
    env = {k:v for k,v in os.environ.items() if not re.match(
        r'^(NDLM_|UNIV_|DISC_|CALIBRATION_|DIRECT_REGRESSION_|UNIFIED_|MODEL_AUDIT_|QUANTILE_)',k)}
    env.update(proposal['requested_environment'])
    env.update(CALIBRATION_CODE_ROOT=str(REPO),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',
               MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1',MAKEFLAGS='-j1',
               TMPDIR=str(runtime/'scratch'),R_ENVIRON_USER='/dev/null',R_PROFILE_USER='/dev/null',
               NDLM_KALMAN_CPP_PATH=str(REPO/'R/unified/families/ndlm_main/ndlm_kalman_backend.cpp'),
               NDLM_THEORY_PROGRESS_LOG=str(runtime/'native_progress.log'),
               NDLM_THEORY_SUMMARY_LOG=str(runtime/'native_summary.log'))
    return env


def worker_limits(proposal):
    resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def stop_group(child):
    if child.poll() is not None:
        return
    os.killpg(child.pid,signal.SIGTERM)
    try:
        child.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid,signal.SIGKILL)
        child.wait()


def control(runtime):
    manifest = read(runtime/'manifest.json')
    approval, proposal = validate(checked(manifest['approval']))
    for item in manifest['code'] + manifest['input_refs']:
        checked(item)
    lock_path = Path(manifest['fit_claim'] + '.lock')
    with lock_path.open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        need(not Path(manifest['fit_claim']).exists(),'APPROVED_FIT_ALREADY_STARTED')
        need(shutil.disk_usage(runtime).free >= 20*1024**3,'DISK_RESERVE_NOT_AVAILABLE')
        (runtime/'scratch').mkdir()
        start = time.monotonic()
        with (runtime/'worker.log').open('x') as log:
            child = subprocess.Popen(['Rscript','--vanilla',str(REPO/'scripts/run_first_gaussian_job.R'),
                str(REPO),str(runtime)],cwd=REPO,env=clean_environment(proposal,runtime),
                stdout=log,stderr=subprocess.STDOUT,start_new_session=True,
                preexec_fn=lambda:worker_limits(proposal))
            reason = None
            try:
                while child.poll() is None:
                    elapsed = time.monotonic()-start
                    if elapsed >= 28800:
                        reason = 'WALL_LIMIT'
                    elif retained_bytes(runtime)>64*1024**2:
                        reason = 'RETENTION_LIMIT'
                    elif shutil.disk_usage(runtime).free<20*1024**3:
                        reason = 'DISK_RESERVE'
                    write(runtime/'controller_status.json',dict(phase='RUNNING',pid=child.pid,
                        updated_utc=now(),elapsed_seconds=elapsed,retained_bytes=retained_bytes(runtime),
                        progress=latest_progress(runtime)))
                    if reason:
                        stop_group(child)
                        break
                    time.sleep(5)
            finally:
                stop_group(child)
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        worker = read(runtime/'worker_status.json') if (runtime/'worker_status.json').exists() else {}
        phase = worker.get('phase','FAILED') if child.returncode==0 and not reason else 'STOPPED_' + (reason or 'WORKER_ERROR')
        if retained_bytes(runtime)>64*1024**2:
            phase = 'STOPPED_RETENTION_LIMIT'
        # Only this job's disposable compilation/temp directory is removed.
        shutil.rmtree(runtime/'scratch')
        result = dict(phase=phase,updated_utc=now(),exit_code=child.returncode,stop_reason=reason,
            elapsed_seconds=time.monotonic()-start,maximum_RSS_KiB=usage.ru_maxrss,
            worker_status=worker,progress=latest_progress(runtime),retained_bytes=retained_bytes(runtime),
            model_fits_started=int(Path(manifest['fit_claim']).exists()),
            additional_jobs_started=0,assessment_scoring_performed=False,article_changed=False)
        write(runtime/'controller_status.json',result)
        write(runtime/'execution_receipt.json',dict(kind='bounded_first_gaussian_job_execution_v1',
            manifest=ref(runtime/'manifest.json'),**result),exclusive=True)


def launch(approval_path, runtime):
    approval, proposal = validate(approval_path)
    need(not runtime.exists(),'PRESERVE_EXISTING_JOB_RUNTIME')
    claim = runtime.parent / ('first_gaussian_fit_claim_' + approval['proposal']['sha256'][:20])
    need(not claim.exists(),'APPROVED_FIT_ALREADY_STARTED')
    adopted = read(proposal['source_release']['path'])
    base = read(adopted['bindings']['base_numerical_release']['path'])
    origin = base['origins'][proposal['origin']]
    inputs = list(adopted['bindings'].values()) + [proposal['source_release'],proposal['adopted_input_pointer'],
        base['gauge'],base['weather'],origin['weather_forecast_reference']['base_catalog']]
    for name in ('history','forecast'):
        inputs.append(origin['hydrological_sources']['nwm'][name])
    paired = read(adopted['bindings']['glofas_selected_arrays']['path'])
    inputs.extend(x['output'] for x in paired['forecasts'] if x['origin']==proposal['origin'])
    ghash = origin['hydrological_sources']['glofas']['history']['sha256']
    inputs.extend(x['output'] for x in paired['history'] if x['source']['sha256']==ghash)
    files = sorted(set((REPO/'R/calibration').glob('*.R')) |
        set((REPO/'R/unified/families/ndlm_main').glob('*.[Rc]*')) |
        set((REPO/'R/unified/families/ndlm_univar').glob('*.R')) |
        {REPO/'R/unified/covariate_state_spec.R',REPO/'R/environmetrics/utils_data.R',
         REPO/'R/environmetrics/02_helpers_core.R',REPO/'scripts/first_gaussian_job.py',
         REPO/'scripts/run_first_gaussian_job.R',REPO/'scripts/adopt_study_input_scope.py',
         REPO/'scripts/prepare_calibration_decision_packet.py',REPO/'scripts/qualify_precalibration.py'})
    inputs = list({x['path']:x for x in inputs}.values())
    for item in inputs:
        checked(item)
    need(shutil.disk_usage(runtime.parent).free>=20*1024**3,'DISK_RESERVE_NOT_AVAILABLE')
    runtime.mkdir()
    manifest = dict(kind='approved_one_gaussian_production_job_v1',created_utc=now(),repo=str(REPO),
        git_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
        approval=ref(approval_path),proposal=approval['proposal'],fit_claim=str(claim),
        code=[ref(p) for p in files if p.is_file()],input_refs=inputs,
        fitting_authorized_for_this_job_only=True,broader_calibration_authorized=False)
    write(runtime/'manifest.json',manifest,exclusive=True)
    with (runtime/'controller.log').open('x') as log:
        child = subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'control',
            '--runtime',str(runtime)],stdout=log,stderr=subprocess.STDOUT,cwd=REPO,start_new_session=True)
    write(runtime/'launch.json',dict(controller_pid=child.pid,started_utc=now()),exclusive=True)
    print(json.dumps(dict(runtime=str(runtime),controller_pid=child.pid)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['launch','control','status'])
    parser.add_argument('--runtime',type=Path,required=True)
    parser.add_argument('--approval',type=Path)
    a=parser.parse_args();a.runtime=a.runtime.resolve()
    if a.action=='launch':
        need(a.approval is not None,'EXPLICIT_APPROVAL_REQUIRED');launch(a.approval,a.runtime)
    elif a.action=='control':
        try:
            control(a.runtime)
        except Exception as exc:
            write(a.runtime/'controller_status.json',dict(phase='FAILED_CONTROLLER',error=str(exc),updated_utc=now()))
            raise
    else:
        result=read(a.runtime/'controller_status.json') if (a.runtime/'controller_status.json').exists() else dict(phase='STARTING')
        if (a.runtime/'worker_status.json').exists():result['worker_status']=read(a.runtime/'worker_status.json')
        result['progress']=latest_progress(a.runtime)
        if (a.runtime/'launch.json').exists():
            pid=read(a.runtime/'launch.json')['controller_pid']
            command=Path('/proc')/str(pid)/'cmdline'
            try:
                result['controller_alive']=str(a.runtime).encode() in command.read_bytes()
            except FileNotFoundError:
                result['controller_alive']=False
            if result.get('phase') in ('STARTING','RUNNING') and not result['controller_alive']:
                result['phase']='STALE_CONTROLLER_REQUIRES_REVIEW'
        print(json.dumps(result,indent=2))


if __name__=='__main__':main()
