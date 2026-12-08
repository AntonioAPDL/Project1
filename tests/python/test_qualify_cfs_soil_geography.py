"""Independent geometric and bounded-public-transport fixtures."""
import copy
import io
import json
from pathlib import Path
import sys

import pytest
from shapely.geometry import box, mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import qualify_cfs_soil_geography as mod


def basin_and_site():
    basin = {'type': 'FeatureCollection', 'features': [{'type': 'Feature',
        'properties': {}, 'geometry': mapping(box(-122.2, 37.03, -122.06, 37.15))}]}
    site = {'type': 'FeatureCollection', 'features': [{'type': 'Feature',
        'properties': {'identifier': mod.SITE_ID},
        'geometry': {'type': 'Point', 'coordinates': [mod.SITE[1], mod.SITE[0]]}}]}
    return basin, site


def test_center_outside_can_have_footprint_overlap_but_eastern_candidate_can_have_none():
    report = mod.assess(*basin_and_site())
    old, candidate, modern = report['cells']
    assert not old['center_inside_or_on_basin'] and old['approximate_basin_overlap_km2'] > 0
    assert candidate['approximate_basin_overlap_km2'] == 0
    assert candidate['fraction_of_upstream_basin_in_approximate_footprint'] == 0
    assert modern['center_inside_or_on_basin'] and modern['center_distance_to_basin_km_LAEA'] == 0
    assert all(0 <= c['fraction_of_upstream_basin_in_approximate_footprint'] <= 1.000001 for c in report['cells'])
    assert report['geography_analysis_complete'] and report['basin_geometry_qualified']
    assert not report['geographic_suitability_approved'] and not report['candidate_adoption_authorized']
    assert all(c['native_land_status'] == 'UNKNOWN' and not c['geographic_suitability_approved'] for c in report['cells'])


def test_known_early_grid_midpoints_and_modern_rounded_coordinate_tolerance():
    original, info = mod.midpoint_footprint(mod.CELLS[0])
    candidate, _ = mod.midpoint_footprint(mod.CELLS[1])
    assert original.bounds[0] == -122.34375 and original.bounds[2] == candidate.bounds[0] == -122.03125
    assert original.intersection(candidate).area == 0
    assert info['exact_model_cell_area'] is False and info['native_land_status'] == 'UNKNOWN'
    modern, details = mod.midpoint_footprint(mod.CELLS[2])
    assert abs(details['analytic_grid_center'][0] - mod.CELLS[2]['longitude']) < 2e-5
    with pytest.raises(ValueError, match='Gaussian_latitude'):
        mod.midpoint_footprint(dict(mod.CELLS[0], latitude=37.05))


@pytest.mark.parametrize('fault', ['station', 'invalid_polygon', 'projected_coordinates', 'multiple_basins'])
def test_unqualified_station_or_geometry_is_never_silently_repaired(fault):
    basin, site = basin_and_site()
    if fault == 'station': site['features'][0]['properties']['identifier'] = 'USGS-other'
    if fault == 'invalid_polygon': basin['features'][0]['geometry'] = {'type': 'Polygon', 'coordinates': [[[0,0],[1,1],[1,0],[0,1],[0,0]]]}
    if fault == 'projected_coordinates': basin['features'][0]['geometry'] = mapping(box(100000, 200000, 100100, 200100))
    if fault == 'multiple_basins': basin['features'].append(copy.deepcopy(basin['features'][0]))
    with pytest.raises(ValueError):
        mod.assess(basin, site)


class Response(io.BytesIO):
    def __init__(self, body=b'{}', status=200, headers=None):
        super().__init__(body); self.status = status
        self.headers = {'Content-Length': str(len(body)), **(headers or {})}
        self.reads = 0
    def read(self, length):
        self.reads += 1
        return super().read(length)


def test_three_exact_public_requests_fresh_namespace_hashes_and_no_auth(tmp_path):
    runtime = tmp_path / 'fixture_runtime' / 'geography'; runtime.mkdir(parents=True)
    seen = []
    def opener(request, timeout):
        seen.append(request.full_url)
        assert request.get_method() == 'GET' and request.data is None and timeout == 30
        assert not any(k.lower() in {'authorization', 'cookie'} for k, _ in request.header_items())
        return Response()
    receipt_path = mod.capture_sources(runtime, opener)
    receipt = json.loads(receipt_path.read_bytes())
    assert seen == [x['url'] for x in mod.SOURCES] and receipt['requests'] == 3
    assert receipt['observed_bytes'] == receipt['charged_bytes'] == 6
    assert receipt['credential_reads'] == receipt['weather_downloads'] == 0
    for row in receipt['records']: mod.verify(row['body'])
    with pytest.raises(FileExistsError): mod.capture_sources(runtime, lambda *a, **k: pytest.fail('Capture repeated'))


def test_uncertain_partial_read_retains_observed_prefix_and_conservatively_charges(tmp_path):
    runtime = tmp_path / 'fixture_runtime' / 'geography'; runtime.mkdir(parents=True)
    count = 0
    def opener(*unused, **kwargs):
        nonlocal count
        count += 1
        if count != 1: return Response()
        response = Response(b'xxxxxxxxxx')
        def read(length):
            response.reads += 1
            if response.reads == 1: return b'x'
            raise OSError('read interrupted')
        response.read = read
        return response
    receipt = json.loads(mod.capture_sources(runtime, opener).read_bytes())
    first = receipt['records'][0]
    assert first['charged_bytes'] == mod.SOURCES[0]['max_bytes']
    assert first['observed_bytes'] == first['body']['bytes'] == 1
    assert Path(first['body']['path']).read_bytes() == b'x'
    assert receipt['charged_bytes'] <= mod.MAX_BYTES and receipt['requests'] == 3


def test_rate_limit_closes_pass_without_retry_or_remaining_requests(tmp_path):
    runtime = tmp_path / 'fixture_runtime' / 'geography'; runtime.mkdir(parents=True)
    response = Response(b'not-read', status=429)
    receipt = json.loads(mod.capture_sources(runtime, lambda *a, **k: response).read_bytes())
    assert receipt['requests'] == 1 and response.reads == 0
    assert receipt['stop_reason'] == 'official_USGS_host_HTTP429' and not receipt['complete']


def test_declared_oversize_is_refused_before_body_read(tmp_path):
    runtime = tmp_path / 'fixture_runtime' / 'geography'; runtime.mkdir(parents=True)
    response = Response(b'not-read', headers={'Content-Length': '9000000'})
    receipt = json.loads(mod.capture_sources(runtime, lambda *a, **k: response).read_bytes())
    assert response.reads == 0 and receipt['observed_bytes'] == receipt['charged_bytes'] == 0
    assert all(r['status'] == 'failed' for r in receipt['records'])


def test_geodesic_area_handles_multipolygon_holes_and_empty_intersection():
    from shapely.geometry import Polygon, MultiPolygon
    outer = box(-122.2, 37, -122.1, 37.1)
    hole = box(-122.18, 37.02, -122.12, 37.08)
    with_hole = Polygon(outer.exterior.coords, [hole.exterior.coords])
    assert mod.area_km2(with_hole) == pytest.approx(mod.area_km2(outer) - mod.area_km2(hole), abs=.001)
    assert mod.area_km2(MultiPolygon([outer, box(-122,37,-121.9,37.1)])) > mod.area_km2(outer)
    assert mod.area_km2(outer.intersection(box(-120,35,-119,36))) == 0


def test_finite_alternatives_keep_cumulative_costs_and_preserve_unsplit_success(tmp_path, monkeypatch):
    runtime = tmp_path / 'fixture_runtime' / 'geography'; runtime.mkdir(parents=True)
    basin, site = basin_and_site()
    def original(request, timeout):
        if '/docs/' in request.full_url: return Response(b'documentation')
        if '/basin?' in request.full_url: return Response(b'gateway unavailable', status=502)
        return Response(json.dumps(site).encode())
    first = mod.capture_sources(runtime, original)
    second = mod.capture_sources(runtime, lambda *a, **k: Response(json.dumps(basin).encode()), fallback_from=first)
    third = mod.capture_sources(runtime, lambda *a, **k: Response(b'gateway unavailable', status=502),
        fallback_from=second, fallback_kind='split_simplified')
    final = mod.verify_capture_receipt(third)
    assert final['requests'] == 5 and final['new_requests'] == 1 and final['charged_bytes'] < mod.MAX_BYTES
    assert final['parent_capture'] == mod.identity(second)
    monkeypatch.setattr(mod, 'map_geography', lambda *a: None)
    report = mod.report_from_capture(third, runtime / 'analysis.json')
    assert report['geography_analysis_complete'] and not report['exact_gauge_split_basin_available']
    assert 'splitCatchment=false' in report['official_source_urls']['basin']
    assert len(report['boundary_definition_comparisons']) == 1
    assert 'whole_local_catchment' in report['basin_boundary_definition']
    with pytest.raises(FileExistsError):
        mod.capture_sources(runtime, lambda *a, **k: pytest.fail('Alternative repeated'),
            fallback_from=second, fallback_kind='split_simplified')


def test_counter_reset_in_retained_parent_cannot_open_a_fresh_allowance(tmp_path):
    runtime = tmp_path / 'fixture_runtime' / 'geography'; runtime.mkdir(parents=True)
    first = mod.capture_sources(runtime, lambda request, timeout: Response(b'x', status=502 if '/basin?' in request.full_url else 200))
    record = json.loads(first.read_bytes()); record['charged_bytes'] = 0
    first.write_text(json.dumps(record))
    with pytest.raises(ValueError, match='counter_reset'):
        mod.capture_sources(runtime, lambda *a, **k: pytest.fail('Reset parent opened new request'), fallback_from=first)
    assert not (runtime / 'geography_fallback_unsplit').exists()


def test_offline_CLI_uses_named_retained_alternative_without_network(tmp_path, monkeypatch):
    runtime = tmp_path / 'fixture_runtime' / 'geography'; runtime.mkdir(parents=True)
    output = runtime / 'soil_geography.r01.json'; output.write_text('{}')
    receipt = runtime / 'retained_alternative.json'; receipt.write_text('{}')
    seen = []
    monkeypatch.setattr(mod, 'capture_sources', lambda *a, **k: pytest.fail('Offline replay opened capture'))
    def report(path, destination):
        seen.append((path, destination)); return {'cells': []}
    monkeypatch.setattr(mod, 'report_from_capture', report)
    assert mod.main(['--runtime', str(runtime), '--receipt', str(receipt)]) == 0
    assert seen == [(receipt, output)]
