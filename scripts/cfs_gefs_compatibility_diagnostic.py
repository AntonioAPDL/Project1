#!/usr/bin/env python3
"""Reproduce existing native weather examples and prepare a finite comparison.

No retrieval or fitting operation exists. Numerical differences are descriptive
native-field diagnostics, not historical eligibility, bias estimation or source
adoption. The nine previously registered dates cannot be supplied or changed by
the caller. The pre-upgrade September25 issue is explicitly excluded from the
common 31-member GEFSv12 request contract.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, localcontext
import json
import math
from pathlib import Path

import cfs_fixed_spatial as fixed
import cfs_historical_edition_assessment as edition
import cfs_source_readiness as readiness
import qualify_weather_history_bridge as bridge

TARGETS = ('2020-09-25', '2020-09-27', '2020-09-28', '2020-09-29',
           '2021-02-28', '2021-03-01', '2021-07-15', '2021-12-31', '2022-01-01')
FIRST_V12_00_ISSUE = date(2020, 9, 24)
REQUISITES = {'bridge_assessment', 'spatial_assessment', 'cfs_daily_assessment',
              'edition_assessment', 'study_configuration', 'readiness_assessment'}
POINTS = {'early_soil': ('d093001', 169, 762), 'early_precipitation': ('d093001', 169, 761),
          'modern_soil': ('d094001', 258, 1163), 'modern_precipitation': ('d094001', 258, 1163)}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    return json.loads(Path(path).read_text())


def same_content(a, b):
    return all(a[k] == b[k] for k in ('bytes', 'sha256'))


def decimal_total(values, *, multiplier=1, divisor=1):
    with localcontext() as context:
        context.prec = 50
        return sum((Decimal(str(value))*Decimal(multiplier) for value in values), Decimal(0))/Decimal(divisor)


def validate_spatial_crossbinding(spatial, cfs, cfs_identity):
    require(spatial.get('kind') == 'cfs_regional_soil_physical_support_assessment', 'Wrong spatial report')
    reused = spatial.get('reused_selected_point_day_evidence', {})
    require(reused.get('report_identity') == cfs_identity, 'Spatial report binds a different fixed-point daily assessment')
    recipe = cfs['spatial_recipe']
    require(fixed.recipe_digest(recipe) == cfs['spatial_recipe_sha256'], 'Fixed recipe content changed')
    candidate_rows = {c['candidate_id']: c for c in spatial['candidates']}
    for name, label in (('early_soil', 'early_nearest_soil'), ('modern_soil', 'modern_nearest_and_centroid_soil')):
        dataset, row, column = POINTS[name]
        candidate = candidate_rows[label]
        require((candidate['dataset'], candidate['global_row'], candidate['global_column']) == (dataset, row, column),
                'Selected regional point changed; no automatic candidate substitution')
    selections = {}
    for role, (dataset, row, column) in POINTS.items():
        variable = 'soil' if role.endswith('soil') else 'precipitation'
        selection = fixed.selection_for(recipe, dataset, variable)
        require((selection['global_row'], selection['global_column']) == (row, column), 'Daily recipe uses a different spatial role')
        selections[role] = selection
    return selections


def replay_cfs_days(report, *, observer=fixed.observe_fixed_message):
    """Read each retained message at its exact selected native point."""
    require(report.get('kind') == 'gdex_cfs_two_UTC_day_native_parameter_diagnostics', 'Wrong fixed daily report')
    by_day = defaultdict(dict)
    native_fields = 0
    for source in report['reports']:
        target, variable, dataset = source['target_date'], source['variable'], source['dataset']
        require(variable in ('precipitation', 'soil'), 'Unexpected CFS physical variable')
        selection = report['spatial_selections'][source['job']]
        require(selection == fixed.selection_for(report['spatial_recipe'], dataset, variable), 'Source job selection differs from fixed recipe')
        require(source['selected_count'] == 4 and source['native_parameter_records_qualified'] is True, 'Incomplete CFS four-endpoint example')
        points = []
        for record in source['records']:
            if record['selection'] != 'selected':
                continue
            body = readiness.verify_reference(record['file']).read_bytes()
            start, size = record['byte_offset'], record['message_bytes']
            require(type(start) is int and type(size) is int and 0 <= start < start+size <= len(body), 'Invalid retained native-message range')
            raw = body[start:start+size]
            require(bridge.legacy.sha256_bytes(raw) == record['message_sha256'], 'CFS message content changed')
            observed = observer(raw, selection)
            require(observed == record['observation'], 'CFS native point/header/time observation differs on redecoding')
            h, point, t = observed['headers'], observed['point'], observed['time']
            require(observed['native_time_status'] == 'structurally_verified' and not point['masked'], 'Unqualified native CFS time/point')
            value = float(point['value'])
            require(math.isfinite(value) and value >= 0, 'Invalid physical CFS value')
            if variable == 'precipitation':
                require((h['discipline'], h['parameterCategory'], h['parameterNumber']) == (0, 1, 7)
                        and fixed.native._normalized_units(h['units']) == 'kgm-2s-1'
                        and t['operator'] == 'mean_rate', 'CFS precipitation parameter/units/operator changed')
            else:
                require((h['discipline'], h['parameterCategory'], h['parameterNumber']) == (2, 0, 192)
                        and fixed.native._depth(h) == (0, .1) and h['units'] == 'Proportion'
                        and t['operator'] == 'instantaneous' and value <= 1, 'CFS soil parameter/depth/operator changed')
            points.append((t, value)); native_fields += 1
        require(len(points) == 4, 'Missing selected CFS native endpoint')
        beginning = datetime.fromisoformat(target+'T00:00:00+00:00')
        expected_ends = [(beginning+timedelta(hours=h)).isoformat() for h in (6, 12, 18, 24)]
        require([t['end_utc'] for t, _ in points] == expected_ends, 'Daily endpoints changed or are unordered')
        if variable == 'precipitation':
            expected_starts = [(beginning+timedelta(hours=h)).isoformat() for h in (0, 6, 12, 18)]
            require([t['start_utc'] for t, _ in points] == expected_starts
                    and all(t['duration_seconds'] == 21600 for t, _ in points), 'CFS precipitation does not partition the UTC day')
            result = float(decimal_total([v for _, v in points], multiplier=21600))
            field = 'ppt_mm'
            original_field = 'native_prate_integral_mm'
        else:
            require(all(t['duration_seconds'] == 0 for t, _ in points), 'Soil endpoints are not instantaneous')
            result = float(decimal_total([v for _, v in points], divisor=4))
            field = 'soil_m3_m3'
            original_field = 'native_soilw_right_endpoint_mean'
        original = next(r for r in report['daily'] if r['target_date'] == target)
        require(math.isclose(result, original[original_field], rel_tol=1e-12, abs_tol=1e-12), 'CFS independent daily value differs')
        require(field not in by_day[target], 'Duplicate CFS daily variable')
        by_day[target][field] = result
        by_day[target][variable+'_point'] = {k: selection[k] for k in ('dataset', 'global_row', 'global_column', 'latitude', 'longitude')}
    require(native_fields == 16 and len(by_day) == 2, 'Expected only the existing two complete CFS days')
    return [{'target_date': target, **row, 'selected_native_fields': 8,
             'independent_decimal_arithmetic': True, 'historically_eligible': 'UNKNOWN'}
            for target, row in sorted(by_day.items())]


def replay_gefs_days(history, history_path):
    proof = bridge.verify_snapshot(history_path.parent, redecode=True)
    require(proof['native_fields'] == 1240 and proof['native_days'] == 5, 'Expected the fixed five-day GEFS evidence')
    groups = defaultdict(list)
    for ref in history['bound_inputs']:
        path = Path(ref['path'])
        if path.name == 'gefs_result.json':
            rows = read(path)['native_rows']
        elif path.name == 'native_points.csv':
            with path.open(newline='') as handle:
                rows = [r for r in csv.DictReader(handle) if int(r['lead_hours']) in bridge.LEADS]
        else:
            continue
        for row in rows:
            target = (date.fromisoformat(row['weather_issue_date'])+timedelta(days=2)).isoformat()
            groups[target].append(row)
    results = []
    for target, rows in sorted(groups.items()):
        require(len(rows) == 248, 'Incomplete existing GEFS daily native set')
        ppt = decimal_total([r['value'] for r in rows if r['short_name'] == 'APCP'], divisor=31)
        soil = decimal_total([r['value'] for r in rows if r['short_name'] == 'SOILW'], divisor=124)
        expected = next(r for r in history['verified_days'] if r['target_date'] == target)
        require(math.isclose(float(ppt), expected['ppt_mm'], rel_tol=1e-12, abs_tol=1e-12)
                and math.isclose(float(soil), expected['soil_m3_m3'], rel_tol=1e-12, abs_tol=1e-12), 'GEFS independent Decimal aggregation differs')
        results.append({'target_date': target, 'weather_issue_date': rows[0]['weather_issue_date'],
                        'ppt_mm': float(ppt), 'soil_m3_m3': float(soil), 'members': 31,
                        'selected_native_fields': 248, 'independent_decimal_arithmetic': True,
                        'historically_eligible': 'UNKNOWN'})
    return results, proof


def finite_manifest(pilot, selections, study):
    require(tuple(pilot['proposed_additional_targets']) == TARGETS, 'The registered nine technical dates changed')
    bridge.study_plan(study)
    rows = []
    for target in TARGETS:
        day = date.fromisoformat(target); issue = day-timedelta(days=2)
        candidate = issue >= FIRST_V12_00_ISSUE
        first_origin = next(r for r in study['origins'] if r['date'] >= target)
        cfs_fields = []
        for variable in ('precipitation', 'soil'):
            point = selections['modern_'+variable]
            cfs_fields.append({'variable': variable, 'collection': 'd094001',
                'parameter': 'PRATE' if variable == 'precipitation' else 'SOILW',
                'global_row': point['global_row'], 'global_column': point['global_column'],
                'latitude': point['latitude'], 'longitude': point['longitude'],
                'required_native_records': 4,
                'operator': 'mean_rate_integrated_over_four_disjoint_six_hour_intervals' if variable == 'precipitation' else 'four_instantaneous_six_hour_right_endpoints',
                'interval_start_utc': target+'T00:00:00Z',
                'interval_end_utc': (day+timedelta(days=1)).isoformat()+'T00:00:00Z',
                'parent_membership': 'requires_actual_retained_file_and_reference_valid_time_evidence',
                'numerical_edition': 'UNKNOWN', 'historical_publication': 'UNKNOWN'})
        rows.append({'target_date': target, 'role': 'CFS_only_pre_splice_diagnostic' if not candidate else 'candidate_CFS_GEFS_common_day',
            'registered_date_preserved': True, 'CFS': cfs_fields,
            'GEFS': {'weather_issue_date': issue.isoformat(), 'cycle_hour_utc': 0,
                'version_contract': 'UNQUALIFIED_PRE_UPGRADE_ISSUE' if not candidate else 'candidate_GEFSv12_00UTC',
                'request_31_member_common_contract': candidate,
                'members': list(range(31)) if candidate else [],
                'endpoints_hours': list(bridge.LEADS) if candidate else [],
                'native_objects': 124 if candidate else 0, 'selected_fields': 248 if candidate else 0,
                'first_qualified_00UTC_issue_in_existing_recipe': FIRST_V12_00_ISSUE.isoformat(),
                'archive_absence_claimed': False,
                'meaning': 'sum_four_nonoverlapping_APCP_amounts_and_mean_four_SOILW_right_endpoints_then_physical_mean_all31' if candidate else 'requires_separate_historical_version_and_member_inventory_before_any_GEFS_request'},
            'first_applicable_origin': first_origin['date'], 'origin_role': first_origin['role'],
            'information_deadline_utc': first_origin['date']+'T23:59:00Z',
            'diagnostic_only': True, 'authorizes_source_calibration': False,
            'source_eligibility': 'UNKNOWN', 'native_acquisitions_launched': 0})
    return rows


def overlap_diagnostics(cfs_days, gefs_days):
    cfs = {r['target_date']: r for r in cfs_days}
    gefs = {r['target_date']: r for r in gefs_days}
    result = []
    for target in sorted(cfs.keys() & gefs.keys()):
        c, g = cfs[target], gefs[target]
        result.append({'target_date': target, 'CFS_ppt_mm': c['ppt_mm'], 'GEFS_ppt_mm': g['ppt_mm'],
                       'GEFS_minus_CFS_ppt_mm': g['ppt_mm']-c['ppt_mm'],
                       'CFS_soil_native_fraction': c['soil_m3_m3'], 'GEFS_soil_native_fraction': g['soil_m3_m3'],
                       'GEFS_minus_CFS_soil_native_fraction': g['soil_m3_m3']-c['soil_m3_m3'],
                       'GEFS_to_CFS_soil_native_ratio': g['soil_m3_m3']/c['soil_m3_m3'] if c['soil_m3_m3'] else None,
                       'CFS_soil_point': c['soil_point'], 'GEFS_point': {'latitude': 37., 'longitude': -122.},
                       'interpretation': 'single_day_native_field_discrepancy_not_bias_or_equivalence_estimate',
                       'quantity_phase_comparability': 'UNKNOWN', 'historically_eligible_comparison': 'UNKNOWN'})
    return result


def assess(request_path):
    request_path = Path(request_path).resolve(); request_ref = readiness.identity(request_path)
    request = read(request_path)
    require(set(request) == REQUISITES|{'kind', 'schema_version'} and request.get('kind') == 'cfs_gefs_compatibility_diagnostic_request'
            and request.get('schema_version') == 1, 'Only the explicit bound-evidence request is accepted; no asserted PASS overrides')
    seen = set(); inputs = {}
    sources = [readiness.identity(p) for p in (Path(__file__), Path(bridge.__file__), Path(fixed.__file__),
               Path(fixed.native.__file__), Path(readiness.__file__), Path(edition.__file__))]
    for key in sorted(REQUISITES):
        path = readiness.verify_reference(request[key], seen)
        inputs[key] = read(path)
        readiness.verify_nested(inputs[key], seen)
    history, spatial, cfs, ed, study = [inputs[k] for k in
        ('bridge_assessment', 'spatial_assessment', 'cfs_daily_assessment', 'edition_assessment', 'study_configuration')]
    require(history.get('kind') == 'weather_history_bridge_offline_qualification', 'Wrong bridge report')
    require(any(same_content(request['study_configuration'], ref) for ref in history['bound_inputs']
                if Path(ref['path']).name == 'calibration_input_preparation_20261207.json'), 'Study configuration differs from bridge evidence')
    selections = validate_spatial_crossbinding(spatial, cfs, request['cfs_daily_assessment'])
    prior_readiness = inputs['readiness_assessment']
    require(prior_readiness.get('kind') == 'cfs_combined_source_readiness', 'Wrong combined readiness report')
    require(prior_readiness['input_reports']['spatial_assessment'] == request['spatial_assessment']
            and prior_readiness['input_reports']['edition_assessment'] == request['edition_assessment']
            and prior_readiness['input_reports']['history_assessment'] == request['bridge_assessment'],
            'Readiness report binds different source assessments')
    recomputed_readiness = readiness.evaluate(readiness.verify_reference(prior_readiness['request']))
    for key in ('gates', 'stages', 'input_reports'):
        require(recomputed_readiness[key] == prior_readiness[key], 'Readiness claims do not reproduce from bound evidence')
    require(ed.get('kind') == 'cfs_historical_edition_assessment', 'Wrong edition report')
    require(same_content(ed['evaluator'], readiness.identity(edition.__file__)), 'Edition evaluator differs from bound assessment')
    manifest = readiness.verify_reference(ed['manifest'])
    rechecked = edition.assess(read(manifest), manifest.parent)
    for key in ('gates', 'candidate_records', 'claims', 'edition_scope_status'):
        require(rechecked[key] == ed[key], 'Edition report claims differ from independent retained-evidence assessment')
    pilot_refs = [r for r in history['outputs'] if Path(r['path']).name == 'finite_pilot.json']
    require(len(pilot_refs) == 1, 'Bridge report lacks a unique bound finite pilot')
    pilot = read(readiness.verify_reference(pilot_refs[0]))
    finite = finite_manifest(pilot, selections, study)
    cfs_days = replay_cfs_days(cfs)
    gefs_days, gefs_proof = replay_gefs_days(history, Path(request['bridge_assessment']['path']))
    require([r['target_date'] for r in gefs_days] == pilot['existing_reusable_days'], 'Reused GEFS target identities changed')
    overlaps = overlap_diagnostics(cfs_days, gefs_days)
    require([r['target_date'] for r in overlaps] == ['2020-09-30'], 'Existing common overlap differs from the fixed evidence')
    eligible_gefs_days = sum(r['GEFS']['request_31_member_common_contract'] for r in finite)
    budget = {'status': 'PROPOSED_ONLY_NOT_LAUNCHED', 'CFS_day_variable_subsets_maximum': 18,
        'CFS_selected_native_fields': 9*8, 'GEFS_common_recipe_days': eligible_gefs_days,
        'GEFS_native_objects': eligible_gefs_days*124, 'GEFS_selected_native_fields': eligible_gefs_days*248,
        'GEFS_index_and_two_range_requests_without_reuse': eligible_gefs_days*124*3,
        'GEFS_proposed_source_response_cap_bytes': 384*1024**2,
        'CFS_proposed_source_response_cap_bytes': 32*1024**2,
        'proposed_retained_cap_bytes': 1024**3, 'minimum_free_space_reserve_bytes': 30*1024**3,
        'workers': 1, 'exact_GET_lifetime_attempt_cap': 2,
        'subset_POST_automatic_retries': 0, 'HTTP429_stops': True,
        'basis': 'existing measured two-field GEFS ranges suggest roughly0.19–0.27GBfor992objects; caps are finite stop limits, not promised success',
        'combined_preflight': 'must account for active GEFS controller remaining storage and source-response allowances; no reset or shared locks',
        'full_parent_or_global_GRIB_fallback': False, 'new_native_retrievals': 0,
        'prerequisites': ['applicable source edition/publication and semantic gates or separately authorized diagnostic-only scope',
                          'explicit quantity-definition and fixed spatial-role receipt',
                          'registered per-service request history and closed-host rules',
                          'bounded selectors and actual parent/time membership before acquisition',
                          'fresh resource/budget authorization and one isolated collector']}
    for ref in [request_ref, *sources, *(request[k] for k in REQUISITES)]:
        readiness.verify_reference(ref)
    return {'kind': 'cfs_gefs_compatibility_diagnostic', 'schema_version': 1,
        'request': request_ref, 'executed_sources': sources, 'input_identities': {k: request[k] for k in sorted(REQUISITES)},
        'spatial_assessment': request['spatial_assessment'], 'finite_pilot': pilot_refs[0],
        'verified_identity_count': len(seen), 'registered_nine_target_manifest': finite,
        'reused_CFS_days': cfs_days, 'reused_GEFS_days': gefs_days, 'GEFS_native_replay': gefs_proof,
        'observed_common_days': overlaps, 'observed_common_day_count': len(overlaps),
        'new_target_count': 9, 'new_target_complete_common_pairs_available': 0,
        'new_target_31_member_GEFS_contract_unqualified': ['2020-09-25'],
        'source_eligibility_evidence_reproduced': rechecked['gates'],
        'diagnostic_numeric_integrity': 'PASS', 'historically_eligible_comparison': 'UNKNOWN',
        'multi_day_source_compatibility': 'UNKNOWN', 'seasonal_or_bias_assessment': 'UNKNOWN',
        'native_total_versus_liquid_water_equivalence': 'UNKNOWN',
        'finite_technical_sample_can_establish_bias_or_seasonality': False,
        'qualification': {'status': 'UNKNOWN', 'basis': 'One same-day native overlap and an incomplete finite technical sample do not qualify source equivalence or a seasonal bias mapping'},
        'gates': {'diagnostic_numeric_integrity': 'PASS', 'historical_source_eligibility': 'UNKNOWN',
                  'multi_day_source_compatibility': 'UNKNOWN', 'seasonal_or_bias_assessment': 'UNKNOWN',
                  'native_total_versus_liquid_water_equivalence': 'UNKNOWN', 'nine_target_coverage': 'UNKNOWN'},
        'later_acquisition_proposal': budget,
        'network_requests': 0, 'new_native_retrievals': 0, 'model_fits_started': 0,
        'source_adopted': False, 'reference_results_changed': False,
        'weather_mapping_estimated': False, 'hydrological_scores_used': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='Fresh report path; never overwrites evidence')
    args = parser.parse_args(argv)
    require(args.output.parent.is_dir() and not args.output.exists(), 'Choose a fresh output with an existing parent')
    result = assess(args.request)
    with args.output.open('x') as handle:
        json.dump(result, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps({'output': str(args.output), 'diagnostic_numeric_integrity': result['diagnostic_numeric_integrity'],
                      'observed_common_days': result['observed_common_day_count'],
                      'historically_eligible_comparison': 'UNKNOWN', 'new_native_retrievals': 0}))


if __name__ == '__main__':
    main()
