#!/usr/bin/env python3
"""Prepare a finite, offline first-origin evidence and dependency packet.

The draft is deliberately not an accepted source register. Reuse the existing
GEFS task/index/cache helpers; no transport, model fitting, scientific source
adoption or controller operation is exposed. ``plan`` is the default and writes
nothing. ``prepare`` exclusively creates a new directory inside the named
common-input preparation stage, preserving every source and existing receipt.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path

import check_weather_to_refit_readiness as established_gate
import prepare_weather_mean_campaign as mean_preflight


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
STAGE_NAME = 'common_input_release_20261209_r01'
ORIGIN = '2021-01-23'
START = date(1993, 1, 1)
SPLICE = date(2020, 9, 26)
MAX_DOCUMENT_BYTES = 24 * 1024**2
ROLES = {'calibration': 21, 'separation': 3, 'assessment': 23, 'illustration': 4}
FLAGS = dict(source_adopted=False, input_release_promoted=False,
    full_history_collection_authorized=False, full_history_collection_started=False,
    fitting_authorized=False, model_fits_started=0, network_requests=0,
    provider_messages_sent=0, article_changed=False, controller_mutated=False)
EVIDENCE = {
    'cfs_coverage': ('runtime', 'gefs_recovery_20261208_r01/source_evidence/coverage_report.r03.json'),
    'cfs_manifest': ('runtime', 'cfs_source_decision_20261208_r01/edition_publication/evidence_manifest.r01.json'),
    'cfs_assessment': ('runtime', 'cfs_source_decision_20261208_r01/edition_publication/assessment.r03.json'),
    'soil_export': ('repository', 'docs/model_audit/cfs_soil_export_eligibility_20261208.json'),
    'source_status': ('runtime', 'weather_input_recovery_20261209_r01/source_review/source_qualification_status.r01.json'),
    'registered_origins': ('repository', 'config/calibration_input_preparation_20261207.json'),
    'original_nldas_policy': ('repository', 'docs/model_audit/original_nldas_policy_record_20261209.json'),
    'consumer_qualification': ('repository', 'docs/model_audit/model_consumer_qualification_execution_20261208.json'),
    'historical_handoff': ('repository', 'docs/model_audit/weather_input_decision_handoff_20261209.md'),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _pairs(rows):
    result = {}
    for key, value in rows:
        require(key not in result, 'Duplicate JSON key: '+key)
        result[key] = value
    return result


def parse_json(raw):
    require(len(raw) <= MAX_DOCUMENT_BYTES, 'Document exceeds finite metadata limit')
    return json.loads(raw, object_pairs_hook=_pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite JSON: '+value)))


def bound_bytes(path):
    path = Path(path).absolute()
    require(path.is_file() and not path.is_symlink(), 'Require a regular local evidence file')
    before = path.stat()
    require(before.st_size <= MAX_DOCUMENT_BYTES, 'Evidence file exceeds finite metadata limit')
    raw = path.read_bytes()
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
        (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'Evidence changed during read')
    return raw, dict(path=str(path.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def bound_json(path):
    raw, ref = bound_bytes(path)
    return parse_json(raw), ref


def checked(ref):
    raw, actual = bound_bytes(ref['path'])
    require(actual == ref, 'Bound evidence identity changed')
    return raw


def days(start, end):
    require(end >= start, 'Reversed calendar')
    return [start+timedelta(days=i) for i in range((end-start).days+1)]


def validate_calendar(config):
    rows = config['origins']
    require(config.get('common_start') == START.isoformat(), 'Historical state start changed')
    require([row['date'] for row in rows] == list(established_gate.ORIGINS), 'Registered origins changed')
    require(dict(Counter(row['role'] for row in rows)) == ROLES, 'Registered study roles changed')
    require(rows[0]['date'] == ORIGIN and rows[0]['role'] == 'calibration', 'First candidate changed')
    return rows


def carry_in_scope(count=None):
    require(count is None or type(count) is int and 0 <= count <= 366,
        'Carry-in must be an explicit integer from zero to 366, or remain unselected')
    return dict(policy='UNSELECTED' if count is None else 'DECLARED_DEPENDENCIES_ONLY',
        days=count, dates=None if count is None else [d.isoformat() for d in days(START-timedelta(days=count), START-timedelta(days=1))] if count else [],
        state_calendar_start=START.isoformat(), initial_values_invented=False,
        scientific_feature_policy_qualified=False,
        acquisition_cost_bytes=None,
        reason='Recipe, lags, antecedent window and initial-feature policy require a separate declaration; pre-start weather does not extend the state calendar.')


def rolling_tasks(origin=ORIGIN):
    require(origin == ORIGIN, 'This finite packet supports only the first registered candidate')
    result = []
    for target in days(SPLICE, date.fromisoformat(origin)):
        issue = (target-timedelta(days=2)).isoformat()
        for role in ('provider_mean', 'control'):
            for lead in (54, 60, 66, 72):
                item = mean_preflight.source_task(issue, role, lead)
                item['historical_targets'] = [target.isoformat()]
                result.append(item)
    require(len(result) == 960 and len({item['url'] for item in result}) == 960,
        'First-origin rolling dependency count changed')
    return result


def merge_metadata(target, key, value):
    require(isinstance(key, str) and isinstance(value, dict) and
        type(value.get('size')) is int and value['size'] > 0, 'Invalid archived object metadata')
    require(key not in target or target[key] == value, 'Conflicting same-object source identities')
    target[key] = value


def deduplicate_refs(refs):
    result = {}
    for ref in refs:
        # Identical bytes may live at different paths. Keep each bound path for
        # reproducibility, but count the content only once in the summary.
        result[(ref['path'], ref['bytes'], ref['sha256'])] = ref
    return sorted(result.values(), key=lambda ref: ref['path'])


def load_evidence(repository, runtime):
    roots = dict(repository=Path(repository), runtime=Path(runtime))
    docs, refs = {}, {}
    for name, (root, relative) in EVIDENCE.items():
        raw, refs[name] = bound_bytes(roots[root]/relative)
        docs[name] = parse_json(raw) if relative.endswith('.json') else raw.decode('utf-8')
    validate_calendar(docs['registered_origins'])
    coverage = docs['cfs_coverage']
    require(coverage.get('kind') == 'cfs_three_cohort_evidence_coverage' and
        coverage.get('complete_daily_targets_required') == 10130 and
        coverage.get('candidate_daily_history_start') == '1993-01-01' and
        coverage.get('candidate_daily_history_end') == '2020-09-25', 'CFS prefix scope changed')
    cells = coverage['coverage_matrix']
    require(len(cells) == 6 and {(x['cohort_id'], x['variable']) for x in cells} ==
        {(cohort, variable) for cohort in ('C1', 'C2', 'C3') for variable in ('prate', 'soilm1')},
        'Require exact six CFS accounting cells')
    require(docs['cfs_assessment'].get('kind') == 'cfs_historical_edition_assessment' and
        docs['cfs_manifest'].get('kind') == 'cfs_historical_edition_evidence_manifest',
        'Wrong retained CFS evidence kinds')
    require(checked(coverage['retained_audit']['original_manifest']) == checked(refs['cfs_manifest']) and
        checked(coverage['retained_audit']['original_assessment']) == checked(refs['cfs_assessment']),
        'CFS coverage does not bind the selected edition evidence')
    require(docs['source_status'].get('kind') == 'weather_input_source_qualification_status_snapshot' and
        docs['source_status'].get('original_NLDAS_policy') == 'recovered_original_editions_only_unchanged',
        'Original NLDAS requirement must remain unchanged')
    policy = docs['original_nldas_policy']
    require(policy.get('choice', {}).get('accepted_policy') == 'recovered_original_editions_only' and
        policy.get('source_adopted') is False and policy.get('fitting_authorized') is False,
        'Original NLDAS authority does not support the retained requirement')
    require(docs['soil_export'].get('kind') == 'cfs_soil_export_and_historical_eligibility_review',
        'Wrong soil export evidence')
    # Verify the bounded dated source-status anchors rather than manufacturing
    # a new current provider observation or copying unsupported claims.
    for ref in docs['source_status']['bindings'].values():
        checked(ref)
    return docs, refs


def retained_cache_scope(runtime, tasks):
    """Inspect named retained roots/receipts only; never scan the workspace.

    Current future metadata can overlap a history issue. Old individual-member
    controls can also be reused by exact object identity; perturbed members are
    never relabelled as the provider mean. Scientific eligibility remains false.
    """
    runtime = Path(runtime)
    metadata, bindings, cache_roots = {}, [], []
    wanted = {item['url']: item for item in tasks}
    catalogue_path = runtime/'gefs_mean_control_qualification_20261209_r01/storage/reference_and_storage.r01.json'
    catalogue, ref = bound_json(catalogue_path)
    require(catalogue.get('kind') == 'gefs_mean_control_offline_reference_and_storage', 'Wrong metadata catalogue')
    bindings.append(ref)
    for row in catalogue['catalogue']:
        for key, value in row['objects'].items():
            if mean_preflight.HTTP+key.removesuffix('.idx') in wanted:
                merge_metadata(metadata, key, value)
    manifest_path = runtime/'gefs_service_recovery_20261209_r01/future_mean/manifest.json'
    manifest, ref = bound_json(manifest_path); bindings.append(ref)
    require(manifest.get('kind') == 'gefs_future_mean_continuation_campaign' and
        manifest.get('source_adopted') is False and manifest.get('fitting_authorized') is False,
        'Current future manifest is not preparation-only')
    cache_roots.extend([dict(name='current_future_snapshot', layout='url_sha256',
        root=str(manifest_path.parent/'cache')), *manifest['cache_roots']])
    bridge_path = runtime/'cfs_source_decision_20261208_r01/history_bridge_r03/retained_index_bindings.json.gz'
    raw, ref = bound_bytes(bridge_path); bindings.append(ref)
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as handle:
        expanded = handle.read(MAX_DOCUMENT_BYTES+1)
    refs = parse_json(expanded)
    require(isinstance(refs, list) and len(refs) <= 10000, 'Retained bridge index inventory not finite')
    for binding in refs:
        receipt = parse_json(checked(binding['receipt']))
        request = receipt['request']; url = request['url']
        if not url.endswith('.idx') or url[:-4] not in wanted:
            continue
        require(request == dict(url=url, byte_start=None, byte_end=None), 'Invalid retained index request')
        item = wanted[url[:-4]]
        raw = checked(binding['payload'])
        require(receipt['payload'] == binding['payload'], 'Bridge payload binding changed')
        merge_metadata(metadata, item['source_key']+'.idx', receipt['archive_object'])
        bindings.extend([binding['receipt'], binding['payload']])
        directory = Path(binding['receipt']['path']).parent.parent
        cache_roots.append(dict(name='retained_bridge_'+hashlib.sha256(str(directory).encode()).hexdigest()[:12],
            layout='flat', root=str(directory)))
        entries = mean_preflight.storage.prior.legacy.parse_idx(raw.decode('utf-8'))
        ranges = mean_preflight.storage.prior.legacy.select_ranges(entries, item['lead_hours'])
        for field in ranges:
            native_path = mean_preflight.recovery.response_receipt(directory, item['url'], field['start'], field['end'])
            if native_path.exists():
                native, native_ref = bound_json(native_path)
                require(native['request'] == dict(url=item['url'], byte_start=field['start'], byte_end=field['end']),
                    'Native cache request differs from exact index range')
                merge_metadata(metadata, item['source_key'], native['archive_object'])
                bindings.append(native_ref)
    # Same layout/root should not cause repeated physical work or double counts.
    roots = {(row['layout'], row['root']): row for row in cache_roots}
    inheritance = manifest.get('origin_inheritance', {}).get(ORIGIN)
    if inheritance is not None:
        checked(inheritance); bindings.append(inheritance)
    return metadata, list(roots.values()), deduplicate_refs(bindings), inheritance


def retained_control_samples(runtime, tasks, cache):
    """Reuse exact old control messages even when their receipt layout differs.

    The old bridge qualified five all-member days. Its scalar native tables can
    supply only the same-object controls, never a constructed provider mean.
    Hash/range checks reuse the existing parser; there is no numerical redecode.
    """
    runtime = Path(runtime)
    bridge, bridge_ref = bound_json(runtime/'cfs_source_decision_20261208_r01/history_bridge_r03/qualification.json')
    require(bridge.get('kind') == 'weather_history_bridge_offline_qualification' and
        bridge.get('source_recipe_adopted') is False, 'Wrong retained rolling-history assessment')
    verified_inputs = {(r['bytes'], r['sha256']) for r in bridge['bound_inputs']}
    selected = {item['url']: item for item in tasks if item['role'] == 'control'}
    source_rows, bindings = [], [bridge_ref]
    for relative in ('stage1_weather_qualification_20261207_r01/gefs_result.json',
        'gefs_daily_comparison_20261207_r01/native_points.csv',
        'gefs_prior_cycle_preparation_20261207_r01/pilot/native_points.csv'):
        raw, ref = bound_bytes(runtime/relative)
        require((ref['bytes'], ref['sha256']) in verified_inputs, 'Native table not bound by qualified bridge')
        bindings.append(ref)
        rows = parse_json(raw)['native_rows'] if relative.endswith('.json') else csv.DictReader(io.StringIO(raw.decode()))
        source_rows.extend(row for row in rows if row['object_url'] in selected)
    rows_by_key = {row['source_key']: row for row in cache['tasks']}
    seen = {}
    for native in source_rows:
        url, variable = native['object_url'], native['short_name']
        require(int(native['member']) == 0 and variable in ('APCP', 'SOILW'), 'Control sample identity changed')
        item = selected[url]
        require(native['weather_issue_date'] == item['weather_issue_date'] and
            int(native['lead_hours']) == item['lead_hours'], 'Control sample issue/lead changed')
        raw, index_ref = bound_bytes(native['retained_index_path'])
        require(index_ref['sha256'] == native['index_sha256'], 'Legacy control index changed')
        directory = Path(native['retained_index_path']).parent.parent
        native_receipt_path = mean_preflight.recovery.response_receipt(directory, url,
            int(native['byte_start']), int(native['byte_end']))
        if native_receipt_path.exists():
            native_receipt, native_receipt_ref = bound_json(native_receipt_path)
            require(native_receipt['request'] == dict(url=url, byte_start=int(native['byte_start']),
                byte_end=int(native['byte_end'])), 'Legacy native receipt request changed')
            parent_size = native_receipt['archive_object']['size']
            bindings.append(native_receipt_ref)
        else:
            parent_size = native.get('object_size')
        if parent_size is not None:
            ranges = mean_preflight.selected_ranges(item, raw, dict(size=int(parent_size)))
        else:
            # These same index/native hashes and ranges were checked by the
            # bound bridge assessment. Do not invent a current parent size.
            entries = mean_preflight.storage.prior.legacy.parse_idx(raw.decode('utf-8'))
            require(all(':d='+item['weather_issue_date'].replace('-', '')+'00:' in e['raw'] for e in entries),
                'Legacy index initialization changed')
            ranges = mean_preflight.storage.prior.legacy.select_ranges(entries, item['lead_hours'])
            require(len(ranges) == 2 and {r['short_name'] for r in ranges} == {'APCP', 'SOILW'},
                'Legacy selected variables changed')
        field = next(r for r in ranges if r['short_name'] == variable)
        require(field['start'] == int(native['byte_start']) and field['end'] == int(native['byte_end']) and
            field['raw'] == native['index_line'], 'Legacy control native range changed')
        payload, payload_ref = bound_bytes(native['retained_message_path'])
        require(payload_ref['sha256'] == native['message_sha256'] and len(payload) == int(native['message_bytes']) ==
            field['end']-field['start']+1, 'Legacy control payload changed')
        key = (url, variable)
        signature = (payload_ref['sha256'], field['start'], field['end'], index_ref['sha256'])
        require(key not in seen or seen[key] == signature, 'Conflicting duplicate legacy control evidence')
        if key in seen:
            continue
        seen[key] = signature
        row = rows_by_key[item['source_key']]
        if row['verified_index'] is None:
            row.update(metadata_available=row['metadata_available'] or parent_size is not None,
                selected_native_bytes=sum(r['end']-r['start']+1 for r in ranges),
                verified_index=dict(cache='qualified_legacy_control_table', payload=index_ref, ranges=ranges,
                    bridge_assessment=bridge_ref, source_identity_is_existing_native_table=True,
                    parent_size_rechecked=parent_size is not None,
                    parent_bounds_inherited_from_bound_bridge=parent_size is None))
        require(row['selected_native_bytes'] == sum(r['end']-r['start']+1 for r in ranges),
            'Same-object selected range cost changed')
        old = [r for r in row['verified_native_fields'] if r['variable'] == variable]
        if old:
            require(old[0]['payload']['sha256'] == payload_ref['sha256'], 'Control payload conflicts with existing cache')
        else:
            row['verified_native_fields'].append(dict(variable=variable, cache='qualified_legacy_control_table',
                payload=payload_ref, bytes=len(payload), bridge_assessment=bridge_ref))
        bindings.extend([index_ref, payload_ref])
    totals = Counter(required_index_tasks=len(tasks), required_native_fields=2*len(tasks))
    for row in cache['tasks']:
        totals['parent_and_index_metadata_available'] += bool(row['metadata_available'])
        totals['verified_index_tasks'] += row['verified_index'] is not None
        totals['selected_native_bytes_for_verified_indexes'] += row.get('selected_native_bytes', 0)
        totals['verified_native_cache_fields'] += len(row['verified_native_fields'])
        totals['verified_native_cache_bytes'] += sum(field['bytes'] for field in row['verified_native_fields'])
        totals['tasks_with_cache_errors'] += bool(row['errors'])
    totals['parent_and_index_metadata_unknown'] = len(tasks)-totals['parent_and_index_metadata_available']
    totals['index_tasks_not_verified_in_snapshot'] = len(tasks)-totals['verified_index_tasks']
    cache.update(totals=dict(totals), all_native_costs_known=totals['verified_index_tasks'] == len(tasks),
        legacy_control_fields_verified=len(seen), native_cost_for_unverified_indexes=None)
    return deduplicate_refs(bindings)


def cost_scope(cache):
    totals = cache['totals']
    known = totals.get('selected_native_bytes_for_verified_indexes', 0)
    retained = totals.get('verified_native_cache_bytes', 0)
    require(0 <= retained <= known, 'Cached field bytes exceed exact known native ranges')
    all_known = cache['all_native_costs_known']
    return dict(kind='first_origin_preparation_cost_scope_v1',
        full_consumed_weather_scope=['CFS_1993_01_01_through_2020_09_25',
            'GEFS_rolling_2020_09_26_through_2021_01_23', 'declared_prestart_feature_carry_in'],
        CFS_prefix=dict(daily_targets=10130, native_parent_membership='UNKNOWN_UNTIL_BOUND',
            required_variables=['PRATE', 'SOILM1'], selected_native_bytes=None,
            index_or_subset_response_bytes=None, exact_cost_complete=False),
        rolling_GEFS=dict(parent_index_tasks=960, native_fields=1920,
            exact_selected_native_bytes_for_verified_indexes=known,
            retained_exact_native_cache_bytes=retained,
            exact_unretained_native_bytes_for_verified_indexes=known-retained,
            unresolved_parent_index_tasks=totals['index_tasks_not_verified_in_snapshot'],
            complete_native_cost_bytes=known if all_known else None,
            complete_missing_native_cost_bytes=known-retained if all_known else None,
            two_attempt_exposure_for_known_missing_native_bytes=2*(known-retained),
            index_response_costs_for_uninventoried_objects=None,
            one_pass_index_and_range_GETs_before_cache=2880,
            two_attempt_index_and_range_GET_ceiling_before_cache=5760,
            metadata_methods_and_request_count='UNSELECTED',
            metadata_response_or_header_exposure_bytes=None,
            counts_do_not_bound_metadata_HEAD_or_listing_requests=True),
        carry_in_cost_bytes=None, retained_output_cap_bytes=None, scratch_cap_bytes=None,
        historical_source_response_cap_bytes=None, historical_acquisition_authorized=False,
        aggregate_request_cap=None,
        joint_future_campaign_reservations_reconciled=False,
        future_allowances_transferred=False, old_31_member_extrapolation_used=False,
        aggregate_exact_cost_complete=False,
        unresolved=['CFS prefix exact parent/selector/index correspondence and costs',
            'Missing rolling GEFS object metadata and exact index ranges',
            'Selected carry-in dependencies', 'Historical service/attempt ancestry and finite caps',
            'Joint filesystem, retained-output and scratch reservation assessment'])


def source_draft(docs, refs, inherited_future=None):
    definitions = [
        ('usgs_discharge', 'gauge', 'UTC interval-average discharge, m3/s',
            'Actual midnight boundaries, declared quadrature/gap policy and complete response masks',
            ['UTC_USGS_gauge_quality_and_boundaries', 'UTC_USGS_historical_publication']),
        ('nwm_discharge', 'hydrological_product', 'Issued seven-member UTC discharge and version-matched history',
            'Exact reach, actual issue/cycle, complete eight UTC days; preserve approved earlier-issued fills',
            ['NWM_historical_and_forecast_product']),
        ('glofas_discharge', 'hydrological_product', 'Issued 51-member, 28-day UTC discharge and consolidated history',
            'Actual native intervals/grid/version and historical release endpoints',
            ['GloFAS_historical_and_forecast_product']),
        ('gefs_forecast_precipitation', 'future_weather', 'Physical daily precipitation, mm',
            'T-1 00 UTC, f54 through f720, provider mean30 plus control before the daily operator',
            ['GEFS_future_candidate_51_origins']),
        ('gefs_forecast_soil', 'future_weather', 'Daily mean top-0.1 m soil water, m3/m3',
            'T-1 00 UTC, four six-hour right endpoints per target; water phase must match history',
            ['GEFS_future_candidate_51_origins']),
        ('cfs_historical_precipitation', 'candidate_historical_weather', 'Integrated interval-average PRATE, mm/day',
            '1993-01-01 through 2020-09-25, exact cohort/parent membership and next-midnight support',
            ['CFS_six_period_variable_cells']),
        ('cfs_historical_soil', 'candidate_historical_weather', 'Four right-endpoint mean SOILM1, top 0.1 m, m3/m3',
            'Same prefix; exact early and modern water-phase/export lineage and fixed regional nodes',
            ['CFS_six_period_variable_cells', 'CFS_soil_quantity_and_export_lineage']),
        ('gefs_rolling_precipitation', 'candidate_historical_weather', 'Physical daily precipitation, mm',
            'For each d, d-2 00 UTC f54/f60/f66/f72; qualify the short-lead mean/control sequence',
            ['GEFS_rolling_recent_history_bridge']),
        ('gefs_rolling_soil', 'candidate_historical_weather', 'Daily mean top-0.1 m soil water, m3/m3',
            'Same d-2 sequence; historical source splice and publication must be independently qualified',
            ['GEFS_rolling_recent_history_bridge']),
    ]
    components = {row['component']: row for row in docs['source_status']['component_matrix']}
    rows = []
    for source_id, family, quantity, physical, evidence_components in definitions:
        evidence_rows = [components[key] for key in evidence_components if key in components]
        row = dict(source_id=source_id, family=family, origin=ORIGIN,
            quantity=quantity, physical_definition_to_qualify=physical,
            physical_scope_status='SAMPLED_OR_DOCUMENTED_ONLY', numerical_edition='UNKNOWN',
            publication_bound='UNKNOWN', availability_by_cutoff_established=False,
            publication_evidence=[], complete_origin_native_coverage_qualified=False,
            source_specific_response_mask='UNQUALIFIED' if family in ('gauge', 'hydrological_product') else 'NOT_A_RESPONSE_MASK',
            sampled_evidence=refs['source_status'], retained_component_evidence=evidence_rows,
            status='held', blockers=['Complete source-origin edition/publication and physical-support qualification remains required.'],
            accepted_source_register_record=False)
        if family == 'future_weather' and inherited_future is not None:
            row['existing_native_completion'] = inherited_future
            row['completion_does_not_establish_source_publication'] = True
        rows.append(row)
    scope = dict(origins=[ORIGIN], source_ids=sorted(row['source_id'] for row in rows))
    return dict(kind='weather_source_origin_candidate_register', schema_version=1, status='candidate',
        older_nldas_edition_policy='recovered_original_editions_only',
        candidate_scope=scope, release_scope=scope,
        required_source_origins=[[source_id, ORIGIN] for source_id in scope['source_ids']],
        records=rows, accepted_registry_kind_intentionally_not_used=True,
        release_scope_is_candidate_only=True, **FLAGS)


def build_packet(repository=ROOT, runtime=RUNTIME, *, carry_in_days=None):
    repository, runtime = Path(repository).resolve(), Path(runtime).resolve()
    docs, refs = load_evidence(repository, runtime)
    tasks = rolling_tasks()
    metadata, roots, cache_bindings, inherited = retained_cache_scope(runtime, tasks)
    cache = mean_preflight.cache_coverage(tasks, metadata, roots)
    cache_bindings = deduplicate_refs(cache_bindings+retained_control_samples(runtime, tasks, cache))
    carry = carry_in_scope(carry_in_days)
    costs = cost_scope(cache)
    rows = source_draft(docs, refs, inherited)
    packet = dict(kind='first_origin_source_preparation_packet_v1', schema_version=1,
        prepared_at_utc=datetime.now(timezone.utc).isoformat(), origin=ORIGIN,
        information_cutoff_utc=ORIGIN+'T23:59:00Z', status='HOLD_SOURCE_AND_COST_QUALIFICATION',
        candidate_only=True, accepted_common_input_release=False,
        evidence=refs, cache_bindings=cache_bindings,
        source_identity_content_count=len({(r['bytes'], r['sha256']) for r in cache_bindings}),
        registered_calendar=dict(origin_count=51, role_counts=ROLES, history_start=START.isoformat(),
            selected_origin_role='calibration', other_origins_removed=False),
        CFS_prefix=dict(start='1993-01-01', end='2020-09-25', daily_targets=10130,
            final_soil_endpoint_utc='2020-09-26T00:00:00Z',
            daily_operator_endpoints_utc=['06:00', '12:00', '18:00', 'next_day_00:00'],
            native_parent_membership='UNQUALIFIED_NOT_INFERRED_FROM_FILENAME',
            operational_handoff=dict(reference_initialization_utc='2011-03-30T12:00:00Z',
                universal_valid_time_boundary=False),
            six_cells=docs['cfs_coverage']['coverage_matrix'],
            soil_lineage=docs['soil_export']['final_gates'],
            fixed_regional_nodes=dict(early=[169, 762], modern=[258, 1163],
                early_distance_km_approximately=18.239, early_point_inside_contextual_basin=False),
            native_cost_complete=False),
        rolling_GEFS=dict(start='2020-09-26', end=ORIGIN, days=120,
            distinct_issues=120, first_issue='2020-09-24', last_issue='2021-01-21',
            issue_rule='target_day_minus_two_days_00UTC', lead_hours=[54, 60, 66, 72],
            roles=['provider_mean', 'control'], parents=960, variable_fields=1920,
            representation='provider_mean30_plus_control_physical_daily',
            member_paths_reconstructed=False, actual_all30_participation_proven=False,
            rolling_recipe_qualified_by_this_packet=False),
        full_registered_tail=dict(start='2020-09-26', end='2022-12-25', days=821,
            parents=6568, variable_fields=13136, acquired_by_this_packet=False),
        feature_carry_in=carry,
        consumer_qualification=dict(evidence=refs['consumer_qualification'],
            real_first_origin_readback_completed=False, new_synthetic_fits_required_by_packet=False,
            direct_regression_and_transfer_retained=True, M_T0_direct_regression_retained=True,
            all_nine_real_source_mappings_pending=True),
        original_nldas=dict(policy='recovered_original_editions_only', policy_evidence=refs['original_nldas_policy'],
            originals_recovered=False, CFS_does_not_establish_NLDAS_recovery=True),
        next_source_questions=[
            'CFS C1/C2/C3 x PRATE/SOILM1: identify actual parent/processing cohorts, revisions/migration meaning and release upper bound before 2021-01-23T23:59Z.',
            'CFS soil: bind both early and modern exact parent exporters to total/liquid phase, layer, units and operator before any alignment.',
            'CFS seams: establish native parent membership and reference/valid times at December 2010/January 2011 and March 30 initialization boundaries.',
            'USGS: settle the unmapped [91] quality treatment and measure eligible UTC daily masks; separately establish historical editions/publication endpoints.',
            'NWM: qualify the actual January issue/reach/version, all seven members and complete UTC day-eight support; establish retrospective edition/publication.',
            'GloFAS: bind native location/version/51 members/28 UTC intervals and consolidated-history edition/latency.',
            'Rolling GEFS: qualify d-2 short-lead mean/control sequence, source availability, exact local inventory/range costs and joint finite resource scope.',
            'Inspect genuinely new provider evidence only; original NLDAS and closed exact-request/service histories remain binding. No message is sent by this packet.'],
        **FLAGS)
    # Recheck immutable input identities after the bounded local-cache read.
    for ref in [*refs.values(), *cache_bindings]:
        checked(ref)
    return dict(packet=packet, source_register_draft=rows, rolling_dependencies=tasks,
        cache_inventory=cache, cost_scope=costs)


def _json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()


def write_packet(result, output, runtime=RUNTIME):
    output, stage = Path(output).absolute(), (Path(runtime).resolve()/STAGE_NAME)
    require(output.parent.resolve() == stage.resolve() and output.name not in ('', '.', '..'),
        'Output must be a new direct child of the named common-input stage')
    require(not stage.is_symlink(), 'Preparation stage must not be a symlink')
    require(not output.exists() and not output.is_symlink(), 'Output already exists')
    stage.mkdir(parents=True, exist_ok=True)
    output.mkdir()  # Exclusive: a rerun cannot overwrite a prior assessment.
    written = []
    for key in ('source_register_draft', 'cache_inventory', 'cost_scope'):
        path = output/(key+'.json')
        with path.open('xb') as handle:
            handle.write(_json_bytes(result[key]))
        written.append(bound_bytes(path)[1])
    path = output/'rolling_dependencies.csv'
    with path.open('x', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['target_date', 'issue', 'cycle_utc', 'role', 'lead_hours',
            'source_key', 'parent_url', 'index_url', 'variables', 'existence_and_publication_proven'])
        writer.writeheader()
        for item in result['rolling_dependencies']:
            writer.writerow(dict(target_date=item['historical_targets'][0], issue=item['weather_issue_date'],
                cycle_utc='00', role=item['role'], lead_hours=item['lead_hours'], source_key=item['source_key'],
                parent_url=item['url'], index_url=item['url']+'.idx', variables='APCP|SOILW',
                existence_and_publication_proven='false'))
    written.append(bound_bytes(path)[1])
    path = output/'CFS_calendar_dependencies.csv'
    with path.open('x', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['target_date', 'soil_final_endpoint_utc',
            'variables', 'parent_membership_qualified'])
        writer.writeheader()
        for day in days(START, SPLICE-timedelta(days=1)):
            writer.writerow(dict(target_date=day.isoformat(),
                soil_final_endpoint_utc=(day+timedelta(days=1)).isoformat()+'T00:00:00Z',
                variables='PRATE|SOILM1', parent_membership_qualified='false'))
    written.append(bound_bytes(path)[1])
    helpers = [mean_preflight, mean_preflight.recovery, mean_preflight.storage,
        mean_preflight.storage.prior, mean_preflight.storage.prior.daily,
        mean_preflight.storage.prior.legacy, established_gate]
    packet = dict(result['packet'], outputs=written,
        producer=bound_bytes(Path(__file__))[1],
        reused_GEFS_helpers=deduplicate_refs([bound_bytes(Path(module.__file__))[1] for module in helpers]))
    path = output/'packet.json'
    with path.open('xb') as handle:
        handle.write(_json_bytes(packet))
    return bound_bytes(path)[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['plan', 'prepare'], nargs='?', default='plan')
    parser.add_argument('--repository-root', type=Path, default=ROOT)
    parser.add_argument('--runtime-root', type=Path, default=RUNTIME)
    parser.add_argument('--carry-in-days', type=int)
    parser.add_argument('--output-dir', type=Path)
    args = parser.parse_args(argv)
    require((args.action == 'prepare') == (args.output_dir is not None),
        'Only explicit prepare accepts/requires --output-dir')
    result = build_packet(args.repository_root, args.runtime_root, carry_in_days=args.carry_in_days)
    receipt = write_packet(result, args.output_dir, args.runtime_root) if args.action == 'prepare' else None
    print(json.dumps(dict(kind='first_origin_source_packet_offline_result_v1', action=args.action,
        origin=ORIGIN, status=result['packet']['status'], output=receipt,
        CFS_prefix_days=10130, rolling_days=120, rolling_parents=960, rolling_fields=1920,
        cache_totals=result['cache_inventory']['totals'],
        exact_full_history_cost_complete=False, original_nldas_policy='recovered_original_editions_only',
        **FLAGS), indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
