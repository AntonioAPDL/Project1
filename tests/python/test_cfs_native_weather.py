"""CFS-specific native GRIB and independent daily-arithmetic fixtures.

All messages are generated locally with ecCodes. They are synthetic records,
not recovered CFS editions, and do not provide historical availability evidence.
"""
import copy
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import pytest

codes = pytest.importorskip('eccodes')
SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/cfs_native_weather.py'
SPEC = importlib.util.spec_from_file_location('cfs_native_weather', SCRIPT)
cfs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cfs)
UTC = timezone.utc


def grib(variable='soil', *, edition=2, initial='1993-01-01T00:00:00+00:00',
         start=0, end=6, values=None, bitmap=False, changes=None):
    handle = codes.codes_grib_new_from_samples('regular_ll_sfc_grib' + str(edition))
    stamp = datetime.fromisoformat(initial)
    try:
        base = {'centre': 7, 'Ni': 3, 'Nj': 3, 'latitudeOfFirstGridPointInDegrees': 38,
                'longitudeOfFirstGridPointInDegrees': 237, 'latitudeOfLastGridPointInDegrees': 36,
                'longitudeOfLastGridPointInDegrees': 239, 'iDirectionIncrementInDegrees': 1,
                'jDirectionIncrementInDegrees': 1, 'dataDate': int(stamp.strftime('%Y%m%d')),
                'dataTime': stamp.hour * 100 + stamp.minute}
        for key, value in base.items(): codes.codes_set(handle, key, value)
        if edition == 2:
            codes.codes_set(handle, 'typeOfGeneratingProcess', 2)
            if variable in ('rate', 'amount'):
                codes.codes_set(handle, 'productDefinitionTemplateNumber', 8)
                config = {'discipline': 0, 'parameterCategory': 1,
                          'parameterNumber': 7 if variable == 'rate' else 8,
                          'stepType': 'avg' if variable == 'rate' else 'accum',
                          'startStep': start, 'endStep': end}
            else:
                config = {'discipline': 2, 'parameterCategory': 0, 'parameterNumber': 192,
                          'typeOfFirstFixedSurface': 106, 'scaleFactorOfFirstFixedSurface': 0,
                          'scaledValueOfFirstFixedSurface': 0, 'typeOfSecondFixedSurface': 106,
                          'scaleFactorOfSecondFixedSurface': 1, 'scaledValueOfSecondFixedSurface': 1,
                          'forecastTime': end}
        else:
            if variable in ('rate', 'amount'):
                config = {'table2Version': 2, 'indicatorOfParameter': 59 if variable == 'rate' else 61,
                          'indicatorOfTypeOfLevel': 1, 'timeRangeIndicator': 3 if variable == 'rate' else 4,
                          'P1': start, 'P2': end}
            else:
                config = {'table2Version': 2, 'indicatorOfParameter': 144, 'indicatorOfTypeOfLevel': 112,
                          'topLevel': 0, 'bottomLevel': 10, 'P1': end, 'P2': 0, 'timeRangeIndicator': 0}
        for key, value in config.items(): codes.codes_set(handle, key, value)
        for key, value in (changes or {}).items(): codes.codes_set(handle, key, value)
        if bitmap: codes.codes_set(handle, 'bitmapPresent', 1)
        codes.codes_set_values(handle, values if values is not None else [0.2] * 9)
        return codes.codes_get_message(handle)
    finally:
        codes.codes_release(handle)


def verified(observation, variable, representation):
    result = cfs.propose_contract(observation, variable, representation)
    result.update(mapping_status='verified', quantity=cfs.SOIL_QUANTITY if variable == 'soil' else cfs.PRECIP_QUANTITY,
                  phase=cfs.PHASE, physical_units='m3 m-3' if variable == 'soil' else
                  ('mm s-1' if representation.endswith('_rate') else 'mm'),
                  provider_evidence=[{'source_url': 'https://www.nco.ncep.noaa.gov/fixture-only', 'sha256': 'a' * 64}])
    if variable == 'soil': result.update(depth_top_m=0, depth_bottom_m=0.1)
    return result


def decoded(raw, variable='soil', representation='instantaneous', target='1993-01-01'):
    observed = cfs.observe_message(raw)
    contract = verified(observed, variable, representation)
    expected = {k: observed['time'][k] for k in ('reference_utc', 'start_utc', 'end_utc')}
    return cfs.decode_point(raw, contract, expected_time=expected, target_date=target)


def ppt_row(start, end, value, *, day='1993-01-01', representation='interval_rate',
            reference=None, contract='a' * 64, grid='grid-rain'):
    date = datetime.fromisoformat(day).replace(tzinfo=UTC)
    a, b = date + timedelta(hours=start), date + timedelta(hours=end)
    reference = date + timedelta(hours=start if reference is None else reference)
    return {'target_date': day, 'variable': 'precipitation', 'quantity': cfs.PRECIP_QUANTITY,
            'mapping_status': 'verified', 'representation': representation, 'value': value,
            'units': 'mm s-1' if representation.endswith('_rate') else 'mm',
            'start_utc': a.isoformat(), 'end_utc': b.isoformat(), 'reference_utc': reference.isoformat(),
            'valid_utc': b.isoformat(), 'operator': 'mean_rate' if representation.endswith('_rate') else 'amount',
            'time_role': 'forecast', 'contract_sha256': contract, 'grid_identity': grid,
            'cell': {'latitude': 37.25, 'longitude': 238.25, 'index': 5}}


def soil_rows(day='1993-01-01', *, role='forecast'):
    date = datetime.fromisoformat(day).replace(tzinfo=UTC)
    result = []
    for hour, value in zip((6, 12, 18, 24), (0.1, 0.2, 0.3, 0.4)):
        instant = date + timedelta(hours=hour)
        result.append({'target_date': day, 'variable': 'soil', 'quantity': cfs.SOIL_QUANTITY,
                       'mapping_status': 'verified', 'representation': 'instantaneous', 'value': value,
                       'units': 'm3 m-3', 'start_utc': instant.isoformat(), 'end_utc': instant.isoformat(),
                       'valid_utc': instant.isoformat(), 'reference_utc': (instant - timedelta(hours=6)).isoformat(),
                       'operator': 'instantaneous', 'time_role': role, 'grid_identity': 'grid-soil',
                       'cell': {'latitude': 37.0, 'longitude': 238.0, 'index': 4}})
    return result


def test_observation_is_unreviewed_and_does_not_adopt_or_identify_historical_edition():
    result = cfs.observe_message(grib())
    assert result['native_time_status'] == 'structurally_verified'
    assert result['mapping_status'] == 'unreviewed'
    assert result['historical_edition_identity_proven'] is False
    assert result['source_recipe_adopted'] is False
    assert result['point']['latitude'] == 37
    assert result['point']['longitude'] == 238
    assert result['point']['index'] == 4


@pytest.mark.parametrize('edition', [1, 2])
@pytest.mark.parametrize('variable,representation', [('rate', 'interval_rate'), ('amount', 'interval_amount')])
def test_real_generated_grib1_and_grib2_rate_amount_temporal_decoding(edition, variable, representation):
    raw = grib(variable, edition=edition, start=0, end=6, values=[1.0] * 9)
    result = decoded(raw, 'precipitation', representation)
    assert result['duration_seconds'] == 21600
    assert result['value'] == 1
    assert result['time_role'] == 'forecast'
    assert result['headers']['centre'] == 7
    assert result['headers']['edition'] == edition


def test_grib2_native_soil_scales_and_packing_already_decoded():
    values = [0.1, 0.2, 0.3, 0.4, 0.25, 0.6, 0.7, 0.8, 0.9]
    result = decoded(grib(values=values))
    assert result['value'] == pytest.approx(0.25, abs=1e-7)
    assert result['headers']['typeOfFirstFixedSurface'] == 106
    assert result['headers']['scaleFactorOfSecondFixedSurface'] == 1
    assert result['headers']['scaledValueOfSecondFixedSurface'] == 1
    assert cfs._depth(result['headers']) == (0, 0.1)


def test_grib1_soil_layer_octets_are_centimetres_not_metres():
    result = cfs.observe_message(grib(edition=1))
    assert cfs._depth(result['headers']) == (0, 0.1)
    # This synthetic local parameter is unknown to the installed definitions;
    # observation does not invent its phase or units from the depth.
    assert result['mapping_status'] == 'unreviewed'


def test_unapproved_contract_cannot_decode_a_physical_field():
    raw = grib(); obs = cfs.observe_message(raw)
    contract = cfs.propose_contract(obs, 'soil', 'instantaneous')
    assert contract['quantity'] is None and contract['provider_evidence'] == []
    with pytest.raises(ValueError, match='not been verified'):
        cfs.decode_point(raw, contract, expected_time={k: obs['time'][k] for k in
                         ('reference_utc', 'start_utc', 'end_utc')}, target_date='1993-01-01')


def test_incomplete_or_forged_crosswalk_evidence_is_rejected():
    obs = cfs.observe_message(grib()); contract = verified(obs, 'soil', 'instantaneous')
    for proof in ([{'source_url': 'https://www.noaa.gov/fixture', 'sha256': 'not-a-hash'}],
                  [{'source_url': 'http://www.noaa.gov/fixture', 'sha256': 'a' * 64}]):
        wrong = copy.deepcopy(contract); wrong['provider_evidence'] = proof
        with pytest.raises(ValueError, match='evidence identities'): cfs.validate_contract(obs, wrong)
    del contract['expected_headers']['parameterNumber']
    with pytest.raises(ValueError, match='incomplete'): cfs.validate_contract(obs, contract)


def test_liquid_native_parameter_fails_the_total_water_crosswalk_even_with_equal_values():
    original = cfs.observe_message(grib()); contract = verified(original, 'soil', 'instantaneous')
    liquid = cfs.observe_message(grib(changes={'parameterCategory': 3, 'parameterNumber': 192}))
    assert liquid['point']['value'] == original['point']['value']
    with pytest.raises(ValueError, match='crosswalk'): cfs.validate_contract(liquid, contract)


def test_shifted_native_grid_origin_cannot_reuse_the_original_crosswalk():
    original = cfs.observe_message(grib()); contract = verified(original, 'soil', 'instantaneous')
    shifted = cfs.observe_message(grib(changes={'longitudeOfFirstGridPointInDegrees': 237.5,
                                              'longitudeOfLastGridPointInDegrees': 239.5}))
    assert shifted['headers']['gridType'] == original['headers']['gridType']
    assert shifted['headers']['md5GridSection'] != original['headers']['md5GridSection']
    with pytest.raises(ValueError, match='crosswalk'): cfs.validate_contract(shifted, contract)


def test_wrong_native_unit_cannot_be_forged_into_soil_moisture():
    observed = cfs.observe_message(grib(changes={'discipline': 0, 'parameterCategory': 0, 'parameterNumber': 0}))
    assert observed['headers']['units'] == 'K'
    contract = verified(observed, 'soil', 'instantaneous')
    with pytest.raises(ValueError, match='soil quantity, operator or units'): cfs.validate_contract(observed, contract)


@pytest.mark.parametrize('fault', ['evidence', 'parameter', 'table', 'centre', 'process', 'grid', 'cell',
                                  'phase', 'quantity', 'units', 'depth', 'role', 'adoption'])
def test_wrong_crosswalk_never_passes_because_the_values_match(fault):
    obs = cfs.observe_message(grib()); contract = verified(obs, 'soil', 'instantaneous')
    if fault == 'evidence': contract['provider_evidence'] = []
    elif fault == 'parameter': contract['expected_headers']['parameterNumber'] = 9
    elif fault == 'table': contract['expected_headers']['localTablesVersion'] += 1
    elif fault == 'centre': contract['expected_headers']['centre'] = 98
    elif fault == 'process': contract['expected_headers']['generatingProcessIdentifier'] += 1
    elif fault == 'grid': contract['expected_headers']['md5GridSection'] = 'changed'
    elif fault == 'cell': contract['expected_cell']['index'] = 3
    elif fault == 'phase': contract['phase'] = 'liquid_only'
    elif fault == 'quantity': contract['quantity'] = 'liquid_soil_moisture'
    elif fault == 'units': contract['native_units'] = 'kg m-2'
    elif fault == 'depth': contract['depth_bottom_m'] = 1
    elif fault == 'role': contract['time_role'] = 'analysis'
    else: contract['source_recipe_adopted'] = True
    with pytest.raises(ValueError): cfs.validate_contract(obs, contract)


@pytest.mark.parametrize('changes', [
    {'scaledValueOfSecondFixedSurface': 10},
    {'scaledValueOfFirstFixedSurface': 1, 'scaledValueOfSecondFixedSurface': 0},
    {'typeOfFirstFixedSurface': 1}])
def test_wrong_native_depth_cannot_be_approved_by_its_contract_label(changes):
    raw = grib(changes=changes); obs = cfs.observe_message(raw)
    contract = verified(obs, 'soil', 'instantaneous')
    with pytest.raises(ValueError): cfs.validate_contract(obs, contract)


def test_bitmap_preserved_without_searching_for_an_unmasked_neighbour():
    values = [0.2] * 9; values[4] = 9999
    raw = grib(values=values, bitmap=True)
    obs = cfs.observe_message(raw)
    assert obs['point']['index'] == 4 and obs['point']['masked'] is True
    assert obs['point']['value'] is None
    with pytest.raises(ValueError, match='masked'):
        decoded(raw)


def test_missing_value_number_is_not_a_sentinel_without_a_bitmap():
    obs = cfs.observe_message(grib('amount', values=[9999.0] * 9))
    assert obs['point']['masked'] is False and obs['point']['value'] == 9999


@pytest.mark.parametrize('value', [-0.01, 1.01])
def test_invalid_selected_soil_is_not_clipped(value):
    with pytest.raises(ValueError, match='physical bounds'):
        decoded(grib(values=[value] * 9))


def test_old_instantaneous_precipitation_metadata_is_not_guessed_into_a_rate():
    raw = grib('rate', edition=1, changes={'timeRangeIndicator': 0, 'P1': 6, 'P2': 0})
    obs = cfs.observe_message(raw)
    contract = verified(obs, 'precipitation', 'interval_rate')
    assert obs['time']['operator'] == 'instantaneous'
    with pytest.raises(ValueError, match='not repaired'):
        cfs.validate_contract(obs, contract)


def test_expected_task_time_and_declared_days_are_checked():
    raw = grib(); obs = cfs.observe_message(raw); contract = verified(obs, 'soil', 'instantaneous')
    expected = {k: obs['time'][k] for k in ('reference_utc', 'start_utc', 'end_utc')}
    expected['end_utc'] = '1993-01-01T12:00:00+00:00'
    with pytest.raises(ValueError, match='scientific request'):
        cfs.decode_point(raw, contract, expected_time=expected, target_date='1993-01-01')
    with pytest.raises(ValueError, match='declared sample'):
        cfs.decode_point(raw, contract, expected_time=expected, target_date='2021-01-23')


def test_native_raw_interval_disagrees_with_decoded_steps_or_encoded_end():
    h = cfs.observe_message(grib('rate'))['headers']
    for key, value in [('lengthOfTimeRange', 5), ('endStep', 12), ('typeOfStatisticalProcessing', 1),
                       ('numberOfTimeRanges', 2), ('numberOfMissingInStatisticalProcess', 1)]:
        changed = dict(h); changed[key] = value
        with pytest.raises(ValueError): cfs.native_time(changed)


def test_nonhour_native_time_unit_conversion_is_explicit():
    h = cfs.observe_message(grib('rate'))['headers']
    h.update(indicatorOfUnitOfTimeRange=10, forecastTime=1, startStep=3, endStep=9,
             indicatorOfUnitForTimeRange=11, lengthOfTimeRange=1,
             hourOfEndOfOverallTimeInterval=9, validityTime=900)
    result = cfs.native_time(h)
    assert result['start_utc'] == '1993-01-01T03:00:00+00:00'
    assert result['end_utc'] == '1993-01-01T09:00:00+00:00'
    h['indicatorOfUnitOfTimeRange'] = 99
    with pytest.raises(ValueError, match='time unit'): cfs.native_time(h)


def test_unsupported_time_semantics_stay_explicitly_unresolved_in_observation():
    raw = grib('rate', edition=1, changes={'timeRangeIndicator': 2})
    result = cfs.observe_message(raw)
    assert result['native_time_status'] == 'unresolved'
    assert result['time'] is None and result['native_time_reason']


def test_exact_single_message_validation_rejects_truncation_or_file_concatenation():
    raw = grib()
    for data in (raw[:-1], raw + raw, b'not grib', raw[:-4] + b'0000'):
        with pytest.raises(ValueError): cfs.validate_message(data)


def test_point_geometry_handles_wrapped_longitude_and_does_not_use_gefs_grid():
    first = cfs.observe_message(grib(), point=(37.0443931, -122.072464))
    second = cfs.observe_message(grib(), point=(37.0443931, 237.927536))
    assert first['point']['index'] == second['point']['index']
    assert first['point']['distance_km'] == pytest.approx(second['point']['distance_km'])
    assert first['headers']['numberOfPoints'] == 9


def test_generated_eight_field_daily_recipe_and_offline_repeat():
    for day in cfs.DAYS:
        rain, soil = [], []
        for hour in (0, 6, 12, 18):
            initial = day + f'T{hour:02}:00:00+00:00'
            rain.append(decoded(grib('rate', initial=initial, values=[1 / 21600] * 9),
                                'precipitation', 'interval_rate', day))
            soil.append(decoded(grib(initial=initial, values=[0.25] * 9), target=day))
        result = cfs.aggregate_day(day, rain, soil)
        assert result['precip_mm'] == pytest.approx(4, rel=1e-6)
        assert result['soil_m3_m3'] == 0.25
        assert result == cfs.aggregate_day(day, copy.deepcopy(rain), copy.deepcopy(soil))
        assert result['source_recipe_adopted'] is False
        assert result['historical_edition_identity_proven'] is False


def test_four_six_hour_means_and_soil_endpoints_with_distinct_native_grids():
    rain = [ppt_row(h, h + 6, 1 / 21600) for h in (0, 6, 12, 18)]
    result = cfs.aggregate_day('1993-01-01', rain, soil_rows())
    assert result['precip_mm'] == 4
    assert result['soil_m3_m3'] == 0.25
    assert result['native_supports']['precipitation']['latitude'] != result['native_supports']['soil']['latitude']


def test_hourly_and_unequal_disjoint_rate_intervals():
    hourly = [ppt_row(h, h + 1, 1 / 3600) for h in range(24)]
    assert cfs.integrate_precipitation(hourly, '1993-01-01')['precip_mm'] == 24
    unequal = [ppt_row(0, 1, 1 / 3600), ppt_row(1, 4, 2 / 3600), ppt_row(4, 24, 0)]
    assert cfs.integrate_precipitation(unequal, '1993-01-01')['precip_mm'] == 7


def test_cumulative_mean_is_integrated_before_differencing_two_mm_fixture():
    rows = [ppt_row(0, 1, 1 / 3600, representation='cumulative_rate', reference=0),
            ppt_row(0, 2, 3 / 7200, representation='cumulative_rate', reference=0),
            ppt_row(0, 24, 3 / 86400, representation='cumulative_rate', reference=0)]
    increments = cfs.precipitation_intervals(rows)
    assert increments[0]['amount_mm'] == 1
    assert increments[1]['amount_mm'] == 2
    assert increments[1]['source_rows'] == rows[:2]
    assert increments[2]['amount_mm'] == 0
    assert cfs.integrate_precipitation(rows, '1993-01-01')['precip_mm'] == 3


def test_cumulative_amounts_each_initialization_reset_is_not_cross_differenced():
    rows = [ppt_row(h, h + 6, 2, representation='cumulative_amount', reference=h) for h in (0, 6, 12, 18)]
    assert cfs.integrate_precipitation(rows, '1993-01-01')['precip_mm'] == 8
    wrong = [ppt_row(0, 6, 2, representation='cumulative_amount', reference=0),
             ppt_row(0, 12, 1, representation='cumulative_amount', reference=0)]
    with pytest.raises(ValueError, match='decreases or resets'): cfs.precipitation_intervals(wrong)


def test_four_last_hour_means_leave_twenty_hours_uncovered():
    rows = [ppt_row(h + 5, h + 6, 1 / 3600, reference=h) for h in (0, 6, 12, 18)]
    with pytest.raises(ValueError, match='gap'): cfs.integrate_precipitation(rows, '1993-01-01')


def test_overlap_and_gap_cannot_cancel_in_total_duration():
    rows = [ppt_row(0, 6, 1), ppt_row(5, 11, 1), ppt_row(12, 18, 1), ppt_row(18, 24, 1)]
    assert sum((_stamp(r['end_utc']) - _stamp(r['start_utc'])).total_seconds() for r in rows) == 86400
    with pytest.raises(ValueError, match='gap, overlap'): cfs.integrate_precipitation(rows, '1993-01-01')


def _stamp(value):
    return datetime.fromisoformat(value)


def test_midnight_amount_and_registered_leap_day_extension():
    day = '2020-02-29'
    rows = [ppt_row(0, 23, 0, day=day, representation='interval_amount'),
            ppt_row(23, 24, 2, day=day, representation='interval_amount')]
    with pytest.raises(ValueError, match='declared sample'): cfs.integrate_precipitation(rows, day)
    result = cfs.integrate_precipitation(rows, day, allowed_days=(day,))
    assert result['precip_mm'] == 2 and result['interval_end_utc'].startswith('2020-03-01')


@pytest.mark.parametrize('fault', ['missing', 'duplicate', 'wrong_target', 'wrong_quantity', 'instantaneous', 'wrong_operator',
                                  'wrong_units', 'negative', 'nonfinite', 'zero_duration'])
def test_invalid_daily_precipitation_is_rejected(fault):
    rain = [ppt_row(h, h + 6, 1) for h in (0, 6, 12, 18)]
    if fault == 'missing': rain.pop()
    elif fault == 'duplicate': rain[-1] = rain[-2]
    elif fault == 'wrong_target': rain[0]['target_date'] = '2020-09-30'
    elif fault == 'wrong_quantity': rain[0]['quantity'] = 'convective_precipitation'
    elif fault == 'instantaneous': rain[0]['representation'] = 'instantaneous'
    elif fault == 'wrong_operator': rain[0]['operator'] = 'instantaneous'
    elif fault == 'wrong_units': rain[0]['units'] = 'mm day-1'
    elif fault == 'negative': rain[0]['value'] = -1
    elif fault == 'nonfinite': rain[0]['value'] = math.nan
    else: rain[0]['end_utc'] = rain[0]['start_utc']
    with pytest.raises(ValueError): cfs.integrate_precipitation(rain, '1993-01-01')


@pytest.mark.parametrize('fault', ['missing', 'duplicate', 'shifted', 'phase_quantity', 'wrong_units',
                                  'negative', 'over_one', 'average', 'grid_switch', 'mixed_role'])
def test_invalid_soil_identity_support_and_roles_are_rejected(fault):
    rain = [ppt_row(h, h + 6, 0) for h in (0, 6, 12, 18)]; soil = soil_rows()
    if fault == 'missing': soil.pop()
    elif fault == 'duplicate': soil[-1] = soil[-2]
    elif fault == 'shifted': soil[-1]['valid_utc'] = soil[-1]['start_utc'] = soil[-1]['end_utc'] = '1993-01-02T01:00:00+00:00'
    elif fault == 'phase_quantity': soil[0]['quantity'] = 'liquid_only_soil'
    elif fault == 'wrong_units': soil[0]['units'] = 'kg m-2'
    elif fault == 'negative': soil[0]['value'] = -0.01
    elif fault == 'over_one': soil[0]['value'] = 1.01
    elif fault == 'average': soil[0]['operator'] = 'mean_rate'
    elif fault == 'grid_switch': soil[0]['grid_identity'] = 'new-grid'
    else: soil[0]['time_role'] = 'analysis'
    with pytest.raises(ValueError): cfs.aggregate_day('1993-01-01', rain, soil)
