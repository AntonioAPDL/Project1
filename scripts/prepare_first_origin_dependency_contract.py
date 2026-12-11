#!/usr/bin/env python3
"""Offline dependency and selector contract; never creates accepted inputs.

Reuse the retained shared-history inventory and current source view. The optional
proposal checker checks explicit future bindings without opening physical data,
changing a source disposition, acquiring data or invoking a model.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re

FIRST = '2021-01-23'
START = '1993-01-01'
RECIPE = 'nldas_prefix_gefs_recent'
MODEL_VARIANTS = [family + '-' + model for model in ('U-T1', 'M-T0', 'M-T1')
                  for family in ('N', 'AL', 'exAL')]
RESOURCE_HELPER = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/'
    'nwm_version_bundle_preparation_20261210/scripts/nwm_version_preparation_resources.py')
EXPIRY = datetime(2026, 12, 11, 20, tzinfo=timezone.utc)
FLAGS = dict(accepted_for_model_inputs=False, accepted_origin_manifest_created=False,
    source_adopted=False, full_history_acquisition_authorized=False,
    network_requests=0, model_fits_started=0, real_origin_mappings_run=0,
    fitting_authorized=False, article_changed=False)
STATUS_FIELDS = ('physical_status', 'attribution_status', 'numerical_edition_status',
                 'publication_status')
EXPECTED_IDS = {'gauge_utc_history', 'nldas_fora_rainf_prefix', 'nldas_noah_soil0_10_prefix',
    'gefs_recent_ppt', 'gefs_recent_soil', 'gefs_future_ppt', 'gefs_future_soil',
    'nwm_history', 'nwm_future', 'glofas_history', 'glofas_future'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _pairs(rows):
    result = {}
    for key, value in rows:
        require(key not in result, 'Duplicate document key: ' + key)
        result[key] = value
    return result


def identity(path):
    path = Path(path)
    require(path.is_absolute() and path.is_file() and not path.is_symlink()
        and path == path.resolve(), 'Canonical regular evidence path required')
    before = path.stat()
    require(before.st_size <= 2 * 1024**2, 'Finite evidence limit exceeded')
    raw = path.read_bytes(); after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
        (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'Evidence changed during inspection')
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def document(path):
    ref = identity(path)
    value = json.loads(Path(path).read_bytes(), object_pairs_hook=_pairs,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Nonfinite JSON: ' + x)))
    require(identity(path) == ref, 'Evidence changed during document parsing')
    return value, ref


def checked(ref):
    require(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'},
        'Exact evidence identity required')
    value, actual = document(ref['path'])
    require(ref == actual, 'Evidence identity changed')
    return value


def validate_inputs(inventory, view):
    require(inventory.get('kind') == 'shared_history_acquisition_cost_inventory_v1'
        and inventory.get('diagnostic_only') is True
        and inventory.get('source_adopted') is False
        and inventory.get('full_history_acquisition_authorized') is False,
        'Retained unadopted acquisition inventory required')
    require(view.get('kind') == 'scoped_source_evidence_view_v1'
        and view.get('diagnostic_only') is True and view.get('accepted_for_model_inputs') is False,
        'Current diagnostic source view required')
    ids = view['recipes'][RECIPE]['required_profile_ids']
    require(len(ids) == 11 and set(ids) == EXPECTED_IDS and len(set(ids)) == len(ids),
        'Exact eleven-profile source union required')
    roles = view['origin_roles']
    require(len(roles) == 51 and min(roles) == FIRST and max(roles) == '2022-12-25'
        and Counter(roles.values()) == Counter(calibration=21, separation=3, assessment=23, illustration=4),
        'Registered origin roles changed')
    cols = inventory['origin_scope_columns']
    require(isinstance(cols, list) and len(cols) == 8 and len(set(cols)) == len(cols)
        and set(cols) == {'origin', 'role', 'history_start', 'history_end',
            'forecast_target_start', 'forecast_target_end', 'nwm_complete_days', 'glofas_days'}
        and all(isinstance(row, list) and len(row) == len(cols)
                for row in inventory['origin_manifest_drafts']),
        'Exact unique origin columns and complete row widths required')
    rows = [dict(zip(cols, row)) for row in inventory['origin_manifest_drafts']]
    require(len(rows) == 51 and len({row['origin'] for row in rows}) == 51
        and {row['origin']: row['role'] for row in rows} == roles
        and all(row['history_start'] == START and row['history_end'] == row['origin']
            and row['nwm_complete_days'] == 8 and row['glofas_days'] == 28
            and row['forecast_target_start'] == (date.fromisoformat(row['origin'])+timedelta(days=1)).isoformat()
            and row['forecast_target_end'] == (date.fromisoformat(row['origin'])+timedelta(days=28)).isoformat()
            for row in rows),
        'Origin inventory and source calendar differ')
    prefix = inventory['prefix_summary']; bridge = inventory['rolling_GEFS_first_origin']
    require(prefix['months'] == 333 and prefix['unique_daily_targets'] == 10130
        and bridge['day_issue_pairs'] == 120
        and bridge['mean_control_parents_before_verified_reuse'] == 960
        and bridge['variable_fields_before_verified_reuse'] == 1920,
        'First-origin dependencies differ')
    counts = inventory['mapping_counts']
    require(counts['registered_origins'] == 51 and counts['model_variants'] == 9
        and counts['one_statistical_input_specification_mappings'] == 459
        and counts['actual_mappings_launched'] == 0, 'Mapping inventory scope differs')
    for name in ids:
        profile = view['profiles'][name]
        require(profile['profile_id'] == name and profile['accepted_for_model_inputs'] is False
            and profile['complete_consumed_support'] is False
            and all(isinstance(profile[field], str) and profile[field] for field in STATUS_FIELDS),
            'Source dispositions must remain explicit and held')
    return ids, rows


def future_binding_contract():
    return dict(kind='nwm_future_selector_contract_v1', study_site_id='11160500',
        origin_and_registered_role_required=True,
        history_roles=['retrospective', 'forecast_gapfill'], forecast_role='issued_forecast',
        selector_fields=['component_id', 'role', 'native_model_version', 'native_feature_id',
            'provider_dataset_id', 'native_field_id', 'asset_sha256', 'target_start', 'target_end',
            'geographic_scope_decision', 'native_version_scope_evidence'],
        native_field_id='streamflow',
        version_is_native_production_version_not_origin_registry_label=True,
        same_integer_feature_id_alone_is_not_geographic_equivalence=True,
        geographic_decision_fields=['kind', 'decision', 'root_review_approved', 'study_site_id',
            'native_model_version', 'native_feature_id', 'eligible_origins', 'roles', 'evidence_refs'],
        geographic_decision_kind='nwm_geographic_scope_decision_v1',
        history_forecast_correspondence_decision_required=True,
        correspondence_decision_fields=['kind', 'decision', 'root_review_approved', 'study_site_id',
            'origin', 'history_component_ids', 'forecast_component_id', 'evidence_refs'],
        correspondence_decision_kind='nwm_history_forecast_correspondence_decision_v1',
        history_and_forecast_asset_hashes_must_equal_selected_physical_assets=True,
        native_parent_version_evidence_required=True,
        native_version_scope_kind='nwm_native_version_scope_evidence_v1',
        labelled_gapfill_issue_and_valid_time_required=True,
        gapfill_native_support_operators=['UTC_day_instantaneous_samples',
            'UTC_day_samples_with_closing_midnight'],
        exact_source_decisions_and_independent_replay_still_required=True,
        loader_v1_geographic_binding_enforced=False,
        accepted_loader_extension_required_before_real_release=True)


def check_proposal(proposal, native_version_observations=None, expected_asset_sha256=None):
    """Check a hypothetical future selector proposal. This never accepts data."""
    issues = []
    def need(ok, message):
        if not ok: issues.append(message)
        return ok
    need(isinstance(proposal, dict), 'Missing selector proposal')
    if not isinstance(proposal, dict):
        return dict(status='HOLD_NWM_SELECTOR_BINDINGS', issues=issues, **FLAGS)
    need(proposal.get('kind') == 'nwm_origin_selector_proposal_v1', 'Wrong selector proposal kind')
    origin = proposal.get('origin')
    try: valid_origin = date.fromisoformat(origin).isoformat() == origin
    except (TypeError, ValueError): valid_origin = False
    need(valid_origin, 'One ISO origin is required')
    need(proposal.get('study_site_id') == '11160500', 'Study gauge differs')
    assets = proposal.get('asset_sha256', {})
    need(isinstance(assets, dict) and set(assets) == {'history', 'forecast'}
        and all(isinstance(v, str) and re.fullmatch('[0-9a-f]{64}', v) for v in assets.values()),
        'Explicit history and forecast asset hashes required')
    need(isinstance(expected_asset_sha256, dict) and assets == expected_asset_sha256,
        'Independent selected-asset identities are missing or differ')
    history = proposal.get('history_selectors', [])
    forecast = proposal.get('forecast_selector')
    need(isinstance(history, list) and bool(history), 'Historical selectors are missing')
    selectors = history if isinstance(history, list) else []
    selectors = selectors + ([forecast] if isinstance(forecast, dict) else [])
    need(isinstance(forecast, dict), 'Forecast selector is missing')
    ids = [x.get('component_id') for x in selectors if isinstance(x, dict)]
    need(len(ids) == len(selectors) and all(isinstance(x, str) and x for x in ids)
        and len(set(ids)) == len(ids), 'Distinct component IDs required')
    history_intervals = []
    for selector in selectors:
        if not need(isinstance(selector, dict), 'Selector must be a named document'): continue
        role = selector.get('role'); is_forecast = selector is forecast
        need(role == 'issued_forecast' if is_forecast else role in ('retrospective', 'forecast_gapfill'),
             'Selector role differs')
        version = selector.get('native_model_version')
        need(isinstance(version, str) and bool(re.fullmatch(r'\d+\.\d+(?:\.\d+)?', version)),
            'Actual native model version is missing')
        feature = selector.get('native_feature_id')
        need(type(feature) is int and feature > 0, 'Positive native feature ID required')
        need(isinstance(selector.get('provider_dataset_id'), str) and bool(selector['provider_dataset_id'])
            and selector.get('native_field_id') == 'streamflow', 'Exact native source selectors required')
        asset = 'forecast' if is_forecast else 'history'
        need(isinstance(assets, dict) and selector.get('asset_sha256') == assets.get(asset)
            and selector.get('asset_sha256') is not None, 'Selector does not bind its physical asset')
        try:
            start, end = (date.fromisoformat(selector[x]) for x in ('target_start', 'target_end'))
            need(start <= end, 'Reversed selector support')
            if valid_origin:
                day = date.fromisoformat(origin)
                need((start - day).days == 1 and (end - day).days == 8 if is_forecast else
                     date.fromisoformat(START) <= start <= end <= day,
                     'Selector support differs from the required history or forecast calendar')
            if not is_forecast: history_intervals.append((start, end))
        except (KeyError, TypeError, ValueError): need(False, 'Explicit daily target support required')
        if role == 'forecast_gapfill':
            need(isinstance(selector.get('exception_label'), str) and bool(selector['exception_label']),
                'Gapfill exception label missing')
            try:
                issue, valid = (datetime.fromisoformat(selector[x].replace('Z', '+00:00'))
                                for x in ('issue_utc', 'valid_utc'))
                lead = selector['lead_hours']
                need(issue.tzinfo is not None and valid.tzinfo is not None
                    and issue.utcoffset().total_seconds() == valid.utcoffset().total_seconds() == 0
                    and issue <= valid and valid_origin
                    and issue <= datetime.fromisoformat(origin+'T23:59:00+00:00')
                    and type(lead) in (int, float) and lead >= 0
                    and lead == (valid-issue).total_seconds()/3600,
                    'Gapfill UTC timing, deadline or native lead is inconsistent')
                start = datetime.fromisoformat(selector['target_start']+'T00:00:00+00:00')
                closing = datetime.fromisoformat(selector['target_end']+'T00:00:00+00:00')+timedelta(days=1)
                operator = selector.get('native_support_operator')
                need(operator in ('UTC_day_instantaneous_samples', 'UTC_day_samples_with_closing_midnight')
                    and start <= valid and (valid <= closing if
                        operator == 'UTC_day_samples_with_closing_midnight' else valid < closing),
                    'Gapfill valid time lies outside the explicitly declared native target support')
            except (KeyError, TypeError, ValueError, AttributeError):
                need(False, 'Aware UTC gapfill issue, valid time and lead hours required')
        observed = (native_version_observations or {}).get(origin) if is_forecast and valid_origin else None
        if observed is not None:
            need(version == observed, 'Declared forecast version contradicts retained native evidence')
        try:
            native = checked(selector['native_version_scope_evidence'])
            need(isinstance(native, dict) and native.get('kind') == 'nwm_native_version_scope_evidence_v1'
                and native.get('root_review_approved') is True and native.get('native_version_qualified') is True
                and native.get('native_model_version') == version
                and selector.get('component_id') in native.get('component_ids', [])
                and role in native.get('roles', []) and origin in native.get('eligible_origins', []),
                'Native-version evidence does not cover this component, role, version and origin')
            evidence_start, evidence_end = (date.fromisoformat(native[x]) for x in ('target_start', 'target_end'))
            start, end = (date.fromisoformat(selector[x]) for x in ('target_start', 'target_end'))
            need(evidence_start <= start <= end <= evidence_end, 'Native-version evidence target scope is incomplete')
            refs = native.get('evidence_refs', [])
            need(isinstance(refs, list) and bool(refs), 'Positive native-version evidence required')
            for ref in refs: checked(ref)
        except (KeyError, TypeError, ValueError, OSError):
            need(False, 'Native-version evidence identity missing or changed')
        try:
            scope = checked(selector['geographic_scope_decision'])
            need(isinstance(scope, dict) and scope.get('kind') == 'nwm_geographic_scope_decision_v1'
                and scope.get('decision') == 'ACCEPTED' and scope.get('root_review_approved') is True
                and scope.get('study_site_id') == '11160500'
                and scope.get('native_model_version') == version and scope.get('native_feature_id') == feature
                and origin in scope.get('eligible_origins', []) and role in scope.get('roles', []),
                'Geographic decision does not cover this version, reach, role and origin')
            refs = scope.get('evidence_refs', []) if isinstance(scope, dict) else []
            need(isinstance(refs, list) and bool(refs), 'Positive geographic evidence required')
            for ref in refs: checked(ref)
        except (KeyError, TypeError, ValueError, OSError): need(False, 'Geographic decision identity missing or changed')
    if valid_origin and history_intervals:
        next_day = date.fromisoformat(START).toordinal()
        contiguous = True
        for start, end in sorted(history_intervals):
            if start.toordinal() != next_day or end < start: contiguous = False
            next_day = end.toordinal() + 1
        need(contiguous and next_day == date.fromisoformat(origin).toordinal() + 1,
            'Historical component support has a gap, overlap or incomplete end')
    try:
        correspondence = checked(proposal['history_forecast_correspondence_decision'])
        need(isinstance(correspondence, dict) and correspondence.get('kind') == 'nwm_history_forecast_correspondence_decision_v1'
            and correspondence.get('decision') == 'ACCEPTED' and correspondence.get('root_review_approved') is True
            and correspondence.get('study_site_id') == '11160500' and correspondence.get('origin') == origin
            and set(correspondence.get('history_component_ids', [])) ==
                {x.get('component_id') for x in history if isinstance(x, dict)}
            and isinstance(forecast, dict)
            and correspondence.get('forecast_component_id') == forecast.get('component_id'),
            'History/forecast correspondence does not bind the selected components')
        refs = correspondence.get('evidence_refs', []) if isinstance(correspondence, dict) else []
        need(isinstance(refs, list) and bool(refs), 'Positive version-correspondence evidence required')
        for ref in refs: checked(ref)
    except (KeyError, TypeError, ValueError, OSError): need(False, 'History/forecast correspondence identity missing or changed')
    return dict(status='HOLD_NWM_SELECTOR_BINDINGS' if issues else 'BINDING_SCHEMA_COMPLETE_NOT_SOURCE_ACCEPTANCE',
        issues=issues, scientific_acceptance_assessed=False, **FLAGS)


def component_costs(inventory):
    unknown = dict(request_attempts=None, response_body_bytes=None, response_header_bytes=None,
        native_retention_bytes=None, derived_retention_bytes=None, temporary_peak_bytes=None,
        status='UNPRICED_NO_AUTHORITY', reuse_credit_bytes=0)
    rows = []
    for name in ('gauge_history', 'gefs_recent_weather', 'gefs_future_weather',
                 'nwm_history', 'nwm_future', 'glofas_history', 'glofas_future'):
        rows.append(dict(component=name, **unknown))
    budget = inventory['nldas_month_cost_proposal']
    require(budget['proposed_response_body_upper_bound_bytes'] == 49102848
        and budget['proposed_response_header_upper_bound_bytes'] == 16367616
        and budget['total_requests'] == 999 and budget['full_history_authorization_granted'] is False,
        'Retained NLDAS proposal arithmetic or authority differs')
    rows.append(dict(component='nldas_prefix_rain_and_soil_with_authentication',
        **{**unknown, 'request_attempts': 999, 'response_body_bytes': 49102848,
           'response_header_bytes': 16367616, 'status': 'INHERITED_PROPOSAL_ONLY_NO_AUTHORITY'}))
    return dict(components=rows, total_incremental_acquisition_bytes=None,
        total_retention_and_scratch_bytes=None, unknown_cost_is_not_zero=True,
        inherited_spent_costs_remain_spent=True, existing_reservations_released=False,
        inherited_inventory_is_not_whole_bundle_pricing=True, acquisition_admitted=False)


def build(inventory_path, view_path, reach_review_path, proposal_path=None, selected_assets_path=None):
    inventory, inventory_ref = document(inventory_path); view, view_ref = document(view_path)
    ids, rows = validate_inputs(inventory, view)
    review, review_ref = document(reach_review_path)
    require(review.get('kind') == 'nwm_cached_version_correspondence_audit_v1',
        'Actual cached native-version review required')
    observations = review.get('native_version_observations', {})
    require(isinstance(observations, dict) and observations ==
        {'2021-01-23':'2.0', '2022-12-25':'2.2'}, 'Retained two-parent native version scope differs')
    proposal_ref = selected_ref = None
    expected_assets = None
    if selected_assets_path:
        require(proposal_path is not None, 'Independent asset selection requires an explicit selector proposal')
        selected, selected_ref = document(selected_assets_path)
        require(isinstance(selected, dict) and selected.get('kind') == 'nwm_independent_asset_selection_v1'
            and selected.get('root_review_approved') is True
            and isinstance(selected.get('asset_sha256'), dict)
            and set(selected['asset_sha256']) == {'history', 'forecast'}
            and all(isinstance(v, str) and re.fullmatch('[0-9a-f]{64}', v)
                    for v in selected['asset_sha256'].values()), 'Reviewed independent asset selection required')
        refs = selected.get('independent_selection_evidence_refs', [])
        require(isinstance(refs, list) and bool(refs), 'Independent asset-selection evidence required')
        for ref in refs: checked(ref)
        expected_assets = selected['asset_sha256']
    if proposal_path:
        proposal, proposal_ref = document(proposal_path)
        require(selected_ref is None or selected.get('origin') == proposal.get('origin'),
            'Independent asset-selection origin differs')
        proposal_check = check_proposal(proposal, observations, expected_assets)
    else: proposal_check = check_proposal(None)
    first = next(row for row in rows if row['origin'] == FIRST)
    required = [dict(profile_id=name, provider_dataset_id=view['profiles'][name]['provider_dataset_id'],
        native_field_id=view['profiles'][name]['native_field_id'],
        scientific_status={key:view['profiles'][name][key] for key in STATUS_FIELDS},
        complete_consumed_support=False, accepted_for_model_inputs=False) for name in ids]
    dependencies = [dict(node=name, status='HOLD', requires=parents) for name, parents in (
        ('source_cohort_and_publication', []),
        ('nwm_version_geographic_correspondence', []),
        ('incremental_pricing_and_resource_admission', ['source_cohort_and_publication']),
        ('shared_history_materialization', ['source_cohort_and_publication',
            'nwm_version_geographic_correspondence', 'incremental_pricing_and_resource_admission']),
        ('complete_consumed_support', ['shared_history_materialization']),
        ('independent_physical_replay', ['complete_consumed_support']),
        ('loader_geographic_binding_extension', ['nwm_version_geographic_correspondence']),
        ('accepted_origin_manifest', ['independent_physical_replay', 'loader_geographic_binding_extension']),
        ('nine_real_no_fit_mappings', ['accepted_origin_manifest']))]
    result = dict(kind='first_origin_dependency_preparation_contract_v1', schema_version=1,
        recorded_utc=datetime.now(timezone.utc).isoformat(), source=identity(__file__),
        retained_inventory=inventory_ref, current_source_view=view_ref, nwm_reach_review=review_ref,
        native_version_observations=observations,
        native_version_observation_scope='ONLY_TWO_CAPTURED_PARENT_HEADERS_NOT_ALL_ORIGIN_CHRONOLOGY',
        selector_proposal=proposal_ref, selected_assets=selected_ref, diagnostic_only=True, source_recipe=RECIPE,
        first_origin={**first, 'information_cutoff_utc':FIRST+'T23:59:00Z',
            'historical_state_dates':(date.fromisoformat(FIRST)-date.fromisoformat(START)).days+1,
            'gauge_complete_day_T_excluded':True, 'prefix_target_days':10130,
            'recent_GEFS_target_days':120, 'recent_GEFS_mean_control_parents':960,
            'recent_GEFS_selected_fields':1920, 'weather_source_seam':'2020-09-26',
            'carry_in_selected':False, 'default_profile':'ppt_soil_without_pre1993_carry_in'},
        required_source_profiles=required, future_nwm_binding_contract=future_binding_contract(),
        actual_selector_proposal_check=proposal_check,
        all_origin_readiness=dict(registered_origins=51, retained_calendar=inventory_ref,
            all_origins_held=True, accepted_origins=0, model_variants=MODEL_VARIANTS,
            row_columns=['origin', 'role', 'observed_native_version', 'status'],
            rows=[[row['origin'], row['role'], observations.get(row['origin']),
                'HOLD_INPUT_RELEASE'] for row in sorted(rows, key=lambda x:x['origin'])],
            mappings_per_statistical_specification=459, actual_real_mappings=0,
            no_sources_or_calibration_settings_selected=True),
        component_costs=component_costs(inventory), dependency_closure=dependencies,
        chronological_order='Qualify source and NWM scope; admit acquisition before materialization; '
            'complete consumed support and independent replay before accepted manifest; then nine no-fit mappings.',
        existing_loader=dict(path='R/calibration/qualified_origin_inputs.R', changed=False,
            geographic_version_selector_validation_implemented=False,
            real_accepted_manifest_ready=False),
        supersedes_older_CFS_first_packet_as_current_default_recipe=False,
        old_CFS_packet_is_dated_evidence_not_current_NLDAS_contract=True,
        **FLAGS)
    for ref in (inventory_ref, view_ref, review_ref, proposal_ref, selected_ref):
        if ref: require(identity(ref['path']) == ref, 'Input changed while preparing contract')
    return result


def materialize(value, output, authority_path):
    authority, _ = document(authority_path)
    output = Path(output)
    require(value.get('source') == identity(__file__)
        and value.get('kind') == 'first_origin_dependency_preparation_contract_v1'
        and value.get('diagnostic_only') is True
        and all(value.get(key) == expected for key, expected in FLAGS.items()),
        'Prepared contract source or prohibited-action flags differ')
    require(authority.get('kind') == 'first_origin_dependency_contract_authority_v1'
        and authority.get('root_review_approved') is True and authority.get('source') == identity(__file__)
        and authority.get('no_HTTP') is True and authority.get('resource_helper') == identity(RESOURCE_HELPER)
        and authority.get('output') == str(output)
        and authority.get('inputs') == {key:value[key] for key in
            ('retained_inventory', 'current_source_view', 'nwm_reach_review', 'selector_proposal', 'selected_assets')},
        'Exact root-reviewed local execution authority required')
    expires = datetime.fromisoformat(authority['expires_utc'].replace('Z', '+00:00'))
    require(expires.tzinfo is not None and datetime.now(timezone.utc) < expires == EXPIRY,
        'Existing resource expiry cannot be extended')
    spec = importlib.util.spec_from_file_location('_first_contract_frozen_resources', RESOURCE_HELPER)
    resources = importlib.util.module_from_spec(spec); spec.loader.exec_module(resources)
    require(authority.get('shared_phase_authority') == identity(resources.AUTHORITY),
        'Shared offline phase authority differs')
    require(output.is_absolute() and output.parent == resources.CONTROL,
        'Exact admitted preparation control directory required')
    with resources.packet_lock():
        resources.guard(packet='control')
        for key in ('retained_inventory', 'current_source_view', 'nwm_reach_review',
                    'selector_proposal', 'selected_assets'):
            if value[key] is not None: checked(value[key])
        output.parent.mkdir(exist_ok=True)
        marker = output.with_name(output.name+'.started')
        raw = (json.dumps(dict(kind='first_origin_dependency_contract_started_v1',
            source=identity(__file__), authority=identity(authority_path), output=str(output),
            started_utc=datetime.now(timezone.utc).isoformat()), sort_keys=True)+'\n').encode()
        resources.guard(len(raw), packet='control')
        with marker.open('xb') as stream:
            stream.write(raw); stream.flush()
            import os
            os.fsync(stream.fileno())
        resources.save(output, value, packet='control')
    return identity(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('inventory', 'view', 'reach-review'): parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--proposal', type=Path); parser.add_argument('--output', type=Path)
    parser.add_argument('--selected-assets', type=Path)
    parser.add_argument('--authority', type=Path)
    args = parser.parse_args()
    value = build(args.inventory, args.view, args.reach_review, args.proposal, args.selected_assets)
    require((args.output is None) == (args.authority is None), 'Output and authority must be supplied together')
    receipt = materialize(value, args.output, args.authority) if args.output else None
    print(json.dumps(dict(status='HOLD_INPUT_RELEASE', first_origin=FIRST, origins=51,
        actual_real_mappings=0, network_requests=0, output=receipt), sort_keys=True))


if __name__ == '__main__': main()
