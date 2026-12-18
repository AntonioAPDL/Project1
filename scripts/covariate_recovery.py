#!/usr/bin/env python3
"""Execute the owner-approved 42-case recovery without changing scientific cases."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import covariate_screen as screen
import gaussian_screen as runner
from qualify_precalibration import checked, need, read, ref, write, timestamp

REPO=Path(__file__).resolve().parents[1]
PROPOSAL=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariate_screen_execution_20261218_r01/health_checks/20261218T184358Z/recovery_proposal.json')
ALLOWED_CHANGES={'scripts/first_gaussian_job.py','scripts/covariate_screen.py',
 'scripts/close_covariate_screen.R','R/calibration/covariate_screen_job.R'}


def validate(approval_path):
    a=read(approval_path)
    need(a.get('kind')=='owner_reviewed_covariate_recovery_approval_v1' and
      a.get('reviewed_recovery_authorized') is True and
      a.get('four_reviewed_restarts_authorized') is True and
      a.get('saved_calibration_scoring_authorized') is True and
      a.get('maximum_recovery_cases')==42 and a.get('maximum_reviewed_restarts')==4 and
      a.get('maximum_saved_forecasts')==72 and
      all(a.get(k) is False for k in screen.DENIED),'EXACT_RECOVERY_APPROVAL_REQUIRED')
    need(a['recovery_proposal']==ref(PROPOSAL),'WRONG_REVIEWED_RECOVERY')
    rp=read(checked(a['recovery_proposal'])['path'])
    old=read(checked(rp['original_manifest'])['path'])
    terminal=read(checked(rp['original_terminal_receipt'])['path'])
    need(terminal['phase']=='HOLD_REQUIRES_REVIEW' and terminal['qualified_new']==12 and
      terminal['held_or_failed']==4 and terminal['not_started']==38 and terminal['active_jobs']==0,
      'ORIGINAL_HOLD_CHANGED')
    need('controller_status.json.tmp' in terminal['hold_reason'],'UNREVIEWED_HOLD_CAUSE')
    for item in old['code']:checked(item)
    original_repo=Path(old['repo'])
    for item in old['code']:
        relative=Path(item['path']).relative_to(original_repo)
        current=REPO/relative
        need(current.is_file(),'MISSING_RECOVERY_CODE')
        if str(relative) not in ALLOWED_CHANGES:
            need(ref(current)['sha256']==item['sha256'],'UNREVIEWED_CODE_CHANGE: '+str(relative))
    original_approval=read(checked(rp['original_approval'])['path'])
    need(original_approval['kind']=='owner_covariate_screen_approval_v1' and
      original_approval['bounded_screen_fitting_authorized'] is True and
      original_approval['carry_in_scope_adopted'] is True and
      original_approval['saved_calibration_scoring_authorized'] is True and
      original_approval['maximum_new_fits']==54 and
      all(original_approval.get(k) is False for k in screen.DENIED),'ORIGINAL_AUTHORITY_CHANGED')
    p=read(checked(rp['original_proposal'])['path'])
    expected=screen.build()
    # Allow checkout relocation only; all native numerical bytes must match.
    need(len(expected['code'])==len(p['code']),'NATIVE_CODE_SCOPE_CHANGED')
    for item in p['code']:
        checked(item);relative=Path(item['path']).relative_to(original_repo)
        need(ref(REPO/relative)['sha256']==item['sha256'],'NATIVE_NUMERICAL_CODE_CHANGED')
    expected['code']=p['code'];need(expected==p,'ORIGINAL_SCIENTIFIC_PROPOSAL_CHANGED')
    original={x['case_id']:x for x in old['cases']}
    buckets=[rp['completed_new_to_preserve'],rp['interrupted_cases_to_restart_once'],rp['unstarted_cases_to_continue']]
    need([len(x) for x in buckets]==[12,4,38],'RECOVERY_COUNTS_CHANGED')
    ids=[x['case_id'] for b in buckets for x in b]
    need(len(set(ids))==54 and set(ids)==set(original),'RECOVERY_PARTITION_CHANGED')
    for row in rp['completed_new_to_preserve']:
        for key in ('proposal','receipt','review','forecast'):checked(row[key])
        need(row['proposal']==original[row['case_id']]['proposal'],'REUSED_CASE_PROPOSAL_CHANGED')
        e=read(row['receipt']['path']);v=read(row['review']['path'])
        need(e['phase']==runner.SUCCESS and v['numerically_qualified'] and
          all(v['checks'].values()) and v['forecast_replay_exact'] and v['forecast_finite'],
          'REUSED_CASE_NOT_QUALIFIED')
    for row in rp['interrupted_cases_to_restart_once']:
        e=read(checked(row['receipt'])['path']);old_case=original[row['case_id']]
        need(row['proposal']==old_case['proposal'] and e['phase']=='STOPPED_SIGNAL_15' and
          e['model_fits_started']==1 and e['exit_code']==-15 and
          not (Path(old_case['runtime'])/'results/review.json').exists(),'UNREVIEWED_RESTART')
    for row in rp['unstarted_cases_to_continue']:
        old_case=original[row['case_id']];checked(row['proposal'])
        need(row['proposal']==old_case['proposal'] and not Path(old_case['fit_claim']).exists() and
          not (Path(old_case['runtime'])/'execution_receipt.json').exists(),'UNSTARTED_CASE_ALREADY_ATTEMPTED')
    need(rp['resource_limits']==screen.RESOURCES,'RECOVERY_RESOURCES_CHANGED')
    return a,p


def launch(approval,runtime):
    a,p=validate(approval);rp=read(a['recovery_proposal']['path'])
    old=read(rp['original_manifest']['path']);old_cases={x['case_id']:x for x in old['cases']}
    claim=runtime.parent/('covariate_recovery_claim_'+a['recovery_proposal']['sha256'][:20])
    need(not runtime.exists() and not claim.exists(),'RECOVERY_ALREADY_CLAIMED')
    need(len(os.sched_getaffinity(0))>=4,'FOUR_CPU_SLOTS_UNAVAILABLE')
    mem=dict(x.split(':',1) for x in Path('/proc/meminfo').read_text().splitlines())
    need(int(mem['MemAvailable'].split()[0])*1024>=32*1024**3,'MEMORY_RESERVE_UNAVAILABLE')
    need(shutil.disk_usage(runtime.parent).free>=20*1024**3,'DISK_RESERVE')
    selected=rp['interrupted_cases_to_restart_once']+rp['unstarted_cases_to_continue']
    inputs={x['case_id']:old_cases[x['case_id']]['input_refs'] for x in selected}
    for item in {r['path']:r for refs in inputs.values() for r in refs}.values():checked(item)
    code=screen.code_refs()+[ref(Path(__file__))]
    claim.mkdir();runtime.mkdir()
    write(claim/'claim.json',dict(runtime=str(runtime),approval=ref(approval),started_utc=timestamp()),exclusive=True)
    cases=[]
    for row in selected:
        previous=old_cases[row['case_id']];path=runtime/'cases'/row['case_id'];path.mkdir(parents=True)
        cases.append(dict(case_id=row['case_id'],origin=previous['origin'],**{'lambda':previous['lambda']},
          runtime=str(path),proposal=previous['proposal'],input_refs=inputs[row['case_id']],
          fit_claim=str(path/'fit_claim'),original_case_manifest=ref(Path(previous['runtime'])/'manifest.json'),
          prior_attempt=row.get('receipt'),reviewed_restart=row.get('receipt') is not None))
    manifest=dict(kind='approved_covariate_recovery_manifest_v1',created_utc=timestamp(),repo=str(REPO),
      git_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
      approval=ref(approval),screen_proposal=rp['original_proposal'],recovery_proposal=a['recovery_proposal'],
      original_manifest=rp['original_manifest'],code=code,cases=cases,reused_count=30,
      maximum_new_fits=42,maximum_reviewed_restarts=4,maximum_workers=4,retained_MiB_batch=4096,
      controller_script='scripts/covariate_recovery.py',case_worker='scripts/run_covariate_screen_case.R',
      scoring_authorized=True,article_changes_authorized=False)
    write(runtime/'manifest.json',manifest,exclusive=True)
    for c in cases:
        write(Path(c['runtime'])/'manifest.json',dict(kind='approved_covariate_recovery_case_manifest_v1',
          case_id=c['case_id'],batch_manifest=ref(runtime/'manifest.json'),approval=manifest['approval'],
          proposal=c['proposal'],code=code,input_refs=c['input_refs'],fit_claim=c['fit_claim'],
          git_revision=manifest['git_revision'],original_case_manifest=c['original_case_manifest'],
          prior_attempt=c['prior_attempt'],reviewed_restart=c['reviewed_restart']),exclusive=True)
    with (runtime/'controller.log').open('x') as log:
        child=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'control',
          '--runtime',str(runtime)],cwd=REPO,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    write(runtime/'launch.json',dict(controller_pid=child.pid,started_utc=timestamp()),exclusive=True)
    return dict(runtime=str(runtime),controller_pid=child.pid,reused=30,reviewed_restarts=4,unstarted_continuations=38)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['launch','control','case-control','status','validate'])
    parser.add_argument('--runtime',type=Path);parser.add_argument('--approval',type=Path)
    args=parser.parse_args()
    if args.action=='validate':
        validate(args.approval.resolve());print('EXACT_RECOVERY_SCOPE_AND_SCIENTIFIC_PARITY_PASS');return
    runtime=args.runtime.resolve()
    if args.action=='launch':print(json.dumps(launch(args.approval.resolve(),runtime),indent=2))
    elif args.action=='case-control':runner.case_control(runtime,validator=validate)
    elif args.action=='status':
        s=runner.status(runtime)
        if (runtime/'comparison_status.json').exists():s['comparison']=read(runtime/'comparison_status.json')
        print(json.dumps(s,indent=2))
    else:
        runner.control(runtime,validator=validate)
        if read(runtime/'execution_receipt.json')['phase']==runner.SUCCESS:
            try:screen.finish(runtime,validator=validate)
            except Exception as e:
                write(runtime/'comparison_status.json',dict(phase='COMPARISON_HOLD',error=str(e),updated_utc=timestamp()))
                raise

if __name__=='__main__':main()
