#!/usr/bin/env python3
"""Offline fixed-cell GloFAS geographic screening; routing remains unqualified.

Reuse qualified numerical proofs and small extraction/USGS geometry metadata.
No discharge arrays, native GRIB fields, pickle archives, or network are read.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
STAGE = RUNTIME/'common_input_release_20261209_r01/source_correspondence_20261209_r01'
CELL = (37.05, -122.05)
GAUGE = (37.0443931, -122.072464)
MAX_READ_BYTES = 2*1024**2
MAX_OUTPUT_BYTES = 128*1024
FLAGS = dict(network_requests=0, native_GRIB_fields_redecoded=False,
    native_archive_unpickled=False, source_adopted=False, cell_changed=False,
    selection_uses_forecast_scores=False, model_fits_started=0,
    article_changed=False, reference_results_modified=False,
    accepted_common_input_release=False)
MAPPING_GUIDE = 'https://confluence.ecmwf.int/spaces/CEMS/pages/242067529/Mapping+locations+onto+CEMS-Flood+river+networks'
AUXILIARY_GUIDE = 'https://confluence.ecmwf.int/spaces/CEMS/pages/242067380/Auxiliary+Data'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256((json.dumps(value, sort_keys=True, separators=(',', ':'),
        allow_nan=False)+'\n').encode()).hexdigest()


def check_geometry_digest(raw, expected):
    # The original USGS wrapper used indented JSON; subsequent sensitivity
    # wrappers used compact JSON. Both encodings are frozen in retained sources.
    encodings = {'compact_json_newline': digest(raw),
        'indented_json_newline': hashlib.sha256((json.dumps(raw, sort_keys=True,
            indent=2, allow_nan=False)+'\n').encode()).hexdigest()}
    matches = [name for name, value in encodings.items() if value == expected]
    require(len(matches) == 1, 'Basin geometry digest differs')
    return matches[0]


def identity(path, expected=None):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Evidence must be an existing regular non-symlink file')
    require(path.stat().st_size <= MAX_READ_BYTES, 'Metadata exceeds finite read allowance')
    data = path.read_bytes()
    result = dict(path=str(path.resolve()), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    if expected:
        require(result['sha256'] == expected['sha256'] and
            ('bytes' not in expected or result['bytes'] == expected['bytes']), 'Evidence identity differs')
    return result


class Evidence:
    def __init__(self):
        self.refs = {}

    def document(self, path, expected=None):
        ref = identity(path, expected)
        data = json.loads(Path(ref['path']).read_text())
        require(identity(path) == ref, 'Evidence changed while reading')
        self.refs[ref['path']] = ref
        return data, ref

    def bind(self, path, expected=None):
        ref = identity(path, expected)
        self.refs[ref['path']] = ref
        return ref


def coordinate(value, latitude=False):
    require(type(value) in (int, float) and math.isfinite(value), 'Coordinate must be a finite number')
    require(-90 <= value <= 90 if latitude else -180 <= value <= 360, 'Coordinate outside supported range')
    return float(value) if latitude else (float(value)+180)%360-180


def check_fixed_cell(cell):
    lat = coordinate(cell['cell_lat'], latitude=True)
    lon = coordinate(cell['cell_lon_m180_180'])
    target = coordinate(cell['target_lat'], True), coordinate(cell['target_lon'])
    require(all(abs(a-b) < 1e-9 for a, b in zip((lat, lon), CELL)), 'Fixed cell differs from prior selection')
    require(all(abs(a-b) < 1e-9 for a, b in zip(target, GAUGE)), 'Gauge target differs')
    if 'cell_lon_0_360' in cell:
        require(abs(coordinate(cell['cell_lon_0_360'])-lon) < 1e-9, 'Longitude conventions disagree')
    return dict(latitude=lat, longitude=lon)


def grid_from_header(header, cell):
    """Recompute coordinates from cropped-grid scan metadata, not global IDs."""
    check_fixed_cell(cell)
    require(header['iScansNegatively'] == 0 and header['jScansPositively'] == 0 and
        header['jPointsAreConsecutive'] == 0, 'Unsupported native grid scan')
    di, dj = header['iDirectionIncrementInDegrees'], header['jDirectionIncrementInDegrees']
    require(type(di) in (int, float) and type(dj) in (int, float) and
        abs(di-.1) < 1e-12 and abs(dj-.1) < 1e-12, 'Native grid resolution is not fixed 0.1 degree')
    i, j = cell['lon_i'], cell['lat_i']
    require(type(i) is int and type(j) is int and 0 <= i < header['Ni'] and 0 <= j < header['Nj'],
        'Cropped-grid cell indices outside native grid')
    lat = header['latitudeOfFirstGridPointInDegrees']-j*dj
    lon = coordinate(header['longitudeOfFirstGridPointInDegrees']+i*di)
    require(abs(lat-CELL[0]) < 1e-9 and abs(lon-CELL[1]) < 1e-9,
        'Native scan/index mapping does not produce fixed cell')
    return dict(latitude=lat, longitude=lon, latitude_increment_degrees=dj,
        longitude_increment_degrees=di, cropped_lat_index=j, cropped_lon_index=i,
        crop_shape=[header['Nj'], header['Ni']])


def geographic_screen(payload, cell=CELL, gauge=GAUGE, spacing=.1):
    """Calculate contextual intersections, without treating pixels as catchments."""
    from pyproj import CRS, Geod, Transformer
    from shapely.geometry import Point, box, shape
    from shapely.ops import transform
    require(payload.get('crs') == 'EPSG:4326', 'Basin must explicitly use WGS84 coordinates')
    require(payload.get('gauge_id') == 'USGS-11160500' and
        payload.get('gauge_coordinates_lon_lat') == list(reversed(gauge)), 'Basin/gauge association differs')
    raw = payload['geometry']
    geometry_encoding = check_geometry_digest(raw, payload['geometry_sha256'])
    geometry = shape(raw)
    require(geometry.geom_type in ('Polygon', 'MultiPolygon') and geometry.is_valid and
        not geometry.is_empty and not geometry.has_z, 'Invalid basin geometry; no repair authorized')
    west, south, east, north = geometry.bounds
    require(all(math.isfinite(v) for v in geometry.bounds) and
        -180 <= west < east <= 180 and -85 < south < north < 85 and east-west < 2 and north-south < 2,
        'Geometry is outside bounded local geographic scope')
    require(type(spacing) in (int, float) and spacing == .1, 'Only frozen 0.1-degree support is authorized')
    lat, lon = coordinate(cell[0], True), coordinate(cell[1])
    bounds = [lon-spacing/2, lat-spacing/2, lon+spacing/2, lat+spacing/2]
    footprint = box(*bounds)
    projection = '+proj=laea +lat_0={} +lon_0={} +datum=WGS84 +units=m +no_defs'.format(*gauge)
    forward = Transformer.from_crs('EPSG:4326', CRS.from_proj4(projection), always_xy=True)
    basin = transform(forward.transform, geometry)
    pixel = transform(forward.transform, footprint)
    overlap = basin.intersection(pixel)
    require(basin.area > 0 and pixel.area > 0 and
        0 <= overlap.area <= min(basin.area, pixel.area)*(1+1e-12), 'Invalid intersection area')
    geod = Geod(ellps='WGS84')
    _, _, distance = geod.inv(gauge[1], gauge[0], lon, lat)
    polygons = [geometry] if geometry.geom_type == 'Polygon' else geometry.geoms
    geod_area = 0.
    for polygon in polygons:
        xs, ys = polygon.exterior.xy
        outer, _ = geod.polygon_area_perimeter(xs, ys)
        holes = sum(abs(geod.polygon_area_perimeter(*ring.xy)[0]) for ring in polygon.interiors)
        geod_area += abs(outer)-holes
    return dict(definition=payload['definition'], geometry_sha256=payload['geometry_sha256'],
        retained_geometry_digest_encoding=geometry_encoding,
        geometry_type=geometry.geom_type, exact_gauge_specific_boundary=False,
        input_claims_exact_boundary=payload.get('exact_gauge_specific_boundary') is True,
        interpretation='CONTEXTUAL_SCREENING_ONLY_NO_ROUTING_OR_UPSTREAM_AREA_CERTIFICATE',
        projection=projection, contextual_basin_LAEA_area_km2=basin.area/1e6,
        contextual_basin_geodesic_area_km2=geod_area/1e6,
        nominal_pixel_bounds_lonlat=bounds, nominal_pixel_LAEA_area_km2=pixel.area/1e6,
        overlap_area_km2=overlap.area/1e6, contextual_basin_overlap_fraction=overlap.area/basin.area,
        nominal_pixel_overlap_fraction=overlap.area/pixel.area,
        fixed_cell_center_inside_context=geometry.covers(Point(lon, lat)),
        gauge_inside_nominal_pixel=footprint.covers(Point(gauge[1], gauge[0])),
        gauge_inside_context=geometry.covers(Point(gauge[1], gauge[0])),
        fixed_cell_distance_to_context_m=basin.distance(transform(forward.transform, Point(lon, lat))),
        ellipsoidal_distance_cell_to_gauge_km=distance/1000,
        nominal_pixel_area_is_upstream_area=False,
        area_method='gauge_centered_LAEA_straight_projected_polygon_edges_approximate_geographic_footprint',
        production_weights_authorized=False)


def summarize_origins(report, proofs):
    require(report['status'] == 'NUMERICAL_SUPPORT_VERIFIED_SOURCE_ELIGIBILITY_HELD' and
        report['origins'] == 51 and report['GloFAS_member_days_verified'] == 72828 and
        report['source_adopted'] is False and report['network_requests'] == 0, 'Parent numerical proof is not qualified')
    rows = [r for r in report['rows'] if r['source_id'] == 'glofas_discharge']
    require(len(rows) == 51 and len({r['origin'] for r in rows}) == 51, 'Missing or duplicate GloFAS origin')
    grids, records = [], []
    for row in rows:
        support = row['native_support']
        proof_key = support['independent_native_proof']['path']
        require(proof_key in proofs, 'Native proof missing')
        proof = proofs[proof_key]
        require(proof['passed'] is True and proof['network_access_used'] is False and
            proof['model_fitting_executed'] is False, 'Independent native proof not qualified')
        check_fixed_cell(proof['global_cell'])
        check_fixed_cell(support['fixed_grid_cell'])
        native = [v for v in proof['origins'] if v['origin'] == row['origin']]
        require(len(native) == 1 and native[0]['passed'] is True and
            native[0]['compared_member_days'] == 1428 and support['verified_member_days'] == 1428 and
            support['complete_UTC_interval_support'] is True, 'Native origin proof mismatch')
        grid = grid_from_header(native[0]['native_first_header'], proof['global_cell'])
        grids.append(grid)
        require(support['spatial_mapping'] == 'PRIOR_NATIVE_FIXED_CELL_MAPPING_VERIFIED' and
            support['basin_representativeness_certified'] is False, 'Parent spatial scope changed')
        declared = support['version']['declared']
        require(declared in ('2.2', '3.1', '3.2', '3.3', '3.4'), 'Unexpected declared forecast version')
        records.append(dict(origin=row['origin'], operational_version_declared=declared,
            history_component=support['history']['component_id'], fixed_latitude=CELL[0],
            fixed_longitude=CELL[1], crop_shape=grid['crop_shape'],
            native_fixed_grid_mapping='PASS_REUSED_QUALIFIED_PROOF',
            numerical_member_days=1428, exact_operational_numerical_edition='UNKNOWN',
            routed_catchment_correspondence='UNKNOWN', source_eligible=False))
    return dict(origins=51, member_days=72828, origins_by_declared_forecast_version=dict(Counter(
        r['operational_version_declared'] for r in records)),
        origins_by_history_component=dict(Counter(r['history_component'] for r in records)),
        cropped_indices_are_not_global_cell_identifiers=True, rows=records)


def audit(repository=ROOT, runtime=RUNTIME):
    repository, runtime = Path(repository).resolve(), Path(runtime).resolve()
    evidence = Evidence()
    parent_path = runtime/'common_input_release_20261209_r01/independent_input_20261209_r01/hydrological_sources.r04/audit.json'
    report, parent_ref = evidence.document(parent_path,
        dict(bytes=859926, sha256='8ecb97d5e1592f25965ebf41bc4e38fd877da8bda2a8ef3687c2701fd9460bc8'))
    proofs = {}
    for row in report['rows']:
        if row['source_id'] == 'glofas_discharge':
            ref = row['native_support']['independent_native_proof']
            if ref['path'] not in proofs:
                proofs[ref['path']], _ = evidence.document(ref['path'], ref)
    origin_summary = summarize_origins(report, proofs)
    history = []
    registration, _ = evidence.document(report['history_registration']['path'], report['history_registration'])
    for name in ('glofas_v21', 'glofas_v31'):
        sources = registration['components'][name]['sources']
        refs = [r for r in sources if r['path'].endswith('.meta.json')]
        require(len(refs) == 1, 'Historical extraction metadata ambiguous')
        meta, meta_ref = evidence.document(refs[0]['path'], refs[0])
        check_fixed_cell(meta)
        require(meta['variable'] == 'dis24' and meta['cell_policy'] == 'nearest_valid',
            'Historical extraction variable or prior selection changed')
        history.append(dict(component=name, extraction_metadata=meta_ref,
            fixed_cell=check_fixed_cell(meta), crop_indices=[meta['cell_lat_index'], meta['cell_lon_index']],
            fixed_cell_extraction_metadata='PASS', independent_native_historical_grid='NOT_RECHECKED',
            routing_or_catchment_identity='UNKNOWN'))
    anchor, _ = evidence.document(repository/'docs/model_audit/cfs_upstream_execution_20261208.json')
    context_ref = anchor['evidence']['basin_evidence.r03.json']
    context, _ = evidence.document(context_ref['path'], context_ref)
    evidence.bind(context['raw_body']['path'], context['raw_body'])
    site, _ = evidence.document(context['site']['path'], context['site'])
    require(len(site['features']) == 1 and site['features'][0]['properties']['identifier'] == 'USGS-11160500' and
        site['features'][0]['geometry']['coordinates'] == list(reversed(GAUGE)), 'Retained gauge metadata differs')
    sensitivity_ref = anchor['evidence']['boundary_sensitivity.r01.json']
    sensitivity, _ = evidence.document(sensitivity_ref['path'], sensitivity_ref)
    geometries = [('unchanged_unsplit_context', context)]
    for name in ('whole_local_removed', 'unqualified_local_replacement'):
        ref = sensitivity['variants'][name]['payload']
        variant, _ = evidence.document(ref['path'], ref)
        require(variant['derived_from'][0] == context_ref, 'Boundary sensitivity has different contextual ancestor')
        geometries.append((name, variant))
    screens = [dict(case=name, **geographic_screen(payload)) for name, payload in geometries]
    evidence.bind(Path(__file__))
    refs = list(evidence.refs.values())
    for ref in refs:
        require(identity(ref['path'], ref) == ref, 'Evidence changed during audit')
    import pyproj, shapely
    return dict(kind='glofas_fixed_spatial_correspondence_audit_v1', schema_version=1,
        status='GEOGRAPHIC_SCREENING_VERIFIED_ROUTED_CATCHMENT_CORRESPONDENCE_HELD',
        recorded_at_utc=datetime.now(timezone.utc).isoformat(), parent_numerical_audit=parent_ref,
        gauge=dict(identifier='USGS-11160500', latitude=GAUGE[0], longitude=GAUGE[1],
            source=site['features'][0]['properties']['uri']),
        fixed_cell=dict(latitude=CELL[0], longitude=CELL[1], selection_preserved=True),
        origin_support=origin_summary, historical_extraction_metadata=history, geographic_screens=screens,
        contextual_basin_overlap_fraction_range=[min(r['contextual_basin_overlap_fraction'] for r in screens),
            max(r['contextual_basin_overlap_fraction'] for r in screens)],
        physical_requirements=dict(river_channel_identity='UNKNOWN', GloFAS_upstream_area_km2=None,
            gauge_official_drainage_area_km2=None, drainage_area_ratio=None,
            model_upstream_catchment_geometry='UNKNOWN', version_matched_LDD='NOT_RETAINED_IN_REVIEWED_EVIDENCE',
            historical_edition_certificate='UNKNOWN', publication_by_each_cutoff='UNKNOWN'),
        official_documentation=dict(mapping_protocol=MAPPING_GUIDE, version_specific_auxiliary_maps=AUXILIARY_GUIDE,
            accessed_utc_date='2026-12-10', status='PRIMARY_DOCUMENTATION_REVIEW_NOT_A_NATIVE_DATA_CERTIFICATE',
            published_pre_2023_07_26_candidates=['glofas_upArea.nc', 'ldd_glofas.nc'],
            candidate_published_version_scope='GloFAS 1.0 through 3.4; exact native edition still to verify'),
        gauge_area_web_review=dict(source_url='https://waterdata.usgs.gov/monitoring-location/USGS-11160500/',
            accessed_utc_date='2026-12-10', published_square_miles=106,
            converted_km2=106*2.589988110336, conversion='international_mile_1609.344_m_squared',
            coordinate_accuracy_published='plus_or_minus_5_arcseconds',
            qualification='CURRENT_PRIMARY_WEB_METADATA_REVIEW_ONLY_NO_LOCAL_CAPTURE_OR_ASOF_CERTIFICATE',
            contextual_area_relative_difference=(screens[0]['contextual_basin_LAEA_area_km2']/(106*2.589988110336)-1),
            drainage_area_ratio_against_GloFAS=None),
        next_steps=[
            'Qualify the official pre-2023-07-26 upstream-area and LDD static products, including exact coordinate support, units, missing values and numerical identity; do not substitute v4 maps.',
            'Obtain gauge drainage-area metadata and an independent channel/network overlay; compare the frozen cell upstream area with the gauge area without selecting on forecast scores.',
            'Use LDD and upstream-area topology to establish whether the frozen cell drains the same river/basin; flag true mismatch explicitly before any new cell proposal.',
            'Retain separate historical numerical-edition and as-of publication requirements; geographic support does not certify either.',
            'No source adoption or replacement fits are authorized by this screening report.'],
        runtime_dependencies=dict(pyproj=pyproj.__version__, shapely=shapely.__version__),
        evidence_bindings=sorted(refs, key=lambda r: r['path']), **FLAGS)


def write_report(report, output, stage=STAGE):
    output, stage = Path(output).absolute(), Path(stage).absolute()
    require(output.parent.resolve() == stage and output.name.startswith('glofas_') and
        stage.is_dir() and not stage.is_symlink() and not output.parent.is_symlink(),
        'Report requires a new direct glofas_ file in declared stage')
    require(not output.exists() and not output.is_symlink(), 'Existing output cannot be replaced')
    data = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    require(len(data) <= MAX_OUTPUT_BYTES, 'Report exceeds finite 128 KiB retained limit')
    with output.open('xb') as handle:
        handle.write(data)
    return identity(output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository-root', type=Path, default=ROOT)
    parser.add_argument('--runtime-root', type=Path, default=RUNTIME)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    report = audit(args.repository_root, args.runtime_root)
    output = write_report(report, args.output)
    print(json.dumps(dict(status=report['status'], output=output, **FLAGS), sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
