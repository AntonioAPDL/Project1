#!/usr/bin/env python3
"""Small-file acquisition specification supplement; stdout only, no authority.

Reuse the frozen first-origin envelope and price arithmetic. Historical
snapshots remain unchanged; neither current-edition coverage nor a prospective
abort ceiling supplies historical publication evidence or execution permission.
"""
from __future__ import annotations

import argparse
from datetime import date
from fractions import Fraction
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import prepare_first_origin_acquisition_envelope as envelope
import price_first_qualified_bundle as pricing

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
PATHS = {
    'envelope': BASE/'source_evidence_resolution_20261210_r01/evidence/nwm_loader_r01/acquisition_followup_r01/prospective_envelopes.r01.json',
    'january1993': BASE/'overnight_input_preparation_20261210_r01/usgs_month_r01/receipt.json',
    'january2010_original': BASE/'physical_input_readiness_20261210_r01/gauge/201001/receipt.json',
    'january2010_reconciliation': BASE/'physical_input_readiness_20261210_r01/gauge/array_qualifier_reconciliation_r01/receipt.json',
    'december2022': BASE/'physical_input_readiness_20261210_r01/gauge/202212/receipt.json',
    'verification_policy': BASE/'source_shared_release_20261210_r01/history/verification_policy_r01/receipt.json',
    'verification_replay': BASE/'source_shared_release_20261210_r01/history/verification_policy_r01/independent_replay.json',
}
require, integer = pricing.require, pricing.integer
UNKNOWN_TOTALS = ('full_bundle_attempts_cap', 'full_bundle_response_body_bytes_cap',
    'full_bundle_response_header_bytes_cap', 'full_bundle_retention_bytes_cap',
    'full_bundle_peak_disk_bytes_cap')


def checked_envelope(value, evidence):
    require(value['kind'] == 'first_origin_prospective_acquisition_envelopes_v1'
        and integer(value['schema_version']) == 1 and value['release_status'] == 'HELD'
        and value['first_origin'] == '2021-01-23', 'Held first-origin envelope required')
    require(all(value[k] is None for k in UNKNOWN_TOTALS), 'Unknown bundle costs must remain null')
    require(all(value[k] is False for k in ('accepted_for_model_inputs', 'source_adopted',
        'full_history_acquisition_authorized', 'fitting_authorized', 'old_candidate_ceiling_increased')),
        'Existing source and execution holds changed')
    require(all(integer(value[k]) == 0 for k in ('network_requests', 'native_arrays_read',
        'model_fits_started', 'real_origin_mappings_run')), 'Offline snapshot scope changed')
    require(len(value['components']) == 8 and
        {r['component'] for r in value['components']} == set(envelope.COMPONENTS),
        'Eight distinct original components required')
    price = evidence.checked(value['pricing_snapshot'])
    envelope.validate_price(price)
    for ref, imported in ((value['source'], envelope.__file__),
            (value['pricing_producer'], pricing.__file__)):
        evidence.raw(ref['path'], ref)
        actual = evidence.raw(Path(imported).resolve())[1]
        require(all(actual[k] == ref[k] for k in ('bytes', 'sha256')),
            'Imported source differs from frozen envelope arithmetic')
    prefix = next(r for r in value['components'] if r['component'] == envelope.COMPONENTS[1])
    require(prefix['alternative_envelopes'] == [envelope.nldas_scenario(),
        envelope.nldas_scenario(science_retries=1)], 'Inherited NLDAS alternatives changed')
    return prefix['alternative_envelopes']


def gauge_samples(documents, refs, evidence):
    early, original, repaired, recent = (documents[k] for k in
        ('january1993', 'january2010_original', 'january2010_reconciliation', 'december2022'))
    require(early['status'] == recent['status'] == 'DIAGNOSTIC_MONTH_CAPTURED'
        and original['status'] == 'HOLD' and repaired['status'] == 'DIAGNOSTIC_MONTH_RECONCILED',
        'Preserved diagnostic and qualifier-repair dispositions required')
    require(repaired['original_receipt'] == refs['january2010_original']
        and repaired['original_native_archive'] == original['native_archive']
        and integer(repaired['new_network_requests']) == integer(repaired['old_requests_retried']) == 0
        and repaired['original_status_preserved'] == 'HOLD', 'January reconciliation ancestry changed')
    early_plan = evidence.checked(early['plan'])
    require(early_plan['parent'] == early['parent'], 'January1993 selected-series ancestry changed')
    selected = early_plan['parent']['selected_series']; metadata = selected['metadata']
    series = '81fdf73e98614040959b5c3b2dcc7423'
    require(selected['time_series_id'] == series and metadata['id'] == series
        and metadata['monitoring_location_id'] == 'USGS-11160500'
        and metadata['parameter_code'] == '00060' and metadata['statistic_id'] == '00011'
        and metadata['unit_of_measure'] == 'ft^3/s'
        and metadata['computation_identifier'] == 'Instantaneous'
        and metadata['computation_period_identifier'] == 'Points',
        'Exact gauge/series/quantity/instantaneous-point identity required')
    records = []
    for name, start, end, summary_owner, native_owner, task in (
            ('january1993', '1993-01-01', '1993-02-01', early, early, early_plan['task']),
            ('january2010', '2010-01-01', '2010-02-01', repaired, original, original['task']),
            ('december2022', '2022-12-01', '2023-01-01', recent, recent, recent['task'])):
        url = urlparse(task['url'])
        require(task['method'] == 'GET' and task['start_day'] == start and task['end_exclusive'] == end
            and url.scheme == 'https' and url.netloc == 'api.waterdata.usgs.gov'
            and url.path == '/ogcapi/v1/collections/continuous/items' and not url.fragment
            and parse_qs(url.query, strict_parsing=True) == dict(f=['json'], time_series_id=[series],
                datetime=[start+'T00:00:00Z/'+end+'T00:00:00Z'], limit=['10000']),
            'Exact monthly UTC request and qualified series required')
        summary, account, archive = summary_owner['summary'], native_owner['accounting'], native_owner['native_archive']
        require(integer(summary['requested_days']) == integer(summary['numerically_complete_days']) == 31
            and integer(summary['native_points']) == (2976 if name == 'january2010' else 2977),
            'Three reviewed numerical month summaries required')
        if name == 'january1993':
            # The first pilot predates explicit first/last summary fields. Its
            # exact bound UTC query and complete-month outcome remain evidence;
            # do not invent later-schema endpoint fields for that old receipt.
            require(early['kind'] == 'usgs_utc_history_diagnostic_month_pilot_v1'
                and early['full_month_numerically_complete'] is True
                and summary['missing_or_incomplete_days'] == [], 'Early complete-month scope changed')
        if name != 'january1993' or 'first_native_timestamp_utc' in summary or 'last_native_timestamp_utc' in summary:
            require(summary['first_native_timestamp_utc'] == start+'T00:00:00+00:00'
                and summary['last_native_timestamp_utc'] == end+'T00:00:00+00:00',
                'Recorded native UTC endpoints differ')
        require(account['within_limits'] is True and account['unsettled_or_ambiguous'] is False
            and integer(account['costs']['attempts']) == 1
            and integer(account['costs']['uncertain_body']) == integer(account['costs']['uncertain_header']) == 0,
            'Only settled diagnostic costs can supply empirical rates')
        require(all(summary_owner[k] is False for k in ('source_adopted',
            'historical_source_release', 'quality_policy_adopted', 'fitting_authorized')),
            'Month diagnostics cannot become adopted training history')
        for key in ('uncompressed_bytes',): integer(archive[key])
        pricing.reference_shape(archive['gzip'])
        require(0 < archive['uncompressed_bytes'] <= integer(account['costs']['body'])
            <= integer(task['max_body_bytes']) and archive['gzip']['bytes'] > 0
            and 0 < integer(account['costs']['header']) <= 16*1024,
            'Positive bounded native and wire measurements required')
        records.append(dict(month=name, points=summary['native_points'],
            body_bytes=integer(account['costs']['body']), header_bytes=integer(account['costs']['header']),
            native_bytes=archive['uncompressed_bytes'], gzip_bytes=archive['gzip']['bytes'],
            numerical_days=31, strict_candidate_days=integer(summary['approved_no_other_flag_candidate_days']),
            exact_utc_query_checked=True, endpoint_summary_fields_present='first_native_timestamp_utc' in summary,
            native_descriptor=archive, native_content_rehashed_here=False))
    require(sum(r['strict_candidate_days'] for r in records) == 92, 'Diagnostic quality count changed')
    return records


def gauge_scenarios(samples, recent):
    """Reuse calendar/page arithmetic; update only empirical rates from 3 months."""
    rates = {key: max(Fraction(r[key], r['points']) for r in samples)
        for key in ('body_bytes', 'native_bytes', 'gzip_bytes')}
    scopes = []
    for name, last in (('FIRST_ORIGIN_ELIGIBLE_TRAINING_CALENDAR', date(2021, 1, 22)),
            ('ALL_ORIGIN_UNION_INCLUDING_LATER_VERIFICATION', date(2023, 1, 22))):
        months = pricing.month_days(date(1993, 1, 1), last)
        rows = pricing.gauge_scenarios(months, recent)
        for row in rows:
            points = row['monthly_requested_points_including_shared_midnights']
            for output, rate in (('estimated_body_bytes', rates['body_bytes']),
                    ('estimated_uncompressed_native_bytes', rates['native_bytes']),
                    ('estimated_gzip_native_bytes', rates['gzip_bytes'])):
                row[output] = pricing.ceil_ratio(rate.numerator*points, rate.denominator)
            row['estimated_header_bytes'] = max(r['header_bytes'] for r in samples) * row['theoretical_page_requests_at_10000_points']
            row.update(rate_basis='Exact maximum observed per-point ratios across three retained diagnostic months',
                theoretical_pages_are_not_an_executable_pagination_inventory=True,
                duplicated_month_boundaries_are_charged=True)
        scopes.append(dict(scope=name, start='1993-01-01', last_target=last.isoformat(),
            scenarios=rows, full_component_request_attempts_cap=None,
            full_component_response_body_bytes_cap=None, full_component_retention_bytes_cap=None,
            full_component_peak_disk_bytes_cap=None, acquisition_authorized=False))
    return scopes


def verification_scope(policy, replay, reference):
    require(policy['kind'] == 'verification_quality_policy_release_v1'
        and policy['status'] == 'OUTCOME_QUALITY_POLICY_APPLIED' and policy['policy_adopted'] is True
        and policy['policy_id'] == 'approved_utc_discharge_allow_revised_exclude_estimated_v1',
        'Adopted verification-only policy required')
    expected = dict(unique_dates=729, origin_target_pairs=1428, numerical_days=721,
        numerical_pairs=1414, primary_days=719, primary_pairs=1410,
        strict_sensitivity_days=718, strict_sensitivity_pairs=1408)
    require(all(integer(policy[k]) == n for k, n in expected.items())
        and all(integer(replay[k]) == n for k, n in expected.items()), 'Verification summary counts changed')
    require(replay['kind'] == 'independent_verification_quality_policy_replay_v1'
        and replay['status'] == 'PASS' and replay['parent_receipt'] == reference
        and policy['training_use_permitted'] is False and replay['training_use_permitted'] is False
        and policy['comparison_mask_final'] is False and replay['comparison_mask_final'] is False,
        'Verification replay or training restriction changed')
    return dict(**expected, policy_id=policy['policy_id'], policy_adopted=True,
        role='VERIFICATION_OUTCOMES_ONLY', training_use_permitted=False, comparison_mask_final=False,
        native_forecast_support_intersection_still_required=True,
        summary_references_checked_here=True, native_archives_replayed_here=False)


def build(*, paths=None):
    selected = PATHS if paths is None else paths
    require(set(selected) == set(PATHS), 'Exact bounded summary set required')
    evidence = pricing.Evidence()
    loaded = {name: evidence.document(path) for name, path in selected.items()}
    documents, refs = ({k: v[i] for k, v in loaded.items()} for i in (0, 1))
    policies = checked_envelope(documents['envelope'], evidence)
    samples = gauge_samples(documents, refs, evidence)
    choices = []
    for policy in policies:
        storage = policy['storage']
        choices.append(dict(policy=policy,
            policy_content_scratch_plus_provisional_padding_bytes=sum(storage[k] for k in
                ('retained_packet_bytes_cap', 'concurrent_scratch_bytes_cap', 'provisional_block_padding_bytes')),
            actual_peak_disk_bytes=None, filesystem_directory_inode_metadata_bytes=None,
            old_reservations_and_free_space_still_required=True,
            private_authentication_discarded_but_wire_cost_charged=True,
            exact_queries_native_metadata_and_independent_daily_replay_required=True,
            coalesced_aggregate_ledger_executor_implemented=False,
            new_full_history_executor_and_offline_failure_tests_still_required=True))
    own = evidence.raw(Path(__file__).resolve())[1]
    report = dict(kind='historical_acquisition_readiness_supplement_v1', schema_version=1,
        source=own, source_snapshot=refs['envelope'], disposition='PREPARATION_COMPLETE_ACQUISITION_HELD',
        inherited_envelope_modified=False, prior_spent_costs_reconciled_again=False,
        unknown_cost_is_not_zero=True, cache_credit_bytes=0,
        nldas_prefix=dict(months=333, target_days=10130, start='1993-01-01', end='2020-09-25',
            closing_support='2020-09-26T00:00:00Z', alternatives_not_additive=True, alternatives=choices,
            scientific_source_adopted=False, historical_edition_and_publication_still_required=True),
        gauge=dict(diagnostic_months=samples, diagnostic_unique_days=93,
            diagnostic_strict_candidate_days=92, diagnostic_quality_policy_adopted=False,
            repeat_completed_month_pilot_recommended=False,
            scopes=gauge_scenarios(samples, documents['december2022']),
            next_step='Resolve training-edition/quality/publication and exact retained reuse; then enumerate a finite acquisition and jointly admit storage.',
            pagination=dict(initial_page_limit=10000, automatically_follow_next_link=False,
                preflight_feature_density_does_not_guarantee_completeness=True,
                unexpected_next_link_or_incomplete_count='HOLD_PRESERVE_NATIVE_NO_AUTOMATIC_CONTINUATION',
                qualified_resumption_and_duplicate_boundary_checks_required_before_paging=True),
            native_retention='One immutable lossless gzip per exact native response; raw and gzip hashes; never discard original qualifier fields.',
            derived_retention='One shared UTC daily table and provenance/quality/availability masks; origin/model manifests reference it.',
            no_second_plaintext_native_disk_copy=True,
            scratch_and_worker_memory_must_be_admitted_separately=True,
            publication_unknown_is_not_a_completed_training_observation=True),
        verification_outcomes=verification_scope(documents['verification_policy'],
            documents['verification_replay'], refs['verification_policy']),
        joint_peak_disk=dict(actual_peak_bytes=None,
            formula='existing retained allocated bytes + all still-binding unused reservations + new native/derived/control allocation including filesystem overhead + maximum concurrent scratch + in-flight uncertain exposure + minimum physical free-space reserve',
            reservations_must_be_deduplicated_by_identity=True, settled_native_bytes_not_double_counted=True,
            measured_old_campaign_reservation_released=False, fresh_actual_filesystem_admission_required=True),
        metadata_only=True, network_requests=0, native_arrays_read=0, native_archives_decompressed=0,
        full_history_acquisition_authorized=False, accepted_for_model_inputs=False,
        source_adopted=False, fitting_authorized=False, model_fits_started=0,
        runtime_locks_acquired=0, runtime_files_written=0, inherited_clocks_changed=False,
        new_execution_expiry_utc=None, **{k: None for k in UNKNOWN_TOTALS})
    for ref in list(evidence.refs.values()): evidence.raw(ref['path'], ref)
    report.update(small_file_identities=list(evidence.refs.values()), metadata_read_bytes=evidence.read_bytes,
        verification_scope='Small summary/source identities and arithmetic only; no native archives, CSV data or large ledgers opened.')
    require(len(json.dumps(report, allow_nan=False).encode()) <= 128*1024, 'Compact supplement report exceeded')
    return report


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(build(), indent=2, sort_keys=True, allow_nan=False))


if __name__ == '__main__': main()
