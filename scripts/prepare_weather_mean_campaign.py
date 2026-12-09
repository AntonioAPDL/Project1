#!/usr/bin/env python3
"""Offline source-key, cache and resource preparation for proposed mean paths.

No request, transport, controller change, fit or release promotion is available.
Existing validators, dated filesystem measurements and Budget/Storage policies
are referenced rather than implementing another acquisition framework.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path

import audit_weather_storage_20261209 as storage
import gefs_transport_recovery as recovery


BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
MEAN = BASE/'gefs_mean_control_qualification_20261209_r01'
PARTIAL = BASE/'gefs_partial_index_inventory_20261209_r01'
CAMPAIGN = BASE/'gefs_remaining_origins_20261208_r01'
HTTP = 'https://noaa-gefs-pds.s3.amazonaws.com/'
GIB = 1024**3
PROPOSED = {'cumulative_candidate_body_bytes': 8*GIB,
    'aggregate_candidate_retained_bytes': 4*GIB, 'peak_preparation_scratch_bytes': 256*1024**2,
    'shared_tables_and_metadata_bytes': 64*1024**2, 'workers': 1,
    'maximum_attempts_per_exact_request': 2, 'minimum_free_bytes': 30*GIB,
    'maximum_index_and_field_attempts_before_cache': 105552,
    'metadata_listing_allowance_selected': False}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path, length=None):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'bound_regular_file_required')
    digest = hashlib.sha256(); total = 0
    with path.open('rb') as handle:
        goal = path.stat().st_size if length is None else length
        while total < goal:
            raw = handle.read(min(1024**2, goal-total))
            require(bool(raw), 'bound_file_truncated')
            digest.update(raw); total += len(raw)
    return {'path': str(path.resolve()), 'bytes': total, 'sha256': digest.hexdigest()}


def checked(ref, *, prefix=False):
    require(identity(ref['path'], ref['bytes'] if prefix else None) == ref, 'bound_identity_changed')
    return Path(ref['path'])


def source_task(issue, role, lead):
    require(role in ('provider_mean', 'control') and type(lead) is int
            and lead in range(54, 721, 6), 'unsupported_source_task')
    stem = 'geavg' if role == 'provider_mean' else 'gec00'
    key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{lead:03d}'
    return {'weather_issue_date': issue, 'cycle_hour_utc': 0, 'role': role, 'lead_hours': lead,
        'source_key': key, 'url': HTTP+key, 'variables': ['SOILW', 'APCP'],
        'future_origins': [], 'historical_targets': []}


def tasks_and_waves(origins=None):
    origins = list(storage.handoff.gate.ORIGINS) if origins is None else list(origins)
    require(origins == sorted(set(origins)), 'origin_calendar_not_unique_and_sorted')
    tasks = {}
    def add(issue, role, lead, origin=None, target=None):
        item = source_task(issue, role, lead)
        old = tasks.setdefault(item['source_key'], item)
        if origin is not None:
            old['future_origins'].append(origin)
        if target is not None:
            old['historical_targets'].append(target)
    for origin in origins:
        issue = (date.fromisoformat(origin)-timedelta(days=1)).isoformat()
        for role in ('provider_mean', 'control'):
            for lead in range(54, 721, 6):
                add(issue, role, lead, origin=origin)
    first, last = date(2020, 9, 26), date(2022, 12, 25)
    historical = [(first+timedelta(days=n)).isoformat() for n in range((last-first).days+1)]
    for target in historical:
        issue = (date.fromisoformat(target)-timedelta(days=2)).isoformat()
        for role in ('provider_mean', 'control'):
            for lead in (54, 60, 66, 72):
                add(issue, role, lead, target=target)
    future_count = sum(bool(x['future_origins']) for x in tasks.values())
    history_count = sum(bool(x['historical_targets']) for x in tasks.values())
    overlap = sum(bool(x['future_origins']) and bool(x['historical_targets']) for x in tasks.values())
    require(len(historical) == 821, 'rolling_history_calendar_changed')
    if origins == list(storage.handoff.gate.ORIGINS):
        require((future_count, history_count, overlap, len(tasks)) == (11424, 6568, 400, 17592),
                'frozen_future_history_union_changed')
    priority = ['2021-01-23', '2021-10-05', '2022-12-25']
    remaining = [x for x in origins if x not in priority]
    waves = [{'name': 'future_complete_january_reference', 'consumer': 'future',
        'origins': [priority[0]], 'index_only_before_native_cost_gate': True},
        {'name': 'future_complete_structural_origins', 'consumer': 'future',
         'origins': priority[1:], 'index_only_before_native_cost_gate': True}]
    waves.extend({'name': f'future_remaining_{n//8+1:02d}', 'consumer': 'future',
        'origins': remaining[n:n+8], 'index_only_before_native_cost_gate': True}
        for n in range(0, len(remaining), 8))
    by_month = {}
    for target in historical:
        by_month.setdefault(target[:7], []).append(target)
    waves.extend({'name': 'history_'+month, 'consumer': 'rolling_history',
        'targets': targets, 'index_only_before_native_cost_gate': True,
        'historical_source_and_representation_gates_required': True}
        for month, targets in sorted(by_month.items()))
    return {'tasks': [tasks[key] for key in sorted(tasks)], 'waves': waves,
        'counts': {'future_origins': len(origins), 'historical_days': len(historical),
            'future_parent_index_tasks': future_count, 'historical_parent_index_tasks': history_count,
            'overlapping_parent_index_tasks': overlap, 'unique_parent_index_tasks': len(tasks),
            'unique_native_fields': 2*len(tasks), 'one_pass_index_and_native_GETs_before_cache': 3*len(tasks),
            'two_attempt_index_and_native_ceiling_before_cache': 6*len(tasks)},
        'rolling_issue_rule': 'target_day_minus_two_days_00UTC',
        'future_issue_rule': 'study_origin_minus_one_day_00UTC',
        'history_start': historical[0], 'history_end': historical[-1],
        'CFS_prefix_days_not_in_this_GEFS_request_manifest': 10130}


def ledger_counts(raw, *, allow_pending=False):
    counts = {'attempts': 0, 'observed_bytes': 0, 'uncertain_bytes': 0}
    pending = {}
    for line in raw.splitlines():
        item = json.loads(line); event = item['event']; key = item.get('request_id')
        if event == 'request':
            require(key not in pending, 'duplicate_pending_request')
            pending[key] = item['reserved_bytes']; counts['attempts'] += 1
        elif event in ('body_charge', 'uncertain_body_bound_charge', 'interrupted_request_bound_charge'):
            amount = item['read_bytes'] if event == 'body_charge' else item['charged_bytes']
            require(type(amount) is int and amount > 0 and key in pending and amount <= pending[key],
                    'invalid_or_unbound_ledger_charge')
            pending[key] -= amount
            counts['observed_bytes' if event == 'body_charge' else 'uncertain_bytes'] += amount
            if event == 'interrupted_request_bound_charge':
                pending.pop(key)
        elif event in ('request_complete', 'request_error', 'interrupted_request_settled', 'response'):
            pending.pop(key, None)
    require(allow_pending or not pending, 'closed_ledger_contains_pending_requests')
    return {**counts, 'charged_bytes': counts['observed_bytes']+counts['uncertain_bytes'],
        'pending_requests': len(pending)}


def closed_spending(receipt_paths):
    """Count copied closed-ledger prefixes once, including forked descendants."""
    streams = []; receipts = []
    for path in receipt_paths:
        value, ref = storage.bound_json(path)
        require(value['status'] == 'complete', 'candidate_receipt_is_not_closed_complete')
        ledger = value['ledger']; raw = checked(ledger, prefix=True).read_bytes()[:ledger['bytes']]
        ledger_counts(raw)
        streams.append((ledger, raw)); receipts.append(ref)
    totals = Counter(); covered = []; ancestry = []
    # A shorter source may be a copied exact prefix at a different pathname.
    # Longest-common-prefix accounting also handles multiple closed descendants
    # of the same closed ancestor without deduplicating independent later events.
    for ref, raw in sorted(streams, key=lambda row: -len(row[1])):
        overlap = 0
        for previous in covered:
            maximum = min(len(raw), len(previous)); pos = 0
            while pos < maximum and raw[pos] == previous[pos]:
                pos += 1
            pos = raw.rfind(b'\n', 0, pos)+1
            if pos > overlap:
                overlap = pos
        complete = ledger_counts(raw)
        prefix = ledger_counts(raw[:overlap]) if overlap else ledger_counts(b'')
        for field in ('attempts', 'observed_bytes', 'uncertain_bytes', 'charged_bytes'):
            totals[field] += complete[field]-prefix[field]
        ancestry.append({'ledger': ref, 'exact_closed_prefix_bytes_already_counted': overlap})
        covered.append(raw)
    return {'closed_receipts': receipts, 'ledger_ancestry': ancestry, 'unique_spend': dict(totals),
        'copied_prefixes_counted_once': True, 'receipt_cumulative_counters_not_blindly_summed': True}


def cache_directory(record, task):
    base = Path(record['root'])
    if record['layout'] == 'flat':
        return base
    if record['layout'] == 'url_sha256':
        return base/hashlib.sha256(task['url'].encode()).hexdigest()
    require(record['layout'] == 'origin_directories', 'unknown_cache_layout')
    # This is a directory locator only. It does not assign a study origin or
    # publication deadline to a rolling historical target.
    locator = (date.fromisoformat(task['weather_issue_date'])+timedelta(days=1)).isoformat()
    return base/('origin='+locator)


def cached_payload(directory, url, expected, *, start=None, end=None):
    receipt = recovery.response_receipt(directory, url, start, end)
    if not receipt.exists():
        return None
    record, receipt_ref = storage.bound_json(receipt)
    require(record['request'] == {'url': url, 'byte_start': start, 'byte_end': end}
            and record['archive_object'] == expected, 'cache_request_or_archive_identity_changed')
    raw = checked(record['payload']).read_bytes()
    require(len(raw) == (expected['size'] if start is None else end-start+1), 'cache_payload_size_changed')
    storage.prior.compare_archive_headers(record['headers'], expected, start=start, end=end)
    return raw, {'receipt': receipt_ref, 'payload': record['payload']}


def selected_ranges(task, raw, parent):
    legacy = storage.prior.legacy
    entries = legacy.parse_idx(raw.decode('utf-8', errors='strict'))
    require(all(':d='+task['weather_issue_date'].replace('-', '')+'00:' in item['raw'] for item in entries),
            'cached_index_initialization_changed')
    ranges = legacy.select_ranges(entries, task['lead_hours'])
    require(len(ranges) == 2 and {x['short_name'] for x in ranges} == {'SOILW', 'APCP'},
            'cached_index_field_set_changed')
    for row in ranges:
        require(type(row['start']) is int and type(row['end']) is int
            and 0 <= row['start'] <= row['end'] < parent['size']
            and row['end']-row['start']+1 <= storage.prior.daily.MESSAGE_LIMIT,
            'cached_index_parent_or_field_bounds_failed')
    ordered = sorted(ranges, key=lambda row: row['start'])
    require(ordered[0]['end'] < ordered[1]['start'], 'cached_index_fields_overlap')
    return ranges


def cache_coverage(tasks, metadata, cache_roots):
    result = []; totals = Counter()
    for item in tasks:
        row = {'source_key': item['source_key'], 'metadata_available': False,
            'verified_index': None, 'verified_native_fields': [], 'errors': [],
            'native_scientific_qualification_claimed': False}
        parent = metadata.get(item['source_key']); index = metadata.get(item['source_key']+'.idx')
        if parent is not None and index is not None:
            row['metadata_available'] = True
            totals['parent_and_index_metadata_available'] += 1
            for source in cache_roots:
                directory = cache_directory(source, item)
                try:
                    found = cached_payload(directory, item['url']+'.idx', index)
                    if found is None:
                        continue
                    raw, evidence = found
                    ranges = selected_ranges(item, raw, parent)
                    row['verified_index'] = {'cache': source['name'], **evidence, 'ranges': ranges}
                    row['selected_native_bytes'] = sum(x['end']-x['start']+1 for x in ranges)
                    # A source index can be cached in a different accepted root
                    # from its selected fields. Never download to bridge that gap.
                    for field in ranges:
                        for native_source in cache_roots:
                            native_dir = cache_directory(native_source, item)
                            try:
                                native = cached_payload(native_dir, item['url'], parent,
                                    start=field['start'], end=field['end'])
                            except (FileNotFoundError, json.JSONDecodeError, ValueError) as error:
                                row['errors'].append({'cache': native_source['name'],
                                    'kind': 'invalid_or_unstable_native_cache_at_snapshot', 'error': str(error)})
                                continue
                            if native is not None:
                                row['verified_native_fields'].append({'variable': field['short_name'],
                                    'cache': native_source['name'], **native[1], 'bytes': len(native[0])})
                                break
                    break
                except (FileNotFoundError, json.JSONDecodeError) as error:
                    row['errors'].append({'cache': source['name'], 'kind': 'unstable_or_incomplete_cache_at_snapshot',
                                          'error': str(error)})
                except ValueError as error:
                    row['errors'].append({'cache': source['name'], 'kind': 'invalid_cached_evidence', 'error': str(error)})
        if row['verified_index'] is not None:
            totals['verified_index_tasks'] += 1
            totals['selected_native_bytes_for_verified_indexes'] += row['selected_native_bytes']
        totals['verified_native_cache_fields'] += len(row['verified_native_fields'])
        totals['verified_native_cache_bytes'] += sum(x['bytes'] for x in row['verified_native_fields'])
        totals['tasks_with_cache_errors'] += bool(row['errors'])
        result.append(row)
    totals['required_index_tasks'] = len(tasks)
    totals['required_native_fields'] = 2*len(tasks)
    totals['parent_and_index_metadata_unknown'] = len(tasks)-totals['parent_and_index_metadata_available']
    totals['index_tasks_not_verified_in_snapshot'] = len(tasks)-totals['verified_index_tasks']
    return {'totals': dict(totals), 'tasks': result, 'all_native_costs_known': totals['verified_index_tasks'] == len(tasks),
        'native_cost_for_unverified_indexes': None, 'cache_bytes_are_not_native_scientific_qualification': True}


def live_observation(path):
    value, ref = storage.bound_json(path)
    return {'recorded_at_utc': storage.utc_now(), 'identity_at_read': ref, 'content_at_read': value,
        'ongoing_controller_is_not_an_immutable_dependency': True,
        'diagnostic_offsets_already_included_in_reported_counters': True,
        'new_candidate_closed_spending_not_injected_into_the_running_worker': True}


def resource_proposal(configuration, legacy_cost, free_bytes, prior_retained_bytes):
    base = storage.handoff.joint_storage(configuration, legacy_cost, free_bytes)
    proposed = dict(PROPOSED)
    additional = sum(proposed[k] for k in ('aggregate_candidate_retained_bytes',
        'peak_preparation_scratch_bytes', 'shared_tables_and_metadata_bytes'))
    total = base['forecast_plus_reserve_conservative_bytes']+additional
    return {'existing_joint_storage_baseline': base, 'proposal': proposed,
        'prior_candidate_retained_bytes_inside_new_aggregate_cap': prior_retained_bytes,
        'proposed_total_forecast_candidate_scratch_shared_and_reserve_bytes': total,
        'fits_at_dated_snapshot': total <= free_bytes,
        'remaining_after_proposed_conservative_allocation_bytes': free_bytes-total,
        'source_body_and_retention_caps_are_distinct': True,
        'proposal_is_not_a_cost_estimate_or_authorization': True,
        'legacy_31member_GEFS_history_estimate_not_used_as_mean_control_cost': True,
        'CFS_prefix_retention_and_acquisition_not_in_proposed_GEFS_caps': True,
        'native_wave_gate': 'complete_exact_index_costs_plus_retry_allowance_and_retained_scratch_caps',
        'index_failed_read_bound_bytes_per_attempt': storage.prior.daily.INDEX_LIMIT,
        'native_failed_read_bound': 'exact_selected_range_size',
        'all_missing_metadata_requests_require_a_separate_finite_manifest': True,
        'ready_to_launch': False}


def defaults():
    return [{'name': 'closed_mean_control', 'layout': 'url_sha256', 'root': str(MEAN/'cache')},
        {'name': 'original_complete_member_pilot', 'layout': 'flat',
         'root': str(BASE/'gefs_prior_cycle_preparation_20261207_r01/pilot')},
        {'name': 'running_member_index_campaign', 'layout': 'origin_directories', 'root': str(CAMPAIGN)},
        {'name': 'january_extension_if_available', 'layout': 'url_sha256',
         'root': str(BASE/'weather_inputs_completion_20261209_r01/jan28/cache')}]


def prepare(catalogue_path, closed_receipts, cache_roots, controller_path):
    started = storage.utc_now(); before = storage.filesystem(CAMPAIGN)
    catalogue, catalogue_ref = storage.bound_json(catalogue_path)
    require(catalogue['kind'] == 'gefs_mean_control_offline_reference_and_storage', 'unexpected_metadata_catalogue')
    metadata = {}
    for origin in catalogue['catalogue']:
        checked(origin['inventory'])
        for page in origin['raw_xml_pages']:
            checked(page)
        for key, record in origin['objects'].items():
            require(key not in metadata or metadata[key] == record, 'contradictory_retained_metadata')
            metadata[key] = record
    task_manifest = tasks_and_waves()
    spending = closed_spending(closed_receipts)
    coverage = cache_coverage(task_manifest['tasks'], metadata, cache_roots)
    controller = live_observation(controller_path)
    configuration, cfg_ref = storage.bound_json(CAMPAIGN/'sources/gefs_remaining_origins_20261208.json')
    cost_path = BASE/'cfs_source_decision_20261208_r01/history_bridge_r03/cost_extrapolation.json'
    cost, cost_ref = storage.bound_json(cost_path)
    candidate_roots = [MEAN]
    continuation = BASE/'weather_inputs_completion_20261209_r01/jan28'
    if continuation.is_dir():
        candidate_roots.append(continuation)
    retained = storage.retained(candidate_roots)
    after = storage.filesystem(CAMPAIGN)
    available = min(before['available_to_this_user_bytes'], after['available_to_this_user_bytes'])
    resources = resource_proposal(configuration, cost, available, retained['logical_regular_file_bytes'])
    return {'kind': 'proposed_weather_mean_campaign_preflight', 'schema_version': 1,
        'started_at_utc': started, 'finished_at_utc': storage.utc_now(),
        'metadata_catalogue': catalogue_ref, 'source_task_manifest': task_manifest,
        'cache_roots': cache_roots, 'cache_coverage': coverage, 'closed_candidate_spending': spending,
        'ongoing_member_controller_observation': controller, 'existing_configuration': cfg_ref,
        'legacy_body_estimate_context_only': cost_ref, 'filesystem_before': before, 'filesystem_after': after,
        'retained_candidate_dated_measurement': retained, 'resource_feasibility': resources,
        'blocking_decisions': ['common_predictor_representation_and_feature_sensitivity',
            'remaining_parent_inventory_and_native_index_costs', 'historical_source_edition_publication_and_soil_definition',
            'finite_wave_execution_authorizations_and_complete_retention_scratch_shared_caps'],
        'ready_to_launch': False, 'native_authorized': False, 'source_adopted': False,
        'metadata_listing_authorized': False, 'new_requests': 0, 'model_fits_started': 0,
        'existing_controllers_modified': False, 'new_transport_implemented': False,
        'script_identity': identity(Path(__file__))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalogue', type=Path, default=MEAN/'storage/reference_and_storage.r01.json')
    parser.add_argument('--closed-receipt', type=Path, action='append')
    parser.add_argument('--cache-registry', type=Path)
    parser.add_argument('--controller', type=Path, default=PARTIAL/'controller_status.json')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    cache_roots = defaults()
    if args.cache_registry:
        cache_roots = json.loads(args.cache_registry.read_text())
    report = prepare(args.catalogue, args.closed_receipt or [MEAN/'native_receipt.json'], cache_roots, args.controller)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    storage.write_new_report(args.output, report)
    print(json.dumps({'output': identity(args.output), 'counts': report['source_task_manifest']['counts'],
        'coverage': report['cache_coverage']['totals'], 'ready_to_launch': False}, sort_keys=True))


if __name__ == '__main__':
    main()
