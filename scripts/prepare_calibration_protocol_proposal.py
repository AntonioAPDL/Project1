#!/usr/bin/env python3
"""Prepare finite calibration decisions after source adoption; never launch fits."""
import argparse
from pathlib import Path

from adopt_study_input_scope import validate as validate_source
from qualify_precalibration import checked, need, read, ref, write

REPO = Path(__file__).resolve().parents[1]
SCREEN = ['2021-01-23','2021-03-24','2021-05-23','2021-07-22','2021-09-20','2021-11-19']
FALSE = ['calibration_agreed','numeric_priors_selected','fitting_authorized',
         'full_history_fitting_authorized','selection_performed','article_changed']


def validate(p):
    need(p['kind']=='calibration_protocol_proposal_v1' and
         p['status']=='PROTOCOL_AND_PRIORS_REQUIRE_AGREEMENT' and p['executable'] is False and
         p['source_adopted'] is True and all(p[x] is False for x in FALSE), 'PROTOCOL_SCOPE_PROMOTED')
    checked(p['source_release']);source=validate_source(read(p['source_release']['path']))
    need(p['origin_register']==source['origins'] and p['screening_origins']==SCREEN and
         set(SCREEN)<=set(x['origin'] for x in source['origins']
            if x['primary_input_eligible'] and x['planned_role']=='calibration'), 'ORIGIN_SCOPE_CHANGED')
    for x in p['prior_review'].values():checked(x)
    report=read(p['prior_review']['report']['path'])
    need(report['status']=='COMPONENT_PRIOR_REVIEW_COMPLETE' and report['scenario_count']==189 and
         report['model_fits_started']==0 and report['numeric_priors_selected'] is False,
         'PRIOR_REVIEW_SCOPE_CHANGED')
    need(p['priors']['production_parameters'] is None and
         p['priors']['component_review_is_full_forecast_qualification'] is False and
         p['features']['P1']['available'] is False and p['baseline_dependencies']['new_study_emos_ready'] is False,
         'UNFINISHED_DEPENDENCY_PROMOTED')
    need(p['budget']==dict(p0_gaussian_screen_upper=18,p1_optional_additional_gaussian=18,
        quantile_confirmation_upper=168,two_complete_finalists_calibration_upper=1890,
        accepted_20_origin_assessment=900,counts_are_additive_quotas=False,queued_jobs=0),
        'FINITE_BUDGET_CHANGED')
    return p


def build(repo):
    source_ref=read(repo/'config/current_study_input_release.json')['release']
    checked(source_ref);source=validate_source(read(source_ref['path']))
    review=read(repo/'config/current_calibration_prior_review.json')
    p=dict(kind='calibration_protocol_proposal_v1',status='PROTOCOL_AND_PRIORS_REQUIRE_AGREEMENT',
      executable=False,source_adopted=True,**{x:False for x in FALSE},source_release=source_ref,
      prior_review={k:review[k] for k in ('manifest','report','summary','execution_receipt')},
      origin_register=source['origins'],screening_origins=SCREEN,
      history=dict(production_start='1993-01-01',prior_review_start='2010-01-01',
                   gauge_last_observed_target='T-1',information_deadline='T23:59:00Z'),
      features=dict(P0=dict(recipe='ppt_soil',available=True,selected=False),
        P1=dict(recipe='ppt_soil_antecedent',available=False,selected=False,antecedent_days=3,
          missing_precipitation_carry_in=['1992-12-29','1992-12-30','1992-12-31']),
        transform='log1p precipitation; physical soil; history-only zscore',climate_pc1=False),
      lambda_grid=[.95,.97,.99],transfer_parameterization='retain immediate coefficient; report induced long-run gain',
      priors=dict(production_parameters=None,existing_state_priors_changed=False,
        component_review_is_full_forecast_qualification=False,
        recommendation='Agree a family-aware residual-width interpretation before fixing scale/variance parameters; neither unit mean nor daily-change proxy is automatically adopted',
        daily_change_proxy_is_residual_noise_estimate=False,gaussian_U_scale_couples_state_prior=True,
        quantile_state_sd_uses='gauge for U; gauge and product history pooled for M'),
      discount_proposal=dict(direct_coefficient=1-1e-8,transfer_coefficient=1-1e-8,
        baseline_state=.9999,adaptive_state=.999,discrepancy_multiplier=1-1e-8,
        discrepancy_target_is_product=True,selected=False,
        justification='Hold both coefficient blocks near static; allow response memory through lambda and at most two coherent uncertainty profiles'),
      forecast_covariance=dict(c=1,epsilon_examples=[365,30],selected=False,
        scope='M only; family-specific IW degrees and precision conventions, never a day count'),
      scoring_proposal=dict(primary='final seven-quantile raw-discharge WIS',
        probabilities=[.05,.2,.35,.5,.65,.8,.95],lead_group_weights=[.5,.5],
        common_masks=True,empty_group='hold comparison',reference='explicit pooled baseline',
        practical_relative_gain=.02,numerical_tolerance_absolute=None,draw_count_example=2000,
        support_policy=None,quantile_convention='inverse-transform draws before type7 final quantiles',
        assessment_used_for_selection=False),
      seasonal_proposal=dict(wet_months=[11,12,1,2,3,4],
        rules=['pooled_A','pooled_B','wet_A_dry_B','wet_B_dry_A'],
        same_physical_structure=True,fallback='selected pooled rule',monthly_or_cutoff_tuning=False),
      finalist_allocation=dict(maximum_per_variant=2,
        if_structure_unresolved='Two structural finalists; retain pooled rules, no same-structure seasonal profile claim',
        if_structure_resolved='Two uncertainty profiles on one structure; cached seasonal comparison allowed',
        four_way_structure_by_profile_cross_product_authorized=False,
        gaussian_or_MT1_rankings_are_optimal_for_other_variants=False),
      baseline_dependencies=dict(new_study_emos_ready=False,
        existing_nwm_archive_reach=17684066,required_study_reach=17682474,
        original_article_baseline_preserved=True,
        existing_methodology='365-day lead-specific CRPS fitting; >=100 eligible cases per fit',
        required_changes=['gauge-matched native issued forecasts for calibration history',
          'UTC daily arithmetic physical aggregation and common gauge masks',
          'version-compatible histories and lead availability',
          'common new-study origins and issue-month seasonal labels'],
        prerequisite_for='new-study EMOS comparison before assessment; not the first Bayesian structure screen'),
      budget=dict(p0_gaussian_screen_upper=18,p1_optional_additional_gaussian=18,
        quantile_confirmation_upper=168,two_complete_finalists_calibration_upper=1890,
        accepted_20_origin_assessment=900,counts_are_additive_quotas=False,queued_jobs=0),
      execution_order=['Agree full protocol/prior controls and finite first-job budget',
        'Qualify accepted-release production handoff within approved Gaussian M-T1 screening job',
        'Confirm serious nominees in AL/exAL M-T1, all seven probabilities',
        'Compare at most two complete finalists per variant on all 21 calibration origins',
        'Freeze pooled/seasonal rule, then assess on accepted assessment inputs',
        'Review completed comparison before approving reference/article replacement'],
      no_new_general_diagnostic_queue=True)
    return validate(p)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();need(not args.output.exists(),'PRESERVE_PREVIOUS_PROTOCOL_PROPOSAL')
    p=build(REPO);args.output.parent.mkdir(parents=True,exist_ok=True);write(args.output,p,exclusive=True)
    print(p['status'])
