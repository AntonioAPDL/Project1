#!/usr/bin/env python3
"""Offline native-parameter diagnostics for two complete CFS UTC days.

Every retained GRIB record is inspected. A preceding interval ending at day
start, or a soil state at the left boundary, is explicitly excluded rather
than discarded. Numeric success does not approve phase, editions or inputs.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import re

import cfs_native_weather as native
import gdex_authenticated_metadata as access
import inspect_gdex_cfs_probe_outputs as inspector

DAYS = ('1993-01-01', '2020-09-30')
TARGETS = {'d093001': DAYS[0], 'd094001': DAYS[1]}
MAX_FILE_BYTES = 4 * 1024**2
MAX_TOTAL_BYTES = 8 * 1024**2
MAX_FILE_MESSAGES = 6
MAX_TOTAL_MESSAGES = 24
ABSOLUTE_TOLERANCE = 1e-12
RELATIVE_TOLERANCE = 1e-12
UTC = timezone.utc


def require(ok, message):
    if not ok: raise ValueError(message)


def stamp(value):
    require(isinstance(value, str), 'Missing explicit UTC timestamp')
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(result.tzinfo is not None and result.utcoffset() == timedelta(0), 'Timestamp is not explicit UTC')
    return result


def day_start(day, allowed_days=DAYS):
    require(day in allowed_days and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', day),
            'Target day is outside the registered scope')
    result = datetime.fromisoformat(day).replace(tzinfo=UTC)
    require(result.isoformat()[:10] == day, 'Invalid calendar date')
    return result


def split_daily_messages(raw):
    require(isinstance(raw, bytes) and 20 <= len(raw) <= MAX_FILE_BYTES,
            'Daily file is empty, incomplete or exceeds 4MiB')
    cursor, output = 0, []
    while cursor < len(raw):
        require(len(output) < MAX_FILE_MESSAGES, 'Daily file exceeds six native records')
        require(cursor+16 <= len(raw) and raw[cursor:cursor+4] == b'GRIB'
                and raw[cursor+7] == 2, 'Junk/wrapper/non-GRIB2 data; scanning is forbidden')
        length = int.from_bytes(raw[cursor+8:cursor+16], 'big')
        require(20 <= length <= MAX_FILE_BYTES and cursor+length <= len(raw),
                'Invalid or truncated exact in-band GRIB2 record')
        message = raw[cursor:cursor+length]
        native.validate_message(message)
        output.append((cursor, message)); cursor += length
    return output


def metadata_crosswalk(job):
    """Bind the selected provider row; this is a diagnostic numeric crosswalk."""
    selected = job['selected_metadata']
    require(type(selected['body'].get('bytes')) is int and 0 < selected['body']['bytes'] <= 1024**2
            and Path(selected['body']['path']).stat().st_size == selected['body']['bytes'],
            'Provider metadata exceeds its retained 1MiB bound')
    access.verify(selected['body'])
    payload = access.read_json(selected['body']['path'])
    require(payload.get('status') == 'ok' and type(payload.get('http_response')) is int
            and payload['http_response'] == 200 and payload.get('error_messages') == []
            and not any(key in payload for key in ('https_response', 'messages', 'result')),
            'Selected provider metadata does not declare current API success')
    pointer = selected.get('row_json_pointer', '')
    match = re.fullmatch(r'/data/data/([0-9]+)', pointer)
    require(match is not None, 'Unrecognized selected metadata pointer')
    rows = payload['data']['data']; index = int(match[1])
    require(isinstance(rows, list) and index < len(rows), 'Selected provider row is absent')
    row = rows[index]
    digest = hashlib.sha256((json.dumps(row, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()).hexdigest()
    require(row == selected['row'] and digest == selected['row_sha256'], 'Selected provider row identity changed')
    variable = job['variable']; soil = variable == 'soil'; control = job['control']
    level = selected.get('selected_level')
    require(row.get('param') == control['param'] and row.get('product') == control['product']
            and row.get('gridproj') == control['gridproj'] and row.get('griddef') == control['griddef']
            and row.get('native_format') == 'WMO_GRIB2' and level in row.get('levels', []),
            'Provider row differs from the submitted native selector')
    require(level.get('level') == ('DBLL' if soil else 'SFC')
            and level.get('level_value') == ('0.1,0' if soil else '0'), 'Provider depth/surface selector differs')
    require(row.get('param_description') == ('Volumetric soil moisture content' if soil else 'Precipitation rate'),
            'Provider parameter description differs from the diagnostic crosswalk')
    return {'kind': 'retained_provider_native_parameter_diagnostic_crosswalk',
            'source_url': 'https://gdex.ucar.edu/api/metadata/'+job['dataset']+'/',
            'provider_body': selected['body'], 'row_json_pointer': pointer, 'row_sha256': digest,
            'parameter': row['param'], 'numeric_diagnostic_only': True,
            'total_water_phase': 'UNKNOWN', 'physical_crosswalk_approved': False,
            'source_adopted': False}


def validate_job(job, spatial_recipe=None):
    require(isinstance(job, dict) and job.get('dataset') in TARGETS
            and job.get('variable') in ('precipitation', 'soil')
            and job.get('target_date') == TARGETS[job['dataset']]
            and job.get('diagnostic_subset_submission_ready') is True
            and job.get('source_adopted') is False, 'Job is outside the two diagnostic UTC days')
    day = job['target_date']; start = day_start(day); end = start+timedelta(days=1)
    soil = job['variable'] == 'soil'; control = job['control']
    require(control.get('param') == ('SOILW' if soil else 'PRATE')
            and control.get('dataset') == ('ds093.1' if job['dataset'] == 'd093001' else 'ds094.1')
            and control.get('level') == ('DBLL:0.1,0' if soil else 'SFC:0')
            and control.get('product') == ('6-hour Forecast' if soil else '6-hour Average (initial+0 to initial+6)')
            and control.get('gridproj') == 'gaussLatLon' and 'oformat' not in control,
            'Daily control differs from the declared native diagnostic selector')
    require(control.get('date') == start.strftime('%Y%m%d%H%M')+'/to/'+end.strftime('%Y%m%d%H%M'),
            'Daily date control differs from midnight through next midnight')
    require(job['spatial_scope'].get('reference_point') == list(native.SITE)
            and job['spatial_scope'].get('interpolation_requested') is False
            and job['spatial_scope'].get('ocean_or_mask_replacement_authorized') is False,
            'Daily spatial recipe changed')
    inspector.spatial_binding(job, spatial_recipe)
    return start, end, metadata_crosswalk(job)


def record_checks(job, observation, geometry, spatial_recipe=None):
    """Native definitions and geometry, independent of day-membership selection."""
    soil = job['variable'] == 'soil'; h, cell = observation['headers'], observation['point']
    time = observation.get('time'); extent = geometry.get('coordinate_extent', {})
    box = {key: float(job['control'][key]) for key in ('nlat', 'slat', 'wlon', 'elon')}
    tol = inspector.COORDINATE_TOLERANCE_DEGREES
    selection = inspector.spatial_binding(job, spatial_recipe)
    expected = job['spatial_scope']['advertised_geometry_nearest'] if selection is None else selection
    lat, lon, value = cell.get('latitude'), cell.get('normalized_longitude'), cell.get('value')
    valid_coordinates = all(isinstance(v, (int, float)) and math.isfinite(v) for v in (lat, lon))
    checks = {'native_time_structurally_verified': observation.get('native_time_status') == 'structurally_verified',
        'centre_is_NCEP': h.get('centre') == 7,
        'native_parameter': (h.get('discipline'), h.get('parameterCategory'), h.get('parameterNumber'))
            == ((2, 0, 192) if soil else (0, 1, 7)),
        'native_subset_grid': geometry.get('gridType') in ('regular_gg', 'reduced_gg')
            and geometry.get('N') == (288 if job['dataset'] == 'd093001' else 440)
            and type(geometry.get('numberOfPoints')) is int and 1 <= geometry['numberOfPoints'] <= 512,
        'subset_inside_box': all(key in extent for key in ('south', 'north', 'west', 'east'))
            and extent['south'] >= box['slat']-tol and extent['north'] <= box['nlat']+tol
            and extent['west'] >= box['wlon']-tol and extent['east'] <= box['elon']+tol,
        'nearest_global_cell': valid_coordinates and abs(lat-expected['latitude']) <= tol
            and abs((lon-expected['longitude']+180)%360-180) <= tol,
        'unmasked_nearest': cell.get('masked') is False,
        'finite_physical_value': isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value >= 0 and (not soil or value <= 1),
        'native_units': native._normalized_units(h.get('units')) in
            ({'m3m-3', 'fraction', 'proportion', '~', 'numeric', '1'} if soil else {'kgm-2s-1', 'mms-1'})}
    if selection is not None:
        checks['fixed_native_cell'] = checks.pop('nearest_global_cell')
        checks['fixed_recipe_observation_binding'] = observation.get('spatial_selection') == selection
    try:
        depth = native._depth(h) if soil else (None, None)
        checks['native_depth_or_surface'] = (math.isclose(depth[0], 0, abs_tol=1e-12)
            and math.isclose(depth[1], .1, abs_tol=1e-12)) if soil else h.get('typeOfFirstFixedSurface') == 1
    except (KeyError, TypeError, ValueError): checks['native_depth_or_surface'] = False
    checks['native_six_hour_product'] = False
    if time:
        reference, a, b = (stamp(time[key]) for key in ('reference_utc', 'start_utc', 'end_utc'))
        checks['native_six_hour_product'] = (time.get('time_role') == 'forecast'
            and b-reference == timedelta(hours=6) and time.get('valid_utc') == time.get('end_utc')
            and time.get('operator') == ('instantaneous' if soil else 'mean_rate')
            and a == (b if soil else reference) and reference.minute == reference.second == 0
            and reference.hour in (0, 6, 12, 18))
    return checks


def select_support(variable, time, day, allowed_days=DAYS):
    """Only the declared preceding/left-boundary record may be excluded."""
    start = day_start(day, allowed_days); end = start+timedelta(days=1)
    a, b = stamp(time['start_utc']), stamp(time['end_utc'])
    if variable == 'precipitation':
        if a >= start and b <= end and a < b: return 'selected', None
        if a == start-timedelta(hours=6) and b == start:
            return 'excluded', 'preceding_six_hour_interval_ending_at_day_start'
    elif variable == 'soil':
        if a == b and b in {start+timedelta(hours=h) for h in (6, 12, 18, 24)}:
            return 'selected', None
        if a == b == start: return 'excluded', 'left_boundary_soil_state_not_a_right_endpoint'
    else: raise ValueError('Unknown native variable role')
    raise ValueError('Unexpected native support outside the exact UTC-day recipe')


def compile_day(day, ppt_records, soil_records, *, allowed_days=DAYS):
    """Compare production PRATE integration with separate Decimal arithmetic."""
    start = day_start(day, allowed_days); end = start+timedelta(days=1)
    require(len(ppt_records) == len(soil_records) == 4, 'Exactly four PPT intervals and four soil endpoints are required')
    for records in (ppt_records, soil_records):
        supports = {(row['headers'].get('md5GridSection'), row['point']['latitude'],
                     row['point']['longitude'], row['point']['index']) for row in records}
        require(len(supports) == 1, 'Native spatial support changes within a daily variable')
    rows, ordered = [], sorted(ppt_records, key=lambda row: stamp(row['time']['start_utc']))
    cursor, decimal_amounts = start, []
    with localcontext() as context:
        context.prec = 50
        for row in ordered:
            time, value = row['time'], row['point']['value']
            a, b = stamp(time['start_utc']), stamp(time['end_utc'])
            require(a == cursor and b-a == timedelta(hours=6) and b <= end,
                    'PRATE UTC intervals have a gap, overlap, duplicate or wrong duration')
            require(type(value) in (int, float) and math.isfinite(value) and value >= 0,
                    'Invalid PRATE value')
            decimal_amounts.append(Decimal(str(value))*Decimal(int((b-a).total_seconds())))
            rows.append({'target_date': day, 'variable': 'precipitation',
                'quantity': native.PRECIP_QUANTITY, 'mapping_status': 'verified',
                'mapping_scope': 'native_PRATE_numeric_diagnostic_only',
                'representation': 'interval_rate', 'value': value, 'units': 'mm s-1', **time})
            cursor = b
        require(cursor == end, 'PRATE UTC-day coverage is incomplete')
        independent_ppt = float(sum(decimal_amounts, Decimal(0)))
        points, soil_values = set(), []
        for row in soil_records:
            time, value = row['time'], row['point']['value']
            a, b, valid = (stamp(time[key]) for key in ('start_utc', 'end_utc', 'valid_utc'))
            require(a == b == valid and b not in points, 'Duplicate or noninstantaneous soil endpoint')
            require(type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1,
                    'Invalid native SOILW fraction')
            points.add(b); soil_values.append(value)
        require(points == {start+timedelta(hours=h) for h in (6,12,18,24)}, 'Soil right endpoints are shifted or missing')
        independent_soil = float(sum((Decimal(str(v)) for v in soil_values), Decimal(0))/Decimal(4))
    production = native.integrate_precipitation(rows, day, allowed_days=allowed_days)
    production_soil = math.fsum(soil_values)/4
    require(math.isclose(production['precip_mm'], independent_ppt, rel_tol=RELATIVE_TOLERANCE,
                         abs_tol=ABSOLUTE_TOLERANCE), 'Independent PRATE arithmetic disagrees')
    require(math.isclose(production_soil, independent_soil, rel_tol=RELATIVE_TOLERANCE,
                         abs_tol=ABSOLUTE_TOLERANCE), 'Independent SOILW arithmetic disagrees')
    return {'target_date': day, 'native_prate_integral_mm': production['precip_mm'],
        'native_soilw_right_endpoint_mean': production_soil, 'soil_units': 'm3 m-3',
        'soil_depth_top_m': 0, 'soil_depth_bottom_m': .1, 'soil_phase': 'UNKNOWN',
        'precipitation_native_records': 4, 'soil_native_records': 4,
        'positive_precipitation_seen': production['positive_native_precipitation_seen'],
        'independent_reference': {'method': '50_digit_Decimal_rates_times_seconds_and_four_endpoint_mean',
            'native_prate_integral_mm': independent_ppt, 'native_soilw_right_endpoint_mean': independent_soil,
            'absolute_tolerance': ABSOLUTE_TOLERANCE, 'relative_tolerance': RELATIVE_TOLERANCE,
            'comparison_passed': True}, 'existing_soil_aggregate_helper_used': False,
        'existing_soil_aggregate_helper_reason': 'It requires approved total-water phase, which remains UNKNOWN',
        'qualification_scope': 'native_parameter_UTC_day_numeric_diagnostic_only',
        'historical_edition': 'UNKNOWN', 'historical_publication': 'UNKNOWN', 'source_adopted': False}


def analyze_days(draft, receipt, *, observer=None, geometry=None, spatial_recipe=None):
    require(isinstance(draft, dict) and isinstance(draft.get('jobs'), list) and len(draft['jobs']) == 4,
            'Exactly four daily jobs are required')
    require(receipt.get('complete') is True and isinstance(receipt.get('records'), list),
            'Daily native capture is incomplete')
    if spatial_recipe is None: spatial_recipe = draft.get('spatial_recipe')
    if spatial_recipe is not None:
        module = inspector.fixed_spatial_module()
        module.validate_recipe(spatial_recipe)
        require(draft.get('spatial_recipe') == spatial_recipe
                and draft.get('spatial_recipe_sha256') == module.recipe_digest(spatial_recipe),
                'Daily draft fixed spatial recipe identity changed')
    else:
        require('spatial_recipe_sha256' not in draft, 'Daily fixed spatial recipe is missing')
    jobs = {job['id']: job for job in draft['jobs']}
    require(len(jobs) == 4 and {(j['dataset'], j['variable']) for j in jobs.values()}
            == {(ds, var) for ds in TARGETS for var in ('precipitation', 'soil')}, 'Duplicate/missing daily job role')
    require(1 <= len(receipt['records']) <= 16, 'Daily file count exceeds the declared allowance')
    geometry = inspector._header_geometry if geometry is None else geometry
    grouped = {key: [] for key in jobs}; total_bytes = total_messages = 0; seen_files = set()
    # Preflight every identity and exact record boundary before decoding values.
    for item in receipt['records']:
        require(item['job'] in jobs and (item['job'], item['filename']) not in seen_files,
                'Unknown or duplicate daily native output')
        seen_files.add((item['job'], item['filename'])); evidence = item['body']
        require(type(evidence.get('bytes')) is int and 20 <= evidence['bytes'] <= MAX_FILE_BYTES
                and Path(evidence['path']).stat().st_size == evidence['bytes'], 'Native daily file exceeds its bound')
        require(total_bytes+evidence['bytes'] <= MAX_TOTAL_BYTES, 'Daily collection exceeds 8MiB')
        access.verify(evidence)
        raw = Path(evidence['path']).read_bytes(); messages = split_daily_messages(raw)
        total_bytes += len(raw); total_messages += len(messages)
        require(total_bytes <= MAX_TOTAL_BYTES and total_messages <= MAX_TOTAL_MESSAGES,
                'Daily collection exceeds its finite source/message bounds')
        grouped[item['job']].extend((evidence, item['filename'], offset, message) for offset, message in messages)
    reports, selected = [], {}
    for key, job in jobs.items():
        _, _, crosswalk = validate_job(job, spatial_recipe)
        selection = inspector.spatial_binding(job, spatial_recipe)
        decode = observer
        if decode is None:
            decode = (inspector._observe_bounded_message if selection is None else
                      lambda message, point: inspector.fixed_spatial_module().observe_fixed_message(message, selection))
        require(1 <= len(grouped[key]) <= 6, 'Missing or excessive records for one daily variable')
        records = []
        for evidence, filename, offset, message in grouped[key]:
            record = {'file': evidence, 'filename': filename, 'byte_offset': offset,
                'message_sha256': hashlib.sha256(message).hexdigest(), 'message_bytes': len(message),
                'checks': {}, 'selection': 'unqualified', 'exclusion_reason': None}
            try:
                geo = geometry(message)
                require(type(geo.get('numberOfPoints')) is int and 1 <= geo['numberOfPoints'] <= 512,
                        'Native geometry exceeds the 512-point pre-value bound')
                observation = decode(message, point=native.SITE)
                record.update(observation=observation, native_subset_geometry=geo)
                checks = record_checks(job, observation, geo, spatial_recipe); record['checks'] = checks
                require(all(checks.values()), 'Native parameter/time/geometry/value checks failed')
                role, reason = select_support(job['variable'], observation['time'], job['target_date'])
                record.update(selection=role, exclusion_reason=reason)
            except Exception as error:
                record['analysis_error'] = {'type': type(error).__name__, 'reason': str(error)}
            records.append(record)
        chosen = [row['observation'] for row in records if row['selection'] == 'selected']
        excluded = [row for row in records if row['selection'] == 'excluded']
        qualified = len(chosen) == 4 and len(excluded) <= 1 and all(row['selection'] != 'unqualified' for row in records)
        selected[(job['target_date'], job['variable'])] = chosen
        reports.append({'job': key, 'dataset': job['dataset'], 'variable': job['variable'],
            'target_date': job['target_date'], 'records': records, 'selected_count': len(chosen),
            'excluded_count': len(excluded), 'native_parameter_records_qualified': qualified,
            'diagnostic_crosswalk': crosswalk})
    daily = []
    for day in DAYS:
        related = [r for r in reports if r['target_date'] == day]
        item = {'target_date': day, 'numerical_UTC_day_diagnostic_qualified': False}
        if all(row['native_parameter_records_qualified'] for row in related):
            try:
                item.update(compile_day(day, selected[(day, 'precipitation')], selected[(day, 'soil')]))
                item['numerical_UTC_day_diagnostic_qualified'] = True
            except Exception as error: item['analysis_error'] = {'type': type(error).__name__, 'reason': str(error)}
        daily.append(item)
    report = {'kind': 'gdex_cfs_two_UTC_day_native_parameter_diagnostics', 'reports': reports, 'daily': daily,
        'all_numeric_UTC_days_qualified': all(row['numerical_UTC_day_diagnostic_qualified'] for row in daily),
        'numerical_UTC_day_diagnostic_count': sum(row['numerical_UTC_day_diagnostic_qualified'] for row in daily),
        'source_files': len(seen_files), 'source_bytes': total_bytes, 'native_records_retained': total_messages,
        'unresolved_evidence': {'total_water_phase': 'UNKNOWN', 'parent_subset_lineage': 'UNKNOWN',
            'historical_edition': 'UNKNOWN', 'historical_publication': 'UNKNOWN',
            'source_physical_crosswalk_approved': False}, 'source_adopted': False,
        'production_inputs_replaced': False, 'network_requests': 0, 'credentials_read': False, 'model_fits_started': 0}
    if spatial_recipe is not None:
        report.update(spatial_recipe_sha256=inspector.fixed_spatial_module().recipe_digest(spatial_recipe),
                      spatial_selections={job['id']: job['spatial_selection'] for job in jobs.values()})
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--draft', required=True); parser.add_argument('--receipt', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args(argv)
    result = analyze_days(access.read_json(args.draft), access.read_json(args.receipt))
    access.immutable_json(Path(args.output), result)
    print(json.dumps({'all_numeric_UTC_days_qualified': result['all_numeric_UTC_days_qualified'],
                      'network_requests': 0, 'source_adopted': False}))
    return 0 if result['all_numeric_UTC_days_qualified'] else 2


if __name__ == '__main__': raise SystemExit(main())
