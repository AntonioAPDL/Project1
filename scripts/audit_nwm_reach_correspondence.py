#!/usr/bin/env python3
"""Bounded, read-only NWM reach investigation; never changes input eligibility.

The optional geometry replay uses the retained v3 FileGDB's spatial index, not
its entire national table. Old operational selection is established only from
retained JSON receipts and code; no pickle or scalar archive is opened.
"""
from __future__ import annotations
import argparse
from collections import Counter, deque
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

RUNTIME = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
RECOVERY = RUNTIME / 'data_recovery/site=11160500/recovery_run=site11160500_recovery_20260406T185022Z'
GDB = RUNTIME / 'data_recovery/bootstrap_recovered/muscat_backup_20260406/Project/Input/NWS-Coordinates/NWM_v3_hydrofabric.gdb'
IDS = (17682474, 17684066)
MAX_SMALL_FILE = 1024 * 1024
MAX_ROWS = 500
MAX_COORDINATES = 50000
MAX_OUTPUT = 512 * 1024


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def identity(path):
    path = Path(path).resolve(strict=True)
    if path.suffix.lower() in ('.pkl', '.pickle') or not path.is_file() or path.stat().st_size > MAX_SMALL_FILE:
        raise ValueError('Evidence must be a small regular file; archives are forbidden')
    return {'path': str(path), 'bytes': path.stat().st_size,
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def checked(ref):
    if identity(ref['path']) != ref:
        raise ValueError('Evidence identity changed: ' + ref['path'])
    return Path(ref['path'])


def small_json(path):
    identity(path)
    return json.loads(Path(path).read_text())


def directory_snapshot(path):
    """Stat inventory, explicitly not a bytewise identity for the 5 GB dataset."""
    path = Path(path).resolve(strict=True)
    if not path.is_dir() or path.suffix.lower() != '.gdb':
        raise ValueError('Require local retained .gdb directory')
    rows = []
    for item in sorted(path.iterdir()):
        if item.name.endswith('.lock'):
            continue
        if item.is_symlink() or not item.is_file():
            raise ValueError('Unexpected nonregular FileGDB component')
        s = item.stat()
        rows.append({'name': item.name, 'bytes': s.st_size, 'mtime_ns': s.st_mtime_ns,
                     'inode': s.st_ino})
    if not rows or len(rows) > 256:
        raise ValueError('Unexpected FileGDB component count')
    return {'path': str(path), 'components': rows, 'total_bytes': sum(r['bytes'] for r in rows),
            'stat_inventory_sha256': hashlib.sha256(encoded(rows)).hexdigest(),
            'full_dataset_content_hash': None}


def make_plan(repo):
    import yaml
    repo = Path(repo).resolve(strict=True)
    config = repo / 'config/recovery_site11160500.yaml'
    site = yaml.safe_load(config.read_text())['site']
    if (site['usgs_site'], site['nws_operational_feature_id'], site['nwm_retrospective_feature_id']) != ('11160500', IDS[1], IDS[0]):
        raise ValueError('Unexpected declared site/reaches')
    lat, lon = float(site['lat']), float(site['lon'])
    if abs(lat - 37.0443931) > 1e-9 or abs(lon + 122.072464) > 1e-9:
        raise ValueError('Unexpected gauge coordinates')
    bootstrap = RECOVERY / 'family=nws_operational_results_archive/smoke/site11160500_forecast_download_smoke_20260407T013056Z/runs/forecast_download_initial/provenance/bootstrap_resolution.json'
    meta = RECOVERY / 'family=nwm_retrospective/smoke/site11160500_nwm_retro_smoke_20260406T191500Z/logs'
    names = {'1.2': 'nwm_retro_v12_daily_20170105_20170106.meta.json',
             '2.0': 'nwm_retro_v20_daily_20180105_20180107.meta.json',
             '2.1': 'nwm_retro_v21_daily_20180105_20180107.meta.json',
             '3.0': 'nwm_retro_v30_daily_20180105_20180107.meta.json'}
    return {'kind': 'nwm_reach_correspondence_plan_v1', 'site': site,
            'bbox_in_layer_EPSG4269_lon_lat': [lon - .1, lat - .1, lon + .1, lat + .1],
            'limits': {'maximum_spatial_rows_per_layer': MAX_ROWS, 'maximum_coordinates': MAX_COORDINATES,
                       'maximum_output_bytes': MAX_OUTPUT, 'HTTP_requests': 0},
            'implementation': identity(__file__), 'configuration': identity(config),
            'selection_code': {name: identity(repo / name) for name in (
                'forecast_download.py', 'scripts/nwm_retrospective_extract_point_zarr.py',
                'scripts/nwm_retrospective_extract_point_v12_comp.py',
                'scripts/origin_bundle_nwm.py', 'scripts/origin_bundle_nwm_remote.py')},
            'bootstrap_receipt': identity(bootstrap),
            'retrospective_receipts': {v: identity(meta / name) for v, name in names.items()},
            'hydrofabric': directory_snapshot(GDB),
            'numerical_source_audit': identity(RUNTIME / 'common_input_release_20261209_r01/independent_input_20261209_r01/hydrological_sources.r04/audit.json'),
            'study_source_versions': ['2.0', '2.1'],
            'source_adoption_authorized': False, 'fitting_authorized': False}


def coordinates_count(geometry):
    if isinstance(geometry, (int, float)):
        return 0
    if isinstance(geometry, (tuple, list)):
        if geometry and isinstance(geometry[0], (int, float)):
            return 1
        return sum(coordinates_count(x) for x in geometry)
    return 0


def validate_collection(collection, layer):
    from shapely.geometry import shape
    rows = collection['features']
    if not rows or len(rows) > MAX_ROWS:
        raise ValueError('Spatial query empty or exceeds row limit')
    ids = [int(x['properties']['ID']) for x in rows]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate ID field, rather than unique reach identity')
    if sum(coordinates_count(x['geometry']['coordinates']) for x in rows) > MAX_COORDINATES:
        raise ValueError('Spatial query exceeds coordinate limit')
    expected = 'MultiLineString' if layer == 'nwm_reaches_conus' else 'MultiPolygon'
    for row in rows:
        if row['geometry']['type'] != expected:
            raise ValueError('Invalid geometry/type')
        geometry = shape(row['geometry'])
        if geometry.geom_type != expected or geometry.is_empty or not geometry.is_valid:
            raise ValueError('Invalid geometry/type')
    if not set(IDS).issubset(ids):
        raise ValueError('Declared reaches absent from fixed spatial window; no search expansion')
    return rows


def local_endpoint_path(features, start=IDS[0], end=IDS[1]):
    """Undirected local endpoint connectivity only; no inferred flow direction."""
    graph, endpoints = {}, {}
    for row in features:
        rid = int(row['properties']['ID'])
        for line in row['geometry']['coordinates']:
            # Source vertices have 9 decimals; 8-decimal rounding is < 1.2 mm.
            a, b = [tuple(round(float(x), 8) for x in p[:2]) for p in (line[0], line[-1])]
            graph.setdefault(a, []).append((b, rid))
            graph.setdefault(b, []).append((a, rid))
            endpoints.setdefault(rid, set()).update((a, b))
    targets = endpoints[end]
    queue = deque((node, []) for node in sorted(endpoints[start]))
    seen = set(endpoints[start])
    while queue:
        node, path = queue.popleft()
        if node in targets:
            return {'status': 'LOCAL_UNDIRECTED_CONNECTION', 'intervening_reaches': path,
                    'endpoint_rounding_decimal_degrees': 8, 'flow_direction_established': False}
        for nxt, rid in sorted(graph.get(node, [])):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, path + [rid]))
    return {'status': 'NO_LOCAL_ENDPOINT_PATH', 'intervening_reaches': [],
            'endpoint_rounding_decimal_degrees': 8, 'flow_direction_established': False,
            'global_disconnection_established': False}


def summarize_geometry(reaches, catchments, lat, lon):
    from shapely.geometry import Point, shape
    from shapely.ops import transform
    from pyproj import Transformer
    validate_collection(reaches, 'nwm_reaches_conus')
    validate_collection(catchments, 'nwm_catchments_conus')
    # Deliberately separate WGS84 gauge from NAD83 source geometries.
    native_to_metric = Transformer.from_crs('EPSG:4269', 'EPSG:5070', always_xy=True)
    gauge_to_metric = Transformer.from_crs('EPSG:4326', 'EPSG:5070', always_xy=True)
    metric_to_wgs = Transformer.from_crs('EPSG:5070', 'EPSG:4326', always_xy=True)
    gauge = Point(*gauge_to_metric.transform(lon, lat))
    out = {}
    all_centroids = []
    for row in reaches['features']:
        rid = int(row['properties']['ID'])
        geometry = transform(native_to_metric.transform, shape(row['geometry']))
        all_centroids.append((float(geometry.centroid.distance(gauge)), rid))
        if rid in IDS:
            x, y = metric_to_wgs.transform(geometry.centroid.x, geometry.centroid.y)
            out[rid] = {'reach_id_field': rid, 'ogr_objectid': row['id'],
                        'reach_distance_m': geometry.distance(gauge),
                        'centroid_distance_m': geometry.centroid.distance(gauge),
                        'centroid_WGS84_lon_lat': [x, y], 'reach_length_m': geometry.length}
    for row in catchments['features']:
        rid = int(row['properties']['ID'])
        if rid not in IDS:
            continue
        geometry = transform(native_to_metric.transform, shape(row['geometry']))
        out[rid].update({'gauge_in_local_catchment': bool(geometry.covers(gauge)),
                        'local_catchment_distance_m': geometry.distance(gauge),
                        'local_catchment_area_km2': geometry.area / 1e6,
                        'upstream_drainage_area_km2': None})
    nearest_distance, nearest_id = min(all_centroids)
    return {'coordinate_policy': {'gauge': 'EPSG:4326', 'native': 'EPSG:4269',
                                  'metric': 'EPSG:5070', 'always_xy': True},
            'reaches': [out[x] for x in IDS],
            'local_candidate_count': len(all_centroids),
            'local_nearest_centroid_id': nearest_id,
            'local_nearest_centroid_distance_m': nearest_distance,
            'global_nearest_centroid_certified': False,
            'operational_id_has_a_strictly_closer_alternative': out[IDS[0]]['centroid_distance_m'] < out[IDS[1]]['centroid_distance_m'],
            'topology': local_endpoint_path(reaches['features'])}


def receipt_summary(plan, geometry):
    from pyproj import Geod
    bootstrap = small_json(checked(plan['bootstrap_receipt']))
    if bootstrap['feature_id'] != IDS[1] or bootstrap['feature_source'] != 'saved_data_pkl':
        raise ValueError('Operational receipt disagrees with declared bootstrap provenance')
    op = next(row for row in geometry['reaches'] if row['reach_id_field'] == IDS[1])
    lon, lat = op['centroid_WGS84_lon_lat']
    _, _, delta = Geod(ellps='WGS84').inv(lon, lat, bootstrap['saved_data_closest_lon'], bootstrap['saved_data_closest_lat'])
    versions = []
    if set(plan['retrospective_receipts']) != {'1.2', '2.0', '2.1', '3.0'}:
        raise ValueError('Require all four retained retrospective version receipts')
    for version, ref in plan['retrospective_receipts'].items():
        row = small_json(checked(ref))
        if row['version'] != version or row['selected_feature_id'] != IDS[0]:
            raise ValueError('Retrospective version/reach receipt disagrees')
        if row['target_latitude'] != plan['site']['lat'] or row['target_longitude'] != plan['site']['lon']:
            raise ValueError('Retrospective target coordinates disagree')
        has_coord = math.isfinite(row['selected_latitude']) and math.isfinite(row['selected_longitude'])
        versions.append({'version': version, 'selected_id': row['selected_feature_id'],
                         'selected_native_latitude': row['selected_latitude'] if has_coord else None,
                         'selected_native_longitude': row['selected_longitude'] if has_coord else None,
                         'native_coordinates_available': has_coord,
                         'native_selected_index': row['selected_feature_index'],
                         'version_specific_geometry_certified': False})
    numerical = small_json(checked(plan['numerical_source_audit']))
    origins = [row for row in numerical['compact_rows'] if row['source'] == 'nwm']
    if len(origins) != 51 or len({row['origin'] for row in origins}) != 51:
        raise ValueError('Require exactly the existing 51-origin audit')
    return {'operational_receipt_feature_id': bootstrap['feature_id'],
            'operational_receipt_source': bootstrap['feature_source'],
            'bootstrap_centroid_vs_v3_geometry_m': delta,
            'bootstrap_centroid_consistent_with_v3': delta < 1.0,
            'bootstrap_pickle_opened': False, 'scalar_archive_opened': False,
            'archive_spatial_identity': 'DECLARED_NOT_ENCODED_IN_SCALAR_ARCHIVE',
            'retrospective_receipts': versions,
            'origin_count': len(origins),
            'operational_version_counts': dict(Counter(r['operational_version_declared'] for r in origins)),
            'native_archive_reach_certified': False}


def query_gdb(plan):
    import pyogrio
    if directory_snapshot(plan['hydrofabric']['path']) != plan['hydrofabric']:
        raise ValueError('FileGDB component stats changed since fixed plan')
    collections, infos = {}, {}
    for layer in ('nwm_reaches_conus', 'nwm_catchments_conus'):
        info = pyogrio.read_info(plan['hydrofabric']['path'], layer=layer)
        if info['crs'] != 'EPSG:4269' or not info['capabilities']['fast_spatial_filter']:
            raise ValueError('Require declared CRS and indexed spatial filtering')
        frame = pyogrio.read_dataframe(plan['hydrofabric']['path'], layer=layer,
                                      bbox=tuple(plan['bbox_in_layer_EPSG4269_lon_lat']),
                                      max_features=MAX_ROWS + 1, fid_as_index=True)
        value = json.loads(frame.to_json())
        validate_collection(value, layer)
        collections[layer] = value
        infos[layer] = {'crs': info['crs'], 'driver': info['driver'], 'fields': info['fields'].tolist(),
                        'fid_column': info['fid_column'], 'native_feature_count': info['features'],
                        'returned_spatial_rows': len(value['features']),
                        'returned_geometry_sha256': hashlib.sha256(encoded(value)).hexdigest(),
                        'capabilities': info['capabilities']}
    if directory_snapshot(plan['hydrofabric']['path']) != plan['hydrofabric']:
        raise ValueError('FileGDB component stats changed during read-only query')
    return collections, infos


def run(plan_path, output):
    plan = small_json(plan_path)
    if plan['kind'] != 'nwm_reach_correspondence_plan_v1' or plan['limits'] != {
            'maximum_spatial_rows_per_layer': MAX_ROWS, 'maximum_coordinates': MAX_COORDINATES,
            'maximum_output_bytes': MAX_OUTPUT, 'HTTP_requests': 0}:
        raise ValueError('Unexpected plan/limits')
    if plan['source_adoption_authorized'] or plan['fitting_authorized']:
        raise ValueError('This audit never authorizes adoption/fitting')
    checked(plan['implementation']); checked(plan['configuration'])
    if identity(__file__) != plan['implementation']:
        raise ValueError('Executing implementation differs from plan')
    import yaml
    actual_site = yaml.safe_load(checked(plan['configuration']).read_text())['site']
    lat, lon = float(actual_site['lat']), float(actual_site['lon'])
    if plan['site'] != actual_site or plan['bbox_in_layer_EPSG4269_lon_lat'] != [lon - .1, lat - .1, lon + .1, lat + .1]:
        raise ValueError('Gauge/site/spatial window differs from bound configuration')
    if plan['hydrofabric']['path'] != str(GDB.resolve(strict=True)):
        raise ValueError('Only the retained named v3 hydrofabric is permitted')
    expected_code = {'forecast_download.py', 'scripts/nwm_retrospective_extract_point_zarr.py',
                     'scripts/nwm_retrospective_extract_point_v12_comp.py',
                     'scripts/origin_bundle_nwm.py', 'scripts/origin_bundle_nwm_remote.py'}
    if set(plan['selection_code']) != expected_code:
        raise ValueError('Selection code closure is incomplete')
    for ref in plan['selection_code'].values():
        checked(ref)
    collections, infos = query_gdb(plan)
    geo = summarize_geometry(collections['nwm_reaches_conus'], collections['nwm_catchments_conus'],
                             plan['site']['lat'], plan['site']['lon'])
    provenance = receipt_summary(plan, geo)
    report = {'kind': 'nwm_reach_correspondence_audit_v1',
              'recorded_utc': datetime.now(timezone.utc).isoformat(), 'plan': identity(plan_path),
              'status': ('HOLD_SPATIAL_MISMATCH_IN_RETAINED_V3_GEOMETRY'
                         if geo['operational_id_has_a_strictly_closer_alternative']
                         else 'HOLD_VERSION_SPECIFIC_SPATIAL_EVIDENCE'),
              'scope': 'Retained v3 geometry and retained selection receipts; not historical v2.0/v2.1 network certification',
              'geometry': geo, 'query': infos, 'provenance': provenance,
              'limitations': ['FileGDB is bound by component stats and extracted content hashes, not a full 5 GB content hash.',
                              'Local catchment area is not upstream drainage area.',
                              'Endpoint adjacency establishes neither flow direction nor upstream basin equivalence.',
                              'No v2.0/v2.1 RouteLink geometry, gauge crosswalk or upstream drainage area certified.',
                              'The scalar forecast archive does not encode its selected reach.'],
              'next_evidence': ['Version-specific RouteLink gauge/reach mapping and upstream drainage areas for both IDs.',
                                'Historical operational extraction provenance tying archive values to a native feature_id.',
                                'If confirmed mismatched, obtain correct-reach operational forecasts in a separately bounded acquisition; retain originals.'],
              'network_requests': 0, 'model_fits_started': 0, 'source_adopted': False,
              'accepted_common_input_release': False, 'article_changed': False,
              'reference_results_modified': False}
    pair_rows = []
    for layer, collection in collections.items():
        for row in collection['features']:
            if int(row['properties']['ID']) in IDS:
                pair_rows.append(dict(row, properties=dict(row['properties'], source_layer=layer)))
    pair = {'type': 'FeatureCollection', 'features': pair_rows,
            'crs': {'type': 'name', 'properties': {'name': 'urn:ogc:def:crs:EPSG::4269'}}}
    blobs = {'nwm_audit.r01.json': encoded(report), 'nwm_pair_geometry.r01.geojson': encoded(pair)}
    if sum(map(len, blobs.values())) > MAX_OUTPUT:
        raise ValueError('Output exceeds own retained-byte ceiling')
    output = Path(output)
    if any((output / name).exists() for name in blobs):
        raise ValueError('Refuse overwriting audit evidence')
    output.mkdir(parents=True, exist_ok=True)
    for name, data in blobs.items():
        with (output / name).open('xb') as handle:
            handle.write(data + b'\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--write-plan', type=Path)
    modes.add_argument('--plan', type=Path)
    parser.add_argument('--repo-root', type=Path)
    parser.add_argument('--output-root', type=Path)
    args = parser.parse_args()
    if args.write_plan:
        if not args.repo_root:
            parser.error('--write-plan requires --repo-root')
        value = make_plan(args.repo_root)
        with args.write_plan.open('xb') as handle:
            handle.write(encoded(value) + b'\n')
        print(json.dumps(identity(args.write_plan), sort_keys=True))
    else:
        if not args.output_root:
            parser.error('--plan requires --output-root')
        result = run(args.plan, args.output_root)
        print(json.dumps({'status': result['status'], 'geometry': result['geometry'],
                          'provenance': result['provenance']}, sort_keys=True))


if __name__ == '__main__':
    main()
