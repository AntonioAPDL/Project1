#!/usr/bin/env python3
"""Finite approved component-discount screen; reuse native fit/controller/scoring."""
import argparse
import copy
import datetime as dt
import fcntl
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import time
import overnight_calibration as old
from qualify_precalibration import checked, need, read, ref, write, timestamp

REPO=Path(__file__).resolve().parents[1]
ROOT=old.ROOT
PARENT=ROOT/'pi_metadata_recovery_execution_20261219_r01/completion'
PREP=ROOT/'parsimonious_followup_20261219_r01/proposal.json'
SCREEN=['2021-01-23','2021-03-24','2021-05-23','2021-07-22','2021-09-20','2021-11-19']
GRID=[.9999,.9995,.999,.995]
BLOCKS={'T':['df_t'],'S':['df_s1','df_s2','df_s67'],'D':['df_discrep'],
        'Z':['df_trans'],'P':['df_covs'],'B':['direct_discount']}
BASE=dict(df_t=.9999,df_s1=.9999,df_s2=.9999,df_s67=.9999,
          df_discrep=1-1e-8,df_trans=1-1e-8,df_covs=1-1e-8,direct_discount=1-1e-8)
ENV={'df_t':'NDLM_DF_T','df_s1':'NDLM_DF_S1','df_s2':'NDLM_DF_S2',
     'df_s67':'NDLM_DF_S67','df_discrep':'NDLM_DF_DISCREP','df_trans':'NDLM_DF_TRANS','df_covs':'NDLM_DF_COVS'}
DENIED=['assessment_scoring_authorized','article_changes_authorized','automatic_retry_authorized',
        'AL_exAL_fitting_authorized','reference_replacement_authorized']


def profiles(blocks):
    result={}
    for block in blocks:
        for value in GRID:
            if all(BASE[k]==value for k in BLOCKS[block]):continue
            d=copy.deepcopy(BASE)
            for k in BLOCKS[block]:d[k]=value
            result[f'{block}{str(value).replace(".", "p")}']=d
    return result


def candidate_id(profile,lam):
    return 'N-M-T1-DS-'+profile+'-L'+str(lam).replace('.','p')


def materialize(template,row,carry):
    p=old.materialize(template,row,carry)
    p['kind']='discount_screen_case_proposal_v1'
    for key,value in row['discounts'].items():
        if key=='direct_discount':p['effective_constants']['direct_regression']['discount']=value
        else:
            p['effective_constants'][key]=value
            p['requested_environment'][ENV[key]]=str(value)
    p['discount_profile']=row['profile']
    p['discount_settings']=row['discounts']
    return p


HELD_SOURCE=ROOT/'discount_screen_execution_20261219_r01/01_core'
DIAGNOSIS=ROOT/'discount_covariance_diagnosis_20261220_r01/report.json'
CAP_GUARD=dict(consecutive_iterations=3,minimum_iteration=3,action='hold_batch_for_review')


def resolution_inventory():
    m=read(HELD_SOURCE/'manifest.json');terminal=read(HELD_SOURCE/'execution_receipt.json')
    need(terminal['phase']=='HOLD_REQUIRES_REVIEW' and terminal['qualified_new']==54 and
         terminal['held_or_failed']==4 and terminal['not_started']==2,'RESOLUTION_SOURCE_SCOPE')
    qualified=[];excluded=[]
    for row in m['cases']:
        path=Path(row['runtime']);proposal=read(checked(row['proposal'])['path'])
        need(proposal['discount_profile']==row['profile'] and row['lambda']==.99,'SOURCE_SETTINGS_CHANGED')
        if row['profile']=='D0p995':
            receipt=path/'execution_receipt.json'
            item=dict(case_id=row['case_id'],origin=row['origin'],manifest=ref(path/'manifest.json'),
                      proposal=row['proposal'],disposition='entire_profile_ineligible_pending_numerical_review')
            if receipt.exists():
                need(read(receipt)['phase'].startswith('STOPPED_') and
                     Path(row['fit_claim']).exists(),'UNREVIEWED_SOURCE_ATTEMPT')
                item.update(attempted=True,receipt=ref(receipt),trace=ref(path/'native_progress.log'))
            else:
                need(not Path(row['fit_claim']).exists(),'SOURCE_UNEXPECTED_CLAIM')
                item['attempted']=False
            excluded.append(item)
        else:
            v=read(path/'results/review.json');receipt=read(path/'execution_receipt.json')
            need(receipt['phase']==old.runner.SUCCESS and v['numerically_qualified'] and
                 all(v['checks'].values()) and not v['warnings'] and v['forecast_replay_exact'] and
                 v['forecast_finite'],'RESOLVED_SOURCE_NUMERICAL_HOLD')
            for line in (path/'native_progress.log').read_text().splitlines():
                if '[gamsig_progress]' in line:
                    fields=dict(re.findall(r'(\w+)=([^ ]+)',line))
                    need(int(fields.get('cov_cap_clipped',0))==0,'RESOLVED_SOURCE_CAP_EVENT')
            qualified.append(dict(row,review=ref(path/'results/review.json'),
                                  forecast=ref(path/'results/compact/forecast.rds')))
    need(len(qualified)==54 and len(excluded)==6 and sum(x['attempted'] for x in excluded)==4,
         'RESOLVED_SOURCE_REGISTER')
    diagnosis=read(DIAGNOSIS)
    need(diagnosis['model_fits_started']==0 and diagnosis['variational_iterations']==0,
         'DIAGNOSIS_SCOPE')
    return dict(source_manifest=ref(HELD_SOURCE/'manifest.json'),source_terminal=ref(HELD_SOURCE/'execution_receipt.json'),
        diagnosis=ref(DIAGNOSIS),diagnosis_script=ref(REPO/'scripts/diagnose_discount_covariance.R'),excluded_profiles=['D0p995'],qualified_cases=qualified,excluded_cases=excluded,
        original_attempts=58,maximum_additional_fits=192,live_cap_guard=CAP_GUARD)


CONTINUATION_SOURCE=ROOT/'discount_resolution_execution_20261220_r01'


def continuation_inventory():
    source=CONTINUATION_SOURCE
    terminal=read(source/'03_pairs/execution_receipt.json')
    need(read(source/'status.json')['phase']=='HOLD_REQUIRES_REVIEW' and
         terminal['phase']=='HOLD_REQUIRES_REVIEW' and terminal['qualified_new']==10 and
         terminal['held_or_failed']==2 and terminal['not_started']==12,'CONTINUATION_SOURCE_SCOPE')
    optional=read(source/'02_optional/stage_receipt.json')
    need(optional['phase']=='COMPLETE_SCORED' and optional['new_fits']==72,'OPTIONAL_SOURCE_INCOMPLETE')
    manifest=read(source/'03_pairs/manifest.json');joint=[];excluded=[]
    for row in manifest['cases']:
        path=Path(row['runtime'])
        if row['profile']=='JTD':
            review=read(path/'results/review.json')
            need(read(path/'execution_receipt.json')['phase']==old.runner.SUCCESS and
                 review['numerically_qualified'] and all(review['checks'].values()) and
                 review['forecast_finite'] and review['forecast_replay_exact'] and not review['warnings'],
                 'JOINT_REUSE_HOLD')
            joint.append(dict(row,review=ref(path/'results/review.json'),
                              forecast=ref(path/'results/compact/forecast.rds')))
        elif row['profile']=='JTS':
            excluded.append(dict(case_id=row['case_id'],origin=row['origin'],
                receipt=ref(path/'execution_receipt.json'),review=ref(path/'results/review.json'),
                disposition='entire_JTS_profile_ineligible_under_unchanged_numerical_rule'))
        else:
            need(not Path(row['fit_claim']).exists() and not (path/'execution_receipt.json').exists(),
                 'UNSTARTED_CASE_ALREADY_ATTEMPTED')
    need(len(joint)==6 and len(excluded)==6 and
         sum(not read(x['review']['path'])['numerically_qualified'] for x in excluded)==2,
         'JOINT_DISPOSITION_COUNTS')
    return dict(source_runtime=str(source),source_terminal=ref(source/'03_pairs/execution_receipt.json'),
        optional_manifest=ref(source/'02_optional/manifest.json'),
        optional_receipt=ref(source/'02_optional/stage_receipt.json'),
        optional_registry=ref(source/'02_optional/closeout/forecast_registry.rds'),
        optional_scores=ref(source/'02_optional/scoring/results/candidate_summary.csv'),
        joint_manifest=ref(source/'03_pairs/manifest.json'),qualified_joint=joint,
        excluded_joint=excluded,excluded_profiles=['JTS'],maximum_additional_fits=108,
        prior_attempts=142,prior_qualified=136)


def continuation_catalogue(root,approval,policy,structure):
    c=policy['continuation'];out=initial_catalogue(structure)
    m=read(checked(c['optional_manifest'])['path'])
    for row in m['jobs']:
        if row['action']=='reuse_completed':
            item=copy.deepcopy(row)
        else:
            path=Path(row['runtime'])
            item=dict(row,saved=dict(candidate=row['candidate'],origin=row['origin'],
                run_id=row['case_id'],record_dir=str(path/'results/compact')),
                forecast=ref(path/'results/compact/forecast.rds'),review=ref(path/'results/review.json'),
                preflight=ref(path/'preflight.json'),receipt=ref(path/'execution_receipt.json'),
                registry=c['optional_registry'])
        out[(row['profile'],row['lambda'],row['origin'])]=item
    write(root/'joint_readback_plan.json',dict(policy=read(approval)['policy'],output=str(root/'joint_readback')),exclusive=True)
    run_r('scripts/close_discount_joint_source.R',[REPO,root/'joint_readback_plan.json'],root/'joint_readback.log')
    registry=ref(root/'joint_readback/forecast_registry.rds')
    for row in c['qualified_joint']:
        path=Path(row['runtime'])
        out[(row['profile'],row['lambda'],row['origin'])]=dict(row,
            saved=dict(candidate=row['candidate'],origin=row['origin'],run_id=row['case_id'],record_dir=str(path/'results/compact')),
            preflight=ref(path/'preflight.json'),receipt=ref(path/'execution_receipt.json'),registry=registry)
    need(len(out)==153,'CONTINUATION_CATALOGUE_SCOPE')
    return out


def permitted_profiles(policy,blocks):
    excluded=policy.get('resolution',{}).get('excluded_profiles',[])
    return {k:v for k,v in profiles(blocks).items() if k not in excluded}


def persistent_cap_event(runtime):
    for path in runtime.glob('cases/*/native_progress.log'):
        with path.open('rb') as f:
            f.seek(0,2);f.seek(max(0,f.tell()-65536));tail=f.read().decode(errors='replace')
        rows=[dict(re.findall(r'(\w+)=([^ ]+)',line)) for line in tail.splitlines() if '[gamsig_progress]' in line][-3:]
        if len(rows)==3 and len({r.get('iter') for r in rows})==3 and all(
                int(r.get('iter',0))>=CAP_GUARD['minimum_iteration'] and int(r.get('cov_cap_clipped',0))>0 for r in rows):
            return dict(case_id=path.parent.name,trace_excerpt=rows,guard=CAP_GUARD)
    return None


def resolved_catalogue(root,approval,policy,structure):
    write(root/'status.json',dict(phase='READING_54_QUALIFIED_PREDECESSOR_RECORDS',updated_utc=timestamp(),new_fits_started=0))
    out=initial_catalogue(structure)
    plan=dict(policy=read(approval)['policy'],output=str(root/'source_readback'))
    write(root/'source_readback_plan.json',plan,exclusive=True)
    run_r('scripts/close_discount_resolved_source.R',[REPO,root/'source_readback_plan.json'],root/'source_readback.log')
    registry=ref(root/'source_readback/forecast_registry.rds')
    for row in policy['resolution']['qualified_cases']:
        path=Path(row['runtime']);out[(row['profile'],row['lambda'],row['origin'])]=dict(row,
            saved=dict(candidate=row['candidate'],origin=row['origin'],run_id=row['case_id'],record_dir=str(path/'results/compact')),
            forecast=row['forecast'],review=row['review'],preflight=ref(path/'preflight.json'),
            receipt=ref(path/'execution_receipt.json'),registry=registry)
    need(len(out)==75,'RESOLVED_CATALOGUE_SCOPE')
    return out


def validate(approval_path):
    a=read(approval_path);p=read(checked(a['policy'])['path'])
    need(a['kind']=='owner_discount_screen_approval_v1' and a['maximum_new_fits']==252 and
         a['bounded_fitting_authorized'] and a['saved_calibration_scoring_authorized'] and
         all(a.get(k) is False for k in DENIED),'EXACT_DISCOUNT_APPROVAL_REQUIRED')
    need(p['grid']==GRID and p['base']==BASE and p['screen_origins']==SCREEN and
         p['maximum_new_fits']==252 and p['lambda_grid']==[.97,.99,.995,.999] and
         p['parent_runtime']==str(PARENT) and p['stage_caps']==([0,0,12,30,36,30] if 'continuation' in p else [0,72,24,30,36,30] if 'resolution' in p else [60,72,24,30,36,30]) and
         p['pair_blocks']==[['T','D'],['T','S'],['Z','P'],['P','B']] and
         len(p['origins'])==21 and set(SCREEN)<=set(p['origins']),'DISCOUNT_POLICY_SCOPE_CHANGED')
    release=read(checked(p['source_release'])['path'])
    need(p['origins']==sorted(x['origin'] for x in release['origins'] if
        x['primary_input_eligible'] and x['planned_role']=='calibration'),'CALIBRATION_ROLE_CHANGED')
    if 'resolution' in p:
        need(p['resolution']==resolution_inventory() and a.get('reviewed_disposition_authorized') is True and
             a.get('maximum_additional_fits')==192,'EXACT_RESOLUTION_APPROVAL_REQUIRED')
    if 'continuation' in p:
        need(p['continuation']==continuation_inventory() and a.get('joint_disposition_authorized') is True and
             a.get('continuation_maximum_new_fits')==108,'EXACT_JOINT_CONTINUATION_REQUIRED')
    if 'verification_revision' in p:
        v=p['verification_revision'];release=read(checked(v['release'])['path']);checked(v['gauge'])
        need(a.get('verification_revision_authorized') is True and a.get('maximum_verification_followup_fits')==66 and
             v['maximum_additional_fits']==66 and v['prior_attempts']==184 and v['gauge']==release['gauge'] and
             release['origins']==p['origins'] and release['kind']=='approved_finalized_utc_calibration_verification_v2' and
             release['training_inputs_changed'] is False and release['assessment_outcomes_read'] is False and
             [x['date'] for x in release['changed_dates']]==['2021-12-13'],'EXACT_VERIFICATION_REVISION_REQUIRED')
        for key in ['calendar_manifest','joint_manifest','predecessor_policy']:checked(v[key])
    checked(p['candidate_menu'])
    for r in p['code']:checked(r)
    if 'batch_manifest' in a:
        m=read(checked(a['batch_manifest'])['path'])
        need(m['policy']==a['policy'] and m['maximum_new_fits']<=252 and
             len(m['cases'])<=m['maximum_new_fits'],'BATCH_SCOPE_CHANGED')
        for row in m['cases']:
            proposal=read(checked(row['proposal'])['path'])
            need(proposal==materialize(read(checked(p['inherited_template'])['path']),row,p['carry_in']),
                 'DISCOUNT_SCIENTIFIC_SETTINGS_CHANGED')
    return a,p


def healthy_resources(root):
    need(len(os.sched_getaffinity(0))>=4,'CPU_SLOTS')
    info=dict(x.split(':',1) for x in Path('/proc/meminfo').read_text().splitlines())
    need(int(info['MemAvailable'].split()[0])*1024>=32*1024**3,'MEMORY_RESERVE')
    need(shutil.disk_usage(root).free>=20*1024**3,'DISK_RESERVE')
    need(old.runner.single.retained_bytes(root)<20*1024**3,'GLOBAL_RETENTION_CAP')


def parent_ready():
    r=PARENT/'comparison_receipt.json'
    if r.exists():
        receipt=read(r)
        need(receipt['phase']=='COMPLETE_SCORED_PI_COMPARISON','PARENT_REVIEW_HOLD')
        report=read(checked(receipt['report'])['path']);checked(receipt['review'])
        need(report['cases_scored']==63 and report['forecast_files_unchanged'] and
             not report['future_assessment_outcomes_used'],'PARENT_SCORES_CHANGED')
        return True
    for r in [PARENT/'status.json',PARENT.parent/'status.json']:
        if r.exists():need('HOLD' not in read(r).get('phase',''),'PARENT_EXECUTION_HOLD')
    if (PARENT/'execution_receipt.json').exists():
        need(read(PARENT/'execution_receipt.json')['phase']==old.runner.SUCCESS,'PARENT_FIT_HOLD')
    need(old.runner.status(PARENT)['controller_alive'],'PARENT_CONTROLLER_DEAD')
    return False


def initial_catalogue(structure):
    out={}
    directory=PARENT/'comparison/closeout'
    for row in old.read_csv(directory/'case_registry.csv'):
        if row['candidate']!=f'N-M-T1-{structure}-L99':continue
        case=Path(row['record_dir']).parent.parent
        review=read(case/'results/review.json')
        source_case=read(case/'manifest.json')
        source_proposal=read(checked(source_case['proposal'])['path'])
        controls=source_proposal['effective_constants']
        actual={key:(controls['direct_regression']['discount'] if key=='direct_discount' else controls[key])
                for key in BASE}
        need(actual==BASE and controls['lambda']==.99 and
             controls['forecast_iw_c_factor']==1 and controls['forecast_iw_epsilon0']==365,
             'FINALIZED_BASELINE_CONTROLS_CHANGED')
        need(review['numerically_qualified'] and all(review['checks'].values()) and
             not review['warnings'] and review['forecast_replay_exact'] and review['forecast_finite'],
             'REUSE_NUMERICAL_HOLD')
        out[('BASE',.99,row['origin'])]=dict(profile='BASE',discounts=BASE,**{'lambda':.99},
            structure=structure,candidate=candidate_id('BASE',.99),origin=row['origin'],
            saved=dict(row),forecast=ref(Path(row['record_dir'])/'forecast.rds'),
            review=ref(case/'results/review.json'),preflight=ref(case/'preflight.json'),
            receipt=ref(case/'execution_receipt.json'),registry=ref(directory/'forecast_registry.rds'))
    need(len(out)==21,'BASELINE_REUSE_SCOPE')
    return out


def run_r(script,args,log,timeout=1800):
    env=os.environ.copy();env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
                                   R_ENVIRON_USER='/dev/null',R_PROFILE_USER='/dev/null')
    with log.open('x') as f:
        proc=subprocess.run(['Rscript','--vanilla',str(REPO/script),*map(str,args)],cwd=REPO,
            env=env,stdout=f,stderr=subprocess.STDOUT,timeout=timeout,preexec_fn=old.scoring.limits)
    need(proc.returncode==0,'READBACK_OR_SCORING_HOLD: '+str(log))


def stage(root,approval,structure,name,specs,origins,catalogue):
    a,policy=validate(approval);healthy_resources(root)
    directory=root/name;need(not directory.exists(),'PRESERVE_STAGE');directory.mkdir()
    template=read(checked(policy['inherited_template'])['path']);carry=read(checked(policy['carry_in'])['path'])
    extras=[policy['carry_in'],carry['daily'],carry['native'],carry['plan']]
    jobs=[];new=[]
    for profile,lam,discounts in specs:
        for origin in origins:
            key=(profile,lam,origin)
            if key in catalogue:
                row=copy.deepcopy(catalogue[key]);row.update(action='reuse_completed')
                jobs.append(row);continue
            row=dict(profile=profile,discounts=discounts,**{'lambda':lam},structure=structure,
                     origin=origin,candidate=candidate_id(profile,lam))
            row['case_id']=row['candidate']+'-'+origin
            path=directory/'cases'/row['case_id'];path.mkdir(parents=True)
            proposal=materialize(template,row,policy['carry_in'])
            write(path/'proposal.json',proposal,exclusive=True)
            row.update(runtime=str(path),proposal=ref(path/'proposal.json'),
                input_refs=old.runner.input_refs(template,origin)+extras,fit_claim=str(path/'fit_claim'))
            new.append(row);jobs.append(dict(row,action='proposed_new_fit'))
    expected=policy['stage_caps'][policy['stage_names'].index(name)]
    need(len(new)<=expected,'STAGE_FIT_CAP')
    started=sum(len(read(p)['cases']) for p in root.glob('*/manifest.json'))
    limit=policy.get('verification_revision',policy.get('continuation',policy.get('resolution',{}))).get('maximum_additional_fits',252)
    need(started+len(new)<=limit,'GLOBAL_FIT_CAP')
    manifest=dict(kind='approved_discount_batch_v1',policy=a['policy'],created_utc=timestamp(),
        git_revision=policy['git_revision'],code=policy['code'],cases=new,jobs=jobs,
        reused_count=len(jobs)-len(new),maximum_new_fits=len(new),maximum_workers=4,
        retained_MiB_batch=20480,controller_script='scripts/discount_screen.py',
        case_worker='scripts/run_discount_screen_case.R',origins=origins,
        repo=str(REPO),stage=name,structure=structure)
    # Separate immutable authorization avoids manifest/approval circular hashes.
    auth=dict(a)
    write(directory/'batch_authorization.json',auth,exclusive=True)
    manifest['approval']=ref(directory/'batch_authorization.json')
    write(directory/'manifest.json',manifest,exclusive=True)
    bound=dict(a,batch_manifest=ref(directory/'manifest.json'))
    write(directory/'validated_batch_approval.json',bound,exclusive=True)
    # Runner's approval can validate policy; worker additionally binds case to full manifest.
    for row in new:
        write(Path(row['runtime'])/'manifest.json',dict(kind='approved_discount_case_v1',
            case_id=row['case_id'],batch_manifest=ref(directory/'manifest.json'),
            approval=manifest['approval'],proposal=row['proposal'],input_refs=row['input_refs'],
            code=policy['code'],fit_claim=row['fit_claim'],git_revision=policy['git_revision']),exclusive=True)
    validate(directory/'validated_batch_approval.json')
    if new:
        with (directory/'controller.log').open('x') as f:
            child=subprocess.Popen([sys.executable,'-B',str(Path(__file__)),'control','--runtime',str(directory)],
                                  cwd=REPO,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
        write(directory/'launch.json',dict(controller_pid=child.pid,started_utc=timestamp()),exclusive=True)
        while child.poll() is None:
            if 'resolution' in policy:
                event=persistent_cap_event(directory)
                if event:
                    write(directory/'reviewed_live_cap_hold.json',dict(event=event,updated_utc=timestamp()),exclusive=True)
                    child.terminate();child.wait(timeout=90)
                    need(False,'PERSISTENT_COVARIANCE_CAP_HOLD: '+event['case_id'])
            status=read(directory/'status.json') if (directory/'status.json').exists() else {}
            write(root/'status.json',dict(phase='DRAINING_AFTER_NUMERICAL_HOLD' if status.get('hold_reason') else 'FITTING',
                hold_reason=status.get('hold_reason'),held_or_failed=status.get('held_or_failed',0),
                not_started=status.get('not_started',len(new)),stage=name,updated_utc=timestamp(),
                active_jobs=status.get('active_jobs',0),qualified_new=status.get('qualified_new',0),
                queued_new=status.get('queued_new',len(new)),new_fit_cap=policy.get('verification_revision',policy.get('continuation',policy.get('resolution',{}))).get('maximum_additional_fits',252),
                stage_cap=expected,stage_actual_new=len(new)))
            time.sleep(15)
        need(child.returncode==0 and read(directory/'execution_receipt.json')['phase']==old.runner.SUCCESS,
             'STAGE_NUMERICAL_HOLD: '+name)
    else:
        write(directory/'execution_receipt.json',dict(phase=old.runner.SUCCESS),exclusive=True)
    cp=dict(batch_manifest=ref(directory/'manifest.json'),code=policy['code'],output=str(directory/'closeout'))
    write(directory/'closeout_plan.json',cp,exclusive=True)
    write(root/'status.json',dict(phase='READBACK_AND_SCORING',stage=name,updated_utc=timestamp()))
    run_r('scripts/close_discount_screen.R',[REPO,directory/'closeout_plan.json'],directory/'closeout.log')
    oldplan=read(checked(policy['source_scoring_plan'])['path'])
    candidates=[candidate_id(prof,lam) for prof,lam,_ in specs]
    protocol=copy.deepcopy(oldplan['protocol']);protocol.update(reference=candidate_id('BASE',.99),
        tie_preference=candidates,maximum_nominees=2)
    plan=dict(oldplan,kind='bounded_discount_scoring_plan_v1',repo=str(REPO),approval=ref(approval),
        code=policy['code'],closeout_report=ref(directory/'closeout/report.json'),
        registry=ref(directory/'closeout/forecast_registry.rds'),origins=origins,
        expected_cases=len(jobs),protocol=protocol,policy=a['policy'],new_fits_authorized=False,
        assessment_scoring_authorized=False,forecast_regeneration_authorized=False)
    if 'verification_revision' in policy:
        v=policy['verification_revision'];plan.update(gauge=v['gauge'],verification_release=v['release'])
        plan['protocol']['verification_mask']='approved_finalized_utc_with_documented_revision_v2'
    scoring=directory/'scoring';scoring.mkdir()
    write(scoring/'plan.json',plan,exclusive=True);old.scoring.extract_observations(plan,scoring)
    run_r('scripts/score_discount_screen.R',[scoring,ref(scoring/'plan.json')['sha256']],scoring/'scoring.log',3600)
    report=read(scoring/'results/report.json')
    need(report['cases_scored']==len(jobs) and report['forecast_files_unchanged'] and
         not report['future_assessment_outcomes_used'],'SCORE_SCOPE_HOLD')
    for row in new:
        path=Path(row['runtime']);review=read(path/'results/review.json')
        need(review['numerically_qualified'] and all(review['checks'].values()) and not review['warnings'],
             'NEW_NUMERICAL_HOLD')
        catalogue[(row['profile'],row['lambda'],row['origin'])]=dict(row,
            saved=dict(candidate=row['candidate'],origin=row['origin'],run_id=row['case_id'],
                       record_dir=str(path/'results/compact')),
            forecast=ref(path/'results/compact/forecast.rds'),review=ref(path/'results/review.json'),
            preflight=ref(path/'preflight.json'),receipt=ref(path/'execution_receipt.json'),
            registry=ref(directory/'closeout/forecast_registry.rds'))
    scores={r['candidate']:float(r['objective']) for r in old.read_csv(scoring/'results/candidate_summary.csv')}
    write(directory/'stage_receipt.json',dict(phase='COMPLETE_SCORED',new_fits=len(new),
        reused=len(jobs)-len(new),scores=scores,report=ref(scoring/'results/report.json')),exclusive=True)
    return scores


def ordered(specs,scores):
    return sorted(specs,key=lambda x:(scores[candidate_id(x[0],x[1])],sum(x[2][k]!=BASE[k] for k in BASE),x[1],x[0]))


def coordinate(root):
    coordinator=read(root/'coordinator.json');approval=Path(coordinator['approval']['path'])
    _,p=validate(approval)
    with (root/'coordinate.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            while not parent_ready():
                need(dt.datetime.now(dt.timezone.utc)<dt.datetime.fromisoformat(p['wait_deadline_utc']),
                     'PARENT_WAIT_DEADLINE')
                write(root/'status.json',dict(phase='WAITING_FOR_PI_SCORED_REVIEW',updated_utc=timestamp(),new_fits=0))
                time.sleep(30)
            summary=old.read_csv(PARENT/'comparison/scoring/results/candidate_summary.csv')
            eligible=[r for r in summary if r['candidate'] in ['N-M-T1-PI-L99','N-M-T1-PAI-L99']]
            winner=min(eligible,key=lambda r:(float(r['objective']),0 if '-PI-' in r['candidate'] else 1))
            structure='PI' if '-PI-' in winner['candidate'] else 'PAI'
            write(root/'structure_decision.json',dict(structure=structure,rule='lowest full-calendar WIS; exact tie fewer predictors',
                parent_summary=ref(PARENT/'comparison/scoring/results/candidate_summary.csv'),winner=winner),exclusive=True)
            catalogue=(continuation_catalogue(root,approval,p,structure) if 'continuation' in p else
                       resolved_catalogue(root,approval,p,structure) if 'resolution' in p else initial_catalogue(structure))
            base=('BASE',.99,BASE)
            core=[base]+[(k,.99,d) for k,d in permitted_profiles(p,'TSD').items()]
            score=({r['candidate']:float(r['objective']) for r in old.read_csv(checked(p['continuation']['optional_scores'])['path'])}
                   if 'continuation' in p else stage(root,approval,structure,'01_core',core,SCREEN,catalogue))
            improving=[s for s in core[1:] if score[candidate_id(s[0],s[1])]<score[candidate_id('BASE',.99)]]
            if not improving:
                return complete(root,'No core discount candidate improved six-origin WIS; stop expansion.',catalogue)
            all_profiles=[base]+[(k,.99,d) for k,d in permitted_profiles(p,'TSDZPB').items()]
            if 'continuation' not in p:
                score=stage(root,approval,structure,'02_optional',all_profiles,SCREEN,catalogue)
            best={}
            for block in BLOCKS:
                choices=[s for s in all_profiles[1:] if s[0].startswith(block)]
                best[block]=min(choices,key=lambda x:(score[candidate_id(x[0],x[1])],-x[2][BLOCKS[block][0]]))
            joint=[]
            for left,right in p['pair_blocks']:
                d=copy.deepcopy(BASE)
                for block in (left,right):
                    for key in BLOCKS[block]:d[key]=best[block][2][key]
                joint.append(('J'+left+right,.99,d))
            joint=[s for s in joint if s[0] not in p.get('continuation',{}).get('excluded_profiles',[])]
            everything=all_profiles+joint
            score=stage(root,approval,structure,'03_pairs',everything,SCREEN,catalogue)
            top=ordered(everything[1:],score)[:2]
            calendar=stage(root,approval,structure,'04_calendar',[base]+top,p['origins'],catalogue)
            best_profile=ordered([base]+top,calendar)[0]
            finalists=[base] if best_profile[0]=='BASE' else [base,best_profile]
            lambda_specs=[(s[0],lam,s[2]) for s in finalists for lam in p['lambda_grid']]
            # BASE/.99 is always first for the existing scorer's reference/tie order.
            lambda_specs=[base]+[s for s in lambda_specs if not(s[0]=='BASE' and s[1]==.99)]
            scores=stage(root,approval,structure,'05_lambda',lambda_specs,SCREEN,catalogue)
            controls=[s for s in lambda_specs if s[1]==.99]
            threshold=min(scores[candidate_id(s[0],s[1])] for s in controls)
            serious=[s for s in lambda_specs if s[1]!=.99 and scores[candidate_id(s[0],s[1])]<threshold]
            top_lambda=ordered(serious,scores)[:2]
            if top_lambda:
                stage(root,approval,structure,'06_lambda_calendar',controls+top_lambda,p['origins'],catalogue)
            complete(root,'Finite Gaussian discount/lambda calibration complete; no assessment or family expansion.',catalogue)
        except Exception as exc:
            write(root/'status.json',dict(phase='HOLD_REQUIRES_REVIEW',reason=str(exc),updated_utc=timestamp()))
            raise


def complete(root,reason,catalogue):
    manifests=[read(x) for x in root.glob('*/manifest.json')]
    result=dict(phase='COMPLETE_FINITE_DISCOUNT_SCREEN',reason=reason,updated_utc=timestamp(),
        new_fits=sum(len(m['cases']) for m in manifests),maximum_new_fits=252,
        assessment_scoring_performed=False,article_changed=False,automatic_retry_performed=False)
    coordinator=read(root/'coordinator.json')
    policy=read(checked(read(checked(coordinator['approval'])['path'])['policy'])['path'])
    if 'resolution' in policy:
        result.update(maximum_new_fits=192,prior_attempts=58,qualified_source_reuses=54,
                      combined_attempts=58+result['new_fits'],combined_attempt_ceiling=250)
    if 'continuation' in policy:
        result.update(maximum_new_fits=108,prior_attempts=142,combined_attempts=142+result['new_fits'],
                      combined_attempt_ceiling=250,excluded_joint_profile='JTS')
    if 'verification_revision' in policy:
        result.update(maximum_new_fits=66,prior_attempts=184,combined_attempts=184+result['new_fits'],
                      verification_release=policy['verification_revision']['release'])
    write(root/'completion_receipt.json',result,exclusive=True);write(root/'status.json',result)
    lines=['# Discount/lambda calibration completion','',reason,'',
           f"Additional fits in this execution: {result['new_fits']} / {result['maximum_new_fits']} maximum.",'',
           'Calibration only. Finalists need AL/exAL confirmation and independent assessment.',
           'Raw NWM/GloFAS and persistence comparisons remain relevant; EMOS/climatology are pending.','']
    for stagepath in sorted(root.glob('*/stage_receipt.json')):
        r=read(stagepath);lines.extend(['## '+stagepath.parent.name,'',
            '| Candidate | WIS |','|---|---:|']+[f'| {k} | {v:.6f} |' for k,v in sorted(r['scores'].items(),key=lambda kv:kv[1])]+[''])
    (root/'final_review.md').write_text('\n'.join(lines))


def prepare(root,resolve=False,continuation=False):
    need(not root.exists(),'PRESERVE_DISCOUNT_PREPARATION');root.mkdir()
    prep=read(PREP);release=read(checked(prep['source_release'])['path'])
    code=old.runner.code_refs()+[ref(REPO/f) for f in ['scripts/discount_screen.py','scripts/run_discount_screen_case.R',
        'scripts/close_discount_screen.R','scripts/score_discount_screen.R','R/calibration/discount_screen_job.R',
        'scripts/overnight_calibration.py','scripts/score_gaussian_screen.py','scripts/close_discount_resolved_source.R',
        'scripts/close_discount_joint_source.R']]
    policy=dict(kind='finite_discount_screen_policy_v1',grid=GRID,base=BASE,screen_origins=SCREEN,
        origins=sorted(x['origin'] for x in release['origins'] if x['primary_input_eligible'] and x['planned_role']=='calibration'),
        source_release=prep['source_release'],inherited_template=prep['inherited_template'],carry_in=prep['carry_in'],
        source_scoring_plan=ref(ROOT/'parsimonious_execution_policy_20261219_r01/parent_readback_resolution/comparison/scoring/plan.json'),
        maximum_new_fits=252,lambda_grid=[.97,.99,.995,.999],parent_runtime=str(PARENT),
        pair_blocks=[['T','D'],['T','S'],['Z','P'],['P','B']],
        stage_names=['01_core','02_optional','03_pairs','04_calendar','05_lambda','06_lambda_calendar'],
        stage_caps=[60,72,24,30,36,30],code=code,
        git_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
        wait_deadline_utc=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=2)).isoformat())
    if resolve:
        policy['resolution']=resolution_inventory()
        policy['stage_caps']=[0,72,24,30,36,30]
    if continuation:
        need(resolve,'CONTINUATION_REQUIRES_RESOLUTION')
        policy['continuation']=continuation_inventory()
        policy['stage_caps']=[0,0,12,30,36,30]
    menu={name:dict(discounts=values,effective_discrepancy={k:values[k]*values['df_discrep']
              for k in ('df_t','df_s1','df_s2','df_s67')},
              innovation_ratios={k:(1-v)/v for k,v in values.items()})
          for name,values in {'BASE':BASE,**permitted_profiles(policy,'TSDZPB')}.items()}
    write(root/'candidate_menu.json',menu,exclusive=True)
    policy['candidate_menu']=ref(root/'candidate_menu.json')
    write(root/'policy.json',policy,exclusive=True)
    approval=dict(kind='owner_discount_screen_approval_v1',policy=ref(root/'policy.json'),maximum_new_fits=252,
        bounded_fitting_authorized=True,saved_calibration_scoring_authorized=True,
        approval_source='Explicit user instruction to implement and launch the finite staged plan in this conversation',
        approved_utc=timestamp(),**{k:False for k in DENIED})
    if resolve:
        approval.update(reviewed_disposition_authorized=True,maximum_additional_fits=192,
          approval_source='Explicit owner instruction to implement the reviewed numerical-disposition and saved-fit continuation plan')
    if continuation:
        approval.update(joint_disposition_authorized=True,continuation_maximum_new_fits=108,
            approval_source='Owner December 21 instruction IMPLEMENT IT ALL AND LAUNCH IT following reviewed JTS exclusion and finite continuation')
    write(root/'owner_approval.json',approval,exclusive=True);validate(root/'owner_approval.json')
    return ref(root/'owner_approval.json')


def schedule(root,approval):
    validate(approval);need(not root.exists(),'PRESERVE_DISCOUNT_EXECUTION')
    claim=root.parent/('discount_schedule_claim_'+read(approval)['policy']['sha256'][:20])
    need(not claim.exists(),'DISCOUNT_POLICY_ALREADY_SCHEDULED');claim.mkdir()
    write(claim/'claim.json',dict(runtime=str(root),approval=ref(approval)),exclusive=True)
    root.mkdir()
    write(root/'coordinator.json',dict(approval=ref(approval),created_utc=timestamp()),exclusive=True)
    with (root/'coordinator.log').open('x') as log:
        child=subprocess.Popen([sys.executable,'-B',str(Path(__file__)),'coordinate','--runtime',str(root)],
                               cwd=REPO,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    write(root/'launch.json',dict(pid=child.pid,started_utc=timestamp()),exclusive=True)
    return dict(pid=child.pid,runtime=str(root))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','prepare-resolution','prepare-continuation','schedule','coordinate','control','case-control','status'])
    parser.add_argument('--runtime',type=Path,required=True);parser.add_argument('--approval',type=Path)
    a=parser.parse_args()
    if a.action in ('prepare','prepare-resolution','prepare-continuation'):
        print(prepare(a.runtime,resolve=a.action!='prepare',continuation=a.action=='prepare-continuation'))
    elif a.action=='schedule':print(schedule(a.runtime,a.approval))
    elif a.action=='coordinate':coordinate(a.runtime)
    elif a.action in ('control','case-control'):
        (old.runner.control if a.action=='control' else old.runner.case_control)(a.runtime,validator=validate)
    else:
        status=read(a.runtime/'status.json') if (a.runtime/'status.json').exists() else {}
        status['stages']={p.parent.name:read(p) for p in a.runtime.glob('*/stage_receipt.json')}
        print(json.dumps(status,indent=2))

if __name__=='__main__':main()
