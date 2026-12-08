#!/usr/bin/env python3
"""Prepare fixed-first-record CFS probes from retained advertised parents.

No network is performed. A 16-byte in-band GRIB2 indicator identifies one
message at offset zero. It never establishes the selected date, historical
edition, physical mapping or completeness of a daily series.
"""
import argparse
import hashlib
import json
from pathlib import Path

from cfs_source_qualification import parse_catalog_capture
import cfs_source_qualification

MAX_FIELD_BYTES = 4 * 1024**2
REQUIRED_ROLES = {('early', 'prate'), ('early', 'soilm1'),
                  ('modern', 'prate'), ('modern', 'soilm1')}


def identity(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def indicator_length(raw, parent_bytes):
    if len(raw) != 16 or raw[:4] != b'GRIB' or raw[7] != 2:
        raise ValueError('First bytes are not an exact GRIB2 indicator')
    size = int.from_bytes(raw[8:16], 'big')
    if not 20 <= size <= MAX_FIELD_BYTES or size > parent_bytes:
        raise ValueError('First native message exceeds the finite field allowance or parent')
    return size


def check_roles(tasks):
    if len(tasks) != 4 or {(t.get('family'), t.get('variable_hint')) for t in tasks} != REQUIRED_ROLES \
            or len({t['url'] for t in tasks}) != 4 or len({t['id'] for t in tasks}) != 4:
        raise ValueError('Exactly four distinct precipitation/soil parents across both streams are required')


def header_manifest(receipt_path):
    receipt = json.loads(Path(receipt_path).read_bytes())
    tasks = []
    for row in receipt['records']:
        if not row['complete'] or row['url'] != row['task']['url']:
            raise ValueError('All declared parent metadata dependencies must be complete')
        parsed = parse_catalog_capture(row)
        parent = parsed.get('advertised_parent_metadata', {})
        links = [x for x in parsed['links'] if x['kind'] == 'advertised_native_parent']
        if len(links) != 1 or parent.get('declared_data_format') != 'GRIB-2':
            raise ValueError('Exactly one declared GRIB2 HTTPServer parent is required')
        if not parent['name'].startswith(row['task']['variable_hint'] + '.') or \
                not parent.get('declared_id') or not links[0]['url'].endswith('/' + parent['declared_id']):
            raise ValueError('Advertised native parent differs from the declared variable or dataset identity')
        tasks.append({'id': row['id'].replace('_file_metadata', '_native_indicator'),
            'url': links[0]['url'], 'method': 'GET', 'category': 'metadata',
            'family': row['task']['family'], 'max_body_bytes': 16,
            'variable_hint': row['task']['variable_hint'],
            'expected_status': 206, 'expected_total_bytes': parent['declared_size_bytes'],
            'headers': {'Range': 'bytes=0-15'}, 'metadata_only': True,
            'automatic_retries': 0, 'parent_url': row['url'],
            'parent_sha256': parsed['source_identity']['sha256'],
            'role': 'fixed_first_inband_GRIB2_indicator_not_a_field_or_daily_value'})
    check_roles(tasks)
    return {'kind': 'cfs_four_fixed_native_indicator_probes',
            'dependency': identity(receipt_path), 'tasks': tasks,
            'native_date_unknown_before_decode': True, 'source_recipe_adopted': False}


def field_manifest(receipt_path):
    receipt = json.loads(Path(receipt_path).read_bytes())
    tasks = []
    for row in receipt['records']:
        if not row['complete'] or row.get('status') != 206:
            raise ValueError('All native indicator probes must be complete exact ranges')
        task = row['task']
        if row['url'] != task['url'] or task.get('method') != 'GET' or \
                task.get('category') != 'metadata' or task.get('metadata_only') is not True or \
                task.get('expected_status') != 206 or task.get('max_body_bytes') != 16 or \
                task.get('headers', {}).get('Range') != 'bytes=0-15':
            raise ValueError('Retained task was not the declared fixed sixteen-byte indicator probe')
        raw = Path(row['body_path']).read_bytes()
        if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError('Retained native indicator identity changed')
        parent_bytes = row['task']['expected_total_bytes']
        if row['headers'].get('Content-Range') != f'bytes 0-15/{parent_bytes}':
            raise ValueError('Indicator range or declared parent size differs')
        size = indicator_length(raw, parent_bytes)
        headers = {'Range': f'bytes=0-{size-1}'}
        etag = row['headers'].get('ETag')
        modified = row['headers'].get('Last-Modified')
        if etag and not etag.startswith('W/'):
            headers['If-Match'] = etag
        elif modified:
            headers['If-Unmodified-Since'] = modified
        else:
            raise ValueError('No parent version guard was returned for a native range')
        tasks.append({'id': row['id'].replace('_native_indicator', '_first_native_field'),
            'url': row['url'], 'method': 'GET', 'category': 'native_probe',
            'family': row['task']['family'], 'max_body_bytes': size,
            'variable_hint': row['task']['variable_hint'],
            'expected_status': 206, 'expected_total_bytes': parent_bytes,
            'headers': headers, 'metadata_only': False, 'automatic_retries': 0,
            'parent_indicator_sha256': row['sha256'],
            'role': 'fixed_first_record_diagnostic_no_date_or_edition_assumed'})
    check_roles(tasks)
    return {'kind': 'cfs_four_fixed_first_native_messages',
            'dependency': identity(receipt_path), 'tasks': tasks,
            'total_reserved_body_bytes': sum(x['max_body_bytes'] for x in tasks),
            'sample_days_qualified': False, 'source_recipe_adopted': False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind', choices=['headers', 'fields'])
    p.add_argument('--receipt', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    value = (header_manifest if args.kind == 'headers' else field_manifest)(args.receipt)
    value['code_dependencies'] = [identity(__file__), identity(cfs_source_qualification.__file__)]
    with args.output.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({'kind': value['kind'], 'requests': len(value['tasks']), 'network_requests': 0}))


if __name__ == '__main__':
    main()
