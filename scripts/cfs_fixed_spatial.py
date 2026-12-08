#!/usr/bin/env python3
"""Offline fixed CFS spatial proposals from bounded retained bitmap samples.

No native LAND mask is inferred. Soil eligibility concerns only the retained
samples; geographic suitability, full-history support and source adoption are
separate decisions. Missing or invalid later values never cause cell switching.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path
import sys

import cfs_native_weather as native
import inspect_gdex_cfs_probe_outputs as inspector
import prepare_gdex_cfs_subset_probes as original

RADIUS_KM = 25.0
COORDINATE_TOLERANCE_DEGREES = inspector.COORDINATE_TOLERANCE_DEGREES
VARIABLES = ('precipitation', 'soil')
DATASETS = tuple(original.DATASETS)
RULE = 'fixed_native_cell_no_substitution'


def execution_modules():
    """All project modules that must join a prospective source freeze."""
    return (sys.modules[__name__], native, inspector, original)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def recipe_digest(recipe):
    return hashlib.sha256(canonical(recipe)).hexdigest()


def _identity(path):
    path = Path(path).resolve(); raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def _bound(item):
    require(isinstance(item, dict) and set(item) == {'path', 'bytes', 'sha256'},
            'Malformed retained evidence identity')
    require(_identity(item['path']) == item, 'Retained evidence identity changed')
    return Path(item['path']).read_bytes()


def grid_for(dataset):
    require(dataset in DATASETS, 'Unsupported CFS native cohort')
    spec = original.DATASETS[dataset]
    return {'gridType': 'regular_gg', 'N': spec['ny']//2,
            'nx': spec['nx'], 'ny': spec['ny']}


def _node(dataset, row, column):
    grid = grid_for(dataset)
    require(type(row) is int and type(column) is int and 0 <= row < grid['ny']
            and 0 <= column < grid['nx'], 'Invalid global Gaussian node identifier')
    latitude = original.gaussian_latitudes(grid['ny'])[row]
    longitude = ((column*360/grid['nx']+180)%360)-180
    return {'global_row': row, 'global_column': column, 'latitude': latitude,
            'longitude': longitude, 'distance_km': native._distance(latitude, longitude, native.SITE)}


def nodes_in_radius(dataset):
    """Enumerate the entire analytic grid inside the prospectively fixed radius.

    Meridional distance is a lower bound at a fixed latitude. Every longitude
    of every remaining row is examined; the retained bbox is not the search
    domain and cannot silently omit a closer candidate.
    """
    grid = grid_for(dataset); result = []
    for row, latitude in enumerate(original.gaussian_latitudes(grid['ny'])):
        if native._distance(latitude, native.SITE[1], native.SITE) > RADIUS_KM:
            continue
        for column in range(grid['nx']):
            node = _node(dataset, row, column)
            if node['distance_km'] <= RADIUS_KM:
                result.append(node)
    require(result, 'No native cell falls within the fixed 25km radius')
    return sorted(result, key=lambda node: (node['distance_km'], node['global_row'], node['global_column']))


def _global_id(dataset, latitude, longitude):
    grid = grid_for(dataset); tol = COORDINATE_TOLERANCE_DEGREES
    require(math.isfinite(latitude) and math.isfinite(longitude), 'Nonfinite native coordinate')
    latitudes = original.gaussian_latitudes(grid['ny'])
    row = min(range(grid['ny']), key=lambda index: abs(latitudes[index]-latitude))
    column = round((longitude % 360)*grid['nx']/360) % grid['nx']
    expected = _node(dataset, row, column)
    require(abs(expected['latitude']-latitude) <= tol
        and abs((expected['longitude']-longitude+180)%360-180) <= tol,
        'Native coordinate differs from the declared full Gaussian grid')
    return row, column


def _snapshot(raw, dataset, *, values=False):
    """Bound before coordinate/value unpacking; identify nodes independently."""
    import eccodes as codes
    require(isinstance(raw, bytes) and len(raw) <= inspector.MAX_FILE_BYTES,
            'Native field exceeds its bounded file allowance')
    native.validate_message(raw)
    handle = codes.codes_new_from_message(raw)
    try:
        count = codes.codes_get_long(handle, 'numberOfPoints')
        require(type(count) is int and 1 <= count <= inspector.MAX_SUBSET_POINTS,
                'Native subset exceeds 512 points')
        grid = grid_for(dataset)
        require(codes.codes_get_string(handle, 'gridType') == grid['gridType']
            and codes.codes_get_long(handle, 'N') == grid['N'],
            'Native Gaussian grid/cohort mismatch')
        latitudes = [float(value) for value in codes.codes_get_array(handle, 'latitudes')]
        longitudes = [float(value) for value in codes.codes_get_array(handle, 'longitudes')]
        require(len(latitudes) == len(longitudes) == count, 'Native coordinate length mismatch')
        ids = [_global_id(dataset, lat, lon) for lat, lon in zip(latitudes, longitudes)]
        require(len(set(ids)) == count, 'Duplicate native global node in subset')
        headers = {key: native._get(codes, handle, key, 'int') for key in native.INT_KEYS}
        headers.update({key: native._get(codes, handle, key, 'str') for key in native.STRING_KEYS})
        headers.update({key: native._get(codes, handle, key, 'float') for key in native.DOUBLE_KEYS})
        require(headers.get('centre') == 7 and headers.get('edition') == 2,
                'Unexpected native source or GRIB edition')
        bitmap = ([int(value) for value in codes.codes_get_array(handle, 'bitmap')]
                  if headers.get('bitmapPresent') == 1 else [1]*count)
        require(len(bitmap) == count and all(value in (0, 1) for value in bitmap),
                'Invalid bounded native bitmap')
        result = {'headers': headers, 'global_ids': ids, 'latitudes': latitudes,
            'longitudes': longitudes, 'bitmap': bitmap, 'grid': grid,
            'message_sha256': hashlib.sha256(raw).hexdigest(), 'message_bytes': len(raw)}
        if values:
            result['values'] = [float(value) for value in codes.codes_get_array(handle, 'values')]
            require(len(result['values']) == count, 'Native value length mismatch')
        return result
    finally:
        codes.codes_release(handle)


def _descriptor(dataset, variable, node):
    return {'mode': 'fixed_native_cell', 'dataset': dataset, 'variable': variable,
        'latitude': node['latitude'], 'longitude': node['longitude'],
        'global_row': node['global_row'], 'global_column': node['global_column'],
        'grid': grid_for(dataset), 'reference_point': list(native.SITE), 'radius_km': RADIUS_KM,
        'selection_rule': RULE,
        'policy': 'original_geometric_nearest_preserved' if variable == 'precipitation'
                  else 'nearest_soil_supported_in_frozen_25km_radius',
        'support_basis': 'geometric' if variable == 'precipitation'
                         else 'retained_soil_bitmap_samples_only',
        'land_class': 'UNKNOWN', 'source_adopted': False}


def _candidate_selection(candidates):
    eligible = [node for node in candidates if node['soil_supported']]
    require(eligible, 'No soil-supported cell within the fixed 25km radius; expansion is not authorized')
    return min(eligible, key=lambda node: (node['distance_km'], node['global_row'], node['global_column']))


def _source_field(snapshot, variable, job):
    """Check the sampled layer/product before using its bitmap as evidence."""
    h = snapshot['headers']; soil = variable == 'soil'
    require((h.get('discipline'), h.get('parameterCategory'), h.get('parameterNumber'))
        == ((2, 0, 192) if soil else (0, 1, 7)), 'Unexpected native parameter in original capture')
    if soil:
        top, bottom = native._depth(h)
        require(math.isclose(top, 0, abs_tol=1e-12) and math.isclose(bottom, .1, abs_tol=1e-12),
                'Sample bitmap is not from the requested 0–0.1m soil layer')
    else:
        require(h.get('typeOfFirstFixedSurface') == 1, 'Sample PPT is not a surface field')
    units = native._normalized_units(h.get('units'))
    require(units in ({'m3m-3','fraction','proportion','~','numeric','1'} if soil else {'kgm-2s-1','mms-1'}),
            'Native sample units differ from the diagnostic field contract')
    time = native.native_time(h)
    reference, start, end = (inspector._stamp(time[key]) for key in ('reference_utc','start_utc','end_utc'))
    require(time['time_role'] == 'forecast' and (end-reference).total_seconds() == 21600
        and start == (end if soil else reference)
        and time['operator'] == ('instantaneous' if soil else 'mean_rate'),
        'Sample bitmap/product is not the requested six-hour native forecast')
    target, _, target_end = inspector._job(job)
    require(end in (target, target_end), 'Sample time lies outside the original valid00/06 diagnostic request')


def validate_recipe(recipe):
    require(isinstance(recipe, dict) and recipe.get('kind') == 'cfs_fixed_soil_spatial_recipe'
        and recipe.get('schema_version') == 1 and recipe.get('reference_point') == list(native.SITE)
        and type(recipe.get('radius_km')) in (int, float) and recipe['radius_km'] == RADIUS_KM
        and recipe.get('source_adopted') is False and recipe.get('fitting_authorized') is False
        and recipe.get('geographic_suitability_approved') is False
        and recipe.get('native_land_mask_qualified') is False
        and recipe.get('full_history_support_qualified') is False
        and recipe.get('eligibility_basis') == 'retained_soil_bitmap_samples_only_not_a_static_land_mask',
        'Invalid, adopted or out-of-scope fixed spatial recipe')
    require(set(recipe.get('cohorts', {})) == set(DATASETS), 'Missing/extra native cohorts')
    for dataset in DATASETS:
        cohort = recipe['cohorts'][dataset]; expected = nodes_in_radius(dataset)
        candidates = cohort.get('radius_candidates')
        sample_hashes = cohort.get('soil_sample_message_sha256')
        require(cohort.get('grid') == grid_for(dataset)
            and cohort.get('candidate_domain_complete') is True
            and isinstance(candidates, list) and len(candidates) == len(expected)
            and isinstance(sample_hashes, list) and len(sample_hashes) >= 2
            and len(set(sample_hashes)) == len(sample_hashes), 'Incomplete native candidate/mask domain')
        require(all(isinstance(value, str) and len(value) == 64
                    and all(c in '0123456789abcdef' for c in value) for value in sample_hashes),
                'Malformed source message digest')
        for candidate, node in zip(candidates, expected):
            require(all(candidate.get(key) == value for key, value in node.items()),
                    'Omitted, reordered or altered closer native candidate')
            samples = candidate.get('soil_samples')
            require(isinstance(samples, list) and len(samples) == len(sample_hashes)
                and [sample.get('message_sha256') for sample in samples] == sample_hashes
                and all(type(sample.get('bitmap')) is int and sample['bitmap'] in (0, 1) for sample in samples),
                'Candidate has incomplete/invalid sampled bitmap evidence')
            require(candidate.get('soil_supported') is all(sample['bitmap'] == 1 for sample in samples),
                    'Sample support flag differs from retained bitmaps')
        selections = cohort.get('selections', {})
        require(set(selections) == set(VARIABLES), 'Missing/extra variable selections')
        for variable, node in (('precipitation', expected[0]), ('soil', _candidate_selection(candidates))):
            require(selections[variable] == _descriptor(dataset, variable, node),
                    'Selection differs from fixed geometry/bitmap rule')
    return recipe


def selection_for(recipe, dataset, variable):
    validate_recipe(recipe)
    require(dataset in DATASETS and variable in VARIABLES, 'Unsupported fixed spatial selection')
    result = copy.deepcopy(recipe['cohorts'][dataset]['selections'][variable])
    result['recipe_sha256'] = recipe_digest(recipe)
    return result


def verify_recipe_evidence(recipe):
    """Rebuild once from bound raw files; internal bitmap flags are not proof.

    Call before freezing a new plan and at its day gate, rather than on every
    per-field lookup. Geography evidence is hash-bound here but its scientific
    suitability is deliberately not approved by this numerical reconstruction.
    """
    validate_recipe(recipe)
    for key in ('original_draft', 'original_capture_receipt'):
        _bound(recipe[key])
    require(isinstance(recipe.get('retained_source_files'), list)
        and isinstance(recipe.get('geography_evidence'), list), 'Missing retained recipe evidence')
    for item in recipe['retained_source_files']+recipe['geography_evidence']:
        _bound(item)
    rebuilt = build_recipe(recipe['original_draft']['path'], recipe['original_capture_receipt']['path'])
    rebuilt['geography_evidence'] = copy.deepcopy(recipe['geography_evidence'])
    require(recipe == rebuilt, 'Fixed recipe differs from deterministic retained-raw bitmap/geometry reconstruction')
    return recipe


def _validate_selection(selection):
    require(isinstance(selection, dict) and selection.get('dataset') in DATASETS
            and selection.get('variable') in VARIABLES, 'Unsupported fixed cell descriptor')
    dataset, variable = selection['dataset'], selection['variable']
    expected = _descriptor(dataset, variable, _node(dataset, selection.get('global_row'), selection.get('global_column')))
    actual = dict(selection); digest = actual.pop('recipe_sha256', None)
    require(actual == expected and isinstance(digest, str) and len(digest) == 64
            and all(c in '0123456789abcdef' for c in digest), 'Fixed cell descriptor changed')
    require(native._distance(expected['latitude'], expected['longitude'], native.SITE) <= RADIUS_KM,
            'Fixed cell lies outside the prospective radius')
    return dataset


def observe_fixed_message(raw, selection, observer=None):
    """Read the declared coordinate in each subset; never search another cell."""
    dataset = _validate_selection(selection)
    snapshot = _snapshot(raw, dataset, values=True)
    target = (selection['global_row'], selection['global_column'])
    require(snapshot['global_ids'].count(target) == 1, 'Fixed native cell absent/ambiguous in this subset')
    index = snapshot['global_ids'].index(target)
    masked = snapshot['bitmap'][index] == 0
    value = None if masked else snapshot['values'][index]
    require(value is None or math.isfinite(value), 'Unmasked fixed native value is nonfinite; no substitution')
    latitude, longitude = snapshot['latitudes'][index], snapshot['longitudes'][index]
    point = {'latitude': latitude, 'longitude': longitude, 'normalized_longitude': (longitude+180)%360-180,
        'index': index, 'global_row': target[0], 'global_column': target[1],
        'distance_km': native._distance(latitude, longitude, native.SITE),
        'masked': masked, 'value': value, 'selection_rule': RULE,
        'search_method': 'exact_declared_global_node_located_by_native_coordinates'}
    if observer is not None:
        observed = observer(raw, point=(selection['latitude'], selection['longitude']))
        require(observed.get('message_sha256') == snapshot['message_sha256']
            and observed.get('headers') == snapshot['headers'], 'Injected observer differs from native source headers')
    headers = snapshot['headers']
    try:
        time = native.native_time(headers); status, reason = 'structurally_verified', None
    except ValueError as error:
        time, status, reason = None, 'unresolved', str(error)
    return {'kind': 'cfs_native_message_observation', 'schema_version': 1,
        'message_sha256': snapshot['message_sha256'], 'message_bytes': len(raw),
        'headers': headers, 'point': point, 'reference_point': list(native.SITE),
        'time': time, 'native_time_status': status, 'native_time_reason': reason,
        'mapping_status': 'unreviewed', 'qualification_role': 'fixed_spatial_diagnostic_only',
        'spatial_selection': copy.deepcopy(selection), 'historical_edition_identity_proven': False,
        'source_recipe_adopted': False}


def build_recipe(draft_path, capture_receipt_path, *, geography_evidence=None):
    """Create a proposed recipe; all candidate masks must already be retained."""
    draft_path, capture_receipt_path = map(Path, (draft_path, capture_receipt_path))
    draft = original.read(draft_path); receipt = original.read(capture_receipt_path)
    require(draft.get('kind') == 'gdex_cfs_four_diagnostic_subset_drafts'
        and draft.get('source_adopted') is False and draft.get('model_fits_started') == 0
        and receipt.get('kind') == 'gdex_four_job_native_capture' and receipt.get('complete') is True
        and receipt.get('source_adopted') is False and receipt.get('model_fits_started') == 0,
        'Expected original unadopted diagnostic evidence')
    require(isinstance(draft.get('jobs'), list) and len(draft['jobs']) == 4,
            'Exactly four original diagnostic jobs required')
    jobs = {job['id']: job for job in draft['jobs']}
    require(len(jobs) == 4 and {(job['dataset'], job['variable']) for job in jobs.values()}
        == {(ds, variable) for ds in DATASETS for variable in VARIABLES}, 'Four original variable/cohort roles required')
    for job in jobs.values():
        target, _, _ = inspector._job(job)
        require(target.isoformat()[:10] == original.DATASETS[job['dataset']]['day'],
                'Original diagnostic job date/cohort changed')
    for evidence in draft.get('metadata_sources', {}).values():
        _bound(evidence)
    snapshots = {ds: {variable: [] for variable in VARIABLES} for ds in DATASETS}
    source_files = []; total_bytes = total_messages = 0
    require(isinstance(receipt.get('records'), list) and 1 <= len(receipt['records']) <= 16,
            'Original native file count exceeds its bounded scope')
    for row in receipt['records']:
        require(row['job'] in jobs, 'Unknown original capture job')
        job = jobs[row['job']]; raw = _bound(row['body']); source_files.append(row['body'])
        total_bytes += len(raw)
        require(total_bytes <= inspector.MAX_COLLECTION_BYTES, 'Original raw evidence exceeds 8MiB')
        for message in inspector.split_messages(raw):
            total_messages += 1
            require(total_messages <= inspector.MAX_COLLECTION_MESSAGES, 'Original evidence exceeds eight messages')
            snapshot = _snapshot(message, job['dataset'])
            _source_field(snapshot, job['variable'], job)
            snapshots[job['dataset']][job['variable']].append(snapshot)
    cohorts = {}
    for dataset in DATASETS:
        sources = snapshots[dataset]['soil']
        require(len(sources) >= 2 and snapshots[dataset]['precipitation'], 'Missing original sampled fields')
        hashes = [source['message_sha256'] for source in sources]
        require(len(set(hashes)) == len(hashes), 'Duplicate original soil sample')
        candidates = []
        for node in nodes_in_radius(dataset):
            target = (node['global_row'], node['global_column']); samples = []
            for source in sources:
                require(source['global_ids'].count(target) == 1,
                        '25km candidate domain incomplete in retained subsets; no radius expansion or omission')
                index = source['global_ids'].index(target)
                samples.append({'message_sha256': source['message_sha256'], 'bitmap': source['bitmap'][index]})
            candidates.append(dict(node, soil_samples=samples,
                soil_supported=all(sample['bitmap'] == 1 for sample in samples)))
        nearest = candidates[0]
        for source in snapshots[dataset]['precipitation']:
            target = (nearest['global_row'], nearest['global_column'])
            require(source['global_ids'].count(target) == 1, 'Original nearest PPT cell is absent')
            require(source['bitmap'][source['global_ids'].index(target)] == 1,
                    'Original nearest PPT is masked; PPT replacement is not authorized')
        cohorts[dataset] = {'grid': grid_for(dataset), 'candidate_domain_complete': True,
            'radius_candidates': candidates, 'soil_sample_message_sha256': hashes,
            'selections': {'precipitation': _descriptor(dataset, 'precipitation', nearest),
                'soil': _descriptor(dataset, 'soil', _candidate_selection(candidates))}}
    geography = []
    if geography_evidence is not None:
        evidence = geography_evidence if isinstance(geography_evidence, dict) else _identity(geography_evidence)
        _bound(evidence); geography.append(evidence)
    recipe = {'kind': 'cfs_fixed_soil_spatial_recipe', 'schema_version': 1,
        'reference_point': list(native.SITE), 'radius_km': RADIUS_KM, 'cohorts': cohorts,
        'eligibility_basis': 'retained_soil_bitmap_samples_only_not_a_static_land_mask',
        'original_draft': _identity(draft_path), 'original_capture_receipt': _identity(capture_receipt_path),
        'retained_source_files': source_files, 'geography_evidence': geography,
        'geographic_suitability_approved': False, 'native_land_mask_qualified': False,
        'full_history_support_qualified': False, 'historical_edition': 'UNKNOWN',
        'source_adopted': False, 'fitting_authorized': False, 'network_requests': 0}
    return validate_recipe(recipe)
