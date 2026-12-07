"""Date-aware prior-cycle contracts; all test inputs are synthetic, offline."""
import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('gefs_prior_cycle', ROOT / 'scripts/origin_bundle_gefs_prior_cycle.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


@pytest.fixture(scope='module')
def native():
    rows = []
    for member in range(31):
        for lead in range(54, 721, 6):
            for variable in ('APCP', 'SOILW'):
                rows.append({
                    'study_origin': '2021-01-23', 'weather_issue_date': '2021-01-22',
                    'cycle_hour_utc': 0, 'member': member, 'lead_hours': lead,
                    'short_name': variable,
                    'value': lead / 10 + member if variable == 'APCP' else lead / 1000 + member / 10000,
                    'units': 'mm' if variable == 'APCP' else 'Proportion',
                    'start_step_hours': lead - 6 if variable == 'APCP' else lead,
                    'end_step_hours': lead, 'step_type': 'accum' if variable == 'APCP' else 'instant',
                    'grib_data_date': 20210122, 'grib_data_time': 0,
                    'grib_perturbation_number': member,
                    'selected_cell_lat': 37., 'selected_cell_lon_0_360': 238.,
                    'message_sha256': 'a'*64, 'message_bytes': 1234, 'index_sha256': 'b'*64,
                    'object_url': mod.legacy.object_url('2021-01-22', member, lead),
                    'index_line': f'1:0:d=2021012200:{variable}:' + ('surface:' if variable == 'APCP' else '0-0.1 m below ground:'),
                    'last_modified': 'Sat, 23 Jan 2021 03:00:00 GMT',
                    'grib_type_of_level': 'surface' if variable == 'APCP' else 'depthBelowLandLayer',
                    'grib_first_fixed_surface_code': 1 if variable == 'APCP' else 106,
                    'grib_second_fixed_surface_code': 255 if variable == 'APCP' else 106,
                    'grib_top_depth_m': '' if variable == 'APCP' else 0.,
                    'grib_bottom_depth_m': '' if variable == 'APCP' else .1,
                    'decoded_surface_evidence': 'native_grib_fixed_surface_codes',
                    'interval_evidence': 'decoded_grib_message', 'time_contract': mod.CONTRACT})
    return rows


def test_plan_distinguishes_study_day_weather_issue_targets_and_required_inventory():
    plan = mod.plan(['2021-01-23'])
    row = plan['origins'][0]
    assert row['study_origin'] == '2021-01-23' and row['weather_issue_date'] == '2021-01-22'
    assert row['first_target'] == '2021-01-24' and row['last_target'] == '2021-02-20'
    assert row['first_required_lead_hours'] == 54 and row['last_required_lead_hours'] == 720
    assert row['native_tasks'] == 3472 and row['native_field_rows'] == 6944
    assert row['required_objects_and_indexes'] == 6944
    assert not plan['full_grid_retrieval_authorized'] and not plan['model_fitting_authorized']
    assert mod.CONTRACT != mod.legacy.CONTRACT


def test_native_qualification_and_independent_first_last_day_arithmetic(native):
    check = mod.validate_native(native, '2021-01-23')
    assert check['native_rows'] == 6944 and check['complete_all31_coverage']
    assert not check['first_publication_proven']
    daily = mod.aggregate_daily(native, '2021-01-23')
    assert len(daily) == 868
    first = daily[0]
    assert first['target_date'] == '2021-01-24'
    assert first['interval_start_utc'] == '2021-01-24T00:00:00Z'
    assert first['interval_end_utc'] == '2021-01-25T00:00:00Z'
    assert first['precip_mm'] == pytest.approx(25.2)
    assert first['soil_m3_m3'] == pytest.approx(.063)
    assert first['first_native_endpoint_hours'] == 54 and first['last_native_endpoint_hours'] == 72
    last = daily[-1]
    assert last['target_date'] == '2021-02-20' and last['last_native_endpoint_hours'] == 720
    assert last['precip_mm'] == pytest.approx(284.4 + 120)
    assert last['soil_m3_m3'] == pytest.approx(.714)
    means = mod.member_means(daily, '2021-01-23')
    assert len(means) == 28
    assert means[0]['ppt_mm'] == pytest.approx(85.2)
    assert means[0]['soil_m3_m3'] == pytest.approx(.0645)
    assert means[-1]['ppt_mm'] == pytest.approx(344.4)


@pytest.mark.parametrize('field,value', [
    ('study_origin', '2021-01-22'), ('weather_issue_date', '2021-01-23'),
    ('cycle_hour_utc', 12), ('member', .1), ('member', True), ('lead_hours', 48),
    ('grib_data_date', 20210123), ('grib_data_time', 1200), ('grib_perturbation_number', 3),
    ('selected_cell_lat', 37.5), ('selected_cell_lon_0_360', 237.5),
    ('value', -1.), ('value', float('nan')), ('units', 'm'),
    ('start_step_hours', 48.1), ('end_step_hours', 60), ('step_type', 'avg'),
    ('index_line', '1:0:SOILW:0.1-0.4 m below ground:'),
    ('last_modified', 'Sun, 24 Jan 2021 00:00:00 GMT'), ('last_modified', None),
    ('object_url', 'https://example.invalid/later_analysis'),
    ('message_sha256', 'bad'), ('message_bytes', 0), ('index_sha256', 'bad'),
    ('interval_evidence', 'copied_unknown_values'), ('time_contract', mod.legacy.CONTRACT),
    ('origin', '2021-01-22'),
    ('grib_type_of_level', 'depthBelowLandLayer'), ('grib_first_fixed_surface_code', 106),
    ('grib_second_fixed_surface_code', 106), ('decoded_surface_evidence', 'index_only'),
])
def test_native_rejects_wrong_physics_provenance_calendar_or_availability(native, field, value):
    changed = [dict(native[0], **{field: value}), *native[1:]]
    with pytest.raises(ValueError):
        mod.validate_native(changed, '2021-01-23')


def test_rejects_missing_duplicate_extra_or_mixed_native_records(native):
    for rows in (native[:-1], [*native, native[0]],
                 [*native, dict(native[0], member=31)],
                 [dict(native[0], weather_issue_date='2021-01-21'), *native[1:]]):
        with pytest.raises(ValueError):
            mod.aggregate_daily(rows, '2021-01-23')
    sparse = [native[0], native[1]]
    assert not mod.validate_native(sparse, '2021-01-23', complete=False)['complete_all31_coverage']
    with pytest.raises(ValueError, match='Incomplete'):
        mod.aggregate_daily(sparse, '2021-01-23')


@pytest.mark.parametrize('field,value', [
    ('target_date', '2021-01-23'), ('forecast_day', 2), ('member', 31),
    ('weather_issue_date', '2021-01-23'), ('weather_cycle_hour_utc', 12),
    ('interval_start_utc', '2021-01-24T12:00:00Z'), ('interval_end_utc', '2021-01-26T00:00:00Z'),
    ('first_native_endpoint_hours', 30), ('last_native_endpoint_hours', 48),
    ('native_soil_samples', 8), ('native_precip_intervals', 3),
    ('soil_daily_statistic', 'daily_interpolation'), ('time_contract', mod.legacy.CONTRACT),
    ('precip_mm', float('inf')), ('soil_m3_m3', 1.01),
])
def test_member_means_require_correct_days_all31_and_explicit_new_contract(native, field, value):
    daily = mod.aggregate_daily(native, '2021-01-23')
    daily[0][field] = value
    with pytest.raises(ValueError):
        mod.member_means(daily, '2021-01-23')


def test_member_means_reject_omitted_and_duplicated_members(native):
    daily = mod.aggregate_daily(native, '2021-01-23')
    with pytest.raises(ValueError, match='Incomplete'):
        mod.member_means(daily[:-1], '2021-01-23')
    with pytest.raises(ValueError, match='contract'):
        mod.member_means([*daily, daily[0]], '2021-01-23')


def test_budget_reserves_concurrent_allowance_and_charges_reads(tmp_path):
    budget = mod.AuditedBudget(100, tmp_path/'requests.jsonl')
    budget.reserve(80)
    with pytest.raises(RuntimeError, match='unreserved'):
        budget.reserve(1)
    budget.record(40)
    budget.release()
    assert budget.bytes == 40 and budget.reservations == {}
    with pytest.raises(RuntimeError, match='unreserved'):
        budget.reserve(61)
    budget.reserve(60)
    budget.record(60)
    budget.release()
    with pytest.raises(RuntimeError, match='exhausted'):
        budget.assert_available()
    assert sum(json.loads(line)['read_bytes'] for line in budget.ledger.read_text().splitlines()) == 100


def test_sparse_probe_authorization_cannot_expand_to_whole_grid(tmp_path):
    with pytest.raises(ValueError, match='restricted'):
        mod.probe(['2022-01-18'], tmp_path/'unused')
    with pytest.raises(ValueError):
        mod.probe(list(mod.QUALIFICATION_ORIGINS), tmp_path/'unused', maximum_bytes=50_000_001)
    with pytest.raises(ValueError):
        mod.probe(list(mod.QUALIFICATION_ORIGINS), tmp_path/'unused', workers=3)
    assert not (tmp_path/'unused').exists()


def test_fetch_reuses_exact_byte_range_helper_and_charges_failed_attempt(monkeypatch, tmp_path):
    budget = mod.AuditedBudget(1_000_000, tmp_path/'requests.jsonl')
    session = type('Session', (), {'hooks': {}})()
    monkeypatch.setattr(mod.legacy, 'session', lambda: session)
    calls = []
    def fake_fetch(url, received_budget, start, end, retries):
        calls.append((url, start, end, retries))
        received_budget.record(10)
        if len(calls) == 1:
            raise ValueError('bounded failed response')
        return b'a'*10, {'etag': 'fixture', 'last_modified': 'fixture'}
    monkeypatch.setattr(mod.legacy, 'fetch', fake_fetch)
    monkeypatch.setattr(mod.time, 'sleep', lambda seconds: None)
    raw, _ = mod.audited_fetch('https://noaa-gefs-pds.s3.amazonaws.com/fixture', budget, 20, 29)
    assert raw == b'a'*10 and budget.observed_bytes == 20 and budget.reservations == {}
    assert budget.uncertain_bytes == 65536 and budget.bytes == 65556
    assert calls == [('https://noaa-gefs-pds.s3.amazonaws.com/fixture', 20, 29, 1)] * 2
    events = [json.loads(line)['event'] for line in budget.ledger.read_text().splitlines()]
    assert events.count('request_error') == 1 and events.count('request_complete') == 1
    assert events.count('uncertain_body_bound_charge') == 1


def test_failed_listing_read_consumes_unknown_reserved_allowance(monkeypatch, tmp_path):
    budget = mod.AuditedBudget(3 * 1024**2, tmp_path/'requests.jsonl')
    class FailedResponse:
        status = 200
        headers = {}
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, limit):
            raise OSError('partial transport read without returned byte count')
    monkeypatch.setattr(mod.metadata, 'open_metadata', lambda *args, **kwargs: FailedResponse())
    with pytest.raises(OSError, match='partial transport'):
        mod.capture_listing('https://noaa-gefs-pds.s3.amazonaws.com/?list-type=2',
                            budget, tmp_path/'sample.xml')
    assert budget.observed_bytes == 0
    assert budget.bytes == budget.uncertain_bytes == 2 * 1024**2
    assert budget.reservations == {}
    assert not (tmp_path/'sample.xml').exists()
    with pytest.raises(RuntimeError, match='unreserved'):
        budget.reserve(2 * 1024**2)


def test_old_extractor_contract_and_calendar_remain_unchanged():
    assert mod.legacy.CONTRACT == 'gefs_point_daily_v2_calendar_start_utc_common_6h'
    assert mod.legacy.native_leads()[-1] == 696
    assert mod.legacy.object_url('2021-01-22', 0, 720).endswith('gec00.t00z.pgrb2a.0p50.f720')


@pytest.mark.parametrize('top,bottom,accepted', [(0., .1, True), (.1, .4, False), (0., 1., False)])
def test_native_soil_fixed_surface_codes_define_actual_layer(top, bottom, accepted):
    import eccodes as codes
    handle = codes.codes_grib_new_from_samples('GRIB2')
    try:
        for key, value in {'typeOfFirstFixedSurface': 106, 'typeOfSecondFixedSurface': 106,
                           'scaleFactorOfFirstFixedSurface': 1, 'scaledValueOfFirstFixedSurface': round(top*10),
                           'scaleFactorOfSecondFixedSurface': 1, 'scaledValueOfSecondFixedSurface': round(bottom*10)}.items():
            codes.codes_set(handle, key, value)
        raw = codes.codes_get_message(handle)
    finally:
        codes.codes_release(handle)
    if accepted:
        result = mod.decode_surface_evidence(raw, 'SOILW')
        assert result['grib_top_depth_m'] == 0 and result['grib_bottom_depth_m'] == .1
        with pytest.raises(ValueError, match='surface quantity'):
            mod.decode_surface_evidence(raw, 'APCP')
    else:
        with pytest.raises(ValueError, match='layer differs'):
            mod.decode_surface_evidence(raw, 'SOILW')


def test_native_apcp_surface_is_decoded_independently_of_index():
    import eccodes as codes
    handle = codes.codes_grib_new_from_samples('GRIB2')
    try:
        codes.codes_set(handle, 'typeOfFirstFixedSurface', 1)
        codes.codes_set(handle, 'typeOfSecondFixedSurface', 255)
        raw = codes.codes_get_message(handle)
    finally:
        codes.codes_release(handle)
    result = mod.decode_surface_evidence(raw, 'APCP')
    assert result['grib_type_of_level'] == 'surface'
    with pytest.raises(ValueError, match='land-depth'):
        mod.decode_surface_evidence(raw, 'SOILW')
