#!/usr/bin/env python3
"""Combine explicitly hash-bound weather-source reports without launching work.

The input is a JSON request, not a directory to search for the newest report.
Required references are edition_assessment, spatial_assessment and
history_assessment, each with path, bytes and sha256. Optional references are
decision_receipt, daily_operator_assessment and compatibility_assessment.
Evidence states are PASS, UNKNOWN or FAIL. Eligibility never adopts a source
or authorizes a request, preparation job, model fit or reference replacement.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

STATES = {'PASS', 'UNKNOWN', 'FAIL'}
KINDS = {
    'edition_assessment': 'cfs_historical_edition_assessment',
    'spatial_assessment': 'cfs_regional_soil_physical_support_assessment',
    'history_assessment': 'weather_history_bridge_offline_qualification',
    'decision_receipt': 'cfs_source_qualification_decisions',
    'daily_operator_assessment': 'cfs_upstream_two_day_SOIL_qualification',
    'compatibility_assessment': 'cfs_gefs_multiday_compatibility_assessment',
}
FIXED_DAILY_KIND = 'gdex_cfs_two_UTC_day_native_parameter_diagnostics'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    path = Path(path).resolve()
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024*1024), b''):
            digest.update(chunk)
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': digest.hexdigest()}


def is_reference(value):
    return isinstance(value, dict) and {'path', 'bytes', 'sha256'} <= set(value)


def verify_reference(ref, seen=None):
    require(is_reference(ref), 'Report requires an explicit path, bytes and SHA-256')
    require(isinstance(ref['path'], str) and Path(ref['path']).is_absolute(), 'Report path must be absolute')
    require(isinstance(ref['bytes'], int) and not isinstance(ref['bytes'], bool) and ref['bytes'] >= 0, 'Invalid reference size')
    require(re.fullmatch('[0-9a-f]{64}', str(ref['sha256'])), 'Invalid reference SHA-256')
    key = (ref['path'], ref['bytes'], ref['sha256'])
    if seen is None or key not in seen:
        actual = identity(ref['path'])
        require(all(actual[k] == ref[k] for k in ('bytes', 'sha256')), 'Hash-bound evidence changed: '+ref['path'])
        if seen is not None:
            seen.add(key)
    return Path(ref['path'])


def verify_nested(value, seen):
    """Validate identities explicitly contained in the report, without crawling directories."""
    if is_reference(value):
        verify_reference(value, seen)
    if isinstance(value, dict):
        for child in value.values():
            verify_nested(child, seen)
    elif isinstance(value, list):
        for child in value:
            verify_nested(child, seen)


def state(value):
    if value is None:
        return 'UNKNOWN'
    require(value in STATES, 'Evidence state must be PASS, UNKNOWN or FAIL')
    return value


def combine(states):
    values = [state(v) for v in states]
    return 'FAIL' if 'FAIL' in values else ('UNKNOWN' if not values or 'UNKNOWN' in values else 'PASS')


def gate(status, basis, scope):
    return {'status': state(status), 'basis': basis, 'scope': scope}


def same_reference(a, b):
    return is_reference(a) and is_reference(b) and all(a[k] == b[k] for k in ('path', 'bytes', 'sha256'))


def selected_spatial(spatial, decision, spatial_ref):
    if decision is None:
        return gate('UNKNOWN', 'No explicit physically reasoned regional-predictor decision is bound', 'fixed_regional_covariate'), None
    require(same_reference(decision.get('spatial_assessment'), spatial_ref), 'Decision refers to another spatial assessment')
    entry = decision.get('decisions', {}).get('regional_representativeness', {})
    status = state(entry.get('status'))
    if status != 'PASS':
        return gate(status, entry.get('basis') or 'Regional interpretation remains unresolved', 'fixed_regional_covariate'), None
    require(isinstance(entry.get('basis'), str) and entry['basis'].strip(), 'Accepted regional selection requires its physical reasoning')
    require(entry.get('interpretation') == 'regional_covariate', 'Regional proxy cannot be relabelled as a complete basin mean')
    candidates = {c['candidate_id']: c for c in spatial.get('candidates', [])}
    selected = entry.get('candidate_id')
    require(selected in candidates, 'Selected regional candidate is absent from the bound spatial report')
    candidate = candidates[selected]
    require(candidate.get('dataset') == 'd093001', 'The regional decision must select the early CFSR candidate')
    # Missing native static fields are not a permanent veto. A reasoned regional
    # interpretation can use soil support and independent terrain evidence.
    # A demonstrated physical failure, however, cannot be overridden silently.
    if candidate.get('physical_support_screen') == 'FAIL':
        return gate('FAIL', 'Selected candidate has a demonstrated physical-support failure', 'fixed_regional_covariate'), candidate
    require(candidate.get('sampled_soil_support') == 'SUPPORTED', 'Selected candidate lacks even sampled native soil support')
    return gate('PASS', entry['basis'], 'fixed_regional_covariate_not_basin_mean'), candidate


def selected_daily(candidate, spatial, daily_report):
    if candidate is None:
        return gate('UNKNOWN', 'A fixed regional candidate must be selected before matching daily proofs', 'selected_points_numeric_UTC_day')
    if daily_report is None:
        return gate('UNKNOWN', 'No hash-bound selected-point full-day operator assessment', 'selected_points_numeric_UTC_day')
    modern = [c for c in spatial['candidates'] if c['dataset'] == 'd094001']
    require(len(modern) == 1, 'Expected the single declared modern regional candidate')
    points = [candidate, modern[0]]
    daily_rows = daily_report.get('daily', [])
    if daily_report.get('kind') == FIXED_DAILY_KIND:
        # The earlier fixed-point report stores coordinates in its bound
        # job selections, rather than copying them into daily summaries.
        normalized = []
        for row in daily_rows:
            soil_reports = [r for r in daily_report.get('reports', [])
                            if r.get('variable') == 'soil' and r.get('target_date') == row.get('target_date')]
            require(len(soil_reports) == 1, 'Fixed daily summary lacks a unique bound native soil report')
            source = soil_reports[0]
            require(source.get('native_parameter_records_qualified') is True and source.get('selected_count') == 4,
                    'Fixed daily soil report is not a complete four-endpoint extraction')
            selection = daily_report.get('spatial_selections', {}).get(source['job'], {})
            require(selection.get('dataset') == source.get('dataset'), 'Fixed daily selection uses another collection')
            normalized.append({**row, 'soil_global_row': selection.get('global_row'),
                                'soil_global_column': selection.get('global_column')})
        daily_rows = normalized
    results = []
    missing = []
    for point in points:
        rows = [r for r in daily_rows
                if (r.get('soil_global_row'), r.get('soil_global_column')) ==
                (point['global_row'], point['global_column'])]
        valid = any(r.get('numerical_UTC_day_diagnostic_qualified') is True
                    and r.get('soil_native_records') == 4 and r.get('precipitation_native_records') == 4
                    and r.get('soil_depth_top_m') == 0 and r.get('soil_depth_bottom_m') == .1
                    and r.get('independent_reference', {}).get('comparison_passed') is True for r in rows)
        results.append('PASS' if valid else 'UNKNOWN')
        if not valid:
            missing.append(f"{point['candidate_id']} ({point['global_row']},{point['global_column']})")
    return gate(combine(results), 'Both selected points have full four-endpoint UTC-day proofs' if not missing else
                'Full-day proof absent at '+', '.join(missing)+'; another point\'s daily result cannot be transferred',
                'selected_points_numeric_UTC_day_not_complete_history')


def compatibility(report, request):
    if report is None:
        return gate('UNKNOWN', 'A single observed CFS–GEFS soil discrepancy does not establish multi-day compatibility', 'fixed_splice_multiday_compatibility')
    require(same_reference(report.get('spatial_assessment'), request['spatial_assessment']), 'Compatibility report uses another spatial definition')
    q = report.get('qualification', {})
    status = state(q.get('status'))
    if status == 'PASS':
        require(isinstance(q.get('common_day_count'), int) and q['common_day_count'] >= 2, 'Compatibility requires more than one common day')
        require(set(q.get('variables_reviewed', [])) >= {'precipitation', 'soil'}, 'Compatibility must review both covariates')
        require(set(q.get('conditions_reviewed', [])) >= {'wet', 'dry'}, 'Compatibility must review wet and dry conditions')
        require(q.get('fixed_transition_reviewed') is True, 'Fixed splice needs an explicit transition review')
        require(isinstance(q.get('basis'), str) and q['basis'].strip(), 'Accepted compatibility requires a reasoned conclusion')
    return gate(status, q.get('basis') or 'Multi-day compatibility remains unresolved', 'fixed_splice_multiday_compatibility')


def evaluate(request_path):
    request_path = Path(request_path).resolve()
    request_ref = identity(request_path)
    request = json.loads(request_path.read_text())
    require(request.get('kind') == 'cfs_source_readiness_request' and request.get('schema_version') == 1, 'Wrong readiness-request schema')
    for key in ('edition_assessment', 'spatial_assessment', 'history_assessment'):
        require(key in request, 'Missing required report: '+key)
    allowed = {'kind', 'schema_version', *KINDS}
    require(set(request) <= allowed, 'Unknown request fields; decisions must use an explicit bound receipt')
    reports, seen = {}, set()
    for key, expected_kind in KINDS.items():
        if key not in request:
            continue
        path = verify_reference(request[key], seen)
        require(path.stat().st_size <= 16*1024**2, 'Summary report unexpectedly large')
        report = json.loads(path.read_text())
        require(report.get('kind') == expected_kind or
                (key == 'daily_operator_assessment' and report.get('kind') == FIXED_DAILY_KIND), 'Wrong report kind for '+key)
        # The old upstream two-day diagnostic precedes schema_version fields.
        require(report.get('schema_version', 1) == 1, 'Unsupported report schema')
        verify_nested(report, seen)
        for flag in ('source_adopted', 'source_recipe_adopted', 'full_history_preparation_launched'):
            require(report.get(flag) in (None, False), 'Readiness assessment cannot consume an already adopted/launched source claim')
        require(report.get('model_fits_started', 0) == 0, 'Source qualification must be separate from model fitting')
        reports[key] = report
    edition, spatial, history = (reports[k] for k in ('edition_assessment', 'spatial_assessment', 'history_assessment'))
    ed = edition.get('gates', {})
    gates = {
        'documentary_integrity': gate(ed.get('documentary_anchor_integrity'), 'Bound primary-source documentary anchors', 'retained_documentary_evidence'),
        'native_field_semantics': gate(ed.get('native_field_semantics'), 'Sampled PRATE/SOILW units, depth and temporal operators; not an exact full-history vintage or frozen-water-phase proof', 'actual_samples_only'),
        'historical_numerical_editions': gate(ed.get('historical_candidate_editions'), 'Candidate-bound numerical editions are distinct from a named collection or current parent modification date', 'required_historical_editions'),
        'historical_publication_bounds': gate(ed.get('historical_candidate_publication_bounds'), 'Applicable edition must have been available before each study information cutoff', 'historical_availability'),
    }
    decision = reports.get('decision_receipt')
    gates['fixed_regional_representativeness'], candidate = selected_spatial(spatial, decision, request['spatial_assessment'])
    gates['selected_point_daily_operator'] = selected_daily(candidate, spatial, reports.get('daily_operator_assessment'))
    lead = decision.get('decisions', {}).get('historical_lead_rule', {}) if decision else {}
    if state(lead.get('status')) == 'PASS':
        require(isinstance(lead.get('basis'), str) and lead['basis'].strip(), 'Accepted historical lead rule requires its interpretation')
        require(lead.get('rule') == history['plan']['history_contract'], 'Decision uses another rolling-history rule')
    gates['historical_lead_rule'] = gate(lead.get('status'), lead.get('basis') or 'The d−2 rolling historical rule is still a qualification candidate', 'historical_predictor_definition')
    gates['multi_day_source_compatibility'] = compatibility(reports.get('compatibility_assessment'), request)
    required = history['plan']['GEFS_rolling_daily_targets']
    complete = history['complete_native_days']
    require(isinstance(complete, int) and 0 <= complete <= required, 'Inconsistent rolling-history coverage')
    require(history['plan']['GEFS_objects'] == required*31*4, 'Rolling-history object requirements are inconsistent')
    retained_fields = history['counts']['native_fields_retained_valid']
    require(complete*248 <= retained_fields <= required*248, 'Native field counts do not support the claimed daily coverage')
    gates['rolling_history_native_coverage'] = gate('PASS' if complete == required else 'UNKNOWN',
        f'{complete}/{required} rolling days fully native-qualified; unknown coverage is not demonstrated archive absence', 'complete_GEFS_rolling_history')
    supported = candidate is not None and candidate.get('complete_history_support_qualified') is True and all(
        c.get('complete_history_support_qualified') is True for c in spatial['candidates'] if c.get('dataset') == 'd094001')
    gates['selected_CFS_full_history_support'] = gate('PASS' if supported else 'UNKNOWN',
        'All required historical dates at the fixed point need explicit support qualification', 'complete_CFS_fixed_point_history')
    # Four sampled parent editions, complete point support and native row
    # counts do not prove edition/publication eligibility of every historical
    # source value consumed by every origin. A dedicated complete-period
    # source-eligibility interface is deliberately outside this assessor.
    gates['full_history_edition_and_availability_coverage'] = gate('UNKNOWN',
        'Current sampled-parent evidence cannot certify complete history; separate comprehensive CFS/GEFS source eligibility is required for every consumed day, origin role and information deadline',
        'complete_period_source_edition_and_publication_eligibility')
    # Pilot acquisition can investigate the new point's daily operator, but
    # edition/publication/spatial gates must pass before any such new pilot.
    pilot = ('documentary_integrity', 'native_field_semantics', 'historical_numerical_editions',
             'historical_publication_bounds', 'fixed_regional_representativeness')
    full_preparation = (*pilot, 'selected_point_daily_operator', 'historical_lead_rule', 'multi_day_source_compatibility')
    complete_inputs = (*full_preparation, 'rolling_history_native_coverage', 'selected_CFS_full_history_support',
                       'full_history_edition_and_availability_coverage')
    stages = {}
    for name, keys in (('new_temporal_pilot', pilot), ('full_history_preparation', full_preparation), ('complete_input_release', complete_inputs)):
        status = combine(gates[key]['status'] for key in keys)
        stages[name] = {'status': status, 'disposition': 'QUALIFIED_FOR_REVIEW' if status == 'PASS' else 'HOLD',
                        'unmet_gates': [key for key in keys if gates[key]['status'] != 'PASS'],
                        'launch_authorized_by_this_evaluator': False}
    # Verify top-level explicit references again after computation. No directory
    # discovery, network, download, production-pointer or model mutation exists.
    for key in reports:
        verify_reference(request[key])
    require(identity(request_path) == request_ref, 'Readiness request changed during evaluation')
    return {'schema_version': 1, 'kind': 'cfs_combined_source_readiness', 'request': request_ref,
            'evaluator': identity(__file__), 'input_reports': {key: request[key] for key in reports},
            'verified_identity_count': len(seen), 'gates': gates, 'stages': stages,
            'selected_candidate_id': candidate['candidate_id'] if candidate else None,
            'overall_disposition': stages['complete_input_release']['disposition'],
            'unmet_gates': [key for key, value in gates.items() if value['status'] != 'PASS'],
            'source_adopted': False, 'model_fits_started': 0, 'network_requests': 0,
            'new_temporal_jobs_launched': 0, 'full_history_preparation_launched': False,
            'reference_results_changed': False, 'first_publication_proven_by_evaluator': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--output', type=Path, help='Fresh JSON path; existing evidence is never overwritten')
    args = parser.parse_args(argv)
    result = evaluate(args.request)
    raw = json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n'
    if args.output:
        require(args.output.parent.is_dir(), 'Output parent must exist')
        with args.output.open('x') as handle:
            handle.write(raw)
    print(raw, end='')


if __name__ == '__main__':
    main()
