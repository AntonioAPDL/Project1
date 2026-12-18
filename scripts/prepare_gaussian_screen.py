#!/usr/bin/env python3
"""Derive a finite, unapproved Gaussian screen from the completed exact job.

This command has no fitting, scoring, network or background-launch path. It
reads retained receipts and the adopted origin register, not outcome arrays.
"""
import argparse
import copy
from datetime import date
from pathlib import Path

from qualify_precalibration import checked, need, read, ref, write
from prepare_calibration_protocol_proposal import SCREEN

REPO = Path(__file__).resolve().parents[1]
LAMBDAS = [.95, .97, .99]


def materialize(template, row):
    """Complete one proposed case; all non-origin/lambda controls are inherited."""
    need(row['origin'] in SCREEN and row['lambda'] in LAMBDAS, 'CASE_OUTSIDE_SCREEN')
    case = copy.deepcopy(template)
    case['kind'] = 'gaussian_screen_case_proposal_v1'
    case['origin'] = row['origin']
    case['expected_state_dates'] = (date.fromisoformat(row['origin']) - date(1993, 1, 1)).days + 1
    # This is the permitted gauge information boundary, not a claim that every
    # date at that boundary has an eligible gauge observation.
    case.pop('gauge_last_observed_date')
    case['gauge_information_rule'] = 'eligible observed targets <= T-1; retain shared quality masks'
    case['effective_constants']['lambda'] = row['lambda']
    case['requested_environment']['NDLM_LAMBDA'] = str(row['lambda'])
    case['required_after_approval'] = 'Bind case-specific source inputs and approval; qualify once; stop on hold'
    return case


def build(repo):
    execution = read(repo/'config/current_first_gaussian_execution.json')
    need(execution['status'] == 'COMPLETE_QUALIFIED_UNSCORED' and
         execution['completed_fits'] == 1 and execution['active_fits'] == 0 and
         execution['remaining_approved_fits'] == 0, 'FIRST_JOB_NOT_CLOSED')
    receipt = read(checked(execution['execution_receipt'])['path'])
    report = read(checked(execution['numerical_review'])['path'])
    independent = read(checked(execution['independent_completed_readback'])['path'])
    manifest = read(checked(receipt['manifest'])['path'])
    template = read(checked(manifest['proposal'])['path'])
    forecast = checked(report['forecast_ref'])
    need(receipt['phase'] == 'COMPLETE_QUALIFIED_UNSCORED' and receipt['exit_code'] == 0 and
         report['numerically_qualified'] is True and all(report['checks'].values()) and
         report['forecast_replay_exact'] is True and independent['status'] == 'PASS' and
         independent['forecast'] == forecast and independent['scores_absent'] is True and
         independent['verification_absent'] is True and independent['numerical_review'] ==
         execution['numerical_review'] and independent['execution_receipt'] == execution['execution_receipt'],
         'FIRST_JOB_REUSE_EVIDENCE_CHANGED')
    checked(manifest['approval']);checked(report['proposal']);checked(report['approval'])
    need(report['proposal'] == manifest['proposal'] and report['approval'] == manifest['approval'],
         'FIRST_JOB_BINDINGS_DIFFER')
    checked(template['adopted_input_pointer'])
    source_ref = read(repo/'config/current_study_input_release.json')['release']
    source = read(checked(source_ref)['path'])
    need(source_ref == template['source_release'] and source['source_adopted'] is True,
         'ADOPTED_SOURCE_SCOPE_CHANGED')
    eligible = {r['origin'] for r in source['origins']
                if r['primary_input_eligible'] and r['planned_role'] == 'calibration'}
    need(set(SCREEN) <= eligible and len(eligible) == 21, 'SCREEN_CALENDAR_CHANGED')
    # Unchanged native/model/consumer code is required for the reuse proposal.
    frozen_repo = Path(template['adopted_input_pointer']['path']).parents[1]
    for item in template['code']:
        checked(item)
        current = repo / Path(item['path']).relative_to(frozen_repo)
        need(ref(current)['sha256'] == item['sha256'], 'INHERITED_MODEL_CODE_CHANGED')
    jobs = []
    for origin in SCREEN:
        for lam in LAMBDAS:
            reuse = origin == template['origin'] and lam == template['effective_constants']['lambda']
            jobs.append(dict(case_id=f'N-M-T1-P0-L{int(lam*100):02d}-{origin}',
                origin=origin, variant='N-M-T1', lambda_=lam,
                action='reuse_completed' if reuse else 'proposed_new_fit'))
    for job in jobs:
        job['lambda'] = job.pop('lambda_')
    seconds = receipt['elapsed_seconds']
    return dict(kind='gaussian_p0_screen_proposal_v1',
        status='BATCH_SETTINGS_AND_FITTING_APPROVAL_REQUIRED', executable=False,
        fitting_authorized=False, calibration_selection_authorized=False,
        assessment_authorized=False, reference_replacement_authorized=False,
        source_release=source_ref, screening_origins=SCREEN, lambda_grid=LAMBDAS,
        inherited_template=manifest['proposal'],
        reuse=dict(execution_receipt=execution['execution_receipt'],
            numerical_review=execution['numerical_review'],
            independent_readback=execution['independent_completed_readback'],
            forecast=forecast, record_dir=str(Path(forecast['path']).parent),
            original_run_id=Path(execution['runtime']).name,
            numerical_policy_unchanged=True, original_record_modified=False),
        jobs=jobs, counts=dict(cases=18, reusable=1, proposed_new_fits=17,
            active=0, queued=0, approved_new_fits=0),
        fixed_controls=dict(history_start='1993-01-01', input_recipe='ppt_soil',
            variant='N-M-T1', residual_reference_width=.5, c=1, epsilon=365,
            state_discount=.9999, coefficient_discount=1-1e-8,
            min_iterations=50, max_iterations=500, forecast_draws=2000,
            support_policy='clip_zero', parameterization='immediate transfer coefficient',
            comment='All remaining values and actual native controls inherit the bound template'),
        proposed_resources=dict(local_workers=4, numerical_threads_per_worker=1,
            address_space_GiB_per_worker=8, wall_seconds_per_job=28800,
            retained_MiB_per_job=64, retained_MiB_batch=1280,
            free_space_reserve_GiB=20, automatic_retries=0,
            on_hold='stop dispatching; let unaffected in-flight jobs finish; review evidence',
            remote_workers=0, remote_reason='local capacity suffices; avoid new transfer/queue dependencies'),
        measured_cost=dict(reference_wall_seconds=seconds,
            conditional_serial_hours=17*seconds/3600,
            conditional_five_wave_hours=5*seconds/3600,
            estimate_is_guaranteed_ETA=False),
        next_boundaries=dict(score_only_after_protocol_agreement=True,
            needs_new_case_scoped_input_bindings=True,
            needs_batch_runner_and_exact_approval=True,
            AL_exAL_authorized=False, numerical_minimum20_adopted=False,
            seasonal_selection_performed=False, verification_outcomes_read=False),
        producer_contract=dict(scientific_settings_separate_from_execution_authorization=True,
            uncertainty_profile_must_be_structured_for_seasonal_rules=True,
            first_job_is_not_relabelled_as_a_seasonal_profile=True,
            numerical_review_ref='explicit hash-bound per-row reference for the completed first fit'),
        code=[ref(repo/'scripts/prepare_gaussian_screen.py'), ref(repo/'R/calibration/selection.R')])


def validate(proposal, repo):
    need(proposal == build(repo), 'SCREEN_PROPOSAL_OR_DEPENDENCY_CHANGED')
    return proposal


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    need(not args.output.exists(), 'PRESERVE_PREVIOUS_SCREEN_PROPOSAL')
    proposal = build(REPO)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write(args.output, proposal, exclusive=True)
    print(proposal['status'])
