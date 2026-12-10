"""Offline geometry/provenance refusal tests; no HTTP or archive decoding."""
import copy
import importlib.util
import json
from pathlib import Path
import pytest

PATH = Path(__file__).resolve().parents[2] / 'scripts/audit_nwm_reach_correspondence.py'
spec = importlib.util.spec_from_file_location('nwm_reach_audit', PATH)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def feature(rid, coords, kind='MultiLineString', objectid=7):
    return {'type': 'Feature', 'id': str(objectid), 'properties': {'ID': rid},
            'geometry': {'type': kind, 'coordinates': coords}}


def collections():
    # Correct reach passes exactly through the fixed gauge; operational reach
    # lies away from it. IDs deliberately differ from ObjectID and row order.
    lon, lat = -122.072464, 37.0443931
    r = {'features': [feature(m.IDS[1], [[[lon+.04, lat-.04], [lon+.05, lat-.05]]], objectid=91),
                      feature(m.IDS[0], [[[lon, lat-.001], [lon, lat+.001]]], objectid=96)]}
    c = {'features': [feature(m.IDS[0], [[[[lon-.001, lat-.001], [lon+.001, lat-.001],
                                        [lon+.001, lat+.001], [lon-.001, lat+.001], [lon-.001, lat-.001]]]],
                             'MultiPolygon', 2),
                      feature(m.IDS[1], [[[[lon+.03, lat-.03], [lon+.06, lat-.03],
                                         [lon+.06, lat-.06], [lon+.03, lat-.06], [lon+.03, lat-.03]]]],
                              'MultiPolygon', 3)]}
    return r, c, lat, lon


def save(tmp, name, value):
    p = tmp / name
    p.write_text(json.dumps(value))
    return m.identity(p)


def test_identity_refuses_pickle_sized_files_without_read(tmp_path):
    p = tmp_path / 'saved_data.pkl'
    with p.open('wb') as f:
        f.truncate(m.MAX_SMALL_FILE + 1)
    with pytest.raises(ValueError, match='archives'):
        m.identity(p)


def test_checked_detects_evidence_rewrite(tmp_path):
    ref = save(tmp_path, 'receipt.json', {'a': 1})
    Path(ref['path']).write_text('{"a":2}')
    with pytest.raises(ValueError, match='identity changed'):
        m.checked(ref)


def test_metric_crs_axis_order_objectid_and_polygon_checks():
    r, c, lat, lon = collections()
    v = m.summarize_geometry(r, c, lat, lon)
    correct, operational = v['reaches']
    assert correct['reach_id_field'] == m.IDS[0]
    assert correct['ogr_objectid'] == '96'
    assert correct['reach_distance_m'] < 1
    assert operational['reach_distance_m'] > 5000
    assert correct['gauge_in_local_catchment'] is True
    assert operational['gauge_in_local_catchment'] is False
    assert correct['upstream_drainage_area_km2'] is None
    assert v['coordinate_policy']['always_xy'] is True
    assert v['coordinate_policy']['native'] == 'EPSG:4269'
    assert v['local_nearest_centroid_id'] == m.IDS[0]
    assert v['global_nearest_centroid_certified'] is False
    assert v['operational_id_has_a_strictly_closer_alternative'] is True


@pytest.mark.parametrize('mutation,error', [
    ('missing', 'absent'), ('duplicate', 'Duplicate'), ('overlimit', 'row limit'),
    ('empty', 'row limit'), ('badtype', 'Invalid'), ('coordinates', 'coordinate limit')])
def test_spatial_queries_refuse_invalid_or_unbounded_rows(mutation, error):
    r, _, _, _ = collections()
    if mutation == 'missing': r['features'].pop()
    if mutation == 'duplicate': r['features'].append(copy.deepcopy(r['features'][0]))
    if mutation == 'overlimit': r['features'] = r['features'] * (m.MAX_ROWS + 1)
    if mutation == 'empty': r['features'] = []
    if mutation == 'badtype': r['features'][0]['geometry']['type'] = 'Polygon'
    if mutation == 'coordinates':
        r['features'][0]['geometry']['coordinates'][0] *= m.MAX_COORDINATES
    with pytest.raises(ValueError, match=error):
        m.validate_collection(r, 'nwm_reaches_conus')


def test_local_topology_does_not_infer_flow_direction():
    rows = [feature(m.IDS[0], [[[0, 0], [1, 0]]]),
            feature(99, [[[1, 0], [2, 0]]]),
            feature(m.IDS[1], [[[2, 0], [3, 0]]])]
    result = m.local_endpoint_path(rows)
    assert result['status'] == 'LOCAL_UNDIRECTED_CONNECTION'
    assert result['intervening_reaches'] == [99]
    assert result['flow_direction_established'] is False


def test_local_disconnection_is_not_global_disconnection():
    r, _, _, _ = collections()
    result = m.local_endpoint_path(r['features'])
    assert result['status'] == 'NO_LOCAL_ENDPOINT_PATH'
    assert result['global_disconnection_established'] is False


def test_directory_snapshot_detects_change_and_rejects_symlink(tmp_path):
    p = tmp_path / 'native.gdb'; p.mkdir()
    (p / 'a000.gdbtable').write_bytes(b'a')
    before = m.directory_snapshot(p)
    assert before['full_dataset_content_hash'] is None
    (p / 'a000.gdbtable').write_bytes(b'new')
    assert before != m.directory_snapshot(p)
    (p / 'alias').symlink_to(p / 'a000.gdbtable')
    with pytest.raises(ValueError, match='nonregular'):
        m.directory_snapshot(p)


def receipt_fixture(tmp_path):
    r, c, lat, lon = collections()
    geo = m.summarize_geometry(r, c, lat, lon)
    op = geo['reaches'][1]['centroid_WGS84_lon_lat']
    plan = {'site': {'lat': lat, 'lon': lon},
            'bootstrap_receipt': save(tmp_path, 'bootstrap.json', {
                'feature_id': m.IDS[1], 'feature_source': 'saved_data_pkl',
                'saved_data_closest_lon': op[0], 'saved_data_closest_lat': op[1]}),
            'retrospective_receipts': {},
            'numerical_source_audit': save(tmp_path, 'source_audit.json', {
                'compact_rows': [{'source': 'nwm', 'origin': f'fixture-{i}',
                                  'operational_version_declared': '2.0' if i < 6 else '2.1'}
                                 for i in range(51)]})}
    for version in ('1.2', '2.0', '2.1', '3.0'):
        plan['retrospective_receipts'][version] = save(tmp_path, version+'.json', {
            'version': version, 'selected_feature_id': m.IDS[0], 'selected_feature_index': 2,
            'selected_latitude': lat if version != '1.2' else float('nan'),
            'selected_longitude': lon if version != '1.2' else float('nan'),
            'target_latitude': lat, 'target_longitude': lon})
    return plan, geo


def test_receipts_qualify_only_declared_scope_and_keep_v12_coordinates_unknown(tmp_path):
    plan, geo = receipt_fixture(tmp_path)
    result = m.receipt_summary(plan, geo)
    assert result['operational_version_counts'] == {'2.0': 6, '2.1': 45}
    assert result['bootstrap_centroid_consistent_with_v3'] is True
    assert result['retrospective_receipts'][0]['native_coordinates_available'] is False
    assert result['retrospective_receipts'][0]['selected_native_latitude'] is None
    assert result['native_archive_reach_certified'] is False
    assert result['bootstrap_pickle_opened'] is False
    assert all(r['version_specific_geometry_certified'] is False for r in result['retrospective_receipts'])
    m.encoded(result)  # Strict JSON without NaNs.


@pytest.mark.parametrize('category', ['bootstrap', 'version', 'reach', 'target', 'origins'])
def test_inconsistent_retained_receipts_are_refused(tmp_path, category):
    plan, geo = receipt_fixture(tmp_path)
    if category == 'bootstrap':
        ref = plan['bootstrap_receipt']; row = m.small_json(ref['path']); row['feature_id'] = m.IDS[0]
        plan['bootstrap_receipt'] = save(tmp_path, 'changed.json', row)
    elif category == 'origins':
        ref = plan['numerical_source_audit']; row = m.small_json(ref['path']); row['compact_rows'].pop()
        plan['numerical_source_audit'] = save(tmp_path, 'changed.json', row)
    else:
        ref = plan['retrospective_receipts']['2.0']; row = m.small_json(ref['path'])
        row[{'version': 'version', 'reach': 'selected_feature_id', 'target': 'target_latitude'}[category]] = {
            'version': '3.0', 'reach': m.IDS[1], 'target': 0}[category]
        plan['retrospective_receipts']['2.0'] = save(tmp_path, 'changed.json', row)
    with pytest.raises(ValueError): m.receipt_summary(plan, geo)


@pytest.mark.parametrize('change', ['limit', 'fit', 'adopt', 'implementation'])
def test_run_refuses_enlarged_authority_or_different_code(tmp_path, change):
    plan = {'kind': 'nwm_reach_correspondence_plan_v1',
            'limits': {'maximum_spatial_rows_per_layer': m.MAX_ROWS, 'maximum_coordinates': m.MAX_COORDINATES,
                       'maximum_output_bytes': m.MAX_OUTPUT, 'HTTP_requests': 0},
            'source_adoption_authorized': False, 'fitting_authorized': False,
            'implementation': m.identity(PATH), 'configuration': m.identity(PATH), 'selection_code': {}}
    if change == 'limit': plan['limits']['HTTP_requests'] = 1
    if change == 'fit': plan['fitting_authorized'] = True
    if change == 'adopt': plan['source_adoption_authorized'] = True
    if change == 'implementation': plan['implementation'] = save(tmp_path, 'wrong.py', 'not this code')
    ref = save(tmp_path, 'plan.json', plan)
    with pytest.raises(ValueError): m.run(ref['path'], tmp_path / 'out')


def test_missing_version_receipt_is_not_silently_accepted(tmp_path):
    plan, geo = receipt_fixture(tmp_path)
    del plan['retrospective_receipts']['1.2']
    with pytest.raises(ValueError, match='all four'):
        m.receipt_summary(plan, geo)


@pytest.mark.parametrize('mutation', ['site', 'bbox', 'native_path', 'code_closure'])
def test_bound_site_window_and_code_closure_are_fixed(tmp_path, mutation):
    import yaml
    site = {'lat': 37.0443931, 'lon': -122.072464}
    config = tmp_path / 'site.yaml'; config.write_text(yaml.safe_dump({'site': site}))
    plan = {'kind': 'nwm_reach_correspondence_plan_v1',
            'limits': {'maximum_spatial_rows_per_layer': m.MAX_ROWS, 'maximum_coordinates': m.MAX_COORDINATES,
                       'maximum_output_bytes': m.MAX_OUTPUT, 'HTTP_requests': 0},
            'source_adoption_authorized': False, 'fitting_authorized': False,
            'implementation': m.identity(PATH), 'configuration': m.identity(config),
            'site': dict(site), 'bbox_in_layer_EPSG4269_lon_lat': [site['lon']-.1, site['lat']-.1, site['lon']+.1, site['lat']+.1],
            'hydrofabric': {'path': str(m.GDB.resolve())}, 'selection_code': {}}
    if mutation == 'site': plan['site']['lat'] = 0
    if mutation == 'bbox': plan['bbox_in_layer_EPSG4269_lon_lat'][0] -= 1
    if mutation == 'native_path': plan['hydrofabric']['path'] = str(tmp_path)
    ref = save(tmp_path, 'plan.json', plan)
    with pytest.raises(ValueError): m.run(ref['path'], tmp_path / 'out')
