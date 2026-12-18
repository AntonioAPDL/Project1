#!/usr/bin/env python3
"""Execute only the approved, finite 17-fit Gaussian screen; never score it."""
import argparse
import fcntl
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import time

import first_gaussian_job as single
import prepare_gaussian_screen as proposal_module
from qualify_precalibration import checked, need, read, ref, write, timestamp

REPO = Path(__file__).resolve().parents[1]
SUCCESS = 'COMPLETE_QUALIFIED_UNSCORED'


def validate(approval_path):
    approval = read(approval_path)
    need(approval.get('kind') == 'owner_gaussian_screen_approval_v1' and
         approval.get('bounded_screen_fitting_authorized') is True and
         approval.get('maximum_new_fits') == 17 and
         all(approval.get(k) is False for k in ('calibration_selection_authorized',
             'assessment_scoring_authorized', 'reference_replacement_authorized',
             'article_changes_authorized', 'automatic_retry_authorized')), 'APPROVAL_SCOPE_CHANGED')
    pointer = read(REPO/'config/current_gaussian_screen_proposal.json')
    need(approval['proposal'] == pointer['proposal'], 'WRONG_SCREEN_PROPOSAL')
    p = read(checked(approval['proposal'])['path'])
    expected = proposal_module.build(REPO)
    # The proposal was prepared in a preserved worktree. Permit relocation of
    # its two producer files only when both frozen and current bytes match.
    for old, current in zip(p['code'], expected['code']):
        checked(old)
        need(Path(old['path']).name == Path(current['path']).name and
             old['bytes'] == current['bytes'] and old['sha256'] == current['sha256'],
             'SCREEN_PROPOSAL_CODE_CHANGED')
    need(len(p['code']) == len(expected['code']), 'SCREEN_PROPOSAL_CODE_CHANGED')
    expected['code'] = p['code']
    need(p == expected, 'SCREEN_PROPOSAL_OR_DEPENDENCY_CHANGED')
    need(p['proposed_resources']['local_workers'] == 4 and
         p['proposed_resources']['address_space_GiB_per_worker'] == 8 and
         p['proposed_resources']['wall_seconds_per_job'] == 28800 and
         p['proposed_resources']['retained_MiB_per_job'] == 64 and
         p['proposed_resources']['retained_MiB_batch'] == 1280 and
         p['proposed_resources']['free_space_reserve_GiB'] == 20, 'RESOURCE_SCOPE_CHANGED')
    return approval, p


def input_refs(template, origin):
    adopted = read(template['source_release']['path'])
    base = read(adopted['bindings']['base_numerical_release']['path'])
    row = base['origins'][origin]
    refs = list(adopted['bindings'].values()) + [template['source_release'],
        template['adopted_input_pointer'], base['gauge'], base['weather'],
        row['weather_forecast_reference']['base_catalog']]
    for name in ('history', 'forecast'):
        refs.append(row['hydrological_sources']['nwm'][name])
    paired = read(adopted['bindings']['glofas_selected_arrays']['path'])
    refs.extend(x['output'] for x in paired['forecasts'] if x['origin'] == origin)
    ghash = row['hydrological_sources']['glofas']['history']['sha256']
    history = [x['output'] for x in paired['history'] if x['source']['sha256'] == ghash]
    need(len(history) == 1, 'MISSING_OR_AMBIGUOUS_SELECTED_GLOFAS_HISTORY')
    refs.extend(history)
    return list({x['path']: x for x in refs}.values())


def code_refs():
    files = set((REPO/'R/calibration').glob('*.R'))
    files.update((REPO/'R/unified/families/ndlm_main').glob('*.[Rc]*'))
    files.update((REPO/'R/unified/families/ndlm_univar').glob('*.R'))
    files.update(REPO/x for x in ('R/unified/covariate_state_spec.R',
        'R/environmetrics/utils_data.R', 'R/environmetrics/02_helpers_core.R',
        'scripts/gaussian_screen.py', 'scripts/run_gaussian_screen_case.R',
        'scripts/first_gaussian_job.py', 'scripts/prepare_gaussian_screen.py',
        'scripts/prepare_calibration_protocol_proposal.py', 'scripts/adopt_study_input_scope.py',
        'scripts/prepare_calibration_decision_packet.py', 'scripts/qualify_precalibration.py'))
    return [ref(p) for p in sorted(files) if p.is_file()]


def resource_problem(runtime):
    if shutil.disk_usage(runtime).free < 20*1024**3:
        return 'DISK_RESERVE'
    cap = read(runtime/'manifest.json').get('retained_MiB_batch',1280)
    if single.retained_bytes(runtime) > cap*1024**2:
        return 'BATCH_RETENTION_LIMIT'
    return None


def launch(approval_path, runtime):
    _, proposal = validate(approval_path)
    need(not runtime.exists(), 'PRESERVE_EXISTING_BATCH_RUNTIME')
    # Bind duplicate prevention to the proposal too: a second approval file
    # cannot create another copy of these scientific cases.
    claim = runtime.parent / ('gaussian_screen_claim_' + proposal_module.read(
        approval_path)['proposal']['sha256'][:20])
    need(not claim.exists(), 'BATCH_ALREADY_CLAIMED')
    need(len(os.sched_getaffinity(0)) >= 4, 'FOUR_CPU_SLOTS_UNAVAILABLE')
    mem = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
    need(int(mem['MemAvailable'].split()[0])*1024 >= 32*1024**3, 'MEMORY_RESERVE_UNAVAILABLE')
    need(shutil.disk_usage(runtime.parent).free >= 20*1024**3, 'DISK_RESERVE_UNAVAILABLE')
    template = read(checked(proposal['inherited_template'])['path'])
    inherited_inputs = {o: input_refs(template, o) for o in proposal['screening_origins']}
    for item in {r['path']: r for refs in inherited_inputs.values() for r in refs}.values():
        checked(item)
    code = code_refs()
    # Only preflight failures before this atomic claim can be repaired without
    # a new owner decision. A claimed batch has no automatic restart/retry.
    claim.mkdir()
    runtime.mkdir()
    write(claim/'claim.json', dict(runtime=str(runtime), approval=ref(approval_path),
        started_utc=timestamp()), exclusive=True)
    cases = []
    for row in proposal['jobs']:
        if row['action'] == 'reuse_completed':
            continue
        path = runtime/'cases'/row['case_id'];path.mkdir(parents=True)
        case = proposal_module.materialize(template, row)
        write(path/'proposal.json', case, exclusive=True)
        cases.append(dict(case_id=row['case_id'], origin=row['origin'], lambda_=row['lambda'],
            runtime=str(path), proposal=ref(path/'proposal.json'),
            input_refs=inherited_inputs[row['origin']], fit_claim=str(path/'fit_claim')))
    for case in cases:
        case['lambda'] = case.pop('lambda_')
    manifest = dict(kind='approved_gaussian_screen_manifest_v1', created_utc=timestamp(),
        repo=str(REPO), git_revision=subprocess.check_output(['git','rev-parse','HEAD'],
            cwd=REPO, text=True).strip(), approval=ref(approval_path),
        screen_proposal=read(approval_path)['proposal'], code=code, cases=cases,
        reuse=proposal['reuse'], maximum_new_fits=17, maximum_workers=4,
        scoring_authorized=False, article_changes_authorized=False)
    write(runtime/'manifest.json', manifest, exclusive=True)
    for case in cases:
        write(Path(case['runtime'])/'manifest.json', dict(
            kind='approved_gaussian_screen_case_manifest_v1',
            case_id=case['case_id'], batch_manifest=ref(runtime/'manifest.json'),
            approval=manifest['approval'], proposal=case['proposal'],
            code=code, input_refs=case['input_refs'], fit_claim=case['fit_claim'],
            git_revision=manifest['git_revision']), exclusive=True)
    with (runtime/'controller.log').open('x') as log:
        child = subprocess.Popen([sys.executable, '-B', str(Path(__file__).resolve()),
            'control', '--runtime', str(runtime)], cwd=REPO, stdout=log,
            stderr=subprocess.STDOUT, start_new_session=True)
    write(runtime/'launch.json', dict(controller_pid=child.pid, started_utc=timestamp()), exclusive=True)
    return dict(runtime=str(runtime), controller_pid=child.pid, new_fits_authorized=17, reused=1)


def interrupt(signum, frame):
    raise InterruptedError(f'SIGNAL_{signum}')


def case_control(runtime, validator=None):
    manifest = read(runtime/'manifest.json')
    batch = read(checked(manifest['batch_manifest'])['path'])
    (validator or validate)(checked(batch['approval'])['path'])
    case = read(checked(manifest['proposal'])['path'])
    for item in manifest['code'] + manifest['input_refs']:
        checked(item)
    need(not Path(manifest['fit_claim']).exists(), 'CASE_ALREADY_FITTED')
    signal.signal(signal.SIGTERM, interrupt)
    start = time.monotonic();reason = None;child = None
    (runtime/'scratch').mkdir()
    try:
        with (runtime/'worker.log').open('x') as log:
            child = subprocess.Popen(['Rscript', '--vanilla', str(REPO/batch.get('case_worker','scripts/run_gaussian_screen_case.R')),
                str(REPO), str(runtime)], cwd=REPO, env=single.clean_environment(case, runtime),
                stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
                preexec_fn=lambda: single.worker_limits(case))
            while child.poll() is None:
                if time.monotonic()-start >= 28800:reason = 'WALL_LIMIT'
                elif single.retained_bytes(runtime)>64*1024**2:reason = 'RETENTION_LIMIT'
                elif shutil.disk_usage(runtime).free<20*1024**3:reason = 'DISK_RESERVE'
                write(runtime/'controller_status.json', dict(phase='RUNNING',
                    worker_pid=child.pid, updated_utc=timestamp(),
                    elapsed_seconds=time.monotonic()-start, progress=single.latest_progress(runtime)))
                if reason:break
                time.sleep(5)
    except Exception as exc:
        reason = str(exc)
    finally:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        if child is not None:single.stop_group(child)
        shutil.rmtree(runtime/'scratch')
    worker = read(runtime/'worker_status.json') if (runtime/'worker_status.json').exists() else {}
    phase = worker.get('phase','FAILED') if child is not None and child.returncode==0 and not reason else 'STOPPED_' + (reason or 'WORKER_ERROR')
    if single.retained_bytes(runtime)>64*1024**2:phase = 'STOPPED_RETENTION_LIMIT'
    receipt = dict(kind='gaussian_screen_case_execution_v1', phase=phase,
        updated_utc=timestamp(), exit_code=child.returncode if child else None,
        stop_reason=reason, elapsed_seconds=time.monotonic()-start,
        maximum_RSS_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        retained_bytes=single.retained_bytes(runtime), worker_status=worker,
        model_fits_started=int(Path(manifest['fit_claim']).exists()),
        proposal=manifest['proposal'], manifest=ref(runtime/'manifest.json'),
        scoring_performed=False, article_changed=False)
    write(runtime/'controller_status.json', receipt)
    write(runtime/'execution_receipt.json', receipt, exclusive=True)


def snapshot(runtime, manifest, active, pending, returned, hold):
    cases = []
    for case in manifest['cases']:
        path = Path(case['runtime']);phase = 'NOT_STARTED' if not hold else 'NOT_STARTED_HOLD'
        if case['case_id'] in active:phase = 'RUNNING'
        if case['case_id'] in returned:phase = returned[case['case_id']]['phase']
        cases.append(dict(case_id=case['case_id'], origin=case['origin'], lambda_=case['lambda'],
            phase=phase, progress=single.latest_progress(path)))
    qualified = sum(x['phase']==SUCCESS for x in returned.values())
    return dict(phase='RUNNING' if active or (pending and not hold) else
            ('HOLD_REQUIRES_REVIEW' if hold else 'COMPLETE_QUALIFIED_UNSCORED'),
        updated_utc=timestamp(), reused_qualified=manifest.get('reused_count',1), qualified_new=qualified,
        qualified_total=manifest.get('reused_count',1)+qualified, returned_new=len(returned), active_jobs=len(active),
        queued_new=len(pending) if not hold else 0, not_started=len(pending),
        held_or_failed=sum(x['phase']!=SUCCESS for x in returned.values()),
        remaining_to_qualify=len(manifest['cases'])-qualified, hold_reason=hold, cases=cases,
        retained_bytes=single.retained_bytes(runtime),
        calibration_selection_performed=False, assessment_scoring_performed=False, article_changed=False)


def control(runtime, validator=None):
    manifest = read(runtime/'manifest.json')
    (validator or validate)(checked(manifest['approval'])['path'])
    for item in manifest['code']:checked(item)
    pending = list(manifest['cases']);active = {};returned = {};hold = None;resource_stop_sent = False
    signal.signal(signal.SIGTERM, interrupt)
    with (runtime/'dispatch.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            while active or (pending and not hold):
                for key,(child,log,path) in list(active.items()):
                    if child.poll() is None:continue
                    log.close();receipt = path/'execution_receipt.json'
                    result = read(receipt) if receipt.exists() else dict(phase='FAILED_CASE_CONTROLLER')
                    returned[key] = result;del active[key]
                    if result['phase']!=SUCCESS or child.returncode!=0:hold = hold or key
                problem = resource_problem(runtime)
                if problem:
                    hold = problem
                    if not resource_stop_sent:
                        for child,_,_ in active.values():child.terminate()
                        resource_stop_sent = True
                if not hold:
                    while pending and len(active)<4:
                        case = pending.pop(0);path = Path(case['runtime'])
                        log = (path/'controller.log').open('x')
                        child = subprocess.Popen([sys.executable,'-B',str(REPO/manifest.get('controller_script','scripts/gaussian_screen.py')),
                            'case-control','--runtime',str(path)],cwd=REPO,stdout=log,
                            stderr=subprocess.STDOUT,start_new_session=True)
                        active[case['case_id']] = (child,log,path)
                status = snapshot(runtime,manifest,active,pending,returned,hold)
                write(runtime/'status.json',status)
                if active:time.sleep(5)
        except Exception as exc:
            hold = 'CONTROLLER_ERROR: ' + str(exc)
        finally:
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            for key,(child,log,path) in active.items():
                if child.poll() is None:child.terminate()
                try:child.wait(timeout=20)
                except subprocess.TimeoutExpired:child.kill();child.wait()
                log.close()
                receipt = path/'execution_receipt.json'
                returned[key] = read(receipt) if receipt.exists() else dict(phase='FAILED_CASE_CONTROLLER')
            active.clear()
        final = snapshot(runtime,manifest,active,pending,returned,hold)
        write(runtime/'status.json',final)
        write(runtime/'execution_receipt.json',dict(kind='gaussian_screen_execution_v1',
            manifest=ref(runtime/'manifest.json'),**final),
            exclusive=True)


def status(runtime):
    result = read(runtime/'status.json') if (runtime/'status.json').exists() else dict(phase='STARTING')
    launch = read(runtime/'launch.json');pid = launch['controller_pid']
    try:alive = str(runtime).encode() in (Path('/proc')/str(pid)/'cmdline').read_bytes()
    except FileNotFoundError:alive = False
    result['controller_alive'] = alive
    if result['phase'] in ('STARTING','RUNNING') and not alive:
        result['phase'] = 'STALE_CONTROLLER_REQUIRES_REVIEW'
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['launch','control','case-control','status'])
    parser.add_argument('--runtime',type=Path,required=True)
    parser.add_argument('--approval',type=Path)
    args=parser.parse_args();runtime=args.runtime.resolve()
    if args.action=='launch':
        need(args.approval is not None,'EXPLICIT_BATCH_APPROVAL_REQUIRED')
        print(launch(args.approval.resolve(),runtime))
    elif args.action=='status':
        import json
        print(json.dumps(status(runtime),indent=2))
    else:
        try:
            (control if args.action=='control' else case_control)(runtime)
        except Exception as exc:
            write(runtime/('status.json' if args.action=='control' else 'controller_status.json'),
                dict(phase='FAILED_CONTROLLER',error=str(exc),updated_utc=timestamp()))
            raise


if __name__=='__main__':main()
