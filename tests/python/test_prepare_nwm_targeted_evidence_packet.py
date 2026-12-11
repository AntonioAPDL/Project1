"""Fictional finite metadata only; no model, physical arrays or requests."""
from copy import deepcopy
from datetime import date, timedelta
import importlib.util
import json
from pathlib import Path
import socket

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('nwm_evidence_proposal', ROOT/'scripts/prepare_nwm_targeted_evidence_packet.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)


def put(path, value):
    path.write_text(json.dumps(value, allow_nan=False))
    return m.identity(path)


@pytest.fixture
def inputs(tmp_path):
    registry = json.loads(m.ORIGINS.read_text())
    columns = ['origin','role','history_start','history_end','forecast_target_start',
               'forecast_target_end','nwm_complete_days','glofas_days']
    inventory = dict(kind='shared_history_acquisition_cost_inventory_v1', diagnostic_only=True,
        source_adopted=False, full_history_acquisition_authorized=False, origin_scope_columns=columns,
        origin_manifest_drafts=[[r['date'],r['role'],'1993-01-01',r['date'],
            (date.fromisoformat(r['date'])+timedelta(days=1)).isoformat(),
            (date.fromisoformat(r['date'])+timedelta(days=28)).isoformat(),8,28] for r in registry['origins']])
    inv = put(tmp_path/'inventory.json', inventory)
    review = put(tmp_path/'native.json', dict(kind='nwm_cached_version_correspondence_audit_v1',
        native_version_observations={'2021-01-23':'2.0','2022-12-25':'2.2'},
        accepted_for_model_inputs=False, whole_archive_attribution_certified=False))
    contract = dict(kind='first_origin_dependency_preparation_contract_v1', retained_inventory=inv,
        nwm_reach_review=review, accepted_for_model_inputs=False, accepted_origin_manifest_created=False,
        source_adopted=False, full_history_acquisition_authorized=False, fitting_authorized=False,
        model_fits_started=0, real_origin_mappings_run=0, all_origin_readiness=dict(
            registered_origins=51,accepted_origins=0,mappings_per_statistical_specification=459))
    con = put(tmp_path/'contract.json', contract)
    return inv, con


def test_exact_boundary_price_and_unknowns_are_distinct(inputs):
    result = m.build(*(r['path'] for r in inputs))
    proposal = result['boundary_capture_proposal']
    assert proposal['url'] == m.URL
    assert proposal['limits']['attempts'] == 2
    assert sum(r['body_limit_bytes'] for r in proposal['tasks']) == proposal['limits']['body_bytes'] == 65536
    assert sum(r['response_header_limit_bytes'] for r in proposal['tasks']) == 32768
    assert proposal['maximum_response_bytes'] == 98304
    assert proposal['source_generation'] is proposal['expected_native_model_version'] is None
    assert result['v20_target_association']['exact_url'] is None
    assert result['v20_target_association']['response_upper_bound_bytes'] is None
    assert result['v20_target_association']['incremental_attempts'] is None
    assert result['selected_new_scientific_package'] is None
    assert result['deferred_v21_zarr_schema']['gauge_chunk_get_authorized'] is False
    assert all(result[k] == v for k,v in m.FLAGS.items())


def test_cohort_strata_never_promote_unobserved_versions(inputs):
    result = m.build(*(r['path'] for r in inputs))
    rows = result['coverage']['origin_rows']
    assert len(rows) == 51 and sum(r['native_version_observed'] is None for r in rows) == 49
    assert result['coverage']['planning_case_counts'] == {
        'before_announced_v21_transition':6,
        'between_announced_v21_and_final_WCOSS2_migration':31,
        'first_WCOSS2_test_reversion_boundary':1,
        'after_announced_final_WCOSS2_migration':13}
    boundary = next(r for r in rows if r['origin'] == m.BOUNDARY)
    assert boundary['native_version_observed'] is None and boundary['role'] == 'assessment'
    assert all(r['accepted_for_model_inputs'] is False for r in rows)
    assert result['coverage']['planning_cases_are_native_version_facts'] is False


@pytest.mark.parametrize('change', ('inventory_adoption','contract_adoption','wrong_inventory_binding',
    'fitting','mapping','origin_count','native_version','native_scope_promotion','native_hash',
    'role','duplicate_column','extra_cell','wrong_forecast_start','wrong_forecast_end'))
def test_altered_bindings_and_scope_are_refused(tmp_path, inputs, change):
    inv, con = inputs
    inventory, _ = m.document(inv['path']); contract, _ = m.document(con['path'])
    native = m.checked(contract['nwm_reach_review'])
    if change == 'inventory_adoption': inventory['source_adopted'] = True
    if change == 'contract_adoption': contract['accepted_for_model_inputs'] = True
    if change == 'wrong_inventory_binding': contract['retained_inventory']['sha256'] = '0'*64
    if change == 'fitting': contract['fitting_authorized'] = True
    if change == 'mapping': contract['real_origin_mappings_run'] = 1
    if change == 'origin_count': contract['all_origin_readiness']['registered_origins'] = 50
    if change == 'native_version': native['native_version_observations']['2022-12-25'] = '2.1'
    if change == 'native_scope_promotion': native['whole_archive_attribution_certified'] = True
    if change == 'native_hash': contract['nwm_reach_review']['sha256'] = '0'*64
    if change == 'role': inventory['origin_manifest_drafts'][0][1] = 'assessment'
    if change == 'duplicate_column': inventory['origin_scope_columns'][-1] = inventory['origin_scope_columns'][-2]
    if change == 'extra_cell': inventory['origin_manifest_drafts'][0].append('extra')
    if change == 'wrong_forecast_start': inventory['origin_manifest_drafts'][0][4] = '2021-01-23'
    if change == 'wrong_forecast_end': inventory['origin_manifest_drafts'][0][5] = '2021-02-19'
    if change not in ('native_hash',): contract['nwm_reach_review'] = put(tmp_path/'native.json', native)
    new_inv = put(Path(inv['path']), inventory)
    if change != 'wrong_inventory_binding': contract['retained_inventory'] = new_inv
    put(Path(con['path']), contract)
    with pytest.raises(ValueError): m.build(inv['path'],con['path'])


def test_source_policy_is_not_changed_by_prospective_prices(inputs, monkeypatch):
    def forbidden(*args, **kwargs): pytest.fail('No HTTP or sockets allowed')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    result = m.build(*(r['path'] for r in inputs))
    assert result['scientific_requests_started'] == result['scientific_requests_authorized'] == 0
    assert result['boundary_capture_proposal']['scientific_requests_authorized'] == 0
    assert result['browser_transfer_bytes'] is None
    assert len(json.dumps(result,allow_nan=False).encode()) < m.OUTPUT_LIMIT


@pytest.mark.parametrize('body', ['{"a":1,"a":2}', '{"a":NaN}', '[]'])
def test_invalid_metadata_documents_are_refused(tmp_path, body):
    p = tmp_path/'bad.json'; p.write_text(body)
    with pytest.raises(ValueError): m.document(p)


def test_symlink_and_unbounded_metadata_refused(tmp_path):
    p = tmp_path/'real.json'; p.write_text('{}')
    link = tmp_path/'link.json'; link.symlink_to(p)
    with pytest.raises(ValueError): m.identity(link)
    p.write_bytes(b' '*(2*1024**2+1))
    with pytest.raises(ValueError): m.identity(p)
