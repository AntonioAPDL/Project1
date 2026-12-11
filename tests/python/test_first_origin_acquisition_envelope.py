"""Offline proposal integrity, unknown costs, accounting and scoped failure cases."""
import copy
import hashlib
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import prepare_first_origin_acquisition_envelope as q


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('Envelope preparation cannot create network sockets')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)


def identity(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


@pytest.fixture
def price(tmp_path):
    producer = tmp_path / 'frozen_producer.py'
    producer.write_bytes(Path(q.pricing.__file__).read_bytes())
    rows = [dict(component=name, source_qualified=False, acquisition_authorized=False,
        complete_consumed_support=False, reuse_credit_bytes=0,
        request_attempts=None, response_body_bytes=None, response_header_bytes=None,
        native_retention_bytes=None, derived_retention_bytes=None, temporary_peak_bytes=None,
        next_pricing_step='Resolve this component before acquisition.') for name in q.COMPONENTS]
    rows[0].update(monthly_chunks=337, complete_day_T_included=False,
        final_closing_endpoint_utc='2021-01-23T00:00:00Z')
    rows[1].update(request_attempts=999, response_body_bytes=49102848, response_header_bytes=16367616,
        prospective_envelope=dict(request_attempts=999, response_body_bytes_cap=49102848,
            response_header_bytes_cap=16367616, acquisition_authorized=False, retries_included=False,
            additional_auth_after_failure_included=False))
    spent = []
    for i in range(7):
        spent.append(dict(packet='prior_group_' + str(i), cost_disposition='SPENT_REMAINS_SPENT',
            ledger_refs=[dict(path=str(tmp_path / ('UNREAD_LEDGER_' + str(i))), bytes=123,
                sha256=hashlib.sha256(str(i).encode()).hexdigest())],
            charged_cost=dict(attempts=1, body_bytes=100+i, header_bytes=None if i == 0 else 10,
                uncertain_body_bytes=20 if i == 0 else 0,
                uncertain_header_bytes=None if i == 0 else 0)))
    return dict(kind='first_qualified_bundle_incremental_pricing_v1', schema_version=1,
        first_origin='2021-01-23', diagnostic_only=True, pricing_complete=False,
        unknown_cost_is_not_zero=True, accepted_for_model_inputs=False, source_adopted=False,
        full_history_acquisition_authorized=False, fitting_authorized=False,
        network_requests=0, native_arrays_read=0, model_fits_started=0, cache_credit_bytes=0,
        source=identity(producer), scope=dict(history_start='1993-01-01', state_dates=10250,
            eligible_complete_gauge_training_dates=10249, nldas_prefix_days=10130,
            nldas_prefix_months=333, recent_GEFS_days=120, recent_GEFS_parents=960, recent_GEFS_fields=1920),
        components=rows, total_incremental_acquisition_bytes=None,
        total_incremental_retention_bytes=None, total_peak_disk_bytes=None,
        storage_obligations=dict(older_individual_member_inventory_reserved_bytes=40*1024**3,
            older_reservation_released=False, candidate_cap_increased=False),
        spent_packet_cost_examples=spent)


def write_price(tmp_path, value):
    path = tmp_path / 'price.json'
    path.write_text(json.dumps(value))
    return path


def test_actual_builder_preserves_holds_unknowns_and_spent_uncertainty(tmp_path, price):
    result = q.build(write_price(tmp_path, price))
    assert result['release_status'] == 'HELD' and result['component_count'] == 8
    assert all(row['full_history_release'] == 'HELD' for row in result['components'])
    assert all(result[key] is None for key in ('full_bundle_attempts_cap',
        'full_bundle_response_body_bytes_cap', 'full_bundle_response_header_bytes_cap',
        'full_bundle_retention_bytes_cap', 'full_bundle_peak_disk_bytes_cap'))
    assert all(result[key] is False for key in ('accepted_for_model_inputs', 'source_adopted',
        'full_history_acquisition_authorized', 'fitting_authorized', 'old_candidate_ceiling_increased'))
    assert result['selected_spent_groups'][0]['charged_cost']['header_bytes'] is None
    assert result['selected_spent_groups'][0]['charged_cost']['uncertain_body_bytes'] == 20
    assert result['old_storage_obligations'] == price['storage_obligations']
    assert result['post_snapshot_expenses_not_reconciled_here'] is True
    assert all(row['cache_credit_bytes'] == 0 for row in result['components'])
    assert result['new_ancillary_allowance_bytes'] == 0
    assert result['clocks']['new_acquisition_expiry_utc'] is None
    assert result['clocks']['inherited_packet_expiry_utc'] == '2026-12-11T20:00:00+00:00'


@pytest.mark.parametrize('change', ['accept', 'credit', 'boolean_count', 'calendar', 'day_T',
    'extra_component', 'duplicate_component', 'inherited_request', 'retry_claim',
    'known_retention', 'unpriced_zero', 'whole_total_zero', 'old_reservation', 'release_storage',
    'duplicate_ledger', 'partial_ledger_overlap', 'negative_cost', 'unknown_header_zeroed'])
def test_malformed_or_widened_price_cannot_become_a_proposal(tmp_path, price, change):
    p = copy.deepcopy(price)
    if change == 'accept': p['source_adopted'] = True
    elif change == 'credit': p['components'][3]['reuse_credit_bytes'] = 1
    elif change == 'boolean_count': p['network_requests'] = False
    elif change == 'calendar': p['scope']['eligible_complete_gauge_training_dates'] += 1
    elif change == 'day_T': p['components'][0]['complete_day_T_included'] = True
    elif change == 'extra_component': p['components'].append(copy.deepcopy(p['components'][0]))
    elif change == 'duplicate_component': p['components'][2]['component'] = p['components'][3]['component']
    elif change == 'inherited_request': p['components'][1]['prospective_envelope']['request_attempts'] += 1
    elif change == 'retry_claim': p['components'][1]['prospective_envelope']['retries_included'] = True
    elif change == 'known_retention': p['components'][0]['native_retention_bytes'] = 0
    elif change == 'unpriced_zero': p['components'][2]['request_attempts'] = 0
    elif change == 'whole_total_zero': p['total_peak_disk_bytes'] = 0
    elif change == 'old_reservation': p['storage_obligations']['older_individual_member_inventory_reserved_bytes'] = 0
    elif change == 'release_storage': p['storage_obligations']['older_reservation_released'] = True
    elif change == 'duplicate_ledger': p['spent_packet_cost_examples'][1] = copy.deepcopy(p['spent_packet_cost_examples'][0])
    elif change == 'partial_ledger_overlap':
        p['spent_packet_cost_examples'][1]['ledger_refs'].append(p['spent_packet_cost_examples'][0]['ledger_refs'][0])
    elif change == 'negative_cost': p['spent_packet_cost_examples'][0]['charged_cost']['attempts'] = -1
    elif change == 'unknown_header_zeroed': p['spent_packet_cost_examples'][0]['charged_cost']['uncertain_header_bytes'] = 0
    with pytest.raises(ValueError): q.build(write_price(tmp_path, p))


def test_nldas_retry_counts_fresh_authentication_without_renewing_old_proposal():
    old = q.nldas_scenario()
    retry = q.nldas_scenario(science_retries=1)
    assert (old['request_attempts_cap'], old['response_body_bytes_cap'], old['response_header_bytes_cap']) == (999,49102848,16367616)
    assert (retry['request_attempts_cap'], retry['response_body_bytes_cap'], retry['response_header_bytes_cap']) == (2331,103661568,38191104)
    assert retry['science_retry_attempts_cap'] == retry['additional_authentication_attempts_cap'] == 666
    assert retry['authentication_retry_attempts_cap'] == 0
    for policy in (old, retry):
        assert policy['alternative_not_additive'] is True
        assert policy['acquisition_authorized'] is policy['completion_guaranteed'] is False
        assert policy['private_authentication_bodies_retained'] is False
        storage = policy['storage']
        assert storage['compression_credit_bytes'] == 0
        assert storage['bounded_coalesced_ledger_required'] is True
        assert storage['legacy_fragment_logger_not_assumed_to_fit'] is True
        assert storage['retained_packet_bytes_cap'] >= sum(storage[k] for k in (
            'raw_nonprivate_response_body_bytes_cap', 'retained_header_bytes_cap',
            'ledger_metadata_bytes_cap', 'derived_output_bytes_cap', 'fixed_control_bytes_cap'))


@pytest.mark.parametrize('months,retries', [(0,0),(-1,0),(333.0,0),(True,0),(333,2),(333,True)])
def test_unsupported_policy_counts_are_refused(months, retries):
    with pytest.raises(ValueError): q.nldas_scenario(months, retries)


def test_gauge_pilot_cannot_imply_complete_history_or_continue_pagination():
    policy = q.gauge_pilot()
    assert policy['request_attempts_cap'] == policy['maximum_pages'] == 1
    assert policy['retry_attempts_cap'] == 0
    assert policy['parent_scope_complete'] is False
    assert policy['observed_cadence_cannot_be_extrapolated_to_all_history'] is True
    assert policy['full_history_attempts_cap'] is policy['full_history_retention_bytes_cap'] is None
    assert policy['target_start'] == '1993-01-01'
    assert policy['closing_support_utc'] == '1993-02-01T00:00:00Z'
    assert 'no automatic' in policy['pagination_or_incomplete_month']


def test_gefs_policy_counts_every_request_and_preserves_mean_control_definition():
    policy = q.recent_gefs_pilot()
    classes = policy['request_classes']
    assert [row['count'] for row in classes] == [8,8,8,8]
    assert sum(row['count'] for row in classes) == policy['request_attempts_cap'] == 32
    assert sum(row['count']*row['body_bytes_per_attempt_cap'] for row in classes) == 17*1024**2
    assert policy['response_body_bytes_cap'] == 17*1024**2
    assert policy['response_header_bytes_cap'] == 512*1024
    assert policy['retry_attempts_cap'] == 0
    assert policy['issue_utc'] == '2020-09-24T00:00:00Z' and policy['lead_hours'] == [54,60,66,72]
    assert policy['parent_generation_and_ETag_must_bind_HEAD_and_native_GET'] is True
    assert policy['index_response_identity_must_be_captured'] is True
    assert policy['native_issue_lead_grid_quantity_and_layer_must_be_verified'] is True
    assert policy['existing_control_messages_and_current_waiter_results_must_be_checked_before_any_request'] is True
    assert policy['incompatible_31member_price_used'] is policy['repeat_existing_successful_probes'] is False
    assert policy['completion_guaranteed'] is False


@pytest.mark.parametrize('term', ['native_body','headers','attempts','derived','scratch'])
def test_storage_terms_cannot_use_negative_or_boolean_values(term):
    args = dict(native_body=0,headers=0,attempts=0,derived=0,scratch=0)
    args[term] = True
    with pytest.raises(ValueError): q.storage_policy(**args)
    args[term] = -1
    with pytest.raises(ValueError): q.storage_policy(**args)


def test_storage_cap_must_cover_control_and_closeout_even_with_no_native_bytes():
    with pytest.raises(ValueError): q.storage_policy(0,0,0,0,0,retained_cap=1)


def test_builder_reads_only_bound_small_metadata_and_counts_all_rereads(tmp_path, price, monkeypatch):
    path = write_price(tmp_path, price)
    allowed = {path, Path(price['source']['path']), Path(q.pricing.__file__), Path(q.__file__)}
    real = Path.read_bytes
    reads = []
    def bounded(p):
        assert p in allowed, 'Unexpected ledger/native access'
        data = real(p); reads.append((p,len(data))); return data
    monkeypatch.setattr(Path, 'read_bytes', bounded)
    result = q.build(path)
    assert result['unique_small_files_read'] == 4
    assert result['metadata_read_bytes'] == sum(size for _,size in reads)
    assert result['metadata_read_bytes'] == 2*sum(row['bytes'] for row in result['small_file_identities'])


def test_tampered_producer_is_rejected_even_with_updated_reference(tmp_path, price):
    producer = Path(price['source']['path'])
    producer.write_text('pass\n')
    price['source'] = identity(producer)
    with pytest.raises(ValueError, match='Imported pricing implementation'):
        q.build(write_price(tmp_path, price))


def test_duplicate_json_keys_are_refused(tmp_path, price):
    path = write_price(tmp_path, price)
    path.write_text(path.read_text()[:-1] + ',"first_origin":"2021-01-23"}')
    with pytest.raises(ValueError, match='Duplicate JSON key'): q.build(path)


def test_cli_prints_a_held_proposal_and_does_not_mutate_global_rules(tmp_path, price, monkeypatch, capsys):
    path = write_price(tmp_path, price)
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    monkeypatch.setattr(sys, 'argv', ['prepare_first_origin_acquisition_envelope.py','--pricing',str(path)])
    q.main()
    result = json.loads(capsys.readouterr().out)
    assert result['network_requests'] == result['native_arrays_read'] == result['model_fits_started'] == 0
    result['runtime_implementation_requirements']['automatic_redirects'] = True
    assert q.RUNTIME_RULES['automatic_redirects'] is False
    assert {p:p.read_bytes() for p in tmp_path.iterdir()} == before
