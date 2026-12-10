#!/usr/bin/env python3
"""Offline criterion-specific NWM/GloFAS audit of the existing 51-origin views.

Reuses the two independently validated native-proof cohorts, rehashes their
sources, and checks every retained UTC daily bin and prepared history prefix.
It never unpickles, downloads, fits, adopts a source, or promotes a release.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path

import audit_first_origin_native_support as shared

ROOT = Path(__file__).resolve().parents[1]
BASE = shared.BASE
STAGE = 'common_input_release_20261209_r01/independent_input_20261209_r01'
MAX_REPORT = 4*1024**2
MEMBERS = tuple(range(1, 8))
FLAGS = dict(network_requests=0, native_archive_unpickled=False, native_archive_reparsed=False,
    native_GRIB_fields_redecoded=False, model_fits_started=0, source_adopted=False,
    accepted_common_input_release=False, input_release_promoted=False, article_changed=False,
    reference_results_modified=False, controller_mutated=False)
require = shared.require


def expected_versions(origin):
    """Registered chronology, not an exact native numerical-edition certificate."""
    d = date.fromisoformat(origin)
    nwm = shared.nwm.forecast_version(d)
    if d < date(2021, 5, 26): glofas = '2.2'
    elif d < date(2021, 10, 27): glofas = '3.1'
    elif d < date(2022, 10, 19): glofas = '3.2'
    elif d < date(2022, 12, 14): glofas = '3.3'
    else: glofas = '3.4'
    return dict(nwm=nwm, glofas=glofas)


def unique_origins(rows, expected=None):
    result = {}
    for row in rows:
        origin = row['origin']
        date.fromisoformat(origin)
        require(origin not in result, 'Duplicate origin in retained proof')
        result[origin] = row
    if expected is not None:
        require(set(result) == set(expected), 'Retained proof origin scope differs')
    return result


def nwm_support(rows, origin, cadence):
    require(cadence in (1, 3), 'Unsupported NWM native cadence')
    issue = shared.utc(origin+'T12:00:00Z')
    expected = {((issue+timedelta(days=d)).date().isoformat(), m)
        for d in range(1, 9) for m in MEMBERS}
    seen, incomplete = set(), []
    for row in rows:
        key = row['target_date'], int(row['member'])
        require(key in expected and key not in seen, 'Missing, duplicate or unexpected NWM member/day')
        seen.add(key)
        start = shared.utc(key[0]+'T00:00:00Z')
        end = start+timedelta(days=1)
        require(shared.utc(row['calendar_bin_start_utc']) == start and
            shared.utc(row['calendar_bin_end_exclusive_utc']) == end, 'NWM UTC interval changed')
        require(row['source_issue_hours_utc'] == '12' and row['effective_issue_hours_utc'] == '12',
            'Date-only or shifted NWM issue clock cannot qualify as source UTC')
        first, last = map(shared.utc, (row['first_native_valid_time_utc'], row['last_native_valid_time_utc']))
        lo, hi = int(row['lead_hours_min']), int(row['lead_hours_max'])
        require(first == issue+timedelta(hours=lo) and last == issue+timedelta(hours=hi),
            'NWM native validity and lead disagree')
        require(start <= first <= last < end, 'Native samples fall outside UTC interval')
        complete = (first == start and last == end-timedelta(hours=cadence) and
            int(row['unique_target_hours']) == int(row['native_point_count']) == 24//cadence and
            hi-lo == 24-cadence)
        require(row['complete_calendar_day'] in ('True', 'False') and
            (row['complete_calendar_day'] == 'True') == complete, 'NWM completeness flag inconsistent')
        if not complete: incomplete.append(dict(target_date=key[0], member=key[1]))
    require(seen == expected, 'Missing NWM member/day')
    return dict(member_days=len(seen), required_member_days=56, cadence_hours=cadence,
        complete_member_days=len(seen)-len(incomplete), incomplete_member_days=incomplete,
        complete_UTC_sample_support=not incomplete, actual_issue_utc=origin+'T12:00:00Z',
        calendar_start=(issue+timedelta(days=1)).date().isoformat(),
        calendar_end_inclusive=(issue+timedelta(days=8)).date().isoformat(),
        exact_continuous_time_integral_certified=False, legacy_date_only_rule_used=False)


def compare_nwm(rows, matrix, proof_row, tolerance):
    values = shared.finite_matrix(matrix, MEMBERS, 8, proof_row['origin'])
    seen = set()
    for row in rows:
        key = row['target_date'], int(row['member'])
        require(key in values and key not in seen, 'Duplicate or unexpected NWM arithmetic comparison')
        seen.add(key)
        a, b = float(row['staged_mean_cms']), float(row['independent_raw_mean_cms'])
        require(math.isfinite(a) and math.isfinite(b) and b >= 0 and values[key] == a and
            abs(a-b) <= tolerance and float(row['absolute_difference_cms']) == abs(a-b),
            'NWM retained arithmetic proof and actual matrix disagree')
        require(int(row['native_hour_count']) == 24//int(proof_row['cadence_hours']),
            'NWM arithmetic proof cadence differs')
    require(set(values) == seen, 'NWM arithmetic proof missing member/days')
    return len(seen)


def history_component(rows):
    """Keep one copy of each physical component; actual 51 views are streamed."""
    result = {}
    for row in rows:
        d = date.fromisoformat(row['date'])
        require(d.isoformat() not in result, 'Duplicate historical component day')
        value = float(row['value'])
        require(math.isfinite(value) and value >= 0 and row['source_id'], 'Invalid historical component value')
        result[d.isoformat()] = row
    return result


def history_prefix(component, origin, *, nwm=False):
    start, end = date(1993, 1, 1), date.fromisoformat(origin)
    days = [(start+timedelta(days=k)).isoformat() for k in range((end-start).days+1)]
    require(all(d in component for d in days), 'Historical component calendar incomplete')
    selected = [component[d] for d in days]
    result = dict(rows=len(days), numeric_start=days[0], numeric_end=days[-1],
        source_id_counts=dict(Counter(r['source_id'] for r in selected)),
        numerical_calendar_present=True, asof_publication_qualified=False,
        final_asof_eligible_endpoint=None, exact_numerical_edition_certified=False)
    if nwm:
        exceptions, versions = [], Counter()
        mismatch = 0
        for row in selected:
            if row.get('forecast_version'): versions[row['forecast_version']] += 1
            if row.get('matches_origin_forecast_version') == 'False': mismatch += 1
            if row.get('approved_earlier_issue_exception') == 'True':
                d = row['date']
                require(d in shared.nwm.KNOWN_EXCEPTION_PAIRS and
                    (row['issue_date'], int(float(row['issue_exception_approved_cycle_hour_utc']))) ==
                    shared.nwm.KNOWN_EXCEPTION_PAIRS[d] and row['issue_exception_approval_reference'],
                    'Historical NWM exception not the explicitly approved issue/cycle')
                lead = (date.fromisoformat(d)-date.fromisoformat(row['issue_date'])).days
                require(float(row['issue_lead_days']) == lead, 'Exception lead inconsistent')
                exceptions.append(dict(target=d, issue=row['issue_date'], lead_days=lead,
                    cycle_hour_utc=int(float(row['issue_exception_approved_cycle_hour_utc']))))
        result.update(approved_earlier_issue_exceptions=exceptions,
            forecast_fill_actual_version_counts=dict(versions),
            forecast_fill_rows_not_matching_origin_version=mismatch,
            match_label_does_not_mean_every_fill_used_origin_version=True)
    return result


def verify_view_history(path, origin, nwm_component, glofas_component):
    start, end = date(1993, 1, 1), date.fromisoformat(origin)
    count, maximum_difference = 0, 0.0
    with Path(path).open(newline='') as handle:
        reader = csv.DictReader(handle)
        require(reader.fieldnames and len(reader.fieldnames) == len(set(reader.fieldnames)),
            'Missing or duplicate history columns')
        for row in reader:
            day = (start+timedelta(days=count)).isoformat()
            require(day <= origin and row['date'] == day, 'History view calendar differs from declared prefix')
            for source, value, source_id in ((nwm_component, 'nws_cms', 'nws_cms_source_id'),
                (glofas_component, 'glofas_cms', 'glofas_cms_source_id')):
                expected = source[day]
                difference = abs(float(row[value])-float(expected['value']))
                maximum_difference = max(maximum_difference, difference)
                require(math.isfinite(float(row[value])) and difference <= 1e-10 and
                    row[source_id] == expected['source_id'],
                    'History view differs from registered physical source component')
            count += 1
    require(count == (end-start).days+1, 'History view missing final rows')
    return dict(rows_checked=count, maximum_absolute_difference_cms=maximum_difference,
        absolute_tolerance_cms=1e-10, calendar_and_source_ids_exact=True)


def load_cohorts(repository, runtime, config, evidence):
    """The disjoint 28- and 23-origin proof scopes must cover exactly 51 origins."""
    nwm_index, glofas_index, manifests = {}, {}, {}
    base = runtime/'origin_input_bundles_20261206_r01'
    extra = runtime/'calibration_preparation_20261207_r01/inputs'
    original_release, _ = evidence.document(repository/'docs/model_audit/origin_input_bundles_release.json')
    additional_release, _ = evidence.document(repository/'docs/model_audit/calibration_input_preparation_release.json')
    reviewed_proofs = {
        str(base): {name: original_release['evidence']['evidence/'+name+'/receipt.json']
            for name in ('nwm_independent_forecast_daily', 'glofas_native_provenance')},
        str(extra): additional_release['native_discharge_validation']}
    for proof_base, manifest_path in [(base, Path(config['parent_nwm_manifest']['path'])),
        (extra, extra/'nwm_additional/manifest.json')]:
        evidence_base = proof_base/'evidence'
        reviewed = reviewed_proofs[str(proof_base)]
        np, np_ref = evidence.document(evidence_base/'nwm_independent_forecast_daily/receipt.json',
            reviewed['nwm_independent_forecast_daily'])
        gp, gp_ref = evidence.document(evidence_base/'glofas_native_provenance/receipt.json',
            reviewed['glofas_native_provenance'])
        require(np['passed'] is gp['passed'] is True and
            np['network_access_used'] is gp['network_access_used'] is False and
            np['model_fitting_executed'] is gp['model_fitting_executed'] is False and
            np['archive_pairs_scanned'] == 1832084 and np['supplemental_study_origin_keys'] == [],
            'Retained independent native proof is not qualified')
        manifest, mf_ref = evidence.document(manifest_path,
            config['parent_nwm_manifest'] if proof_base == base else None)
        require(manifest['contract']['time_policy'] == 'source_utc' and
            manifest['contract']['aggregation_scale'] == 'raw_cms' and
            manifest['model_fitting_executed'] is False and manifest['all_matrices_qualified'] is True,
            'NWM primary convention changed')
        require(manifest['source_archive']['sha256'] == np['archive_sha256'] == config['nwm_archive']['sha256'],
            'Native NWM proofs use different archive identities')
        prior_stage, _ = evidence.document(np['stage_manifest_path'],
            dict(sha256=np['stage_manifest_sha256']))
        require(prior_stage['source_archive']['sha256'] == np['archive_sha256'] and
            prior_stage['contract']['time_policy'] == 'source_utc' and
            prior_stage['contract']['aggregation_scale'] == 'raw_cms',
            'NWM native proof staging source or convention differs')
        for key in ('restricted_parser',):
            evidence.bind(np[key+'_path'], dict(sha256=np[key+'_sha256']))
        evidence.bind(evidence_base/'nwm_independent_forecast_daily/check_nwm_forecasts.py',
            dict(sha256=np['validator_sha256']))
        evidence.bind(evidence_base/'glofas_native_provenance/check_glofas_native.py',
            dict(sha256=gp['validator_sha256']))
        for ref in gp['source_evidence']: evidence.bind(ref['path'], ref)
        comparisons, comparisons_ref = evidence.rows(evidence_base/'nwm_independent_forecast_daily/member_day_comparisons.csv',
            dict(sha256=np['comparison_csv_sha256']))
        nrows, grows = unique_origins(np['origins']), unique_origins(gp['origins'])
        require(set(nrows) == set(grows) == set(manifest['origins']) and
            len(nrows) == np['origins_checked'] == gp['origins_checked'], 'Native proof cohorts differ')
        for origin in nrows:
            require(origin not in nwm_index and origin not in glofas_index, 'Overlapping native proof cohorts')
            nwm_index[origin] = dict(proof=np, proof_ref=np_ref, row=nrows[origin],
                manifest=manifest, manifest_ref=mf_ref, folder=manifest_path.parent/('origin='+origin),
                comparisons=[r for r in comparisons if r['origin'] == origin], comparisons_ref=comparisons_ref)
            glofas_index[origin] = dict(proof=gp, proof_ref=gp_ref, row=grows[origin])
        manifests[str(manifest_path)] = mf_ref
    expected = {r['date'] for r in config['origins']}
    require(set(nwm_index) == set(glofas_index) == expected and len(expected) == 51,
        'Native proof cohorts do not cover the declared 51-origin study')
    evidence.bind(config['nwm_archive']['path'], config['nwm_archive'], maximum=shared.MAX_NATIVE)
    return nwm_index, glofas_index, manifests


def audit_nwm(origin, view, item, evidence):
    proof, old = item['proof'], item['row']
    selected = item['manifest']['origins'][origin]
    require(old['passed'] is True and old['source_cycle_utc'] == 12 and old['member_days_checked'] == 56,
        'NWM selected native proof scope changed')
    cadence = int(old['cadence_hours'])
    require(old['hours_per_calendar_day'] == list(range(0, 24, cadence)), 'NWM proof grid changed')
    bins, bins_ref = evidence.rows(item['folder']/'daily_bins.csv',
        dict(sha256=selected['output_sha256']['daily_bins.csv']))
    support = nwm_support(bins, origin, cadence)
    rows, matrix_ref = evidence.rows(item['folder']/'nws_members.csv',
        dict(sha256=selected['output_sha256']['nws_members.csv']))
    require(matrix_ref['sha256'] == old['matrix_sha256'] ==
        view['forecast_and_verification_inputs']['inputs/nws_members.csv']['sha256'],
        'NWM selected/native/view matrices differ')
    evidence.bind(old['matrix_path'], dict(sha256=old['matrix_sha256']))
    evidence.bind(view['forecast_and_verification_inputs']['inputs/nws_members.csv']['path'],
        view['forecast_and_verification_inputs']['inputs/nws_members.csv'])
    count = compare_nwm(item['comparisons'], rows, old, proof['absolute_tolerance_cms'])
    expected = expected_versions(origin)['nwm']
    version = shared.version_disposition(view['operational_version_labels'].get('nwm'), expected)
    return dict(UTC_sample_support=support, arithmetic_member_days_reproduced=count,
        raw_discharge_unit='m3/s', version=version, source_manifest=item['manifest_ref'],
        independent_native_proof=item['proof_ref'], bins=bins_ref, matrix=matrix_ref,
        spatial=dict(operational_reach_id=item['manifest']['contract']['declared_operational_reach_id'],
            scalar_native_archive_encodes_reach=False, retrospective_reach_id='17682474',
            correspondence='DECLARED_DIFFERENT_IDS_INDEPENDENT_CORRESPONDENCE_UNRESOLVED'),
        historical_publication_status='UNKNOWN', forecast_publication_status='UNKNOWN')


def audit_glofas(origin, view, item, evidence):
    old, proof = item['row'], item['proof']
    require(old['passed'] is True and old['native_messages'] == 1530 and old['compared_member_days'] == 1428 and
        old['native_24hour_mean_interval_verified'] is True and old['numeric_operational_version_certified'] is False,
        'GloFAS native proof scope changed')
    native = evidence.bind(old['native_grib']['path'], old['native_grib'])
    request, request_ref = evidence.document(old['request']['path'], old['request'])
    require(request['system_version'] == 'operational' and request['variable'] == 'river_discharge_in_the_last_24_hours' and
        date(int(request['year']), int(request['month']), int(request['day'])).isoformat() == origin and
        request['leadtime_hour'] == [str(k) for k in range(24, 721, 24)] and
        set(request['product_type']) == {'control_forecast', 'ensemble_perturbed_forecasts'},
        'GloFAS actual request changed')
    matrix, matrix_ref = evidence.rows(old['cached_csv']['path'], old['cached_csv'])
    shared.finite_matrix(matrix, range(51), 28, origin)
    require(matrix_ref['sha256'] == view['forecast_and_verification_inputs']['inputs/glofas_members.csv']['sha256'],
        'GloFAS view/cache matrices differ')
    evidence.bind(view['forecast_and_verification_inputs']['inputs/glofas_members.csv']['path'],
        view['forecast_and_verification_inputs']['inputs/glofas_members.csv'])
    interval = shared.validate_glofas_header(old['native_first_header'], origin)
    require(old['target_label_rule_verified'] == 'target_date=issue+endStep_hours−24hours; label interval start' and
        old['maximum_float32_vs_cached_difference_cms'] <= 1e-10, 'GloFAS prior interval/value proof changed')
    expected = expected_versions(origin)['glofas']
    return dict(required_member_days=1428, verified_member_days=1428, complete_UTC_interval_support=True,
        actual_issue_utc=origin+'T00:00:00Z', raw_discharge_unit='m3/s', interval=interval,
        target_interval_end_leads_hours=list(range(48, 697, 24)),
        version=shared.version_disposition(view['operational_version_labels'].get('glofas'), expected),
        requested_hydrological_model=request['hydrological_model'],
        generating_process_identifiers=old['generating_process_identifiers'],
        fixed_grid_cell=proof['global_cell'], spatial_mapping='PRIOR_NATIVE_FIXED_CELL_MAPPING_VERIFIED',
        independent_native_proof=item['proof_ref'], native_grib=native, actual_request=request_ref, matrix=matrix_ref,
        basin_representativeness_certified=False, forecast_publication_status='UNKNOWN',
        historical_publication_status='UNKNOWN')


def audit(repository=ROOT, runtime=BASE):
    repository, runtime = Path(repository).resolve(), Path(runtime).resolve()
    evidence = shared.Evidence()
    config, config_ref = evidence.document(repository/'config/calibration_input_preparation_20261207.json')
    require(config['common_start'] == '1993-01-01' and len(config['origins']) == 51 and
        config['permissions']['model_fitting'] is False and config['permissions']['article_changes'] is False,
        'Study scope/permissions changed')
    catalogue, catalogue_ref = evidence.document(runtime/'calibration_preparation_20261207_r01/inputs/catalogue.json')
    expected = [r['date'] for r in config['origins']]
    require(len(set(expected)) == 51 and [r['origin'] for r in catalogue['origins']] == expected and
        catalogue['origin_count'] == 51 and catalogue['model_fitting_executed'] is False, 'Catalogue scope changed')
    registration, registration_ref = evidence.document(catalogue['history_registration']['path'],
        catalogue['history_registration'])
    require(registration['selected_history_policy'] == 'version_matched_synthetic' and
        registration['model_fitting_authorized'] is False, 'Historical recipe changed')
    ledger = registration['historical_issue_exception_ledger']
    evidence.bind(ledger['path'], ledger)
    for row in registration['historical_issue_exception_approvals'].values():
        evidence.bind(row['approval_reference'])
    nwm_index, glofas_index, manifests = load_cohorts(repository, runtime, config, evidence)
    component_ids = sorted({registration['origins'][o]['policies']['version_matched_synthetic']['nwm_component']
        for o in expected} | {registration['origins'][o]['glofas_component'] for o in expected})
    components, component_refs = {}, {}
    for name in component_ids:
        ref = registration['components'][name]
        rows, bound = evidence.rows(ref['path'], ref)
        components[name], component_refs[name] = history_component(rows), bound
        for source in ref['sources']: evidence.bind(source['path'], source)
    records, summary_rows = [], []
    for catalogue_row in catalogue['origins']:
        origin = catalogue_row['origin']
        view, view_ref = evidence.document(catalogue_row['manifest']['path'], catalogue_row['manifest'])
        require(view['origin'] == origin and view['start'] == '1993-01-01' and
            view['model_fitting_authorized'] is False and view['reference_replacement_authorized'] is False,
            'Prepared view scope/permissions changed')
        reg = registration['origins'][origin]
        nid = reg['policies']['version_matched_synthetic']['nwm_component']
        gid = reg['glofas_component']
        history_ref = evidence.bind(view['history_file']['path'], view['history_file'])
        history_comparison = verify_view_history(history_ref['path'], origin, components[nid], components[gid])
        rows_checked = history_comparison['rows_checked']
        n = audit_nwm(origin, view, nwm_index[origin], evidence)
        g = audit_glofas(origin, view, glofas_index[origin], evidence)
        for source, detail, cid in [('nwm', n, nid), ('glofas', g, gid)]:
            h = history_prefix(components[cid], origin, nwm=source == 'nwm')
            require(h['rows'] == rows_checked, 'Registered history component scope changed')
            detail['history'] = dict(component_id=cid, component=component_refs[cid],
                actual_view_comparison=history_comparison, **h)
            row = dict(origin=origin, role=catalogue_row['role'], source_id=source+'_discharge',
                status='HOLD_SOURCE_ELIGIBILITY_WITH_NUMERICAL_SUPPORT_VERIFIED',
                availability_by_cutoff_established=False, information_cutoff_utc=origin+'T23:59:00Z',
                origin_view=view_ref, existing_history_view=history_ref,
                native_support=detail, **FLAGS)
            records.append(row)
            summary_rows.append(dict(origin=origin, role=catalogue_row['role'], source=source,
                forecast_days=8 if source == 'nwm' else 28, members=7 if source == 'nwm' else 51,
                member_days=56 if source == 'nwm' else 1428,
                UTC_numerical_support='PASS', actual_issue_utc=n['UTC_sample_support']['actual_issue_utc'] if source == 'nwm' else g['actual_issue_utc'],
                native_cadence_hours=n['UTC_sample_support']['cadence_hours'] if source == 'nwm' else 24,
                operational_version_declared=detail['version']['declared'],
                exact_native_edition='UNKNOWN', historical_component=cid, history_rows=rows_checked,
                history_end_numeric=origin, final_asof_eligible_endpoint='UNKNOWN',
                reach_or_grid='DECLARED_REACH_CORRESPONDENCE_UNRESOLVED' if source == 'nwm' else 'FIXED_GRID_NUMERIC_MAPPING_VERIFIED',
                historical_publication='UNKNOWN', forecast_publication='UNKNOWN',
                approved_historical_earlier_issue_fills=len(h.get('approved_earlier_issue_exceptions', [])),
                historical_forecast_fills_with_different_version=h.get('forecast_fill_rows_not_matching_origin_version', 0),
                accepted_source_release=False))
    require(len(records) == 102 and all(r['native_support'].get('complete_UTC_interval_support',
        r['native_support'].get('UTC_sample_support', {}).get('complete_UTC_sample_support')) for r in records),
        'Not all 102 source-origin numerical support rows passed')
    # Bind actual producer and all reused code. Immutable source identities are
    # rechecked after reading; a completed old numerical proof is not adoption.
    evidence.bind(Path(__file__))
    evidence.bind(Path(shared.__file__))
    evidence.bind(Path(shared.nwm.__file__))
    evidence.bind(repository/'scripts/prepare_origin_input_bundles.py')
    for ref in list(evidence.bindings.values()):
        evidence.bind(ref['path'], ref, maximum=shared.MAX_NATIVE if ref['bytes'] > shared.MAX_METADATA else shared.MAX_METADATA)
    return dict(kind='retained_hydrological_51_origin_criterion_audit_v1', schema_version=1,
        status='NUMERICAL_SUPPORT_VERIFIED_SOURCE_ELIGIBILITY_HELD', recorded_at_utc=datetime.now(timezone.utc).isoformat(),
        source_origin_rows=102, origins=51, NWM_member_days_verified=51*56,
        GloFAS_member_days_verified=51*1428, configuration=config_ref, catalogue=catalogue_ref,
        history_registration=registration_ref, numeric_history_view_rows_verified=sum(r['history_rows'] for r in summary_rows[::2]),
        requests_for_missing_evidence=[
            'NWM: documented geospatial correspondence between operational reach 17684066 and historical reach 17682474, including version-specific network identity.',
            'NWM: native numerical-edition identity and actual historical access/release evidence for each retrospective and forecast-fill component.',
            'GloFAS: numeric operational-edition mapping for retained operational requests/process identifiers, and historical numerical-edition/release evidence.',
            'Both products: publication latency and original source availability by each 23:59 UTC cutoff; current downloads and issue times are insufficient.',
            'NWM: retain version-labelled earlier-issued historical fills; do not describe every historical value as the origin forecast version.',
            'Historical discharge: extend sampled UTC semantics to full historical source intervals and eligible endpoints before source release.'],
        legacy_convention_note='Primary rows use source UTC and physical arithmetic averages. Existing article date-only/transformed comparisons remain separate and unchanged.',
        rows=records, compact_rows=summary_rows,
        evidence_bindings=sorted(evidence.bindings.values(), key=lambda r: r['path']), **FLAGS)


def write_report(report, output, runtime=BASE):
    output, parent = Path(output).absolute(), Path(runtime).resolve()/STAGE
    require(output.parent.resolve() == parent.resolve() and parent.is_dir() and not parent.is_symlink(),
        'Output must be a new direct child of the independent-input runtime stage')
    require(not output.exists() and not output.is_symlink(), 'Existing audit output cannot be replaced')
    data = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    require(len(data) <= MAX_REPORT, 'Audit report exceeds finite 4 MiB retained cap')
    output.mkdir()
    with (output/'audit.json').open('xb') as handle: handle.write(data)
    rows = report['compact_rows']
    with (output/'source_by_origin.csv').open('x', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    return [shared.Evidence().bind(output/name) for name in ('audit.json', 'source_by_origin.csv')]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['plan', 'audit'], nargs='?', default='plan')
    parser.add_argument('--repository-root', type=Path, default=ROOT)
    parser.add_argument('--runtime-root', type=Path, default=BASE)
    parser.add_argument('--output-dir', type=Path)
    args = parser.parse_args(argv)
    require((args.action == 'audit') == (args.output_dir is not None), 'Only explicit audit requires an exclusive output directory')
    if args.action == 'plan':
        print(json.dumps(dict(kind='hydrological_51_origin_audit_plan_v1', sources=['NWM', 'GloFAS'],
            origins=51, source_origin_rows=102, native_proof_cohorts=[28, 23],
            numerical_support_distinct_from_source_eligibility=True, **FLAGS), sort_keys=True)); return 0
    report = audit(args.repository_root, args.runtime_root)
    outputs = write_report(report, args.output_dir, args.runtime_root)
    print(json.dumps(dict(status=report['status'], origins=51, source_origin_rows=102,
        NWM_member_days_verified=report['NWM_member_days_verified'],
        GloFAS_member_days_verified=report['GloFAS_member_days_verified'], outputs=outputs, **FLAGS), sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
