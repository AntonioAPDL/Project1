#!/usr/bin/env python3
"""Prepare or execute the exact, separately approved 54-fit covariate screen.

Reuse the existing bounded worker controller and native Gaussian algorithm.
Preparation reads receipts, not assessment outcomes, and cannot authorize fits.
"""
import argparse
import copy
import csv
from datetime import date
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import gaussian_screen as runner
import prepare_gaussian_screen as inherited
from qualify_precalibration import checked, need, read, ref, write, timestamp

REPO = Path(__file__).resolve().parents[1]
ROOT = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
RECIPES = {
    'P0': ('ppt_soil', ['PPT','SOIL']),
    'PA': ('ppt_soil_antecedent', ['PPT','SOIL','PPT_antecedent3']),
    'PI': ('ppt_soil_interaction', ['PPT','SOIL','PPT_x_SOIL']),
    'PAI': ('ppt_soil_antecedent_interaction', ['PPT','SOIL','PPT_antecedent3','PPT_x_SOIL']),
}
RESOURCES = dict(local_workers=4, numerical_threads_per_worker=1,
    address_space_GiB_per_worker=8, wall_seconds_per_job=28800,
    retained_MiB_per_job=64, retained_MiB_batch=4096,
    free_space_reserve_GiB=20, automatic_retries=0, remote_workers=0)
DENIED = ('assessment_scoring_authorized','reference_replacement_authorized',
          'article_changes_authorized','automatic_retry_authorized',
          'AL_exAL_fitting_authorized','final_study_selection_authorized')


def materialize(template, row, carry):
    need(row['origin'] in inherited.SCREEN and row['lambda'] in inherited.LAMBDAS,
         'CASE_OUTSIDE_SCREEN')
    recipe, names = RECIPES[row['structure']]
    p = copy.deepcopy(template)
    p.update(kind='covariate_screen_case_proposal_v1', origin=row['origin'],
        input_recipe=recipe, feature_names=names,
        expected_state_dates=(date.fromisoformat(row['origin'])-date(1993,1,1)).days+1,
        expected_forecast_state_dimensions=[22+2*len(names)]*8+[15+2*len(names)]*20,
        carry_in_receipt=carry,
        gauge_information_rule='eligible observed targets <= T-1; retain shared quality masks',
        required_after_approval='Bind exact candidate, inputs and approval; qualify once; stop on hold')
    p.pop('gauge_last_observed_date', None)
    p['effective_constants']['lambda'] = row['lambda']
    p['effective_constants']['direct_regression']['feature_names'] = names
    p['requested_environment']['NDLM_LAMBDA'] = str(row['lambda'])
    return p


def build():
    pointer = read(REPO/'config/current_calibration_decision_packet.json')
    prior_plan = pointer['scored_gaussian_screen']['plan']
    old = read(checked(prior_plan)['path'])
    close = read(checked(old['closeout_report'])['path'])
    need(close['qualified_cases']==18 and all(x['qualified'] for x in close['cases']),
         'P0_CLOSEOUT_NOT_COMPLETE')
    with Path(checked(old['cases'])['path']).open() as f:
        saved = {x['case_id']:x for x in csv.DictReader(f)}
    need(len(saved)==18,'P0_REUSE_REGISTER')
    carry = ref(ROOT/'covariate_carry_in_20261218_r02/receipt.json')
    c = read(carry['path'])
    need(c['status']=='CARRY_IN_CANDIDATE_COMPLETE' and c['hourly_rows']==144 and
         c['overlap_maximum_absolute_error']==0 and not c['source_adopted'], 'CARRY_IN_HOLD')
    checked(c['daily']);checked(c['native']);checked(c['plan'])
    handoff = ref(ROOT/'covariate_handoff_20261218_r02/report.json')
    h = read(handoff['path'])
    need(h['status']=='PASS_INPUT_MAPPING_ONLY' and h['mappings']==216 and
         h['carry_in']==carry and all(h['P0_feature_parity'].values()),'HANDOFF_HOLD')
    for r in h['code']:
        checked(r)
        # Files are bound at their preserved qualification paths. Also require
        # the current checkout's matching relative bytes, allowing relocation.
        marker = '/R/calibration/' if '/R/calibration/' in r['path'] else '/scripts/'
        local = REPO/(marker.strip('/')+'/'+r['path'].split(marker,1)[1])
        need(ref(local)['sha256']==r['sha256'],'QUALIFIED_HANDOFF_CODE_CHANGED')
    template_ref = ref(ROOT/'gaussian_screen_execution_20261217_r01/cases/N-M-T1-P0-L97-2021-03-24/proposal.json')
    template = read(template_ref['path'])
    source = read(REPO/'config/current_study_input_release.json')['release']
    need(source==old['source_release']==template['source_release'],'SOURCE_SCOPE_CHANGED')
    release = read(checked(source)['path'])
    eligible = {x['origin'] for x in release['origins']
                if x['primary_input_eligible'] and x['planned_role']=='calibration'}
    need(set(inherited.SCREEN)<=eligible,'NONCALIBRATION_ORIGIN')
    old_repo = Path(read(ROOT/'gaussian_screen_execution_20261217_r01/manifest.json')['repo'])
    native = list((REPO/'R/unified/families/ndlm_main').glob('*.[Rc]*'))
    native += [REPO/'R/unified/covariate_state_spec.R']
    for path in native:
        need(ref(path)['sha256']==ref(old_repo/path.relative_to(REPO))['sha256'],
             'NATIVE_FITTER_CHANGED_CANNOT_REUSE_P0')
    jobs=[]
    for origin in inherited.SCREEN:
        for structure in RECIPES:
            for lam in inherited.LAMBDAS:
                key=f'N-M-T1-{structure}-L{int(lam*100):02d}-{origin}'
                row=dict(case_id=key,origin=origin,variant='N-M-T1',structure=structure,
                    recipe=RECIPES[structure][0],lambda_=lam,
                    action='reuse_completed' if structure=='P0' else 'proposed_new_fit')
                row['lambda']=row.pop('lambda_')
                if structure=='P0':
                    need(key in saved and saved[key]['numerically_qualified']=='TRUE','MISSING_P0_REUSE')
                    row['saved']=saved[key]
                jobs.append(row)
    protocol=copy.deepcopy(old['protocol'])
    protocol['tie_preference']=[f'N-M-T1-{s}-L{l}' for s in ('P0','PI','PA','PAI') for l in (97,95,99)]
    return dict(kind='covariate_screen_proposal_v1',status='EXACT_BATCH_APPROVAL_REQUIRED',
        fitting_authorized=False,source_extension_adopted=False,source_release=source,
        carry_in=carry,handoff=handoff,prior_scoring_plan=prior_plan,
        prior_closeout_report=old['closeout_report'],prior_registry=old['registry'],
        inherited_template=template_ref,screening_origins=inherited.SCREEN,
        recipes={k:dict(recipe=v[0],feature_names=v[1]) for k,v in RECIPES.items()},
        jobs=jobs,counts=dict(total=72,reuse=18,new=54),proposed_resources=RESOURCES,
        scoring_protocol=protocol,maximum_saved_forecasts_to_score=72,
        maximum_scoring_seconds=1800,maximum_scoring_retained_MiB=64,
        scientific_scope='Calibration refinement after examining P0; no assessment or final adoption',
        prior_scope='Same marginal prior per added coefficient; not matched joint predictive priors',
        interaction_caution='PPT and PPT_SOIL correlation about .989; no coefficient-significance screening',
        code=[ref(p) for p in native])


def validate(approval_path):
    a=read(approval_path)
    need(a.get('kind')=='owner_covariate_screen_approval_v1' and
         a.get('bounded_screen_fitting_authorized') is True and
         a.get('carry_in_scope_adopted') is True and
         a.get('saved_calibration_scoring_authorized') is True and
         a.get('maximum_new_fits')==54 and a.get('maximum_saved_forecasts')==72 and
         all(a.get(k) is False for k in DENIED),'EXPLICIT_54_FIT_APPROVAL_REQUIRED')
    p=read(checked(a['proposal'])['path'])
    need(p==build(),'COVARIATE_PROPOSAL_OR_DEPENDENCY_CHANGED')
    return a,p


def code_refs():
    paths={x['path'] for x in runner.code_refs()}
    paths.update(str(REPO/p) for p in ('scripts/covariate_screen.py',
        'scripts/run_covariate_screen_case.R','scripts/close_covariate_screen.R',
        'scripts/score_gaussian_screen.R','scripts/score_gaussian_screen.py'))
    return [ref(p) for p in sorted(paths)]


def prepare(output):
    need(not output.exists(),'PRESERVE_PROPOSAL')
    p=build();output.mkdir()
    write(output/'proposal.json',p,exclusive=True)
    a=dict(kind='owner_covariate_screen_approval_v1',proposal=ref(output/'proposal.json'),
        bounded_screen_fitting_authorized=False,carry_in_scope_adopted=False,
        saved_calibration_scoring_authorized=False,maximum_new_fits=54,maximum_saved_forecasts=72,
        **{k:False for k in DENIED})
    write(output/'approval_template.json',a,exclusive=True)
    return dict(status=p['status'],proposal=ref(output/'proposal.json'),new_fits_launched=0)


def launch(approval,runtime):
    _,p=validate(approval)
    need(not runtime.exists(),'PRESERVE_BATCH_RUNTIME')
    claim=runtime.parent/('covariate_screen_claim_'+checked(read(approval)['proposal'])['sha256'][:20])
    need(not claim.exists(),'BATCH_ALREADY_CLAIMED')
    need(len(os.sched_getaffinity(0))>=4,'FOUR_CPU_SLOTS_UNAVAILABLE')
    mem=dict(x.split(':',1) for x in Path('/proc/meminfo').read_text().splitlines())
    need(int(mem['MemAvailable'].split()[0])*1024>=32*1024**3,'MEMORY_RESERVE_UNAVAILABLE')
    need(shutil.disk_usage(runtime.parent).free>=20*1024**3,'DISK_RESERVE')
    t=read(checked(p['inherited_template'])['path'])
    c=read(checked(p['carry_in'])['path'])
    extra=[p['carry_in'],c['daily'],c['native'],c['plan'],p['handoff']]
    inputs={o:runner.input_refs(t,o)+extra for o in p['screening_origins']}
    for r in {r['path']:r for rr in inputs.values() for r in rr}.values():checked(r)
    code=code_refs();claim.mkdir();runtime.mkdir()
    write(claim/'claim.json',dict(runtime=str(runtime),approval=ref(approval),started_utc=timestamp()),exclusive=True)
    cases=[]
    for row in p['jobs']:
        if row['action']=='reuse_completed':continue
        path=runtime/'cases'/row['case_id'];path.mkdir(parents=True)
        write(path/'proposal.json',materialize(t,row,p['carry_in']),exclusive=True)
        cases.append(dict(case_id=row['case_id'],origin=row['origin'],lambda_=row['lambda'],
            runtime=str(path),proposal=ref(path/'proposal.json'),input_refs=inputs[row['origin']],fit_claim=str(path/'fit_claim')))
    for x in cases:x['lambda']=x.pop('lambda_')
    m=dict(kind='approved_covariate_screen_manifest_v1',created_utc=timestamp(),repo=str(REPO),
        git_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
        approval=ref(approval),screen_proposal=read(approval)['proposal'],code=code,cases=cases,
        reuse=[x for x in p['jobs'] if x['action']=='reuse_completed'],reused_count=18,
        maximum_new_fits=54,maximum_workers=4,retained_MiB_batch=4096,
        controller_script='scripts/covariate_screen.py',case_worker='scripts/run_covariate_screen_case.R',
        scoring_authorized=True,article_changes_authorized=False)
    write(runtime/'manifest.json',m,exclusive=True)
    for x in cases:
        write(Path(x['runtime'])/'manifest.json',dict(kind='approved_covariate_screen_case_manifest_v1',
            case_id=x['case_id'],batch_manifest=ref(runtime/'manifest.json'),approval=m['approval'],
            proposal=x['proposal'],code=code,input_refs=x['input_refs'],fit_claim=x['fit_claim'],
            git_revision=m['git_revision']),exclusive=True)
    with (runtime/'controller.log').open('x') as log:
        child=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'control',
            '--runtime',str(runtime)],cwd=REPO,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    write(runtime/'launch.json',dict(controller_pid=child.pid,started_utc=timestamp()),exclusive=True)
    return dict(runtime=str(runtime),controller_pid=child.pid,new_fits_authorized=54,reused=18)


def finish(runtime, validator=None):
    """Read saved outputs once; score only if all 72 cases pass readback."""
    m=read(runtime/'manifest.json');_,p=(validator or validate)(checked(m['approval'])['path'])
    need(read(runtime/'execution_receipt.json')['phase']==runner.SUCCESS,'SCREEN_NOT_QUALIFIED')
    for r in m['code']:checked(r)
    out=runtime/'comparison';need(not out.exists(),'PRESERVE_PREVIOUS_COMPARISON');out.mkdir()
    write(runtime/'comparison_status.json',dict(phase='CHECKING_AND_SCORING_SAVED_FORECASTS',updated_utc=timestamp()))
    cp=dict(batch_manifest=ref(runtime/'manifest.json'),proposal=m['screen_proposal'],
        output=str(out/'closeout'),code=m['code'])
    write(out/'closeout_plan.json',cp,exclusive=True)
    env=os.environ.copy();env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    with (out/'closeout.log').open('x') as log:
        r=subprocess.run(['Rscript','--vanilla',str(REPO/'scripts/close_covariate_screen.R'),
            str(REPO),str(out/'closeout_plan.json')],env=env,cwd=REPO,stdout=log,stderr=subprocess.STDOUT,
            timeout=600,preexec_fn=__import__('score_gaussian_screen').limits)
    need(r.returncode==0,'CLOSEOUT_HOLD')
    old=read(checked(p['prior_scoring_plan'])['path'])
    sp=dict(old,kind='bounded_covariate_screen_scoring_plan_v1',created_utc=timestamp(),repo=str(REPO),
        approval=m['approval'],closeout_report=ref(out/'closeout/report.json'),
        closeout_receipt=ref(out/'closeout/report.json'),registry=ref(out/'closeout/forecast_registry.rds'),
        cases=ref(out/'closeout/case_registry.csv'),expected_cases=72,protocol=p['scoring_protocol'],
        code=m['code'],maximum_seconds=1800,maximum_retained_MiB=64)
    scoring=out/'scoring';scoring.mkdir();write(scoring/'plan.json',sp,exclusive=True)
    import score_gaussian_screen as scoring_owner
    scoring_owner.run(scoring,ref(scoring/'plan.json')['sha256'])
    write(runtime/'comparison_receipt.json',dict(phase='COMPLETE_SCORED_PROVISIONAL_NOMINATION',
        updated_utc=timestamp(),report=ref(scoring/'results/report.json'),new_fits_started=0),exclusive=True)
    write(runtime/'comparison_status.json',read(runtime/'comparison_receipt.json'))


def main():
    pa=argparse.ArgumentParser(description=__doc__)
    pa.add_argument('action',choices=['prepare','launch','control','case-control','status','finish'])
    pa.add_argument('--runtime',type=Path,required=True);pa.add_argument('--approval',type=Path)
    a=pa.parse_args();runtime=a.runtime.resolve()
    if a.action=='prepare':result=prepare(runtime)
    elif a.action=='launch':
        need(a.approval is not None,'EXPLICIT_APPROVAL_REQUIRED');result=launch(a.approval.resolve(),runtime)
    elif a.action=='status':
        result=runner.status(runtime)
        if (runtime/'comparison_status.json').exists():
            result['comparison']=read(runtime/'comparison_status.json')
    elif a.action=='case-control':runner.case_control(runtime,validator=validate);result=None
    elif a.action=='finish':finish(runtime);result=None
    else:
        runner.control(runtime,validator=validate)
        if read(runtime/'execution_receipt.json')['phase']==runner.SUCCESS:
            try:finish(runtime)
            except Exception as e:
                write(runtime/'comparison_status.json',dict(phase='COMPARISON_HOLD',error=str(e),updated_utc=timestamp()))
                raise
        result=None
    if result is not None:print(json.dumps(result,indent=2))

if __name__=='__main__':main()
