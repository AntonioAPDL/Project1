#!/usr/bin/env python3
"""Prepare the finite PI/.99 follow-up; never fit, score or launch workers."""
import argparse
import csv
import math
from pathlib import Path
import subprocess

import overnight_calibration as current
from qualify_precalibration import checked, need, read, ref, timestamp, write

REPO = Path(__file__).resolve().parents[1]
CANDIDATE = 'N-M-T1-PI-L99'


def prepare(output):
    pointer = read(REPO / 'config/current_overnight_calibration.json')
    parent = Path(pointer['runtime'])
    batch = read(parent / 'batch_proposal.json')
    report = read(checked(batch['source_report'])['path'])
    need(report['cases_scored'] == 72, 'INCOMPLETE_SCREEN')
    need(batch['nominees'] == ['N-M-T1-P0-L97', 'N-M-T1-PAI-L99'], 'CURRENT_SCOPE_CHANGED')
    release = read(checked(batch['source_release'])['path'])
    origins = sorted(x['origin'] for x in release['origins']
                     if x['primary_input_eligible'] and x['planned_role'] == 'calibration')
    need(origins == batch['origins'] and len(origins) == 21, 'CALIBRATION_ROLES_CHANGED')
    rows = current.read_csv(checked(batch['source_registry'])['path'])
    saved = {x['origin']: x for x in rows if x['candidate'] == CANDIDATE}
    need(sorted(saved) == sorted(batch['screen_origins']) and len(saved) == 6, 'REUSE_REGISTER_CHANGED')
    template = read(checked(batch['inherited_template'])['path'])
    checked(batch['carry_in'])
    need(not output.exists(), 'PRESERVE_EXISTING_PREPARATION')
    output.mkdir(parents=True)
    jobs = []
    for origin in origins:
        row = dict(case_id=f'{CANDIDATE}-{origin}', candidate=CANDIDATE, origin=origin,
                   structure='PI', recipe=current.screen.RECIPES['PI'][0], **{'lambda': .99})
        if origin in saved:
            directory = Path(saved[origin]['record_dir'])
            review_path = directory.parent.parent / 'results/review.json'
            review = read(review_path)
            need(review['numerically_qualified'] and all(review['checks'].values())
                 and review['forecast_replay_exact'] and review['forecast_finite'], 'REUSE_NUMERICAL_HOLD')
            row.update(action='reuse_completed', saved_row=saved[origin],
                       forecast=ref(directory / 'forecast.rds'), review=ref(review_path))
        else:
            path = output / 'case_proposals' / row['case_id']
            path.mkdir(parents=True)
            write(path / 'proposal.json', current.materialize(template, row, batch['carry_in']), exclusive=True)
            row.update(action='proposed_new_fit', proposal=ref(path / 'proposal.json'))
        jobs.append(row)
    need(sum(x['action'] == 'proposed_new_fit' for x in jobs) == 15, 'WRONG_FIT_COUNT')
    proposal = dict(kind='parsimonious_followup_preparation_v1', created_utc=timestamp(),
        state='PREPARED_NOT_AUTHORIZED_TO_FIT', candidate=CANDIDATE,
        source_batch=ref(parent / 'batch_proposal.json'), source_report=batch['source_report'],
        source_release=batch['source_release'], source_registry=batch['source_registry'],
        inherited_template=batch['inherited_template'], carry_in=batch['carry_in'],
        original_protocol=report['protocol'], jobs=jobs, new_count=15, reused_count=6,
        total_candidate_cases=21, common_comparison_cases=63,
        comparators=batch['nominees'], resources=dict(current.RESOURCES, retained_MiB_batch=1024),
        prerequisites=['Current 42-case comparison completes and is reviewed',
                       'Explicit approval of this additional 15-fit batch',
                       'Separate execution binding and changed-scope validation before launch'],
        batch_runner_ready=False, fitting_authorized=False, scoring_authorized=False,
        assessment_scoring_authorized=False, article_changes_authorized=False,
        automatic_retry_authorized=False, higher_lambda_authorized=False,
        final_selection_authorized=False, source_code=ref(Path(__file__)),
        git_revision=subprocess.check_output(['git','rev-parse','HEAD'], cwd=REPO,text=True).strip())
    write(output / 'proposal.json', proposal, exclusive=True)
    # R reconstruction checks settings/date/feature handoff only. No inputs are fitted.
    script = """source('R/calibration/first_gaussian_job.R');
source('R/calibration/calibration_completion_job.R');
x<-fg_read(commandArgs(TRUE)[1]); t<-fg_read(fg_checked(x$inherited_template)); n<-0L;
for(r in x$jobs)if(identical(r$action,'proposed_new_fit')) {
 p<-fg_read(fg_checked(r$proposal));stopifnot(identical(p,gcc_expected_case(t,r,x$carry_in))); n<-n+1L
};stopifnot(n==15L);cat('PASS_15_PROPOSAL_HANDOFFS_ZERO_FITS\\n')"""
    validation = subprocess.run(['Rscript','--vanilla','-e',script,str(output/'proposal.json')],
                                 cwd=REPO,capture_output=True,text=True,timeout=90)
    (output / 'handoff_validation.log').write_text(validation.stdout + validation.stderr)
    need(validation.returncode == 0, 'PROPOSAL_HANDOFF_FAILED')
    with (output/'persistence_interpretation.csv').open('x',newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['lambda','half_life_days','retention_28_days',
                'constant_input_gain_28_days','constant_input_equilibrium_gain'])
        writer.writeheader()
        for lam in (.99,.995,.999,.9995):
            writer.writerow({'lambda':lam,'half_life_days':math.log(.5)/math.log(lam),
              'retention_28_days':lam**28,'constant_input_gain_28_days':sum(lam**j for j in range(28)),
              'constant_input_equilibrium_gain':1/(1-lam)})
    status = read(parent/'completion/status.json')
    write(output/'preparation_receipt.json',dict(proposal=ref(output/'proposal.json'),
          validation=ref(output/'handoff_validation.log'),
          persistence_table=ref(output/'persistence_interpretation.csv'), model_fits_started=0,
          scoring_runs_started=0, background_workers_started=0,
          current_batch_snapshot_utc=timestamp(), current_batch_status=status,
          followup_requires_explicit_fitting_approval=True),exclusive=True)
    return ref(output/'preparation_receipt.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    print(prepare(args.output.resolve()))
