#!/usr/bin/env python3
"""Offline source-eligibility matrix and finite weather-pilot handoff.

This module cannot submit, retrieve, fit, adopt or publish inputs. Metadata date
coverage is not a numerical-edition or publication proof. The six historical
CFS cohort cells describe only the older common prefix; they cannot qualify
the later CFS values proposed as diagnostic comparators.
"""
from __future__ import annotations

import argparse
import copy
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path

import analyze_gdex_cfs_days as analyzer
import cfs_fixed_spatial as fixed
import cfs_source_readiness as evidence
import cfs_gefs_compatibility_diagnostic as compatibility
import prepare_gdex_cfs_subset_probes as selectors
import qualify_weather_history_bridge as bridge

REQUIRED = {'compatibility_assessment', 'coverage_report', 'selector_draft',
            'bridge_assessment', 'study_configuration', 'spatial_recipe'}
PREFIX_START, PREFIX_END = date(1993, 1, 1), date(2020, 9, 25)
EXISTING_COMMON_DAY = '2020-09-30'
KINDS = {'compatibility_assessment': 'cfs_gefs_compatibility_diagnostic',
         'coverage_report': 'cfs_three_cohort_evidence_coverage',
         'selector_draft': 'gdex_cfs_four_diagnostic_subset_drafts',
         'bridge_assessment': 'weather_history_bridge_offline_qualification',
         'study_configuration': 'calibration_input_preparation',
         'spatial_recipe': 'cfs_fixed_soil_spatial_recipe'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    return json.loads(Path(path).read_text())


def same_content(a, b):
    return all(a[key] == b[key] for key in ('bytes', 'sha256'))


def validate_older_scope(coverage):
    require(coverage.get('kind') == KINDS['coverage_report']
            and coverage.get('candidate_daily_history_start') == PREFIX_START.isoformat()
            and coverage.get('candidate_daily_history_end') == PREFIX_END.isoformat()
            and coverage.get('complete_daily_targets_required') == 10130,
            'Retained six-cell report must remain scoped to the older 1993–2020-09-25 prefix')
    rows = coverage.get('coverage_matrix', [])
    require(len(rows) == 6 and {(r['cohort_id'], r['variable']) for r in rows} ==
            {(c, v) for c in ('C1', 'C2', 'C3') for v in ('prate', 'soilm1')}, 'Expected the six historical cohort-variable cells')
    require(all(r['collection'] == ('d093001' if r['cohort_id'] == 'C1' else 'd094001') for r in rows),
            'Six-cell collection roles changed')
    # Current interface binds the actual still-unresolved retained evidence.
    # Future accepted provider coverage needs its own independently qualified
    # scope interface; an edited PASS label cannot supply that evidence here.
    require(all(r.get('numerical_edition') == 'UNKNOWN' and r.get('release_bound') == 'UNKNOWN'
                and r.get('candidate_bound_release_upper_utc') is None for r in rows),
            'Asserted cell PASS is not a candidate-bound historical edition/release proof')
    return {'start': PREFIX_START.isoformat(), 'end': PREFIX_END.isoformat(),
            'daily_targets': 10130, 'cohort_variable_cells': 6,
            'all_later_CFS_diagnostic_editions_covered': False}


def first_origin(study, target):
    matches = [r for r in study['origins'] if r['date'] >= target]
    require(matches, 'Diagnostic target is outside the registered study calendar')
    row = matches[0]
    return {'origin': row['date'], 'role': row['role'],
            'information_deadline_utc': row['date']+'T23:59:00Z'}


def native_schedule(target):
    start = datetime.fromisoformat(target+'T00:00:00+00:00')
    return {'interval_start_utc': start.isoformat(),
            'interval_end_utc': (start+timedelta(days=1)).isoformat(),
            'required_reference_times_utc': [(start+timedelta(hours=h)).isoformat() for h in (0, 6, 12, 18)],
            'required_valid_endpoints_utc': [(start+timedelta(hours=h)).isoformat() for h in (6, 12, 18, 24)],
            'time_scope': 'declared_short_forecast_contract_actual_native_headers_required',
            'parent_month_membership': 'UNKNOWN_until_actual_parent_message_binding'}


def monthly_cadence_evidence(coverage):
    """Verify the retained primary monthly-release statement, not a PASS label."""
    assessment_ref = coverage['retained_audit']['original_assessment']
    assessment = read(evidence.verify_reference(assessment_ref))
    claims = [c for c in assessment['claims'] if c['id'] == 'monthly_delay']
    require(len(claims) == 1 and claims[0]['scope'] == 'release_cadence_not_hard_upper_bound',
            'The original monthly-release claim is absent or has changed scope')
    claim = claims[0]; selected_sources = []
    require(claim.get('selections'), 'Monthly cadence requires a retained primary-source anchor')
    for selection in claim['selections']:
        matches = [s for s in assessment['sources'] if s['id'] == selection['source_id']]
        require(len(matches) == 1 and matches[0]['id'] == 'ncar_d094001_page', 'Wrong monthly-collection source')
        source = matches[0]
        body = evidence.verify_reference(source).read_bytes()
        text = compatibility.edition.normalized_text(body, source['format'])
        require(selection['anchor'] in text
                and selection['anchor'] == 'not available until a few days into the subsequent month',
                'Retained monthly publication anchor no longer matches the primary body')
        selected_sources.append({k: source[k] for k in ('id', 'path', 'bytes', 'sha256')})
    return {'primary_anchor_verified': True, 'assessment': assessment_ref,
            'sources': selected_sources, 'collection': 'd094001_selected_hourly_monthly_files',
            'anchor': claim['selections'][0]['anchor'],
            'scope': 'documented_collection_cadence_not_exact_historical_release_timestamp',
            'alternative_current_month_feed': 'separate_complete_six_hourly_collection_requires_its_own_source_edition_and_release_qualification'}


def monthly_cadence_gate(target, origin, cadence):
    day = date.fromisoformat(target)
    next_month = date(day.year+(day.month == 12), 1 if day.month == 12 else day.month+1, 1)
    verified = cadence is not None and cadence.get('primary_anchor_verified') is True
    conflict = verified and date.fromisoformat(origin['origin']) < next_month
    return {'candidate_use_at_first_origin': 'FAIL' if conflict else 'UNKNOWN',
            'documented_monthly_collection_cadence': 'CONFLICT' if conflict else ('NO_CURRENT_MONTH_CONFLICT' if verified else 'UNKNOWN'),
            'target_month': day.strftime('%Y-%m'), 'subsequent_month_begins': next_month.isoformat(),
            'collection_scope': 'd094001_selected_hourly_monthly_files_only',
            'exact_release_upper_bound': 'UNKNOWN', 'source_agnostic_failure_claimed': False,
            'reason': 'First applicable origin precedes the following month; the named monthly collection is documented as unavailable until that following month' if conflict else
                      'No same-month conflict established; an actual eligible edition/release upper bound is still required',
            'technical_current_edition_diagnostic_permitted_by_this_gate': True,
            'later_origin_remapping_automatic': False}


def build_cfs_contract(target, variable, template, recipe):
    require(template.get('dataset') == 'd094001' and template.get('variable') == variable,
            'The finite diagnostic requires the retained modern collection selector')
    # Independently resolve the retained JSON row and its digest, rather than
    # trust a copied selector or a caller's date-coverage assertion.
    crosswalk = analyzer.metadata_crosswalk(template)
    metadata = template['selected_metadata']['row']
    schedule = native_schedule(target)
    ends = [int(datetime.fromisoformat(value).strftime('%Y%m%d%H%M'))
            for value in schedule['required_valid_endpoints_utc']]
    covered = all(metadata['start_date'] <= value <= metadata['end_date'] for value in ends)
    point = fixed.selection_for(recipe, 'd094001', variable)
    require((point['global_row'], point['global_column']) == (258, 1163), 'The modern fixed native point changed')
    control = copy.deepcopy(template['control'])
    end = date.fromisoformat(target)+timedelta(days=1)
    control.update(date=date.fromisoformat(target).strftime('%Y%m%d')+'0000/to/'+end.strftime('%Y%m%d')+'0000',
        nlat=f"{point['latitude']+.001:.6f}", slat=f"{point['latitude']-.001:.6f}",
        wlon=f"{point['longitude']-.001:.6f}", elon=f"{point['longitude']+.001:.6f}")
    require(set(control) == selectors.CONTROL_KEYS and 'oformat' not in control,
            'Native selector must preserve the complete original control-key contract')
    return {'id': 'weather_pilot_'+target.replace('-', '')+'_'+variable,
            'target_date': target, 'dataset': 'd094001', 'variable': variable,
            'metadata_date_coverage': 'PASS' if covered else 'FAIL',
            'selector_contract_prepared': covered, 'control': control if covered else None,
            'selected_metadata': template['selected_metadata'], 'spatial_selection': point,
            'native_schedule': schedule, 'diagnostic_metadata_crosswalk': crosswalk,
            'source_eligibility': 'UNKNOWN', 'launch_authorized': False,
            'reason': 'Advertised endpoint coverage permits a finite request contract; it does not establish an original numerical edition or release' if covered else
                      'At least one required native endpoint lies outside the retained selector coverage'}


def source_matrix(comparison, coverage, draft, study, recipe, *, cadence=None):
    scope = validate_older_scope(coverage)
    bridge.study_plan(study)
    manifests = comparison.get('registered_nine_target_manifest', [])
    require(tuple(r['target_date'] for r in manifests) == compatibility.TARGETS,
            'The previously registered nine dates changed')
    observed = comparison.get('observed_common_days', [])
    require([r['target_date'] for r in observed] == [EXISTING_COMMON_DAY], 'Expected the one actual same-day overlap')
    templates = {(j['dataset'], j['variable']): j for j in draft['jobs']}
    require(len(templates) == 4 and set(templates) == {(d, v) for d in ('d093001', 'd094001') for v in ('precipitation', 'soil')},
            'The exact four original selector roles are required')
    targets = [*compatibility.TARGETS, EXISTING_COMMON_DAY]
    matrix, contracts, gefs_objects = [], [], []
    for target in targets:
        origin = first_origin(study, target)
        existing = target == EXISTING_COMMON_DAY
        in_prefix = PREFIX_START <= date.fromisoformat(target) <= PREFIX_END
        issue = date.fromisoformat(target)-timedelta(days=2)
        version_candidate = issue >= compatibility.FIRST_V12_00_ISSUE
        for variable in ('precipitation', 'soil'):
            cfs = build_cfs_contract(target, variable, templates['d094001', variable], recipe)
            if not existing:
                contracts.append(cfs)
            matrix.append({'target_date': target, 'source': 'CFS', 'variable': variable,
                'collection': 'd094001', 'planned_issue_or_reference_times_utc': cfs['native_schedule']['required_reference_times_utc'],
                **origin, 'older_prefix_edition_scope': 'WITHIN_REQUESTED_PREFIX_SCOPE' if in_prefix else 'OUTSIDE_REQUESTED_PREFIX_SCOPE',
                'older_six_cells_qualify_this_value': False,
                'metadata_date_coverage': cfs['metadata_date_coverage'],
                'native_numerical_day': 'PASS' if existing else 'UNKNOWN',
                'numerical_edition': 'UNKNOWN', 'publication_before_applicable_origin': 'UNKNOWN',
                'selected_monthly_collection_availability': monthly_cadence_gate(target, origin, cadence),
                'eligible_for_calibration_or_source_correction': 'UNKNOWN',
                'soil_total_or_liquid_comparability': 'UNKNOWN' if variable == 'soil' else 'NOT_APPLICABLE',
                'missing_evidence': ['candidate_bound_edition_and_release_for_this_variable_and_period',
                                     *([] if existing else ['actual_native_four_interval_or_endpoint_day'])],
                'scope_explanation': 'The older prefix cell is still unresolved; metadata coverage cannot clear it' if in_prefix else
                    'This diagnostic comparator lies after2020-09-25; even a future PASS for the older six cells would not cover its edition/publication',
                'diagnostic_only': True, 'source_adopted': False})
            matrix.append({'target_date': target, 'source': 'GEFS', 'variable': variable,
                'collection': 'operational_GEFS_00UTC_pgrb2ap5',
                'planned_issue_or_reference_times_utc': [issue.isoformat()+'T00:00:00Z'],
                **origin, 'older_prefix_edition_scope': 'NOT_CFS', 'older_six_cells_qualify_this_value': False,
                'metadata_date_coverage': 'UNKNOWN',
                'native_numerical_day': 'PASS' if existing else 'UNKNOWN',
                'common_31_member_version_contract': 'CANDIDATE_V12' if version_candidate else 'UNKNOWN_PRE_UPGRADE_ISSUE',
                'native_object_last_modified_bound': 'PASS_at_stricter_prior_day_deadline' if existing else 'UNKNOWN',
                'numerical_edition': 'UNKNOWN', 'publication_before_applicable_origin': 'UNKNOWN',
                'eligible_for_calibration_or_source_correction': 'UNKNOWN',
                'missing_evidence': ['complete_common_source_version_and_availability_qualification',
                                     *([] if existing else ['all31_native_objects_indexes_fields_and_timestamps']),
                                     *([] if version_candidate else ['separate_preupgrade_version_member_and_product_qualification'])],
                'diagnostic_only': True, 'source_adopted': False})
        if version_candidate and not existing:
            gefs_objects.extend(bridge.task(target, member, lead) for member in bridge.MEMBERS for lead in bridge.LEADS)
    require(len(matrix) == 40 and len(contracts) == 18 and len(gefs_objects) == 992,
            'Finite source-variable matrix or acquisition contract count changed')
    return scope, matrix, contracts, gefs_objects


def assess(request_path):
    request_path = Path(request_path).resolve(); request_ref = evidence.identity(request_path)
    request = read(request_path)
    require(set(request) == REQUIRED|{'kind', 'schema_version'}
            and request.get('kind') == 'weather_pilot_eligibility_request' and request.get('schema_version') == 1,
            'Only the explicit immutable-evidence request is accepted; no PASS or date overrides')
    seen = set(); data = {}
    sources = [evidence.identity(p) for p in (Path(__file__), Path(analyzer.__file__), Path(fixed.__file__),
               Path(evidence.__file__), Path(compatibility.__file__), Path(bridge.__file__))]
    for key in sorted(REQUIRED):
        path = evidence.verify_reference(request[key], seen)
        data[key] = read(path)
        evidence.verify_nested(data[key], seen)
        expected = KINDS[key]
        # Recipe kind is explicitly checked by its complete recipe validator.
        if key != 'spatial_recipe':
            require(data[key].get('kind') == expected, 'Wrong report kind: '+key)
    comp, hist = data['compatibility_assessment'], data['bridge_assessment']
    require(comp['input_identities']['bridge_assessment'] == request['bridge_assessment'], 'Comparison uses another rolling-history snapshot')
    require(same_content(comp['input_identities']['study_configuration'], request['study_configuration']), 'Comparison and request use different study roles/dates')
    require(any(same_content(request['study_configuration'], r) for r in hist['bound_inputs']
                if Path(r['path']).name == 'calibration_input_preparation_20261207.json'), 'Rolling history binds another study calendar')
    fixed.validate_recipe(data['spatial_recipe']); fixed.verify_recipe_evidence(data['spatial_recipe'])
    require(fixed.recipe_digest(data['spatial_recipe']) ==
            read(comp['input_identities']['cfs_daily_assessment']['path'])['spatial_recipe_sha256'], 'Selected spatial recipe differs from prior numerical proof')
    require(comp.get('source_adopted') is False and comp.get('model_fits_started') == 0
            and comp.get('historically_eligible_comparison') == 'UNKNOWN'
            and comp.get('multi_day_source_compatibility') == 'UNKNOWN', 'Earlier numerical evidence cannot be promoted to scientific eligibility')
    cadence = monthly_cadence_evidence(data['coverage_report'])
    scope, matrix, cfs_contracts, gefs_contracts = source_matrix(comp, data['coverage_report'],
        data['selector_draft'], data['study_configuration'], data['spatial_recipe'], cadence=cadence)
    require(hist['plan']['GEFS_rolling_daily_targets'] == 821 and hist['complete_native_days'] == 5,
            'Expected the explicit immutable five-of821 rolling-history snapshot')
    reuse = {'snapshot': request['bridge_assessment'], 'rolling_historical_days_required': 821,
        'rolling_historical_days_native_qualified_in_this_snapshot': 5, 'remaining_rolling_days_in_snapshot': 816,
        'future_study_paths': 51, 'history_and_future_paths_are_distinct_products': True,
        'a_later_lead_from_one_issue_is_not_a_rolling_dminus2_day': True,
        'reuse_only_immutable_native_index_and_source_receipts': True,
        'current_controller_progress_or_ledger_hashed': False,
        'history_acquisition_estimated_source_body_bytes_median': hist['cost']['remaining_body_bytes_median'],
        'history_estimate_is_not_a_new_budget': True,
        'proposed_pilot_budgets': comp['later_acquisition_proposal'],
        'combined_resource_preflight_required': True}
    requirements = ['candidate_bound_CFS_edition_release_coverage_for_each_diagnostic_period_and_variable',
        'separate_2021_2022_CFS_comparator_edition_scope_not_older_prefix_cells',
        'source_semantics_total_or_liquid_soil_and_spatial_interpretation_decision',
        'explicit_diagnostic_only_exception_or_passed_applicable_source_gates',
        'fresh_request_registration_and_preserved_per_service_attempt_429_history',
        'prospective_response_reservations_attempt_retention_free_space_and_combined_active_campaign_budget',
        'native_parent_reference_valid_interval_members_and_complete_day_validation_after_any_acquisition',
        'no_source_correction_or_bias_fit_from_this_finite_technical_sample']
    for ref in [request_ref, *sources, *(request[k] for k in sorted(REQUIRED))]:
        evidence.verify_reference(ref)
    return {'kind': 'weather_pilot_eligibility_handoff', 'schema_version': 1, 'request': request_ref,
        'executed_sources': sources, 'input_identities': {k: request[k] for k in sorted(REQUIRED)},
        'verified_identity_count': len(seen), 'older_prefix_scope': scope,
        'monthly_publication_cadence_evidence': cadence,
        'monthly_candidate_use_conflict_dates': sorted({r['target_date'] for r in matrix if r['source'] == 'CFS'
            and r['selected_monthly_collection_availability']['candidate_use_at_first_origin'] == 'FAIL'}),
        'production_CFS_prefix_monthly_cadence': monthly_cadence_gate(PREFIX_END.isoformat(),
            first_origin(data['study_configuration'], PREFIX_END.isoformat()), cadence),
        'eligibility_matrix': matrix, 'matrix_rows': len(matrix),
        'source_day_variable_rows_outside_older_CFS_prefix': sum(r['source'] == 'CFS' and r['older_prefix_edition_scope'] == 'OUTSIDE_REQUESTED_PREFIX_SCOPE' for r in matrix),
        'CFS_unlaunched_selector_contracts': cfs_contracts,
        'GEFS_unlaunched_object_contracts': gefs_contracts,
        'CFS_selector_contracts_with_metadata_coverage': sum(c['metadata_date_coverage'] == 'PASS' for c in cfs_contracts),
        'common_31_member_GEFS_candidate_new_days': 8,
        'preupgrade_GEFS_date_not_qualified': '2020-09-25',
        'reuse_and_resource_handoff': reuse, 'required_before_launch': requirements,
        'historical_pilot_eligibility': 'UNKNOWN', 'launch_disposition': 'HOLD',
        'native_redecode_repeated': False,
        'replay_scope': 'new logic concerns dates, selector evidence and edition scope; immutable prior native proofs verified rather than needlessly redecoded',
        'new_network_requests': 0, 'new_native_acquisitions': 0, 'full_history_preparation_launched': False,
        'source_adopted': False, 'model_fits_started': 0, 'article_changed': False,
        'finite_sample_establishes_bias_or_seasonality': False}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--request', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args(argv)
    require(args.output.parent.is_dir() and not args.output.exists(), 'A fresh output in an existing runtime directory is required')
    result = assess(args.request)
    with args.output.open('x') as handle:
        json.dump(result, handle, sort_keys=True, indent=2, allow_nan=False); handle.write('\n')
    print(json.dumps({'output': str(args.output), 'rows': result['matrix_rows'],
                      'launch_disposition': result['launch_disposition'], 'new_network_requests': 0}))


if __name__ == '__main__':
    main()
