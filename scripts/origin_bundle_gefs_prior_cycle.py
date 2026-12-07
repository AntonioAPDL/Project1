#!/usr/bin/env python3
"""Qualify a previous-day GEFS candidate without changing existing input views.

Plan and offline qualification are separate from the explicitly bounded public
metadata inventory and sparse native probe. No command fits a hydrological model
or publishes a replacement catalogue. The default command is a printed plan.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
import sys
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request

import origin_bundle_gefs as legacy
import capture_historical_source_metadata as metadata

CONTRACT = 'gefs_point_daily_v3_prior_day00_study_origin_utc_common_6h'
SCHEMA_VERSION = 1
QUALIFICATION_ORIGINS = ('2021-01-23', '2021-06-07', '2021-10-20')
MEMBERS = tuple(range(31))
LEADS = tuple(range(54, 721, 6))
NS = {'s': 'http://s3.amazonaws.com/doc/2006-03-01/'}
MINIMUM_FREE_BYTES = 20 * 1024**3


def iso_day(value):
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError('Expected an ISO calendar date')
    return parsed


def weather_issue(study_origin):
    return (iso_day(study_origin) - timedelta(days=1)).isoformat()


def information_cutoff(study_origin):
    return datetime.fromisoformat(study_origin + 'T23:59:00+00:00')


def integer(value, label):
    if isinstance(value, bool):
        raise ValueError(label + ' must be an integer')
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(label + ' must be an integer') from None
    if not math.isfinite(number) or not number.is_integer():
        raise ValueError(label + ' must be an integer')
    return int(number)


def required_objects(study_origin):
    issue = weather_issue(study_origin)
    return {legacy.object_url(issue, member, lead).removeprefix(legacy.HTTP_ROOT + '/') + suffix
            for member in MEMBERS for lead in LEADS for suffix in ('', '.idx')}


def plan(study_origins):
    if not study_origins or len(set(study_origins)) != len(study_origins):
        raise ValueError('Expected distinct study origins')
    rows = []
    for origin in study_origins:
        issue = weather_issue(origin)
        rows.append({'study_origin': origin, 'weather_issue_date': issue,
                     'weather_cycle_hour_utc': 0,
                     'information_cutoff_utc': information_cutoff(origin).isoformat(),
                     'first_target': (iso_day(origin) + timedelta(days=1)).isoformat(),
                     'last_target': (iso_day(origin) + timedelta(days=28)).isoformat(),
                     'first_required_lead_hours': 54, 'last_required_lead_hours': 720,
                     'members': 31, 'native_tasks': 31 * len(LEADS),
                     'native_field_rows': 2 * 31 * len(LEADS),
                     'required_objects_and_indexes': len(required_objects(origin))})
    return {'schema_version': SCHEMA_VERSION, 'kind': 'gefs_prior_cycle_qualification_plan',
            'time_contract': CONTRACT, 'origins': rows, 'cell': legacy.CELL,
            'daily_precipitation': 'sum_four_disjoint_six_hour_accumulations',
            'daily_soil': 'mean_four_six_hour_right_endpoint_values_0_0.1m',
            'forecast_mean': 'arithmetic_mean_all31_members_on_physical_scale',
            'historical_weather_selected': False, 'full_grid_retrieval_authorized': False,
            'model_fitting_authorized': False, 'reference_replacement_authorized': False}


def decode_surface_evidence(raw, variable):
    """Check decoded GRIB fixed surfaces independently of the public index."""
    from eccodes import (codes_get, codes_get_long, codes_new_from_message,
                         codes_release)
    handle = codes_new_from_message(raw)
    try:
        level_type = str(codes_get(handle, 'typeOfLevel'))
        first = int(codes_get_long(handle, 'typeOfFirstFixedSurface'))
        second = int(codes_get_long(handle, 'typeOfSecondFixedSurface'))
        result = {'grib_type_of_level': level_type,
                  'grib_first_fixed_surface_code': first,
                  'grib_second_fixed_surface_code': second,
                  'grib_top_depth_m': '', 'grib_bottom_depth_m': '',
                  'decoded_surface_evidence': 'native_grib_fixed_surface_codes'}
        if variable == 'APCP':
            if level_type != 'surface' or first != 1 or second != 255:
                raise ValueError('Decoded precipitation field is not a surface quantity')
        elif variable == 'SOILW':
            if (level_type != 'depthBelowLandLayer' or first != 106 or second != 106
                    or str(codes_get(handle, 'unitsOfFirstFixedSurface')) != 'm'
                    or str(codes_get(handle, 'unitsOfSecondFixedSurface')) != 'm'):
                raise ValueError('Decoded soil field is not a land-depth layer in metres')
            depths = []
            for position in ('First', 'Second'):
                scale = int(codes_get_long(handle, f'scaleFactorOf{position}FixedSurface'))
                value = int(codes_get_long(handle, f'scaledValueOf{position}FixedSurface'))
                if abs(scale) > 10:
                    raise ValueError('Invalid decoded soil-depth scale')
                depths.append(value * 10.0**(-scale))
            if not math.isclose(depths[0], 0., abs_tol=1e-12) or not math.isclose(depths[1], .1, abs_tol=1e-12):
                raise ValueError('Decoded soil layer differs from0–0.1m')
            result.update(grib_top_depth_m=depths[0], grib_bottom_depth_m=depths[1])
        else:
            raise ValueError('Unsupported fixed-surface variable')
        return result
    finally:
        codes_release(handle)


def validate_native(rows, study_origin, *, complete=True):
    """Validate source identities before constructing any target-day statistic."""
    expected_issue = weather_issue(study_origin)
    expected_date = int(expected_issue.replace('-', ''))
    expected = {(member, variable, lead) for member in MEMBERS
                for variable in ('APCP', 'SOILW') for lead in LEADS}
    seen = set()
    stamps = []
    for row in rows:
        if row.get('study_origin') != study_origin or row.get('weather_issue_date') != expected_issue:
            raise ValueError('Mixed or incorrectly labelled study origin/weather issue')
        if row.get('time_contract') != CONTRACT or row.get('interval_evidence') != 'decoded_grib_message':
            raise ValueError('Unqualified native contract or decoding evidence')
        if row.get('decoded_surface_evidence') != 'native_grib_fixed_surface_codes':
            raise ValueError('Independent decoded surface/depth evidence is required')
        if 'origin' in row:
            raise ValueError('Ambiguous legacy origin field; retain explicit source/study dates')
        member = integer(row.get('member'), 'member')
        lead = integer(row.get('lead_hours'), 'lead')
        variable = row.get('short_name')
        key = (member, variable, lead)
        if key not in expected or key in seen:
            raise ValueError('Duplicate or unexpected native member/variable/lead')
        seen.add(key)
        if (integer(row.get('cycle_hour_utc'), 'cycle') != 0
                or integer(row.get('grib_data_date'), 'GRIB date') != expected_date
                or integer(row.get('grib_data_time'), 'GRIB time') != 0
                or integer(row.get('grib_perturbation_number'), 'GRIB member') != member):
            raise ValueError('Decoded source initialization/cycle/member mismatch')
        if row.get('object_url') != legacy.object_url(expected_issue, member, lead):
            raise ValueError('Native source URL does not identify the declared source issue')
        if (not re.fullmatch(r'[0-9a-f]{64}', str(row.get('message_sha256', '')))
                or not re.fullmatch(r'[0-9a-f]{64}', str(row.get('index_sha256', '')))
                or integer(row.get('message_bytes'), 'message byte count') <= 0):
            raise ValueError('Native message/index identities are missing or invalid')
        if (float(row.get('selected_cell_lat', math.nan)) != legacy.CELL['lat']
                or float(row.get('selected_cell_lon_0_360', math.nan)) != legacy.CELL['lon']):
            raise ValueError('Native cell differs from the fixed GEFS point')
        value = float(row['value'])
        if not math.isfinite(value) or value < 0 or (variable == 'SOILW' and value > 1):
            raise ValueError('Invalid physical native value')
        start = integer(row.get('start_step_hours'), 'start step')
        end = integer(row.get('end_step_hours'), 'end step')
        if variable == 'APCP':
            if (row.get('step_type') != 'accum' or start != lead - 6 or end != lead
                    or row.get('units') not in {'kg m**-2', 'kg m-2', 'mm'}
                    or ':APCP:surface:' not in row.get('index_line', '')
                    or row.get('grib_type_of_level') != 'surface'
                    or integer(row.get('grib_first_fixed_surface_code'), 'first surface') != 1
                    or integer(row.get('grib_second_fixed_surface_code'), 'second surface') != 255):
                raise ValueError('Precipitation units, layer, or accumulation interval mismatch')
        elif (row.get('step_type') != 'instant' or start != lead or end != lead
              or row.get('units') not in {'Proportion', 'm**3 m**-3', 'm3/m3'}
              or ':SOILW:0-0.1 m below ground:' not in row.get('index_line', '')
              or row.get('grib_type_of_level') != 'depthBelowLandLayer'
              or integer(row.get('grib_first_fixed_surface_code'), 'first surface') != 106
              or integer(row.get('grib_second_fixed_surface_code'), 'second surface') != 106
              or not math.isclose(float(row.get('grib_top_depth_m', math.nan)), 0., abs_tol=1e-12)
              or not math.isclose(float(row.get('grib_bottom_depth_m', math.nan)), .1, abs_tol=1e-12)):
            raise ValueError('Soil units, depth, or instantaneous interval mismatch')
        stamp = row.get('last_modified')
        if not stamp:
            raise ValueError('Missing retained native-object timestamp')
        try:
            dt = parsedate_to_datetime(stamp)
        except (TypeError, ValueError):
            raise ValueError('Invalid native-object timestamp') from None
        if dt.tzinfo is None or dt > information_cutoff(study_origin):
            raise ValueError('Retained archive timestamp exceeds information cutoff or lacks timezone')
        stamps.append(dt)
    if not seen or (complete and seen != expected):
        raise ValueError('Incomplete native coverage for all31 members and 28 UTC days')
    return {'native_rows': len(rows), 'complete_all31_coverage': seen == expected,
            'earliest_retained_object_timestamp': min(stamps).isoformat(),
            'latest_retained_object_timestamp': max(stamps).isoformat(),
            'retained_archive_timestamps_before_information_cutoff': True,
            'first_publication_proven': False}


def aggregate_daily(rows, study_origin):
    validate_native(rows, study_origin)
    points = {(integer(row['member'], 'member'), row['short_name'],
               integer(row['lead_hours'], 'lead')): row for row in rows}
    issue = weather_issue(study_origin)
    output = []
    for day in range(1, 29):
        target = iso_day(study_origin) + timedelta(days=day)
        start = 24 * (day + 1)
        endpoints = tuple(start + x for x in (6, 12, 18, 24))
        for member in MEMBERS:
            output.append({
                'study_origin': study_origin, 'weather_issue_date': issue,
                'weather_cycle_hour_utc': 0, 'target_date': target.isoformat(),
                'forecast_day': day, 'member': member,
                'precip_mm': math.fsum(float(points[(member, 'APCP', h)]['value']) for h in endpoints),
                'soil_m3_m3': math.fsum(float(points[(member, 'SOILW', h)]['value']) for h in endpoints) / 4,
                'interval_start_utc': target.isoformat() + 'T00:00:00Z',
                'interval_end_utc': (target + timedelta(days=1)).isoformat() + 'T00:00:00Z',
                'native_precip_intervals': 4, 'native_soil_samples': 4,
                'first_native_endpoint_hours': endpoints[0], 'last_native_endpoint_hours': endpoints[-1],
                'soil_daily_statistic': 'six_hour_right_endpoint_mean', 'time_contract': CONTRACT})
    return output


def member_means(daily, study_origin):
    expected = {(day, member) for day in range(1, 29) for member in MEMBERS}
    seen, groups = set(), {}
    for row in daily:
        day = integer(row.get('forecast_day'), 'forecast day')
        member = integer(row.get('member'), 'member')
        key = (day, member)
        target = iso_day(study_origin) + timedelta(days=day)
        if (key not in expected or key in seen or row.get('study_origin') != study_origin
                or row.get('weather_issue_date') != weather_issue(study_origin)
                or integer(row.get('weather_cycle_hour_utc'), 'cycle') != 0
                or row.get('target_date') != target.isoformat()
                or row.get('interval_start_utc') != target.isoformat() + 'T00:00:00Z'
                or row.get('interval_end_utc') != (target + timedelta(days=1)).isoformat() + 'T00:00:00Z'
                or row.get('time_contract') != CONTRACT
                or integer(row.get('native_precip_intervals'), 'precip intervals') != 4
                or integer(row.get('native_soil_samples'), 'soil samples') != 4
                or integer(row.get('first_native_endpoint_hours'), 'first endpoint') != 24*(day+1)+6
                or integer(row.get('last_native_endpoint_hours'), 'last endpoint') != 24*(day+2)
                or row.get('soil_daily_statistic') != 'six_hour_right_endpoint_mean'):
            raise ValueError('Daily date/member/cycle/interval contract mismatch')
        for name in ('precip_mm', 'soil_m3_m3'):
            value = float(row[name])
            if not math.isfinite(value) or value < 0 or (name == 'soil_m3_m3' and value > 1):
                raise ValueError('Invalid physical daily value')
        seen.add(key)
        groups.setdefault(day, []).append(row)
    if seen != expected:
        raise ValueError('Incomplete all31 daily-member coverage')
    return [{'date': (iso_day(study_origin) + timedelta(days=day)).isoformat(),
             'study_origin': study_origin, 'weather_issue_date': weather_issue(study_origin),
             'ppt_mm': math.fsum(float(row['precip_mm']) for row in groups[day]) / 31,
             'soil_m3_m3': math.fsum(float(row['soil_m3_m3']) for row in groups[day]) / 31,
             'members': 31, 'time_contract': CONTRACT} for day in range(1, 29)]


def fresh_output(path):
    path = Path(path).resolve()
    if not any(part.endswith('_runtime') for part in path.parents[0].parts):
        raise ValueError('Qualification outputs must be in a runtime area')
    if shutil.disk_usage(path.parent).free < MINIMUM_FREE_BYTES:
        raise RuntimeError('At least20GiB free-space reserve is required')
    path.mkdir(parents=True, exist_ok=False)
    return path


def write_csv(path, rows):
    if not rows:
        raise ValueError('Refusing empty point record output')
    with Path(path).open('x', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


class AuditedBudget:
    """Reserve bounded responses before requests; charge all bytes actually read."""
    def __init__(self, maximum, ledger):
        if type(maximum) is not int or maximum <= 0:
            raise ValueError('Positive integer payload cap required')
        self.maximum, self.bytes = maximum, 0
        self.observed_bytes, self.uncertain_bytes = 0, 0
        self.lock, self.reservations = threading.Lock(), {}
        self.local = threading.local()
        self.ledger = Path(ledger)

    def event(self, record):
        with self.lock:
            with self.ledger.open('a') as handle:
                handle.write(json.dumps({'at_utc': metadata.now(), **record}, sort_keys=True) + '\n')

    def reserve(self, amount):
        tid = threading.get_ident()
        with self.lock:
            if tid in self.reservations or self.bytes + sum(self.reservations.values()) + amount > self.maximum:
                raise RuntimeError('Insufficient unreserved response-body budget')
            self.reservations[tid] = amount

    def release(self):
        with self.lock:
            self.reservations.pop(threading.get_ident(), None)

    def assert_available(self):
        with self.lock:
            if self.bytes >= self.maximum:
                raise RuntimeError('Response-body budget exhausted')

    def record(self, count):
        with self.lock:
            tid = threading.get_ident()
            reservation = self.reservations.get(tid, 0)
            self.bytes += count
            self.observed_bytes += count
            self.reservations[tid] = reservation - count
            valid = count <= reservation and self.bytes <= self.maximum
        self.event({'event': 'body_charge', 'request_id': getattr(self.local, 'request_id', None),
                    'read_bytes': count, 'cumulative_bytes': self.bytes})
        if not valid:
            raise RuntimeError('Response exceeded reserved or cumulative body budget')

    def charge_uncertain_remaining(self):
        """Do not reuse a failed stream's unknown, already reserved allowance."""
        with self.lock:
            tid = threading.get_ident()
            count = self.reservations.get(tid, 0)
            self.reservations[tid] = 0
            self.bytes += count
            self.uncertain_bytes += count
        if count:
            self.event({'event': 'uncertain_body_bound_charge',
                        'request_id': getattr(self.local, 'request_id', None),
                        'charged_bytes': count, 'cumulative_bytes': self.bytes})


def capture_listing(url, budget, path):
    limit = 2 * 1024**2
    budget.reserve(limit)
    request_id = path.stem
    budget.local.request_id = request_id
    record = {'event': 'request', 'request_id': request_id, 'url': url}
    budget.event(record)
    read_completed = False
    try:
        request = Request(url, headers={'User-Agent': 'Project1-gefs-prior-cycle-qualification/1.0'})
        try:
            response = metadata.open_metadata(request, timeout=30)
        except metadata.HTTPError as error:
            response = error
        with response:
            body = response.read(limit)
            read_completed = True
            budget.record(len(body))
            path.write_bytes(body)
            record = {'event': 'response', 'request_id': request_id, 'url': url,
                      'status': response.status, 'headers': dict(response.headers),
                      'read_bytes': len(body), 'identity': metadata.identity(path)}
            budget.event(record)
            if response.status != 200 or len(body) == limit:
                raise ValueError('Listing unsuccessful or bounded response incomplete')
            if response.headers.get('Content-Length') is not None and int(response.headers['Content-Length']) != len(body):
                raise ValueError('Listing length differs from Content-Length')
            return ET.fromstring(body), record
    except Exception as error:
        if not read_completed:
            budget.charge_uncertain_remaining()
        budget.event({'event': 'request_error', 'request_id': request_id,
                      'error_type': type(error).__name__, 'error': str(error)})
        raise
    finally:
        budget.release()


def inventory(study_origins, output_root, maximum_bytes=20_000_000):
    if type(maximum_bytes) is not int or not 0 < maximum_bytes <= 20_000_000:
        raise ValueError('Inventory cap exceeds20MB authorization')
    specification = plan(study_origins)
    output = fresh_output(output_root)
    budget = AuditedBudget(maximum_bytes, output / 'requests.jsonl')
    legacy.atomic_json(output / 'specification.json', specification)
    results = []
    # Sequential metadata access stays below the authorized two-worker limit.
    for origin in study_origins:
        issue = weather_issue(origin)
        prefix = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/'
        token, objects, pages = None, {}, []
        for number in range(1, 21):
            params = {'list-type': '2', 'prefix': prefix, 'max-keys': '1000'}
            if token:
                params['continuation-token'] = token
            url = legacy.HTTP_ROOT + '/?' + urlencode(params)
            root, receipt = capture_listing(url, budget, output / f'{origin}_page{number:02d}.xml')
            pages.append(receipt)
            if root.findtext('s:Prefix', namespaces=NS) != prefix:
                raise ValueError('Listing prefix differs from requested source issue')
            for item in root.findall('s:Contents', NS):
                key = item.findtext('s:Key', namespaces=NS)
                if key in objects:
                    raise ValueError('Duplicate object key across listing pages')
                objects[key] = {'size': int(item.findtext('s:Size', namespaces=NS)),
                                'etag': item.findtext('s:ETag', namespaces=NS),
                                'last_modified': item.findtext('s:LastModified', namespaces=NS)}
            if root.findtext('s:IsTruncated', namespaces=NS) == 'false':
                break
            token = root.findtext('s:NextContinuationToken', namespaces=NS)
            if not token:
                raise ValueError('Truncated listing lacks continuation token')
        else:
            raise ValueError('Listing exceeded bounded20pages')
        required = required_objects(origin)
        missing = sorted(required - set(objects))
        selected = {key: objects[key] for key in sorted(required & set(objects))}
        late = [key for key, record in selected.items()
                if datetime.fromisoformat(record['last_modified'].replace('Z', '+00:00')) > information_cutoff(origin)]
        record = {'study_origin': origin, 'weather_issue_date': issue,
                  'required_objects_and_indexes': len(required), 'present': len(selected),
                  'missing': missing, 'retained_timestamp_after_information_cutoff': late,
                  'all_required_objects_present': not missing,
                  'all_retained_timestamps_eligible': not missing and not late,
                  'first_publication_proven': False, 'objects': selected, 'pages': pages}
        legacy.atomic_json(output / f'origin={origin}.json', record)
        results.append({key: value for key, value in record.items() if key not in {'objects', 'pages'}})
        print(json.dumps(results[-1]), flush=True)
    receipt = {'kind': 'gefs_prior_cycle_full_object_inventory', 'schema_version': SCHEMA_VERSION,
               'finished_at_utc': metadata.now(), 'origins': results,
               'response_bytes_read': budget.observed_bytes,
               'response_body_bytes_charged': budget.bytes,
               'uncertain_response_body_allowance_bytes': budget.uncertain_bytes,
               'body_cap_bytes': maximum_bytes, 'workers': 1, 'script': metadata.identity(__file__),
               'metadata_helper': metadata.identity(metadata.__file__),
               'original_prepared_views_modified': False, 'native_grid_bodies_downloaded': False,
               'model_fits_started': 0, 'historical_weather_selected': False}
    legacy.atomic_json(output / 'receipt.json', receipt)
    return receipt


def audited_fetch(url, budget, start=None, end=None):
    """Use proven exact-range downloader, adding per-attempt bounds and receipts."""
    expected = 128 * 1024 if start is None else end - start + 1
    if expected <= 0 or expected > 2 * 1024**2:
        raise ValueError('Unexpected selected-message or index size')
    for attempt in range(3):
        # The existing streaming helper reads64KiB chunks and rejects a body
        # exceeding its expected size. Reserve one extra chunk conservatively.
        budget.reserve(expected + 65536)
        request_id = hashlib.sha256(f'{url}:{start}:{end}:{attempt}'.encode()).hexdigest()[:20]
        budget.local.request_id = request_id
        budget.event({'event': 'request', 'request_id': request_id, 'url': url,
                      'byte_start': start, 'byte_end': end, 'attempt': attempt + 1})
        session = legacy.session()
        def response_hook(response, *args, **kwargs):
            budget.event({'event': 'response_headers', 'request_id': request_id,
                          'url': response.url, 'status': response.status_code,
                          'headers': dict(response.headers)})
            if 300 <= response.status_code < 400:
                response.close()
                raise ValueError('Redirect refused for native archive request')
            return response
        session.hooks['response'] = [response_hook]
        try:
            result = legacy.fetch(url, budget, start, end, retries=1)
            budget.event({'event': 'request_complete', 'request_id': request_id,
                          'response_body_bytes': len(result[0])})
            return result
        except Exception as error:
            # A streaming transport exception may occur after internal partial
            # consumption but before a complete chunk is returned. Charge the
            # remaining bounded allowance before it can be reused by a retry.
            budget.charge_uncertain_remaining()
            budget.event({'event': 'request_error', 'request_id': request_id,
                          'error_type': type(error).__name__, 'error': str(error)})
            if attempt == 2:
                raise
        finally:
            budget.release()
        time.sleep(0.5 * 2**attempt)
    raise AssertionError('Unreachable')


def extract_probe_task(task, budget, message_root=None):
    origin, member, lead = task
    issue = weather_issue(origin)
    url = legacy.object_url(issue, member, lead)
    idx, idx_headers = audited_fetch(url + '.idx', budget)
    ranges = legacy.select_ranges(legacy.parse_idx(idx.decode()), lead)
    rows = []
    for entry in ranges:
        raw, headers = audited_fetch(url, budget, entry['start'], entry['end'])
        point = legacy.decode_message(raw, entry['short_name'], lead)
        surface = decode_surface_evidence(raw, entry['short_name'])
        retained = {}
        if message_root is not None:
            path = Path(message_root) / (point['message_sha256'] + '.grib')
            try:
                with path.open('xb') as handle:
                    handle.write(raw)
            except FileExistsError:
                if path.read_bytes() != raw:
                    raise ValueError('Content-addressed native message collision') from None
            retained['retained_message_path'] = str(path.resolve())
        rows.append({'study_origin': origin, 'weather_issue_date': issue,
                     'cycle_hour_utc': 0, 'member': member, 'lead_hours': lead,
                     **point, **surface, **retained, 'object_url': url, 'byte_start': entry['start'], 'byte_end': entry['end'],
                     'index_sha256': legacy.sha256_bytes(idx), 'index_line': entry['raw'],
                     'etag': headers['etag'], 'last_modified': headers['last_modified'],
                     'index_etag': idx_headers['etag'], 'interval_evidence': 'decoded_grib_message',
                     'time_contract': CONTRACT})
    validate_native(rows, origin, complete=False)
    return rows


def probe(study_origins, output_root, maximum_bytes=50_000_000, workers=2):
    if tuple(study_origins) != QUALIFICATION_ORIGINS or not 0 < maximum_bytes <= 50_000_000 or workers not in (1, 2):
        raise ValueError('Probe is restricted to3declared origins,50MB,and at most2workers')
    tasks = [(origin, member, lead) for origin in study_origins
             for member in (0, 25) for lead in (54, 720)]
    output = fresh_output(output_root)
    frozen = []
    (output / 'sources').mkdir()
    for source in (__file__, legacy.__file__, metadata.__file__):
        source = Path(source).resolve()
        target = output / 'sources' / source.name
        with target.open('xb') as handle:
            handle.write(source.read_bytes())
        frozen.append({'original_path': str(source), 'frozen_identity': metadata.identity(target)})
    legacy.atomic_json(output / 'source_freeze.json', {
        'frozen_at_utc': metadata.now(), 'timing': 'before_any_probe_network_request', 'sources': frozen})
    message_root = output / 'native_messages'
    message_root.mkdir()
    budget = AuditedBudget(maximum_bytes, output / 'requests.jsonl')
    legacy.atomic_json(output / 'specification.json', {**plan(study_origins),
                       'scope': 'twelve_tasks_sparse_native_feasibility_only', 'tasks': tasks,
                       'maximum_payload_bytes': maximum_bytes, 'workers': workers})
    rows = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for task_rows in pool.map(lambda task: extract_probe_task(task, budget, message_root), tasks):
            rows.extend(task_rows)
    rows.sort(key=lambda row: (row['study_origin'], row['member'], row['lead_hours'], row['short_name']))
    write_csv(output / 'native_points.csv', rows)
    checks = {origin: validate_native([row for row in rows if row['study_origin'] == origin],
                                      origin, complete=False) for origin in study_origins}
    receipt = {'kind': 'gefs_prior_cycle_sparse_native_probe', 'schema_version': SCHEMA_VERSION,
               'finished_at_utc': metadata.now(), 'time_contract': CONTRACT,
               'tasks': len(tasks), 'native_rows': len(rows), 'checks': checks,
               'response_bytes_read': budget.observed_bytes,
               'response_body_bytes_charged': budget.bytes,
               'uncertain_response_body_allowance_bytes': budget.uncertain_bytes,
               'body_cap_bytes': maximum_bytes, 'workers': workers,
               'script': metadata.identity(__file__), 'legacy_extractor': metadata.identity(legacy.__file__),
               'source_freeze': metadata.identity(output / 'source_freeze.json'),
               'retained_native_messages': [metadata.identity(path) for path in sorted(message_root.glob('*.grib'))],
               'native_points': metadata.identity(output / 'native_points.csv'),
               'all31_means_qualified': False, 'daily_aggregation_qualified_from_sparse_probe': False,
               'sampled_native_surface_and_soil_depth_independently_decoded': True,
               'first_publication_proven': False, 'original_prepared_views_modified': False,
               'historical_weather_selected': False, 'model_fits_started': 0}
    legacy.atomic_json(output / 'receipt.json', receipt)
    return receipt


def qualify_file(native_csv, study_origin, output_root):
    with Path(native_csv).open() as handle:
        rows = list(csv.DictReader(handle))
    check = validate_native(rows, study_origin)
    daily = aggregate_daily(rows, study_origin)
    means = member_means(daily, study_origin)
    output = fresh_output(output_root)
    write_csv(output / 'daily_members.csv', daily)
    write_csv(output / 'daily_mean.csv', means)
    receipt = {'schema_version': SCHEMA_VERSION, 'kind': 'gefs_prior_cycle_qualified_native_view',
               'time_contract': CONTRACT, 'study_origin': study_origin,
               'weather_issue_date': weather_issue(study_origin), 'native': metadata.identity(native_csv),
               'daily_members': metadata.identity(output / 'daily_members.csv'),
               'daily_mean': metadata.identity(output / 'daily_mean.csv'), 'checks': check,
               'model_fitting_authorized': False, 'reference_replacement_authorized': False,
               'historical_weather_selected': False, 'first_publication_proven': False,
               'script': metadata.identity(__file__)}
    legacy.atomic_json(output / 'manifest.json', receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', nargs='?', choices=('plan', 'inventory', 'probe', 'qualify'), default='plan')
    parser.add_argument('--study-origin', action='append')
    parser.add_argument('--output-root', type=Path)
    parser.add_argument('--native-csv', type=Path)
    parser.add_argument('--maximum-payload-bytes', type=int)
    args = parser.parse_args()
    origins = args.study_origin or list(QUALIFICATION_ORIGINS)
    if args.command == 'plan':
        receipt = plan(origins)
    else:
        if args.output_root is None:
            parser.error('Network/offline outputs require a fresh --output-root')
        if args.command == 'inventory':
            receipt = inventory(origins, args.output_root, 20_000_000 if args.maximum_payload_bytes is None else args.maximum_payload_bytes)
        elif args.command == 'probe':
            receipt = probe(origins, args.output_root, 50_000_000 if args.maximum_payload_bytes is None else args.maximum_payload_bytes)
        else:
            if len(origins) != 1 or args.native_csv is None:
                parser.error('Offline qualification requires one --study-origin and --native-csv')
            receipt = qualify_file(args.native_csv, origins[0], args.output_root)
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
