"""Physical evidence, not finite-value or overlapping-footprint shortcuts."""
import copy
import math
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import cfs_regional_soil_assessment as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Offline assessment attempted network'))


def native_static(dataset='d093001', variable='land', *, value=None, surface=1, date=None,
                  parameter=None, masked=False):
    import eccodes as codes
    grid = m.fixed.grid_for(dataset)
    targets = [(row, col) for _, ds, row, col in m.CANDIDATES if ds == dataset]
    rows = sorted({row for row, _ in targets})
    cols = sorted({col for _, col in targets})
    nodes = [m.fixed._node(dataset, row, col) for row in rows for col in cols]
    h = codes.codes_grib_new_from_samples('regular_gg_sfc_grib2')
    try:
        fields = {'centre': 7, 'N': grid['N'], 'Ni': len(cols), 'Nj': len(rows),
            'latitudeOfFirstGridPointInDegrees': nodes[0]['latitude'],
            'latitudeOfLastGridPointInDegrees': nodes[-1]['latitude'],
            'longitudeOfFirstGridPointInDegrees': nodes[0]['longitude'] % 360,
            'longitudeOfLastGridPointInDegrees': nodes[-1]['longitude'] % 360,
            'iDirectionIncrementInDegrees': 360 / grid['nx'], 'jScansPositively': 0,
            'dataDate': date or (19930101 if dataset == 'd093001' else 20200930),
            'dataTime': 0, 'typeOfGeneratingProcess': 2, 'forecastTime': 6,
            'typeOfFirstFixedSurface': surface, 'typeOfSecondFixedSurface': 255}
        discipline, category, number = parameter or m.STATIC_FIELDS[variable]
        fields.update(discipline=discipline, parameterCategory=category, parameterNumber=number)
        for key, item in fields.items():
            codes.codes_set(h, key, item)
        if masked:
            codes.codes_set(h, 'bitmapPresent', 1)
            codes.codes_set(h, 'missingValue', 9999)
        value = (1 if variable == 'land' else 300.25) if value is None else value
        codes.codes_set_values(h, [9999 if masked else value] * len(nodes))
        return codes.codes_get_message(h)
    finally:
        codes.codes_release(h)


@pytest.mark.parametrize('dataset', m.SOURCE_COHORT)
@pytest.mark.parametrize('variable', m.STATIC_FIELDS)
def test_actual_grib_static_decoding_keeps_cohort_nodes_and_quantity(dataset, variable):
    result = m.inspect_static(native_static(dataset, variable), dataset, variable)
    for _, ds, row, column in m.CANDIDATES:
        if ds == dataset:
            value = result['nodes'][row, column]['value']
            assert value == (1 if variable == 'land' else 300.25)
    assert result['time']['operator'] == 'instantaneous'
    assert result['time']['end_utc'][:10] == m.EXPECTED_DATES[dataset]


def test_soil_parameter_cannot_supply_independent_land_mask():
    raw = native_static(parameter=(2, 0, 192))
    with pytest.raises(ValueError, match='parameter'):
        m.inspect_static(raw, 'd093001', 'land')


def test_pressure_level_geopotential_is_not_surface_orography():
    raw = native_static(variable='surface_height', surface=100)
    with pytest.raises(ValueError, match='surface'):
        m.inspect_static(raw, 'd093001', 'surface_height')


def test_land_fraction_is_not_silently_thresholded_to_land():
    raw = native_static(value=.5)
    with pytest.raises(ValueError, match='binary'):
        m.inspect_static(raw, 'd093001', 'land')


def test_other_cohort_date_cannot_fill_missing_static_evidence():
    with pytest.raises(ValueError, match='reference day'):
        m.inspect_static(native_static(date=20050101), 'd093001', 'land')


def test_wrong_resolution_cannot_be_used_as_native_mask():
    with pytest.raises(ValueError, match='grid/cohort'):
        m.inspect_static(native_static('d094001'), 'd093001', 'land')


def test_native_missing_land_remains_unknown_not_sea_or_inferred_land():
    result = m.inspect_static(native_static(masked=True), 'd093001', 'land')
    assert all(item['value'] is None and item['bitmap'] == 0 for item in result['nodes'].values())
    assert m.physical_status(True, None, 300) == 'UNKNOWN'


@pytest.mark.parametrize('soil,land,height,expected', [
    (True, 1, 300, 'PASS'), (True, 0, 300, 'FAIL'), (False, 1, 300, 'FAIL'),
    (True, None, 300, 'UNKNOWN'), (True, 1, None, 'UNKNOWN'),
    (False, None, None, 'FAIL'),
])
def test_physical_support_is_tristate_and_requires_separate_land_evidence(soil, land, height, expected):
    assert m.physical_status(soil, land, height) == expected


def statuses():
    return [{'candidate_id': name, 'physical_support_screen': 'PASS'} for name, *_ in m.CANDIDATES]


def test_missing_nearest_cannot_be_replaced_by_farther_candidate_after_observation():
    rows = statuses(); rows[0]['physical_support_screen'] = 'FAIL'
    result = m.choose_bounded_pilot(rows)
    assert result['status'].startswith('HOLD')
    assert 'early_nearest_soil' not in result['physically_supported_candidates']
    assert result['selected_candidate'] is None


def test_physical_support_does_not_rank_or_adopt_a_regional_predictor():
    result = m.choose_bounded_pilot(statuses())
    assert result['physically_supported_candidates'] == [name for name, *_ in m.CANDIDATES]
    assert result['selected_candidate'] is None
    assert result['source_adopted'] is False and result['full_history_preparation_approved'] is False
    assert result['predictive_scores_used_for_selection'] is False


def test_extra_candidate_changes_cannot_enter_the_fixed_comparison():
    rows = statuses() + [{'candidate_id': 'new_better_soil', 'physical_support_screen': 'PASS'}]
    with pytest.raises(ValueError, match='Three and only three'):
        m.choose_bounded_pilot(rows)


def test_bound_raw_evidence_detects_mutation(tmp_path):
    p = tmp_path / 'raw'; p.write_bytes(b'original'); receipt = m.identity(p)
    p.write_bytes(b'mutated')
    with pytest.raises(ValueError, match='identity changed'):
        m.bound(receipt)


def test_nonfinite_native_height_never_passes_the_screen():
    with pytest.raises(ValueError):
        m.physical_status(True, 1, float('nan'))


@pytest.mark.parametrize('raw', [b'{"value": "-1000000"}', b'{"value": "nan"}', b'{"value": true}', b'{"error": "unavailable"}'])
def test_elevation_missing_service_error_and_nonnumerical_values_are_not_terrain(raw):
    with pytest.raises(ValueError):
        m.elevation_value(raw)


def test_elevation_is_independent_point_context_not_native_land_evidence():
    result = m.elevation_value(b'{"value":"387.125", "rasterId":1234, "resolution":1}')
    assert result['elevation_m'] == 387.125
    assert result['raster_id'] == 1234
    assert result['native_land_mask_proven'] is False


def test_elevation_fixed_query_scope_and_finite_response_caps():
    from urllib.parse import parse_qs, urlsplit
    tasks = m.elevation_tasks()
    assert len(tasks) == 4 and sum(task['max_body_bytes'] for task in tasks) == 65536
    for task in tasks:
        url = urlsplit(task['url']); params = parse_qs(url.query)
        assert url.netloc == 'epqs.nationalmap.gov' and url.path == '/v1/json'
        assert params['units'] == ['Meters'] and params['wkid'] == ['4326']
        assert task['timeout_seconds'] == 30


def mocked_elevation_plan(tmp_path, monkeypatch):
    import json
    import cfs_upstream_basin as basin_capture
    parent = tmp_path / 'parent.json'; parent.write_text('{}')
    monkeypatch.setattr(basin_capture, 'read_capture', lambda path: ({
        'cumulative_requests': 13, 'cumulative_observed_bytes': 109717,
        'cumulative_charged_bytes': 109717}, None))
    p = tmp_path / 'plan.json'; m.prepare_elevation_plan(parent, p)
    return p


def test_actual_capture_retains_lifetime_counters_and_only_four_queries(tmp_path, monkeypatch):
    from io import BytesIO
    import json
    from urllib.parse import parse_qs, urlsplit
    class Response(BytesIO):
        status = 200
        def __init__(self, body):
            super().__init__(body)
            self.headers = {'Content-Length': str(len(body))}
    calls = []; bodies = []
    def wire(request, timeout):
        calls.append(request.full_url)
        params = parse_qs(urlsplit(request.full_url).query)
        body = json.dumps({'value': '12.3', 'location': {
            'x': float(params['x'][0]), 'y': float(params['y'][0]),
            'spatialReference': {'wkid': 4326}}}).encode()
        bodies.append(body)
        return Response(body)
    plan = mocked_elevation_plan(tmp_path, monkeypatch)
    result = m.capture_elevations(plan, tmp_path / 'output', wire=wire)
    assert result['complete'] and len(calls) == 4
    assert result['new_requests'] == 4 and result['cumulative_requests'] == 17
    assert result['new_observed_bytes'] == sum(map(len, bodies))
    assert result['cumulative_charged_bytes'] == 109717 + sum(map(len, bodies))


def test_uncertain_elevation_failure_stops_and_charges_full_reservation(tmp_path, monkeypatch):
    calls = []
    def wire(request, timeout):
        calls.append(request.full_url)
        raise OSError('synthetic connection failure')
    plan = mocked_elevation_plan(tmp_path, monkeypatch)
    result = m.capture_elevations(plan, tmp_path / 'output', wire=wire)
    assert not result['complete'] and len(calls) == 1
    assert result['new_charged_bytes'] == 16384
    assert result['cumulative_charged_bytes'] == 109717 + 16384
    assert result['reserved_bytes'] == 0 and result['stop_reason']


def test_elevation_echoed_coordinates_are_checked_independently():
    import json
    raw = json.dumps({'value': '100', 'location': {'x': -122, 'y': 37,
                      'spatialReference': {'wkid': 4326}}}).encode()
    with pytest.raises(ValueError, match='coordinates/CRS'):
        m.elevation_value(raw, {'longitude': -121.875, 'latitude': 36.999})


def test_geographic_recommendation_is_not_native_source_or_pilot_approval():
    rows = [dict(candidate_id=name, sampled_soil_support='SUPPORTED',
                 distance_to_gauge_km=18 if 'early_nearest' in name else 7 if 'modern' in name else 31,
                 physical_support_screen='UNKNOWN') for name, *_ in m.CANDIDATES]
    terrain = [{'id': name} for name, *_ in m.CANDIDATES] + [{'id': 'contextual_basin_centroid'}]
    result = m.regional_candidate_recommendation(rows, terrain)
    assert result['status'].startswith('FIXED_REGIONAL_CANDIDATE_RECOMMENDED')
    assert result['native_physical_source_gate_passed'] is False
    assert result['temporal_pilot_authorized_by_this_assessment'] is False
    assert result['full_history_preparation_approved'] is False
    assert result['recommended_candidate_ids'] == ['early_nearest_soil', 'modern_nearest_and_centroid_soil']
    assert m.regional_candidate_recommendation(rows, [])['recommended_candidate_ids'] == []
