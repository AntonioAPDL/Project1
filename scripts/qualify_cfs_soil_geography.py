#!/usr/bin/env python3
"""Bounded official basin capture and offline CFS soil-cell geography.

Grid midpoint rectangles approximate spatial support. They are neither exact
model grid-cell areas nor model land masks, and overlap does not establish
that a soil series represents the upstream basin.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

import prepare_gdex_cfs_subset_probes as geometry

SITE = geometry.SITE
SITE_ID = 'USGS-11160500'
MAX_BYTES, MAX_REQUESTS = 3_000_000, 8
SOURCES = (
    {'id': 'basin_docs', 'url': 'https://api.water.usgs.gov/docs/nldi/basin/', 'max_bytes': 65536},
    {'id': 'site', 'url': 'https://api.water.usgs.gov/nldi/linked-data/nwissite/USGS-11160500?f=json', 'max_bytes': 32768},
    {'id': 'basin', 'url': 'https://api.water.usgs.gov/nldi/linked-data/nwissite/USGS-11160500/basin?f=json&splitCatchment=true&simplified=false',
     'max_bytes': 2_700_000},
)
UNSPLIT_BASIN = {'id': 'basin',
    'url': 'https://api.water.usgs.gov/nldi/linked-data/nwissite/USGS-11160500/basin?f=json&splitCatchment=false&simplified=false',
    'max_bytes': 2_700_000}
SIMPLIFIED_SPLIT_BASIN = {'id': 'basin',
    'url': 'https://api.water.usgs.gov/nldi/linked-data/nwissite/USGS-11160500/basin?f=json&splitCatchment=true&simplified=true',
    'max_bytes': 2_700_000}
CELLS = (
    {'id': 'early_original', 'dataset': 'd093001', 'latitude': 36.99911645928003, 'longitude': -122.1875},
    {'id': 'early_eastern_candidate', 'dataset': 'd093001', 'latitude': 36.99911645928003, 'longitude': -121.875},
    {'id': 'modern_original', 'dataset': 'd094001', 'latitude': 37.10391124, 'longitude': -122.113633},
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False, indent=2) + '\n').encode()


def identity(path):
    path = Path(path).resolve(); raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def verify(item):
    require(identity(item['path']) == item, 'evidence_identity_changed')


def immutable(path, value):
    path = Path(path); raw = canonical(value)
    if path.exists():
        require(path.read_bytes() == raw, 'immutable_output_changed')
    else:
        with path.open('xb') as stream:
            stream.write(raw)


def _state(path, value):
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_bytes(canonical(value)); temporary.replace(path)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, *unused):
        return None


def verify_capture_receipt(path):
    """Recompute cumulative costs across retained alternatives; never reset them."""
    record = json.loads(Path(path).read_bytes())
    require(record.get('kind') == 'bounded_official_USGS_geography_capture', 'capture_receipt_kind_mismatch')
    parent = {'requests': 0, 'observed_bytes': 0, 'charged_bytes': 0}
    if record.get('parent_capture'):
        verify(record['parent_capture'])
        parent = verify_capture_receipt(record['parent_capture']['path'])
    urls = {task['url']: task for task in (*SOURCES, UNSPLIT_BASIN, SIMPLIFIED_SPLIT_BASIN)}
    for row in record['records']:
        require(row['url'] in urls and row.get('max_bytes') == urls[row['url']]['max_bytes']
            and row.get('status') in ('complete', 'failed'), 'capture_record_scope_or_state_mismatch')
        for key in ('observed_bytes', 'charged_bytes'):
            require(type(row.get(key)) is int, 'capture_counter_type_invalid')
        verify(row['body'])
        require(0 <= row['observed_bytes'] <= row['charged_bytes'] <= row['max_bytes']
            and row['body']['bytes'] == row['observed_bytes'], 'capture_body_or_charge_mismatch')
    for key in ('requests', 'observed_bytes', 'charged_bytes'):
        new = len(record['records']) if key == 'requests' else sum(row[key] for row in record['records'])
        require(type(record.get(key)) is int and record[key] == parent[key] + new,
                'capture_cumulative_counter_reset_or_mismatch')
    require(record['requests'] <= MAX_REQUESTS and record['charged_bytes'] <= MAX_BYTES,
            'capture_cumulative_allowance_exceeded')
    return record


def capture_sources(runtime, opener=None, *, fallback_from=None, fallback_kind='unsplit_full'):
    """Three fixed public GETs; no automatic redirects, retries or credentials."""
    runtime = Path(runtime).resolve()
    require(any(part.endswith('_runtime') for part in runtime.parts[:-1]), 'separate_runtime_required')
    baseline = {'requests': 0, 'observed_bytes': 0, 'charged_bytes': 0}
    parent_identity, tasks = None, SOURCES
    if fallback_from is not None:
        require(fallback_kind in ('unsplit_full', 'split_simplified'), 'unsupported_geography_alternative')
        relative = ('geography_sources/capture_receipt.json' if fallback_kind == 'unsplit_full'
                    else 'geography_fallback_unsplit/capture_receipt.json')
        require(Path(fallback_from).resolve() == runtime / relative,
                'fallback_requires_original_geography_receipt')
        parent_identity = identity(fallback_from)
        parent = verify_capture_receipt(fallback_from)
        expected_requests, expected_records = (3, 3) if fallback_kind == 'unsplit_full' else (4, 1)
        require(parent.get('kind') == 'bounded_official_USGS_geography_capture'
            and parent.get('requests') == expected_requests and parent.get('stop_reason') is None
            and len(parent.get('records', [])) == expected_records
            and parent['records'][-1].get('id') == 'basin'
            and (fallback_kind != 'unsplit_full' or parent['records'][-1].get('status') == 'failed'),
            'fallback_parent_scope_mismatch')
        if parent.get('parent_capture'):
            verify(parent['parent_capture'])
        for row in parent['records']:
            verify(row['body'])
        baseline = {key: parent[key] for key in baseline}
        tasks = (UNSPLIT_BASIN if fallback_kind == 'unsplit_full' else SIMPLIFIED_SPLIT_BASIN,)
    output_name = ('geography_fallback_unsplit' if fallback_kind == 'unsplit_full'
                   else 'geography_alternative_split_simplified')
    output = runtime / (output_name if parent_identity else 'geography_sources')
    output.mkdir()
    sources = [identity(__file__), identity(geometry.__file__)]
    for item in sources:
        destination = output / Path(item['path']).name
        destination.write_bytes(Path(item['path']).read_bytes())
    immutable(output / 'source_freeze.json', sources)
    state = {'kind': 'bounded_official_USGS_geography_capture', 'started_at_utc': datetime.now(timezone.utc).isoformat(),
        'limits': {'source_body_bytes': MAX_BYTES, 'requests': MAX_REQUESTS, 'workers': 1, 'retries': 0, 'timeout_seconds': 30},
        'source_freeze': identity(output / 'source_freeze.json'), **baseline,
        'parent_capture': parent_identity, 'prior_counts': baseline.copy(),
        'records': [], 'stop_reason': None,
        'credential_reads': 0, 'weather_downloads': 0, 'source_adopted': False}
    wire = opener or build_opener(NoRedirect()).open
    for task in tasks:
        require(state['requests'] < MAX_REQUESTS and state['charged_bytes'] + task['max_bytes'] <= MAX_BYTES,
                'geography_capture_allowance_exhausted')
        row = {**task, 'status': 'inflight', 'reserved_bytes': task['max_bytes']}
        state['requests'] += 1; state['records'].append(row)
        _state(output / 'capture_state.json', state)
        raw, observed, reading, status, headers, error = b'', 0, False, None, {}, None
        chunks, cancelled, wire_pending = [], False, True
        try:
            try:
                response = wire(Request(task['url'], headers={'Accept-Encoding': 'identity',
                    'Accept': 'application/geo+json,application/json,text/html',
                    'User-Agent': 'UCSC-CFS-geography-qualification/1.0'}), timeout=30)
            except HTTPError as caught:
                response = caught
            wire_pending = False
            with response:
                status = response.status
                headers = {name: response.headers.get(name) for name in
                    ('Content-Length', 'Content-Type', 'Content-Encoding', 'Location', 'ETag', 'Last-Modified', 'Date', 'Retry-After')}
                require(headers['Content-Encoding'] in (None, '', 'identity'), 'encoded_geography_response_refused')
                if status in (301, 302, 303, 307, 308, 429):
                    raise ValueError('redirect_or_rate_limit_stop')
                declared = headers['Content-Length']
                require(declared is None or str(declared).isdecimal(), 'invalid_response_length')
                limit = task['max_bytes'] if status == 200 else min(task['max_bytes'], 32768)
                require(declared is None or int(declared) <= limit, 'declared_geography_body_exceeds_cap')
                goal = limit if declared is None else int(declared)
                while observed < goal:
                    reading = True
                    chunk = response.read(min(65536, goal - observed))
                    if not chunk:
                        reading = False; break
                    require(isinstance(chunk, bytes) and len(chunk) <= goal - observed, 'reader_bound_refused')
                    chunks.append(chunk); observed += len(chunk); reading = False
                raw = b''.join(chunks)
                require((declared is None and observed < limit) or (declared is not None and observed == int(declared)),
                        'truncated_or_cap_limited_geography_response')
                require(status == 200, 'HTTP_response_unavailable')
        except BaseException as caught:
            cancelled = isinstance(caught, (KeyboardInterrupt, SystemExit))
            reading = reading or wire_pending
            error = type(caught).__name__ + ':' + (str(caught) if isinstance(caught, ValueError) else 'bounded_request_failed')
        raw = b''.join(chunks)
        target = output / (task['id'] + '.response')
        target.write_bytes(raw)
        charged = task['max_bytes'] if reading else observed
        row.update(status='complete' if error is None else 'failed', http_status=status,
            headers=headers, error=error, observed_bytes=observed, charged_bytes=charged, body=identity(target))
        state['observed_bytes'] += observed; state['charged_bytes'] += charged
        _state(output / 'capture_state.json', state)
        if status == 429:
            state['stop_reason'] = 'official_USGS_host_HTTP429'; break
        if cancelled:
            state['stop_reason'] = 'geography_capture_interrupted'; break
    state['complete'] = len(state['records']) == len(tasks) and all(r['status'] == 'complete' for r in state['records'])
    state.update({ 'new_' + key: state[key] - baseline[key] for key in baseline })
    for item in sources:
        verify(item)
    _state(output / 'capture_state.json', state)
    immutable(output / 'capture_receipt.json', state)
    return output / 'capture_receipt.json'


def midpoint_footprint(cell):
    """Return latitude/longitude midpoint support, explicitly an approximation."""
    from shapely.geometry import box
    spec = geometry.DATASETS[cell['dataset']]
    latitudes = sorted(geometry.gaussian_latitudes(spec['ny']))
    index = min(range(len(latitudes)), key=lambda i: abs(latitudes[i] - cell['latitude']))
    require(0 < index < len(latitudes)-1 and abs(latitudes[index] - cell['latitude']) < 2e-5,
            'cell_not_on_declared_Gaussian_latitude')
    step = 360. / spec['nx']
    lon_index = round((cell['longitude'] % 360.) / step) % spec['nx']
    longitude = (lon_index * step + 180.) % 360. - 180.
    require(abs(longitude - cell['longitude']) < 2e-5, 'cell_not_on_declared_native_longitude')
    bounds = (longitude-step/2, (latitudes[index-1]+latitudes[index])/2,
              longitude+step/2, (latitudes[index]+latitudes[index+1])/2)
    return box(*bounds), {'bounds_west_south_east_north': list(bounds),
        'analytic_grid_center': [longitude, latitudes[index]], 'nx': spec['nx'], 'ny': spec['ny'],
        'method': 'adjacent_Gaussian_latitude_and_cyclic_longitude_midpoints',
        'exact_model_cell_area': False, 'native_land_status': 'UNKNOWN'}


def area_km2(shape):
    from pyproj import Geod
    from shapely.geometry.polygon import orient
    if shape.is_empty:
        return 0.
    if shape.geom_type == 'Polygon':
        return abs(Geod(ellps='WGS84').geometry_area_perimeter(orient(shape, sign=1))[0]) / 1e6
    if shape.geom_type in ('MultiPolygon', 'GeometryCollection'):
        return sum(area_km2(part) for part in shape.geoms if part.geom_type in ('Polygon', 'MultiPolygon'))
    return 0.


def assess(basin_payload, site_payload):
    from pyproj import Geod, Transformer
    from shapely.geometry import Point, shape
    from shapely.ops import transform
    require(basin_payload.get('type') == 'FeatureCollection' and len(basin_payload.get('features', [])) == 1,
            'one_official_basin_feature_required')
    basin = shape(basin_payload['features'][0]['geometry'])
    require(basin.geom_type in ('Polygon', 'MultiPolygon') and basin.is_valid and not basin.is_empty,
            'invalid_basin_geometry_no_automatic_repair')
    require(-124 < basin.bounds[0] < basin.bounds[2] < -120 and 35 < basin.bounds[1] < basin.bounds[3] < 40,
            'basin_coordinates_do_not_match_California_CRS84')
    require(site_payload.get('type') == 'FeatureCollection' and len(site_payload.get('features', [])) == 1,
            'one_official_site_feature_required')
    feature = site_payload['features'][0]
    require(feature.get('properties', {}).get('identifier') == SITE_ID, 'official_station_identity_mismatch')
    site_feature = shape(feature['geometry'])
    require(site_feature.geom_type == 'Point', 'official_site_point_required')
    geod = Geod(ellps='WGS84')
    reference = Point(SITE[1], SITE[0]); basin_area = area_km2(basin)
    require(basin_area > 0, 'basin_area_not_positive')
    projection = Transformer.from_crs('EPSG:4326', '+proj=laea +lat_0=37.0443931 +lon_0=-122.072464 +datum=WGS84 +units=m', always_xy=True).transform
    projected_basin = transform(projection, basin)
    results = []
    for cell in CELLS:
        center = Point(cell['longitude'], cell['latitude'])
        footprint, description = midpoint_footprint(cell)
        overlap = footprint.intersection(basin)
        overlap_area, footprint_area = area_km2(overlap), area_km2(footprint)
        distance = geod.inv(SITE[1], SITE[0], cell['longitude'], cell['latitude'])[2] / 1000
        results.append({**cell, 'distance_from_gauge_km_WGS84': distance,
            'center_inside_or_on_basin': basin.covers(center),
            'center_distance_to_basin_km_LAEA': transform(projection, center).distance(projected_basin) / 1000,
            'approximate_footprint': description, 'approximate_footprint_km2': footprint_area,
            'approximate_basin_overlap_km2': overlap_area,
            'fraction_of_upstream_basin_in_approximate_footprint': overlap_area / basin_area,
            'fraction_of_approximate_footprint_in_upstream_basin': overlap_area / footprint_area,
            'basin_overlap_evidence_available': True, 'native_land_status': 'UNKNOWN',
            'geographic_suitability_approved': False})
    return {'kind': 'CFS_soil_cell_official_basin_geography', 'geography_analysis_complete': True,
        'basin_geometry_qualified': True, 'station': SITE_ID, 'reference_point_lat_lon': list(SITE),
        'official_site_point_lon_lat': list(site_feature.coords[0]),
        'site_feature_distance_from_reference_m': geod.inv(SITE[1], SITE[0], site_feature.x, site_feature.y)[2],
        'reference_point_inside_or_on_basin': basin.covers(reference), 'basin_area_km2_WGS84': basin_area,
        'cells': results, 'geographic_suitability_approved': False, 'candidate_adoption_authorized': False,
        'native_land_status': 'UNKNOWN', 'source_adopted': False, 'model_fits_started': 0,
        'limitations': ['NLDI current NHDPlusV2 upstream polygon; not a historical basin edition',
            'Gaussian midpoint rectangles approximate Voronoi support; not exact model cell area',
            'Basin overlap alone does not establish representativeness or model land status']}


def map_geography(basin_payload, report, destination):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from shapely.geometry import shape
    basin = shape(basin_payload['features'][0]['geometry'])
    fig, ax = plt.subplots(figsize=(10, 8))
    polygons = [basin] if basin.geom_type == 'Polygon' else list(basin.geoms)
    for index, polygon in enumerate(polygons):
        ax.fill(*polygon.exterior.xy, facecolor='#c6dae7', edgecolor='#285a73', alpha=.7,
                label='USGS upstream basin' if index == 0 else None)
        for ring in polygon.interiors:
            ax.fill(*ring.xy, color='white')
    colors = {'early_original': '#b35b32', 'early_eastern_candidate': '#9c288f', 'modern_original': '#2b7a45'}
    labels = {'early_original': 'Early original (masked in probe)',
              'early_eastern_candidate': 'Early eastern candidate', 'modern_original': 'Modern original'}
    for cell in report['cells']:
        footprint, _ = midpoint_footprint(cell)
        color = colors[cell['id']]
        ax.plot(*footprint.exterior.xy, '--', color=color, linewidth=1.6)
        ax.scatter(cell['longitude'], cell['latitude'], color=color, marker='o', s=55, label=labels[cell['id']])
        ax.annotate(f"{100*cell['fraction_of_upstream_basin_in_approximate_footprint']:.1f}% of basin",
            (cell['longitude'], cell['latitude']), xytext=(5, 8), textcoords='offset points', color=color)
    ax.scatter(SITE[1], SITE[0], marker='*', s=150, color='black', label='USGS11160500 gauge', zorder=5)
    ax.set(xlabel='Longitude (degrees east)', ylabel='Latitude (degrees north)',
        title='San Lorenzo River upstream basin and CFS soil sampling cells')
    ax.set_aspect(1/math.cos(math.radians(SITE[0]))); ax.grid(alpha=.25)
    ax.legend(loc='upper right', fontsize=8)
    fig.text(.1, .02, 'Dashed rectangles: approximate Gaussian midpoint support, not exact model areas or land masks.\nNo sampling-cell change or source adoption is approved by this geographic analysis.', fontsize=8)
    fig.tight_layout(rect=(0, .06, 1, 1)); fig.savefig(destination, dpi=180); plt.close(fig)


def report_from_capture(receipt_path, output):
    receipt_path, output = Path(receipt_path), Path(output)
    receipt = verify_capture_receipt(receipt_path)
    def rows(record):
        earlier = []
        if record.get('parent_capture'):
            verify(record['parent_capture'])
            earlier = rows(json.loads(Path(record['parent_capture']['path']).read_bytes()))
        return earlier + record['records']
    all_rows = rows(receipt)
    selected = {row['id']: row for row in all_rows if row['status'] == 'complete'}
    for name in ('site', 'basin'):
        require(name in selected and selected[name]['status'] == 'complete', 'official_basin_or_site_unavailable')
        verify(selected[name]['body'])
    basin = json.loads(Path(selected['basin']['body']['path']).read_bytes())
    site = json.loads(Path(selected['site']['body']['path']).read_bytes())
    report = assess(basin, site)
    report['official_source_capture'] = identity(receipt_path)
    report['official_source_urls'] = {name: selected[name]['url'] for name in ('site', 'basin')}
    split = 'splitCatchment=true' in selected['basin']['url']
    report['exact_gauge_split_basin_available'] = split
    report['basin_geometry_simplified'] = 'simplified=true' in selected['basin']['url']
    report['basin_boundary_definition'] = ('upstream_NHDPlusV2_with_local_catchment_split' if split
        else 'upstream_NHDPlusV2_with_whole_local_catchment_included')
    if not split:
        report['limitations'].append('Split-basin service failed; documented unsplit boundary includes the whole local catchment and can include land downstream of the gauge')
    if report['basin_geometry_simplified']:
        report['limitations'].append('Gauge-specific split boundary is simplified for display; compare available unsplit full-resolution geometry')
    report['boundary_definition_comparisons'] = []
    for row in all_rows:
        if row['id'] == 'basin' and row['status'] == 'complete':
            verify(row['body'])
            comparison = assess(json.loads(Path(row['body']['path']).read_bytes()), site)
            report['boundary_definition_comparisons'].append({'url': row['url'], 'body': row['body'],
                'area_km2': comparison['basin_area_km2_WGS84'],
                'cell_overlap_fractions_of_basin': {x['id']: x['fraction_of_upstream_basin_in_approximate_footprint'] for x in comparison['cells']}})
    immutable(output, report)
    map_geography(basin, report, output.with_suffix('.png'))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--capture', action='store_true')
    parser.add_argument('--receipt', type=Path,
        help='Reproduce offline from a named retained capture/alternative receipt')
    args = parser.parse_args(argv)
    require(not (args.capture and args.receipt), 'capture_and_retained_receipt_are_exclusive')
    require(any(part.endswith('_runtime') for part in args.runtime.resolve().parts[:-1]), 'separate_runtime_required')
    receipt = (capture_sources(args.runtime) if args.capture else args.receipt
               or args.runtime / 'geography_sources/capture_receipt.json')
    output = args.runtime / 'soil_geography.r01.json'
    report = report_from_capture(receipt, output)
    print(json.dumps({'report': identity(output), 'cells': report['cells'], 'source_adopted': False}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
