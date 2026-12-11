"""Bounded fictional contracts; no source adoption, physical reads or requests."""
from copy import deepcopy
from datetime import date, timedelta
import importlib.util
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('first_origin_contract', ROOT/'scripts/prepare_first_origin_dependency_contract.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)


def put(tmp_path, name, value):
    path = tmp_path/name
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')
    return m.identity(path)


@pytest.fixture
def inputs(tmp_path):
    registered = json.loads((ROOT/'config/calibration_input_preparation_20261207.json').read_text())['origins']
    roles = {row['date']:row['role'] for row in registered}
    profiles = {name:dict(profile_id=name, provider_dataset_id='fictional-provider', native_field_id='fictional-field',
        accepted_for_model_inputs=False, complete_consumed_support=False,
        **{field:'UNKNOWN' for field in m.STATUS_FIELDS}) for name in sorted(m.EXPECTED_IDS)}
    view = dict(kind='scoped_source_evidence_view_v1', diagnostic_only=True, accepted_for_model_inputs=False,
        recipes={m.RECIPE:dict(required_profile_ids=sorted(profiles))}, profiles=profiles, origin_roles=roles)
    columns = ['origin', 'role', 'history_start', 'history_end', 'forecast_target_start',
               'forecast_target_end', 'nwm_complete_days', 'glofas_days']
    rows = [[origin, role, m.START, origin,
        (date.fromisoformat(origin)+timedelta(days=1)).isoformat(),
        (date.fromisoformat(origin)+timedelta(days=28)).isoformat(), 8, 28] for origin, role in roles.items()]
    inventory = dict(kind='shared_history_acquisition_cost_inventory_v1', diagnostic_only=True,
        source_adopted=False, full_history_acquisition_authorized=False, origin_scope_columns=columns,
        origin_manifest_drafts=rows, prefix_summary=dict(months=333, unique_daily_targets=10130),
        rolling_GEFS_first_origin=dict(day_issue_pairs=120, mean_control_parents_before_verified_reuse=960,
            variable_fields_before_verified_reuse=1920),
        mapping_counts=dict(registered_origins=51, model_variants=9,
            one_statistical_input_specification_mappings=459, actual_mappings_launched=0),
        nldas_month_cost_proposal=dict(proposed_response_body_upper_bound_bytes=49102848,
            proposed_response_header_upper_bound_bytes=16367616, total_requests=999,
            full_history_authorization_granted=False))
    review = dict(kind='nwm_cached_version_correspondence_audit_v1',
        native_version_observations={'2021-01-23':'2.0', '2022-12-25':'2.2'},
        entire_archive_attributed=False, accepted_for_model_inputs=False)
    return inventory, view, review


def build_inputs(tmp_path, values):
    refs = [put(tmp_path, name+'.json', value) for name,value in zip(('inventory','view','review'), values)]
    return m.build(*(ref['path'] for ref in refs))


def test_actual_shape_reuses_inventory_and_keeps_all_origins_held(tmp_path, inputs):
    result = build_inputs(tmp_path, inputs)
    assert result['first_origin']['historical_state_dates'] == 10250
    assert result['first_origin']['prefix_target_days'] + result['first_origin']['recent_GEFS_target_days'] == 10250
    assert result['first_origin']['recent_GEFS_mean_control_parents'] == 960
    assert result['all_origin_readiness']['mappings_per_statistical_specification'] == 459
    assert len(result['all_origin_readiness']['model_variants']) == 9
    readiness = result['all_origin_readiness']['rows']
    assert len(readiness) == 51 and sum(row[2] is not None for row in readiness) == 2
    assert all(row[3] == 'HOLD_INPUT_RELEASE' for row in readiness)
    assert result['required_source_profiles'] and len(result['required_source_profiles']) == 11
    assert result['actual_selector_proposal_check']['status'] == 'HOLD_NWM_SELECTOR_BINDINGS'
    assert result['existing_loader']['real_accepted_manifest_ready'] is False
    for key, value in m.FLAGS.items(): assert result[key] == value


def test_current_retained_inventory_and_source_view_schema_agree():
    runtime = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
    inventory = runtime/'qualified_input_preparation_20261210_r01/release/shared_history_acquisition_inventory.r01.json'
    view = runtime/'source_evidence_resolution_20261210_r01/evidence/source_evidence_view.r02.json'
    if not inventory.exists() or not view.exists():
        pytest.skip('Retained local integration evidence is not present on this machine')
    ids, rows = m.validate_inputs(m.document(inventory)[0], m.document(view)[0])
    assert 'gauge_utc_history' in ids and len(rows) == 51


@pytest.mark.parametrize('mutation', ('missing_profile', 'promote_source', 'role_change', 'wrong_first_dependency',
    'wrong_mapping_count', 'wrong_cost', 'wrong_review_kind', 'duplicate_column', 'extra_cell',
    'missing_cell', 'wrong_forecast_start', 'wrong_forecast_end'))
def test_incompatible_scope_or_scientific_promotion_is_refused(tmp_path, inputs, mutation):
    inventory, view, review = inputs
    if mutation == 'missing_profile': view['recipes'][m.RECIPE]['required_profile_ids'].pop()
    if mutation == 'promote_source': view['profiles']['nwm_future']['accepted_for_model_inputs'] = True
    if mutation == 'role_change': view['origin_roles']['2021-01-23'] = 'assessment'
    if mutation == 'wrong_first_dependency': inventory['rolling_GEFS_first_origin']['day_issue_pairs'] = 119
    if mutation == 'wrong_mapping_count': inventory['mapping_counts']['actual_mappings_launched'] = 1
    if mutation == 'wrong_cost': inventory['nldas_month_cost_proposal']['proposed_response_body_upper_bound_bytes'] = 0
    if mutation == 'wrong_review_kind': review['kind'] = 'unscoped_claim'
    if mutation == 'duplicate_column': inventory['origin_scope_columns'][-1] = inventory['origin_scope_columns'][-2]
    if mutation == 'extra_cell': inventory['origin_manifest_drafts'][0].append('extra')
    if mutation == 'missing_cell': inventory['origin_manifest_drafts'][0].pop()
    if mutation == 'wrong_forecast_start': inventory['origin_manifest_drafts'][0][4] = '2021-01-23'
    if mutation == 'wrong_forecast_end': inventory['origin_manifest_drafts'][0][5] = '2021-02-19'
    with pytest.raises(ValueError): build_inputs(tmp_path, inputs)


def test_unknown_costs_never_become_zero_or_credits(tmp_path, inputs):
    result = build_inputs(tmp_path, inputs)
    costs = result['component_costs']
    assert costs['total_incremental_acquisition_bytes'] is None
    assert costs['total_retention_and_scratch_bytes'] is None
    assert costs['acquisition_admitted'] is False
    for row in costs['components']:
        assert row['reuse_credit_bytes'] == 0
        assert row['native_retention_bytes'] is None
        if row['status'].startswith('UNPRICED'): assert row['response_body_bytes'] is None
    nldas = costs['components'][-1]
    assert nldas['response_body_bytes'] + nldas['response_header_bytes'] == 65470464


def test_dependency_graph_is_acyclic_and_does_not_require_support_before_acquisition(tmp_path, inputs):
    result = build_inputs(tmp_path, inputs)
    seen = set()
    for node in result['dependency_closure']:
        assert set(node['requires']) <= seen
        assert node['status'] == 'HOLD'
        seen.add(node['node'])
    assert 'nine_real_no_fit_mappings' in seen


@pytest.fixture
def proposal(tmp_path):
    origin = '2022-12-25'; hashes = dict(history='a'*64, forecast='b'*64)
    evidence = put(tmp_path, 'fictional-evidence.json', dict(unit_fixture=True,
        note='Parsing and binding only; no actual scientific evidence'))
    history_scope = put(tmp_path, 'fictional-history-scope.json', dict(kind='nwm_geographic_scope_decision_v1',
        unit_fixture=True, decision='ACCEPTED', root_review_approved=True, study_site_id='11160500',
        native_model_version='2.1', native_feature_id=1001, eligible_origins=[origin],
        roles=['retrospective'], evidence_refs=[evidence]))
    forecast_scope = put(tmp_path, 'fictional-forecast-scope.json', dict(kind='nwm_geographic_scope_decision_v1',
        unit_fixture=True, decision='ACCEPTED', root_review_approved=True, study_site_id='11160500',
        native_model_version='2.2', native_feature_id=2002, eligible_origins=[origin],
        roles=['issued_forecast'], evidence_refs=[evidence]))
    history = dict(component_id='historical', role='retrospective', native_model_version='2.1',
        native_feature_id=1001, provider_dataset_id='fictional-retrospective', native_field_id='streamflow',
        asset_sha256=hashes['history'], target_start=m.START, target_end=origin,
        geographic_scope_decision=history_scope)
    future = dict(component_id='future', role='issued_forecast', native_model_version='2.2',
        native_feature_id=2002, provider_dataset_id='fictional-forecast', native_field_id='streamflow',
        asset_sha256=hashes['forecast'], target_start='2022-12-26', target_end='2023-01-02',
        geographic_scope_decision=forecast_scope)
    for name, selector in (('history', history), ('forecast', future)):
        selector['native_version_scope_evidence'] = put(tmp_path, 'fictional-'+name+'-version.json',
            dict(kind='nwm_native_version_scope_evidence_v1', unit_fixture=True,
                root_review_approved=True, native_version_qualified=True,
                native_model_version=selector['native_model_version'], component_ids=[selector['component_id']],
                roles=[selector['role']], eligible_origins=[origin], target_start=selector['target_start'],
                target_end=selector['target_end'], evidence_refs=[evidence]))
    correspondence = put(tmp_path, 'fictional-correspondence.json',
        dict(kind='nwm_history_forecast_correspondence_decision_v1', unit_fixture=True,
            decision='ACCEPTED', root_review_approved=True, study_site_id='11160500', origin=origin,
            history_component_ids=['historical'], forecast_component_id='future', evidence_refs=[evidence]))
    return dict(kind='nwm_origin_selector_proposal_v1', origin=origin, study_site_id='11160500',
        asset_sha256=hashes, history_selectors=[history], forecast_selector=future,
        history_forecast_correspondence_decision=correspondence)


def check(proposal):
    return m.check_proposal(proposal, {'2022-12-25':'2.2'}, proposal['asset_sha256'])


def test_complete_fictional_binding_still_never_accepts_sources(proposal):
    result = check(proposal)
    assert result['status'] == 'BINDING_SCHEMA_COMPLETE_NOT_SOURCE_ACCEPTANCE'
    assert result['scientific_acceptance_assessed'] is False
    assert result['accepted_for_model_inputs'] is False
    assert result['real_origin_mappings_run'] == 0
    assert proposal['history_selectors'][0]['native_feature_id'] != proposal['forecast_selector']['native_feature_id']


@pytest.mark.parametrize('mutation', ('unknown_version', 'native_version_conflict', 'wrong_gauge', 'wrong_field',
    'wrong_feature', 'wrong_asset', 'history_gap', 'wrong_forecast_day', 'missing_correspondence',
    'missing_scope', 'missing_native_scope', 'two_record_match_only'))
def test_missing_or_contradictory_selector_evidence_remains_held(proposal, mutation):
    if mutation == 'unknown_version': proposal['forecast_selector']['native_model_version'] = 'UNKNOWN'
    if mutation == 'native_version_conflict': proposal['forecast_selector']['native_model_version'] = '2.1'
    if mutation == 'wrong_gauge': proposal['study_site_id'] = '11161000'
    if mutation == 'wrong_field': proposal['forecast_selector']['native_field_id'] = 'feature_id'
    if mutation == 'wrong_feature': proposal['forecast_selector']['native_feature_id'] = 17684066
    if mutation == 'wrong_asset': proposal['forecast_selector']['asset_sha256'] = 'c'*64
    if mutation == 'history_gap': proposal['history_selectors'][0]['target_start'] = '1993-01-02'
    if mutation == 'wrong_forecast_day': proposal['forecast_selector']['target_start'] = '2022-12-25'
    if mutation == 'missing_correspondence': proposal.pop('history_forecast_correspondence_decision')
    if mutation == 'missing_scope': proposal['forecast_selector'].pop('geographic_scope_decision')
    if mutation == 'missing_native_scope': proposal['forecast_selector'].pop('native_version_scope_evidence')
    if mutation == 'two_record_match_only':
        proposal['forecast_selector']['geographic_scope_decision'] = proposal['history_forecast_correspondence_decision']
    result = check(proposal)
    assert result['status'] == 'HOLD_NWM_SELECTOR_BINDINGS'
    assert result['issues'] and result['accepted_for_model_inputs'] is False


def test_missing_independent_assets_is_held_even_with_self_consistent_proposal(proposal):
    result = m.check_proposal(proposal, {'2022-12-25':'2.2'})
    assert 'Independent selected-asset identities are missing or differ' in result['issues']


def test_version_evidence_must_cover_the_entire_component(tmp_path, proposal):
    ref = proposal['forecast_selector']['native_version_scope_evidence']
    native = m.checked(ref); native['target_end'] = '2023-01-01'
    proposal['forecast_selector']['native_version_scope_evidence'] = put(tmp_path, 'short-version.json', native)
    assert 'Native-version evidence target scope is incomplete' in check(proposal)['issues']


def test_build_accepts_an_independently_bound_hypothetical_asset_selection(tmp_path, inputs, proposal):
    refs = [put(tmp_path, name+'.json', value) for name,value in zip(('inventory','view','review'), inputs)]
    evidence = put(tmp_path, 'selection-evidence.json', dict(unit_fixture=True))
    selected = put(tmp_path, 'selected.json', dict(kind='nwm_independent_asset_selection_v1',
        unit_fixture=True, root_review_approved=True, origin=proposal['origin'],
        asset_sha256=proposal['asset_sha256'], independent_selection_evidence_refs=[evidence]))
    prop = put(tmp_path, 'proposal.json', proposal)
    result = m.build(*(ref['path'] for ref in refs), prop['path'], selected['path'])
    assert result['actual_selector_proposal_check']['status'] == 'BINDING_SCHEMA_COMPLETE_NOT_SOURCE_ACCEPTANCE'
    assert result['accepted_for_model_inputs'] is False and result['selected_assets'] == selected


def gapfill_proposal(tmp_path, proposal):
    history = proposal['history_selectors'][0]; history['target_end'] = '2022-12-24'
    gap = deepcopy(history); gap.update(component_id='gap', role='forecast_gapfill',
        target_start=proposal['origin'], target_end=proposal['origin'], issue_utc='2022-12-24T00:00:00Z',
        valid_utc='2022-12-26T00:00:00Z', lead_hours=48, exception_label='labelled prior issue',
        native_support_operator='UTC_day_samples_with_closing_midnight')
    geo = m.checked(gap['geographic_scope_decision']); geo['roles'] = ['forecast_gapfill']
    gap['geographic_scope_decision'] = put(tmp_path, 'gap-geo.json', geo)
    native = m.checked(gap['native_version_scope_evidence'])
    native.update(component_ids=['gap'], roles=['forecast_gapfill'])
    gap['native_version_scope_evidence'] = put(tmp_path, 'gap-version.json', native)
    proposal['history_selectors'].append(gap)
    correspondence = m.checked(proposal['history_forecast_correspondence_decision'])
    correspondence['history_component_ids'].append('gap')
    proposal['history_forecast_correspondence_decision'] = put(tmp_path, 'gap-correspondence.json', correspondence)
    return gap


def test_closing_midnight_valid_support_need_not_precede_information_deadline(tmp_path, proposal):
    gapfill_proposal(tmp_path, proposal)
    assert check(proposal)['status'] == 'BINDING_SCHEMA_COMPLETE_NOT_SOURCE_ACCEPTANCE'


def test_ordinary_instant_inside_target_is_valid(tmp_path, proposal):
    gap = gapfill_proposal(tmp_path, proposal)
    gap.update(native_support_operator='UTC_day_instantaneous_samples',
        valid_utc='2022-12-25T12:00:00Z', lead_hours=36)
    assert check(proposal)['status'] == 'BINDING_SCHEMA_COMPLETE_NOT_SOURCE_ACCEPTANCE'


@pytest.mark.parametrize('mutation', ('naive', 'non_UTC', 'future_issue', 'reverse', 'wrong_lead',
    'string_lead', 'missing_label', 'unknown_operator', 'closing_without_operator', 'later_next_day'))
def test_gapfill_timing_and_native_lead_must_be_explicit_and_consistent(tmp_path, proposal, mutation):
    gap = gapfill_proposal(tmp_path, proposal)
    if mutation == 'naive': gap['issue_utc'] = '2022-12-24T00:00:00'
    if mutation == 'non_UTC': gap['issue_utc'] = '2022-12-24T00:00:00-08:00'
    if mutation == 'future_issue': gap['issue_utc'] = '2022-12-26T00:00:00Z'; gap['lead_hours'] = 0
    if mutation == 'reverse': gap['issue_utc'] = '2022-12-27T00:00:00Z'; gap['lead_hours'] = -24
    if mutation == 'wrong_lead': gap['lead_hours'] = 47
    if mutation == 'string_lead': gap['lead_hours'] = '48'
    if mutation == 'missing_label': gap.pop('exception_label')
    if mutation == 'unknown_operator': gap['native_support_operator'] = 'UNKNOWN'
    if mutation == 'closing_without_operator': gap['native_support_operator'] = 'UTC_day_instantaneous_samples'
    if mutation == 'later_next_day': gap['valid_utc'] = '2022-12-26T06:00:00Z'; gap['lead_hours'] = 54
    assert check(proposal)['status'] == 'HOLD_NWM_SELECTOR_BINDINGS'


def test_tampered_evidence_is_detected(proposal):
    path = Path(proposal['forecast_selector']['geographic_scope_decision']['path'])
    path.write_text('{}')
    assert check(proposal)['status'] == 'HOLD_NWM_SELECTOR_BINDINGS'


def test_non_document_scope_is_a_hold_not_a_crash(tmp_path, proposal):
    proposal['forecast_selector']['geographic_scope_decision'] = put(tmp_path, 'list-scope.json', [])
    assert check(proposal)['status'] == 'HOLD_NWM_SELECTOR_BINDINGS'


def test_build_opens_no_physical_data_and_makes_no_network_calls(tmp_path, inputs, monkeypatch):
    import socket
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('No network is allowed'))
    result = build_inputs(tmp_path, inputs)
    assert result['network_requests'] == 0 and result['model_fits_started'] == 0
    assert 'assets' not in result


def test_json_duplicate_nonfinite_symlink_and_oversize_are_refused(tmp_path):
    path = tmp_path/'bad.json'
    path.write_text('{"same":1,"same":2}')
    with pytest.raises(ValueError, match='Duplicate'): m.document(path)
    path.write_text('{"value":NaN}')
    with pytest.raises(ValueError, match='Nonfinite'): m.document(path)
    link = tmp_path/'link.json'; link.symlink_to(path)
    with pytest.raises(ValueError, match='Canonical'): m.identity(link)
    path.write_bytes(b' '*(2*1024**2+1))
    with pytest.raises(ValueError, match='Finite'): m.identity(path)


def test_output_requires_separate_exact_reviewed_authority(tmp_path, inputs):
    result = build_inputs(tmp_path, inputs)
    authority = put(tmp_path, 'wrong-authority.json', dict(root_review_approved=False))
    with pytest.raises(ValueError, match='root-reviewed'):
        m.materialize(result, tmp_path/'never.json', authority['path'])
    assert not (tmp_path/'never.json').exists()


def local_materialization(tmp_path, result, monkeypatch):
    from contextlib import nullcontext
    from datetime import datetime as RealDateTime, timezone
    from types import SimpleNamespace
    class TestClock(RealDateTime):
        @classmethod
        def now(cls, tz=None): return RealDateTime(2026, 12, 11, 3, tzinfo=timezone.utc)
    monkeypatch.setattr(m, 'datetime', TestClock)
    control = tmp_path/'control'
    shared = put(tmp_path, 'fictional-local-phase.json', dict(unit_fixture=True))
    helper = SimpleNamespace(CONTROL=control, AUTHORITY=Path(shared['path']),
        packet_lock=nullcontext, guard=lambda *a, **kw: None)
    def save(path, value, **kwargs):
        with path.open('x') as stream: json.dump(value, stream)
    helper.save = save
    monkeypatch.setattr(m.importlib.util, 'spec_from_file_location', lambda *a, **kw: object())
    monkeypatch.setattr(m.importlib.util, 'module_from_spec', lambda spec: helper)
    # Supply the no-op test loader through the object returned above.
    spec = SimpleNamespace(loader=SimpleNamespace(exec_module=lambda module: None))
    monkeypatch.setattr(m.importlib.util, 'spec_from_file_location', lambda *a, **kw: spec)
    output = control/'contract.json'
    authority = put(tmp_path, 'fictional-execution-authority.json',
        dict(kind='first_origin_dependency_contract_authority_v1', unit_fixture=True,
            root_review_approved=True, no_HTTP=True, source=m.identity(m.__file__),
            output=str(output), resource_helper=m.identity(m.RESOURCE_HELPER),
            shared_phase_authority=shared, expires_utc='2026-12-11T20:00:00+00:00',
            inputs={key:result[key] for key in ('retained_inventory', 'current_source_view',
                'nwm_reach_review', 'selector_proposal', 'selected_assets')}))
    return output, authority['path'], helper


def test_exclusive_materialization_is_local_and_single_use(tmp_path, inputs, monkeypatch):
    result = build_inputs(tmp_path, inputs)
    output, authority, _ = local_materialization(tmp_path, result, monkeypatch)
    ref = m.materialize(result, output, authority)
    assert ref == m.identity(output)
    assert output.with_name(output.name+'.started').exists()
    with pytest.raises(FileExistsError): m.materialize(result, output, authority)


def test_failed_materialization_preserves_start_marker_and_refuses_restart(tmp_path, inputs, monkeypatch):
    result = build_inputs(tmp_path, inputs)
    output, authority, helper = local_materialization(tmp_path, result, monkeypatch)
    def fail(*a, **kw): raise ValueError('simulated later resource guard failure')
    helper.save = fail
    with pytest.raises(ValueError, match='later resource'): m.materialize(result, output, authority)
    assert not output.exists() and output.with_name(output.name+'.started').exists()
    with pytest.raises(FileExistsError): m.materialize(result, output, authority)


def test_post_build_input_change_is_refused_before_start_marker(tmp_path, inputs, monkeypatch):
    result = build_inputs(tmp_path, inputs)
    output, authority, _ = local_materialization(tmp_path, result, monkeypatch)
    Path(result['nwm_reach_review']['path']).write_text('{}')
    with pytest.raises(ValueError, match='identity changed'): m.materialize(result, output, authority)
    assert not output.exists() and not output.with_name(output.name+'.started').exists()
