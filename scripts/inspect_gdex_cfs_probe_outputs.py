#!/usr/bin/env python3
"""Inspect bounded CFS subset GRIBs offline without approving a source crosswalk.

The decoder observes headers and values; explicitly reported numeric checks do
not establish total-water phase, historical editions or faithful parent lineage.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import math

import cfs_native_weather as native

MAX_FILE_BYTES = 4 * 1024**2
MAX_COLLECTION_BYTES = 8 * 1024**2
MAX_MESSAGES_PER_FILE = 4
MAX_COLLECTION_MESSAGES = 8
MAX_SUBSET_POINTS = 512
COORDINATE_TOLERANCE_DEGREES = 2e-5
UTC = timezone.utc


def require(ok, message):
    if not ok:
        raise ValueError(message)


def split_messages(raw):
    require(isinstance(raw, bytes) and 20 <= len(raw) <= MAX_FILE_BYTES,
            'Probe output is empty, incomplete or above its 4MiB bound')
    cursor, messages = 0, []
    while cursor < len(raw):
        require(len(messages) < MAX_MESSAGES_PER_FILE, 'Probe output exceeds four messages')
        require(cursor + 16 <= len(raw) and raw[cursor:cursor+4] == b'GRIB'
                and raw[cursor+7] == 2, 'Junk, wrapper or non-GRIB2 record; scanning is forbidden')
        size = int.from_bytes(raw[cursor+8:cursor+16], 'big')
        require(20 <= size <= MAX_FILE_BYTES and cursor + size <= len(raw),
                'Invalid or truncated in-band GRIB2 length')
        message = raw[cursor:cursor+size]
        require(native.validate_message(message) == 2, 'Expected one complete GRIB2 field')
        messages.append(message); cursor += size
    return messages


def _header_geometry(raw):
    """Bound elements before nearest/value decoding; retain actual subset geometry."""
    import eccodes as codes
    handle = codes.codes_new_from_message(raw)
    try:
        count = codes.codes_get_long(handle, 'numberOfPoints')
        require(type(count) is int and 1 <= count <= MAX_SUBSET_POINTS,
                'Ignored/global or oversized subset exceeds 512 points')
        result = {'numberOfPoints': count,
            'gridType': codes.codes_get_string(handle, 'gridType')}
        for key in ('N', 'Ni', 'Nj', 'iScansNegatively', 'jScansPositively'):
            if codes.codes_is_defined(handle, key) and not codes.codes_is_missing(handle, key):
                result[key] = codes.codes_get_long(handle, key)
        latitudes = [float(value) for value in codes.codes_get_array(handle, 'latitudes')]
        longitudes = [((float(value)+180) % 360)-180
                      for value in codes.codes_get_array(handle, 'longitudes')]
        require(len(latitudes) == len(longitudes) == count
                and all(math.isfinite(value) for value in latitudes+longitudes),
                'Invalid native subset coordinate arrays')
        result['coordinate_extent'] = {'south': min(latitudes), 'north': max(latitudes),
            'west': min(longitudes), 'east': max(longitudes)}
        return result
    finally:
        codes.codes_release(handle)


def _stamp(value):
    require(isinstance(value, str), 'Missing declared UTC timestamp')
    stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(stamp.tzinfo is not None and stamp.utcoffset() == timedelta(0),
            'Expected explicit UTC timestamp')
    return stamp


def _observe_bounded_message(raw, point=native.SITE):
    """Use native header/time logic and exhaustive nearest for tiny subsets.

    EcCodes' four-neighbour search rejects a target outside the convex extent
    of a one-row subset. Exhaustive spherical distance is well-defined here,
    is bounded by 512 cells, and never substitutes another land/unmasked cell.
    The independent advertised global-cell check remains compulsory.
    """
    import eccodes as codes
    native.validate_message(raw)
    handle = codes.codes_new_from_message(raw)
    try:
        headers = {key: native._get(codes, handle, key, 'int') for key in native.INT_KEYS}
        headers.update({key: native._get(codes, handle, key, 'str') for key in native.STRING_KEYS})
        headers.update({key: native._get(codes, handle, key, 'float') for key in native.DOUBLE_KEYS})
        count = headers.get('numberOfPoints')
        require(type(count) is int and 1 <= count <= MAX_SUBSET_POINTS,
                'Ignored/global or oversized subset exceeds 512 points')
        latitudes = [float(value) for value in codes.codes_get_array(handle, 'latitudes')]
        longitudes = [float(value) for value in codes.codes_get_array(handle, 'longitudes')]
        require(len(latitudes) == len(longitudes) == count,
                'Coordinate lengths differ from the bounded native grid')
        index = min(range(count), key=lambda i: (native._distance(latitudes[i], longitudes[i], point), i))
        masked = False
        if headers.get('bitmapPresent') == 1:
            bitmap = list(codes.codes_get_array(handle, 'bitmap'))
            require(len(bitmap) == count and all(value in (0, 1) for value in bitmap),
                    'Bitmap differs from the bounded native grid')
            masked = bool(bitmap[index] == 0)
        values = list(codes.codes_get_array(handle, 'values'))
        require(len(values) == count, 'Value length differs from the bounded native grid')
        value = None if masked else float(values[index])
        require(value is None or math.isfinite(value), 'Unmasked nearest native value is nonfinite')
        cell = {'latitude': float(latitudes[index]), 'longitude': float(longitudes[index]),
            'normalized_longitude': (float(longitudes[index])+180)%360-180,
            'index': index, 'distance_km': native._distance(latitudes[index], longitudes[index], point),
            'masked': masked, 'value': value,
            'selection_rule': 'nearest_spherical_no_land_or_mask_substitution',
            'search_method': 'bounded_exhaustive_spherical_distance'}
        try:
            time = native.native_time(headers)
            time_status, reason = 'structurally_verified', None
        except ValueError as error:
            time, time_status, reason = None, 'unresolved', str(error)
        return {'kind': 'cfs_native_message_observation', 'schema_version': 1,
            'message_sha256': hashlib.sha256(raw).hexdigest(), 'message_bytes': len(raw),
            'headers': headers, 'point': cell, 'reference_point': list(point),
            'time': time, 'native_time_status': time_status, 'native_time_reason': reason,
            'mapping_status': 'unreviewed', 'qualification_role': 'diagnostic_only',
            'historical_edition_identity_proven': False, 'source_recipe_adopted': False}
    finally:
        codes.codes_release(handle)


def _job(job):
    require(isinstance(job, dict) and job.get('dataset') in ('d093001', 'd094001')
        and job.get('variable') in ('precipitation', 'soil')
        and job.get('diagnostic_subset_submission_ready') is True
        and job.get('source_adopted') is False, 'Unapproved diagnostic job')
    variable = job['variable']; control = job.get('control', {})
    require(control.get('param') == ('PRATE' if variable == 'precipitation' else 'SOILW')
        and control.get('level') == ('SFC:0' if variable == 'precipitation' else 'DBLL:0.1,0')
        and control.get('product') == ('6-hour Average (initial+0 to initial+6)'
            if variable == 'precipitation' else '6-hour Forecast')
        and control.get('gridproj') == 'gaussLatLon' and 'oformat' not in control,
        'Job differs from the declared native diagnostic selector')
    require(job['spatial_scope']['reference_point'] == list(native.SITE),
        'Reference point differs from the scientific contract')
    target = job['scientific_target']; reference = _stamp(target['initialization_utc'])
    start, end = _stamp(target['start_utc']), _stamp(target['end_utc'])
    require(reference.hour == reference.minute == reference.second == 0
        and end-reference == timedelta(hours=6)
        and start == (reference if variable == 'precipitation' else end),
        'Scientific probe target is not cycle00/lead6')
    return reference, start, end


def fixed_spatial_module():
    # Import only for the explicitly bound alternative recipe. Legacy probes
    # retain their original dependency boundary and exact output structure.
    import cfs_fixed_spatial
    return cfs_fixed_spatial


def spatial_binding(job, spatial_recipe=None):
    if spatial_recipe is None:
        require(not any(key in job for key in ('spatial_selection', 'spatial_recipe_sha256')),
                'A bound fixed spatial recipe cannot be silently ignored')
        return None
    module = fixed_spatial_module()
    module.validate_recipe(spatial_recipe)
    expected = module.selection_for(spatial_recipe, job['dataset'], job['variable'])
    require(job.get('spatial_recipe_sha256') == module.recipe_digest(spatial_recipe)
            and job.get('spatial_selection') == expected,
            'Job fixed-cell selection or recipe identity changed')
    require(expected.get('mode') == 'fixed_native_cell'
            and expected.get('reference_point') == list(native.SITE),
            'Fixed spatial descriptor changes the reference point or selection mode')
    return expected


def _checks(job, observation, geometry, spatial_recipe=None):
    reference, target_start, target_end = _job(job)
    headers, point = observation['headers'], observation['point']
    variable = job['variable']; soil = variable == 'soil'
    bbox = {key: float(job['control'][key]) for key in ('nlat','slat','wlon','elon')}
    tol = COORDINATE_TOLERANCE_DEGREES
    extent = geometry['coordinate_extent']
    expected_n = 288 if job['dataset'] == 'd093001' else 440
    checks = {'centre_is_NCEP': headers.get('centre') == 7,
        'parameter_matches': (headers.get('discipline'), headers.get('parameterCategory'), headers.get('parameterNumber'))
            == ((2, 0, 192) if soil else (0, 1, 7)),
        'gaussian_subset_grid_matches': geometry.get('gridType') in ('regular_gg','reduced_gg')
            and geometry.get('N') == expected_n,
        'all_subset_coordinates_inside_bbox': extent['south'] >= bbox['slat']-tol
            and extent['north'] <= bbox['nlat']+tol and extent['west'] >= bbox['wlon']-tol
            and extent['east'] <= bbox['elon']+tol,
        'point_not_masked': point.get('masked') is False}
    try:
        top, bottom = native._depth(headers) if soil else (None, None)
        checks['surface_or_depth_matches'] = (math.isclose(top,0,abs_tol=1e-12)
            and math.isclose(bottom,.1,abs_tol=1e-12)) if soil else headers.get('typeOfFirstFixedSurface') == 1
    except (KeyError, TypeError, ValueError):
        checks['surface_or_depth_matches'] = False
    units = native._normalized_units(headers.get('units'))
    checks['native_units_consistent'] = units in ({'m3m-3','fraction','proportion','~','numeric','1'}
        if soil else {'kgm-2s-1','mms-1'})
    selection = spatial_binding(job, spatial_recipe)
    expected = job['spatial_scope']['advertised_geometry_nearest'] if selection is None else selection
    lat, lon = point.get('latitude'), point.get('normalized_longitude')
    valid_coordinate = all(isinstance(value,(int,float)) and math.isfinite(value) for value in (lat,lon))
    checks['nearest_cell_matches_declared'] = valid_coordinate and abs(lat-expected['latitude']) <= tol \
        and abs((lon-expected['longitude']+180) % 360-180) <= tol
    checks['nearest_cell_inside_bbox'] = valid_coordinate and bbox['slat']-tol <= lat <= bbox['nlat']+tol \
        and bbox['wlon']-tol <= lon <= bbox['elon']+tol
    if selection is not None:
        checks['fixed_cell_matches_recipe'] = checks.pop('nearest_cell_matches_declared')
        checks['fixed_cell_inside_bbox'] = checks.pop('nearest_cell_inside_bbox')
        checks['fixed_recipe_observation_binding'] = observation.get('spatial_selection') == selection
    value = point.get('value')
    checks['value_within_physical_bounds'] = (isinstance(value,(int,float)) and not isinstance(value,bool)
        and math.isfinite(value) and value >= 0 and (not soil or value <= 1))
    time = observation.get('time')
    checks['native_operator_and_duration'] = False
    checks['declared_date_window_consistent'] = False
    exact = False
    if time:
        try:
            actual_reference, start, end = (_stamp(time[key]) for key in ('reference_utc','start_utc','end_utc'))
            checks['native_operator_and_duration'] = time.get('time_role') == 'forecast' \
                and end-actual_reference == timedelta(hours=6) \
                and start == (end if soil else actual_reference) \
                and time.get('operator') == ('instantaneous' if soil else 'mean_rate')
            checks['declared_date_window_consistent'] = (reference <= actual_reference <= target_end
                or reference <= end <= target_end)
            exact = (actual_reference,start,end) == (reference,target_start,target_end)
        except (ValueError, KeyError, TypeError):
            pass
    # Decoder arrays and independently computed coordinates can be NumPy
    # scalars. Receipts contain ordinary JSON booleans, never library scalars.
    return {key: bool(value) for key, value in checks.items()}, bool(exact)


def inspect(job, raw, observer=None, *, spatial_recipe=None):
    """Observe every bounded message and require one exact target; never adopt."""
    _job(job)
    selection = spatial_binding(job, spatial_recipe)
    messages = split_messages(raw)
    if observer is None:
        observer = (_observe_bounded_message if selection is None else
                    lambda message, point: fixed_spatial_module().observe_fixed_message(message, selection))
    observations = []
    for index, message in enumerate(messages):
        row = {'message_index': index, 'message_bytes': len(message),
            'message_sha256': hashlib.sha256(message).hexdigest(),
            'checks': {}, 'exact_target_time': False, 'numeric_checks_passed': False}
        try:
            geometry = _header_geometry(message)
            row['native_subset_geometry'] = geometry
            observation = observer(message, point=native.SITE)
            row['observation'] = observation
            checks, exact = _checks(job, observation, geometry, spatial_recipe)
            row.update(checks=checks, exact_target_time=exact,
                numeric_checks_passed=all(checks.values()))
        except Exception as error:
            row['inspection_error'] = {'type': type(error).__name__, 'reason': str(error)}
        observations.append(row)
    matches = [row['message_index'] for row in observations if row['exact_target_time']]
    selected = matches[0] if len(matches) == 1 else None
    complete = selected is not None and all(row['numeric_checks_passed'] for row in observations)
    report = {'kind': 'gdex_cfs_native_probe_inspection', 'job_id': job['id'],
        'dataset': job['dataset'], 'variable': job['variable'],
        'source_bytes': len(raw), 'source_sha256': hashlib.sha256(raw).hexdigest(),
        'message_count': len(messages), 'observations': observations,
        'exact_target_match_count': len(matches), 'selected_message_index': selected,
        'selected_target_qualified': complete,
        'qualification_scope': 'bounded_native_numeric_diagnostic_only',
        'coordinate_tolerance_degrees': COORDINATE_TOLERANCE_DEGREES,
        'unresolved_evidence': {'total_water_phase': 'UNKNOWN', 'parent_subset_lineage': 'UNKNOWN',
            'native_global_grid_identity': 'UNKNOWN', 'historical_edition': 'UNKNOWN',
            'historical_publication': 'UNKNOWN', 'source_physical_crosswalk_approved': False},
        'network_requests': 0, 'credentials_read': False, 'source_adopted': False,
        'complete_UTC_days_qualified': 0, 'model_fits_started': 0}
    if selection is not None:
        report.update(spatial_selection=selection, spatial_recipe_sha256=selection['recipe_sha256'])
    return report


def inspect_collection(inputs, observer=None, *, spatial_recipe=None):
    """Inspect four distinct jobs under the shared 8MiB/eight-message limits."""
    require(isinstance(inputs, list) and len(inputs) == 4, 'Exactly four probe job/file pairs required')
    require({(job['dataset'],job['variable']) for job,raw in inputs}
        == {(ds,var) for ds in ('d093001','d094001') for var in ('precipitation','soil')}
        and len({job['id'] for job,raw in inputs}) == 4, 'Duplicate or missing probe roles')
    require(all(isinstance(raw,bytes) for job,raw in inputs)
        and sum(len(raw) for job,raw in inputs) <= MAX_COLLECTION_BYTES, 'Collection exceeds 8MiB')
    counts = [len(split_messages(raw)) for job,raw in inputs]
    require(sum(counts) <= MAX_COLLECTION_MESSAGES, 'Collection exceeds eight GRIB2 messages')
    reports = [inspect(job,raw,observer,spatial_recipe=spatial_recipe) if spatial_recipe is not None
               else inspect(job,raw,observer) for job,raw in inputs]
    report = {'kind': 'gdex_cfs_four_probe_inspection', 'reports': reports,
        'all_numeric_targets_qualified': all(r['selected_target_qualified'] for r in reports),
        'total_messages': sum(counts), 'source_adopted': False, 'model_fits_started': 0,
        'complete_UTC_days_qualified': 0, 'network_requests': 0}
    if spatial_recipe is not None:
        report.update(spatial_recipe=spatial_recipe,
                      spatial_recipe_sha256=fixed_spatial_module().recipe_digest(spatial_recipe))
    return report


def inspect_four(inputs, observer=None, *, spatial_recipe=None):
    """Explicit four-job entrypoint; preserved legacy collection API remains."""
    return inspect_collection(inputs, observer, spatial_recipe=spatial_recipe)
