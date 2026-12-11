#!/usr/bin/env python3
"""Offline prospective acquisition policies; stdout only, never authorization."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import price_first_qualified_bundle as pricing
from price_first_qualified_bundle import Evidence, integer, normal_cost, reference_shape, require, unique_spent_packets

PRICE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_evidence_resolution_20261210_r01/evidence/nwm_loader_r01/first_bundle_pricing.r01.json')
KIB = 1024
MIB = 1024**2
COMPONENTS = ('gauge_history', 'nldas_prefix_rain_and_soil_with_authentication',
    'gefs_recent_weather', 'gefs_future_weather', 'nwm_history', 'nwm_future', 'glofas_history', 'glofas_future')
FLAGS = dict(accepted_for_model_inputs=False, source_adopted=False,
    full_history_acquisition_authorized=False, fitting_authorized=False,
    network_requests=0, native_arrays_read=0, model_fits_started=0, real_origin_mappings_run=0)
RUNTIME_RULES = dict(stream_raw_wire_headers_and_body=True, framing_and_error_bytes_count=True,
    reserve_before_every_attempt=True, retain_failed_and_truncated_attempts=True,
    unsettled_attempt_charged_at_full_reserved_exposure=True,
    automatic_redirects=False, automatic_pagination=False, automatic_resubmission=False,
    same_budget_shared_across_ppt_soil_and_authentication=True,
    completed_successful_responses_not_repeated=True, per_variable_budget_renewal=False,
    time_based_budget_reset=False, new_authentication_is_a_counted_request=True,
    submit_poll_download_and_redirect_requests_each_count=True,
    oversized_or_unaccounted_response_stops_scope=True,
    private_authentication_wire_bytes_still_charged=True,
    credentials_cookies_tokens_and_secret_auth_headers_not_exported=True,
    raw_retention_rule='Retain scientific/nonprivate response evidence within caps; count then discard private authentication bodies and secret headers.',
    completion_guaranteed=False, scientific_acceptance_inferred=False)


def storage_policy(native_body, headers, attempts, derived, scratch, retained_cap=None, derived_chunks=1):
    """Deliberately selected abort ceilings; no compressed-size estimate used."""
    values = (native_body, headers, attempts, derived, scratch)
    for value in values:
        integer(value, 'Storage policy term')
    ledger = attempts * 8 * KIB
    fixed = 256 * KIB
    files = 4 * attempts + integer(derived_chunks, 'Derived chunks') + 32
    terms = native_body + headers + ledger + derived + fixed
    cap = terms if retained_cap is None else integer(retained_cap, 'Retained policy cap')
    require(cap >= terms, 'Retained policy cap omits declared content')
    return dict(basis='PROPOSED_ABORT_CEILINGS_NOT_EMPIRICAL_SIZE_GUARANTEES',
        raw_nonprivate_response_body_bytes_cap=native_body,
        retained_header_bytes_cap=headers, ledger_metadata_bytes_cap=ledger,
        aggregate_ledger_byte_cap_must_be_enforced=True,
        ledger_events_per_attempt_cap=64, metadata_bytes_per_event_cap=KIB,
        bounded_coalesced_ledger_required=True,
        legacy_fragment_logger_not_assumed_to_fit=True,
        derived_output_bytes_cap=derived, fixed_control_bytes_cap=fixed,
        closeout_bytes_reserved_within_fixed_control=32*KIB,
        retained_packet_bytes_cap=cap, unassigned_retention_headroom_bytes=cap-terms,
        concurrent_scratch_bytes_cap=scratch, packet_plus_scratch_bytes_cap=cap+scratch,
        maximum_retained_files=files, maximum_concurrent_scratch_files=4,
        assumed_maximum_allocation_unit_bytes=4096,
        provisional_block_padding_bytes=(files+4)*4096,
        actual_filesystem_allocation_and_metadata_must_pass_fresh_admission=True,
        compression_credit_bytes=0, old_files_deleted_or_replaced=False,
        representation_expansion_beyond_caps='HOLD_REPRICE_BEFORE_FURTHER_WORK')


def nldas_scenario(months=333, science_retries=0):
    integer(months, 'Months'); integer(science_retries, 'Science retries')
    require(months > 0 and science_retries in (0, 1), 'Only zero or one declared science retry is proposed')
    science = 2 * months
    retry_attempts = science * science_retries
    extra_auth = retry_attempts  # One separately budgeted fresh auth per failed science retry.
    auth = months + extra_auth
    attempts = auth + science + retry_attempts
    body = auth * 16*KIB + (science+retry_attempts) * 64*KIB
    headers = attempts * 16*KIB
    return dict(scenario='NO_RETRY' if science_retries == 0 else 'ONE_SCIENCE_RETRY_WITH_SEPARATE_FRESH_AUTH_BUDGET',
        alternative_not_additive=True, months=months, base_authentication_attempts=months,
        base_scientific_attempts=science, science_retry_attempts_cap=retry_attempts,
        additional_authentication_attempts_cap=extra_auth, authentication_retry_attempts_cap=0,
        request_attempts_cap=attempts, response_body_bytes_cap=body, response_header_bytes_cap=headers,
        authentication_body_bytes_per_attempt_cap=16*KIB, science_body_bytes_per_attempt_cap=64*KIB,
        header_bytes_per_attempt_cap=16*KIB, private_authentication_bodies_retained=False,
        private_headers_or_credentials_retained=False,
        authentication_wire_headers_charged_but_only_sanitized_records_retained=True,
        formulas=dict(science='2*M', science_retries='2*M*r', extra_authentication='2*M*r',
            attempts='M + 2*M*(1+r) + 2*M*r',
            body='16384*(M+2*M*r) + 65536*2*M*(1+r)', headers='16384*attempts'),
        retry_policy='Only failed science requests may use the selected retry slot; successful fields are reused. '
            'A fresh authentication is separately charged if needed; failed authentication stops that branch.',
        storage=storage_policy((science+retry_attempts)*64*KIB, headers, attempts,
            months*128*KIB, 256*KIB, derived_chunks=months),
        policy_status='PROSPECTIVE_NOT_ADMITTED', acquisition_authorized=False,
        completion_guaranteed=False, new_execution_expiry_utc=None)


def gauge_pilot():
    return dict(stage='CONDITIONAL_ONE_MONTH_CADENCE_AND_PAGINATION_PILOT',
        before_pilot='Resolve retained legacy-quality HOLD locally; inventory retained coverage first.',
        target_start='1993-01-01', target_end='1993-01-31', closing_support_utc='1993-02-01T00:00:00Z',
        exact_provider_query_and_available_edition_still_required=True,
        maximum_pages=1, requested_feature_limit=10000, request_attempts_cap=1,
        retry_attempts_cap=0, additional_authentication_attempts_cap=0,
        response_body_bytes_cap=8*MIB, response_header_bytes_cap=16*KIB,
        storage=storage_policy(8*MIB, 16*KIB, 1, MIB, 4*MIB, 12*MIB),
        workers=1, maximum_seconds=300, diagnostic_cleanup_seconds=30,
        native_manifest_required=True, parent_scope_complete=False,
        pagination_or_incomplete_month='HOLD; no automatic continuation or inference of missing values',
        observed_cadence_cannot_be_extrapolated_to_all_history=True,
        full_history_attempts_cap=None, full_history_body_bytes_cap=None,
        full_history_retention_bytes_cap=None, policy_status='PROSPECTIVE_NOT_ADMITTED')


def recent_gefs_pilot():
    parents, fields = 8, 16
    attempts = parents + parents + fields
    body = parents * 128*KIB + fields*MIB
    headers = attempts * 16*KIB
    return dict(stage='OPTIONAL_ONE_SEAM_DAY_MEAN_CONTROL_PILOT', target='2020-09-26', issue_utc='2020-09-24T00:00:00Z',
        lead_hours=[54,60,66,72], roles=['provider_perturbed_mean','control'], parents=parents, fields=fields,
        request_classes=[dict(method='HEAD', count=8, body_bytes_per_attempt_cap=0),
            dict(method='INDEX_GET', count=8, body_bytes_per_attempt_cap=128*KIB),
            dict(method='APCP_FIXED_FIELD_RANGE_GET', count=8, body_bytes_per_attempt_cap=MIB),
            dict(method='SOILW_FIXED_FIELD_RANGE_GET', count=8, body_bytes_per_attempt_cap=MIB)],
        request_attempts_cap=attempts, retry_attempts_cap=0, additional_authentication_attempts_cap=0,
        response_body_bytes_cap=body, response_header_bytes_cap=headers,
        header_bytes_per_attempt_cap=16*KIB,
        formulas=dict(attempts='8 HEAD + 8 index GET + 16 fixed-field range GET',
            body='8*131072 + 16*1048576', headers='32*16384'),
        storage=storage_policy(body, headers, attempts, MIB, 4*MIB, 24*MIB),
        workers=1, maximum_seconds=1200, diagnostic_cleanup_seconds=30, maximum_rss_bytes=256*MIB,
        source_quantities=['APCP_surface','SOILW_0_0.1m'],
        summary='(30*provider_perturbed_mean+control)/31 on physical scale, with fixed daily UTC operators',
        exact_native_index_ranges_and_edition_must_be_bound=True,
        parent_generation_and_ETag_must_bind_HEAD_and_native_GET=True,
        index_response_identity_must_be_captured=True,
        native_issue_lead_grid_quantity_and_layer_must_be_verified=True,
        oversized_field_or_invalid_support='HOLD; no whole-file or new-range fallback',
        parent_version_or_generation_and_ETag_bound_to_native_ranges=True,
        index_response_hash_and_parent_size_checked=True,
        native_GRIB_quantity_grid_time_and_complete_message_checks_required=True,
        existing_control_messages_and_current_waiter_results_must_be_checked_before_any_request=True,
        repeat_existing_successful_probes=False, native_manifest_required=True, parent_scope_complete=False,
        incompatible_31member_price_used=False, reuse_credit_bytes=0,
        new_full_history_budget_required=True, policy_status='PROSPECTIVE_NOT_ADMITTED',
        completion_guaranteed=False)


def validate_price(value):
    require(value['kind'] == 'first_qualified_bundle_incremental_pricing_v1'
        and type(value['schema_version']) is int and value['schema_version'] == 1
        and value['first_origin'] == '2021-01-23' and value['diagnostic_only'] is True
        and value['pricing_complete'] is False and value['unknown_cost_is_not_zero'] is True,
        'Actual held first-origin pricing schema required')
    for key in ('accepted_for_model_inputs','source_adopted','full_history_acquisition_authorized','fitting_authorized'):
        require(value[key] is False, 'Pricing cannot grant scientific or execution authority')
    for key in ('network_requests','native_arrays_read','model_fits_started','cache_credit_bytes'):
        require(integer(value[key], key) == 0, 'Pricing scope or reuse credit changed')
    scope = value['scope']
    expected = dict(state_dates=10250,eligible_complete_gauge_training_dates=10249,
        nldas_prefix_days=10130,nldas_prefix_months=333,recent_GEFS_days=120,recent_GEFS_parents=960,recent_GEFS_fields=1920)
    require(scope['history_start'] == '1993-01-01'
        and all(integer(scope[k],k) == v for k,v in expected.items()), 'First-origin pricing calendar differs')
    rows = value['components']
    require(isinstance(rows,list) and len(rows) == 8
        and len({row['component'] for row in rows}) == 8
        and {row['component'] for row in rows} == set(COMPONENTS), 'Exact eight joint components required')
    components = {row['component']:row for row in rows}
    for row in rows:
        require(all(row[k] is False for k in ('source_qualified','acquisition_authorized','complete_consumed_support'))
            and integer(row['reuse_credit_bytes']) == 0, 'Held component cannot gain qualification or reuse')
    prefix = components[COMPONENTS[1]]; env = prefix['prospective_envelope']
    require(tuple(integer(env[k],k) for k in ('request_attempts','response_body_bytes_cap','response_header_bytes_cap'))
        == (999,49102848,16367616) and env['acquisition_authorized'] is False
        and env['retries_included'] is False and env['additional_auth_after_failure_included'] is False,
        'Inherited NLDAS request envelope changed')
    require((prefix['request_attempts'],prefix['response_body_bytes'],prefix['response_header_bytes'])
        == (999,49102848,16367616), 'NLDAS component and proposal disagree')
    for row in rows:
        for key in ('native_retention_bytes','derived_retention_bytes','temporary_peak_bytes'):
            require(row[key] is None, 'Existing unknown retention cannot become a historical bound')
        if row is not prefix:
            require(all(row[k] is None for k in ('request_attempts','response_body_bytes','response_header_bytes')),
                'Uninventoried full-component cost must stay unknown')
    require(all(value[k] is None for k in ('total_incremental_acquisition_bytes','total_incremental_retention_bytes','total_peak_disk_bytes')),
        'Incomplete whole-bundle totals must remain null')
    require(components['gauge_history']['monthly_chunks'] == 337
        and components['gauge_history']['complete_day_T_included'] is False
        and components['gauge_history']['final_closing_endpoint_utc'] == '2021-01-23T00:00:00Z',
        'Gauge complete-day or endpoint scope differs')
    obligation = value['storage_obligations']
    require(integer(obligation['older_individual_member_inventory_reserved_bytes']) == 40*1024**3
        and obligation['older_reservation_released'] is False and obligation['candidate_cap_increased'] is False,
        'Old storage obligations cannot be changed')
    groups = unique_spent_packets(value['spent_packet_cost_examples'])
    require(len(groups) == len(value['spent_packet_cost_examples']) == 7,
        'Seven distinct already charged example groups required')
    for group in groups:
        cost = group['charged_cost']
        require(normal_cost(cost['attempts'],cost['body_bytes'],cost['header_bytes'],
            cost['uncertain_body_bytes'],cost['uncertain_header_bytes']) == cost,
            'Spent cost schema or uncertainty changed')
    return components, groups


def build(pricing_path=PRICE):
    evidence = Evidence(); price, price_ref = evidence.document(pricing_path)
    components, spent = validate_price(price)
    reference_shape(price['source']); evidence.raw(price['source']['path'],price['source'])
    imported_ref = evidence.raw(Path(pricing.__file__).resolve())[1]
    require(all(imported_ref[k] == price['source'][k] for k in ('bytes','sha256')),
        'Imported pricing implementation differs from the bound producer')
    source_ref = evidence.raw(Path(__file__).resolve())[1]
    rows = []
    for name in COMPONENTS:
        original = components[name]
        row = dict(component=name, full_history_release='HELD', acquisition_authorized=False,
            source_qualified=False, full_native_manifest_required=True,
            source_qualification_questions=[original['next_pricing_step']], cache_credit_bytes=0,
            full_component_request_attempts_cap=None, full_component_response_body_bytes_cap=None,
            full_component_response_header_bytes_cap=None, full_component_retention_bytes_cap=None,
            full_component_scratch_bytes_cap=None)
        if name == COMPONENTS[1]:
            row['alternative_envelopes'] = [nldas_scenario(),nldas_scenario(science_retries=1)]
            row['native_quantities'] = dict(rain='NLDAS_FORA0125_H.2.0 / Rainf; sum 24 hourly amounts per UTC day',
                soil='NLDAS_NOAH0125_H.2.0 / SoilM_0_10cm; 06/12/18/next00 snapshots, divide kg/m2 by100 to VWC, then mean')
            row['pilot_repetition_recommended'] = False
            row['stage'] = 'SELECT_ONE_PREFIX_POLICY_AFTER_SCIENTIFIC_QUALIFICATION'
        elif name == 'gauge_history': row.update(stage='LOCAL_QUALITY_REVIEW_THEN_CONDITIONAL_PILOT',pilot=gauge_pilot())
        elif name == 'gefs_recent_weather': row.update(stage='CURRENT_METADATA_AND_CACHE_RECONCILIATION_THEN_OPTIONAL_PILOT',pilot=recent_gefs_pilot())
        else:
            row['stage'] = 'QUALIFY_RETAINED_SCOPE_AND_ENUMERATE_MISSING_REQUESTS'
            row['recommended_new_repeat_pilot_requests'] = 0
            row['zero_recommended_repeats_is_not_zero_incremental_cost'] = True
        rows.append(row)
    output = dict(kind='first_origin_prospective_acquisition_envelopes_v1',schema_version=1,
        recorded_utc=datetime.now(timezone.utc).isoformat(),source=source_ref,pricing_snapshot=price_ref,
        pricing_producer=price['source'],first_origin='2021-01-23',current_route='NLDAS_prefix_GEFS_recent_ppt_soil_v2',
        release_status='HELD',envelopes_are_policy_proposals_only=True,empirical_estimates_used_as_caps=False,
        component_count=8,components=rows,runtime_implementation_requirements=dict(RUNTIME_RULES),
        full_bundle_attempts_cap=None,full_bundle_response_body_bytes_cap=None,
        full_bundle_response_header_bytes_cap=None,full_bundle_retention_bytes_cap=None,full_bundle_peak_disk_bytes_cap=None,
        selected_spent_groups=spent,selected_spent_groups_count=7,
        selected_spent_groups_are_not_complete_project_accounting=True,
        post_snapshot_expenses_not_reconciled_here=True,prior_allowances_restored=False,
        old_storage_obligations=price['storage_obligations'],old_candidate_ceiling_increased=False,
        source_or_model_results_replaced=False,new_ancillary_allowance_bytes=0,
        proposed_pilots_fit_existing_offline_allowance=False,
        clocks=dict(inherited_packet_expiry_utc='2026-12-11T20:00:00+00:00',
            inherited_clocks_changed=False,new_acquisition_expiry_utc=None,
            separately_reviewed_finite_request_and_cleanup_window_required=True),
        required_next_decisions=['Resolve criterion-specific source holds; diagnostic pilots do not require source adoption.',
            'Bind exact provider, source edition, quantity, spatial rule, UTC operator, native request inventory and retained reuse.',
            'Select one alternative per scope and supply missing full-component request, storage and concurrency costs.',
            'Implement the declared stream/reservation/uncertainty/closeout limits and independently test the executor.',
            'Admit joint storage and a fresh exact execution authority before any acquisition.'],
        metadata_read_bytes=evidence.read_bytes,**FLAGS)
    for ref in list(evidence.refs.values()):
        require(evidence.raw(ref['path'],ref)[1] == ref, 'Input changed while preparing envelope')
    output['metadata_read_bytes'] = evidence.read_bytes
    output['small_file_identities'] = list(evidence.refs.values())
    output['unique_small_files_read'] = len(evidence.refs)
    output['metadata_read_scope'] = 'Pricing snapshot, frozen/imported producer and this builder; includes final identity rereads, excludes large ledgers/native objects.'
    require(len(json.dumps(output,allow_nan=False).encode()) <= 64*KIB, 'Compact envelope report exceeded')
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--pricing',type=Path,default=PRICE)
    args = parser.parse_args()
    print(json.dumps(build(args.pricing),indent=2,sort_keys=True,allow_nan=False))


if __name__ == '__main__': main()
