#!/usr/bin/env python3
"""One bounded comparison of 18 saved Gaussian forecasts; never fit or redraw."""
import argparse
import csv
import datetime as dt
import fcntl
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys

from qualify_precalibration import checked, need, read, ref, write, timestamp

REPO = Path(__file__).resolve().parents[1]
ORIGINS = ['2021-01-23', '2021-03-24', '2021-05-23',
           '2021-07-22', '2021-09-20', '2021-11-19']
SOURCES = ['scripts/score_gaussian_screen.py', 'scripts/score_gaussian_screen.R',
           'scripts/qualify_precalibration.py', 'R/calibration/compact_outputs.R',
           'R/calibration/verification_scores.R', 'R/calibration/selection.R',
           'R/calibration/conditional_verification.R', 'R/calibration/gaussian_screen_scores.R']


def make_plan(repo):
    approval = ref(repo/'config/gaussian_screen_scoring_approval_20261218.json')
    a = read(approval['path'])
    need(a['saved_forecast_scoring_authorized'] and a['maximum_forecasts'] == 18 and
         a['maximum_calibration_origins'] == 6 and
         not any(a[k] for k in ['full_history_fitting_authorized',
            'forecast_regeneration_authorized', 'assessment_scoring_authorized',
            'article_changes_authorized', 'reference_replacement_authorized']), 'SCORING_SCOPE')
    cp = read(repo/'config/current_gaussian_screen_closeout.json')
    close = Path(cp['runtime'])
    receipt = ref(close/'execution_receipt.json')
    need(read(receipt['path'])['phase'] == 'READY_FOR_PROTOCOL_AGREEMENT_UNSCORED',
         'CLOSEOUT_NOT_COMPLETE')
    report = ref(close/'results/report.json'); r = read(report['path'])
    need(r['qualified_cases'] == 18 and len(r['cases']) == 18 and
         not r['verification_outcomes_read'], 'INCOMPLETE_SCREEN')
    source = read(repo/'config/current_study_input_release.json')['release']
    release = read(checked(source)['path'])
    roles = {x['origin']: x for x in release['origins']}
    need(all(roles[o]['planned_role'] == 'calibration' and
             roles[o]['primary_input_eligible'] for o in ORIGINS), 'NONCALIBRATION_ORIGIN')
    policy = release['bindings']['retrospective_history_policy']
    inputs = read(checked(policy)['path'])['input_release']
    gauge = read(checked(inputs)['path'])['gauge']; checked(gauge)
    files = {p.name: ref(p) for p in (close/'results').iterdir() if p.is_file()}
    with Path(files['case_registry.csv']['path']).open() as stream:
        rows = list(csv.DictReader(stream))
    expected = {(o, str(l)) for o in ORIGINS for l in (.95, .97, .99)}
    need(len(rows) == 18 and {(x['origin'], x['lambda']) for x in rows} == expected,
         'CHANGED_CASE_GRID')
    for case in r['cases']:
        need(case['qualified'] is True, 'NUMERICAL_HOLD')
        checked(case['forecast']); checked(case['review'])
    return dict(kind='bounded_gaussian_screen_scoring_plan_v1', created_utc=timestamp(),
        repo=str(repo), approval=approval, closeout_receipt=receipt, closeout_report=report,
        registry=files['forecast_registry.rds'], cases=files['case_registry.csv'],
        source_release=source, history_policy=policy, input_release=inputs, gauge=gauge,
        code=[ref(repo/p) for p in SOURCES], origins=ORIGINS,
        protocol=dict(primary='seven_final_quantile_WIS_raw_cms',
            probabilities=[.05,.2,.35,.5,.65,.8,.95], quantile_type=7,
            support='saved_clip_zero_no_change', origin_weights='equal', short_weight=.5,
            groups=['1_8','9_28'], empty_group='hold_entire_comparison',
            failure='hold_entire_comparison_no_favorable_subsets',
            verification_mask='adopted_gauge_observed_no_additional_outcome_filters',
            reference='N-M-T1-P0-L97', practical_relative_gain=.02,
            numerical_tolerance_absolute=1e-10,
            numerical_tolerance_is_Monte_Carlo_error_bound=False,
            tie_preference=['N-M-T1-P0-L97','N-M-T1-P0-L95','N-M-T1-P0-L99'],
            maximum_nominees=2, retain_reference=True, wet_months=[11,12,1,2,3,4],
            seasonal_parameter_selection=False, uncertainty_intervals=False,
            sensitivity=['leave_one_origin_out','first_and_second_1000_saved_draws'],
            sensitivity_scope='descriptive_not_confidence_intervals_or_new_candidates'),
        maximum_seconds=600, maximum_address_space_GiB=2, maximum_retained_MiB=16,
        disk_reserve_GiB=20, workers=1, new_fits_authorized=False,
        assessment_scoring_authorized=False, forecast_regeneration_authorized=False)


def extract_observations(plan, output):
    """Stream to the last screen target; export only declared calibration rows."""
    checked(plan['gauge'])
    revised_dates={}
    if 'verification_release' in plan:
        revision=read(checked(plan['verification_release'])['path'])
        need(revision['kind']=='approved_finalized_utc_calibration_verification_v2' and
             revision['gauge']==plan['gauge'] and not revision['training_inputs_changed'] and
             not revision['assessment_outcomes_read'] and set(plan['origins'])<=set(revision['origins']),
             'VERIFICATION_RELEASE_SCOPE')
        revised_dates={r['date']:r for r in revision['changed_dates']}
    wanted = {str(dt.date.fromisoformat(o)+dt.timedelta(days=h))
              for o in plan['origins'] for h in range(1,29)}
    found = {}; last = max(wanted); previous = ''
    with Path(plan['gauge']['path']).open(newline='') as stream:
        for row in csv.DictReader(stream):
            day = row['date']
            need(day > previous, 'UNSORTED_OR_DUPLICATE_GAUGE_DATE'); previous = day
            if day > last:
                break
            if day not in wanted:
                continue
            need(row['gauge_observed'] in ('TRUE','FALSE'), 'AMBIGUOUS_GAUGE_MASK')
            eligible = row['gauge_observed'] == 'TRUE'
            if eligible:
                import math
                value = float(row['gauge_cms'])
                need(math.isfinite(value) and value >= 0 and
                     row['numerically_complete'] == 'TRUE' and
                     (row['approved_unflagged_used_samples'] == 'TRUE' or
                      (day in revised_dates and row.get('approved_revised_used_samples')=='TRUE' and
                       float(row['gauge_cms'])==float(revised_dates[day]['new_cms']))) and
                     row['unavailable_reason'] == '', 'INVALID_ELIGIBLE_GAUGE')
            else:
                value = ''
                need(bool(row['unavailable_reason']), 'EXCLUDED_GAUGE_WITHOUT_REASON')
            found[day] = dict(target_date=day, observed_raw=value,
                eligible='TRUE' if eligible else 'FALSE',
                exclusion_reason='' if eligible else row['unavailable_reason'])
    need(set(found) == wanted, 'MISSING_CALIBRATION_TARGET_CALENDAR')
    directory = output/'observations'; directory.mkdir()
    refs = {}
    for origin in plan['origins']:
        path = directory/(origin+'.csv')
        with path.open('x', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=['target_date','observed_raw',
                                                       'eligible','exclusion_reason'])
            writer.writeheader()
            for h in range(1,29):
                writer.writerow(found[str(dt.date.fromisoformat(origin)+dt.timedelta(days=h))])
        refs[origin] = ref(path)
    write(output/'observations.json', refs, exclusive=True)
    return refs


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (2*1024**3, 2*1024**3))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))


def run(output, expected_plan_sha):
    need(ref(output/'plan.json')['sha256'] == expected_plan_sha, 'FROZEN_PLAN_CHANGED')
    plan = read(output/'plan.json')
    parsimonious = plan['kind'] == 'bounded_parsimonious_scoring_plan_v1'
    completion = plan['kind'] == 'bounded_gaussian_completion_scoring_plan_v1' or parsimonious
    permitted_origins = ORIGINS
    if completion:
        release = read(checked(plan['source_release'])['path'])
        permitted_origins = sorted(x['origin'] for x in release['origins']
            if x['primary_input_eligible'] and x['planned_role'] == 'calibration')
        allowed_counts = (63,) if parsimonious else (21, 42)
        need(len(permitted_origins) == 21 and plan['expected_cases'] in allowed_counts,
             'COMPLETION_SCORING_SCOPE')
        if parsimonious:
            from parsimonious_followup import validate
            _, proposal = validate(checked(plan['approval'])['path'])
            need(plan['execution_proposal'] == ref(checked(read(plan['approval']['path'])['batch_proposal'])['path'])
                 and plan['protocol'] == proposal['protocol'], 'PI_SCORING_APPROVAL_CHANGED')
    need(plan['origins'] == permitted_origins and plan['new_fits_authorized'] is False and
         plan['assessment_scoring_authorized'] is False and
         plan['forecast_regeneration_authorized'] is False, 'SCORING_SCOPE_CHANGED')
    with (output/'worker.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        need(not (output/'execution_receipt.json').exists(), 'PRESERVE_COMPLETED_SCORING')
        for item in [*plan['code'],plan['approval'],plan['closeout_receipt'],
                     plan['closeout_report'],plan['cases'],plan['registry'],plan['source_release'],
                     plan['history_policy'],plan['input_release']]:
            checked(item)
        need(shutil.disk_usage(output).free >= plan['disk_reserve_GiB']*1024**3,'DISK_RESERVE')
        write(output/'status.json', dict(phase='SCORING_SAVED_CALIBRATION_FORECASTS',
              updated_utc=timestamp(),new_fits_started=0))
        extract_observations(plan, output)
        need(ref(output/'plan.json')['sha256'] == expected_plan_sha, 'FROZEN_PLAN_CHANGED')
        env = os.environ.copy(); env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',
            MKL_NUM_THREADS='1',R_ENVIRON_USER='/dev/null',R_PROFILE_USER='/dev/null',TMPDIR=str(output))
        with (output/'scoring.log').open('x') as log:
            result = subprocess.run(['Rscript','--vanilla',str(REPO/'scripts/score_gaussian_screen.R'),
                str(output),expected_plan_sha], cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT,
                timeout=plan['maximum_seconds'], preexec_fn=limits)
        need(result.returncode == 0,'SCORING_READBACK_FAILED')
        report = read(output/'results/report.json')
        retained = sum(p.stat().st_size for p in output.rglob('*') if p.is_file())
        need(retained <= plan['maximum_retained_MiB']*1024**2,'RETENTION_CAP')
        final = dict(phase='COMPLETE_SCORED_PROVISIONAL_NOMINATION',updated_utc=timestamp(),
            cases_scored=report['cases_scored'], report=ref(output/'results/report.json'),
            retained_bytes=retained, new_fits_started=0, assessment_scoring_performed=False,
            forecast_regenerations=0, article_changed=False)
        write(output/'execution_receipt.json',dict(kind='bounded_gaussian_scoring_receipt_v1',
            plan=ref(output/'plan.json'),**final),exclusive=True)
        write(output/'status.json',final)


def launch(output):
    need(not output.exists(),'PRESERVE_EXISTING_SCORING')
    plan = make_plan(REPO); output.mkdir()
    # Freeze the entire protocol and code before extracting any target outcomes.
    write(output/'plan.json',plan,exclusive=True)
    with (output/'controller.log').open('x') as log:
        child = subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'run',
            '--output',str(output),'--expected-plan-sha',ref(output/'plan.json')['sha256']],
            cwd=REPO,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    write(output/'launch.json',dict(pid=child.pid,started_utc=timestamp(),
        plan=ref(output/'plan.json')),exclusive=True)
    return dict(runtime=str(output),pid=child.pid,maximum_forecasts=18,new_fits_started=0)


def status(output):
    value = read(output/'status.json') if (output/'status.json').exists() else dict(phase='STARTING')
    pid = read(output/'launch.json')['pid']
    try:
        alive = str(output).encode() in (Path('/proc')/str(pid)/'cmdline').read_bytes()
    except FileNotFoundError:
        alive = False
    value['worker_alive'] = alive
    if value['phase'] in ('STARTING','SCORING_SAVED_CALIBRATION_FORECASTS') and not alive:
        value['phase'] = 'STALE_SCORING_REQUIRES_REVIEW'
    return value


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['launch','run','status'])
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--expected-plan-sha')
    args = parser.parse_args(); output = args.output.resolve()
    try:
        result = launch(output) if args.action == 'launch' else status(output) if args.action == 'status' else run(output,args.expected_plan_sha)
        if result is not None:
            import json
            print(json.dumps(result,indent=2))
    except Exception as exc:
        if args.action == 'run':
            write(output/'status.json',dict(phase='SCORING_HOLD_REQUIRES_REVIEW',
                updated_utc=timestamp(),error=str(exc),new_fits_started=0))
        raise
