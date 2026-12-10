"""Small, offline geometry/provenance fixtures; no forecast selection or HTTP."""
from copy import deepcopy
from datetime import date, timedelta
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2]/'scripts/audit_glofas_spatial_correspondence.py'
spec = importlib.util.spec_from_file_location('glofas_spatial', SCRIPT)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def cell():
    return dict(cell_lat=37.05, cell_lon_m180_180=-122.05, cell_lon_0_360=237.95,
        target_lat=m.GAUGE[0], target_lon=m.GAUGE[1], lat_i=19, lon_i=10)


def header():
    return dict(Ni=20, Nj=40, iScansNegatively=0, jScansPositively=0,
        jPointsAreConsecutive=0, iDirectionIncrementInDegrees=.1,
        jDirectionIncrementInDegrees=.1, latitudeOfFirstGridPointInDegrees=38.95,
        longitudeOfFirstGridPointInDegrees=236.95)


def basin():
    geometry = dict(type='Polygon', coordinates=[[[-122.2, 37], [-122, 37],
        [-122, 37.2], [-122.2, 37.2], [-122.2, 37]]])
    return dict(geometry=geometry, geometry_sha256=m.digest(geometry),
        crs='EPSG:4326', gauge_id='USGS-11160500',
        gauge_coordinates_lon_lat=list(reversed(m.GAUGE)),
        definition='synthetic_context_not_hydrological_delineation',
        exact_gauge_specific_boundary=False)


def cohort():
    rows, originals = [], []
    for k in range(51):
        origin = (date(2021, 1, 23)+timedelta(days=k*15)).isoformat()
        rows.append(dict(origin=origin, source_id='glofas_discharge',
            native_support=dict(independent_native_proof=dict(path='proof.json'),
                fixed_grid_cell=cell(), verified_member_days=1428,
                complete_UTC_interval_support=True,
                spatial_mapping='PRIOR_NATIVE_FIXED_CELL_MAPPING_VERIFIED',
                basin_representativeness_certified=False,
                version=dict(declared='3.1'), history=dict(component_id='glofas_v31'))))
        originals.append(dict(origin=origin, passed=True, compared_member_days=1428,
            native_first_header=header()))
    report = dict(status='NUMERICAL_SUPPORT_VERIFIED_SOURCE_ELIGIBILITY_HELD',
        origins=51, GloFAS_member_days_verified=72828, source_adopted=False,
        network_requests=0, rows=rows)
    proofs = {'proof.json': dict(passed=True, network_access_used=False,
        model_fitting_executed=False, global_cell=cell(), origins=originals)}
    return report, proofs


def test_longitude_conventions_identify_one_fixed_cell():
    assert m.check_fixed_cell(cell()) == dict(latitude=37.05, longitude=-122.05)
    assert m.coordinate(237.95) == pytest.approx(m.coordinate(-122.05), abs=1e-12)


@pytest.mark.parametrize('key,value', [('cell_lat', 37.15), ('cell_lon_m180_180', -122.15),
    ('target_lat', 37.1), ('cell_lon_0_360', 238.05), ('cell_lat', True),
    ('cell_lat', float('nan'))])
def test_fixed_cell_or_target_cannot_silently_change(key, value):
    data = cell(); data[key] = value
    with pytest.raises(ValueError):
        m.check_fixed_cell(data)


def test_cropped_scan_reconstructs_physical_coordinate():
    grid = m.grid_from_header(header(), cell())
    assert grid['latitude'] == pytest.approx(37.05)
    assert grid['longitude'] == pytest.approx(-122.05)
    assert grid['crop_shape'] == [40, 20]


@pytest.mark.parametrize('key,value', [('iScansNegatively', 1), ('jScansPositively', 1),
    ('jPointsAreConsecutive', 1), ('iDirectionIncrementInDegrees', .05),
    ('jDirectionIncrementInDegrees', .05), ('Ni', 10),
    ('latitudeOfFirstGridPointInDegrees', 38.85), ('longitudeOfFirstGridPointInDegrees', 236.85)])
def test_native_grid_mismatch_fails(key, value):
    data = header(); data[key] = value
    with pytest.raises(ValueError):
        m.grid_from_header(data, cell())


def test_crop_indices_are_not_compared_across_crops():
    data, point = header(), cell()
    data['Ni'] = data['Nj'] = 7
    data['latitudeOfFirstGridPointInDegrees'] = 37.35
    data['longitudeOfFirstGridPointInDegrees'] = 237.65
    point['lat_i'] = point['lon_i'] = 3
    assert m.grid_from_header(data, point)['latitude'] == pytest.approx(37.05)


def test_contextual_intersection_is_bounded_and_not_routed_catchment():
    report = m.geographic_screen(basin())
    assert report['fixed_cell_center_inside_context'] is True
    assert report['gauge_inside_nominal_pixel'] is True
    assert report['contextual_basin_overlap_fraction'] == pytest.approx(.25, abs=.001)
    # Straight projected edges approximate the geographic footprint; edges of
    # differently sized geographic rectangles do not project to identical lines.
    assert report['nominal_pixel_overlap_fraction'] == pytest.approx(1, abs=.001)
    assert 98 < report['nominal_pixel_LAEA_area_km2'] < 100
    assert report['nominal_pixel_area_is_upstream_area'] is False
    assert report['exact_gauge_specific_boundary'] is False
    assert report['production_weights_authorized'] is False


def test_disjoint_context_is_reported_and_never_repaired():
    data = basin()
    data['geometry']['coordinates'][0] = [[-122.6, 37], [-122.4, 37],
        [-122.4, 37.2], [-122.6, 37.2], [-122.6, 37]]
    data['geometry_sha256'] = m.digest(data['geometry'])
    report = m.geographic_screen(data)
    assert report['contextual_basin_overlap_fraction'] == 0
    assert report['fixed_cell_center_inside_context'] is False
    assert report['fixed_cell_distance_to_context_m'] > 20000


def test_unknown_exact_boundary_cannot_be_promoted_by_input_flag():
    data = basin(); data['exact_gauge_specific_boundary'] = True
    report = m.geographic_screen(data)
    assert report['input_claims_exact_boundary'] is True
    assert report['exact_gauge_specific_boundary'] is False


def test_two_retained_geometry_digest_encodings_are_explicit():
    data = basin()
    data['geometry_sha256'] = hashlib.sha256((json.dumps(data['geometry'],
        indent=2, sort_keys=True, allow_nan=False)+'\n').encode()).hexdigest()
    assert m.geographic_screen(data)['retained_geometry_digest_encoding'] == 'indented_json_newline'


@pytest.mark.parametrize('problem', ['digest', 'crs', 'wrong_gauge', 'z_geometry', 'self_crossing', 'remote'])
def test_invalid_or_unbound_geometry_refused(problem):
    data = basin()
    if problem == 'digest':
        data['geometry_sha256'] = '0'*64
    elif problem == 'crs':
        data['crs'] = 'EPSG:3857'
    elif problem == 'wrong_gauge':
        data['gauge_id'] = 'USGS-00000000'
    elif problem == 'z_geometry':
        data['geometry']['coordinates'][0] = [p+[0] for p in data['geometry']['coordinates'][0]]
        data['geometry_sha256'] = m.digest(data['geometry'])
    elif problem == 'self_crossing':
        data['geometry']['coordinates'][0] = [[-122.2, 37], [-122, 37.2],
            [-122.2, 37.2], [-122, 37], [-122.2, 37]]
        data['geometry_sha256'] = m.digest(data['geometry'])
    elif problem == 'remote':
        data['geometry']['coordinates'][0] = [[-170, 0], [-150, 0],
            [-150, 20], [-170, 20], [-170, 0]]
        data['geometry_sha256'] = m.digest(data['geometry'])
    with pytest.raises(ValueError):
        m.geographic_screen(data)


def test_all_origins_numerical_scope_remains_separate_from_source_acceptance():
    report, proofs = cohort(); result = m.summarize_origins(report, proofs)
    assert result['origins'] == 51
    assert result['member_days'] == 72828
    assert result['origins_by_declared_forecast_version'] == {'3.1': 51}
    assert all(r['source_eligible'] is False and r['routed_catchment_correspondence'] == 'UNKNOWN'
        for r in result['rows'])


@pytest.mark.parametrize('problem', ['duplicate_origin', 'missing_origin', 'adopted', 'incomplete',
    'different_cell', 'missing_native', 'duplicate_native', 'unsupported_version', 'claimed_basin'])
def test_parent_scope_or_native_mapping_mismatch_refused(problem):
    report, proofs = cohort()
    if problem == 'duplicate_origin': report['rows'][0] = deepcopy(report['rows'][1])
    elif problem == 'missing_origin': report['rows'].pop()
    elif problem == 'adopted': report['source_adopted'] = True
    elif problem == 'incomplete': report['rows'][0]['native_support']['complete_UTC_interval_support'] = False
    elif problem == 'different_cell': report['rows'][0]['native_support']['fixed_grid_cell']['cell_lat'] = 37.15
    elif problem == 'missing_native': proofs['proof.json']['origins'].pop(0)
    elif problem == 'duplicate_native': proofs['proof.json']['origins'].append(deepcopy(proofs['proof.json']['origins'][0]))
    elif problem == 'unsupported_version': report['rows'][0]['native_support']['version']['declared'] = '4.0'
    elif problem == 'claimed_basin': report['rows'][0]['native_support']['basin_representativeness_certified'] = True
    with pytest.raises(ValueError):
        m.summarize_origins(report, proofs)


def test_metadata_identity_rejects_change_symlink_and_oversize(tmp_path):
    path = tmp_path/'evidence.json'; path.write_text('{}')
    bound = m.identity(path)
    path.write_text('{"changed":true}')
    with pytest.raises(ValueError): m.identity(path, bound)
    link = tmp_path/'link.json'; link.symlink_to(path)
    with pytest.raises(ValueError): m.identity(link)
    path.write_bytes(b'x'*(m.MAX_READ_BYTES+1))
    with pytest.raises(ValueError): m.identity(path)


def test_output_is_exclusive_finite_and_in_exact_stage(tmp_path):
    output = tmp_path/'glofas_fixture.json'
    m.write_report({'status': 'HOLD'}, output, stage=tmp_path)
    with pytest.raises(ValueError): m.write_report({'status': 'HOLD'}, output, stage=tmp_path)
    with pytest.raises(ValueError): m.write_report({}, tmp_path/'other.json', stage=tmp_path)
    other = tmp_path/'sub'; other.mkdir()
    with pytest.raises(ValueError): m.write_report({}, other/'glofas_wrong.json', stage=tmp_path)
    with pytest.raises(ValueError):
        m.write_report({'oversize': 'x'*m.MAX_OUTPUT_BYTES}, tmp_path/'glofas_large.json', stage=tmp_path)
