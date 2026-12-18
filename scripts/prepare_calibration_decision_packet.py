#!/usr/bin/env python3
"""Build an offline, non-executable protocol proposal from existing evidence."""
import argparse
from collections import Counter
from datetime import date, timedelta
import json
import math
from pathlib import Path

from qualify_precalibration import checked, need, read, ref, write

REPO = Path(__file__).resolve().parents[1]
LATER_GLOFAS = ('2022-01-03','2022-03-04','2022-03-19','2022-04-03')
PROBS = [.05,.20,.35,.50,.65,.80,.95]
ROLES = dict(calibration=21,separation=3,assessment=23,illustration=4)
FALSE_FLAGS = ('source_adopted','calibration_agreed','fitting_authorized',
               'full_history_fitting_authorized','reference_replacement','article_changed',
               'forecast_outcomes_read','selection_performed','fit_queue_created')


def role(origin):
    d=date.fromisoformat(origin);start=date(2021,1,23)
    if (d-start).days%15: return 'illustration'
    if d<=date(2021,11,19):return 'calibration'
    if d<date(2022,1,18):return 'separation'
    return 'assessment'


def season(origin):
    return 'wet' if date.fromisoformat(origin).month in (11,12,1,2,3,4) else 'dry'


def calendar_rows(origins, versions):
    need(len(origins)==51 and len(set(origins))==51,'REQUIRE_EXISTING_51_ORIGIN_CATALOGUE')
    rows=[dict(origin=o,role=role(o),season=season(o),nwm_calendar_version=versions[o],
        proposed_primary_included=o not in LATER_GLOFAS,
        proposed_exclusion_reason='later_GloFAS_archive_generation_unresolved' if o in LATER_GLOFAS else '',
        source_accepted=False) for o in sorted(origins)]
    need(dict(Counter(x['role'] for x in rows))==ROLES,'REGISTERED_CALENDAR_CHANGED')
    need(all(o in origins for o in LATER_GLOFAS),'EXCLUSION_NOT_IN_CATALOGUE')
    return rows


def summarize(rows):
    active=[x for x in rows if x['proposed_primary_included']]
    calibration=[x for x in active if x['role']=='calibration']
    assessment=[x for x in active if x['role']=='assessment']
    targets=[str(date.fromisoformat(x['origin'])+timedelta(days=h)) for x in calibration for h in range(1,29)]
    return dict(catalogue_role_counts=dict(Counter(x['role'] for x in rows)),
        proposed_primary_role_counts=dict(Counter(x['role'] for x in active)),
        calibration_season_counts=dict(Counter(x['season'] for x in calibration)),
        proposed_assessment_season_counts=dict(Counter(x['season'] for x in assessment)),
        calibration_season_version_counts=dict(Counter(x['season']+'/'+x['nwm_calendar_version'] for x in calibration)),
        calibration_target_occurrences=len(targets),calibration_distinct_target_dates=len(set(targets)),
        distinct_dates_are_independent_events=False,
        assessment_constituents_all_23=23*45,
        assessment_constituents_proposed_primary=len(assessment)*45,
        proposed_30_day_assessment_origins=[x['origin'] for x in assessment
            if (date.fromisoformat(x['origin'])-date(2022,1,18)).days%30==0],
        proposed_30_day_assessment_constituents=sum(
            (date.fromisoformat(x['origin'])-date(2022,1,18)).days%30==0 for x in assessment)*45,
        constituents_per_complete_model_origin=45,
        screen_gaussian_upper_count=2*3*6,screen_quantile_upper_count=2*2*7*6,
        calibration_two_finalists_upper_count=2*len(calibration)*45,
        counts_are_launch_permissions=False)


def prior_implications():
    """Analytical implications only; no data, simulation, or preferred prior."""
    return dict(status='ANALYTICAL_REVIEW_NOT_PRIOR_PREDICTIVE_VALIDATION',
        transfer=[dict(lambda_value=x,zero_input_half_life_days=math.log(.5)/math.log(x),
            constant_input_gain_per_unit_immediate_coefficient=1/(1-x)) for x in (.95,.97,.99)],
        covariance=[dict(epsilon=e,kappa=e+1,illustrative_active_dimension=d,
            mean_anchor_weight=e/(e+1),state_covariance_to_mean_ratio=(e+1)/(d+1+e+1))
            for e in (365,30) for d in (1,3,30)],
        dimensions_are_illustrations_not_verified_route_dimensions=True,
        epsilon_is_observed_independent_day_count=False,
        matched_numeric_priors_imply_matched_physical_priors=False,
        prior_predictive_simulations_performed=False)


def execution_sequence():
    return [dict(stage='structure_nomination',first_variant='N-M-T1',probability=None,
        condition='After explicit full-history screening approval if structure nomination remains open',
        counts_toward='actual Gaussian screening candidate'),
      dict(stage='first_quantile_candidate',first_variant='exAL-M-T1',probability=.95,
        condition='After structure/profile agreement and explicit full-history quantile-job approval',
        counts_toward='actual quantile screening or calibration candidate'),
      dict(stage='remaining_routes',first_variant=None,probability=None,
        condition='Introduce each route at its first approved actual candidate use; complete 45 constituents when full comparison is reached',
        counts_toward='same immutable candidate identities; no redundant pilot queue')]


def validate(packet):
    need(packet['kind']=='calibration_decision_packet_proposal_v2' and
         packet['status']=='PROPOSAL_REQUIRES_AGREEMENT' and packet['executable'] is False,
         'PACKET_MUST_REMAIN_NON_EXECUTABLE_PROPOSAL')
    need(all(packet[k] is False for k in FALSE_FLAGS),'PROPOSAL_SCOPE_PROMOTED')
    need(packet['approved_decisions']==[],'NO_NEW_SCIENTIFIC_AGREEMENT_RECORDED')
    rows=packet['origins'];need(len(rows)==51 and len({x['origin'] for x in rows})==51,'ORIGIN_CATALOGUE_CHANGED')
    for row in rows:
        need(row['role']==role(row['origin']) and row['season']==season(row['origin']) and
             row['source_accepted'] is False,'ORIGIN_ROLE_OR_ACCEPTANCE_CHANGED')
        need(row['proposed_primary_included']==(row['origin'] not in LATER_GLOFAS),'PROPOSED_EXCLUSION_CHANGED')
    need(packet['calendar_summary']==summarize(rows),'CALENDAR_OR_BUDGET_ARITHMETIC_CHANGED')
    need(packet['analytical_prior_implications']==prior_implications(),'PRIOR_IMPLICATIONS_CHANGED')
    need(packet['first_batch_proposal']['sequence']==execution_sequence() and
        packet['first_batch_proposal']['all_45_required_before_structure_nomination'] is False,
        'FIRST_JOB_SEQUENCE_CHANGED')
    need(packet['candidate_proposals']['probabilities']==PROBS,'SCORING_GRID_CHANGED')
    need(packet['common_design']['history_start']=='1993-01-01' and
        packet['common_design']['information_deadline']=='T23:59:00Z' and
        packet['first_batch_proposal']['history_rows']==(date(2021,1,23)-date(1993,1,1)).days+1,
        'COMMON_DESIGN_CHANGED')
    need(packet['weather_transition']['concurrent_overlap_present'] is False and
        packet['weather_transition']['bias_mapping_estimated'] is False,'UNSUPPORTED_SOURCE_MAPPING')
    need(all(x['status']=='PROPOSED_REQUIRES_AGREEMENT' for x in packet['source_dispositions']),
        'SOURCE_ASSUMPTION_SILENTLY_ADOPTED')
    need(packet['background_execution']['started'] is False and
        packet['background_execution']['production_queue_enabled'] is False and
        packet['prior_review_requirements']['completed'] is False and
        packet['first_batch_proposal']['full_history_job_authorized'] is False and
        packet['production_handoff_requirements']['enabled'] is False and
        packet['production_handoff_requirements']['kernel_guards_changed'] is False and
        packet['production_handoff_requirements']['forecast_draw_count_selected'] is False and
        all(p['selected'] is False for p in packet['candidate_proposals']['prior_examples'].values()),
        'UNPERFORMED_WORK_PROMOTED')
    return packet


def build(repo):
    pointer=read(repo/'config/current_input_preparation.json')
    checked(pointer['numerical_release']);release=read(pointer['numerical_release']['path'])
    need(release['origin_count']==51 and release['source_adopted'] is False,'WRONG_INPUT_RELEASE')
    versions=read(repo/'docs/model_audit/nwm_operational_reply_20261214.json')['expected_calendar_version_by_origin']
    rows=calendar_rows(release['origins'],versions)
    checked(release['weather_transition']);transition=read(release['weather_transition']['path'])
    need(transition['overlap_calibration_performed'] is False and transition['automatic_rescaling_performed'] is False,
         'TRANSITION_EVIDENCE_CHANGED')
    closeout=read(repo/'config/current_covariance_real_diagnostic.json')['report_closeout'];checked(closeout)
    provenance=read(closeout['path']);checked(provenance['decision'])
    need(read(provenance['decision']['path'])['numerical_screen_passed'] is True,'NUMERICAL_STAGE_NOT_CLOSED')
    local_sources=['docs/model_audit/retrospective_history_preparation_20261217.md',
        'docs/model_audit/nwm_cached_version_correspondence_20261210.md',
        'docs/model_audit/nwm_published_crosswalk_qualification_20261210.md',
        'docs/model_audit/nwm_operational_reply_20261214.json',
        'docs/model_audit/public_source_evidence_review_20261214.json',
        'config/retrospective_training_history_policy.json','config/glofas_spatial_input_preparation.json',
        'R/calibration/selection.R','R/calibration/verification_scores.R',
        'docs/model_audit/current_calibration_planning.md',
        'docs/model_audit/calibration_preparation_closeout_20261217.md',
        'scripts/prepare_calibration_decision_packet.py']
    source_dispositions=[
      dict(id='nwm_crosswalk',status='PROPOSED_REQUIRES_AGREEMENT',
        recommendation='Retain selected fixed reach 17682474 across the verified native files as a gauge-related predictor; explicitly state cross-version association inference outside the published v2.1.6 crosswalk scope.',
        evidence_does_not_establish='Unchanged operational routing geometry at every historical version',
        alternative='Require additional version-specific evidence or restrict versions and redesign the calibration calendar'),
      dict(id='glofas_later_generations',status='PROPOSED_REQUIRES_AGREEMENT',
        recommendation='Set aside the four named origins from the initial primary study; preserve them and their prepared data.',
        proposed_excluded_origins=list(LATER_GLOFAS),
        alternative='Retain only after a reviewed unchanged-issued-values/source-edition interpretation'),
      dict(id='gefs_public_stream',status='PROPOSED_REQUIRES_AGREEMENT',
        recommendation='Use the documented public-stream reconstruction inference, native generation evidence and existing February historical exception; retain mean/control and physical operators.',
        evidence_does_not_establish='Exact historical first-publication timestamps, all archive ACLs or independent participation of every member'),
      dict(id='weather_transition',status='PROPOSED_REQUIRES_AGREEMENT',
        recommendation='Declare the retained raw history as a heterogeneous-source predictor, with no inferred bias correction or physical-process equality.',
        alternative='Authorize a bounded same-date diagnostic overlap before adopting a mapping; current before/after windows cannot identify one')]
    packet=dict(kind='calibration_decision_packet_proposal_v2',status='PROPOSAL_REQUIRES_AGREEMENT',
      executable=False,approved_decisions=[],**{k:False for k in FALSE_FLAGS},
      evidence=[pointer['numerical_release'],release['weather_transition'],closeout,
        *[ref(repo/p) for p in local_sources]],
      common_design=dict(history_start='1993-01-01',information_deadline='T23:59:00Z',gauge_training_last_target='T-1',
        nwm_reach=17682474,glofas_cell=[37.05,-122.15],forecast_weather='physical_mean_control_GEFS_previous_day_00UTC',
        direct_regression_and_transfer=True,nwm_horizon=8,extended_horizon=28,climate_pc1=False),
      source_dispositions=source_dispositions,origins=rows,calendar_summary=summarize(rows),
      weather_transition=dict(join_date=transition['join_date'],concurrent_overlap_present=False,
        bias_mapping_estimated=False,automatic_rescaling=False,
        soil_boundary_difference_m3_m3=transition['soil_one_day_difference_m3_m3'],
        boundary_difference_is_source_bias_estimate=False),
      candidate_proposals=dict(probabilities=PROBS,
        structures=[dict(id='P0',recipe='ppt_soil',precip_transform='log1p',scaling='zscore',
                         antecedent_days=None,extra_input_dependency=None),
                    dict(id='P1',recipe='ppt_soil_antecedent',precip_transform='log1p',scaling='zscore',
                         antecedent_days=3,extra_input_dependency='1992-12-29 through 1992-12-31 precipitation carry-in must be evidenced before use')],
        lambda_grid=[dict(value=x,zero_input_half_life_days=math.log(.5)/math.log(x)) for x in (.95,.97,.99)],
        direct_prior_variance=.7,direct_discount=1-1e-8,
        state_discount_profiles=[dict(id='near_static',value=.9999),dict(id='adaptive',value=.999)],
        quantile_multivariate_covariance_profiles=[dict(id='strong_anchor',c=1,epsilon=365,anchor_weight=365/366),
          dict(id='less_strong_anchor',c=1,epsilon=30,anchor_weight=30/31)],
        covariance_applicability='Quantile M only; Gaussian IW and univariate priors require separate declared translations, not copied numeric epsilon.',
        prior_examples=dict(quantile_scale=dict(distribution='inverse_gamma',shape=3,scale=2,mean=1,variance=1,
            selected=False),exal_skewness=dict(distribution='support_truncated_student_t',location=0,scale=1,df=5,
            selected=False),gaussian_variance=dict(distribution='inverse_gamma',shape=3,scale=2,mean=1,variance=1,
            selected=False),gaussian_univariate=dict(n0=20,S0=1,selected=False)),
        maximum_complete_finalists_per_variant=2,independent_seven_quantile_tuning=False),
      analytical_prior_implications=prior_implications(),
      prior_review_requirements=dict(completed=False,
        numeric_prior_examples_are_selected=False,training_only=True,
        checks=['joint direct-plus-transfer response on representative predictor paths',
          'lambda-dependent long-run gain under current immediate-coefficient prior',
          'family-specific scale/variance units and Gaussian-U conditional state-prior convention',
          'exAL support and predictive implications at probabilities .05/.50/.95',
          'covariance mean and expected-precision implication at actual active dimensions including day8/9',
          '28-day predictive support and near-static innovation implications'],
        reuse_completed_density_factor_checks=True,empirical_prior_rule_must_be_declared=True),
      selection_proposal=dict(primary_score='raw_discharge_final_seven_quantile_WIS',short_group_weight=.5,
        long_group_weight=.5,empty_lead_group_policy='stop_comparison',common_mask_required=True,
        practical_relative_gain=.02,practical_gain_is_proposal_not_literature_constant=True,
        numerical_tie_tolerance=None,numerical_tie_tolerance_status='agree from retained estimator/replay precision before ranking',
        seasons=dict(wet_months=[11,12,1,2,3,4],dry_months=[5,6,7,8,9,10]),
        permitted_cached_rules=['pooled_A','pooled_B','wet_A_dry_B','wet_B_dry_A'],
        relative_implementation='calibration_rank_records(relative_reference=declared_candidate)',
        seasonal_implementation='calibration_rank_seasonal_rules',
        rule_selection_order='pooled_then_seasonal_against_selected_pooled',
        reference_rule_proposal='pooled_A',relative_denominator='declared reference mean objective',
        numerical_tolerance_units='absolute score units',zero_reference_policy='retain reference',
        seasonal_use_requires_same_structure_profiles=True,default_if_weak_evidence='pooled',
        assessment_used_for_selection=False,dependent_target_windows=True),
      first_batch_proposal=dict(origin='2021-01-23',sequence=execution_sequence(),
        history_rows=(date(2021,1,23)-date(1993,1,1)).days+1,
        counts_toward_actual_candidate=True,all_45_required_before_structure_nomination=False,
        full_history_job_authorized=False,production_manifest_required=True,
        initial_workers=2,initial_process_address_space_GiB=8,free_disk_reserve_GiB=30,
        wall_time_budget_hours=None,wall_time_status='measure approved intended-size pilot before widening'),
      production_handoff_requirements=dict(enabled=False,
        bindings=['accepted source release and eligible calendar','complete effective candidate and prior construction',
          'history length, route, quantile and source/code/config/seed identities',
          'predictive representation, tail, support and transformation conventions',
          'iteration/failure policy, finite budget and compact-output policy'],
        forecast_draw_count_proposal=2000,forecast_draw_count_selected=False,
        conditional_MC_review='Saved calibration forecasts only; no refit or assessment outcomes',
        kernel_guards_changed=False),
      background_execution=dict(started=False,production_queue_enabled=False,
        reuse_existing_controller=True,initial_workers_at_most=2,
        scale_only_after_intended_size_measurement=True,finite_job_and_campaign_limits_required=True,
        duplicate_dispatch_forbidden=True,shared_inputs_single_copy=True,
        automatic_grid_expansion=False,automatic_prior_changes=False,automatic_cold_retry=False,
        status_timezone='America/New_York',hummingbird_use='Only after verified access, capacity and transfer benefit'),
      retained_outputs_proposal=dict(target_MiB_per_variant_origin=5,historical_draw_cubes=False,
        required=['lossless forecast representation','final scoring quantiles','per_target_scores',
          'endpoint/factor diagnostics','source_code_config_seed_identities','attempt/resource ledger']),
      blockers=['scientific_source_dispositions_unagreed','calibration_protocol_unagreed',
        'prior_and_effective_control_choices_unagreed','production_route_not_qualified',
        'full_history_job_not_explicitly_approved'])
    return validate(packet)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();need(not a.output.exists(),'PRESERVE_EXISTING_PACKET')
    packet=build(REPO);a.output.parent.mkdir(parents=True,exist_ok=True);write(a.output,packet,exclusive=True)
    print(json.dumps(dict(status=packet['status'],summary=packet['calendar_summary'],
        source_adopted=False,calibration_agreed=False,model_fits_started=0,packet=ref(a.output)),indent=2))
