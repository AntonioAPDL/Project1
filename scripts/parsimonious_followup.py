#!/usr/bin/env python3
"""Approved finite PI/.99 continuation using existing fitting/scoring machinery."""
import argparse
import copy
import datetime as dt
import fcntl
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import overnight_calibration as previous
from qualify_precalibration import checked, need, read, ref, write, timestamp

REPO = Path(__file__).resolve().parents[1]
PREPARATION = previous.ROOT/'parsimonious_followup_20261219_r01/proposal.json'
CANDIDATES = ['N-M-T1-P0-L97','N-M-T1-PAI-L99','N-M-T1-PI-L99']
DENIED = tuple(previous.DENIED) + ('higher_lambda_authorized',)
RESOURCES = dict(previous.RESOURCES, retained_MiB_batch=1024)
PREDECESSOR = previous.ROOT/'parsimonious_execution_20261219_r01/completion'


def recovery_inventory():
    """Bind four exact export failures and eleven never-started cases; read only."""
    manifest=read(PREDECESSOR/'manifest.json');terminal=read(PREDECESSOR/'execution_receipt.json')
    need(terminal['phase']=='HOLD_REQUIRES_REVIEW' and terminal['held_or_failed']==4 and
         terminal['not_started']==11,'PI_PREDECESSOR_SCOPE_CHANGED')
    expected={r['case_id'] for r in read(PREPARATION)['jobs'] if r['action']=='proposed_new_fit'}
    need(len(manifest['cases'])==15 and {c['case_id'] for c in manifest['cases']}==expected,
         'PI_RECOVERY_GRID_CHANGED')
    cases=[];restarts=[]
    for row in manifest['cases']:
        path=Path(row['runtime']);item=dict(case_id=row['case_id'],manifest=ref(path/'manifest.json'))
        if (path/'execution_receipt.json').exists():
            r=read(path/'execution_receipt.json');w=read(path/'worker_status.json')
            need(r['phase']=='STOPPED_WORKER_ERROR' and r['model_fits_started']==1 and
                 w.get('error')=='Invalid metadata source_revision' and
                 read(path/'manifest.json').get('git_revision') is None and
                 not (path/'results/review.json').exists() and
                 not (path/'results/compact/forecast.rds').exists(),'PI_UNREVIEWED_RESTART')
            restarts.append(row['case_id']);item.update(action='reviewed_restart_once',
                execution_receipt=ref(path/'execution_receipt.json'),worker_status=ref(path/'worker_status.json'),
                evidence=[ref(path/'results'/f) for f in ('endpoint.rds','forecast_replay.rds','numerical_trace.rds')])
        else:
            need(not Path(row['fit_claim']).exists(),'PI_UNEXPECTED_PREVIOUS_FIT')
            item['action']='first_attempt'
        cases.append(item)
    need(len(restarts)==4,'PI_RESTART_COUNT_CHANGED')
    return dict(source_manifest=ref(PREDECESSOR/'manifest.json'),
        terminal_receipt=ref(PREDECESSOR/'execution_receipt.json'),
        reviewed_restart_ids=sorted(restarts),cases=cases)


def validate_approval(path):
    a = read(path)
    recovery=a.get('kind') == 'owner_parsimonious_recovery_approval_v1'
    need((recovery or a.get('kind') == 'owner_parsimonious_followup_approval_v1') and
         a.get('bounded_completion_fitting_authorized') is True and
         a.get('saved_calibration_scoring_authorized') is True and
         a.get('maximum_new_fits') == 15 and a.get('maximum_saved_forecasts') == 63 and
         all(a.get(k) is False for k in DENIED), 'EXACT_PI_APPROVAL_REQUIRED')
    policy = read(checked(a['policy'])['path'])
    prepared = read(checked(policy['preparation'])['path'])
    expected_kind='parsimonious_recovery_policy_v1' if recovery else 'parsimonious_followup_policy_v1'
    need(policy['kind'] == expected_kind and
         policy['preparation'] == ref(PREPARATION) and policy['resources'] == RESOURCES and
         policy['candidates'] == CANDIDATES and policy['maximum_new_fits'] == 15 and
         policy['expected_cases'] == 63 and prepared['new_count'] == 15 and
         prepared['reused_count'] == 6, 'PI_POLICY_CHANGED')
    if recovery:
        need(policy['recovery']==recovery_inventory() and
             a.get('reviewed_restart_ids')==policy['recovery']['reviewed_restart_ids'] and
             a.get('reviewed_restarts_authorized') is True and
             a.get('maximum_reviewed_restarts')==4 and a.get('maximum_unstarted_fits')==11,
             'EXACT_REVIEWED_PI_RECOVERY_REQUIRED')
        old_writer=next(x for x in read(PREDECESSOR/'manifest.json')['code'] if x['path'].endswith('/R/calibration/first_gaussian_job.R'))
        checked(old_writer)
        need(policy['output_writer_patch']==dict(before=old_writer,after=ref(REPO/'R/calibration/first_gaussian_job.R')),
             'PI_OUTPUT_PATCH_CHANGED')
    checked(prepared['source_batch']); checked(prepared['source_release'])
    release = read(prepared['source_release']['path'])
    eligible = sorted(x['origin'] for x in release['origins']
                      if x['primary_input_eligible'] and x['planned_role']=='calibration')
    need(len(eligible)==21 and sorted(x['origin'] for x in prepared['jobs'])==eligible,
         'PI_CALIBRATION_ROLES_CHANGED')
    for item in policy['code']: checked(item)
    old_approval=read(Path(policy['parent_runtime'])/'batch_approval.json')
    source=read(read(old_approval['policy']['path'])['source_proposal']['path'])
    for item in source['code']:
        checked(item)
        if '/R/' in item['path']:
            relative='R/'+item['path'].split('/R/',1)[1]
            actual=ref(REPO/relative)
            need(actual['sha256']==item['sha256'],'PI_NUMERICAL_INHERITANCE_CHANGED')
    return a,policy,prepared


def parent_results(policy):
    resolution=Path(policy['parent_resolution_runtime'])
    return resolution if (resolution/'comparison_receipt.json').exists() else Path(policy['parent_runtime'])/'completion'


def parent_ready(policy):
    root = Path(policy['parent_runtime']); batch = parent_results(policy)
    need(ref(root/'batch_proposal.json') == read(PREPARATION)['source_batch'], 'WRONG_PARENT')
    receipt = batch/'comparison_receipt.json'
    if receipt.exists():
        r=read(receipt); need(r['phase']=='COMPLETE_SCORED_CALIBRATION_REVIEW','PARENT_COMPARISON_HOLD')
        need(read(root/'completion/execution_receipt.json')['phase']==previous.runner.SUCCESS,'PARENT_FIT_HOLD')
        report=read(checked(r['report'])['path']); checked(r['review'])
        if 'scope' in r:
            scope=read(checked(r['scope'])['path'])
            for key in ('original_hold','original_closeout_log','original_fit_receipt','original_batch_manifest'):
                checked(scope[key])
            need(scope['new_fits_authorized'] is False and
                 scope['forecast_regeneration_authorized'] is False,'PARENT_RESOLUTION_SCOPE_CHANGED')
        need(report['cases_scored']==42 and report['forecast_files_unchanged'] and
             not report['future_assessment_outcomes_used'] and
             not report['nomination_is_final_study_selection'], 'PARENT_REVIEW_SCOPE')
        need(report['origins']==sorted(x['origin'] for x in read(PREPARATION)['jobs']),
             'PARENT_ORIGINS_CHANGED')
        summary=previous.read_csv(batch/'comparison/scoring/results/candidate_summary.csv')
        need(sorted(x['candidate'] for x in summary)==sorted(CANDIDATES[:2]),'PARENT_CANDIDATES_CHANGED')
        for f in report['files']: checked(f)
        return True
    for path in (root/'status.json',batch/'comparison_status.json'):
        if path.exists(): need('HOLD' not in read(path).get('phase',''),'PARENT_HOLD')
    terminal=batch/'execution_receipt.json'
    if terminal.exists():
        need(read(terminal)['phase']==previous.runner.SUCCESS,'PARENT_FIT_HOLD')
        # Controller remains alive while readback and scoring are under way.
        need(previous.runner.status(batch)['controller_alive'],'PARENT_CLOSEOUT_CONTROLLER_DEAD')
    else:
        status=previous.runner.status(batch)
        need(status['controller_alive'] and not status.get('hold_reason') and
             status.get('held_or_failed',0)==0,'PARENT_CONTROLLER_NOT_HEALTHY')
    return False


def resolve_parent_readback(policy):
    """Only the identified saved-run-ID closeout defect; never retry a fit."""
    parent=Path(policy['parent_runtime'])/'completion'
    if (parent/'comparison_receipt.json').exists():return
    hold=parent/'comparison_status.json'
    if not hold.exists():return
    held=read(hold)
    if 'HOLD' not in held.get('phase',''):return
    need(held.get('error')=='COMPLETION_CLOSEOUT_HOLD','UNRELATED_PARENT_HOLD')
    log=parent/'comparison/closeout.log'
    need(log.exists() and 'Error: Unexpected compact run_id' in log.read_text(),
         'UNRECOGNIZED_PARENT_READBACK_ERROR')
    need(read(parent/'execution_receipt.json')['phase']==previous.runner.SUCCESS,
         'PARENT_NUMERICAL_HOLD_NOT_REPAIRABLE')
    need(not previous.runner.status(parent)['controller_alive'],'PARENT_CLOSEOUT_STILL_RUNNING')
    output=Path(policy['parent_resolution_runtime'])
    if (output/'comparison_receipt.json').exists():return
    need(not output.exists(),'PRESERVE_PARENT_RESOLUTION_ATTEMPT')
    manifest=read(parent/'manifest.json')
    _,p=previous.validate(checked(manifest['approval'])['path'])
    need(p['new_count']==30 and p['total_count']==42 and p['nominees']==CANDIDATES[:2],
         'PARENT_REPAIR_SCOPE_CHANGED')
    output.mkdir()
    write(output/'scope.json',dict(kind='saved_run_identity_resolution_v1',
        original_hold=ref(hold),original_closeout_log=ref(log),
        original_fit_receipt=ref(parent/'execution_receipt.json'),
        original_batch_manifest=ref(parent/'manifest.json'),new_fits_authorized=False,
        forecast_regeneration_authorized=False,reason='Preserve original saved run IDs'),exclusive=True)
    out=output/'comparison';out.mkdir()
    code=manifest['code']+policy['code']
    cp=dict(batch_manifest=ref(parent/'manifest.json'),proposal=manifest['screen_proposal'],
        output=str(out/'closeout'),code=code)
    write(out/'closeout_plan.json',cp,exclusive=True)
    env=os.environ.copy();env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    with (out/'closeout.log').open('x') as stream:
        result=subprocess.run(['Rscript','--vanilla',str(REPO/'scripts/close_calibration_completion.R'),
          str(REPO),str(out/'closeout_plan.json')],cwd=REPO,env=env,stdout=stream,
          stderr=subprocess.STDOUT,timeout=600,preexec_fn=previous.scoring.limits)
    need(result.returncode==0,'PARENT_RESOLUTION_CLOSEOUT_HOLD')
    old=read(checked(p['source_scoring_plan'])['path'])
    sp=dict(old,kind='bounded_gaussian_completion_scoring_plan_v1',created_utc=timestamp(),repo=str(REPO),
        approval=manifest['approval'],closeout_report=ref(out/'closeout/report.json'),
        closeout_receipt=ref(out/'closeout/report.json'),registry=ref(out/'closeout/forecast_registry.rds'),
        cases=ref(out/'closeout/case_registry.csv'),expected_cases=42,origins=p['origins'],
        protocol=p['protocol'],code=code,maximum_seconds=1800,maximum_retained_MiB=64)
    d=out/'scoring';d.mkdir();write(d/'plan.json',sp,exclusive=True)
    previous.scoring.run(d,ref(d/'plan.json')['sha256']);previous.analyze(d,out/'review')
    write(output/'comparison_receipt.json',dict(phase='COMPLETE_SCORED_CALIBRATION_REVIEW',
        report=ref(d/'results/report.json'),review=ref(out/'review/review.md'),
        scope=ref(output/'scope.json'),new_fits_started=0,forecast_regenerations=0,
        assessment_scoring_performed=False),exclusive=True)


def build(policy_ref):
    policy=read(checked(policy_ref)['path']); need(parent_ready(policy),'PARENT_PENDING')
    prep=read(checked(policy['preparation'])['path'])
    parent=parent_results(policy)
    original=read(checked(prep['source_batch'])['path'])
    old=Path(original['source_registry']['path']).parent
    registries=[(parent/'comparison/closeout', CANDIDATES[:2]), (old,[CANDIDATES[2]])]
    jobs=[]
    for directory, candidates in registries:
        registry=ref(directory/'forecast_registry.rds')
        for saved in previous.read_csv(directory/'case_registry.csv'):
            if saved['candidate'] not in candidates: continue
            origin=saved['origin'];case_id=f"{saved['candidate']}-{origin}"
            location=Path(saved['record_dir']); case=location.parent.parent
            review=read(case/'results/review.json')
            need(review['numerically_qualified'] and all(review['checks'].values()) and
                 review['forecast_replay_exact'] and review['forecast_finite'] and
                 not review['warnings'],'PI_REUSE_NUMERICAL_HOLD')
            forecast=ref(location/'forecast.rds')
            need(forecast==checked(review['forecast_ref']),'PI_REUSE_FORECAST_CHANGED')
            jobs.append(dict(case_id=case_id,candidate=saved['candidate'],origin=origin,
                action='reuse_completed',saved=saved,forecast=forecast,review=ref(case/'results/review.json'),
                receipt=ref(case/'execution_receipt.json'),preflight=ref(case/'preflight.json'),registry=registry))
    for row in prep['jobs']:
        if row['action']=='proposed_new_fit':
            checked(row['proposal']);jobs.append(copy.deepcopy(row))
    origins=sorted(x['origin'] for x in prep['jobs'])
    need(len(jobs)==63 and sum(x['action']=='reuse_completed' for x in jobs)==48 and
         {x['case_id'] for x in jobs}=={f'{c}-{o}' for c in CANDIDATES for o in origins}, 'PI_CASE_GRID_CHANGED')
    protocol=copy.deepcopy(read(checked(prep['original_protocol'])['path'])['protocol'])
    protocol['tie_preference']=[x for x in protocol['tie_preference'] if x in CANDIDATES]
    protocol['maximum_nominees']=2
    return dict(kind='parsimonious_followup_execution_proposal_v1',policy=policy_ref,
        preparation=policy['preparation'],parent_comparison_receipt=ref(parent/'comparison_receipt.json'),
        source_scoring_plan=ref(parent/'comparison/scoring/plan.json'),source_release=prep['source_release'],
        inherited_template=prep['inherited_template'],carry_in=prep['carry_in'],
        origins=origins,jobs=jobs,total_count=63,reused_count=48,new_count=15,
        resources=policy['resources'],protocol=protocol)


def validate(approval):
    a,policy,prepared=validate_approval(approval)
    proposal=read(checked(a['batch_proposal'])['path'])
    need(proposal==build(a['policy']),'PI_EXECUTION_PROPOSAL_CHANGED')
    template=read(checked(prepared['inherited_template'])['path'])
    for row in prepared['jobs']:
        if row['action']=='proposed_new_fit':
            need(read(checked(row['proposal'])['path'])==previous.materialize(template,row,prepared['carry_in']),
                 'PI_CASE_SETTINGS_CHANGED')
    return a,proposal


def code_refs():
    paths={x['path'] for x in previous.screen.code_refs()}
    paths.update(str(REPO/p) for p in ('scripts/parsimonious_followup.py','scripts/overnight_calibration.py',
        'scripts/run_parsimonious_case.R','scripts/close_parsimonious_followup.R','scripts/close_calibration_completion.R'))
    return [ref(p) for p in sorted(paths)]


def prepare_policy(output):
    need(not output.exists(),'PRESERVE_PI_POLICY');output.mkdir()
    prepared=read(PREPARATION)
    parent=Path(prepared['source_batch']['path']).parent
    policy=dict(kind='parsimonious_followup_policy_v1',preparation=ref(PREPARATION),
        parent_runtime=str(parent),parent_resolution_runtime=str(output/'parent_readback_resolution'),candidates=CANDIDATES,maximum_new_fits=15,expected_cases=63,
        resources=RESOURCES,code=code_refs(),
        wait_deadline_utc=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=24)).isoformat())
    write(output/'policy.json',policy,exclusive=True)
    write(output/'approval_template.json',dict(kind='owner_parsimonious_followup_approval_v1',
        policy=ref(output/'policy.json'),bounded_completion_fitting_authorized=False,
        saved_calibration_scoring_authorized=False,maximum_new_fits=15,maximum_saved_forecasts=63,
        **{k:False for k in DENIED}),exclusive=True)
    return ref(output/'policy.json')


def prepare_recovery(output):
    inventory=recovery_inventory()
    prepare_policy(output)
    policy=read(output/'policy.json');policy['kind']='parsimonious_recovery_policy_v1'
    policy['recovery']=inventory
    old=read(read(PREDECESSOR/'manifest.json')['approval']['path'])
    old_policy=read(old['policy']['path'])
    policy['parent_resolution_runtime']=old_policy['parent_resolution_runtime']
    before=next(x for x in read(PREDECESSOR/'manifest.json')['code'] if x['path'].endswith('/R/calibration/first_gaussian_job.R'))
    policy['output_writer_patch']=dict(before=before,after=ref(REPO/'R/calibration/first_gaussian_job.R'))
    write(output/'policy.json',policy)
    approval=read(output/'approval_template.json')
    approval.update(kind='owner_parsimonious_recovery_approval_v1',policy=ref(output/'policy.json'),
        reviewed_restarts_authorized=False,maximum_reviewed_restarts=4,maximum_unstarted_fits=11,
        reviewed_restart_ids=inventory['reviewed_restart_ids'])
    write(output/'approval_template.json',approval)
    return ref(output/'policy.json')


def launch(approval,runtime):
    a,p=validate(approval);need(not runtime.exists(),'PRESERVE_PI_BATCH')
    policy=read(a['policy']['path'])
    identity=('pi_recovery_fit_claim_'+policy['recovery']['source_manifest']['sha256'][:20]) if 'recovery' in policy else ('pi_fit_claim_'+p['preparation']['sha256'][:20])
    claim=runtime.parent/identity;need(not claim.exists(),'PI_BATCH_ALREADY_CLAIMED')
    need(len(os.sched_getaffinity(0))>=4,'CPU_SLOTS')
    mem=dict(x.split(':',1) for x in Path('/proc/meminfo').read_text().splitlines())
    need(int(mem['MemAvailable'].split()[0])*1024>=32*1024**3,'MEMORY_RESERVE')
    need(shutil.disk_usage(runtime.parent).free>=20*1024**3,'DISK_RESERVE')
    template=read(p['inherited_template']['path']);carry=read(p['carry_in']['path'])
    extra=[p['carry_in'],carry['daily'],carry['native'],carry['plan']]
    inputs={row['origin']:previous.runner.input_refs(template,row['origin'])+extra
            for row in p['jobs'] if row['action']=='proposed_new_fit'}
    for item in {x['path']:x for rows in inputs.values() for x in rows}.values(): checked(item)
    code=read(a['policy']['path'])['code']
    claim.mkdir();write(claim/'claim.json',dict(approval=ref(approval),runtime=str(runtime)),exclusive=True)
    runtime.mkdir();cases=[]
    for row in p['jobs']:
        if row['action']!='proposed_new_fit':continue
        path=runtime/'cases'/row['case_id'];path.mkdir(parents=True)
        cases.append(dict(case_id=row['case_id'],origin=row['origin'],**{'lambda':.99},runtime=str(path),
            proposal=row['proposal'],input_refs=inputs[row['origin']],fit_claim=str(path/'fit_claim')))
    manifest=dict(kind='approved_parsimonious_batch_v1',created_utc=timestamp(),repo=str(REPO),
        git_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
        approval=ref(approval),screen_proposal=a['batch_proposal'],code=code,cases=cases,reused_count=48,
        maximum_new_fits=15,maximum_workers=4,retained_MiB_batch=1024,
        controller_script='scripts/parsimonious_followup.py',case_worker='scripts/run_parsimonious_case.R',
        scoring_authorized=True,article_changes_authorized=False)
    write(runtime/'manifest.json',manifest,exclusive=True)
    for row in cases:
        write(Path(row['runtime'])/'manifest.json',dict(kind='approved_parsimonious_case_v1',case_id=row['case_id'],
            batch_manifest=ref(runtime/'manifest.json'),approval=manifest['approval'],proposal=row['proposal'],
            code=code,input_refs=row['input_refs'],fit_claim=row['fit_claim'],
            git_revision=manifest['git_revision']),exclusive=True)
    with (runtime/'controller.log').open('x') as log:
        child=subprocess.Popen([sys.executable,'-B',str(Path(__file__)),'control','--runtime',str(runtime)],
            cwd=REPO,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    write(runtime/'launch.json',dict(controller_pid=child.pid,started_utc=timestamp()),exclusive=True)
    return dict(controller_pid=child.pid,new_fits=15,reused=48)


def finish(runtime):
    m=read(runtime/'manifest.json');_,p=validate(checked(m['approval'])['path'])
    need(read(runtime/'execution_receipt.json')['phase']==previous.runner.SUCCESS,'PI_FIT_HOLD')
    out=runtime/'comparison';need(not out.exists(),'PRESERVE_PI_COMPARISON');out.mkdir()
    cp=dict(batch_manifest=ref(runtime/'manifest.json'),proposal=m['screen_proposal'],output=str(out/'closeout'),code=m['code'])
    write(out/'closeout_plan.json',cp,exclusive=True)
    env=os.environ.copy();env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    with (out/'closeout.log').open('x') as log:
        result=subprocess.run(['Rscript','--vanilla',str(REPO/'scripts/close_parsimonious_followup.R'),str(REPO),str(out/'closeout_plan.json')],
            cwd=REPO,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600,preexec_fn=previous.scoring.limits)
    need(result.returncode==0,'PI_CLOSEOUT_HOLD')
    old=read(checked(p['source_scoring_plan'])['path'])
    sp=dict(old,kind='bounded_parsimonious_scoring_plan_v1',created_utc=timestamp(),repo=str(REPO),
        approval=m['approval'],execution_proposal=m['screen_proposal'],
        closeout_report=ref(out/'closeout/report.json'),closeout_receipt=ref(out/'closeout/report.json'),
        registry=ref(out/'closeout/forecast_registry.rds'),cases=ref(out/'closeout/case_registry.csv'),
        expected_cases=63,origins=p['origins'],protocol=p['protocol'],code=m['code'],
        maximum_seconds=1800,maximum_retained_MiB=64)
    d=out/'scoring';d.mkdir();write(d/'plan.json',sp,exclusive=True)
    previous.scoring.run(d,ref(d/'plan.json')['sha256']);previous.analyze(d,out/'review')
    scores=previous.read_csv(d/'results/paired_origin_scores.csv')
    paired=[]
    for origin in p['origins']:
        rows={x['candidate']:x for x in scores if x['origin']==origin}
        pai=float(rows[CANDIDATES[1]]['objective']);pi=float(rows[CANDIDATES[2]]['objective'])
        paired.append(dict(origin=origin,PI_WIS=pi,PAI_WIS=pai,PI_minus_PAI=pi-pai))
    write(out/'PI_PAI_paired.json',dict(interpretation='Adaptive calibration contrast, not an equivalence test',origins=paired),exclusive=True)
    (out/'review/review.md').write_text((out/'review/review.md').read_text()+
      '\nAll 21 calibration origins are complete for three adaptive comparison candidates. '
      'The original PAI nomination remains recorded. No automatic final selection, '
      'higher lambda, feature expansion or full-family batch is authorized. '
      'The next decision must consider the paired PI–PAI contrast and uncertainty calibration.\n')
    result=dict(phase='COMPLETE_SCORED_PI_COMPARISON',updated_utc=timestamp(),report=ref(d/'results/report.json'),
        review=ref(out/'review/review.md'),new_fits_started=15,assessment_scoring_performed=False,article_changed=False)
    write(runtime/'comparison_receipt.json',result,exclusive=True);write(runtime.parent/'status.json',result)
    (runtime.parent/'final_review.md').write_text((out/'review/review.md').read_text())


def coordinate(runtime):
    c=read(runtime/'coordinator.json');_,policy,_=validate_approval(checked(c['approval'])['path'])
    deadline=dt.datetime.fromisoformat(policy['wait_deadline_utc'])
    with (runtime/'coordinate.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        while True:
            resolve_parent_readback(policy)
            if parent_ready(policy):break
            need(dt.datetime.now(dt.timezone.utc)<deadline,'PI_WAIT_DEADLINE')
            write(runtime/'status.json',dict(phase='WAITING_FOR_PARENT_SCORED_REVIEW',updated_utc=timestamp(),new_fits_started=0))
            time.sleep(30)
        p=build(c['policy']);write(runtime/'batch_proposal.json',p,exclusive=True)
        # Existing review outputs are inspected before dispatch; rankings never widen scope.
        receipt=p['parent_comparison_receipt'];parent_review=read(receipt['path'])
        write(runtime/'parent_review_gate.json',dict(parent_receipt=receipt,report=parent_review['report'],
            review=parent_review['review'],candidate_summary=ref(parent_results(policy)/'comparison/scoring/results/candidate_summary.csv'),
            decision='PROCEED_WITH_EXACT_APPROVED_PI_COMPARISON',selection_rule_changed=False,
            reviewed_utc=timestamp()),exclusive=True)
        a=read(c['approval']['path']);a['batch_proposal']=ref(runtime/'batch_proposal.json')
        write(runtime/'batch_approval.json',a,exclusive=True)
        result=launch(runtime/'batch_approval.json',runtime/'completion')
        write(runtime/'status.json',dict(phase='PI_COMPARISON_RUNNING',updated_utc=timestamp(),launch=result))


def schedule(approval,runtime):
    a,policy,prep=validate_approval(approval);need(not runtime.exists(),'PRESERVE_PI_COORDINATOR')
    identity=('pi_recovery_schedule_claim_'+policy['recovery']['source_manifest']['sha256'][:20]) if 'recovery' in policy else ('pi_schedule_claim_'+policy['preparation']['sha256'][:20])
    claim=runtime.parent/identity;need(not claim.exists(),'PI_ALREADY_SCHEDULED')
    claim.mkdir();runtime.mkdir()
    write(claim/'claim.json',dict(runtime=str(runtime),approval=ref(approval)),exclusive=True)
    write(runtime/'coordinator.json',dict(approval=ref(approval),policy=a['policy'],created_utc=timestamp()),exclusive=True)
    with (runtime/'coordinator.log').open('x') as log:
        child=subprocess.Popen([sys.executable,'-B',str(Path(__file__)),'coordinate','--runtime',str(runtime)],
            cwd=REPO,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    write(runtime/'launch.json',dict(pid=child.pid,started_utc=timestamp()),exclusive=True)
    return dict(runtime=str(runtime),coordinator_pid=child.pid,maximum_new_fits=15)


def health(runtime):
    """On-demand compact snapshot; never resume, fit or retry."""
    result=dict(checked_utc=timestamp(),runtime=str(runtime),status=read(runtime/'status.json'))
    if (runtime/'completion/launch.json').exists():
        state=previous.runner.status(runtime/'completion')
        result['fitting']={k:v for k,v in state.items() if k!='cases'}
        result['active_progress']=[dict(case_id=x['case_id'],progress=x.get('progress'))
            for x in state['cases'] if x['phase']=='RUNNING']
        if state.get('controller_alive') and state['phase']=='RUNNING':
            elapsed=[]
            manifest=read(runtime/'completion/manifest.json')
            for row in manifest['cases']:
                path=Path(row['runtime'])/'execution_receipt.json'
                if path.exists() and read(path)['phase']==previous.runner.SUCCESS:
                    elapsed.append(read(path)['elapsed_seconds'])
            if elapsed:
                remaining=state['remaining_to_qualify'];cost=sum(elapsed)/len(elapsed)
                result['planning_remaining_hours_upper_waves']=((remaining+3)//4)*cost/3600
                result['eta_interpretation']='Wave estimate before crediting active-job progress; conditional on no holds'
    directory=runtime/'health_checks'/dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    directory.mkdir(parents=True)
    write(directory/'report.json',result,exclusive=True)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare-policy','prepare-recovery','schedule','coordinate','control','case-control','status','health'])
    parser.add_argument('--runtime',type=Path,required=True);parser.add_argument('--approval',type=Path)
    args=parser.parse_args();runtime=args.runtime.resolve()
    try:
        if args.action=='prepare-policy':print(prepare_policy(runtime))
        elif args.action=='prepare-recovery':print(prepare_recovery(runtime))
        elif args.action=='schedule':print(schedule(args.approval.resolve(),runtime))
        elif args.action=='coordinate':coordinate(runtime)
        elif args.action=='case-control':previous.runner.case_control(runtime,validator=validate)
        elif args.action=='health':
            print(__import__('json').dumps(health(runtime),indent=2))
        elif args.action=='status':
            print(read(runtime/'status.json'))
            if (runtime/'completion/launch.json').exists():print(previous.runner.status(runtime/'completion'))
        else:
            previous.runner.control(runtime,validator=validate)
            need(read(runtime/'execution_receipt.json')['phase']==previous.runner.SUCCESS,'PI_FITTING_HOLD')
            finish(runtime)
    except Exception as exc:
        if args.action in ('status','health'):raise
        target=runtime.parent if args.action=='control' else runtime
        write(target/'status.json',dict(phase='PI_HOLD_REQUIRES_REVIEW',updated_utc=timestamp(),error=str(exc)))
        (target/'final_review.md').write_text('PI follow-up requires review: '+str(exc)+'\nNo automatic retry or substitute specification is authorized.\n')
        raise

if __name__=='__main__':main()
