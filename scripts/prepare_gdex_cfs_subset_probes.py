#!/usr/bin/env python3
"""Build four source-bound CFS diagnostic subset drafts entirely offline.

This module never submits a job, reads credentials or opens a network socket.
Native-format default behavior is an explicitly tentative empirical probe: no
conversion/regridding is requested and only actual native GRIB2 is acceptable.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path

DATASETS = {
    'd093001': {'family': 'early', 'legacy': 'ds093.1', 'day': '1993-01-01',
        'griddef': '1152:576:89.761N:0E:89.761S:359.688E:0.312:288',
        'nx': 1152, 'ny': 576},
    'd094001': {'family': 'modern', 'legacy': 'ds094.1', 'day': '2020-09-30',
        'griddef': '1760:880:89.844N:0E:89.844S:359.795E:0.205:440',
        'nx': 1760, 'ny': 880},
}
SITE = (37.0443931, -122.072464)
BBOX = {'nlat': '37.3', 'slat': '36.8', 'wlon': '-122.4', 'elon': '-121.8'}
CONTROL_KEYS = {'dataset', 'date', 'param', 'level', 'product', 'gridproj',
                'griddef', 'nlat', 'slat', 'wlon', 'elon'}
VARIABLES = {
    'precipitation': {'param': 'PRATE', 'description': 'Precipitation rate',
        'product': '6-hour Average (initial+0 to initial+6)',
        'level': 'SFC', 'value': '0', 'control_level': 'SFC:0', 'short': 'prate'},
    'soil': {'param': 'SOILW', 'description': 'Volumetric soil moisture content',
        'product': '6-hour Forecast', 'level': 'DBLL', 'value': '0.1,0',
        'control_level': 'DBLL:0.1,0', 'short': 'soil'},
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def identity(path):
    path = Path(path).resolve()
    require(path.is_file(), 'Missing retained evidence file')
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path):
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, 'Duplicate JSON evidence key')
            result[key] = value
        return result
    def invalid(_):
        raise ValueError('Nonfinite JSON evidence value')
    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique, parse_constant=invalid)


def bound_body(record):
    require(isinstance(record, dict) and set(record) == {'path', 'bytes', 'sha256'},
            'Malformed retained body identity')
    require(identity(record['path']) == record, 'Retained body identity changed')
    return read(record['path'])


def envelope(payload):
    require(isinstance(payload, dict) and payload.get('status') == 'ok'
        and type(payload.get('http_response')) is int and payload['http_response'] == 200
        and payload.get('error_messages') == [] and 'https_response' not in payload
        and 'result' not in payload and 'messages' not in payload
        and isinstance(payload.get('data'), dict), 'Unqualified current API success envelope')
    return payload['data']


@lru_cache(maxsize=4)
def gaussian_latitudes(n):
    """Compute the advertised global Gaussian geometry, not observed GRIB cells."""
    require(type(n) is int and n > 0 and n % 2 == 0, 'Expected an even Gaussian latitude count')
    positive = []
    for index in range(1, n // 2 + 1):
        root = math.cos(math.pi * (index - .25) / (n + .5))
        for _ in range(30):
            previous, current = 1., root
            for degree in range(2, n + 1):
                previous, current = current, ((2 * degree - 1) * root * current - (degree - 1) * previous) / degree
            derivative = n * (root * current - previous) / (root * root - 1)
            delta = current / derivative
            root -= delta
            if abs(delta) < 2e-15:
                break
        else:
            raise ValueError('Advertised Gaussian geometry did not resolve')
        positive.append(math.degrees(math.asin(root)))
    return tuple(positive + [-value for value in reversed(positive)])


def spatial_scope(spec):
    """Ensure the fixed box includes the spherical nearest advertised grid cell."""
    site_lat, site_lon = SITE
    nx = spec['nx']; spacing = 360. / nx
    location = (site_lon % 360) / spacing
    longitude_indices = {math.floor(location) % nx, math.ceil(location) % nx}
    candidates = []
    for lat in gaussian_latitudes(spec['ny']):
        for index in longitude_indices:
            lon = index * spacing
            difference = math.radians((lon - site_lon + 180) % 360 - 180)
            cosine = (math.sin(math.radians(lat)) * math.sin(math.radians(site_lat))
                + math.cos(math.radians(lat)) * math.cos(math.radians(site_lat)) * math.cos(difference))
            candidates.append((cosine, lat, (lon + 180) % 360 - 180, index))
    cosine, lat, lon, index = max(candidates)
    require(float(BBOX['slat']) < lat < float(BBOX['nlat'])
        and float(BBOX['wlon']) < lon < float(BBOX['elon']),
        'Fixed bounding box omits the nearest advertised Gaussian cell')
    return {'reference_point': list(SITE), 'bbox': BBOX.copy(),
        'selection_rule': 'nearest_spherical_no_land_or_mask_substitution',
        'advertised_geometry_nearest': {'latitude': lat, 'longitude': lon,
            'longitude_index': index, 'distance_km': 6371.0088 * math.acos(max(-1., min(1., cosine)))},
        'geometry_method': 'Legendre_Gaussian_latitudes_global_cyclic_longitudes',
        'native_cell_identity_qualified': False,
        'require_actual_native_nearest_and_bbox_check': True,
        'interpolation_requested': False, 'ocean_or_mask_replacement_authorized': False}


def selected_row(rows, dataset, variable):
    spec, rule = DATASETS[dataset], VARIABLES[variable]
    matches = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        if (row.get('param') != rule['param'] or row.get('param_description') != rule['description']
                or row.get('product') != rule['product'] or row.get('gridproj') != 'gaussLatLon'
                or row.get('griddef') != spec['griddef'] or row.get('native_format') != 'WMO_GRIB2'):
            continue
        levels = row.get('levels')
        require(isinstance(levels, list), 'Selected parameter has no layer list')
        level_matches = [(i, level) for i, level in enumerate(levels) if isinstance(level, dict)
            and level.get('level') == rule['level'] and level.get('level_value') == rule['value']]
        if len(level_matches) != 1:
            continue
        level_index, level = level_matches[0]
        if variable == 'precipitation':
            require(row.get('units') == 'kg m^-2 s^-1'
                and row.get('standard_name') == 'precipitation_flux'
                and level.get('level_description') == 'Ground or water surface',
                'Precipitation identity/units differ')
        else:
            require(level.get('units') == 'm' and level.get('level_description') == 'Depth below land surface',
                'Soil layer definition differs')
        start, end = row.get('start_date'), row.get('end_date')
        require(type(start) is int and type(end) is int, 'Missing parameter coverage dates')
        target = int(spec['day'].replace('-', '') + '0600')
        require(start <= target <= end, 'Selected product does not cover the target probe')
        matches.append((index, row, level_index, level))
    require(len(matches) == 1, 'Selected parameter/product/grid/layer is missing or ambiguous')
    return matches[0]


def template_info(receipt):
    require(receipt.get('all_metadata_complete') is True
        and receipt.get('source_adopted') is False and receipt.get('subset_submitted') is False
        and receipt.get('native_downloaded') is False, 'Incomplete or adopted access receipt')
    result = {}
    for dataset, spec in DATASETS.items():
        url = f'https://gdex.ucar.edu/api/control_file_template/{dataset}/'
        records = [r for r in receipt.get('records', []) if r.get('url') == url]
        require(len(records) == 1 and records[0].get('complete') is True,
                'Missing qualified dataset template')
        record = records[0]; data = envelope(bound_body(record['body']))
        text = data.get('template')
        require(isinstance(text, str) and text, 'Missing retained provider template')
        documented, active = {}, {}
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            commented = line.startswith('#')
            line = line.lstrip('#').strip()
            require('=' in line, 'Malformed provider template')
            key, value = [piece.strip() for piece in line.split('=', 1)]
            require(key not in documented, 'Duplicate provider template key')
            documented[key] = value
            if not commented:
                active[key] = value
        require(active.get('dataset') == spec['legacy'] and CONTROL_KEYS <= set(documented),
                'Provider template does not document the exact requested control keys')
        result[dataset] = {'body': record['body'], 'documented_fields': sorted(documented),
            'native_format_requirement': 'WMO_GRIB2',
            'oformat_example': documented.get('oformat'), 'conversion_control_omitted': True,
            'provider_default_behavior': 'tentative_empirical_format_probe'}
    return result


def build(selector_receipt, template_receipt, provider_readme):
    selector_receipt, template_receipt, provider_readme = map(Path,
        (selector_receipt, template_receipt, provider_readme))
    selectors, access = read(selector_receipt), read(template_receipt)
    require(selectors.get('kind') == 'cfs_exact_selector_execution' and selectors.get('complete') is True
        and selectors.get('source_adopted') is False and selectors.get('native_fields') == 0
        and selectors.get('model_fits') == 0, 'Selector capture is not the completed diagnostic metadata stage')
    text = provider_readme.read_text()
    require('POST https://gdex.ucar.edu/api/submit' in text and 'Control File Template' in text,
        'Retained provider API protocol evidence is missing')
    templates = template_info(access)
    jobs = []
    for dataset, spec in DATASETS.items():
        results = [r for r in selectors.get('results', []) if r.get('dataset') == dataset]
        require(len(results) == 1, 'Duplicate or missing selector dataset')
        source = results[0]['body']; data = envelope(bound_body(source))
        require(data.get('dsid') == dataset and data.get('subsetting_available') is True
            and isinstance(data.get('data'), list), 'Selector metadata collection identity differs')
        spatial = spatial_scope(spec)
        day = spec['day']; date = day.replace('-', '')
        for variable, rule in VARIABLES.items():
            row_index, row, level_index, level = selected_row(data['data'], dataset, variable)
            control = {'dataset': spec['legacy'], 'date': date+'0000/to/'+date+'0600',
                'param': rule['param'], 'level': rule['control_level'], 'product': rule['product'],
                'gridproj': row['gridproj'], 'griddef': row['griddef'], **BBOX}
            require(set(control) == CONTROL_KEYS and all(isinstance(v, str) for v in control.values()),
                'Unexpected or non-string submission control')
            jobs.append({'id': f"cfs_{spec['family']}_{rule['short']}_probe", 'dataset': dataset,
                'variable': variable, 'control': control,
                'selected_metadata': {'body': source, 'row_json_pointer': f'/data/data/{row_index}',
                    'row_sha256': hashlib.sha256(canonical(row)).hexdigest(),
                    'level_json_pointer': f'/data/data/{row_index}/levels/{level_index}',
                    'row': row, 'selected_level': level},
                'provider_template': templates[dataset], 'spatial_scope': spatial,
                'scientific_target': {'day': day, 'initialization_utc': day+'T00:00:00Z',
                    'start_utc': day+('T00:00:00Z' if variable == 'precipitation' else 'T06:00:00Z'),
                    'end_utc': day+'T06:00:00Z',
                    'expected_operator': 'mean_rate' if variable == 'precipitation' else 'instantaneous',
                    'date_control_semantics': 'UNKNOWN_initialization_vs_validity',
                    'scope': 'bounded_00_to_06_diagnostic_extract_select_exact_native_record_after_decode'},
                'native_output_policy': {'conversion_requested': False, 'regridding_requested': False,
                    'oformat_control': None, 'required_actual_format': 'WMO_GRIB2',
                    'native_output_format_selection_qualified': False,
                    'reason': 'No conversion requested; provider default is a bounded empirical format probe',
                    'accept_generated_GRIB_without_parent_and_header_checks': False},
                'diagnostic_subset_submission_ready': True,
                'native_semantics_qualified': False, 'historical_edition': 'UNKNOWN',
                'historical_publication': 'UNKNOWN', 'source_adopted': False})
    return {'kind': 'gdex_cfs_four_diagnostic_subset_drafts', 'schema_version': 1,
        'jobs': jobs, 'metadata_sources': {'selectors': identity(selector_receipt),
            'access_templates': identity(template_receipt), 'provider_readme': identity(provider_readme),
            'builder': identity(__file__)},
        'maximum_listed_output_bytes_all_jobs': 8 * 1024**2,
        'maximum_output_fields_accepted_without_further_review': 4,
        'required_post_download_gates': ['actual_native_GRIB2_format_and_complete_message_integrity',
            'exact_source_parameter_table_process_phase_depth_units',
            'exact_initialization_statistical_bounds_and_validity',
            'actual_native_grid_nearest_cell_and_mask_no_replacement',
            'parent_subset_lineage_no_undocumented_conversion_or_regridding'],
        'jobs_submitted': 0, 'network_requests': 0, 'credentials_read': False,
        'source_adopted': False, 'model_fits_started': 0,
        'complete_UTC_days_qualified': 0,
        'scope': 'four_diagnostic_native_format_probes_not_daily_or_historical_source_qualification'}


def write_immutable(output, report):
    output = Path(output).resolve()
    require(any(part.endswith('_runtime') for part in output.parts[:-1]), 'Draft output must be outside Git in a runtime')
    output.parent.mkdir(parents=True, exist_ok=True)
    raw = canonical(report)
    if output.exists():
        require(output.read_bytes() == raw, 'Refusing to overwrite a different frozen subset draft')
        return
    with output.open('xb') as stream:
        stream.write(raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selector-receipt', type=Path, required=True)
    parser.add_argument('--template-receipt', type=Path, required=True)
    parser.add_argument('--provider-readme', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    report = build(args.selector_receipt, args.template_receipt, args.provider_readme)
    write_immutable(args.output, report)
    print(json.dumps({'output': str(args.output.resolve()), 'jobs': len(report['jobs']),
        'network_requests': 0, 'jobs_submitted': 0, 'credentials_read': False}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
