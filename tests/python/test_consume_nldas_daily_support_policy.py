"""Daily target scope must not truncate native support or expand source adoption."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[2]/'scripts/consume_nldas_daily_support_policy.py'
SPEC = importlib.util.spec_from_file_location('nldas_daily_support_consumer', PATH)
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


@pytest.fixture
def view():
    return dict(kind='nldas_provider_supported_equivalence_policy_view_v1', schema_version=1,
        policy_id=m.POLICY_ID, effective_policy=dict(
            older_nldas_edition_policy='provider_supported_equivalence_for_fixed_prefix',
            outside_scope_policy='recovered_original_editions_only',
            file_recovery_requirement='SUPERSEDED_WITHIN_SCOPE_ONLY',
            scope=dict(valid_start_inclusive='1993-01-01', valid_end_inclusive='2020-09-25',
                product_fields=[dict(product='NLDAS_FORA0125_H', field='Rainf', quantity='total_precipitation'),
                    dict(product='NLDAS_NOAH0125_H', field='SoilM_0_10cm', quantity='total_soil_water_0_10cm')],
                representation='NETCDF_2_0_CONVERTED_FROM_CORRESPONDING_GRIB_002'),
            remaining_required_qualification={key: 'UNKNOWN' for key in m.GATES}),
        source_adopted=False, input_release_accepted=False, network_requests_authorized=False,
        full_history_acquisition_authorized=False, fitting_authorized=False,
        article_changed=False, original_contract_rewritten=False, model_fits_started=0)


def request(product='NLDAS_FORA0125_H', field='Rainf', start='2020-09-25', end='2020-09-25'):
    # Literal reference construction does not call the producer's support function.
    days = (datetime.fromisoformat(end)-datetime.fromisoformat(start)).days+1
    hours = range(1, 25) if field == 'Rainf' else (6, 12, 18, 24)
    initial = datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
    native = [(initial+timedelta(days=day, hours=hour)).strftime('%Y-%m-%dT%H:%M:%SZ')
              for day in range(days) for hour in hours]
    return dict(kind='nldas_daily_support_policy_request_v1', schema_version=1,
        product=product, field=field, target_start=start, target_end=end, native_endpoints_utc=native)


@pytest.mark.parametrize('product,field,count,operator,conversion', [
    ('NLDAS_FORA0125_H', 'Rainf', 24, 'sum_24_disjoint_hourly_amounts', 'kg_m_minus2_amount_identity_no_3600'),
    ('NLDAS_NOAH0125_H', 'SoilM_0_10cm', 4, 'mean_four_six_hour_right_endpoints',
     'kg_m_minus2_divide_by_100_for_0_10cm_layer'),
])
def test_last_target_keeps_its_next_midnight_without_extending_target_scope(view, product, field, count, operator, conversion):
    before = deepcopy(view)
    result = m.consume(view, request(product, field))
    assert result['target_end'] == '2020-09-25'
    assert result['last_native_endpoint_utc'] == '2020-09-26T00:00:00Z'
    assert result['support_outside_target_date_scope'] == ['2020-09-26T00:00:00Z']
    assert result['closing_support_is_additional_target_day'] is False
    assert result['native_support_count'] == count and result['target_days'] == 1
    assert result['physical_operator'] == operator and result['conversion'] == conversion
    assert result['source_acceptance'] == 'HOLD'
    assert result['remaining_required_qualification'] == {key: 'UNKNOWN' for key in m.GATES}
    assert result['actual_native_metadata_and_values_checked'] is result['regional_spatial_support_inferred'] is False
    assert result['input_release_accepted'] is result['fitting_authorized'] is False
    assert result['network_requests'] == result['model_fits_started'] == 0
    result['remaining_required_qualification'][m.GATES[0]] = 'PASS'
    assert view == before


@pytest.mark.parametrize('start,end', [
    ('1992-12-04', '1992-12-31'), ('1992-12-31', '1993-01-01'),
    ('2020-09-25', '2020-09-26'), ('2022-08-01', '2022-08-01'),
])
def test_carry_in_and_later_targets_do_not_inherit_the_amendment(view, start, end):
    with pytest.raises(ValueError, match='outside scoped amendment'):
        m.consume(view, request(start=start, end=end))


@pytest.mark.parametrize('change', ['missing_close', 'missing_middle', 'duplicate', 'extended',
    'reordered', 'shifted', 'non_utc', 'not_hour', 'date_only'])
def test_exact_native_support_is_required(view, change):
    r = request()
    values = r['native_endpoints_utc']
    if change == 'missing_close': values.pop()
    elif change == 'missing_middle': values.pop(3)
    elif change == 'duplicate': values[-1] = values[-2]
    elif change == 'extended': values[-1] = '2020-09-26T01:00:00Z'
    elif change == 'reordered': values[0], values[1] = values[1], values[0]
    elif change == 'shifted': values[0] = '2020-09-25T00:00:00Z'
    elif change == 'non_utc': values[0] = '2020-09-25T01:00:00-08:00'
    elif change == 'not_hour': values[0] = '2020-09-25T01:00:01Z'
    else: values[0] = '2020-09-25'
    with pytest.raises(ValueError):
        m.consume(view, r)


def test_equivalent_explicit_utc_encoding_and_leap_month(view):
    r = request(start='2000-02-01', end='2000-02-29')
    r['native_endpoints_utc'] = [value.replace('Z', '+00:00') for value in r['native_endpoints_utc']]
    result = m.consume(view, r)
    assert result['target_days'] == 29 and result['native_support_count'] == 29*24
    assert result['last_native_endpoint_utc'] == '2000-03-01T00:00:00Z'


@pytest.mark.parametrize('product,field', [
    ('NLDAS_NOAH0125_H', 'SMLiq_0_10cm'), ('NLDAS_NOAH0125_M', 'SoilM_0_10cm'),
    ('CFS', 'Rainf'), ('NLDAS_FORA0125_H', 'SoilM_0_10cm'),
])
def test_wrong_quantity_frequency_or_product_is_refused(view, product, field):
    r = request()
    r.update(product=product, field=field)
    with pytest.raises(ValueError, match='Unsupported NLDAS product'):
        m.consume(view, r)


@pytest.mark.parametrize('change', ['extended_policy', 'waived_gate', 'adopted', 'fits', 'request', 'full_history'])
def test_policy_cannot_waive_other_gates_or_approve_work(view, change):
    if change == 'extended_policy': view['effective_policy']['scope']['valid_end_inclusive'] = '2020-09-26'
    elif change == 'waived_gate': view['effective_policy']['remaining_required_qualification'][m.GATES[1]] = 'PASS'
    elif change == 'adopted': view['source_adopted'] = True
    elif change == 'fits': view['fitting_authorized'] = True
    elif change == 'request': view['network_requests_authorized'] = True
    else: view['full_history_acquisition_authorized'] = True
    with pytest.raises(ValueError):
        m.consume(view, request())


def test_bounded_monthly_support_and_exact_request_schema(view):
    with pytest.raises(ValueError, match='at most31'):
        m.consume(view, request(start='2000-01-01', end='2000-02-01'))
    r = request()
    r['native_values'] = []
    with pytest.raises(ValueError, match='Exact daily-support request schema'):
        m.consume(view, r)


def test_bound_adapter_replay_refuses_changed_view_owner_or_source(view, tmp_path, monkeypatch):
    # Exercise the loader separately from the real provider-specific lineage.
    # Production accepts only its pinned original adapter digest.
    stored = tmp_path/'view.json'
    source = tmp_path/'frozen_adapter.py'
    source.write_text('import json\nfrom pathlib import Path\n'
        f'def effective_policy_view(decision_path):\n    return json.loads(Path({str(stored)!r}).read_text())\n')
    owner = tmp_path/'owner.json'
    owner.write_text('{}')
    view['adapter_source'] = m.capture(source)[0]
    view['owner_decision'] = m.capture(owner)[0]
    stored.write_text(json.dumps(view))
    monkeypatch.setattr(m, 'POLICY_ADAPTER_SHA256', hashlib.sha256(source.read_bytes()).hexdigest())
    actual, ref = m.verify_policy_view(stored)
    assert actual == view and ref == m.capture(stored)[0]
    owner.write_text('{"changed":true}')
    with pytest.raises(ValueError, match='Bound evidence changed'):
        m.verify_policy_view(stored)
    owner.write_text('{}')
    source.write_text(source.read_text()+'\nchanged=True\n')
    with pytest.raises(ValueError, match='Bound evidence changed'):
        m.verify_policy_view(stored)


def test_unreviewed_adapter_is_refused_before_execution(view, tmp_path):
    source = tmp_path/'unreviewed.py'
    source.write_text('raise RuntimeError("must never execute")\n')
    view['adapter_source'] = m.capture(source)[0]
    stored = tmp_path/'view.json'
    stored.write_text(json.dumps(view))
    with pytest.raises(ValueError, match='Unreviewed NLDAS policy adapter'):
        m.verify_policy_view(stored)
