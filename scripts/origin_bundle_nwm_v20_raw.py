#!/usr/bin/env python3
"""Restore physical daily NWM v2.0 means at one pinned reach, without fitting.

The old recovered v2.0 CSV averages on the log(log1p) scale. It cannot be
converted into arithmetic daily means. This bounded reader downloads only the
Zarr feature stripe containing the known reach, retains its hourly point values
and hashes of compressed inputs, and discards unrelated-reach payloads. A HEAD
plan fixes source ETags and total transfer before any flow payload is fetched.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import shutil
import threading
from typing import Any

import numpy as np
from numcodecs import get_codec
import pandas as pd
import requests

BASE_URL = 'https://noaa-nwm-retro-v2-zarr-pds.s3.us-west-2.amazonaws.com/'
FEATURE_ID = 17682474
FEATURE_INDEX = 1809384


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')


def decode_array(data: bytes, array: dict[str, Any]) -> np.ndarray:
    if array.get('filters') or array.get('order') != 'C' or array.get('zarr_format') != 2:
        raise ValueError('unsupported Zarr layout')
    plain = get_codec(array['compressor']).decode(data)
    return np.frombuffer(plain, dtype=array['dtype'])


def decode_point_chunk(data: bytes, array: dict[str, Any], feature_offset: int,
                       valid_time_rows: int) -> np.ndarray:
    ntime, nfeature = array['chunks']
    flat = decode_array(data, array)
    if flat.size != ntime * nfeature:
        raise ValueError('unexpected decoded chunk dimensions')
    return flat.reshape(ntime, nfeature)[:valid_time_rows, feature_offset].copy()


def physical_daily_means(hours: np.ndarray, packed: np.ndarray,
                         attributes: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame]:
    expected = np.arange(len(hours), dtype=np.int64)
    if not np.array_equal(hours, expected):
        raise ValueError('historical time coordinate is not consecutive hours from origin')
    if np.any(packed == attributes.get('missing_value', -999900)):
        raise ValueError('NWM point contains missing native-hour values')
    values = packed.astype(float) * float(attributes['scale_factor']) + float(attributes.get('add_offset', 0))
    if not np.isfinite(values).all() or np.any(values < 0):
        raise ValueError('NWM point contains invalid physical flows')
    native = pd.DataFrame({'datetime_utc': pd.Timestamp('1993-01-01') + pd.to_timedelta(hours, unit='h'),
                          'streamflow_cms': values, 'packed_streamflow': packed})
    native['date'] = native.datetime_utc.dt.strftime('%Y-%m-%d')
    counts = native.groupby('date').size()
    if not counts.eq(24).all():
        raise ValueError('daily arithmetic means require 24 complete native hours')
    daily = native.groupby('date', as_index=False).agg(streamflow_cms=('streamflow_cms', 'mean'),
                                                     native_hours=('streamflow_cms', 'size'))
    return daily, native.drop(columns='date')


def restore(metadata_path: str | Path, head_plan_path: str | Path, output: str | Path, *,
            byte_cap: int = 2_000_000_000, workers: int = 4,
            disk_reserve: int = 20 * 1024**3) -> dict[str, Any]:
    """Fresh, bounded restore. No automatic retries, overwrite, or fitting."""
    root = Path(output).resolve()
    if root.exists():
        raise FileExistsError(root)
    if not 1 <= workers <= 4:
        raise ValueError('restore supports at most four workers')
    metadata_bytes = Path(metadata_path).read_bytes()
    plan_bytes = Path(head_plan_path).read_bytes()
    metadata = json.loads(metadata_bytes)['metadata']
    plan = json.loads(plan_bytes)
    array, attr = metadata['streamflow/.zarray'], metadata['streamflow/.zattrs']
    if plan['feature_id'] != FEATURE_ID or plan['feature_index'] != FEATURE_INDEX:
        raise ValueError('source plan reach identity mismatch')
    if array['chunks'] != [672, 30000] or array['shape'] != [227904, 2729077]:
        raise ValueError('unexpected source dimensions')
    if attr['units'] != 'm3 s-1' or metadata['time/.zattrs']['units'] != 'hours since 1993-01-01':
        raise ValueError('unexpected native source units')
    chunk_count = (array['shape'][0] + array['chunks'][0] - 1) // array['chunks'][0]
    chunks = plan['chunks']
    if sorted(v['time_chunk'] for v in chunks) != list(range(chunk_count)):
        raise ValueError('HEAD plan does not cover each time stripe exactly once')
    if any(v['feature_chunk'] != FEATURE_INDEX // array['chunks'][1] for v in chunks):
        raise ValueError('HEAD plan feature stripe mismatch')
    # Coordinate compressed lengths are bounded explicitly before flow requests.
    coordinate_plan = []
    for name in ('feature_id', 'latitude', 'longitude'):
        url = BASE_URL + name + '/0'
        response = requests.head(url, timeout=30)
        response.raise_for_status()
        coordinate_plan.append({'name': name, 'url': url, 'bytes': int(response.headers['Content-Length']),
                                'etag': response.headers.get('ETag')})
    for index in range(chunk_count):
        url = BASE_URL + f'time/{index}'
        response = requests.head(url, timeout=30)
        response.raise_for_status()
        coordinate_plan.append({'name': 'time', 'time_chunk': index, 'url': url,
            'bytes': int(response.headers['Content-Length']), 'etag': response.headers.get('ETag')})
    required = sum(v['bytes'] for v in chunks) + sum(v['bytes'] for v in coordinate_plan)
    if required > byte_cap:
        raise ValueError(f'HEAD plan requires {required} payload bytes; cap is {byte_cap}; no flow payload downloaded')
    ancestor = root.parent
    while not ancestor.exists():
        ancestor = ancestor.parent
    if shutil.disk_usage(ancestor).free < disk_reserve + 128 * 1024**2:
        raise ValueError('free disk is below the reserved amount')
    root.mkdir(parents=True)
    (root / 'native_point_chunks').mkdir()
    (root / 'source_zmetadata.json').write_bytes(metadata_bytes)
    (root / 'source_head_plan.json').write_bytes(plan_bytes)
    write_json(root / 'request_plan.json', {'feature_id': FEATURE_ID, 'feature_index': FEATURE_INDEX,
        'required_payload_bytes': required, 'byte_cap': byte_cap, 'workers': workers,
        'disk_reserve_bytes': disk_reserve, 'flow_chunks': chunk_count,
        'coordinate_plan': coordinate_plan, 'no_automatic_retries': True,
        'extractor_sha256': sha256(Path(__file__).read_bytes())})
    state = {'payload_bytes': 0, 'responses': 0}
    lock = threading.Lock()
    ledger = root / 'retrieval_ledger.jsonl'

    def fetch(entry):
        response = requests.get(entry['url'], headers={'If-Match': entry['etag']}, timeout=(20, 120))
        response.raise_for_status()
        data = response.content
        with lock:
            state['payload_bytes'] += len(data)
            state['responses'] += 1
            record = {**entry, 'downloaded_bytes': len(data), 'sha256': sha256(data),
                      'response_etag': response.headers.get('ETag')}
            with ledger.open('a') as handle:
                handle.write(json.dumps(record, sort_keys=True) + '\n')
        if len(data) != entry['bytes'] or response.headers.get('ETag') != entry['etag']:
            raise ValueError('source changed after HEAD or returned unexpected length')
        if state['payload_bytes'] > byte_cap:
            raise RuntimeError('payload-byte cap exceeded')
        return data

    values = {}
    for entry in coordinate_plan[:3]:
        decoded = decode_array(fetch(entry), metadata[entry['name'] + '/.zarray'])
        values[entry['name']] = decoded[FEATURE_INDEX].item()
    if values['feature_id'] != FEATURE_ID:
        raise ValueError('downloaded coordinate identifies a different reach')
    time_chunks = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fetch, e): e for e in coordinate_plan[3:]}
        for future in as_completed(futures):
            entry = futures[future]
            time_chunks[entry['time_chunk']] = decode_array(future.result(), metadata['time/.zarray'])
    hours = np.concatenate([time_chunks[i] for i in range(chunk_count)])[:array['shape'][0]]
    if not np.array_equal(hours, np.arange(array['shape'][0])):
        raise ValueError('downloaded hourly coordinate has gaps or unexpected offset')

    def get_flow(entry):
        row = entry['time_chunk']
        expected_url = BASE_URL + f'streamflow/{row}.{entry["feature_chunk"]}'
        if entry['url'] != expected_url:
            raise ValueError('flow HEAD URL differs from pinned source')
        data = fetch(entry)
        nvalid = min(array['chunks'][0], array['shape'][0] - row * array['chunks'][0])
        point = decode_point_chunk(data, array, FEATURE_INDEX % array['chunks'][1], nvalid)
        np.savez_compressed(root / 'native_point_chunks' / f'{row:04d}.npz', packed=point)
        return row, point

    point_chunks = {}
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for row, point in pool.map(get_flow, chunks):
                point_chunks[row] = point
        packed = np.concatenate([point_chunks[i] for i in range(chunk_count)])
        daily, native = physical_daily_means(hours, packed, attr)
        daily['version'] = '2.0'
        daily['feature_id'] = FEATURE_ID
        daily['feature_latitude'] = values['latitude']
        daily['feature_longitude'] = values['longitude']
        native_path = root / 'nwm_v20_point_hourly.csv'
        daily_path = root / 'nwm_v20_raw_daily.csv'
        native.to_csv(native_path, index=False)
        daily.to_csv(daily_path, index=False)
        evidence = {'status': 'complete', 'source': BASE_URL, 'version': '2.0',
            'feature_id': FEATURE_ID, 'feature_index': FEATURE_INDEX, 'latitude': values['latitude'],
            'longitude': values['longitude'], 'aggregation': 'arithmetic mean of 24 physical hourly flows',
            'aggregation_scale': 'raw_cms', 'native_units': 'm3 s-1',
            'start_date': daily.date.min(), 'end_date': daily.date.max(),
            'hourly_rows': len(native), 'daily_rows': len(daily), 'native_hours_per_day': 24,
            'required_payload_bytes': required, 'payload_bytes': state['payload_bytes'],
            'byte_cap': byte_cap, 'source_zmetadata_sha256': sha256(metadata_bytes),
            'source_head_plan_sha256': sha256(plan_bytes),
            'native_point_csv': str(native_path), 'native_point_sha256': sha256(native_path.read_bytes()),
            'daily_csv': str(daily_path), 'daily_csv_sha256': sha256(daily_path.read_bytes()),
            'retrieval_ledger_sha256': sha256(ledger.read_bytes()),
            'extractor_sha256': sha256(Path(__file__).read_bytes()),
            'old_transformed_daily_values_replaced': False, 'model_fitting_performed': False}
        if state['payload_bytes'] != required:
            raise RuntimeError('downloaded total does not match HEAD plan')
        write_json(root / 'nwm_v20_raw_daily.metadata.json', evidence)
        return evidence
    except Exception as exc:
        write_json(root / 'failure.json', {'error': str(exc), **state, 'partial_point_chunks_retained': True})
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata', required=True, type=Path)
    parser.add_argument('--head-plan', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--byte-cap', type=int, default=2_000_000_000)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    result = restore(args.metadata, args.head_plan, args.output, byte_cap=args.byte_cap, workers=args.workers)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
