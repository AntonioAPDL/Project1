#!/usr/bin/env python3
"""Bounded native GEFS daily comparison for two declared January 2021 days.

Default behavior prints the finite plan. Execution retrieves indexes and exact
selected GRIB field-message ranges, retaining one fixed cell and native evidence.
It does not fit models, change inputs or establish first historical publication.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import platform
import re
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.request import Request

import origin_bundle_gefs_prior_cycle as prior

legacy = prior.legacy
metadata = prior.metadata
TARGETS = ('2021-01-01', '2021-01-02')
LEADS = (54, 60, 66, 72)
MAXIMUM_BODY_BYTES = 60_000_000
INDEX_LIMIT = 128 * 1024
MESSAGE_LIMIT = 2 * 1024**2
REQUEST_TIMEOUT = 30
VERSION_EVIDENCE = (
    'GEFSv12 operational-era inference from the declared source dates and '
    'documented September 2020 change; process107 is not a unique version code')


def target_identity(target):
    day = prior.iso_day(target)
    origin = (day - timedelta(days=1)).isoformat()
    return {'target_date': target, 'study_origin': origin,
            'weather_issue_date': prior.weather_issue(origin),
            'information_cutoff_utc': prior.information_cutoff(origin).isoformat(),
            'interval_start_utc': target + 'T00:00:00Z',
            'interval_end_utc': (day + timedelta(days=1)).isoformat() + 'T00:00:00Z'}


def task_plan():
    return [{'target_date': target, 'member': member, 'lead_hours': lead,
             'object_url': legacy.object_url(target_identity(target)['weather_issue_date'], member, lead)}
            for target in TARGETS for member in prior.MEMBERS for lead in LEADS]


def plan(maximum_bytes=MAXIMUM_BODY_BYTES):
    if type(maximum_bytes) is not int or not 0 < maximum_bytes <= MAXIMUM_BODY_BYTES:
        raise ValueError('GEFS daily allowance must be a positive integer at most60000000')
    return {'kind': 'bounded_gefs_daily_comparison', 'schema_version': 1,
            'targets': [target_identity(target) for target in TARGETS],
            'time_contract': prior.CONTRACT, 'cell': legacy.CELL,
            'members': list(prior.MEMBERS), 'leads_hours': list(LEADS),
            'object_tasks': 248, 'selected_field_records': 496,
            'maximum_source_body_bytes': maximum_bytes, 'workers': 1, 'retries': 0,
            'index_maximum_bytes': INDEX_LIMIT, 'selected_message_maximum_bytes': MESSAGE_LIMIT,
            'source_version_evidence': VERSION_EVIDENCE,
            'first_publication_proven': False, 'cache_october_used': False,
            'full_multifield_object_fallback': False, 'model_fits_started': 0,
            'reference_replacement_authorized': False, 'source_recipe_adopted': False}


def retained_time(value, target):
    if not value:
        raise ValueError('Missing retained archive modification time')
    try:
        stamp = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        raise ValueError('Invalid retained archive modification time') from None
    if stamp.tzinfo is None or stamp > prior.information_cutoff(target_identity(target)['study_origin']):
        raise ValueError('Retained archive modification time is after the declared information cutoff')
    return stamp.isoformat()


def fetch_exact(url, budget, *, start=None, end=None, opener=None):
    """Refuse redirects/full-object fallbacks and reserve before reading a body.

    The required Content-Length bounds actual reads. A failed read may consume
    bytes internally before raising, so charge the remaining reserved allowance.
    Failed status/header checks leave bodies unread. There are no retries.
    """
    opener = metadata.open_metadata if opener is None else opener
    if start is None:
        if end is not None or not re.fullmatch(
                r'https://noaa-gefs-pds\.s3\.amazonaws\.com/gefs\.[0-9]{8}/00/atmos/pgrb2ap5/ge[cp][0-9]{2}\.t00z\.pgrb2a\.0p50\.f[0-9]{3}\.idx', url):
            raise ValueError('Expected a declared public GEFS index URL')
        allowance = INDEX_LIMIT
    else:
        if type(start) is not int or type(end) is not int or start < 0 or end < start:
            raise ValueError('Invalid exact GRIB range')
        allowance = end - start + 1
        if allowance > MESSAGE_LIMIT or not re.fullmatch(
                r'https://noaa-gefs-pds\.s3\.amazonaws\.com/gefs\.[0-9]{8}/00/atmos/pgrb2ap5/ge[cp][0-9]{2}\.t00z\.pgrb2a\.0p50\.f[0-9]{3}', url):
            raise ValueError('Unexpected selected-message size or source URL')
    budget.reserve(allowance)
    request_id = hashlib.sha256(f'{url}:{start}:{end}'.encode()).hexdigest()[:24]
    budget.local.request_id = request_id
    budget.event({'event': 'request', 'request_id': request_id, 'url': url,
                  'byte_start': start, 'byte_end': end, 'reserved_bytes': allowance})
    headers = {'User-Agent': 'Project1-bounded-daily-GEFS/1.0', 'Accept-Encoding': 'identity'}
    if start is not None:
        headers['Range'] = f'bytes={start}-{end}'
    response = None
    read_started = read_complete = False
    try:
        try:
            response = opener(Request(url, headers=headers), timeout=REQUEST_TIMEOUT)
        except metadata.HTTPError as error:
            response = error
        with response:
            selected_headers = {key: response.headers.get(key) for key in
                                ('Content-Length', 'Content-Range', 'Content-Encoding',
                                 'ETag', 'Last-Modified', 'Date', 'Content-Type')}
            budget.event({'event': 'response_headers', 'request_id': request_id,
                          'status': response.status, 'headers': selected_headers})
            if response.status != (200 if start is None else 206):
                raise ValueError('Unexpected HTTP status; response body left unread')
            if selected_headers['Content-Encoding'] not in (None, '', 'identity'):
                raise ValueError('Encoded response is not an exact native-byte response')
            length_text = selected_headers['Content-Length']
            if not length_text or not re.fullmatch(r'[0-9]+', length_text):
                raise ValueError('Exact bounded Content-Length required')
            length = int(length_text)
            if length <= 0 or length > allowance or (start is not None and length != allowance):
                raise ValueError('Declared response length exceeds or differs from the allowed body')
            if start is not None:
                match = re.fullmatch(r'bytes ([0-9]+)-([0-9]+)/([0-9]+)', selected_headers['Content-Range'] or '')
                if (not match or int(match[1]) != start or int(match[2]) != end
                        or int(match[3]) <= end):
                    raise ValueError('Server did not honor the exact selected-message range')
            chunks, count = [], 0
            while count < length:
                read_started = True
                chunk = response.read(min(65536, length - count))
                if not chunk:
                    raise ValueError('Truncated bounded response')
                budget.record(len(chunk))
                count += len(chunk)
                chunks.append(chunk)
            read_complete = True
            raw = b''.join(chunks)
            if len(raw) != length:
                raise ValueError('Response reader returned an invalid byte count')
            budget.event({'event': 'request_complete', 'request_id': request_id,
                          'response_body_bytes': len(raw),
                          'sha256': legacy.sha256_bytes(raw)})
            return raw, {'etag': selected_headers['ETag'],
                         'last_modified': selected_headers['Last-Modified'],
                         'content_range': selected_headers['Content-Range']}
    except BaseException as error:
        if read_started and not read_complete:
            budget.charge_uncertain_remaining()
        budget.event({'event': 'request_error', 'request_id': request_id,
                      'error_type': type(error).__name__, 'error': str(error)})
        raise
    finally:
        budget.release()


def decode_source_evidence(raw, variable, issue, member, lead):
    """Check native provider, ensemble, valid time and point mask independently."""
    from eccodes import codes_get, codes_get_double_element, codes_new_from_message, codes_release
    handle = codes_new_from_message(raw)
    try:
        checks = {'edition': 2, 'centre': 'kwbc', 'subCentre': 2,
                  'generatingProcessIdentifier': 107, 'typeOfGeneratingProcess': 4,
                  'productionStatusOfProcessedData': 0, 'numberOfForecastsInEnsemble': 30,
                  'productDefinitionTemplateNumber': 11 if variable == 'APCP' else 1,
                  'numberOfPoints': 720 * 361, 'gridType': 'regular_ll',
                  'stepUnits': 1, 'typeOfProcessedData': 'cf' if member == 0 else 'pf'}
        observed = {key: codes_get(handle, key) for key in checks}
        if any(observed[key] != expected for key, expected in checks.items()):
            raise ValueError('Native GEFS source/grid/product identity mismatch: ' + str(observed))
        ensemble_type = int(codes_get(handle, 'typeOfEnsembleForecast'))
        if ensemble_type not in ({1} if member == 0 else {2, 3}):
            raise ValueError('Native control/perturbed ensemble-type mismatch')
        expected_valid = datetime.fromisoformat(issue + 'T00:00:00+00:00') + timedelta(hours=lead)
        valid_date, valid_time = int(codes_get(handle, 'validityDate')), int(codes_get(handle, 'validityTime'))
        if valid_date != int(expected_valid.strftime('%Y%m%d')) or valid_time != int(expected_valid.strftime('%H%M')):
            raise ValueError('Decoded native valid date/time differs from issue plus lead')
        bitmap = int(codes_get(handle, 'bitmapPresent'))
        if bitmap not in (0, 1) or (bitmap and codes_get_double_element(handle, 'bitmap', legacy.CELL['index']) != 1):
            raise ValueError('Fixed GEFS source point is missing in the native bitmap')
        return {'native_provider_code': observed['centre'], 'native_subcentre': observed['subCentre'],
                'native_process_identifier': observed['generatingProcessIdentifier'],
                'native_ensemble_perturbations': 30, 'native_ensemble_type': ensemble_type,
                'native_grid_points': observed['numberOfPoints'], 'native_grid_type': observed['gridType'],
                'native_product_template': observed['productDefinitionTemplateNumber'],
                'native_valid_date': valid_date, 'native_valid_time': valid_time,
                'native_bitmap_present': bitmap, 'native_point_mask_valid': True,
                'native_source_evidence': 'decoded_provider_ensemble_grid_validity_bitmap',
                'source_version_evidence': VERSION_EVIDENCE}
    finally:
        codes_release(handle)


def retain(raw, directory, suffix):
    path = directory / (legacy.sha256_bytes(raw) + suffix)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError('Content-addressed evidence collision')
    else:
        path.write_bytes(raw)
    return str(path.resolve())


def extract_task(task, budget, output):
    target, member, lead = task['target_date'], task['member'], task['lead_hours']
    identity = target_identity(target)
    url = task['object_url']
    if url != legacy.object_url(identity['weather_issue_date'], member, lead):
        raise ValueError('Task source does not match its declared issue/member/lead')
    index, idx_headers = fetch_exact(url + '.idx', budget)
    index_path = retain(index, output / 'indexes', '.idx')
    retained_time(idx_headers['last_modified'], target)
    index_rows = legacy.parse_idx(index.decode('utf-8', errors='strict'))
    expected_date = identity['weather_issue_date'].replace('-', '') + '00'
    if any(':d=' + expected_date + ':' not in row['raw'] for row in index_rows):
        raise ValueError('Index includes a different source initialization')
    ranges = legacy.select_ranges(index_rows, lead)
    rows, source_stamp = [], None
    for entry in ranges:
        raw, headers = fetch_exact(url, budget, start=entry['start'], end=entry['end'])
        path = retain(raw, output / 'native_messages', '.grib')
        retained_time(headers['last_modified'], target)
        if not headers['etag']:
            raise ValueError('Native object ETag required for source identity')
        current_stamp = (headers['etag'], headers['last_modified'])
        if source_stamp is not None and source_stamp != current_stamp:
            raise ValueError('Native object changed between selected field reads')
        source_stamp = current_stamp
        point = legacy.decode_message(raw, entry['short_name'], lead)
        surfaces = prior.decode_surface_evidence(raw, entry['short_name'])
        source = decode_source_evidence(raw, entry['short_name'], identity['weather_issue_date'], member, lead)
        rows.append({'target_date': target, 'study_origin': identity['study_origin'],
                     'weather_issue_date': identity['weather_issue_date'],
                     'cycle_hour_utc': 0, 'member': member, 'lead_hours': lead,
                     **point, **surfaces, **source, 'object_url': url,
                     'byte_start': entry['start'], 'byte_end': entry['end'],
                     'index_sha256': legacy.sha256_bytes(index), 'index_line': entry['raw'],
                     'retained_index_path': index_path, 'retained_message_path': path,
                     'etag': headers['etag'], 'last_modified': headers['last_modified'],
                     'index_etag': idx_headers['etag'], 'index_last_modified': idx_headers['last_modified'],
                     'interval_evidence': 'decoded_grib_message', 'time_contract': prior.CONTRACT})
    prior.validate_native(rows, identity['study_origin'], complete=False)
    return rows


def aggregate_target(rows, target):
    identity = target_identity(target)
    if any(row.get('target_date') != target for row in rows):
        raise ValueError('Mixed or missing daily target labels')
    checked = prior.validate_native(rows, identity['study_origin'], complete=False)
    expected = {(member, variable, lead) for member in prior.MEMBERS
                for variable in ('APCP', 'SOILW') for lead in LEADS}
    points = {(prior.integer(row['member'], 'member'), row['short_name'],
               prior.integer(row['lead_hours'], 'lead')): row for row in rows}
    if set(points) != expected or len(rows) != 248:
        raise ValueError('Incomplete all31 daily native coverage')
    for row in rows:
        if row.get('native_source_evidence') != 'decoded_provider_ensemble_grid_validity_bitmap' or row.get('native_point_mask_valid') not in (True, 'True'):
            raise ValueError('Missing independently decoded native source/mask evidence')
        member = prior.integer(row['member'], 'member')
        valid = datetime.fromisoformat(identity['weather_issue_date'] + 'T00:00:00+00:00') + timedelta(hours=prior.integer(row['lead_hours'], 'lead'))
        expected_source = {'native_provider_code': 'kwbc', 'native_subcentre': 2,
                           'native_process_identifier': 107, 'native_ensemble_perturbations': 30,
                           'native_grid_points': 720 * 361, 'native_grid_type': 'regular_ll',
                           'native_product_template': 11 if row['short_name'] == 'APCP' else 1,
                           'native_valid_date': int(valid.strftime('%Y%m%d')),
                           'native_valid_time': int(valid.strftime('%H%M'))}
        for key, expected_value in expected_source.items():
            observed = row.get(key)
            if type(expected_value) is int:
                observed = prior.integer(observed, key)
            if observed != expected_value:
                raise ValueError('Native source evidence mismatch: ' + key)
        if prior.integer(row.get('native_ensemble_type'), 'ensemble type') not in ({1} if member == 0 else {2, 3}):
            raise ValueError('Native ensemble evidence mismatch')
        if prior.integer(row.get('native_bitmap_present'), 'bitmap presence') not in (0, 1):
            raise ValueError('Native bitmap evidence mismatch')
        retained_time(row.get('index_last_modified'), target)
    daily = []
    for member in prior.MEMBERS:
        daily.append({**identity, 'weather_cycle_hour_utc': 0, 'member': member,
                      'precip_mm': math.fsum(float(points[(member, 'APCP', lead)]['value']) for lead in LEADS),
                      'soil_m3_m3': math.fsum(float(points[(member, 'SOILW', lead)]['value']) for lead in LEADS) / 4,
                      'native_precip_intervals': 4, 'native_soil_samples': 4,
                      'first_native_endpoint_hours': 54, 'last_native_endpoint_hours': 72,
                      'soil_daily_statistic': 'six_hour_right_endpoint_mean',
                      'time_contract': prior.CONTRACT})
    mean = {**identity, 'date': target,
            'ppt_mm': math.fsum(row['precip_mm'] for row in daily) / 31,
            'soil_m3_m3': math.fsum(row['soil_m3_m3'] for row in daily) / 31,
            'members': 31, 'native_field_rows': 248,
            'all31_daily_native_qualified': True, 'first_publication_proven': False,
            'time_contract': prior.CONTRACT}
    checked.update(complete_all31_single_day_coverage=True, full_28_day_path_qualified=False)
    return daily, mean, checked


def freeze_sources(output):
    directory = output / 'sources'
    directory.mkdir()
    identities = []
    for source in (__file__, prior.__file__, legacy.__file__, metadata.__file__):
        path = Path(source).resolve()
        destination = directory / path.name
        destination.write_bytes(path.read_bytes())
        identities.append({'executed_source': metadata.identity(path),
                           'retained_source': metadata.identity(destination)})
    receipt = {'frozen_at_utc': metadata.now(), 'timing': 'before_first_network_request',
               'sources': identities}
    legacy.atomic_json(output / 'source_freeze.json', receipt)
    return metadata.identity(output / 'source_freeze.json')


def verify_source_freeze(output):
    freeze = json.loads((output / 'source_freeze.json').read_text())
    for row in freeze['sources']:
        for key in ('executed_source', 'retained_source'):
            expected = row[key]
            current = metadata.identity(expected['path'])
            if any(current[field] != expected[field] for field in ('bytes', 'sha256')):
                raise ValueError('Source changed after the launch freeze: ' + expected['path'])
    return {'executed_sources_unchanged': True, 'retained_sources_unchanged': True}


def environment_evidence():
    import eccodes
    versions = {}
    for name in ('eccodes', 'numpy'):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = 'distribution_metadata_unavailable'
    return {'python': platform.python_version(), 'packages': versions,
            'eccodes_library_api': eccodes.codes_get_api_version()}


def execute(output_root, maximum_bytes=MAXIMUM_BODY_BYTES):
    specification = plan(maximum_bytes)
    output = prior.fresh_output(output_root)
    for name in ('indexes', 'native_messages'):
        (output / name).mkdir()
    frozen = freeze_sources(output)
    legacy.atomic_json(output / 'specification.json', specification)
    tasks = task_plan()
    legacy.atomic_json(output / 'tasks.json', tasks)
    budget = prior.AuditedBudget(maximum_bytes, output / 'requests.jsonl')
    receipt = {**specification, 'started_at_utc': metadata.now(), 'status': 'running',
               'source_freeze': frozen, 'task_list': metadata.identity(output / 'tasks.json'),
               'environment': environment_evidence(),
               'completed_tasks': 0, 'native_rows': 0,
               'all31_means_qualified': False, 'complete_28_day_path': False,
               'first_publication_proven': False, 'cache_october_native_retrievals': 0}
    rows, daily, means = [], [], []
    failure = None

    def checkpoint():
        receipt.update(response_bytes_read=budget.observed_bytes,
                       response_body_bytes_charged=budget.bytes,
                       uncertain_response_body_allowance_bytes=budget.uncertain_bytes)
        legacy.atomic_json(output / 'receipt.json', receipt)

    checkpoint()
    try:
        for task in tasks:
            receipt['current_task'] = task
            checkpoint()
            task_rows = extract_task(task, budget, output)
            with (output / 'native_points.jsonl').open('a') as handle:
                for row in task_rows:
                    handle.write(json.dumps(row, sort_keys=True, allow_nan=False) + '\n')
            rows.extend(task_rows)
            receipt.update(completed_tasks=receipt['completed_tasks'] + 1, native_rows=len(rows))
            checkpoint()
            if receipt['completed_tasks'] % 8 == 0:
                print(json.dumps({'completed_tasks': receipt['completed_tasks'], 'total_tasks': len(tasks),
                                  'charged_bytes': budget.bytes}), flush=True)
        receipt['final_source_identity_check'] = verify_source_freeze(output)
        checks = {}
        for target in TARGETS:
            member_rows, mean, check = aggregate_target([row for row in rows if row['target_date'] == target], target)
            daily.extend(member_rows)
            means.append(mean)
            checks[target] = check
        prior.write_csv(output / 'daily_members.csv', daily)
        prior.write_csv(output / 'daily_means.csv', means)
        receipt.update(status='complete', all31_means_qualified=True, checks=checks,
                       daily_members=metadata.identity(output / 'daily_members.csv'),
                       daily_means=metadata.identity(output / 'daily_means.csv'))
        receipt.pop('current_task', None)
    except BaseException as error:
        failure = error
        receipt.update(status='incomplete', error_type=type(error).__name__, error=str(error))
    finally:
        if rows:
            prior.write_csv(output / 'native_points.csv', rows)
            receipt['native_points'] = metadata.identity(output / 'native_points.csv')
        receipt.update(finished_at_utc=metadata.now(),
                       retained_indexes=[metadata.identity(path) for path in sorted((output / 'indexes').glob('*.idx'))],
                       retained_native_messages=[metadata.identity(path) for path in sorted((output / 'native_messages').glob('*.grib'))])
        checkpoint()
    if isinstance(failure, (KeyboardInterrupt, SystemExit)):
        raise failure
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--output-root', type=Path)
    parser.add_argument('--maximum-payload-bytes', type=int, default=MAXIMUM_BODY_BYTES)
    args = parser.parse_args()
    if args.execute:
        if args.output_root is None:
            parser.error('--execute requires a fresh runtime --output-root')
        result = execute(args.output_root, args.maximum_payload_bytes)
        print(json.dumps({key: result.get(key) for key in
                          ('status', 'completed_tasks', 'native_rows', 'response_body_bytes_charged', 'error')}))
        return 0 if result['status'] == 'complete' else 2
    print(json.dumps(plan(args.maximum_payload_bytes), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
