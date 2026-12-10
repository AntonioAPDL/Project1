#!/usr/bin/env python3
"""Offline, opt-in mean/control preparation assessment; never a release producer.

The legacy handoff remains unchanged. This entry point uses the established
mean/control stage evaluator and verifies the *actual* candidate lineage. A
passed assessment remains HOLD: it does not qualify historical sources, publish
inputs, authorize acquisition, select statistical controls or start a fit.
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
import re

import check_mean_weather_to_refit_readiness as mean_gate


GIB = 1024 ** 3
MIB = 1024 ** 2
MAX_JSON = 8 * MIB
MAX_LEDGER = 128 * MIB
ORACLE_SHA = '60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb'
LIMITS = dict(index_body_bytes=2 * GIB, maximum_attempts_per_request=2,
              maximum_total_attempts=68634, minimum_free_bytes=30 * GIB,
              retained_bytes=4 * GIB, source_body_bytes=8 * GIB, workers=1)
# The reviewed original candidate campaign reserved 192 MiB of the global
# family envelope for qualification/shared assets outside its own allocation.
# This exact historical allocation is not a fresh or enlarged global allowance.
ROOT_LIMITS = dict(LIMITS, retained_bytes=4 * GIB - 192 * MIB)
STORAGE = dict(candidate_retained_bytes=4 * GIB, ancillary_bytes=64 * MIB,
               compact_summary_bytes=16 * MIB, scratch_bytes=320 * MIB,
               protected_forecast_obligation_bytes=40 * GIB, minimum_free_bytes=30 * GIB)
CODE_FILES = (
    'scripts/assess_mean_weather_release.py',
    'scripts/check_mean_weather_to_refit_readiness.py',
    'scripts/mean_preservation_streaming.py',
    'scripts/check_weather_to_refit_readiness.py',
    'scripts/weather_input_release_handoff.py',
    'scripts/continue_gefs_mean_future.py',
    'scripts/collect_gefs_mean_future.py',
    'scripts/gefs_mean_deferred_transport.py',
    'scripts/gefs_mean_http503.py',
    'scripts/gefs_mean_control_transport.py',
    'scripts/gefs_mean_control_math.py',
    'scripts/monitor_gefs_service_recovery.py',
    'scripts/prepare_versioned_weather_summary.R',
    'scripts/prepare_mean_weather_summary.R',
    'R/calibration/input_contract.R',
    'R/calibration/shared_inputs_v2.R',
    'R/calibration/feature_preflight.R',
    'R/calibration/shared_product_forecasts_v2.R',
    'R/calibration/shared_model_inputs.R',
    'R/calibration/direct_regression.R',
    'R/calibration/shared_gaussian_consumer.R',
    'R/calibration/shared_quantile_consumer.R',
    'R/calibration/gaussian_inputs.R',
    'R/calibration/quantile_inputs.R',
    'R/calibration/driver_adapters.R',
    'R/calibration/producer_handoff.R',
    'R/calibration/compact_outputs.R',
)
EVIDENCE = {'stage_contract', 'producer_qualification', 'collector_manifest',
            'consumer_authorization', 'controller_snapshot', 'source_origin_register',
            'protected_forecast_configuration'}
REQUEST_KEYS = {'kind', 'schema_version', 'mode', 'evidence', 'code', 'release_scope',
                'controller', 'candidates', 'filesystem_snapshot', 'future_storage_caps'}
FORBIDDEN_TRUE = ('source_adopted', 'fitting_authorized')
MANDATORY_SOURCES = {'usgs_discharge', 'nwm_discharge', 'glofas_discharge',
                     'gefs_forecast_precipitation', 'gefs_forecast_soil'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def integer(value, reason):
    require(type(value) is int and value >= 0, reason)
    return value


def utc(value):
    require(isinstance(value, str), 'offset_timestamp_required')
    stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(stamp.utcoffset() is not None and stamp.utcoffset().total_seconds() == 0,
            'explicit_UTC_timestamp_required')
    return stamp


def parse(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'duplicate_JSON_key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite_JSON')))


def no_execution(record):
    require(all(record.get(key) is False for key in FORBIDDEN_TRUE),
            'candidate_must_not_adopt_source_or_authorize_fitting')
    require(type(record.get('model_fits_started')) is int and record['model_fits_started'] == 0,
            'unexpected_model_fits')
    require(all(record.get(key, False) is False for key in
                ('actual_all30_participation_proven', 'actual_historical_algorithm_proven',
                 'member_level_paths_reconstructed', 'original_contract_changed')),
            'unqualified_scientific_capability_claim')


class Reader:
    """Bound local reads only; runtime absolute references are explicit lineage."""
    def __init__(self, roots):
        self.roots = {key: Path(value).resolve(strict=True) for key, value in roots.items()}
        self.checked = {}

    def path(self, ref):
        require(isinstance(ref, dict) and set(ref) in
                ({'root', 'path', 'bytes', 'sha256'}, {'path', 'bytes', 'sha256'}),
                'invalid_identity_shape')
        require(type(ref['bytes']) is int and ref['bytes'] >= 0 and
                isinstance(ref['sha256'], str) and re.fullmatch('[0-9a-f]{64}', ref['sha256']),
                'invalid_identity_values')
        raw = Path(ref['path'])
        if 'root' in ref:
            require(ref['root'] in self.roots and not raw.is_absolute() and
                    '..' not in raw.parts, 'unsafe_relative_identity')
            root = self.roots[ref['root']]
            path = root / raw
        else:
            root = self.roots['runtime']
            require(raw.is_absolute(), 'absolute_runtime_identity_required')
            path = raw
        require(path.is_file() and not path.is_symlink(), 'regular_bound_file_required')
        resolved = path.resolve(strict=True)
        require(root == resolved or root in resolved.parents, 'identity_escapes_evidence_root')
        return resolved

    def raw(self, ref, *, prefix=False, maximum=None):
        path = self.path(ref)
        require(maximum is None or ref['bytes'] <= maximum, 'bound_document_too_large')
        require(path.stat().st_size >= ref['bytes'] if prefix else
                path.stat().st_size == ref['bytes'], 'bound_file_size_changed')
        with path.open('rb') as handle:
            raw = handle.read(ref['bytes'])
        require(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'],
                'bound_file_hash_changed')
        self.checked[str(path)] = {'bytes': ref['bytes'], 'sha256': ref['sha256'],
                                   'verification': 'prefix' if prefix else 'whole_file'}
        return raw

    def document(self, ref):
        return parse(self.raw(ref, maximum=MAX_JSON))


def same_bytes(a, b):
    return a.get('bytes') == b.get('bytes') and a.get('sha256') == b.get('sha256')


def historical_root_profile(root):
    require(root.get('kind') == 'gefs_future_mean_candidate_campaign' and
            root.get('schema_version', 1) == 1 and root.get('limits') == ROOT_LIMITS,
            'bound_historical_root_allocation_changed')


def source_closure(manifest, reader):
    require(isinstance(manifest.get('sources'), list) and manifest['sources'],
            'frozen_source_closure_missing')
    frozen = []
    for pair in manifest['sources']:
        require(set(pair) == {'original', 'frozen'} and same_bytes(pair['original'], pair['frozen']),
                'frozen_source_not_original_bytes')
        reader.raw(pair['frozen'])
        frozen.append(pair['frozen'])
    return frozen


def ledger(prefix, reader, limits):
    """Read one captured prefix; never settle, reserve, write or reset it."""
    raw = reader.raw(prefix, prefix=True, maximum=MAX_LEDGER)
    require(not raw or raw.endswith(b'\n'), 'incomplete_ledger_prefix')
    pending, seen, attempts = {}, set(), Counter()
    totals = dict(bytes=0, observed_bytes=0, uncertain_bytes=0,
                  index_bytes=0, request_attempts=0)
    metadata = {'response_headers', 'transport_recovery_decision', 'http503_response_evidence',
                'http503_retry_decision', 'http503_deferred_retry_decision',
                'gefs_mean_deferred503_decision', 'gefs_mean_deferred503_policy_fatal'}
    for line in raw.splitlines():
        row = parse(line)
        event, rid = row['event'], row.get('request_id')
        if event == 'request':
            # Older qualified producers can reuse an identifier after it has
            # settled. Lifetime attempts are keyed by the URL/range, not this
            # producer-local identifier. Concurrent reuse remains invalid.
            require(isinstance(rid, str) and rid not in pending, 'duplicate_active_request_id')
            seen.add(rid)
            require(isinstance(row.get('url'), str), 'request_url_missing')
            key = (row['url'], row.get('byte_start'), row.get('byte_end'))
            attempts[key] += 1
            require(attempts[key] <= limits['maximum_attempts_per_request'], 'exact_request_cap_reset')
            totals['request_attempts'] += 1
            pending[rid] = dict(reserved=integer(row['reserved_bytes'], 'invalid_reservation'),
                                charged=0, index=row['url'].endswith('.idx'))
        elif event in {'body_charge', 'uncertain_body_bound_charge', 'interrupted_request_bound_charge'}:
            require(rid in pending, 'unbound_ledger_charge')
            amount = integer(row['read_bytes'] if event == 'body_charge' else row['charged_bytes'],
                             'invalid_ledger_charge')
            require(amount > 0, 'nonpositive_ledger_charge')
            item = pending[rid]
            item['charged'] += amount
            require(item['charged'] <= item['reserved'], 'ledger_charge_exceeds_reservation')
            totals['bytes'] += amount
            totals['observed_bytes' if event == 'body_charge' else 'uncertain_bytes'] += amount
            if item['index']:
                totals['index_bytes'] += amount
            require(row.get('cumulative_bytes') == totals['bytes'], 'ledger_cumulative_reset')
            if event == 'interrupted_request_bound_charge':
                del pending[rid]
        elif event in {'request_complete', 'request_error', 'response', 'interrupted_request_settled'}:
            # A legacy supplementary response records the already settled
            # request without allocating or charging anything a second time.
            require(rid in pending or (event == 'response' and rid in seen),
                    'unbound_or_duplicate_request_closure')
            pending.pop(rid, None)
        else:
            require(event in metadata, 'unknown_ledger_event')
            if event == 'response_headers':
                require(rid in pending, 'unbound_response_headers')
    require(totals['request_attempts'] <= limits['maximum_total_attempts'] and
            totals['bytes'] <= limits['source_body_bytes'] and
            totals['index_bytes'] <= limits['index_body_bytes'], 'cumulative_family_allowance_exceeded')
    reserved = sum(item['reserved'] - item['charged'] for item in pending.values())
    require(totals['bytes'] + reserved <= limits['source_body_bytes'], 'pending_allowance_exceeded')
    return dict(counters=totals, pending_requests=len(pending), active_reservations=reserved,
                lifetime_exact_request_keys=len(attempts), prefix=prefix,
                later_appends_permitted=True, ledger_mutated=False)


def qualified_profile(completion, manifest, qualification, reader):
    profile = dict(manifest_kind=manifest['kind'],
                   manifest_schema_version=manifest.get('schema_version', 1),
                   completion_kind=completion['kind'],
                   completion_schema_version=completion.get('schema_version', 1),
                   producer_sha256=completion['producer_source']['sha256'])
    require(profile in qualification['supported_schemas'], 'producer_schema_profile_not_qualified')
    frozen = source_closure(manifest, reader)
    require(completion['producer_source'] in frozen, 'completion_not_actual_frozen_producer')
    producer = completion['producer_source']
    require(any(same_bytes(producer, ref) for ref in qualification['producer_sources']),
            'producer_not_in_root_qualification')
    reader.raw(producer)
    return profile


def candidate(item, qualification, consumer, reader, scope):
    require(set(item) == {'origin', 'completion', 'manifest', 'validation_receipt',
                          'weather_summary', 'replay', 'conversion'}, 'candidate_fields_changed')
    origin = item['origin']
    require(origin in scope['origins'], 'candidate_outside_selected_scope')
    comp, manifest, val = (reader.document(item[key]) for key in
                            ('completion', 'manifest', 'validation_receipt'))
    no_execution(comp); no_execution(val)
    require(comp.get('kind') == 'gefs_future_mean_origin_candidate' and comp.get('status') == 'complete'
            and comp.get('origin') == origin and comp.get('manifest') == item['manifest'],
            'wrong_candidate_completion')
    require((comp.get('daily_rows'), comp.get('mean_control_parents'), comp.get('native_fields')) ==
            (28, 224, 448), 'candidate_completion_not_complete')
    require(comp.get('first_publication_proven') is False and
            comp.get('member_level_paths_reconstructed') is False, 'candidate_capability_promoted')
    profile = qualified_profile(comp, manifest, qualification, reader)
    require(val.get('kind') == 'shared_mean_weather_summary_preparation' and
            val.get('status') == 'prepared_unqualified' and val.get('completion') == item['completion']
            and val.get('manifest') == item['manifest'] and
            val.get('producer_source') == comp['producer_source'] and
            val.get('weather_summary') == item['weather_summary'] and val.get('daily_rows') == 28 and
            val.get('native_field_references') == 448 and val.get('network_requests') == 0 and
            val.get('history_or_response_columns_read') is False and
            val.get('conditional_bounds_are_forecast_uncertainty') is False and
            val.get('source_editions_qualified') is False and
            val.get('historical_availability_qualified') is False, 'wrong_candidate_conversion_evidence')
    reader.raw(item['weather_summary'])
    for key in ('converter', 'validator', 'fixed_point', 'lineage'):
        reader.raw(val[key])
    require(val.get('daily_means') == comp['daily_means'] and
            val.get('native_provenance') == comp['native_provenance'], 'conversion_source_identity_changed')
    rows = list(csv.DictReader(io.StringIO(reader.raw(comp['daily_means']).decode())))
    expected_dates = [(date.fromisoformat(origin) + timedelta(days=i)).isoformat() for i in range(1, 29)]
    require(len(rows) == 28 and [row.get('date') for row in rows] == expected_dates,
            'candidate_daily_calendar_incomplete')
    for row in rows:
        values = [float(row[key]) for key in ('ppt_mm', 'soil_m3_m3', 'ppt_conditional_bound_mm',
                                             'soil_conditional_bound_m3_m3')]
        require(all(math.isfinite(x) and x >= 0 for x in values) and values[1] <= 1 and
                row['source_adopted'] == 'False', 'invalid_candidate_daily_values')
    prov = reader.document(comp['native_provenance'])
    require(prov.get('origin') == origin and len(prov.get('records', [])) == 224,
            'candidate_native_parent_count_changed')
    keys = set()
    for parent in prov['records']:
        task = parent['task']
        require(task['origin'] == origin and task['issue'] ==
                (date.fromisoformat(origin) - timedelta(days=1)).isoformat() and
                task['role'] in ('provider_mean', 'control') and
                task['lead'] in range(54, 721, 6), 'candidate_native_task_changed')
        require(len(parent['fields']) == 2, 'candidate_native_field_count_changed')
        for field in parent['fields']:
            key = (task['role'], task['lead'], field['variable'])
            require(field['variable'] in ('APCP', 'SOILW') and key not in keys,
                    'candidate_native_key_duplicate_or_wrong')
            keys.add(key)
            payload = field['evidence']['payload']
            reader.raw(payload)
            require(field['decoded']['message_sha256'] == payload['sha256'] and
                    field['decoded']['message_bytes'] == payload['bytes'], 'native_payload_binding_changed')
            for name in ('receipt', 'linked_receipt'):
                if name in field['evidence']:
                    reader.document(field['evidence'][name])
    require(len(keys) == 448, 'candidate_native_coverage_incomplete')
    if profile['completion_schema_version'] == 2:
        require(item['replay'] is not None and item['conversion'] is not None and
                comp.get('producer_qualification') == consumer['producer_qualification'],
                'versioned_candidate_replay_missing')
        replay, conversion = reader.document(item['replay']), reader.document(item['conversion'])
        no_execution(replay); no_execution(conversion)
        require(replay.get('status') == 'passed' and replay.get('origin') == origin and
                replay.get('checked_native_fields') == 448 and replay.get('network_requests') == 0 and
                replay.get('completion') == item['completion'] and replay.get('manifest') == item['manifest']
                and replay.get('producer_source') == comp['producer_source'], 'wrong_origin_replay')
        replay_ledger = ledger(replay['ledger_prefix'], reader, LIMITS)
        require(replay_ledger['pending_requests'] == replay_ledger['active_reservations'] == 0,
                'origin_replay_not_settled')
        require(conversion.get('status') == 'prepared_unqualified' and
                conversion.get('network_requests') == 0 and conversion.get('completion') == item['completion']
                and conversion.get('replay') == item['replay'] and
                conversion.get('validation_receipt') == item['validation_receipt'] and
                conversion.get('weather_summary') == item['weather_summary'], 'wrong_origin_conversion')
        require(same_bytes(val['converter'], consumer['converter']) and
                same_bytes(val['validator'], consumer['r_validator']), 'current_converter_source_changed')
    else:
        expected = {key: item[key] for key in ('completion', 'manifest', 'validation_receipt', 'weather_summary')}
        require(expected in consumer['inherited_conversions'] and
                item['replay'] is None and item['conversion'] is None, 'unqualified_legacy_inheritance')
    return dict(origin=origin, numerical_future_status='verified_prepared_candidate',
                native_fields=448, daily_rows=28, producer_profile=profile,
                completion=item['completion'], validation_receipt=item['validation_receipt'],
                source_eligibility='HOLD', authoritative_input_release=False)


def source_register(register, scope, reader):
    require(register.get('kind') == 'weather_source_origin_candidate_register' and
            register.get('schema_version') == 1 and register.get('status') == 'candidate',
            'explicit_candidate_source_register_required')
    require(register.get('release_scope') == scope, 'candidate_source_scope_changed')
    required = {(source, origin) for source in scope['source_ids'] for origin in scope['origins']}
    require(isinstance(register.get('required_source_origins'), list) and
            len(register['required_source_origins']) == len(required) and
            set(map(tuple, register['required_source_origins'])) == required,
            'candidate_required_source_pairs_changed')
    actual, rows = set(), []
    for row in register.get('records', []):
        pair = row['source_id'], row['origin']
        require(pair in required and pair not in actual, 'candidate_source_pair_duplicate_or_extra')
        actual.add(pair)
        require(row.get('status') in ('pending', 'held', 'qualified_evidence_only') and
                type(row.get('availability_by_cutoff_established')) is bool and
                isinstance(row.get('publication_evidence'), list) and
                isinstance(row.get('blockers'), list), 'candidate_source_status_invalid')
        for ref in row['publication_evidence']:
            reader.document(ref)
        if row['status'] == 'qualified_evidence_only':
            require(row['availability_by_cutoff_established'] and row['publication_evidence'],
                    'source_evidence_not_complete')
        else:
            require(row['blockers'] and not row['availability_by_cutoff_established'],
                    'unresolved_source_requires_blockers')
        rows.append(dict(source_id=pair[0], origin=pair[1], status=row['status'], blockers=row['blockers']))
    require(actual == required, 'candidate_source_coverage_incomplete')
    return dict(status='HOLD', release_scope=scope, records=rows,
                candidate_rows_are_qualification_receipts=False,
                established_source_origin_pairs=sum(r['status'] == 'qualified_evidence_only' for r in rows))


def storage(request, manifest, consumer, protected, reader):
    snapshot = request['filesystem_snapshot']
    utc(snapshot['measured_at_utc'])
    require(type(snapshot['device']) is int and isinstance(snapshot['path'], str), 'filesystem_scope_missing')
    anchor = Path(snapshot['path']).resolve(strict=True)
    require(anchor.stat().st_dev == snapshot['device'], 'filesystem_device_changed')
    free = integer(snapshot['free_bytes'], 'invalid_free_snapshot')
    roots = manifest['retention_roots']
    require(roots == consumer['candidate_roots'] and len(set(roots)) == len(roots) and roots,
            'candidate_family_storage_roots_changed')
    resolved = [Path(p).resolve(strict=True) for p in roots]
    require(all(reader.roots['runtime'] in p.parents and p.stat().st_dev == snapshot['device'] for p in resolved)
            and not any(a in b.parents for a in resolved for b in resolved if a != b),
            'storage_roots_overlap_escape_or_different_device')
    measured = snapshot['roots']
    require(isinstance(measured, list) and len(measured) == len(roots) and
            {row['path'] for row in measured} == set(roots), 'family_storage_measurement_incomplete')
    extra = snapshot.get('additional_preparation_roots', [])
    require(isinstance(extra, list), 'additional_preparation_roots_invalid')
    extra_paths = [Path(row['path']).resolve(strict=True) for row in extra]
    all_paths = resolved + extra_paths
    require(len(set(all_paths)) == len(all_paths) and
            all(reader.roots['runtime'] in p.parents and p.stat().st_dev == snapshot['device'] for p in extra_paths)
            and not any(a in b.parents for a in all_paths for b in all_paths if a != b),
            'additional_preparation_roots_overlap_escape_or_different_device')
    logical = sum(integer(row['logical_bytes'], 'invalid_retained_bytes') for row in measured + extra)
    require(all(row['device'] == snapshot['device'] for row in measured + extra) and
            logical <= STORAGE['candidate_retained_bytes'], 'candidate_retention_cap_exceeded')
    require(snapshot.get('storage_limits') == STORAGE, 'joint_storage_limits_changed_or_reset')
    for key in ('ancillary_bytes', 'compact_summary_bytes'):
        require(integer(snapshot[key], 'missing_' + key) <= STORAGE[key], key + '_cap_exceeded')
    require(protected.get('kind') == 'gefs_remaining_origins_preparation' and
            protected['resource_limits']['retained_bytes'] == STORAGE['protected_forecast_obligation_bytes'] and
            protected['resource_limits']['minimum_free_bytes'] >= STORAGE['minimum_free_bytes'],
            'protected_forecast_obligation_changed')
    caps = request['future_storage_caps']
    require(set(caps) == {'history_retained_bytes', 'history_scratch_bytes', 'shared_store_bytes'},
            'explicit_future_storage_cap_slots_required')
    for value in caps.values():
        if value is not None:
            require(integer(value, 'invalid_future_storage_cap') > 0, 'nonpositive_future_storage_cap')
    baseline = sum(STORAGE[key] for key in ('candidate_retained_bytes', 'protected_forecast_obligation_bytes',
                                           'minimum_free_bytes', 'scratch_bytes'))
    require(free >= baseline, 'joint_free_guard_failed')
    complete = all(value is not None for value in caps.values())
    allocated = baseline + sum(caps.values()) if complete else None
    require(allocated is None or allocated <= free, 'future_storage_one_byte_overcommit')
    return dict(status='PROVISIONAL_CAPACITY_CHECK' if complete else 'HOLD_UNSELECTED_HISTORY_STORAGE_CAPS',
                candidate_family_logical_bytes_at_snapshot=logical, free_bytes_at_snapshot=free,
                existing_joint_reserve_bytes=baseline, additional_caps=caps,
                future_joint_allocation_bytes=allocated, all_future_caps_declared=complete,
                already_retained_assets_not_subtracted_from_conservative_reserve=True,
                source_body_budget_is_not_retained_storage=True, storage_authorizes_acquisition=False)


def assess(request, roots):
    require(set(request) == REQUEST_KEYS and request['kind'] == 'mean_weather_release_assessment_request'
            and request['schema_version'] == 1 and request['mode'] == 'mean_control_candidate',
            'explicit_mean_control_assessment_mode_required')
    require(set(request['evidence']) == EVIDENCE, 'mean_assessment_evidence_set_changed')
    reader = Reader(roots)
    docs = {key: reader.document(ref) for key, ref in request['evidence'].items()}
    require(set(request['code']) == set(CODE_FILES), 'current_mean_consumer_code_closure_incomplete')
    for name, ref in request['code'].items():
        require(ref.get('root') == 'repository' and ref.get('path') == name, 'current_code_path_changed')
        reader.raw(ref)
    engine = mean_gate.engine(roots['repository'])
    readiness = engine.evaluate(docs['stage_contract'], roots, target='versioned_input_preparation')
    scope = request['release_scope']
    require(set(scope) == {'origins', 'source_ids'} and isinstance(scope['origins'], list) and
            scope['origins'] and len(set(scope['origins'])) == len(scope['origins']) and
            all(origin in engine.ORIGINS for origin in scope['origins']), 'finite_registered_scope_required')
    require(isinstance(scope['source_ids'], list) and scope['source_ids'] == sorted(set(scope['source_ids']))
            and MANDATORY_SOURCES < set(scope['source_ids']) and
            all(re.fullmatch('[a-z][a-z0-9_]*', name) for name in scope['source_ids']),
            'explicit_source_scope_required')
    manifest, qualification, consumer = (docs[key] for key in
                                         ('collector_manifest', 'producer_qualification', 'consumer_authorization'))
    require(manifest.get('kind') == 'gefs_future_mean_continuation_campaign' and
            manifest.get('schema_version') == 2 and manifest.get('limits') == LIMITS,
            'current_v2_mean_collector_required')
    no_execution(manifest); no_execution(consumer); no_execution(qualification)
    require(qualification.get('kind') == 'gefs_weather_producer_qualification' and
            qualification.get('schema_version') == 1 and qualification.get('status') == 'qualified' and
            qualification.get('root_review_approved') is True and
            qualification.get('numerical_engine_sha256') == ORACLE_SHA,
            'qualified_producer_profiles_required')
    require(consumer.get('kind') == 'gefs_versioned_weather_consumer_authorization' and
            consumer.get('schema_version') == 1 and consumer.get('root_review_approved') is True and
            manifest.get('producer_qualification') == consumer.get('producer_qualification') ==
            request['evidence']['producer_qualification'], 'consumer_producer_qualification_mismatch')
    source_closure(manifest, reader); source_closure(consumer, reader)
    for key in ('converter', 'numerical_oracle', 'r_validator', 'monitor', 'r_environment'):
        reader.raw(consumer[key])
    require(consumer['numerical_oracle']['sha256'] == ORACLE_SHA, 'numerical_oracle_changed')
    for key, name in (('converter', 'scripts/prepare_versioned_weather_summary.R'),
                      ('r_validator', 'R/calibration/shared_inputs_v2.R'),
                      ('monitor', 'scripts/monitor_gefs_service_recovery.py')):
        require(same_bytes(consumer[key], request['code'][name]), 'actual_consumer_differs_from_bound_current_code')
    reader.document(manifest['root_manifest'])
    require(manifest['root_manifest'] == qualification['root_manifest'], 'root_campaign_changed')
    recovery = reader.document(manifest['qualified_source_chain']['recovery_binding'])
    protected_ref = recovery['original_collector']['configuration']
    require(same_bytes(protected_ref, request['evidence']['protected_forecast_configuration']) and
            reader.path(protected_ref) == reader.path(request['evidence']['protected_forecast_configuration']),
            'protected_obligation_not_actual_ancestor_configuration')
    for row in manifest['ancestry']:
        reader.document(row['manifest']); reader.document(row['receipt']); reader.raw(row['ledger'])
    reader.document(manifest['parent_receipt']); reader.document(manifest['parent_manifest'])
    parent_raw = reader.raw(manifest['parent_ledger'])
    root = reader.document(manifest['root_manifest'])
    historical_root_profile(root)
    control = request['controller']
    require(set(control) == {'window_authorization', 'window_started', 'window_receipt', 'ledger_prefix'},
            'explicit_current_window_binding_required')
    auth, started = reader.document(control['window_authorization']), reader.document(control['window_started'])
    no_execution(auth)
    require(auth.get('root_review_approved') is True and auth.get('phase') == 'collect' and
            auth.get('manifest') == request['evidence']['collector_manifest'] and auth.get('limits') == LIMITS and
            auth.get('producer_qualification') == request['evidence']['producer_qualification'] and
            started.get('authorization') == control['window_authorization'], 'wrong_current_collection_window')
    utc(started['started_utc'])
    require(auth['source'] in [pair['frozen'] for pair in manifest['sources']] and
            same_bytes(auth['source'], request['code']['scripts/continue_gefs_mean_future.py']),
            'current_window_frozen_producer_changed')
    require(dict(manifest_kind=manifest['kind'], manifest_schema_version=2,
                 completion_kind='gefs_future_mean_origin_candidate', completion_schema_version=2,
                 producer_sha256=auth['source']['sha256']) in qualification['supported_schemas'] and
            any(same_bytes(auth['source'], ref) for ref in qualification['producer_sources']),
            'current_window_producer_schema_not_qualified')
    budget = ledger(control['ledger_prefix'], reader, LIMITS)
    require(reader.raw(control['ledger_prefix'], prefix=True).startswith(parent_raw),
            'ancestor_ledger_prefix_not_preserved')
    reader.raw(auth['ledger_before'], prefix=True)
    snapshot = docs['controller_snapshot']
    no_execution(snapshot)
    require(snapshot.get('kind') == 'gefs_future_mean_service_progress_v2' and
            snapshot.get('phase') == auth['phase'] and snapshot.get('window_id') == auth['window_id'],
            'wrong_current_controller_snapshot')
    utc(snapshot['updated_utc'])
    complete = snapshot['complete_origin_dates']
    held = snapshot['held_origins']
    require(snapshot.get('total_origins') == 51 and len(set(complete)) == len(complete) and
            all(origin in engine.ORIGINS for origin in complete) and
            snapshot.get('completed_origins') == len(complete) and set(held) <= set(engine.ORIGINS)
            and not set(held).intersection(complete), 'controller_origin_counts_invalid')
    require(all(integer(snapshot['counters'][key], 'invalid_progress_counter') <= budget['counters'][key]
                for key in budget['counters']), 'progress_newer_than_captured_ledger_prefix')
    if control['window_receipt'] is not None:
        receipt = reader.document(control['window_receipt'])
        no_execution(receipt)
        require(receipt.get('authorization') == control['window_authorization'] and
                receipt.get('manifest') == request['evidence']['collector_manifest'] and
                receipt.get('schema_version') == 2 and
                receipt.get('kind') == 'gefs_future_mean_execution_receipt' and
                receipt.get('phase') == auth['phase'] and receipt.get('window_id') == auth['window_id'] and
                receipt.get('status') in {'complete', 'phase_complete', 'checkpoint', 'finished_with_holds',
                                          'deferred_service', 'fatal'}, 'wrong_current_window_receipt')
        reader.raw(receipt['ledger_prefix'], prefix=True)
    candidates = request['candidates']
    require(isinstance(candidates, list) and len({row['origin'] for row in candidates}) == len(candidates),
            'duplicate_candidate_origin')
    verified = [candidate(item, qualification, consumer, reader, scope) for item in candidates]
    sources = source_register(docs['source_origin_register'], scope, reader)
    capacity = storage(request, manifest, consumer, docs['protected_forecast_configuration'], reader)
    return dict(kind='mean_weather_release_assessment', schema_version=1,
                mode='mean_control_candidate', recorded_at_utc=datetime.now(timezone.utc).isoformat(),
                status='HOLD', assessment_completed=True, accepted_common_input_release=False,
                selected_release_scope=scope, source_register=sources,
                stage_readiness=readiness, numerical_future_candidates=verified,
                controller_snapshot=dict(identity=request['evidence']['controller_snapshot'],
                    complete_origins_at_snapshot=len(complete), held_origins_at_snapshot=held,
                    pending_origins_at_snapshot=51-len(complete)-len(held),
                    not_a_live_health_claim=True, snapshot_time_utc=snapshot['updated_utc']),
                cumulative_ledger=budget, joint_storage=capacity,
                representation=mean_gate.REPRESENTATION, member_paths_available=False,
                ensemble_spread_available=False, conditional_bounds_are_forecast_uncertainty=False,
                legacy_assessor_changed=False, source_adopted=False, model_fits_started=0,
                fitting_authorized=False, source_requests_made=0, controller_mutated=False,
                verification_responses_read=False, assessment_cannot_promote_source_or_release=True,
                evidence=request['evidence'], code=request['code'], checked_files=reader.checked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', required=True, type=Path)
    parser.add_argument('--repository-root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--runtime-root', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), 'output_already_exists')
    raw = args.request.read_bytes()
    require(len(raw) <= MAX_JSON, 'request_too_large')
    report = assess(parse(raw), dict(repository=args.repository_root, runtime=args.runtime_root))
    report['request'] = dict(path=str(args.request.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    with args.output.open('x') as handle:
        json.dump(report, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps(dict(kind=report['kind'], status=report['status'], assessment_completed=True,
                          output=str(args.output), source_requests_made=0, model_fits_started=0)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
