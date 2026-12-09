#!/usr/bin/env python3
"""Offline physical-support assessment for the three already registered CFS points.

Finite SOILW is not a LAND mask. Native surface height is descriptive model
terrain, not a gauge or basin elevation. This assessment cannot establish
predictive usefulness, historical publication or complete historical support.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import cfs_fixed_spatial as fixed
import cfs_upstream_spatial as upstream
import cfs_upstream_basin as basin_capture
import inspect_cfs_upstream_soil as probes
import qualify_cfs_soil_geography as geography

CANDIDATES = (
    ('early_nearest_soil', 'd093001', 169, 762),
    ('early_centroid_soil', 'd093001', 168, 761),
    ('modern_nearest_and_centroid_soil', 'd094001', 258, 1163),
)
STATIC_FIELDS = {'land': (2, 0, 0), 'surface_height': (0, 3, 5)}
SOURCE_COHORT = {'d093001': 'd093000', 'd094001': 'd094000'}
EXPECTED_DATES = {'d093001': '1993-01-01', 'd094001': '2020-09-30'}
MAX_STATIC_FILES = 8
MAX_STATIC_BYTES = 8 * 1024**2


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def bound(record, limit=MAX_STATIC_BYTES):
    require(isinstance(record, dict) and set(record) == {'path', 'bytes', 'sha256'}
            and type(record['bytes']) is int and 0 < record['bytes'] <= limit,
            'Invalid or oversized source identity')
    require(identity(record['path']) == record, 'Source identity changed')
    return Path(record['path']).read_bytes()


def bound_json(record):
    return json.loads(bound(record))


def inspect_static(raw, dataset, variable):
    """Decode bounded native fields without equating their bitmap to LAND."""
    require(dataset in SOURCE_COHORT and variable in STATIC_FIELDS,
            'Unregistered static field/cohort')
    snap = fixed._snapshot(raw, dataset, values=True)
    h = snap['headers']
    require((h.get('discipline'), h.get('parameterCategory'), h.get('parameterNumber'))
            == STATIC_FIELDS[variable], 'Static parameter does not match the declared variable')
    require(h.get('typeOfFirstFixedSurface') == 1
            and h.get('typeOfSecondFixedSurface') in (None, 255)
            and h.get('stepType') == 'instant',
            'Static field is not an instantaneous surface quantity')
    # Surface HGT must not accidentally select a pressure-level geopotential.
    units = fixed.native._normalized_units(h.get('units'))
    require(units in ({'1', 'fraction', 'proportion', '~', 'numeric', '(0-1)'} if variable == 'land'
                       else {'m', 'gpm'}), 'Unexpected static native units')
    time = fixed.native.native_time(h)
    require(time['operator'] == 'instantaneous'
            and time['end_utc'][:10] == EXPECTED_DATES[dataset],
            'Static state lies outside its registered cohort reference day')
    nodes = {}
    for i, node in enumerate(snap['global_ids']):
        bitmap = snap['bitmap'][i]
        value = None if bitmap == 0 else snap['values'][i]
        require(value is None or math.isfinite(value), 'Unmasked static value is nonfinite')
        if variable == 'land':
            require(value is None or value in (0.0, 1.0), 'Native LAND is not a binary land/sea classification')
        nodes[node] = {'bitmap': bitmap, 'value': value}
    return {'headers': h, 'time': time, 'message_sha256': snap['message_sha256'],
            'message_bytes': snap['message_bytes'], 'grid': snap['grid'], 'nodes': nodes}


def physical_status(sampled_soil_supported, land_value, surface_height_m):
    """Conservative tri-state support; soil availability never supplies LAND."""
    if not sampled_soil_supported or land_value == 0:
        return 'FAIL'
    if land_value is None or surface_height_m is None:
        return 'UNKNOWN'
    require(land_value == 1 and math.isfinite(surface_height_m),
            'Malformed physical-screen inputs')
    return 'PASS'


def candidate_assessment(candidate_id, dataset, node, soil_samples, land, height,
                         inside, basin_distance_km):
    values_valid = bool(soil_samples) and all(sample.get('bitmap') == 1
        and sample.get('value_valid') is True for sample in soil_samples)
    land_value = None if land is None else land['value']
    height_m = None if height is None else height['value']
    status = physical_status(values_valid, land_value, height_m)
    return {'candidate_id': candidate_id, 'dataset': dataset,
        **{key: node[key] for key in ('global_row', 'global_column', 'latitude', 'longitude')},
        'distance_to_gauge_km': node['distance_to_gauge_km'],
        'distance_to_centroid_km': node['distance_to_centroid_km'],
        'centre_inside_contextual_basin': inside,
        'centre_distance_to_contextual_basin_km': basin_distance_km,
        'approximate_basin_overlap_fraction': node['basin_area_fraction'],
        'approximate_footprint_overlap_fraction': node['footprint_overlap_fraction'],
        'sampled_soil_support': 'SUPPORTED' if values_valid else 'FAIL',
        'soil_sample_count': len(soil_samples),
        'native_land_class': 'UNKNOWN' if land_value is None else 'LAND' if land_value == 1 else 'SEA',
        'native_land_value': land_value, 'native_surface_height_value': height_m,
        'native_surface_height_units': None if height is None else height['units'],
        'physical_support_screen': status,
        'basin_mean_interpretation_qualified': False,
        'complete_history_support_qualified': False,
        'representativeness_established': False}


def choose_bounded_pilot(rows):
    """Report physical support without converting it into representativeness.

    The two early candidates trade gauge distance against basin proximity.
    Neither native LAND=1 nor a finite HGT resolves that scientific tradeoff.
    """
    by_id = {row['candidate_id']: row for row in rows}
    require(len(by_id) == len(CANDIDATES) and set(by_id) == {x[0] for x in CANDIDATES},
            'Three and only three frozen candidates must be assessed')
    passed = [name for name, *_ in CANDIDATES
              if by_id[name]['physical_support_screen'] == 'PASS']
    complete = len(passed) == len(CANDIDATES)
    return {'status': 'PHYSICAL_SUPPORT_PASSES_REPRESENTATIVENESS_DECISION_REQUIRED' if complete
            else 'HOLD_MISSING_OR_FAILED_NATIVE_PHYSICAL_SUPPORT',
        'physically_supported_candidates': passed,
        'selected_candidate': None,
        'selection_basis': 'no_automatic_selection_from_soil_availability_landmask_height_or_overlap',
        'predictive_scores_used_for_selection': False,
        'soil_magnitude_used_for_selection': False,
        'native_land_status_inferred_from_soil_bitmap': False,
        'approximate_overlap_treated_as_model_cell_average': False,
        'source_adopted': False, 'full_history_preparation_approved': False,
        'remaining_requirements': ['regional_representativeness_discussion',
            'historical_numerical_edition_and_publication', 'temporal_and_transition_pilot',
            'complete_history_fixed_node_support']}



def regional_candidate_recommendation(rows, elevation_rows):
    """A geographic judgment, explicitly separate from native-source qualification.

    No numerical elevation cutoff or fitted predictive criterion is invented.
    The existing common nearest-supported rule defines the recommendation;
    the independent terrain contrast explains the regional interpretation.
    """
    by_id = {row['candidate_id']: row for row in rows}
    terrain = {row['id']: row for row in elevation_rows}
    names = ('early_nearest_soil', 'modern_nearest_and_centroid_soil')
    complete = set(terrain) == {name for name, *_ in CANDIDATES} | {'contextual_basin_centroid'}
    plausible = complete and all(by_id[name]['sampled_soil_support'] == 'SUPPORTED'
                                and by_id[name]['distance_to_gauge_km'] <= 25 for name in names)
    return {'status': 'FIXED_REGIONAL_CANDIDATE_RECOMMENDED_NATIVE_SOURCE_GATES_PENDING' if plausible
            else 'REGIONAL_CANDIDATE_DECISION_NEEDS_TERRAIN_OR_SOIL_EVIDENCE',
        'recommended_candidate_ids': list(names) if plausible else [],
        'selection_rule': 'existing_common_nearest_soil_supported_native_point_within_25km',
        'intended_quantity': 'regional_point_total_soil_water_0_to_0.1m',
        'interpretation': 'coastal_mountain_regional_covariate_not_complete_gauge_basin_mean',
        'terrain_used_as_descriptive_geographic_context': True,
        'soil_values_or_forecast_scores_rank_candidates': False,
        'early_centroid_alternative_preserved': 'early_centroid_soil',
        'native_LAND_or_HGT_inferred_from_USGS_or_SOILW': False,
        'native_physical_source_gate_passed': all(
            by_id[name]['physical_support_screen'] == 'PASS' for name in names),
        'temporal_pilot_authorized_by_this_assessment': False,
        'full_history_preparation_approved': False, 'source_adopted': False}


def selected_day_evidence(day_identity, replay_identity, recipe):
    """Reuse the earlier fixed-point day, not the different upstream alternative."""
    from decimal import Decimal, localcontext
    day = bound_json(day_identity); replay = bound_json(replay_identity)
    require(replay.get('kind') == 'cfs_fixed_evidence_offline_replay'
            and replay.get('complete') is True and replay.get('results_reproduced') is True
            and replay.get('network_disabled_before_project_import') is True
            and replay.get('evidence') == day_identity,
            'Fixed-point day replay does not bind the selected historical report')
    for record in replay['input_identities']:
        bound(record)
    require(day.get('kind') == 'gdex_cfs_two_UTC_day_native_parameter_diagnostics'
            and day.get('all_numeric_UTC_days_qualified') is True,
            'Earlier fixed-point day was not numerically qualified')
    rows = []
    for report in day['reports']:
        if report['variable'] != 'soil':
            continue
        dataset = report['dataset']; selection = fixed.selection_for(recipe, dataset, 'soil')
        require(report['target_date'] == EXPECTED_DATES[dataset], 'Reused day differs from registered reference')
        values = []; times = []
        for record in report['records']:
            if record['selection'] != 'selected':
                continue
            body = bound(record['file'])
            start = record['byte_offset']; raw = body[start:start + record['message_bytes']]
            require(hashlib.sha256(raw).hexdigest() == record['message_sha256'],
                    'Reused daily native message identity changed')
            observation = fixed.observe_fixed_message(raw, selection)
            h = observation['headers']; top, bottom = fixed.native._depth(h)
            require((h.get('discipline'), h.get('parameterCategory'), h.get('parameterNumber')) == (2, 0, 192)
                    and top == 0 and math.isclose(bottom, .1, abs_tol=1e-12)
                    and observation['point']['masked'] is False,
                    'Reused fixed day quantity/layer/support differs')
            value = observation['point']['value']; require(0 <= value <= 1, 'Invalid reused soil fraction')
            values.append(value); times.append(observation['time']['end_utc'])
        start = fixed.native._day(EXPECTED_DATES[dataset])
        expected_times = [(start + fixed.native.timedelta(hours=hour)).isoformat()
                          for hour in (6, 12, 18, 24)]
        require(len(values) == 4 and times == expected_times, 'Reused fixed day lacks four right endpoints')
        with localcontext() as context:
            context.prec = 50
            independent = float(sum((Decimal(str(value)) for value in values), Decimal(0)) / 4)
        mean = math.fsum(values) / 4
        require(math.isclose(mean, independent, rel_tol=1e-12, abs_tol=1e-12),
                'Reused day independent Decimal mean differs')
        original = next(row for row in day['daily'] if row['target_date'] == report['target_date'])
        require(math.isclose(mean, original['native_soilw_right_endpoint_mean'], rel_tol=1e-12, abs_tol=1e-12),
                'Reused day mean differs from retained original result')
        rows.append({'dataset': dataset, 'date': report['target_date'],
            'global_row': selection['global_row'], 'global_column': selection['global_column'],
            'soil_right_endpoint_values': values, 'soil_right_endpoint_mean': mean,
            'independent_Decimal_mean': independent, 'numerical_day_qualified': True,
            'native_source_or_historical_publication_approved': False})
    require(len(rows) == 2 and {row['dataset'] for row in rows} == set(SOURCE_COHORT),
            'Both selected regional points require exact reused daily evidence')
    return {'report_identity': day_identity, 'offline_replay_identity': replay_identity,
            'selected_point_days': rows, 'new_subset_jobs': 0, 'source_adopted': False}

def assess(request):
    require(request.get('kind') == 'cfs_regional_soil_assessment_request'
            and request.get('schema_version') == 1
            and request.get('source_adopted') is False,
            'Unregistered physical-support assessment request')
    if request.get('source_freeze'):
        freeze = bound_json(request['source_freeze'])
        require(freeze.get('kind') == 'cfs_regional_soil_offline_source_freeze', 'Invalid assessment source freeze')
        for record in freeze['modules']:
            bound(record['frozen'])
        import sys
        actual = {Path(module.__file__).resolve().name: identity(module.__file__)
                  for module in tuple(sys.modules.values())
                  if getattr(module, '__file__', None)
                  and Path(module.__file__).resolve().parent == Path(__file__).resolve().parent}
        expected = {Path(record['frozen']['path']).name: record['frozen'] for record in freeze['modules']}
        require(actual == expected, 'Executed assessment modules differ from frozen source paths or hashes')
    fixed_recipe = bound_json(request['fixed_recipe'])
    fixed.verify_recipe_evidence(fixed_recipe)
    qualification = probes.verify_probe_evidence(bound_json(request['upstream_probe']))
    basin = bound_json(request['basin_evidence'])
    require(basin.get('geometry_sha256') and basin.get('exact_full_boundary_qualified') is False,
            'Expected the retained contextual basin with its limitations')
    # Rebuild the geometry from bound evidence; a hand-edited node summary is not proof.
    proposal = upstream.build_candidate_campaign(basin)
    reports = {row['dataset']: row for row in qualification['spatial_comparison']['reports']}
    records = request.get('static_native_records', [])
    require(isinstance(records, list) and len(records) <= MAX_STATIC_FILES,
            'Too many static files for bounded physical assessment')
    static = {}; source_ids = [request[k] for k in ('fixed_recipe', 'upstream_probe', 'basin_evidence')]
    total_bytes = 0
    for record in records:
        dataset, variable = record.get('dataset'), record.get('variable')
        require(dataset in SOURCE_COHORT and variable in STATIC_FIELDS
                and record.get('source_dataset') == SOURCE_COHORT[dataset],
                'Static archive or field/cohort mapping differs')
        require((dataset, variable) not in static, 'Duplicate static field/cohort evidence')
        require(isinstance(record.get('metadata_evidence'), list) and record['metadata_evidence'],
                'Static field needs retained selector/parent provenance evidence')
        for evidence in record['metadata_evidence']:
            bound(evidence); source_ids.append(evidence)
        raw = bound(record['raw_file']); total_bytes += len(raw)
        require(total_bytes <= MAX_STATIC_BYTES, 'Static evidence exceeds 8MiB')
        messages = list(fixed.inspector.split_messages(raw))
        require(len(messages) == 1, 'One static reference message per declared field/cohort required')
        static[dataset, variable] = inspect_static(messages[0], dataset, variable)
        source_ids.append(record['raw_file'])
    import pyproj
    from shapely.geometry import Point, shape
    from shapely.ops import transform
    projection = pyproj.CRS.from_proj4(proposal['plans'][0]['LAEA_projection'])
    transformer = pyproj.Transformer.from_crs('EPSG:4326', projection, always_xy=True)
    basin_geometry = shape(basin['geometry'])
    projected = transform(transformer.transform, basin_geometry)
    rows = []
    for candidate_id, dataset, row, column in CANDIDATES:
        candidates = reports[dataset]['ranked_candidates']
        match = [node for node in candidates
                 if (node['global_row'], node['global_column']) == (row, column)]
        require(len(match) == 1, 'Frozen candidate absent from reconstructed native comparison')
        node = match[0]
        point = Point(node['longitude'], node['latitude'])
        land_record = static.get((dataset, 'land'))
        height_record = static.get((dataset, 'surface_height'))
        for evidence in (land_record, height_record):
            require(evidence is None or (row, column) in evidence['nodes'],
                    'Fixed candidate absent from static subset; no cell substitution')
        land = None if land_record is None else land_record['nodes'][row, column]
        height = None if height_record is None else dict(height_record['nodes'][row, column],
            units=height_record['headers']['units'])
        rows.append(candidate_assessment(candidate_id, dataset, node, node['samples'], land, height,
            basin_geometry.covers(point), projected.distance(transform(transformer.transform, point))/1000))
    elevation_rows = []
    if request.get('independent_elevation_capture'):
        elevation_id = request['independent_elevation_capture']
        elevation_rows = verify_elevation_capture(elevation_id); source_ids.append(elevation_id)
        by_point = {item['id']: item for item in elevation_rows}
        for row in rows:
            row['independent_3dep_point_elevation_m'] = by_point[row['candidate_id']]['elevation_m']
    reused_day = None
    if request.get('selected_point_day'):
        require(request.get('selected_point_day_replay'), 'Reused day needs fresh isolated replay evidence')
        reused_day = selected_day_evidence(request['selected_point_day'], request['selected_point_day_replay'], fixed_recipe)
        source_ids.extend([request['selected_point_day'], request['selected_point_day_replay']])
    native_fields = []
    for (dataset, variable), snap in sorted(static.items()):
        native_fields.append({'dataset': dataset, 'source_dataset': SOURCE_COHORT[dataset],
            'variable': variable, **{key: snap[key] for key in
                ('headers', 'time', 'grid', 'message_sha256', 'message_bytes')}})
    return {'kind': 'cfs_regional_soil_physical_support_assessment', 'schema_version': 1,
        'candidates': rows, 'decision': choose_bounded_pilot(rows),
        'regional_candidate_recommendation': regional_candidate_recommendation(rows, elevation_rows),
        'native_static_fields': native_fields, 'static_bytes': total_bytes,
        'independent_point_elevation_evidence': elevation_rows,
        'reused_selected_point_day_evidence': reused_day,
        'all_native_static_fields_available': len(static) == 4,
        'early_masked_geometric_basin_fraction': reports['d093001']['missing_basin_weight_fraction'],
        'masked_overlap_renormalized': False,
        'basin_geometry_interpretation': basin['definition'],
        'exact_gauge_basin_qualified': False, 'input_identities': source_ids,
        'network_requests': 0, 'credentials_read': False, 'model_fits_started': 0,
        'source_freeze': request.get('source_freeze'),
        'source_adopted': False, 'article_changed': False}



def elevation_tasks():
    """The four independent terrain points authorized before retrieval."""
    from urllib.parse import urlencode
    points = [(name, fixed._node(dataset, row, column))
              for name, dataset, row, column in CANDIDATES]
    points.append(('contextual_basin_centroid', {
        'longitude': -122.08672694790462, 'latitude': 37.14014234766967}))
    return [{'id': name, 'latitude': point['latitude'], 'longitude': point['longitude'],
        'url': 'https://epqs.nationalmap.gov/v1/json?' + urlencode({
            'x': point['longitude'], 'y': point['latitude'], 'units': 'Meters',
            'wkid': 4326, 'includeDate': 'true'}),
        'max_body_bytes': 16 * 1024, 'timeout_seconds': 30}
        for name, point in points]


def elevation_value(raw, expected_point=None):
    """EPQS is independent point terrain, never a native model LAND mask."""
    value = json.loads(raw)
    require(isinstance(value, dict) and not value.get('error')
            and not isinstance(value.get('value'), bool), 'Invalid USGS elevation response')
    try:
        elevation = float(value['value'])
    except (KeyError, TypeError, ValueError):
        raise ValueError('USGS response lacks a numerical elevation') from None
    require(math.isfinite(elevation) and -500 <= elevation <= 9000,
            'USGS elevation is missing, nonfinite or outside plausible terrain range')
    if expected_point is not None:
        location = value.get('location', {})
        require(isinstance(location, dict)
                and location.get('spatialReference', {}).get('wkid') == 4326
                and type(location.get('x')) in (int, float)
                and type(location.get('y')) in (int, float)
                and math.isclose(location['x'], expected_point['longitude'], rel_tol=0, abs_tol=1e-9)
                and math.isclose(location['y'], expected_point['latitude'], rel_tol=0, abs_tol=1e-9),
                'USGS elevation response coordinates/CRS differ from the fixed query')
    return {'elevation_m': elevation, 'resolution': value.get('resolution'),
        'raster_id': value.get('rasterId'), 'raster_date': value.get('rasterDate'),
        'acquisition_date': value.get('attributes', {}).get('AcquisitionDate'),
        'interpretation': 'interpolated_USGS_3DEP_point_not_model_or_basin_mean',
        'native_land_mask_proven': False}


def prepare_elevation_plan(parent_capture_path, output):
    """New finite package retains the verified thirteen-request geography chain."""
    import cfs_upstream_basin as basin_capture
    parent, _ = basin_capture.read_capture(parent_capture_path)
    require(parent['cumulative_requests'] == 13
            and parent['cumulative_observed_bytes'] == 109717
            and parent['cumulative_charged_bytes'] == 109717,
            'Prior geography lifetime accounting changed')
    plan = {'kind': 'cfs_four_point_USGS_elevation_plan', 'schema_version': 1,
        'parent_capture': identity(parent_capture_path),
        'prior_counts': {key: parent['cumulative_' + key] for key in
                         ('requests', 'observed_bytes', 'charged_bytes')},
        'tasks': elevation_tasks(), 'workers': 1, 'automatic_retry': False,
        'new_request_limit': 4, 'new_body_limit': 64 * 1024,
        'source_identity': identity(__file__),
        'source_adopted': False, 'model_fits_started': 0}
    geography.immutable(output, plan)
    return plan


def capture_elevations(plan_path, output_folder, *, wire=None):
    """Four bounded public GETs; reserve first and stop on any uncertain delivery."""
    from datetime import datetime, timezone
    from urllib.error import HTTPError
    from urllib.request import Request, build_opener
    import cfs_upstream_basin as basin_capture
    plan_id = identity(plan_path); plan = bound_json(plan_id)
    require(plan.get('kind') == 'cfs_four_point_USGS_elevation_plan'
            and plan.get('tasks') == elevation_tasks() and plan.get('workers') == 1
            and plan.get('automatic_retry') is False
            and plan.get('new_request_limit') == 4 and plan.get('new_body_limit') == 65536,
            'Elevation plan differs from the bounded authorization')
    bound(plan['source_identity'])
    require(plan['source_identity'] == identity(__file__), 'Executed elevation source differs from freeze')
    parent, _ = basin_capture.read_capture(plan['parent_capture']['path'])
    bound(plan['parent_capture'])
    require(plan['prior_counts'] == {key: parent['cumulative_' + key] for key in
                                  ('requests', 'observed_bytes', 'charged_bytes')},
            'Elevation plan reset prior lifetime geography counters')
    folder = Path(output_folder).resolve(); folder.mkdir()
    # Retain the exact executing source before the first network request.
    (folder / 'cfs_regional_soil_assessment.py').write_bytes(Path(__file__).read_bytes())
    state = {'kind': 'cfs_four_point_USGS_elevation_capture', 'plan': plan_id,
        'parent_capture': plan['parent_capture'], 'prior_counts': plan['prior_counts'],
        'started_utc': datetime.now(timezone.utc).isoformat(), 'records': [],
        'new_requests': 0, 'new_observed_bytes': 0, 'new_charged_bytes': 0,
        'reserved_bytes': 0, 'complete': False, 'stop_reason': None,
        'source_adopted': False, 'credential_reads': 0, 'model_fits_started': 0}
    def save():
        for key in ('requests', 'observed_bytes', 'charged_bytes'):
            state['cumulative_' + key] = state['prior_counts'][key] + state['new_' + key]
        geography._state(folder / 'state.json', state)
    save(); opener = wire or build_opener(geography.NoRedirect()).open
    for task in plan['tasks']:
        require(state['new_requests'] < 4 and state['new_charged_bytes'] + task['max_body_bytes'] <= 65536,
                'Elevation finite allowance exhausted')
        row = dict(task, status='inflight', observed_bytes=0, charged_bytes=0)
        state['records'].append(row); state['new_requests'] += 1
        state['reserved_bytes'] = task['max_body_bytes']; save()
        raw = b''
        try:
            try:
                response = opener(Request(task['url'], headers={'Accept': 'application/json',
                    'Accept-Encoding': 'identity', 'User-Agent': 'UCSC-CFS-regional-soil-review/1.0'}), timeout=30)
            except HTTPError as caught:
                response = caught
            with response:
                row['http_status'] = response.status
                row['headers'] = {key: response.headers.get(key) for key in
                    ('Content-Type', 'Content-Length', 'Content-Encoding', 'Date', 'ETag', 'Last-Modified')}
                require(response.status == 200, 'Elevation HTTP status does not establish success')
                require(row['headers']['Content-Encoding'] in (None, '', 'identity'),
                        'Encoded elevation response refused')
                declared = row['headers']['Content-Length']
                require(declared is None or str(declared).isdecimal()
                        and int(declared) <= task['max_body_bytes'], 'Elevation content length exceeds cap')
                limit = task['max_body_bytes'] if declared is None else int(declared)
                while len(raw) < limit:
                    chunk = response.read(min(4096, limit - len(raw)))
                    if not chunk:
                        break
                    raw += chunk
                require((declared is not None and len(raw) == int(declared))
                        or declared is None and len(raw) < task['max_body_bytes'],
                        'Elevation response truncated or reached unknown-length cap')
            row['assessment'] = elevation_value(raw, task)
            row.update(status='complete', observed_bytes=len(raw), charged_bytes=len(raw))
        except Exception as error:
            row.update(status='failed', observed_bytes=len(raw), charged_bytes=task['max_body_bytes'],
                       error_category=type(error).__name__)
            state['stop_reason'] = 'finite_elevation_capture_stopped_without_retry'
        body = folder / (task['id'] + '.response'); body.write_bytes(raw)
        row['body'] = identity(body)
        state['new_observed_bytes'] += row['observed_bytes']
        state['new_charged_bytes'] += row['charged_bytes']; state['reserved_bytes'] = 0; save()
        if state['stop_reason']:
            break
    state['complete'] = len(state['records']) == 4 and all(row['status'] == 'complete' for row in state['records'])
    bound(plan['source_identity']); save(); geography.immutable(folder / 'receipt.json', state)
    return state


def verify_elevation_capture(receipt_identity):
    """Recompute the four terrain observations and their full cumulative costs."""
    import cfs_upstream_basin as basin_capture
    receipt = bound_json(receipt_identity); plan = bound_json(receipt['plan'])
    require(receipt.get('kind') == 'cfs_four_point_USGS_elevation_capture'
            and receipt.get('complete') is True and receipt.get('stop_reason') is None
            and plan.get('kind') == 'cfs_four_point_USGS_elevation_plan'
            and plan.get('tasks') == elevation_tasks()
            and plan.get('workers') == 1 and plan.get('automatic_retry') is False,
            'Incomplete or changed four-point elevation capture')
    frozen = Path(receipt_identity['path']).parent / 'cfs_regional_soil_assessment.py'
    require(len(frozen.read_bytes()) == plan['source_identity']['bytes']
            and hashlib.sha256(frozen.read_bytes()).hexdigest() == plan['source_identity']['sha256'],
            'Original executing source was not retained')
    bound(plan['parent_capture'])
    parent, _ = basin_capture.read_capture(plan['parent_capture']['path'])
    require(receipt['parent_capture'] == plan['parent_capture']
            and receipt['prior_counts'] == plan['prior_counts'] == {
                key: parent['cumulative_' + key] for key in
                ('requests', 'observed_bytes', 'charged_bytes')},
            'Elevation cumulative parent geography accounting changed')
    require(len(receipt['records']) == 4 and receipt['new_requests'] == 4
            and receipt['reserved_bytes'] == 0,
            'Four completed elevation queries required')
    rows = []
    for task, record in zip(elevation_tasks(), receipt['records']):
        require(all(record.get(key) == value for key, value in task.items())
                and record.get('status') == 'complete' and record.get('http_status') == 200,
                'Elevation query identity or completion changed')
        raw = bound(record['body'], limit=16384)
        require(record['observed_bytes'] == record['charged_bytes'] == len(raw),
                'Elevation body accounting changed')
        observed = elevation_value(raw, task)
        require(all(observed[key] == record['assessment'][key]
                for key in ('elevation_m', 'resolution', 'raster_id')),
                'Elevation numerical result differs from retained response')
        rows.append(dict(id=task['id'], latitude=task['latitude'], longitude=task['longitude'],
                         source=record['body'], **observed))
    for key in ('observed_bytes', 'charged_bytes'):
        require(receipt['new_' + key] == sum(row[key] for row in receipt['records'])
                and receipt['cumulative_' + key] == receipt['prior_counts'][key] + receipt['new_' + key],
                'Elevation lifetime byte counter changed')
    require(receipt['cumulative_requests'] == receipt['prior_counts']['requests'] + 4,
            'Elevation lifetime request counter changed')
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request')
    parser.add_argument('--output', required=True)
    parser.add_argument('--prepare-elevations', metavar='PARENT_CAPTURE')
    parser.add_argument('--capture-elevations', metavar='PLAN')
    args = parser.parse_args()
    if args.prepare_elevations:
        result = prepare_elevation_plan(args.prepare_elevations, args.output)
        print(json.dumps({'prepared': True, 'new_requests': 4, 'max_body_bytes': 65536}))
        return 0
    if args.capture_elevations:
        result = capture_elevations(args.capture_elevations, args.output)
        print(json.dumps({key: result[key] for key in ('complete', 'new_requests', 'new_observed_bytes', 'new_charged_bytes', 'stop_reason')}))
        return 0 if result['complete'] else 2
    require(args.request, '--request required for offline physical assessment')
    request_id = identity(args.request)
    result = assess(bound_json(request_id))
    result['request_identity'] = request_id
    geography.immutable(args.output, result)
    print(json.dumps({'complete': True, 'decision': result['decision']['status'],
                      'static_bytes': result['static_bytes'], 'network_requests': 0}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
