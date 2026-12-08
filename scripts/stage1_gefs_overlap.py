#!/usr/bin/env python3
"""Pure request planning and native decoding for the fixed Stage 1 GEFS pair.

This module performs no network requests and writes no files. The campaign
collector owns transport, cumulative allowances, source retention and receipts.
Earlier collectors and their fixed execution scopes remain unchanged.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import re

import qualify_gefs_daily_comparison as daily

prior, legacy = daily.prior, daily.legacy
TARGETS = ('2020-09-26', '2020-09-30')
LEADS = (54, 60, 66, 72)
VARIABLES = ('APCP', 'SOILW')
SOURCE_FILES = (__file__, daily.__file__, prior.__file__, legacy.__file__)


def object_tasks():
    return [{'target_date': target, 'member': member, 'lead_hours': lead,
             'object_url': legacy.object_url(daily.target_identity(target)['weather_issue_date'], member, lead)}
            for target in TARGETS for member in prior.MEMBERS for lead in LEADS]


def _task(value):
    target, member, lead = value.get('target_date'), value.get('member'), value.get('lead_hours')
    if target not in TARGETS or type(member) is not int or member not in prior.MEMBERS or (
            type(lead) is not int or lead not in LEADS):
        raise ValueError('Task is outside the fixed Stage 1 target/member/lead scope')
    expected = {'target_date': target, 'member': member, 'lead_hours': lead,
                'object_url': legacy.object_url(daily.target_identity(target)['weather_issue_date'], member, lead)}
    if value.get('object_url') != expected['object_url']:
        raise ValueError('Task URL differs from its fixed initialization/member/lead')
    return expected


def _headers(value):
    lower = {str(key).lower().replace('_', '-'): item for key, item in value.items()}
    return {name: lower.get(name.replace('_', '-')) for name in
            ('etag', 'last_modified', 'content_range', 'content_length', 'content_encoding')}


def _request_id(url, start=None, end=None):
    return 'stage1-gefs-' + hashlib.sha256(f'{url}:{start}:{end}'.encode()).hexdigest()[:24]


def _source_headers(value, target):
    headers = _headers(value)
    if not headers['etag']:
        raise ValueError('Retained GEFS response requires an ETag')
    daily.retained_time(headers['last_modified'], target)
    if headers['content_encoding'] not in (None, '', 'identity'):
        raise ValueError('Encoded GEFS response is not an exact native response')
    return headers


def plan():
    return {'schema_version': 1, 'kind': 'stage1_fixed_gefs_overlap_plan',
            'targets': [daily.target_identity(target) for target in TARGETS],
            'time_contract': prior.CONTRACT, 'cell': dict(legacy.CELL),
            'members': list(prior.MEMBERS), 'lead_hours': list(LEADS),
            'object_tasks': 248, 'index_requests': 248, 'selected_field_records': 496,
            'normal_http_gets': 744, 'daily_member_rows': 62, 'daily_mean_rows': 2,
            'index_maximum_bytes': daily.INDEX_LIMIT,
            'selected_message_maximum_bytes': daily.MESSAGE_LIMIT,
            'source_version_evidence': daily.VERSION_EVIDENCE,
            'index_timestamp_policy': 'strict retained timestamp; late derived indexes remain unresolved',
            'network_requests_made': 0, 'model_fits_started': 0,
            'first_publication_proven': False, 'source_recipe_adopted': False,
            'source_body_budget_owner': 'unified Stage 1 collector'}


def index_requests():
    return [{**task, 'id': _request_id(task['object_url'] + '.idx'), 'category': 'gefs',
             'role': 'gefs_index', 'url': task['object_url'] + '.idx',
             'headers': {'Accept-Encoding': 'identity'}, 'expected_status': 200,
             'max_body_bytes': daily.INDEX_LIMIT}
            for task in object_tasks()]


def range_requests(task, index_body, index_headers):
    """Derive two bounded exact-message requests from retained index bytes."""
    task = _task(task)
    if not isinstance(index_body, bytes) or not 0 < len(index_body) <= daily.INDEX_LIMIT:
        raise ValueError('Index must contain bounded retained native bytes')
    headers = _source_headers(index_headers, task['target_date'])
    if headers['content_length'] is not None and str(headers['content_length']) != str(len(index_body)):
        raise ValueError('Index length differs from the retained response')
    entries = legacy.parse_idx(index_body.decode('utf-8', errors='strict'))
    expected_date = daily.target_identity(task['target_date'])['weather_issue_date'].replace('-', '') + '00'
    if any(':d=' + expected_date + ':' not in row['raw'] for row in entries):
        raise ValueError('Index contains another initialization')
    requests = []
    for entry in legacy.select_ranges(entries, task['lead_hours']):
        start, end = entry['start'], entry['end']
        if start < 0 or not 0 < end - start + 1 <= daily.MESSAGE_LIMIT:
            raise ValueError('Selected field range is outside the native-message allowance')
        requests.append({**task, 'id': _request_id(task['object_url'], start, end),
                         'category': 'gefs', 'role': 'gefs_native_field',
                         'url': task['object_url'], 'short_name': entry['short_name'],
                         'headers': {'Accept-Encoding': 'identity', 'Range': f'bytes={start}-{end}'},
                         'expected_status': 206, 'max_body_bytes': end - start + 1,
                         'byte_start': start, 'byte_end': end,
                         'index_sha256': legacy.sha256_bytes(index_body), 'index_line': entry['raw'],
                         'index_etag': headers['etag'], 'index_last_modified': headers['last_modified']})
    if {row['short_name'] for row in requests} != set(VARIABLES) or len(requests) != 2:
        raise ValueError('Index does not identify the required unique field pair')
    return requests


def _range_request(request):
    task = _task(request)
    start, end, variable = request.get('byte_start'), request.get('byte_end'), request.get('short_name')
    if (type(start) is not int or type(end) is not int or start < 0 or end < start
            or end - start + 1 > daily.MESSAGE_LIMIT or variable not in VARIABLES
            or request.get('url') != task['object_url']
            or request.get('max_body_bytes') != end - start + 1
            or request.get('expected_status') != 206
            or request.get('headers') != {'Accept-Encoding': 'identity', 'Range': f'bytes={start}-{end}'}
            or not re.fullmatch(r'[0-9a-f]{64}', str(request.get('index_sha256', '')))):
        raise ValueError('Native request differs from its fixed exact-range scope')
    line = legacy.parse_idx(request.get('index_line', ''))[0]
    if line['offset'] != start or line['short_name'] != variable or line['level'] != (
            'surface' if variable == 'APCP' else '0-0.1 m below ground'):
        raise ValueError('Native range does not match its retained index line')
    expected_date = daily.target_identity(task['target_date'])['weather_issue_date'].replace('-', '') + '00'
    if ':d=' + expected_date + ':' not in line['raw']:
        raise ValueError('Native index line has another initialization')
    _source_headers({'ETag': request.get('index_etag'),
                     'Last-Modified': request.get('index_last_modified')}, task['target_date'])
    return task


def decode_range(request, body, response_headers, *, retained_index_path=None, retained_message_path=None):
    """Decode a retained exact-message response; perform no transport or writes."""
    task = _range_request(request)
    target, member, lead = task['target_date'], task['member'], task['lead_hours']
    headers = _source_headers(response_headers, target)
    start, end = request['byte_start'], request['byte_end']
    match = re.fullmatch(r'bytes ([0-9]+)-([0-9]+)/([0-9]+)', headers['content_range'] or '')
    if (not isinstance(body, bytes) or len(body) != end - start + 1 or not match
            or int(match[1]) != start or int(match[2]) != end or int(match[3]) <= end
            or (headers['content_length'] is not None and str(headers['content_length']) != str(len(body)))):
        raise ValueError('Native body or Content-Range differs from the exact selected message')
    identity = daily.target_identity(target)
    variable = request['short_name']
    row = {'target_date': target, 'study_origin': identity['study_origin'],
           'weather_issue_date': identity['weather_issue_date'],
           'cycle_hour_utc': 0, 'member': member, 'lead_hours': lead,
           **legacy.decode_message(body, variable, lead),
           **prior.decode_surface_evidence(body, variable),
           **daily.decode_source_evidence(body, variable, identity['weather_issue_date'], member, lead),
           'object_url': task['object_url'], 'byte_start': start, 'byte_end': end,
           'object_size': int(match[3]), 'index_sha256': request['index_sha256'],
           'index_line': request['index_line'], 'index_etag': request['index_etag'],
           'index_last_modified': request['index_last_modified'],
           'retained_index_path': retained_index_path, 'retained_message_path': retained_message_path,
           'etag': headers['etag'], 'last_modified': headers['last_modified'],
           'interval_evidence': 'decoded_grib_message', 'time_contract': prior.CONTRACT}
    prior.validate_native([row], identity['study_origin'], complete=False)
    return row


def assemble(rows):
    """Require both complete native daily sets and reproduce all member means."""
    rows = list(rows)
    if len(rows) != 496 or {row.get('target_date') for row in rows} != set(TARGETS):
        raise ValueError('Both fixed complete daily native sets are required')
    grouped = defaultdict(list)
    for row in rows:
        _task(row)
        grouped[row['object_url']].append(row)
    for values in grouped.values():
        if len(values) != 2 or {row.get('short_name') for row in values} != set(VARIABLES):
            raise ValueError('Each native object requires its unique precipitation/soil pair')
        for key in ('etag', 'last_modified', 'object_size', 'index_sha256', 'index_etag', 'index_last_modified'):
            if not values[0].get(key) or values[0].get(key) != values[1].get(key):
                raise ValueError('Native object/index identity differs between its selected fields: ' + key)
        for row in values:
            start, end = row.get('byte_start'), row.get('byte_end')
            if (type(start) is not int or type(end) is not int or start < 0 or end < start
                    or end >= row['object_size'] or row.get('message_bytes') != end - start + 1):
                raise ValueError('Native row range/size identity is inconsistent')
    native, members, means, checks = [], [], [], []
    for target in TARGETS:
        selected = sorted((row for row in rows if row['target_date'] == target),
                          key=lambda row: (row['member'], row['lead_hours'], row['short_name']))
        daily_members, mean, check = daily.aggregate_target(selected, target)
        native.extend(selected)
        members.extend(daily_members)
        means.append(mean)
        checks.append({'target_date': target, **check})
    return {'status': 'qualified_daily_extraction', 'native_rows': native, 'daily_members': members,
            'daily_means': means, 'checks': checks, 'native_field_count': len(native),
            'daily_member_count': len(members), 'daily_mean_count': len(means),
            'first_publication_proven': False, 'source_recipe_adopted': False, 'model_fits_started': 0}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    print(json.dumps(plan(), indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
