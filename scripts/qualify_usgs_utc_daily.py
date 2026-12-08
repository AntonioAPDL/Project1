#!/usr/bin/env python3
"""Bounded subdaily USGS probe and explicit UTC-day quadrature qualification.

This is a separate candidate observation series. It neither changes existing
daily inputs nor reconstructs original provisional publication vintages.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

SITE = '11160500'
PARAMETER = '00060'
CFS_TO_CMS = 0.0283168466  # Match the existing repository's explicit conversion.
MAX_BODY_BYTES = 1_000_000
TOTAL_BODY_CAP = 5_000_000
WINDOWS = (
    ('1993_start', '1993-01-01', '1993-01-04'),
    ('2010_start', '2010-01-01', '2010-01-04'),
    ('202101_pre_origin', '2021-01-20', '2021-01-23'),
    ('202106_pre_origin', '2021-06-04', '2021-06-07'),
    ('202110_pre_origin', '2021-10-17', '2021-10-20'),
)
CONTRACT = 'usgs_subdaily_utc_trapezoid_actual_boundaries_v1'
IV_ROOT = 'https://nwis.waterservices.usgs.gov/nwis/iv/'


class EmptyUSGSResponse(ValueError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def now():
    return datetime.now(timezone.utc).isoformat()


def utc_stamp(value):
    if not isinstance(value, str):
        raise ValueError('Timestamp must preserve its original string')
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        raise ValueError('Invalid source timestamp') from None
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError('Source timestamp lacks an explicit UTC offset')
    return dt.astimezone(timezone.utc)


def midnight(day):
    dt = datetime.fromisoformat(day + 'T00:00:00+00:00')
    if dt.date().isoformat() != day:
        raise ValueError('Expected an ISO calendar day')
    return dt


def identity(path):
    path = Path(path).resolve()
    body = path.read_bytes()
    return {'path': str(path), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}


def write_json(path, value):
    with Path(path).open('x') as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write('\n')


def write_csv(path, rows):
    if not rows:
        return None
    with Path(path).open('x', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return identity(path)


def request_url(start_day, end_day, *, padding_seconds=0):
    if midnight(end_day) <= midnight(start_day):
        raise ValueError('A positive bounded observation window is required')
    if padding_seconds not in (0, 3600):
        raise ValueError('Only the declared one-hour retrieval padding is supported')
    start = midnight(start_day) - timedelta(seconds=padding_seconds)
    end = midnight(end_day) + timedelta(seconds=padding_seconds)
    return IV_ROOT + '?' + urlencode({
        'format': 'json', 'sites': SITE, 'parameterCd': PARAMETER,
        'startDT': start.isoformat().replace('+00:00', 'Z'),
        'endDT': end.isoformat().replace('+00:00', 'Z'),
        'siteStatus': 'all'})


def parse_samples(payload, start_day, end_day, *, retain_outside_target=False):
    start, end = midnight(start_day), midnight(end_day)
    series = payload.get('value', {}).get('timeSeries', [])
    if not series:
        raise EmptyUSGSResponse('No USGS time series returned for the requested window')
    matched = []
    for item in series:
        source = item.get('sourceInfo', {})
        sites = {str(row.get('value')) for row in source.get('siteCode', [])}
        parameters = {str(row.get('value')) for row in item.get('variable', {}).get('variableCode', [])}
        if SITE in sites and PARAMETER in parameters:
            matched.append(item)
    if len(matched) != 1:
        raise ValueError('Expected exactly one requested site/discharge time series')
    item = matched[0]
    variable, source = item.get('variable', {}), item.get('sourceInfo', {})
    unit = variable.get('unit', {}).get('unitCode')
    if unit in {'ft3/s', 'ft^3/s', 'cfs'}:
        factor = CFS_TO_CMS
    elif unit in {'m3/s', 'm^3/s'}:
        factor = 1.
    else:
        raise ValueError('Unsupported native discharge unit: ' + str(unit))
    no_data = variable.get('noDataValue')
    samples = []
    for block in item.get('values', []):
        for row in block.get('value', []):
            original = row.get('dateTime')
            stamp = utc_stamp(original)
            inside = start <= stamp <= end
            if not inside and not retain_outside_target:
                raise ValueError('Source response contains timestamps outside the requested window')
            raw = row.get('value')
            try:
                value = float(raw)
                valid = math.isfinite(value) and value >= 0 and (no_data is None or value != float(no_data))
            except (TypeError, ValueError):
                value, valid = None, False
            samples.append({'timestamp_utc': stamp.isoformat(), 'original_timestamp': original,
                            'native_value_text': str(raw), 'native_unit': unit,
                            'discharge_cms': value * factor if valid else None,
                            'sample_valid': valid,
                            'within_target_utc_window': inside,
                            'qualifiers': ','.join(str(q) for q in row.get('qualifiers', [])),
                            'utc_offset_seconds': int(datetime.fromisoformat(original.replace('Z', '+00:00')).utcoffset().total_seconds())})
    if not samples:
        raise EmptyUSGSResponse('Requested USGS time series has no subdaily values in the window')
    stamps = [utc_stamp(row['timestamp_utc']) for row in samples]
    if len(set(stamps)) != len(stamps):
        raise ValueError('Duplicate UTC timestamps cannot be silently reconciled')
    original_ordered = stamps == sorted(stamps)
    samples.sort(key=lambda row: row['timestamp_utc'])
    gaps = [(b-a).total_seconds() for a, b in zip(sorted(stamps), sorted(stamps)[1:])]
    return samples, {
        'site_id': SITE, 'parameter_code': PARAMETER, 'native_unit': unit,
        'conversion_to_cms': factor, 'source_name': source.get('siteName'),
        'source_time_zone_info': source.get('timeZoneInfo'),
        'source_original_order_was_monotone': original_ordered,
        'samples': len(samples), 'invalid_samples': sum(not row['sample_valid'] for row in samples),
        'outside_target_samples': sum(not row['within_target_utc_window'] for row in samples),
        'source_qualifier_definitions': [definition for block in item.get('values', [])
                                       for definition in block.get('qualifier', [])],
        'first_timestamp_utc': min(stamps).isoformat(), 'last_timestamp_utc': max(stamps).isoformat(),
        'native_offsets_seconds': sorted({row['utc_offset_seconds'] for row in samples}),
        'minimum_gap_seconds': min(gaps) if gaps else None,
        'median_gap_seconds': statistics.median(gaps) if gaps else None,
        'maximum_gap_seconds': max(gaps) if gaps else None,
        'qualifier_counts': {q: sum(row['qualifiers'] == q for row in samples)
                             for q in sorted({row['qualifiers'] for row in samples})},
        'original_publication_vintage_reconstructed': False}


def daily_means(samples, start_day, end_day, *, maximum_gap_seconds):
    """Piecewise-linear trapezoids, with observed boundaries and no long gaps."""
    if (type(maximum_gap_seconds) not in (int, float) or not math.isfinite(maximum_gap_seconds)
            or maximum_gap_seconds <= 0):
        raise ValueError('An explicit positive qualification gap threshold is required')
    start, end = midnight(start_day), midnight(end_day)
    if end <= start:
        raise ValueError('A positive date window is required')
    points = [(utc_stamp(row['timestamp_utc']), row) for row in samples]
    if any(b[0] <= a[0] for a, b in zip(points, points[1:])):
        raise ValueError('Daily quadrature requires strictly increasing unique UTC timestamps')
    result = []
    day = start
    while day < end:
        following = day + timedelta(days=1)
        selected = [(stamp, row) for stamp, row in points if day <= stamp <= following]
        stamps = [stamp for stamp, _ in selected]
        gaps = [(b-a).total_seconds() for a, b in zip(stamps, stamps[1:])]
        reasons = []
        if not stamps or stamps[0] != day:
            reasons.append('missing_actual_start_boundary')
        if not stamps or stamps[-1] != following:
            reasons.append('missing_actual_end_boundary')
        if any(not row['sample_valid'] or row['discharge_cms'] is None
               or not math.isfinite(row['discharge_cms']) or row['discharge_cms'] < 0
               for _, row in selected):
            reasons.append('invalid_native_sample')
        if any(gap > maximum_gap_seconds for gap in gaps):
            reasons.append('native_gap_exceeds_qualification_threshold')
        mean = None
        if not reasons:
            terms = [(b[0]-a[0]).total_seconds() * (a[1]['discharge_cms'] + b[1]['discharge_cms']) / 2
                     for a, b in zip(selected, selected[1:])]
            mean = math.fsum(terms) / 86400.
        result.append({'date': day.date().isoformat(), 'interval_start_utc': day.isoformat(),
                       'interval_end_utc': following.isoformat(), 'mean_discharge_cms': mean,
                       'qualification_complete': not reasons, 'unqualified_reasons': ';'.join(reasons),
                       'native_samples_including_boundaries': len(selected),
                       'maximum_observed_gap_seconds': max(gaps) if gaps else None,
                       'qualification_maximum_gap_seconds': maximum_gap_seconds,
                       'qualifiers_present': ';'.join(sorted({row['qualifiers'] for _, row in selected})),
                       'time_contract': CONTRACT,
                       'original_publication_vintage_reconstructed': False})
        day = following
    return result


def capture_probe(output_root, *, maximum_gap_seconds, opener=None, boundary_padding_parent_receipts=None):
    """Retrieve only the five authorized short windows, one worker, no retries."""
    # Validate policy before creating any output or making a request.
    daily_means([], '1993-01-01', '1993-01-02', maximum_gap_seconds=maximum_gap_seconds)
    parents = []
    parent_paths = [Path(path).resolve() for path in boundary_padding_parent_receipts or []]
    if len(set(parent_paths)) != len(parent_paths):
        raise ValueError('Duplicate parent budget receipts')
    for path in parent_paths:
        parent = json.loads(path.read_text())
        if (parent.get('kind') != 'bounded_usgs_subdaily_utc_qualification'
                or parent.get('site_id') != SITE or parent.get('model_fits_started') != 0
                or parent.get('existing_gauge_inputs_modified') is not False
                or parent.get('maximum_gap_seconds') != maximum_gap_seconds
                or type(parent.get('response_bytes_charged')) is not int
                or parent['response_bytes_charged'] < 0):
            raise ValueError('Invalid previous bounded-probe receipt')
        if (parent.get('parent_receipts')
                or parent.get('prior_response_bytes_charged', 0) != 0
                or parent.get('combined_response_bytes_charged', parent['response_bytes_charged'])
                != parent['response_bytes_charged']):
            raise ValueError('Nested parent budget receipts are not supported; provide flat original receipts')
        parents.append(parent)
    prior_charged = sum(parent['response_bytes_charged'] for parent in parents)
    if prior_charged >= TOTAL_BODY_CAP:
        raise ValueError('Previous attempts have exhausted the combined5MB body allowance')
    padding = 3600 if parents else 0
    windows = WINDOWS[-2:] if parents else WINDOWS
    output = Path(output_root).resolve()
    if not any(part.endswith('_runtime') for part in output.parts):
        raise ValueError('Probe outputs must remain outside the repository in a runtime area')
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve()
    frozen = output / 'executed_source.py'
    frozen.write_bytes(source.read_bytes())
    write_json(output / 'source_freeze.json', {'frozen_at_utc': now(),
        'timing': 'before_any_network_request', 'original_source': str(source),
        'frozen_source': identity(frozen)})
    if opener is None:
        opener = build_opener(NoRedirect()).open
    receipt = {'schema_version': 1, 'kind': 'bounded_usgs_subdaily_utc_qualification',
               'started_at_utc': now(), 'contract': CONTRACT, 'site_id': SITE,
               'maximum_response_body_bytes': TOTAL_BODY_CAP, 'per_response_body_cap': MAX_BODY_BYTES,
               'parent_receipts': [identity(path) for path in parent_paths],
               'prior_response_bytes_charged': prior_charged,
               'remaining_stage_body_budget_at_start': TOTAL_BODY_CAP-prior_charged,
               'retrieval_padding_seconds_each_side': padding,
               'response_bytes_observed': 0, 'response_bytes_charged': 0,
               'uncertain_response_body_allowance_bytes': 0, 'workers': 1,
               'maximum_gap_seconds': maximum_gap_seconds,
               'gap_threshold_is_qualification_setting_not_selected_scientific_policy': True,
               'quadrature': 'piecewise_linear_trapezoid_actual_UTC_boundary_samples_no_extrapolation',
               'windows': [], 'source_freeze': identity(output / 'source_freeze.json'),
               'original_publication_vintage_reconstructed': False,
               'full_1993_history_qualified': False, 'existing_gauge_inputs_modified': False,
               'reference_results_modified': False, 'article_modified': False,
               'model_fits_started': 0, 'raw_subdaily_observations_downloaded': False}
    def event(record):
        with (output / 'requests.jsonl').open('a') as handle:
            handle.write(json.dumps({'at_utc': now(), **record}, sort_keys=True) + '\n')
    stop = False
    for name, start, end in windows:
        record = {'name': name, 'start_utc': start + 'T00:00:00Z', 'end_utc': end + 'T00:00:00Z',
                  'requested_url': request_url(start, end, padding_seconds=padding),
                  'retrieval_padding_seconds_each_side': padding}
        remaining = TOTAL_BODY_CAP - prior_charged - receipt['response_bytes_charged']
        if stop or remaining <= 0:
            record.update(status='not_requested', reason='earliest_window_empty' if stop else 'body_budget_exhausted')
            receipt['windows'].append(record)
            continue
        limit = min(MAX_BODY_BYTES, remaining)
        read_complete = False
        event({'event': 'request', 'name': name, 'url': record['requested_url'], 'reserved_body_bytes': limit})
        try:
            request = Request(record['requested_url'], headers={
                'User-Agent': 'Project1-USGS-UTC-qualification/1.0', 'Accept': 'application/json'})
            try:
                response = opener(request, timeout=30)
            except HTTPError as error:
                response = error
            with response:
                record.update(http_status=response.status, response_headers=dict(response.headers), final_url=response.url)
                body = response.read(limit)
                read_complete = True
                receipt['response_bytes_observed'] += len(body)
                receipt['response_bytes_charged'] += len(body)
                raw_path = output / (name + '.response.json')
                raw_path.write_bytes(body)
                record['response'] = identity(raw_path)
                event({'event': 'response', 'name': name, 'status': response.status,
                       'read_bytes': len(body), 'identity': record['response'],
                       'headers': dict(response.headers)})
                if response.status != 200 or len(body) == limit:
                    raise ValueError('HTTP response unsuccessful or bounded body incomplete')
                if response.headers.get('Content-Length') is not None and int(response.headers['Content-Length']) != len(body):
                    raise ValueError('Response size differs from Content-Length')
                payload = json.loads(body)
                samples, metadata = parse_samples(payload, start, end, retain_outside_target=bool(padding))
                receipt['raw_subdaily_observations_downloaded'] = True
                selected = [row for row in samples if row['within_target_utc_window']]
                means = daily_means(selected, start, end, maximum_gap_seconds=maximum_gap_seconds)
                record.update(status='native_window_captured', source_metadata=metadata,
                              samples=write_csv(output / (name + '.samples.csv'), samples),
                              target_samples=write_csv(output / (name + '.target_samples.csv'), selected),
                              utc_daily=write_csv(output / (name + '.utc_daily.csv'), means),
                              completed_UTC_days=sum(row['qualification_complete'] for row in means),
                              attempted_UTC_days=len(means))
        except Exception as error:
            if not read_complete:
                receipt['response_bytes_charged'] += limit
                receipt['uncertain_response_body_allowance_bytes'] += limit
                event({'event': 'uncertain_body_bound_charge', 'name': name, 'charged_bytes': limit})
            record.update(status='empty' if isinstance(error, EmptyUSGSResponse) else 'unresolved',
                          error_type=type(error).__name__, error=str(error))
            event({'event': 'request_error', 'name': name, 'error_type': type(error).__name__, 'error': str(error)})
            if name == WINDOWS[0][0] and isinstance(error, EmptyUSGSResponse):
                stop = True
        receipt['windows'].append(record)
        print(json.dumps({key: record[key] for key in ('name', 'status')}), flush=True)
    receipt['finished_at_utc'] = now()
    receipt['completed_UTC_days'] = sum(row.get('completed_UTC_days', 0) for row in receipt['windows'])
    receipt['combined_response_bytes_charged'] = prior_charged + receipt['response_bytes_charged']
    write_json(output / 'receipt.json', receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root', type=Path, required=True)
    parser.add_argument('--qualification-maximum-gap-seconds', type=float, required=True)
    parser.add_argument('--boundary-padding-parent-receipt', type=Path, action='append')
    args = parser.parse_args()
    receipt = capture_probe(args.output_root, maximum_gap_seconds=args.qualification_maximum_gap_seconds,
                            boundary_padding_parent_receipts=args.boundary_padding_parent_receipt)
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if all(row['status'] == 'native_window_captured' for row in receipt['windows']) else 2


if __name__ == '__main__':
    raise SystemExit(main())
