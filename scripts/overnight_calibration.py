#!/usr/bin/env python3
"""Finite, approved continuation from scored covariate screen to 21 origins."""
import argparse
import copy
import csv
import datetime as dt
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import covariate_screen as screen
import gaussian_screen as runner
import score_gaussian_screen as scoring
from qualify_precalibration import checked, need, read, ref, write, timestamp

REPO=Path(__file__).resolve().parents[1]
ROOT=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
SOURCE=ROOT/'covariate_screen_recovery_20261218_r01'
REFERENCE='N-M-T1-P0-L97'
DENIED=screen.DENIED
RESOURCES=dict(screen.RESOURCES,retained_MiB_batch=2048)


def make_policy():
    m=read(SOURCE/'manifest.json');p=read(checked(m['screen_proposal'])['path'])
    release=read(checked(p['source_release'])['path'])
    origins=sorted(x['origin'] for x in release['origins'] if
      x['primary_input_eligible'] and x['planned_role']=='calibration')
    need(len(origins)==21 and len(set(origins)-set(p['screening_origins']))==15,'ORIGIN_SCOPE')
    return dict(kind='conditional_overnight_calibration_policy_v1',source_manifest=ref(SOURCE/'manifest.json'),
      source_proposal=m['screen_proposal'],source_release=p['source_release'],
      carry_in=p['carry_in'],inherited_template=p['inherited_template'],
      screen_origins=p['screening_origins'],origins=origins,reference=REFERENCE,
      nominee_rule='exact_original_scored_provisional_nominees_reference_plus_at_most_one',
      allowed_candidates=[f'N-M-T1-{s}-L{l}' for s in screen.RECIPES for l in (95,97,99)],
      maximum_new_fits=30,maximum_final_cases=42,resources=RESOURCES,
      wait_deadline_utc='2026-12-19T05:00:00+00:00',
      source_protocol=p['scoring_protocol'],changed_scientific_settings=False,
      scope='Gaussian M-T1 calibration only; fixed inherited settings; no additional search')


def prepare_policy(output):
    need(not output.exists(),'PRESERVE_POLICY');p=make_policy();output.mkdir()
    write(output/'policy.json',p,exclusive=True)
    write(output/'approval_template.json',dict(kind='owner_conditional_overnight_approval_v1',
      policy=ref(output/'policy.json'),bounded_completion_fitting_authorized=False,
      saved_calibration_scoring_authorized=False,maximum_new_fits=30,maximum_saved_forecasts=42,
      **{k:False for k in DENIED}),exclusive=True)
    return ref(output/'policy.json')


def approval_check(approval,policy_ref):
    a=read(approval)
    need(a.get('kind')=='owner_conditional_overnight_approval_v1' and
      a.get('bounded_completion_fitting_authorized') is True and
      a.get('saved_calibration_scoring_authorized') is True and
      a.get('maximum_new_fits')==30 and a.get('maximum_saved_forecasts')==42 and
      a.get('policy')==policy_ref and all(a.get(k) is False for k in DENIED),'EXACT_OVERNIGHT_APPROVAL_REQUIRED')
    p=read(checked(policy_ref)['path']);need(p==make_policy(),'OVERNIGHT_POLICY_CHANGED')
    return a,p


def source_ready():
    terminal=SOURCE/'execution_receipt.json';comparison=SOURCE/'comparison_receipt.json'
    if terminal.exists():need(read(terminal)['phase']==runner.SUCCESS,'SOURCE_FIT_HOLD')
    p=SOURCE/'comparison_status.json'
    if p.exists():need('HOLD' not in read(p).get('phase',''),'SOURCE_COMPARISON_HOLD')
    if comparison.exists():
        d=read(comparison);need(d['phase']=='COMPLETE_SCORED_PROVISIONAL_NOMINATION','SOURCE_NOT_SCORED')
        need(terminal.exists(),'SOURCE_TERMINAL_MISSING');checked(d['report']);return True
    status=runner.status(SOURCE)
    need(status.get('controller_alive') is True and not status.get('hold_reason') and
      status.get('held_or_failed',0)==0,'SOURCE_CONTROLLER_NOT_HEALTHY')
    return False


def read_csv(path):
    with Path(path).open(newline='') as stream:return list(csv.DictReader(stream))


def build(policy_ref):
    need(source_ready(),'SOURCE_COMPARISON_PENDING');policy=read(checked(policy_ref)['path'])
    need(policy==make_policy(),'POLICY_CHANGED')
    receipt=read(SOURCE/'comparison_receipt.json');report=read(checked(receipt['report'])['path'])
    need(report['cases_scored']==72 and report['forecast_files_unchanged'] and
      not report['future_assessment_outcomes_used'] and not report['nomination_is_final_study_selection'],
      'SOURCE_SCORE_SCOPE')
    nominees=report['provisional_nominees'];nominees=[nominees] if isinstance(nominees,str) else nominees
    need(1<=len(nominees)<=2 and nominees[0]==REFERENCE and len(set(nominees))==len(nominees) and
      all(x in policy['allowed_candidates'] for x in nominees) and
      report['primary_winner'] in nominees,'INVALID_REGISTERED_NOMINEES')
    prior_plan=read(checked(report['protocol'])['path']);need(prior_plan['protocol']==policy['source_protocol'],
      'REGISTERED_PROTOCOL_CHANGED')
    registry=SOURCE/'comparison/closeout/case_registry.csv'
    saved={f"{x['candidate']}-{x['origin']}":x for x in read_csv(registry)}
    need(len(saved)==72,'SOURCE_REGISTRY_NOT_72')
    jobs=[]
    for o in policy['origins']:
        for candidate in nominees:
            structure=candidate.split('-')[3];lam=int(candidate.split('-')[4][1:])/100
            key=f'{candidate}-{o}'
            row=dict(case_id=key,candidate=candidate,origin=o,structure=structure,
              recipe=screen.RECIPES[structure][0],**{'lambda':lam},
              action='reuse_completed' if o in policy['screen_origins'] else 'proposed_new_fit')
            if row['action']=='reuse_completed':
                old=saved[key];path=Path(old['record_dir']);root=path.parent.parent
                row['saved']=old;row['forecast']=ref(path/'forecast.rds')
                row['review']=ref(root/'results/review.json');row['receipt']=ref(root/'execution_receipt.json')
                row['preflight']=ref(root/'preflight.json')
                v=read(row['review']['path']);need(v['numerically_qualified'] and
                  all(v['checks'].values()) and v['forecast_replay_exact'] and v['forecast_finite'],
                  'REUSE_NUMERICAL_HOLD')
            jobs.append(row)
    protocol=copy.deepcopy(policy['source_protocol']);protocol['tie_preference']=nominees
    protocol['maximum_nominees']=len(nominees)
    return dict(kind='gaussian_calibration_completion_batch_v1',policy=policy_ref,
      source_comparison_receipt=ref(SOURCE/'comparison_receipt.json'),source_report=receipt['report'],
      source_registry=ref(registry),source_registry_rds=ref(SOURCE/'comparison/closeout/forecast_registry.rds'),
      source_scoring_plan=report['protocol'],
      source_release=policy['source_release'],inherited_template=policy['inherited_template'],
      carry_in=policy['carry_in'],origins=policy['origins'],screen_origins=policy['screen_origins'],
      nominees=nominees,jobs=jobs,reused_count=6*len(nominees),new_count=15*len(nominees),
      total_count=21*len(nominees),resources=policy['resources'],protocol=protocol)


def materialize(template,row,carry):
    # Same scientific construction as the six-origin covariate cases; new dates only.
    recipe,names=screen.RECIPES[row['structure']];p=copy.deepcopy(template)
    p.update(kind='calibration_completion_case_proposal_v1',origin=row['origin'],
      input_recipe=recipe,feature_names=names,
      expected_state_dates=(dt.date.fromisoformat(row['origin'])-dt.date(1993,1,1)).days+1,
      expected_forecast_state_dimensions=[22+2*len(names)]*8+[15+2*len(names)]*20,
      carry_in_receipt=carry,gauge_information_rule='eligible observed targets <= T-1; retain shared quality masks',
      required_after_approval='Bind exact candidate, inputs and approval; qualify once; stop on hold')
    p.pop('gauge_last_observed_date',None);p['effective_constants']['lambda']=row['lambda']
    p['effective_constants']['direct_regression']['feature_names']=names
    p['requested_environment']['NDLM_LAMBDA']=str(row['lambda'])
    return p


def validate(approval):
    a=read(approval);_,policy=approval_check(approval,a['policy'])
    proposal=read(checked(a['batch_proposal'])['path'])
    need(proposal==build(a['policy']),'BATCH_PROPOSAL_CHANGED')
    need(proposal['new_count']<=30 and proposal['total_count']<=42,'BATCH_TOO_LARGE')
    for item in read(policy['source_proposal']['path'])['code']:
        checked(item);need(ref(REPO/('R/'+item['path'].split('/R/',1)[1]))['sha256']==item['sha256'],
                           'NATIVE_NUMERICAL_CODE_CHANGED')
    return a,proposal


def launch(approval,runtime):
    _,p=validate(approval);need(not runtime.exists(),'PRESERVE_COMPLETION_RUNTIME')
    claim=runtime.parent/('calibration_completion_claim_'+read(approval)['policy']['sha256'][:20])
    need(not claim.exists(),'COMPLETION_ALREADY_CLAIMED')
    need(len(os.sched_getaffinity(0))>=4,'CPU_SLOTS')
    mem=dict(x.split(':',1) for x in Path('/proc/meminfo').read_text().splitlines())
    need(int(mem['MemAvailable'].split()[0])*1024>=32*1024**3,'MEMORY_RESERVE')
    need(shutil.disk_usage(runtime.parent).free>=20*1024**3,'DISK_RESERVE')
    template=read(checked(p['inherited_template'])['path']);carry=read(checked(p['carry_in'])['path'])
    extra=[p['carry_in'],carry['daily'],carry['native'],carry['plan']]
    inputs={o:runner.input_refs(template,o)+extra for o in p['origins'] if o not in p['screen_origins']}
    for item in {x['path']:x for v in inputs.values() for x in v}.values():checked(item)
    code=screen.code_refs()+[ref(Path(__file__)),ref(REPO/'scripts/run_calibration_completion_case.R'),
      ref(REPO/'scripts/close_calibration_completion.R')]
    claim.mkdir();runtime.mkdir();write(claim/'claim.json',dict(runtime=str(runtime),approval=ref(approval),started_utc=timestamp()),exclusive=True)
    cases=[]
    for row in p['jobs']:
        if row['action']=='reuse_completed':continue
        path=runtime/'cases'/row['case_id'];path.mkdir(parents=True)
        write(path/'proposal.json',materialize(template,row,p['carry_in']),exclusive=True)
        cases.append(dict(case_id=row['case_id'],origin=row['origin'],**{'lambda':row['lambda']},
          runtime=str(path),proposal=ref(path/'proposal.json'),input_refs=inputs[row['origin']],fit_claim=str(path/'fit_claim')))
    m=dict(kind='approved_calibration_completion_manifest_v1',created_utc=timestamp(),repo=str(REPO),
      git_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
      approval=ref(approval),screen_proposal=read(approval)['batch_proposal'],code=code,cases=cases,
      reused_count=p['reused_count'],maximum_new_fits=p['new_count'],maximum_workers=4,
      retained_MiB_batch=2048,controller_script='scripts/overnight_calibration.py',
      case_worker='scripts/run_calibration_completion_case.R',scoring_authorized=True,article_changes_authorized=False)
    write(runtime/'manifest.json',m,exclusive=True)
    for c in cases:
        write(Path(c['runtime'])/'manifest.json',dict(kind='approved_calibration_completion_case_manifest_v1',
          case_id=c['case_id'],batch_manifest=ref(runtime/'manifest.json'),approval=m['approval'],
          proposal=c['proposal'],code=code,input_refs=c['input_refs'],fit_claim=c['fit_claim'],git_revision=m['git_revision']),exclusive=True)
    with (runtime/'controller.log').open('x') as log:
        child=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'control','--runtime',str(runtime)],
          cwd=REPO,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    write(runtime/'launch.json',dict(controller_pid=child.pid,started_utc=timestamp()),exclusive=True)
    return dict(runtime=str(runtime),controller_pid=child.pid,new_fits=p['new_count'],reused=p['reused_count'])


def analyze(scoring_root,output):
    """Readable descriptive review of existing tables; no outcome extraction/fits."""
    need(not output.exists(),'PRESERVE_ANALYSIS');output.mkdir()
    report=read(scoring_root/'results/report.json')
    for item in report['files']:checked(item)
    summary=read_csv(scoring_root/'results/candidate_summary.csv')
    paired=read_csv(scoring_root/'results/paired_origin_scores.csv')
    intervals=read_csv(scoring_root/'results/wis_intervals.csv')
    targets=read_csv(scoring_root/'results/per_target_scores.csv')
    seasonal=read_csv(scoring_root/'results/conditional_WIS.csv')
    ordered=sorted(summary,key=lambda x:float(x['objective']))
    lines=['# Completed calibration comparison','',f"Cases: {report['cases_scored']}; origins: {len(report['origins'])}.",
      f"Registered provisional winner: {report['primary_winner']}.",
      f"Sensitivity flag: {report['sensitivity_flag']}. This is calibration, not final assessment.",'',
      '| Candidate | Raw WIS | Gain against reference |','|---|---:|---:|']
    for row in ordered:lines.append(f"| {row['candidate']} | {float(row['objective']):.6f} | {100*float(row['relative_gain']):.2f}% |")
    diagnostics=[]
    for row in ordered:
        candidate=row['candidate'];pairs=[x for x in paired if x['candidate']==candidate]
        total=sum(float(x['absolute_gain']) for x in pairs)
        jan=sum(float(x['absolute_gain']) for x in pairs if x['origin']=='2021-01-23')
        short=sum(float(x['short_WIS']) for x in pairs)/len(pairs)
        long=sum(float(x['long_WIS']) for x in pairs)/len(pairs)
        # Equal origin and horizon-group weighting, matching the score objective.
        z=[x for x in intervals if x['candidate']==candidate and x['scale']=='raw' and abs(float(x['level'])-.9)<1e-9]
        groups={}
        for x in z:groups.setdefault((x['origin'],int(x['target_index'])<=8),[]).append(x)
        coverage=sum(sum(x['covered']=='TRUE' for x in g)/len(g) for g in groups.values())/len(groups)
        width=sum(sum(float(x['width']) for x in g)/len(g) for g in groups.values())/len(groups)
        zero_groups={}
        for x in targets:
            if x['candidate']==candidate:
                zero_groups.setdefault((x['origin'],x['lead_group']),[]).append(float(x['zero_fraction']))
        zero=sum(sum(g)/len(g) for g in zero_groups.values())/len(zero_groups)
        diagnostics.append(dict(candidate=candidate,origins_improved=sum(float(x['absolute_gain'])>1e-10 for x in pairs),
          origins_worsened=sum(float(x['absolute_gain'])< -1e-10 for x in pairs),short_WIS=short,long_WIS=long,
          January_share_of_net_gain=jan/total if abs(total)>1e-10 else None,coverage90=coverage,width90=width,
          mean_predictive_zero_mass=zero))
    lines+=['','| Candidate | Origins improved/worsened | WIS days 1–8 | WIS days 9–28 | 90% coverage | 90% width |','|---|---:|---:|---:|---:|---:|']
    for d in diagnostics:lines.append(f"| {d['candidate']} | {d['origins_improved']}/{d['origins_worsened']} | {d['short_WIS']:.6f} | {d['long_WIS']:.6f} | {100*d['coverage90']:.1f}% | {d['width90']:.4f} |")
    lines+=['','January contribution to each candidate\'s net absolute gain (a descriptive ratio; can exceed 100% when other origins worsen):']
    for d in diagnostics:
        if d['January_share_of_net_gain'] is not None:lines.append(f"* {d['candidate']}: {100*d['January_share_of_net_gain']:.1f}%.")
    lines+=['','Mean predictive mass at zero, with equal origin/horizon-group weights:']
    for d in diagnostics:lines.append(f"* {d['candidate']}: {100*d['mean_predictive_zero_mass']:.2f}%.")
    lines+=['','| Candidate | Season | Horizon | Mean origin WIS | Eligible origins / cases |',
      '|---|---|---|---:|---:|']
    for row in seasonal:
        lines.append(f"| {row['variant']} | {row['season']} | {row['lead_group']} | {float(row['mean_origin_WIS']):.6f} | {row['eligible_origins']} / {row['eligible_cases']} |")
    lines+=['','Existing sensitivity winners:',
      '* Leave one origin out: '+str(report['leave_one_origin_out_winners'])+'.',
      '* Fixed saved-draw partitions: '+str(report['draw_partition_winners'])+'.']
    objective={x['candidate']:float(x['objective']) for x in summary}
    if len(summary)==12:
        lines+=['','Matched-lambda structural contrasts (positive means the addition lowers WIS):',
          '| Lambda | Add antecedent to P0 | Add interaction to P0 | Add interaction to PA | Add antecedent to PI |',
          '|---|---:|---:|---:|---:|']
        for lam in (95,97,99):
            v={k:objective[f'N-M-T1-{k}-L{lam}'] for k in screen.RECIPES}
            lines.append(f"| {lam/100:.2f} | {v['P0']-v['PA']:.6f} | {v['P0']-v['PI']:.6f} | {v['PA']-v['PAI']:.6f} | {v['PI']-v['PAI']:.6f} |")
        lines+=['','These fixed-setting predictive contrasts do not identify causal effects or physical mechanisms.']
    lines+=['','Review the source conditional season/horizon tables, quantile checks, zero mass and omission/draw-partition winners alongside this summary. No automatic reweighting, new seasonal rule or selection threshold is introduced. Numerical qualification and descriptive coverage do not prove posterior accuracy. The same observations can contribute to overlapping origin windows; counts are not independent episodes.','',
      'Next decision: complete the fixed reference and registered challenger across all 21 calibration origins under the separately approved finite batch. Do not enlarge lambda/features or use assessment outcomes. If this is already the 21-origin result, stop for review: no automatic later batch is authorized.']
    lines+=['','Full quantile reliability and per-origin/target evidence:']
    for name in ['conditional_quantiles.csv','paired_origin_scores.csv','per_target_scores.csv','wis_intervals.csv']:
        path=scoring_root/'results'/name
        lines.append(f'* [{name}]({path})')
    write(output/'review.json',dict(source_report=ref(scoring_root/'results/report.json'),diagnostics=diagnostics,
      new_fits_started=0,selection_rule_changed=False),exclusive=True)
    (output/'review.md').write_text('\n'.join(lines)+'\n')


def finish(runtime):
    m=read(runtime/'manifest.json');_,p=validate(checked(m['approval'])['path'])
    need(read(runtime/'execution_receipt.json')['phase']==runner.SUCCESS,'COMPLETION_FIT_HOLD')
    out=runtime/'comparison';need(not out.exists(),'PRESERVE_COMPARISON');out.mkdir()
    write(runtime/'comparison_status.json',dict(phase='CHECKING_AND_SCORING',updated_utc=timestamp()))
    cp=dict(batch_manifest=ref(runtime/'manifest.json'),proposal=m['screen_proposal'],output=str(out/'closeout'),code=m['code'])
    write(out/'closeout_plan.json',cp,exclusive=True)
    env=os.environ.copy();env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    with (out/'closeout.log').open('x') as log:
        result=subprocess.run(['Rscript','--vanilla',str(REPO/'scripts/close_calibration_completion.R'),str(REPO),str(out/'closeout_plan.json')],
          cwd=REPO,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600,preexec_fn=scoring.limits)
    need(result.returncode==0,'COMPLETION_CLOSEOUT_HOLD')
    old=read(checked(p['source_scoring_plan'])['path']);sp=dict(old,
      kind='bounded_gaussian_completion_scoring_plan_v1',created_utc=timestamp(),repo=str(REPO),approval=m['approval'],
      closeout_report=ref(out/'closeout/report.json'),closeout_receipt=ref(out/'closeout/report.json'),
      registry=ref(out/'closeout/forecast_registry.rds'),cases=ref(out/'closeout/case_registry.csv'),
      expected_cases=p['total_count'],origins=p['origins'],protocol=p['protocol'],code=m['code'],
      maximum_seconds=1800,maximum_retained_MiB=64)
    d=out/'scoring';d.mkdir();write(d/'plan.json',sp,exclusive=True)
    scoring.run(d,ref(d/'plan.json')['sha256']);analyze(d,out/'review')
    result=dict(phase='COMPLETE_SCORED_CALIBRATION_REVIEW',updated_utc=timestamp(),
      report=ref(d/'results/report.json'),review=ref(out/'review/review.md'),new_fits_started=p['new_count'],
      assessment_scoring_performed=False,article_changed=False)
    write(runtime/'comparison_receipt.json',result,exclusive=True);write(runtime/'comparison_status.json',result)
    write(runtime.parent/'status.json',result)
    (runtime.parent/'morning_review.md').write_text((out/'review/review.md').read_text())


def coordinate(runtime):
    c=read(runtime/'coordinator.json');policy=read(checked(c['policy'])['path'])
    for item in c['code']:checked(item)
    deadline=dt.datetime.fromisoformat(policy['wait_deadline_utc'])
    try:
        while not source_ready():
            need(dt.datetime.now(dt.timezone.utc)<deadline,'SOURCE_WAIT_DEADLINE')
            write(runtime/'status.json',dict(phase='WAITING_FOR_APPROVED_72_CASE_COMPARISON',updated_utc=timestamp(),new_fits_started=0))
            time.sleep(20)
        analyze(SOURCE/'comparison/scoring',runtime/'screen_review')
        for item in c['code']:checked(item)
        p=build(c['policy']);write(runtime/'batch_proposal.json',p,exclusive=True)
        a,_=approval_check(c['approval_path'],c['policy']);a['batch_proposal']=ref(runtime/'batch_proposal.json')
        write(runtime/'batch_approval.json',a,exclusive=True)
        launch_result=launch(runtime/'batch_approval.json',runtime/'completion')
        write(runtime/'status.json',dict(phase='BROADER_CALIBRATION_RUNNING',updated_utc=timestamp(),
          launch=launch_result,screen_review=ref(runtime/'screen_review/review.md')))
        # Controller owns the finite fitting/scoring chain; coordinator exits.
    except Exception as exc:
        write(runtime/'status.json',dict(phase='OVERNIGHT_HOLD_REQUIRES_REVIEW',updated_utc=timestamp(),error=str(exc)))
        (runtime/'morning_review.md').write_text('The overnight coordinator stopped before launching the next batch: '+str(exc)+
          '\nSee coordinator.log and status.json. No automatic retry or substitute batch was launched.\n')
        raise


def schedule(policy,approval,runtime):
    approval_check(approval,ref(policy));need(not runtime.exists(),'PRESERVE_COORDINATOR');runtime.mkdir()
    code=screen.code_refs()+[ref(Path(__file__)),ref(REPO/'scripts/run_calibration_completion_case.R'),
      ref(REPO/'scripts/close_calibration_completion.R')]
    write(runtime/'coordinator.json',dict(policy=ref(policy),approval_path=str(approval),code=code,
      git_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
      created_utc=timestamp()),exclusive=True)
    with (runtime/'coordinator.log').open('x') as log:
        child=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'coordinate','--runtime',str(runtime)],
          cwd=REPO,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    write(runtime/'launch.json',dict(pid=child.pid,started_utc=timestamp()),exclusive=True)
    return dict(runtime=str(runtime),coordinator_pid=child.pid,maximum_new_fits=30)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('action',choices=['prepare-policy','schedule','coordinate','control','case-control','status'])
    ap.add_argument('--runtime',type=Path,required=True);ap.add_argument('--policy',type=Path);ap.add_argument('--approval',type=Path)
    args=ap.parse_args();runtime=args.runtime.resolve()
    if args.action=='prepare-policy':print(prepare_policy(runtime))
    elif args.action=='schedule':print(schedule(args.policy.resolve(),args.approval.resolve(),runtime))
    elif args.action=='coordinate':coordinate(runtime)
    elif args.action=='status':
        result=dict(overnight=read(runtime/'status.json'))
        if (runtime/'completion/launch.json').exists():
            result['completion']=runner.status(runtime/'completion')
            if (runtime/'completion/comparison_status.json').exists():
                result['comparison']=read(runtime/'completion/comparison_status.json')
        print(__import__('json').dumps(result,indent=2))
    elif args.action=='case-control':runner.case_control(runtime,validator=validate)
    else:
        try:
            runner.control(runtime,validator=validate)
            if read(runtime/'execution_receipt.json')['phase']==runner.SUCCESS:finish(runtime)
            else:
                held=dict(phase='COMPLETION_HOLD_REQUIRES_REVIEW',updated_utc=timestamp(),
                  fitting_status=ref(runtime/'execution_receipt.json'))
                write(runtime/'comparison_status.json',held);write(runtime.parent/'status.json',held)
                (runtime.parent/'morning_review.md').write_text('The overnight comparison stopped on a numerical or execution hold. See completion/execution_receipt.json. No automatic retry, alternate candidate or assessment run was launched.\n')
        except Exception as exc:
            held=dict(phase='COMPLETION_HOLD_REQUIRES_REVIEW',error=str(exc),updated_utc=timestamp())
            write(runtime/'comparison_status.json',held);write(runtime.parent/'status.json',held)
            (runtime.parent/'morning_review.md').write_text('Overnight work requires review: '+str(exc)+'\nSee completion logs and comparison_status.json. No automatic retry was launched.\n')
            raise

if __name__=='__main__':main()
