#!/usr/bin/env python3
"""Offline native qualification for the fixed GEFS mean/control representation.

The existing qualified ecCodes decoder supplies native checks and exact linear
arithmetic.  This module binds those checks to the closed metadata packet and
requires complete UTC days.  It performs no requests, source adoption or fits.
The fixed GEFS point is 37 N, 122 W; a historical source's different spatial
definition is not silently substituted here.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from fractions import Fraction

import gefs_mean_control_math as native

PILOT_DAYS = ('2020-09-26', '2020-09-27', '2021-01-01', '2021-01-02')
ROLES = ('control', 'provider_mean')
VARIABLES = ('APCP', 'SOILW')
HOST = 'https://noaa-gefs-pds.s3.amazonaws.com/'
MAX_MESSAGE_BYTES = 2 * 1024**2


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _day(value):
    require(isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value),
            'An explicit ISO calendar day is required')
    stamp = datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
    require(stamp.date().isoformat() == value, 'Invalid calendar day')
    return stamp


def generation_time(value):
    """Parse a retained RFC HTTP date or explicit-zone ISO instant strictly."""
    require(isinstance(value, str) and bool(value) and value == value.strip(),
            'A nonempty generation timestamp is required')
    try:
        stamp = (parsedate_to_datetime(value) if ',' in value else
                 datetime.fromisoformat(value.replace('Z', '+00:00')))
    except (ValueError, TypeError, OverflowError):
        raise ValueError('An explicit, valid native generation timestamp is required') from None
    require(stamp.tzinfo is not None and stamp.utcoffset() is not None,
            'Native generation timestamps must include their timezone')
    return stamp.astimezone(timezone.utc)


def field_identity(row):
    """Validate an exact metadata-selected field without reading any source."""
    require(isinstance(row, dict), 'An exact metadata field row is required')
    task, selected, parent = row['task'], row['range'], row['parent']
    require(isinstance(row['field_id'], str) and bool(row['field_id']), 'A distinct field ID is required')
    role, lead, issue = task['role'], task['lead_hours'], task['weather_issue_date']
    require(role in ROLES and type(lead) is int and 54 <= lead <= 720 and lead % 6 == 0,
            'Only the declared mean/control six-hour endpoints are supported')
    stamp = _day(issue)
    require(task['cycle_hour_utc'] == 0 and type(task['cycle_hour_utc']) is int,
            'The frozen GEFS cycle must be 00 UTC')
    stem = 'gec00' if role == 'control' else 'geavg'
    key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{lead:03d}'
    require(row['url'] == task['url'] == HOST + key and task['source_key'] == key,
            'Native URL differs from its exact issue, role, grid or lead')
    require(task['variables'] == ['SOILW', 'APCP'], 'The frozen two-variable task changed')
    require(type(parent['size']) is int and parent['size'] > 0
            and isinstance(parent['etag'], str) and re.fullmatch(r'"[A-Fa-f0-9]{32}(?:-[0-9]+)?"', parent['etag'])
            and isinstance(parent['last_modified'], str) and bool(parent['last_modified']),
            'A positive native parent size and strong retained generation reference are required')
    generation_time(parent['last_modified'])
    start, end, variable = selected['start'], selected['end'], selected['short_name']
    require(type(start) is int and type(end) is int and 0 <= start <= end < parent['size']
            and end - start + 1 <= MAX_MESSAGE_BYTES, 'The exact selected range is outside the native parent or cap')
    require(selected.get('offset', start) == start, 'Selected range and index offset differ')
    require(variable in VARIABLES, 'Only APCP and SOILW are supported')
    require(selected['level'] == ('surface' if variable == 'APCP' else '0-0.1 m below ground'),
            'Selected native layer differs')
    expected = f'{lead-6}-{lead} hour acc fcst' if variable == 'APCP' else f'{lead} hour fcst'
    require(selected['description'] == expected, 'Selected native temporal interval differs')
    raw_index = selected.get('raw')
    if raw_index is not None:
        require(isinstance(raw_index, str)
                and f':{start}:d={issue.replace("-", "")}00:{variable}:{selected["level"]}:{expected}:' in raw_index,
                'Selected index line differs from the explicit field identity')
    valid = stamp + timedelta(hours=lead)
    target = (valid - timedelta(microseconds=1)).date().isoformat()
    start_lead = ((lead - 1) // 24) * 24
    require(stamp + timedelta(hours=start_lead) == _day(target), 'Daily interval is not aligned to UTC midnight')
    return {'field_id': row['field_id'], 'role': role, 'variable': variable,
            'issue_date': issue, 'lead_hours': lead, 'target_date': target,
            'day_start_lead': start_lead, 'start': start, 'end': end}


def validate_response(row, response):
    """Optional extra check of already recorded native HTTP response evidence.

    Acquisition must independently send If-Match before reading.  Matching a
    returned generation is corroboration, not historical publication evidence.
    """
    identity = field_identity(row)
    require(isinstance(response, dict) and response['status'] == 206,
            'The exact native range must return HTTP 206')
    headers = {}
    for key, value in response['headers'].items():
        require(isinstance(key, str) and re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", key),
                'A literal HTTP header name is required')
        name = key.lower()
        require(name not in headers, 'Duplicate case-folded native response header')
        headers[name] = value
    expected = f'bytes {identity["start"]}-{identity["end"]}/{row["parent"]["size"]}'
    require(headers.get('content-range') == expected, 'Native response range or parent size differs')
    require(headers.get('content-length') == str(identity['end'] - identity['start'] + 1),
            'Native response body length differs')
    require(headers.get('etag') == row['parent']['etag']
            and generation_time(headers.get('last-modified')) == generation_time(row['parent']['last_modified']),
            'Native response generation differs from closed metadata')
    require(headers.get('content-encoding') in (None, '', 'identity'), 'Native byte representation was encoded')
    return True


def qualify_field(raw, fieldrow, *, response=None):
    """Decode one exact selected message using the existing strict native checks.

    Cache/transport producers must independently qualify how the bytes are
    associated with this generation and range.  The returned binding records
    that exact reference without claiming an unobserved historical release.
    """
    ref = field_identity(fieldrow)
    require(isinstance(raw, bytes) and len(raw) == ref['end'] - ref['start'] + 1,
            'Native message bytes differ from the exact selected range')
    if response is not None:
        validate_response(fieldrow, response)
    decoded = native.decode_grib_field(raw,
        role='provider_perturbed_mean' if ref['role'] == 'provider_mean' else 'control',
        variable=ref['variable'], issue_date=ref['issue_date'], lead_hours=ref['lead_hours'])
    require(decoded['cell'] == native.CELL, 'The fixed GEFS spatial definition changed')
    binding = {'url': fieldrow['url'], 'parent': dict(fieldrow['parent']),
               'range': dict(fieldrow['range']), 'field_id': ref['field_id'],
               'task': dict(fieldrow['task'])}
    for key in ('parent_record', 'index_payload'):
        if key in fieldrow:
            binding[key] = fieldrow[key]
    return {**decoded, 'field_id': ref['field_id'], 'target_date': ref['target_date'],
            'day_start_lead': ref['day_start_lead'], 'metadata_plan_binding': binding,
            'matching_http_generation_checked': response is not None,
            'historical_publication_proven': False, 'source_edition_qualified': False,
            'source_adopted': False, 'model_fits_started': 0}


def select_pilot(fields):
    """Return exactly 64 fields selected by fixed calendar dates, without values.

    The first two rolling-history days and two winter days exercise complete
    daily operators.  They are calendar probes, not observed wet/dry episodes.
    """
    rows = [(row, field_identity(row)) for row in fields]
    require(len({ref['field_id'] for _, ref in rows}) == len(rows), 'Duplicate field IDs in the metadata packet')
    selected = [(row, ref) for row, ref in rows if ref['target_date'] in PILOT_DAYS]
    expected = {(day, role, variable, lead) for day in PILOT_DAYS for role in ROLES
                for variable in VARIABLES for lead in (54, 60, 66, 72)}
    keys = [(ref['target_date'], ref['role'], ref['variable'], ref['lead_hours']) for _, ref in selected]
    require(len(keys) == 64 and set(keys) == expected, 'The four fixed complete rolling-history pilot days are missing or ambiguous')
    return [ref['field_id'] for _, ref in sorted(selected,
            key=lambda x:(x[1]['target_date'], x[1]['lead_hours'], x[1]['role'], x[1]['variable']))]


def _checked_scalar(record):
    """Recheck physical metadata and packet consistency before aggregation.

    Full scalar-to-message verification still requires replaying the retained
    native bytes; a scalar plus its reported hash is not an independent decode.
    """
    require(record.get('source_recipe_adopted') is False
            and record.get('historical_publication_proven') is False
            and record.get('source_edition_qualified') is False
            and record.get('source_adopted') is False
            and record.get('model_fits_started') == 0,
            'A technical native check cannot be promoted to a scientific release or fit')
    binding = record['metadata_plan_binding']
    row = {**binding, 'task': binding.get('task')}
    # Older frozen bindings omit the repeated task.  Reconstruct its exact
    # identity from the strict native record, then revalidate the bound URL.
    if row['task'] is None:
        role = 'provider_mean' if record['role'] == 'provider_perturbed_mean' else record['role']
        source_key = binding['url'][len(HOST):] if binding['url'].startswith(HOST) else ''
        row['task'] = {'role': role, 'lead_hours': record['lead_hours'],
            'weather_issue_date': record['issue_date'], 'cycle_hour_utc': 0,
            'source_key': source_key, 'url': binding['url'], 'variables': ['SOILW', 'APCP']}
    ref = field_identity(row)
    require(record['field_id'] == ref['field_id'] and record['target_date'] == ref['target_date']
            and record['day_start_lead'] == ref['day_start_lead']
            and record['variable'] == ref['variable'], 'Native scalar and metadata-plan identities differ')
    checked = native.validate_native_metadata(record['metadata'], role=record['role'],
        variable=record['variable'], issue_date=record['issue_date'], lead_hours=record['lead_hours'],
        value=record['value'], point_present=True, member=record.get('member'))
    require(all(record[key] == value for key, value in checked.items()), 'Native scalar or physical identity changed after qualification')
    require(re.fullmatch(r'[0-9a-f]{64}', record['message_sha256'])
            and record['message_bytes'] == ref['end'] - ref['start'] + 1,
            'Native literal message identity is incomplete')
    return ref


def aggregate_days(records):
    """Require complete role/variable endpoints and return compact UTC daily rows.

    Precipitation is the sum of four disjoint six-hour accumulations.  Soil is
    the mean of four instantaneous right endpoints.  Six-hour accumulation
    resets are validated directly; cumulative-forecast differencing is never
    substituted.  Physical mean/control combination precedes log transforms.
    """
    require(isinstance(records, (list, tuple)) and bool(records), 'At least one complete day is required')
    groups, field_ids, message_keys = {}, set(), set()
    for record in records:
        ref = _checked_scalar(record)
        require(ref['field_id'] not in field_ids, 'Duplicate native field ID')
        field_ids.add(ref['field_id'])
        key = (ref['issue_date'], ref['target_date'], ref['day_start_lead'])
        member_key = (*key, ref['role'], ref['variable'], ref['lead_hours'])
        require(member_key not in message_keys, 'Duplicate native role/variable endpoint')
        message_keys.add(member_key)
        groups.setdefault(key, []).append(record)
    output = []
    for (issue, target, start), day in sorted(groups.items()):
        by_key = {(x['role'], x['variable'], x['lead_hours']): x for x in day}
        leads = tuple(start + 6*i for i in range(1, 5))
        expected = {(role, variable, lead) for role in ('control', 'provider_perturbed_mean')
                    for variable in VARIABLES for lead in leads}
        require(len(day) == 16 and set(by_key) == expected, 'Complete UTC day requires four endpoints for both variables and both roles')
        per_variable, role_values = {}, {}
        for variable in VARIABLES:
            combined = [native.combine_mean_control(by_key[('provider_perturbed_mean', variable, lead)],
                                                   by_key[('control', variable, lead)]) for lead in leads]
            aggregate = native.aggregate_daily(combined, variable=variable, start_lead=start)
            per_variable[variable] = aggregate
            role_values[variable] = {role: native.aggregate_daily(
                [by_key[(role, variable, lead)] for lead in leads], variable=variable, start_lead=start)['value']
                for role in ('control', 'provider_perturbed_mean')}
            # A different operation order verifies linear commutation exactly.
            control = native.aggregate_daily([by_key[('control', variable, lead)] for lead in leads],
                                            variable=variable, start_lead=start)
            mean = native.aggregate_daily([by_key[('provider_perturbed_mean', variable, lead)] for lead in leads],
                                         variable=variable, start_lead=start)
            independent = (30*Fraction(mean['value_exact']) + Fraction(control['value_exact']))/31
            require(Fraction(aggregate['value_exact']) == independent, 'Role-first and endpoint-first daily arithmetic differ')
        require(per_variable['APCP']['cell'] == per_variable['SOILW']['cell'] == native.CELL
                and per_variable['APCP']['grid_section_md5'] == per_variable['SOILW']['grid_section_md5'],
                'Variables have different native spatial supports')
        precip, soil = per_variable['APCP']['value'], per_variable['SOILW']['value']
        output.append({'kind': 'gefs_mean_control_native_qualified_day',
            'target_date': target, 'weather_issue_date': issue, 'cycle_hour_utc': 0,
            'interval_start_utc': target + 'T00:00:00Z',
            'interval_end_utc': (_day(target) + timedelta(days=1)).strftime('%Y-%m-%dT00:00:00Z'),
            'day_start_lead_hours': start, 'native_endpoints_hours': list(leads),
            'cell': dict(native.CELL), 'grid_section_md5': per_variable['APCP']['grid_section_md5'],
            'ppt_mm': precip, 'soil_m3_m3': soil, 'log1p_ppt_mm': math.log1p(precip),
            'log1p_soil_m3_m3': math.log1p(soil),
            'physical_values_exact': {key: value['value_exact'] for key, value in per_variable.items()},
            'encoding_absolute_bounds': {key: value['encoding_absolute_bound'] for key, value in per_variable.items()},
            'role_daily_values': role_values,
            'formula': '(30*provider_perturbed_mean+control)/31',
            'precipitation_operator': 'sum_four_disjoint_6h_accumulations',
            'soil_operator': 'mean_four_6h_right_endpoints', 'native_field_count': 16,
            'source_fields': [{'field_id': x['field_id'], 'sha256': x['message_sha256'],
                               'bytes': x['message_bytes']} for x in sorted(day, key=lambda x:x['field_id'])],
            'actual_all30_participation_proven': False, 'member_level_paths_reconstructed': False,
            'historical_publication_proven': False, 'source_edition_qualified': False,
            'source_adopted': False, 'input_release_promoted': False, 'model_fits_started': 0})
    return output
