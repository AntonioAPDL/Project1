"""Finite pricing arithmetic, identity/accounting controls and actual small docs."""
import copy
from datetime import date
import hashlib
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import price_first_qualified_bundle as p


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('Pricing tests cannot create sockets')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)


def ref(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write_ledger(tmp_path, rows):
    path = tmp_path/'ledger.jsonl'
    path.write_bytes(b''.join((json.dumps(x)+'\n').encode() for x in rows))
    return ref(path)


def nldas_receipt(tmp_path, *, body=20, uncertain=0, settled=True):
    rows = [dict(event='request', name='earthdata_auth', body_reservation=32, header_reservation=16),
            dict(event='response_headers', name='earthdata_auth'),
            dict(event='wire_charge', name='earthdata_auth', part='body', observed_bytes=body-uncertain,
                 uncertain_bytes=uncertain),
            dict(event='wire_charge', name='earthdata_auth', part='header', observed_bytes=10, uncertain_bytes=0)]
    if settled:
        rows.append(dict(event='request_settled', name='earthdata_auth', body_wire_bytes=body,
                         header_bytes=10, uncertain_body_bytes=uncertain, uncertain_header_bytes=0))
    return dict(attempts=1, ledger=write_ledger(tmp_path, rows),
        costs=dict(body_wire_bytes=body, header_bytes=10, uncertain_body_bytes=uncertain, uncertain_header_bytes=0))


def gauge_receipt(tmp_path, *, status='HOLD'):
    ledger = write_ledger(tmp_path, [dict(event='request'), dict(event='response_headers'),
        dict(event='request_settled', attempts=1, cumulative_body_wire_bytes=100,
             cumulative_header_bytes=10, uncertain_body_bytes=20, uncertain_header_bytes=0)])
    return dict(status=status, accounting=dict(unsettled_or_ambiguous=False, within_limits=True,
        ledger=ledger, costs=dict(attempts=1, body=100, header=10, uncertain_body=20, uncertain_header=0)))


def calendar_documents():
    evidence = p.Evidence()
    return evidence.document(p.INVENTORY)[0], evidence.document(p.CONTRACT)[0]


def test_prefix_calendar_and_gauge_exclusion_are_independently_reconciled():
    inventory, contract = calendar_documents()
    prefix, gauge = p.validate_calendar(inventory, contract)
    assert len(prefix) == 333 and sum(x['days'] for x in prefix) == 10130
    assert next(x for x in prefix if x['month'] == '1996-02')['days'] == 29
    assert prefix[-1]['last'] == '2020-09-25' and prefix[-1]['days'] == 25
    assert len(gauge) == 337 and sum(x['days'] for x in gauge) == 10249
    assert gauge[-1]['last'] == '2021-01-22' and contract['first_origin']['historical_state_dates'] == 10250


@pytest.mark.parametrize('mutation', ['soil', 'last_midnight', 'complete_T', 'parents'])
def test_calendar_or_mean_control_scope_changes_refused(mutation):
    inventory, contract = calendar_documents()
    if mutation == 'soil':
        i = inventory['monthly_chunk_columns'].index('soil_hourly_values')
        inventory['monthly_chunks'][0][i] += 1
    elif mutation == 'last_midnight':
        i = inventory['monthly_chunk_columns'].index('rain_last_hour_utc')
        inventory['monthly_chunks'][-1][i] = '2020-09-25T00:00:00Z'
    elif mutation == 'complete_T':
        contract['first_origin']['gauge_complete_day_T_excluded'] = False
    else:
        inventory['rolling_GEFS_first_origin']['mean_control_parents_before_verified_reuse'] = 14880
    with pytest.raises(ValueError, match='calendar|dependencies'):
        p.validate_calendar(inventory, contract)


@pytest.mark.parametrize('mutation', ['duplicate_column', 'extra_column', 'extra_cell', 'missing_cell'])
def test_malformed_monthly_schema_cannot_be_silently_truncated(mutation):
    inventory, contract = calendar_documents()
    if mutation == 'duplicate_column':
        inventory['monthly_chunk_columns'][-1] = inventory['monthly_chunk_columns'][-2]
    elif mutation == 'extra_column':
        inventory['monthly_chunk_columns'].append('unexpected')
    elif mutation == 'extra_cell':
        inventory['monthly_chunks'][0].append('silently ignored without a width check')
    else:
        inventory['monthly_chunks'][0].pop()
    with pytest.raises(ValueError, match='columns and row widths'):
        p.validate_calendar(inventory, contract)


def test_inherited_envelope_counts_authentication_without_new_authority():
    inventory, _ = calendar_documents()
    out = p.nldas_envelope(inventory['nldas_month_cost_proposal'])
    assert out['request_attempts'] == 999
    assert out['response_body_bytes_cap'] == 49102848
    assert out['response_header_bytes_cap'] == 16367616
    assert out['acquisition_authorized'] is out['completion_guaranteed'] is False
    assert out['authentication_reuse_assumed'] is out['additional_auth_after_failure_included'] is False


@pytest.mark.parametrize('key,value', [('months', 333.0), ('authentication_requests', True),
                                     ('total_requests', 998), ('retries_included', True)])
def test_changed_or_untyped_proposal_refused(key, value):
    inventory, _ = calendar_documents()
    proposal = inventory['nldas_month_cost_proposal']
    proposal[key] = value
    with pytest.raises(ValueError):
        p.nldas_envelope(proposal)


def test_nldas_fragment_replay_keeps_uncertain_exposure_spent(tmp_path):
    receipt = nldas_receipt(tmp_path, body=20, uncertain=12)
    out, per = p.replay_nldas_ledger(receipt, p.Evidence())
    assert out['body_bytes'] == 20 and out['uncertain_body_bytes'] == 12
    assert per['earthdata_auth']['body_wire_bytes'] == 20


def test_unsettled_ledger_cannot_be_priced_as_zero(tmp_path):
    with pytest.raises(ValueError, match='unsettled'):
        p.replay_nldas_ledger(nldas_receipt(tmp_path, settled=False), p.Evidence())


def test_changed_ledger_identity_and_summary_refused(tmp_path):
    receipt = nldas_receipt(tmp_path)
    path = Path(receipt['ledger']['path'])
    path.write_bytes(path.read_bytes()+b'\n')
    with pytest.raises(ValueError, match='identity'):
        p.replay_nldas_ledger(receipt, p.Evidence())
    receipt['ledger'] = ref(path)
    receipt['costs']['body_wire_bytes'] += 1
    # Remove the deliberate extra blank row before checking the independent
    # settlement/summary disagreement rather than JSON framing.
    path.write_bytes(path.read_bytes().rstrip()+b'\n')
    receipt['ledger'] = ref(path)
    with pytest.raises(ValueError, match='summary differs'):
        p.replay_nldas_ledger(receipt, p.Evidence())


def test_gauge_hold_does_not_erase_charged_bytes(tmp_path):
    receipt = gauge_receipt(tmp_path, status='HOLD')
    cost = p.replay_gauge_ledger(receipt, p.Evidence())
    assert cost['body_bytes'] == 100 and cost['uncertain_body_bytes'] == 20


def test_gauge_accounting_ambiguity_refused(tmp_path):
    receipt = gauge_receipt(tmp_path)
    receipt['accounting']['unsettled_or_ambiguous'] = True
    with pytest.raises(ValueError, match='Settled gauge'):
        p.replay_gauge_ledger(receipt, p.Evidence())


def test_unknown_headers_remain_null_and_negative_or_boolean_costs_refused():
    out = p.normal_cost(2, 100, None, 0, None)
    assert out['header_bytes'] is out['uncertain_header_bytes'] is None
    with pytest.raises(ValueError): p.normal_cost(2, 100, None, 0, 0)
    with pytest.raises(ValueError): p.normal_cost(True, 100, 10)
    with pytest.raises(ValueError): p.normal_cost(2, -1, 10)
    with pytest.raises(ValueError): p.normal_cost(2, 100, 10, 101)


def packet(path='/tmp/a', *, body=10, sha='a'*64):
    return dict(packet='fictional', ledger_refs=[dict(path=path, bytes=1, sha256=sha)],
                charged_cost=p.normal_cost(1, body, 2), cost_disposition='SPENT_REMAINS_SPENT')


def test_repeated_identical_ledger_cost_is_counted_once():
    a = packet()
    b = dict(a, packet='same packet under another profile')
    assert len(p.unique_spent_packets([a, b])) == 1


def test_composite_ledger_order_does_not_create_another_expense():
    a = packet()
    a['ledger_refs'] += packet('/tmp/b')['ledger_refs']
    b = dict(a, ledger_refs=list(reversed(a['ledger_refs'])))
    assert len(p.unique_spent_packets([a, b])) == 1


@pytest.mark.parametrize('change', ['cost', 'hash', 'composite_overlap'])
def test_changed_or_overlapping_ledger_groups_refused(change):
    a = packet()
    b = copy.deepcopy(a)
    if change == 'cost': b['charged_cost']['body_bytes'] = 11
    elif change == 'hash': b['ledger_refs'][0]['sha256'] = 'b'*64
    else: b['ledger_refs'] += packet('/tmp/b')['ledger_refs']
    with pytest.raises(ValueError, match='Overlapping'):
        p.unique_spent_packets([a, b])


def test_gauge_scenarios_distinguish_points_duplicates_pagination_and_bounds():
    months = p.month_days(date(1993,1,1), date(2021,1,22))
    sample = dict(summary=dict(native_points=2977, requested_days=31, largest_observed_spacing_seconds=900),
        native_archive=dict(uncompressed_bytes=1474225, gzip=dict(bytes=90415)),
        accounting=dict(costs=dict(body=1474598, header=1085)))
    scenarios = p.gauge_scenarios(months, sample)
    assert [x['theoretical_page_requests_at_10000_points'] for x in scenarios] == [337,337,1684]
    for row in scenarios:
        assert row['monthly_requested_points_including_shared_midnights']-row['unique_points_if_dense'] == 336
        assert row['estimate_is_upper_bound'] is row['estimate_is_acquisition_authority'] is False
    assert scenarios[0]['estimated_body_bytes'] == 487524290
    assert scenarios[0]['estimated_gzip_native_bytes'] == 29892560
    assert scenarios[-1]['one_page_per_month_sufficient_if_dense'] is False


def test_exact_rational_ceiling_avoids_downward_float_rounding():
    assert p.ceil_ratio(10,3) == 4
    assert p.ceil_ratio(10**24+1,10**12) == 10**12+1
    with pytest.raises(ValueError): p.ceil_ratio(1,0)
    with pytest.raises(ValueError): p.ceil_ratio(1.0,2)


@pytest.mark.parametrize('raw', [b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}'])
def test_ambiguous_json_refused(raw):
    with pytest.raises(ValueError): p.finite_json(raw)


def test_small_evidence_identity_types_symlink_and_read_budget(tmp_path, monkeypatch):
    path=tmp_path/'small.json'; path.write_bytes(b'{}')
    r=ref(path)
    evidence=p.Evidence()
    changed=dict(r, bytes=2.0)
    with pytest.raises(ValueError, match='typed evidence'): evidence.checked(changed)
    link=tmp_path/'link.json'; link.symlink_to(path)
    with pytest.raises(ValueError, match='regular evidence'): evidence.document(link)
    monkeypatch.setattr(p,'MAX_READ',1)
    with pytest.raises(ValueError, match='read limit'): p.Evidence().document(path)


def test_actual_small_receipt_build_has_no_native_access_or_fake_total(monkeypatch):
    original=p.Evidence.raw
    def restricted(self,path,reference=None):
        assert Path(path).suffix in ('.json','.jsonl','.py'), 'No native/CSV/RDS/array files may be read'
        return original(self,path,reference)
    monkeypatch.setattr(p.Evidence,'raw',restricted)
    report=p.build()
    assert report['total_incremental_acquisition_bytes'] is None
    assert report['total_incremental_retention_bytes'] is None
    assert report['total_peak_disk_bytes'] is None and report['pricing_complete'] is False
    assert report['storage_obligations']['older_individual_member_inventory_reserved_bytes'] == 40*1024**3
    assert report['storage_obligations']['older_reservation_released'] is False
    assert report['cache_credit_bytes'] == 0
    assert all(x['reuse_credit_bytes'] == 0 for x in report['components'])
    unknown=[x for x in report['components'] if x['component']!='nldas_prefix_rain_and_soil_with_authentication']
    assert all(x['response_body_bytes'] is None and x['temporary_peak_bytes'] is None for x in unknown)
    assert report['network_requests']==report['native_arrays_read']==report['scalar_archive_scans']==report['model_fits_started']==0
    assert report['source_adopted'] is report['accepted_for_model_inputs'] is report['full_history_acquisition_authorized'] is False
    groups=report['spent_packet_cost_examples']
    assert len(groups)==7
    assert next(x for x in groups if x['packet']=='gefs_failed_first_campaign_ancestor')['charged_cost']['body_bytes']==85252980
    assert next(x for x in groups if x['packet']=='gauge_month_201001')['charged_cost']['body_bytes']==1473982
    assert next(x for x in groups if x['packet']=='gefs_later_campaign_and_final_supplement')['charged_cost']['header_bytes'] is None
    assert report['evidence_read_bytes'] < p.MAX_READ
    assert report['source'] in report['evidence_refs']
    assert len(json.dumps(report,allow_nan=False).encode()) < p.MAX_REPORT
