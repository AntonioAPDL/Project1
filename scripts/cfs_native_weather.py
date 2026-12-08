#!/usr/bin/env python3
"""Offline CFS GRIB observation, crosswalk checks and UTC-day arithmetic.

No archive requests or model fitting are performed. Provider mapping,
historical-edition eligibility and scientific adoption are separate facts.
Observing a readable GRIB message does not establish any of those facts.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone

SITE = (37.0443931, -122.072464)
DAYS = ('1993-01-01', '2020-09-30')
UTC = timezone.utc
MAX_MESSAGE_BYTES = 16_000_000
MAX_GRID_POINTS = 5_000_000
SOIL_QUANTITY = 'total_soil_moisture_water_equivalent'
PRECIP_QUANTITY = 'total_surface_precipitation_water_equivalent'
PHASE = 'total_liquid_plus_frozen'
UNIT_SECONDS = {0: 60, 1: 3600, 2: 86400, 10: 10800, 11: 21600, 12: 43200, 13: 1}
INT_KEYS = ('edition', 'centre', 'subCentre', 'table2Version', 'indicatorOfParameter',
            'indicatorOfTypeOfLevel', 'generatingProcessIdentifier', 'discipline',
            'tablesVersion', 'localTablesVersion', 'parameterCategory', 'parameterNumber',
            'typeOfGeneratingProcess', 'significanceOfReferenceTime', 'productDefinitionTemplateNumber',
            'typeOfFirstFixedSurface', 'scaleFactorOfFirstFixedSurface', 'scaledValueOfFirstFixedSurface',
            'typeOfSecondFixedSurface', 'scaleFactorOfSecondFixedSurface', 'scaledValueOfSecondFixedSurface',
            'dataDate', 'dataTime', 'second', 'validityDate', 'validityTime',
            'indicatorOfUnitOfTimeRange', 'stepUnits', 'forecastTime', 'P1', 'P2', 'timeRangeIndicator',
            'typeOfStatisticalProcessing', 'typeOfTimeIncrement', 'numberOfTimeRanges', 'numberOfMissingInStatisticalProcess',
            'indicatorOfUnitForTimeIncrement', 'timeIncrement', 'numberIncludedInAverage',
            'indicatorOfUnitForTimeRange', 'lengthOfTimeRange', 'yearOfEndOfOverallTimeInterval',
            'monthOfEndOfOverallTimeInterval', 'dayOfEndOfOverallTimeInterval',
            'hourOfEndOfOverallTimeInterval', 'minuteOfEndOfOverallTimeInterval',
            'secondOfEndOfOverallTimeInterval', 'numberOfPoints', 'numberOfValues',
            'numberOfMissing', 'bitmapPresent', 'bitsPerValue', 'binaryScaleFactor', 'decimalScaleFactor')
STRING_KEYS = ('shortName', 'name', 'units', 'typeOfLevel', 'dataType', 'stepType',
               'gridType', 'md5GridSection', 'packingType')
DOUBLE_KEYS = ('topLevel', 'bottomLevel', 'startStep', 'endStep', 'referenceValue', 'missingValue')


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def _stamp(value):
    result = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None or result.utcoffset() != timedelta(0):
        raise ValueError('Timestamp must explicitly represent UTC')
    return result


def _day(day, allowed_days=DAYS):
    if day not in allowed_days:
        raise ValueError('Target day is outside the declared sample')
    result = datetime.fromisoformat(day).replace(tzinfo=UTC)
    if result.isoformat()[:10] != day:
        raise ValueError('Invalid target-day label')
    return result


def validate_message(raw):
    """Require exactly one complete GRIB field, not a whole multifield file."""
    if not isinstance(raw, bytes) or not 12 <= len(raw) <= MAX_MESSAGE_BYTES or \
            raw[:4] != b'GRIB' or raw[-4:] != b'7777':
        raise ValueError('Invalid, incomplete or oversized GRIB message')
    edition = raw[7]
    if edition == 1:
        length = int.from_bytes(raw[4:7], 'big')
        if length & 0x800000:
            raise ValueError('Unsupported special large-message GRIB1 length encoding')
    elif edition == 2:
        if len(raw) < 20:
            raise ValueError('Incomplete GRIB2 indicator section')
        length = int.from_bytes(raw[8:16], 'big')
        pos, counts = 16, defaultdict(int)
        while pos < len(raw) - 4:
            if pos + 5 > len(raw) - 4:
                raise ValueError('Truncated GRIB2 section')
            size, number = int.from_bytes(raw[pos:pos + 4], 'big'), raw[pos + 4]
            if size < 5 or pos + size > len(raw) - 4 or number not in range(1, 8):
                raise ValueError('Invalid GRIB2 section length or number')
            counts[number] += 1; pos += size
        if pos != len(raw) - 4 or any(counts[k] != 1 for k in (1, 3, 4, 5, 6, 7)) or counts[2] > 1:
            raise ValueError('Unsupported multifield or incomplete GRIB2 message')
    else:
        raise ValueError('Unsupported GRIB edition')
    if length != len(raw):
        raise ValueError('GRIB length does not match the exact retained record')
    return edition


def _get(codes, handle, key, kind):
    try:
        if not codes.codes_is_defined(handle, key) or codes.codes_is_missing(handle, key):
            return None
        return {'int': codes.codes_get_long, 'str': codes.codes_get_string,
                'float': codes.codes_get_double}[kind](handle, key)
    except codes.CodesInternalError:
        return None


def _date_time(date, time, second=0):
    if date is None or time is None:
        raise ValueError('Missing native reference/validity date')
    return datetime.strptime(f'{date:08}{time:04}', '%Y%m%d%H%M').replace(tzinfo=UTC, second=second or 0)


def _seconds(value, unit):
    if unit not in UNIT_SECONDS or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError('Unsupported or ambiguous native time unit')
    return value * UNIT_SECONDS[unit]


def native_time(headers):
    """Cross-check decoded steps against independently encoded native bounds.

    Unsupported statistical templates stay unresolved. In particular, an old
    incorrectly instantaneous precipitation field is never repaired here.
    """
    reference = _date_time(headers.get('dataDate'), headers.get('dataTime'), headers.get('second'))
    edition, step_type = headers['edition'], headers.get('stepType')
    step_start = reference + timedelta(seconds=_seconds(headers.get('startStep'), headers.get('stepUnits')))
    step_end = reference + timedelta(seconds=_seconds(headers.get('endStep'), headers.get('stepUnits')))
    if edition == 2:
        forecast = reference + timedelta(seconds=_seconds(headers.get('forecastTime'),
                                                          headers.get('indicatorOfUnitOfTimeRange')))
        if step_type == 'instant':
            if headers.get('numberOfTimeRanges') not in (None, 0):
                raise ValueError('Instantaneous field has statistical time ranges')
            start = end = forecast
            operator = 'instantaneous'
        else:
            if headers.get('numberOfTimeRanges') != 1 or headers.get('numberOfMissingInStatisticalProcess') not in (None, 0):
                raise ValueError('Unsupported nested or incomplete GRIB2 statistical processing')
            kind = headers.get('typeOfStatisticalProcessing')
            operator = {0: 'mean_rate', 1: 'amount'}.get(kind)
            if operator is None or step_type != {0: 'avg', 1: 'accum'}[kind]:
                raise ValueError('Unsupported or inconsistent native statistical operator')
            start = forecast
            end = start + timedelta(seconds=_seconds(headers.get('lengthOfTimeRange'),
                                                     headers.get('indicatorOfUnitForTimeRange')))
            keys = ('yearOfEndOfOverallTimeInterval', 'monthOfEndOfOverallTimeInterval',
                    'dayOfEndOfOverallTimeInterval', 'hourOfEndOfOverallTimeInterval',
                    'minuteOfEndOfOverallTimeInterval', 'secondOfEndOfOverallTimeInterval')
            if any(headers.get(k) is None for k in keys):
                raise ValueError('Missing independently encoded statistical end time')
            encoded_end = datetime(*(headers[k] for k in keys), tzinfo=UTC)
            if end != encoded_end:
                raise ValueError('Raw statistical interval and encoded end time disagree')
        process = headers.get('typeOfGeneratingProcess')
        role = {0: 'analysis', 2: 'forecast'}.get(process, 'unresolved')
    else:
        tri, p1, p2 = headers.get('timeRangeIndicator'), headers.get('P1'), headers.get('P2')
        unit = headers.get('indicatorOfUnitOfTimeRange')
        if tri in (0, 1, 10):
            if tri == 10:
                if p1 is None or p2 is None:
                    raise ValueError('Missing GRIB1 extended forecast lead')
                lead = p1 * 256 + p2
            else:
                lead = p1
            start = end = reference + timedelta(seconds=_seconds(lead, unit))
            operator = 'instantaneous'
            if step_type != 'instant':
                raise ValueError('GRIB1 raw time indicator and decoded operator disagree')
        elif tri in (3, 4):
            start = reference + timedelta(seconds=_seconds(p1, unit))
            end = reference + timedelta(seconds=_seconds(p2, unit))
            operator = 'mean_rate' if tri == 3 else 'amount'
            if step_type != ('avg' if tri == 3 else 'accum'):
                raise ValueError('GRIB1 raw statistical indicator and decoded operator disagree')
        else:
            raise ValueError('Unsupported GRIB1 time-range indicator; provider semantics required')
        role = {'an': 'analysis', 'fc': 'forecast'}.get(headers.get('dataType'), 'unresolved')
        # GRIB1 has no standard generating-process-type octet. A forward
        # lead is a forecast; a zero-lead product without provider/data-type
        # evidence remains ambiguous rather than being called an analysis.
        if role == 'unresolved' and end > reference:
            role = 'forecast'
    if (start, end) != (step_start, step_end) or start < reference or end < start:
        raise ValueError('Native interval differs from decoded start/end steps')
    if operator != 'instantaneous' and end == start:
        raise ValueError('Zero-duration statistical field')
    validity = _date_time(headers.get('validityDate'), headers.get('validityTime'))
    if validity != end.replace(second=0, microsecond=0):
        raise ValueError('Native statistical endpoint and validity disagree')
    if role == 'analysis' and end != reference:
        raise ValueError('Analysis role is inconsistent with a nonzero forecast lead')
    return {'reference_utc': reference.isoformat(), 'start_utc': start.isoformat(),
            'end_utc': end.isoformat(), 'valid_utc': end.isoformat(),
            'operator': operator, 'time_role': role,
            'duration_seconds': (end - start).total_seconds()}


def _distance(lat, lon, point):
    a, b = math.radians(lat), math.radians(point[0])
    delta = math.radians((lon - point[1] + 180) % 360 - 180)
    h = math.sin((a - b) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(delta / 2) ** 2
    return 2 * 6371.0088 * math.asin(min(1, math.sqrt(h)))


def _nearest(codes, handle, headers, point):
    if not (-90 <= point[0] <= 90 and -360 <= point[1] <= 360):
        raise ValueError('Invalid reference point')
    count = headers.get('numberOfPoints')
    if not isinstance(count, int) or not 1 <= count <= MAX_GRID_POINTS:
        raise ValueError('Native grid exceeds the decoder element allowance')
    candidates = codes.codes_grib_find_nearest(handle, point[0], point[1] % 360,
                                              is_lsm=False, npoints=4)
    chosen = min(candidates, key=lambda c: (_distance(c['lat'], c['lon'], point), int(c['index'])))
    index = int(chosen['index'])
    if not 0 <= index < count or not -90 <= chosen['lat'] <= 90 or not math.isfinite(chosen['lon']):
        raise ValueError('Invalid decoded nearest-cell identity')
    masked = False
    if headers.get('bitmapPresent') == 1:
        bitmap = codes.codes_get_array(handle, 'bitmap')
        if len(bitmap) != count or bitmap[index] not in (0, 1):
            raise ValueError('Bitmap is inconsistent with the native grid')
        masked = bitmap[index] == 0
    value = None if masked else float(chosen['value'])
    if value is not None and not math.isfinite(value):
        raise ValueError('Selected unmasked native value is nonfinite')
    return {'latitude': float(chosen['lat']), 'longitude': float(chosen['lon']),
            'normalized_longitude': (float(chosen['lon']) + 180) % 360 - 180,
            'index': index, 'distance_km': _distance(chosen['lat'], chosen['lon'], point),
            'masked': bool(masked), 'value': value,
            'selection_rule': 'nearest_spherical_no_land_or_mask_substitution'}


def observe_message(raw, point=SITE):
    """Observe one retained native message; leave provider mapping unreviewed."""
    edition = validate_message(raw)
    import eccodes as codes
    handle = codes.codes_new_from_message(raw)
    try:
        headers = {k: _get(codes, handle, k, 'int') for k in INT_KEYS}
        headers.update({k: _get(codes, handle, k, 'str') for k in STRING_KEYS})
        headers.update({k: _get(codes, handle, k, 'float') for k in DOUBLE_KEYS})
        if headers.get('edition') != edition:
            raise ValueError('Decoded edition differs from native indicator')
        cell = _nearest(codes, handle, headers, point)
        try:
            time = native_time(headers)
            time_status, reason = 'structurally_verified', None
        except ValueError as exc:
            time, time_status, reason = None, 'unresolved', str(exc)
        return {'kind': 'cfs_native_message_observation', 'schema_version': 1,
                'message_sha256': hashlib.sha256(raw).hexdigest(), 'message_bytes': len(raw),
                'headers': headers, 'point': cell, 'reference_point': list(point),
                'time': time, 'native_time_status': time_status, 'native_time_reason': reason,
                'mapping_status': 'unreviewed', 'qualification_role': 'diagnostic_only',
                'historical_edition_identity_proven': False, 'source_recipe_adopted': False}
    finally:
        codes.codes_release(handle)


def _identity_keys(edition):
    shared = {'edition', 'centre', 'subCentre', 'generatingProcessIdentifier',
              'gridType', 'md5GridSection', 'numberOfPoints'}
    return shared | ({'discipline', 'tablesVersion', 'localTablesVersion', 'parameterCategory',
                      'parameterNumber', 'typeOfGeneratingProcess', 'productDefinitionTemplateNumber',
                      'typeOfStatisticalProcessing', 'numberOfTimeRanges', 'typeOfTimeIncrement'}
                     if edition == 2 else {'table2Version', 'indicatorOfParameter', 'indicatorOfTypeOfLevel',
                                          'timeRangeIndicator'})


def propose_contract(observation, variable, representation):
    """Return an unapproved crosswalk template, never infer physical identity."""
    if variable not in ('precipitation', 'soil'):
        raise ValueError('Unknown CFS variable role')
    headers = observation['headers']
    keys = _identity_keys(headers['edition'])
    if headers['edition'] == 2:
        keys |= {'typeOfFirstFixedSurface', 'scaleFactorOfFirstFixedSurface', 'scaledValueOfFirstFixedSurface',
                 'typeOfSecondFixedSurface', 'scaleFactorOfSecondFixedSurface', 'scaledValueOfSecondFixedSurface'}
    else:
        keys |= {'topLevel', 'bottomLevel'}
    return {'schema_version': 1, 'mapping_status': 'unreviewed', 'variable': variable,
            'quantity': None, 'phase': None, 'representation': representation,
            'native_units': headers.get('units'), 'physical_units': None,
            'time_role': observation.get('time', {}).get('time_role') if observation.get('time') else None,
            'expected_headers': {k: headers.get(k) for k in sorted(keys)},
            'expected_cell': {k: observation['point'][k] for k in ('latitude', 'longitude', 'index')},
            'reference_point': observation['reference_point'], 'provider_evidence': [],
            'depth_top_m': None, 'depth_bottom_m': None,
            'historical_edition_identity_proven': False, 'source_recipe_adopted': False}


def _depth(headers):
    if headers['edition'] == 1:
        if headers.get('indicatorOfTypeOfLevel') != 112:
            raise ValueError('Soil is not a GRIB1 depth-below-land layer')
        return headers['topLevel'] / 100, headers['bottomLevel'] / 100
    if headers.get('typeOfFirstFixedSurface') != 106 or headers.get('typeOfSecondFixedSurface') != 106:
        raise ValueError('Soil is not a GRIB2 depth-below-land layer')
    values = []
    for suffix in ('First', 'Second'):
        scale = headers.get('scaleFactorOf' + suffix + 'FixedSurface')
        value = headers.get('scaledValueOf' + suffix + 'FixedSurface')
        if scale is None or value is None or not -9 <= scale <= 9:
            raise ValueError('Missing or unsupported encoded soil-layer scale')
        values.append(value * 10 ** -scale)
    return tuple(values)


def _normalized_units(value):
    return str(value).lower().replace(' ', '').replace('**', '').replace('^', '')


def validate_contract(observation, contract):
    headers = observation['headers']
    if contract.get('schema_version') != 1 or contract.get('mapping_status') != 'verified':
        raise ValueError('Provider physical mapping has not been verified')
    proof = contract.get('provider_evidence', [])
    if not proof or any(not isinstance(p, dict) or not str(p.get('source_url', '')).startswith('https://')
                        or not re.fullmatch(r'[0-9a-f]{64}', str(p.get('sha256', ''))) for p in proof):
        raise ValueError('Verified mapping requires retained provider-evidence identities')
    expected = contract.get('expected_headers', {})
    if not _identity_keys(headers['edition']) <= set(expected):
        raise ValueError('Native parameter/table/source/grid crosswalk is incomplete')
    if any(k not in headers or headers[k] != value for k, value in expected.items()):
        raise ValueError('Native headers differ from the approved source crosswalk')
    if headers.get('units') != contract.get('native_units'):
        raise ValueError('Native units differ from the approved crosswalk')
    if observation['reference_point'] != contract.get('reference_point'):
        raise ValueError('Reference point differs from the fixed source recipe')
    if any(observation['point'].get(k) != v for k, v in contract.get('expected_cell', {}).items()) or \
            set(contract.get('expected_cell', {})) != {'latitude', 'longitude', 'index'}:
        raise ValueError('Native cell differs from the declared geometric choice')
    if observation.get('time') is None:
        raise ValueError('Native temporal support remains unresolved: ' + str(observation.get('native_time_reason')))
    if contract.get('time_role') not in ('analysis', 'forecast') or \
            observation['time']['time_role'] != contract['time_role']:
        raise ValueError('Native analysis/forecast role differs or remains unresolved')
    if contract.get('phase') != PHASE:
        raise ValueError('Provider evidence must identify total liquid-plus-frozen water')
    variable, representation = contract.get('variable'), contract.get('representation')
    native_units = _normalized_units(headers.get('units'))
    if variable == 'soil':
        if contract.get('quantity') != SOIL_QUANTITY or representation != 'instantaneous' or \
                observation['time']['operator'] != 'instantaneous' or \
                contract.get('physical_units') != 'm3 m-3' or native_units not in \
                {'m3m-3', 'fraction', 'proportion', '~', 'numeric', '1'}:
            raise ValueError('Wrong soil quantity, operator or units')
        top, bottom = _depth(headers)
        if not math.isclose(top, 0, abs_tol=1e-12) or not math.isclose(bottom, 0.1, abs_tol=1e-12) or \
                contract.get('depth_top_m') != 0 or contract.get('depth_bottom_m') != 0.1:
            raise ValueError('Soil layer is not the verified native 0–0.1 m interval')
    elif variable == 'precipitation':
        if contract.get('quantity') != PRECIP_QUANTITY:
            raise ValueError('Wrong total surface-precipitation quantity')
        surface = headers.get('typeOfFirstFixedSurface') if headers['edition'] == 2 else headers.get('indicatorOfTypeOfLevel')
        if surface != 1:
            raise ValueError('Precipitation field is not at the surface')
        if representation not in ('interval_rate', 'interval_amount', 'cumulative_rate', 'cumulative_amount'):
            raise ValueError('Unknown precipitation processing representation')
        rate = representation.endswith('_rate')
        if observation['time']['operator'] != ('mean_rate' if rate else 'amount'):
            raise ValueError('Instantaneous or wrong-operator precipitation is not repaired by inference')
        if rate and (contract.get('physical_units') != 'mm s-1' or native_units not in {'kgm-2s-1', 'mms-1'}):
            raise ValueError('Wrong precipitation-rate units')
        if not rate and (contract.get('physical_units') != 'mm' or native_units not in {'kgm-2', 'mm'}):
            raise ValueError('Wrong precipitation-amount units')
        if representation.startswith('cumulative_') and observation['time']['start_utc'] != observation['time']['reference_utc']:
            raise ValueError('Cumulative field is not referenced to initialization')
    else:
        raise ValueError('Unknown variable in physical crosswalk')
    if contract.get('source_recipe_adopted') is not False:
        raise ValueError('This technical decoder cannot imply source adoption')
    return True


def decode_point(raw, contract, *, expected_time, target_date, allowed_days=DAYS):
    """Decode a crosswalk-verified field, preserving raw evidence and role."""
    _day(target_date, allowed_days)
    point = tuple(contract.get('reference_point', SITE))
    observation = observe_message(raw, point=point)
    validate_contract(observation, contract)
    if set(expected_time) != {'reference_utc', 'start_utc', 'end_utc'} or any(
            _stamp(expected_time[k]) != _stamp(observation['time'][k]) for k in expected_time):
        raise ValueError('Native time differs from the exact scientific request')
    cell, time = observation['point'], observation['time']
    value = cell['value']
    if cell['masked'] or value is None or value < 0 or (contract['variable'] == 'soil' and value > 1):
        raise ValueError('Selected native value is masked or outside physical bounds; no clipping')
    return {'target_date': target_date, 'variable': contract['variable'], 'quantity': contract['quantity'],
            'representation': contract['representation'], 'value': value, 'units': contract['physical_units'],
            **time, 'cell': cell, 'grid_identity': observation['headers']['md5GridSection'],
            'contract_sha256': _digest(contract), 'message_sha256': observation['message_sha256'],
            'message_bytes': observation['message_bytes'], 'headers': observation['headers'],
            'mapping_status': 'verified', 'historical_edition_identity_proven': False,
            'qualification_role': 'numerical_diagnostic_only', 'source_recipe_adopted': False}


def precipitation_intervals(rows):
    """Convert rate/amount and cumulative representations to disjoint increments.

    Cumulative groups share one crosswalk, grid and initialization. Their native
    start is initialization; cumulative means are integrated before differences.
    The first cumulative amount is measured from the known zero at initialization.
    """
    result, cumulative = [], defaultdict(list)
    for row in rows:
        if row.get('quantity') != PRECIP_QUANTITY or row.get('variable') != 'precipitation' or \
                row.get('mapping_status') != 'verified':
            raise ValueError('Unverified or wrong precipitation identity')
        value = row.get('value')
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or value < 0:
            raise ValueError('Precipitation value is nonfinite or negative; no clipping')
        start, end, reference = (_stamp(row[k]) for k in ('start_utc', 'end_utc', 'reference_utc'))
        if start < reference or end <= start:
            raise ValueError('Invalid native precipitation support')
        representation = row.get('representation')
        expected_units = 'mm s-1' if representation in ('interval_rate', 'cumulative_rate') else 'mm'
        if row.get('units') != expected_units:
            raise ValueError('Incorrect physical precipitation units')
        expected_operator = 'mean_rate' if representation in ('interval_rate', 'cumulative_rate') else 'amount'
        if row.get('operator') != expected_operator:
            raise ValueError('Native precipitation operator does not match its representation')
        if representation in ('interval_rate', 'interval_amount'):
            amount = value * (end - start).total_seconds() if representation == 'interval_rate' else value
            result.append({'start_utc': start.isoformat(), 'end_utc': end.isoformat(),
                           'amount_mm': amount, 'source_rows': [row]})
        elif representation in ('cumulative_rate', 'cumulative_amount'):
            if start != reference:
                raise ValueError('Cumulative support does not begin at initialization')
            cumulative[(row.get('contract_sha256'), row.get('grid_identity'), reference, representation)].append(row)
        else:
            raise ValueError('Unsupported precipitation representation')
    for (_, _, reference, representation), group in cumulative.items():
        previous_end, previous_amount, previous_row = reference, 0.0, None
        seen = set()
        for row in sorted(group, key=lambda r: _stamp(r['end_utc'])):
            end = _stamp(row['end_utc'])
            if end in seen:
                raise ValueError('Duplicate cumulative endpoint')
            seen.add(end)
            amount = row['value'] * (end - reference).total_seconds() \
                if representation == 'cumulative_rate' else row['value']
            increment = amount - previous_amount
            if not math.isfinite(increment) or increment < 0:
                raise ValueError('Cumulative precipitation decreases or resets within one initialization')
            result.append({'start_utc': previous_end.isoformat(), 'end_utc': end.isoformat(),
                           'amount_mm': increment, 'source_rows': [row] if previous_row is None else [previous_row, row]})
            previous_end, previous_amount, previous_row = end, amount, row
    return sorted(result, key=lambda r: (_stamp(r['start_utc']), _stamp(r['end_utc'])))


def integrate_precipitation(rows, day, *, allowed_days=DAYS):
    start = _day(day, allowed_days); end = start + timedelta(days=1)
    if not rows or any(r.get('target_date') != day for r in rows):
        raise ValueError('Missing or mixed-target precipitation rows')
    intervals = precipitation_intervals(rows)
    cursor, amounts = start, []
    for interval in intervals:
        a, b = _stamp(interval['start_utc']), _stamp(interval['end_utc'])
        if a != cursor or not a < b <= end:
            raise ValueError('UTC-day support has a gap, overlap, duplicate or outside interval')
        if not math.isfinite(interval['amount_mm']):
            raise ValueError('Nonfinite integrated precipitation')
        amounts.append(interval['amount_mm']); cursor = b
    if cursor != end:
        raise ValueError('UTC precipitation coverage is incomplete')
    return {'precip_mm': math.fsum(amounts), 'native_record_count': len(rows),
            'disjoint_interval_count': len(intervals), 'positive_native_precipitation_seen': any(v > 0 for v in amounts),
            'interval_start_utc': start.isoformat(), 'interval_end_utc': end.isoformat()}


def aggregate_day(day, ppt_rows, soil_rows, *, allowed_days=DAYS):
    start = _day(day, allowed_days)
    precipitation = integrate_precipitation(ppt_rows, day, allowed_days=allowed_days)
    endpoints = {start + timedelta(hours=h) for h in (6, 12, 18, 24)}
    if len(soil_rows) != 4:
        raise ValueError('Exactly four right-endpoint soil states are required')
    instants, values = set(), []
    for row in soil_rows:
        if row.get('target_date') != day or row.get('variable') != 'soil' or row.get('quantity') != SOIL_QUANTITY or \
                row.get('mapping_status') != 'verified' or row.get('representation') != 'instantaneous' or \
                row.get('units') != 'm3 m-3' or row.get('operator') != 'instantaneous':
            raise ValueError('Wrong or unverified soil quantity, operator or units')
        if _stamp(row['start_utc']) != _stamp(row['end_utc']) or _stamp(row['valid_utc']) != _stamp(row['end_utc']):
            raise ValueError('Soil state is not instantaneous at its validity')
        instant = _stamp(row['valid_utc'])
        if instant in instants:
            raise ValueError('Duplicate soil endpoint')
        instants.add(instant)
        value = row.get('value')
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError('Invalid soil fraction; no clipping')
        values.append(value)
    if instants != endpoints:
        raise ValueError('Soil endpoints are shifted or missing')
    supports = {}
    for variable, rows in (('precipitation', ppt_rows), ('soil', soil_rows)):
        identities = {(r.get('grid_identity'), r['cell']['latitude'], r['cell']['longitude'], r['cell']['index']) for r in rows}
        if len(identities) != 1:
            raise ValueError('Native spatial support changes within a daily variable')
        roles = {r.get('time_role') for r in rows}
        if len(roles) != 1 or not roles <= {'analysis', 'forecast'}:
            raise ValueError('Mixed or unresolved daily analysis/forecast roles')
        supports[variable] = {'grid_identity': rows[0]['grid_identity'],
                              'latitude': rows[0]['cell']['latitude'], 'longitude': rows[0]['cell']['longitude'],
                              'index': rows[0]['cell']['index'], 'time_role': next(iter(roles))}
    return {'target_date': day, **precipitation, 'soil_m3_m3': math.fsum(values) / 4,
            'soil_daily_statistic': 'six_hour_right_endpoint_mean', 'soil_native_samples': 4,
            'soil_depth_top_m': 0, 'soil_depth_bottom_m': 0.1, 'soil_phase': PHASE,
            'native_supports': supports, 'historical_edition_identity_proven': False,
            'source_recipe_adopted': False, 'qualification_role': 'numerical_diagnostic_only'}
