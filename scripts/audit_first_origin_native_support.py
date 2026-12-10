#!/usr/bin/env python3
"""Offline audit of retained first-origin discharge support, without adoption.

Reuses the qualified USGS parser/quadrature and bounded prior native NWM and
GloFAS proofs. Rehashes their actual sources and inspects the small selected
records instead of repeating a 1.8-million-pair archive parse or all-origin GRIB
campaign. Numerical support, quality, version and publication remain separate.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import io
import json
import math
from pathlib import Path

import audit_usgs_qualifier_policy as gauge_quality
import origin_bundle_nwm as nwm
import qualify_usgs_utc_daily as gauge


ROOT = Path(__file__).resolve().parents[1]
BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
STAGE = 'common_input_release_20261209_r01/qualification_implementation_r01'
ORIGIN = '2021-01-23'
MAX_METADATA = 24*1024**2
MAX_NATIVE = 256*1024**2
FLAGS = dict(network_requests=0, provider_messages_sent=0, model_fits_started=0,
    fitting_authorized=False, source_adopted=False, input_release_promoted=False,
    article_changed=False, controller_mutated=False, reference_results_modified=False)
SOURCE_IDS = {'usgs_discharge', 'nwm_discharge', 'glofas_discharge',
    'gefs_forecast_precipitation', 'gefs_forecast_soil', 'cfs_historical_precipitation',
    'cfs_historical_soil', 'gefs_rolling_precipitation', 'gefs_rolling_soil'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def utc(value):
    require(isinstance(value, str), 'UTC timestamp must be explicit')
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(parsed.utcoffset() is not None and parsed.utcoffset().total_seconds() == 0,
        'Require explicit UTC, not a naive or shifted local timestamp')
    return parsed


def canonical_utc(value):
    return value.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


def interval_finished_by_cutoff(start, end, cutoff):
    left, right, deadline = map(utc, (start, end, cutoff))
    require(right-left == timedelta(days=1), 'Require one actual 24-hour UTC interval')
    return right <= deadline


def parse_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


class Evidence:
    """Streaming file hashes and finite metadata reads; no remote operation."""
    def __init__(self):
        self.bindings = {}

    def bind(self, path, expected=None, maximum=MAX_METADATA):
        path = Path(path).absolute()
        require(path.is_file() and not path.is_symlink(), 'Require a regular local retained file')
        before = path.stat()
        require(0 <= before.st_size <= maximum, 'Retained file exceeds its finite size bound')
        digest = hashlib.sha256()
        with path.open('rb') as handle:
            for raw in iter(lambda: handle.read(1024**2), b''):
                digest.update(raw)
        after = path.stat()
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'Retained source changed during read')
        ref = dict(path=str(path.resolve()), bytes=after.st_size, sha256=digest.hexdigest())
        if expected is not None:
            require(all(ref[key] == expected[key] for key in ('sha256', 'bytes') if key in expected),
                'Retained source identity changed')
            require(not expected.get('path') or Path(expected['path']).resolve() == path.resolve(),
                'Retained source path changed')
        old = self.bindings.get(str(path.resolve()))
        require(old is None or old == ref, 'Evidence changed between uses')
        self.bindings[str(path.resolve())] = ref
        return ref

    def document(self, path, expected=None):
        ref = self.bind(path, expected)
        raw = Path(ref['path']).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == ref['sha256'], 'Metadata changed after hashing')
        return parse_json(raw), ref

    def rows(self, path, expected=None):
        ref = self.bind(path, expected)
        raw = Path(ref['path']).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == ref['sha256'], 'CSV changed after hashing')
        reader = csv.DictReader(io.StringIO(raw.decode('utf-8')))
        require(reader.fieldnames is not None and len(reader.fieldnames) == len(set(reader.fieldnames)),
            'Missing or duplicated CSV fields')
        return list(reader), ref


def finite_matrix(rows, members, horizon, origin=ORIGIN):
    fields = ['target_date']+[f'member_{m:02d}' for m in members]
    expected = [(date.fromisoformat(origin)+timedelta(days=k)).isoformat() for k in range(1, horizon+1)]
    require(len(rows) == horizon and [r['target_date'] for r in rows] == expected and
        all(set(r) == set(fields) for r in rows), 'Forecast matrix dates or members changed')
    require(all(math.isfinite(float(r[key])) and float(r[key]) >= 0 for r in rows for key in fields[1:]),
        'Forecast matrix has invalid physical discharge')
    return {(r['target_date'], m): float(r[f'member_{m:02d}']) for r in rows for m in members}


def nwm_bin_support(rows, *, policy='source_utc', origin=ORIGIN):
    require(policy in ('source_utc', 'reference_date_only'), 'Unknown NWM timing policy')
    issue = utc(origin+'T00:00:00Z')
    expected = {((issue+timedelta(days=d)).date().isoformat(), m) for d in range(1, 9) for m in range(1, 8)}
    seen, incomplete, details = set(), [], []
    for row in rows:
        target, member = row['target_date'], int(row['member'])
        key = target, member
        require(key in expected and key not in seen, 'Missing, duplicate or unexpected NWM member/day')
        seen.add(key)
        start, end = utc(row['calendar_bin_start_utc']), utc(row['calendar_bin_end_exclusive_utc'])
        require(start == utc(target+'T00:00:00Z') and end-start == timedelta(days=1),
            'NWM daily interval is shifted or partial')
        source_hours = [int(x) for x in row['source_issue_hours_utc'].split(';')]
        effective_hours = [int(x) for x in row['effective_issue_hours_utc'].split(';')]
        require(source_hours == [12] and effective_hours == ([12] if policy == 'source_utc' else [0]),
            'NWM source/effective issue clock changed')
        first, last = utc(row['first_native_valid_time_utc']), utc(row['last_native_valid_time_utc'])
        lead_min, lead_max = int(row['lead_hours_min']), int(row['lead_hours_max'])
        effective = effective_hours[0]
        require(first == issue+timedelta(hours=effective+lead_min) and
            last == issue+timedelta(hours=effective+lead_max), 'NWM lead and declared timestamp disagree')
        require(start <= first <= last < end, 'NWM native samples fall outside their daily interval')
        count = int(row['unique_target_hours'])
        complete = (first == start and last == end-timedelta(hours=3) and count == 8 and
            int(row['native_point_count']) == 8 and lead_max-lead_min == 21)
        require(row['complete_calendar_day'] in ('True', 'False') and
            (row['complete_calendar_day'] == 'True') == complete, 'NWM recorded completeness is inconsistent')
        info = dict(target_date=target, member=member, complete_calendar_sample_grid=complete,
            samples=count, source_cycle_utc=12, effective_cycle_utc=effective,
            lead_hours=[lead_min, lead_max], first_declared_valid_utc=canonical_utc(first),
            last_declared_valid_utc=canonical_utc(last))
        details.append(info)
        if not complete:
            incomplete.append(info)
    require(seen == expected, 'Missing NWM member/day')
    return dict(policy=policy, member_days=len(seen), incomplete_member_days=incomplete,
        all_eight_days_complete=not incomplete, bins=details,
        continuous_time_integral_certified=False,
        declared_timestamps_are_actual_UTC=policy == 'source_utc')


def validate_glofas_header(header, issue, *, first_message=True):
    require(header.get('shortName') == 'dis24' and header.get('units') == 'm**3 s**-1' and
        header.get('stepType') == 'avg' and int(header.get('lengthOfTimeRange', -1)) == 24 and
        int(header.get('indicatorOfUnitForTimeRange', -1)) == 1,
        'GloFAS physical quantity or actual 24-hour operator changed')
    require(int(header['dataDate']) == int(issue.replace('-', '')) and int(header['dataTime']) == 0,
        'GloFAS issue day/cycle shifted')
    start, end = int(header['startStep']), int(header['endStep'])
    require(end-start == 24 and end % 24 == 0 and (not first_message or (start, end) == (0, 24)),
        'GloFAS interval is partial or shifted')
    valid = utc(issue+'T00:00:00Z')+timedelta(hours=end)
    require(int(header['validityDate']) == int(valid.strftime('%Y%m%d')) and
        int(header['validityTime']) == 0, 'GloFAS native validity does not match the interval endpoint')
    return dict(interval_hours=24, native_issue_utc=issue+'T00:00:00Z',
        first_interval_start_utc=issue+'T00:00:00Z', first_interval_end_utc=canonical_utc(valid),
        label_rule='label_actual_UTC_interval_start')


def version_disposition(declared, expected):
    require(declared is None or declared == expected, 'Declared version conflicts with registered chronology')
    return dict(declared=declared, expected_from_registered_chronology=expected,
        status='MISSING_DECLARATION' if declared is None else 'DECLARED_CHRONOLOGY_ONLY',
        exact_native_numerical_edition_certified=False, historical_publication_certified=False)


def evaluate_gauge_window(payload, start_utc, end_utc):
    """Convert bound midnight receipts to the existing parser's day interface."""
    start, end = utc(start_utc), utc(end_utc)
    require(start.hour == start.minute == start.second == start.microsecond == 0 and
        end.hour == end.minute == end.second == end.microsecond == 0 and end > start,
        'Gauge receipt must identify actual UTC midnight boundaries')
    start_day, end_day = start.date().isoformat(), end.date().isoformat()
    samples, metadata = gauge.parse_samples(payload, start_day, end_day)
    evaluated = gauge_quality.evaluate_window(samples, start_day, end_day,
        metadata['source_qualifier_definitions'])
    return samples, metadata, evaluated


def audit_nwm(runtime, config, evidence, *, declared_version=None):
    base = runtime/'origin_input_bundles_20261206_r01'
    manifest, manifest_ref = evidence.document(config['parent_nwm_manifest']['path'], config['parent_nwm_manifest'])
    require(manifest['contract']['time_policy'] == 'source_utc' and
        manifest['contract']['aggregation_scale'] == 'raw_cms' and
        manifest['model_fitting_executed'] is False, 'Primary NWM extraction convention changed')
    selected = manifest['origins'][ORIGIN]
    folder = base/'nwm_final'/('origin='+ORIGIN)
    bins, bins_ref = evidence.rows(folder/'daily_bins.csv', dict(sha256=selected['output_sha256']['daily_bins.csv']))
    support = nwm_bin_support(bins)
    require(support['all_eight_days_complete'], 'Primary NWM path does not have eight complete member-day grids')
    matrix, matrix_ref = evidence.rows(folder/'nws_members.csv', dict(sha256=selected['output_sha256']['nws_members.csv']))
    values = finite_matrix(matrix, range(1, 8), 8)
    proof_dir = base/'evidence/nwm_independent_forecast_daily'
    proof, proof_ref = evidence.document(proof_dir/'receipt.json')
    require(proof['passed'] is True and proof['network_access_used'] is False and
        proof['model_fitting_executed'] is False and proof['archive_pairs_scanned'] == 1832084 and
        proof['supplemental_study_origin_keys'] == [], 'Prior NWM native proof is not qualified')
    archive_ref = evidence.bind(config['nwm_archive']['path'], config['nwm_archive'], maximum=MAX_NATIVE)
    require(proof['archive_sha256'] == archive_ref['sha256'] and
        manifest['source_archive']['sha256'] == archive_ref['sha256'], 'NWM native proof uses another archive')
    evidence.bind(proof['restricted_parser_path'], dict(sha256=proof['restricted_parser_sha256']))
    evidence.bind(proof_dir/'check_nwm_forecasts.py', dict(sha256=proof['validator_sha256']))
    evidence.bind(proof['stage_manifest_path'], dict(sha256=proof['stage_manifest_sha256']))
    old = [r for r in proof['origins'] if r['origin'] == ORIGIN]
    require(len(old) == 1 and old[0]['passed'] and old[0]['source_cycle_utc'] == 12 and
        old[0]['hours_per_calendar_day'] == list(range(0, 24, 3)) and
        old[0]['matrix_sha256'] == matrix_ref['sha256'], 'Prior native proof does not bind the primary January matrix')
    evidence.bind(old[0]['matrix_path'], dict(sha256=old[0]['matrix_sha256']))
    comparisons, comparison_ref = evidence.rows(proof_dir/'member_day_comparisons.csv',
        dict(sha256=proof['comparison_csv_sha256']))
    selected_comparisons = [r for r in comparisons if r['origin'] == ORIGIN]
    require(len(selected_comparisons) == 56, 'NWM native comparison scope changed')
    compared = set()
    for row in selected_comparisons:
        key = row['target_date'], int(row['member'])
        require(key in values and key not in compared and int(row['native_hour_count']) == 8,
            'Missing or duplicated native NWM comparison')
        compared.add(key)
        actual, native = float(row['staged_mean_cms']), float(row['independent_raw_mean_cms'])
        require(math.isfinite(native) and native >= 0 and values[key] == actual and
            abs(native-actual) <= proof['absolute_tolerance_cms'] and
            float(row['absolute_difference_cms']) == abs(native-actual), 'NWM native arithmetic proof differs')
    legacy_dir = base/'nwm_pilot/reference_replay_final'
    legacy, legacy_ref = evidence.document(legacy_dir/'manifest.json')
    require(legacy['contract']['time_policy'] == 'reference_date_only' and
        legacy['contract']['partial_last_day_allowed_only_for_reference_replay'] is True,
        'Legacy NWM comparison no longer has its explicitly separate convention')
    legacy_bins, legacy_bins_ref = evidence.rows(legacy_dir/('origin='+ORIGIN)/'daily_bins.csv',
        dict(sha256=legacy['origins'][ORIGIN]['output_sha256']['daily_bins.csv']))
    legacy_support = nwm_bin_support(legacy_bins, policy='reference_date_only')
    return dict(status='NUMERICAL_UTC_SAMPLE_SUPPORT_VERIFIED', forecast_support=support,
        native_archive=archive_ref, prior_native_proof=proof_ref, native_archive_reparsed=False,
        prior_native_archive_pairs_checked=proof['archive_pairs_scanned'], native_member_days_compared=56,
        arithmetic_scale='physical_m3_per_second', complete_day8_in_primary_source_utc=True,
        native_grid_is_discrete_samples_not_exact_time_integral=True,
        reach=dict(declared_operational_feature_id=manifest['contract']['declared_operational_reach_id'],
            scalar_archive_itself_encodes_reach=False, independent_geospatial_correspondence='UNRESOLVED'),
        version=version_disposition(declared_version, nwm.forecast_version(date.fromisoformat(ORIGIN))),
        publication=dict(status='UNKNOWN', availability_by_cutoff_established=False,
            issue_time_is_not_publication_evidence=True),
        current_evidence=[manifest_ref, bins_ref, matrix_ref, comparison_ref],
        legacy_comparison=dict(manifest=legacy_ref, bins=legacy_bins_ref,
            support=legacy_support, legacy_partial_day8_not_a_primary_source_gap=True))


def audit_gauge(runtime, evidence):
    folder = runtime/'usgs_utc_daily_qualification_20261207_r02'
    receipt, receipt_ref = evidence.document(folder/'receipt.json')
    require(receipt['kind'] == 'bounded_usgs_subdaily_utc_qualification' and receipt['site_id'] == '11160500' and
        receipt['maximum_gap_seconds'] == 3600 and receipt['full_1993_history_qualified'] is False,
        'Wrong retained gauge probe')
    freeze, _ = evidence.document(receipt['source_freeze']['path'], receipt['source_freeze'])
    evidence.bind(freeze['frozen_source']['path'], freeze['frozen_source'])
    require(gauge_quality.function_identity(freeze['frozen_source']['path']) ==
        gauge_quality.function_identity(gauge.__file__), 'Qualified gauge quadrature changed')
    windows, daily = [], []
    for name in ('1993_start', '2010_start', '202101_pre_origin'):
        row = next(r for r in receipt['windows'] if r['name'] == name)
        require(row['status'] == 'native_window_captured', 'Required gauge window is unavailable')
        body, _ = evidence.document(row['response']['path'], row['response'])
        samples, metadata, evaluated = evaluate_gauge_window(body, row['start_utc'], row['end_utc'])
        evidence.bind(row['samples']['path'], row['samples'])
        gauge_quality.csv_matches(row['samples']['path'], samples)
        evidence.bind(row['utc_daily']['path'], row['utc_daily'])
        gauge_quality.csv_matches(row['utc_daily']['path'], [r['baseline'] for r in evaluated['days']])
        windows.append(dict(name=name, start=row['start_utc'], end_exclusive=row['end_utc'],
            native_unit=metadata['native_unit'], conversion_to_cms=metadata['conversion_to_cms'],
            native_qualifier_definitions=metadata['source_qualifier_definitions'], **evaluated))
        daily.extend(r['baseline'] for r in evaluated['days'])
    return dict(status='BOUNDED_NATIVE_UTC_QUADRATURE_REPRODUCED', prior_probe=receipt_ref,
        windows=windows, bounded_complete_days=sum(r['qualification_complete'] for r in daily),
        probe_dates=[r['date'] for r in daily],
        latest_numerically_finished_probe_day=max(r['date'] for r in daily if r['qualification_complete']),
        latest_asof_published_response_day=None, full_history_UTC_masks_qualified=False,
        qualification_maximum_gap_seconds=3600, scientific_quality_policy_adopted=False,
        original_publication_vintage_reconstructed=False,
        cutoff_day_T_structurally_unavailable=not interval_finished_by_cutoff(ORIGIN+'T00:00:00Z',
            '2021-01-24T00:00:00Z', ORIGIN+'T23:59:00Z'),
        publication=dict(status='UNKNOWN', approved_today_is_not_historical_publication_evidence=True),
        daily=daily)


def audit_glofas(runtime, evidence, *, declared_version=None):
    folder = runtime/'origin_input_bundles_20261206_r01/evidence/glofas_native_provenance'
    proof, proof_ref = evidence.document(folder/'receipt.json')
    require(proof['passed'] is True and proof['network_access_used'] is False and
        proof['model_fitting_executed'] is False, 'Prior GloFAS native proof is not qualified')
    evidence.bind(folder/'check_glofas_native.py', dict(sha256=proof['validator_sha256']))
    selected = [r for r in proof['origins'] if r['origin'] == ORIGIN]
    require(len(selected) == 1, 'Missing or duplicate January GloFAS proof')
    row = selected[0]
    require(row['passed'] is True and row['native_messages'] == 1530 and row['compared_member_days'] == 1428 and
        row['native_24hour_mean_interval_verified'] is True and
        row['numeric_operational_version_certified'] is False, 'GloFAS native scope or limitation changed')
    native_ref = evidence.bind(row['native_grib']['path'], row['native_grib'])
    request, request_ref = evidence.document(row['request']['path'], row['request'])
    require(request['system_version'] == 'operational' and
        request['variable'] == 'river_discharge_in_the_last_24_hours' and
        date(int(request['year']), int(request['month']), int(request['day'])).isoformat() == ORIGIN and
        request['leadtime_hour'] == [str(k) for k in range(24, 721, 24)] and
        set(request['product_type']) == {'control_forecast', 'ensemble_perturbed_forecasts'},
        'GloFAS request differs from actual retained source contract')
    matrix, matrix_ref = evidence.rows(row['cached_csv']['path'], row['cached_csv'])
    finite_matrix(matrix, range(51), 28)
    support = validate_glofas_header(row['native_first_header'], ORIGIN)
    require(row['target_label_rule_verified'] == 'target_date=issue+endStep_hours−24hours; label interval start' and
        row['maximum_float32_vs_cached_difference_cms'] <= 1e-10, 'GloFAS prior interval/value proof changed')
    headers, headers_ref = evidence.document(runtime/'historical_discharge_clock_20261207_r01/native_interval_headers.json')
    history = [r for r in headers['records'] if r['kind'] == 'historical' and r['header']['dataDate'] == 20210101]
    require(len(history) == 1, 'Retained January historical GloFAS header is missing')
    evidence.bind(history[0]['source']['path'], history[0]['source'])
    history_support = validate_glofas_header(history[0]['header'], '2021-01-01')
    return dict(status='RETAINED_NATIVE_24H_SUPPORT_VERIFIED', prior_native_proof=proof_ref,
        native_grib=native_ref, request=request_ref, cached_matrix=matrix_ref,
        native_messages_previously_verified=1530, required_member_days=1428,
        member_numbers=list(range(51)), target_interval_end_leads=list(range(48, 697, 24)),
        interval_support=support, actual_native_GRIBs_redecoded=False,
        full_prior_GRIB_proof_reused_by_exact_identity=True,
        fixed_cell=proof['global_cell'],
        historical_sample=dict(evidence=headers_ref, native=history[0]['source'],
            support=history_support, complete_1993_prefix_temporal_semantics_certified=False),
        version=version_disposition(declared_version, '2.2'), historical_family_label='glofas_hist_v21_htessel_cons',
        hydrological_model=request['hydrological_model'],
        publication=dict(status='UNKNOWN', availability_by_cutoff_established=False,
            historical_consolidation_endpoint=None,
            current_download_date_does_not_certify_original_release=True))


def history_support(rows):
    expected = [(date(1993, 1, 1)+timedelta(days=k)).isoformat() for k in
        range((date.fromisoformat(ORIGIN)-date(1993, 1, 1)).days+1)]
    require([r['date'] for r in rows] == expected, 'First-origin history calendar is missing, shifted or duplicated')
    result = {}
    for name, value_key, source_key in [('usgs', 'usgs_cms', 'usgs_cms_source_id'),
        ('nwm', 'nws_cms', 'nws_cms_source_id'), ('glofas', 'glofas_cms', 'glofas_cms_source_id')]:
        missing, invalid = [], []
        for row in rows:
            raw = row[value_key]
            if raw == '': missing.append(row['date'])
            elif not math.isfinite(float(raw)) or float(raw) < 0: invalid.append(row['date'])
        result[name] = dict(rows=len(rows), start=expected[0], end=expected[-1],
            missing_value_dates=missing, invalid_value_dates=invalid,
            retained_source_id_counts=dict(Counter(r[source_key] for r in rows)),
            numerical_full_calendar_present=not missing and not invalid,
            numerical_rows_are_not_asof_eligible_response_masks=True,
            asof_publication_qualified=False, final_eligible_endpoint=None)
    exception_rows = [r for r in rows if r['nwm_approved_earlier_issue_exception'] == 'True']
    for row in exception_rows:
        require(row['date'] in nwm.KNOWN_EXCEPTION_PAIRS and
            (row['nwm_issue_date'], int(float(row['nwm_issue_exception_approved_cycle_hour_utc']))) ==
            nwm.KNOWN_EXCEPTION_PAIRS[row['date']], 'Historical NWM exception differs from its approved source')
    result['approved_NWM_exception_dates'] = [r['date'] for r in exception_rows]
    result['gauge_clock'] = 'Existing usgs_daily_flow dates are local-day source labels; full UTC replacement is not prepared.'
    result['full_UTC_source_release_accepted'] = False
    return result


def audit(repository=ROOT, runtime=BASE):
    repository, runtime = Path(repository).resolve(), Path(runtime).resolve()
    evidence = Evidence()
    config, config_ref = evidence.document(repository/'config/calibration_input_preparation_20261207.json')
    require(config['common_start'] == '1993-01-01' and config['origins'][0]['date'] == ORIGIN and
        config['origins'][0]['role'] == 'calibration' and len(config['origins']) == 51 and
        dict(Counter(r['role'] for r in config['origins'])) ==
        dict(calibration=21, separation=3, assessment=23, illustration=4),
        'First-origin study definition changed')
    origin, origin_ref = evidence.document(runtime/'calibration_preparation_20261207_r01/inputs'/('origin='+ORIGIN)/'manifest.json')
    require(origin['origin'] == ORIGIN and origin['start'] == '1993-01-01' and
        origin['model_fitting_authorized'] is False, 'Retained first-origin preparation changed')
    rows, history_ref = evidence.rows(origin['history_file']['path'], origin['history_file'])
    history = history_support(rows)
    gauge_report = audit_gauge(runtime, evidence)
    versions = origin.get('operational_version_labels', {})
    nwm_report = audit_nwm(runtime, config, evidence, declared_version=versions.get('nwm'))
    glofas_report = audit_glofas(runtime, evidence, declared_version=versions.get('glofas'))
    candidate, candidate_ref = evidence.document(runtime/'common_input_release_20261209_r01/first_origin_source_packet.r02/source_register_draft.json')
    require(candidate['kind'] == 'weather_source_origin_candidate_register' and
        candidate['status'] == 'candidate' and candidate['release_scope']['origins'] == [ORIGIN] and
        candidate['release_scope']['source_ids'] == sorted(SOURCE_IDS) and
        len(candidate['records']) == 9 and {r['source_id'] for r in candidate['records']} == SOURCE_IDS and
        all(r['origin'] == ORIGIN and r['status'] == 'held' and
            r['availability_by_cutoff_established'] is False for r in candidate['records']),
        'Require the unchanged held first-origin candidate register')
    criteria = dict(usgs_discharge=dict(native_UTC_probe='REPRODUCED_9_DAYS_ONLY', full_UTC_history='UNQUALIFIED',
            scientific_quality_policy='UNADOPTED', numerical_edition='UNKNOWN', publication='UNKNOWN'),
        nwm_discharge=dict(forecast_UTC_sample_support='VERIFIED_8_DAYS_7_MEMBERS',
            historical_numeric_calendar='PRESENT_BUT_EDITION_UNQUALIFIED', reach='DECLARED_NOT_IN_SCALAR_ARCHIVE',
            version=nwm_report['version']['status'], publication='UNKNOWN'),
        glofas_discharge=dict(forecast_UTC_interval_support='VERIFIED_28_DAYS_51_MEMBERS',
            historical_sample_UTC_interval='VERIFIED_JANUARY_SAMPLE_ONLY',
            version=glofas_report['version']['status'], publication='UNKNOWN'))
    view = []
    for row in candidate['records']:
        view.append(dict(source_id=row['source_id'], origin=ORIGIN, status='held',
            availability_by_cutoff_established=False,
            native_support_criteria=criteria.get(row['source_id'], dict(status='UNCHANGED_WEATHER_HOLD')),
            inherited_blockers=row['blockers']))
    code_refs = [evidence.bind(Path(module.__file__)) for module in (nwm, gauge, gauge_quality)]
    # Verify every retained anchor again after source inspection. This does not
    # reinterpret a current file timestamp as past publication evidence.
    for ref in list(evidence.bindings.values()):
        evidence.bind(ref['path'], ref, maximum=MAX_NATIVE if ref['bytes'] > MAX_METADATA else MAX_METADATA)
    return dict(kind='first_origin_retained_native_support_audit_v1', schema_version=1,
        status='HOLD_SOURCES_WITH_NUMERICAL_SUPPORT_ASSESSED', origin=ORIGIN,
        recorded_at_utc=datetime.now(timezone.utc).isoformat(),
        information_cutoff_utc=ORIGIN+'T23:59:00Z', accepted_common_input_release=False,
        gauge=gauge_report, nwm=nwm_report, glofas=glofas_report, existing_history=history,
        source_criteria=view, candidate_register=candidate_ref,
        configuration=config_ref, origin_manifest=origin_ref, history_file=history_ref,
        reused_parsers_and_quadrature=code_refs,
        evidence_bindings=sorted(evidence.bindings.values(), key=lambda r: r['path']), **FLAGS)


def write_report(report, output, runtime=BASE):
    output = Path(output).absolute()
    stage = Path(runtime).resolve()/STAGE
    require(output.parent.resolve() == stage.resolve() and not stage.is_symlink(),
        'Output must be a new direct child of the named qualification stage')
    require(stage.is_dir() and not output.exists() and not output.is_symlink(),
        'Require existing qualification stage and new exclusive output directory')
    output.mkdir()
    path = output/'audit.json'
    with path.open('x') as handle:
        json.dump(report, handle, sort_keys=True, indent=2, allow_nan=False); handle.write('\n')
    return Evidence().bind(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['plan', 'audit'], nargs='?', default='plan')
    parser.add_argument('--repository-root', type=Path, default=ROOT)
    parser.add_argument('--runtime-root', type=Path, default=BASE)
    parser.add_argument('--output-dir', type=Path)
    args = parser.parse_args(argv)
    require((args.action == 'audit') == (args.output_dir is not None),
        'Only explicit audit accepts and requires an output directory')
    if args.action == 'plan':
        print(json.dumps(dict(kind='first_origin_retained_native_support_plan_v1', origin=ORIGIN,
            sources=['USGS', 'NWM', 'GloFAS'], qualification_scopes=['UTC_support', 'quantity', 'version',
                'quality_and_masks', 'publication'], source_editions_qualified=False,
            native_archive_reparse_required=False, writes_performed=False, **FLAGS), sort_keys=True))
        return 0
    result = audit(args.repository_root, args.runtime_root)
    output = write_report(result, args.output_dir, args.runtime_root)
    print(json.dumps(dict(status=result['status'], origin=ORIGIN, output=output,
        accepted_common_input_release=False, **FLAGS), sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
