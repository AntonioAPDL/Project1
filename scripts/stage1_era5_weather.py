#!/usr/bin/env python3
"""Offline, bounded ERA5 DAP2 decoding and UTC-day qualification.

This module never makes a network request. The caller retains and accounts for
all responses. Metadata dates and successful decoding do not establish original
edition identity, historical eligibility, or adoption of an input recipe.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

DAYS = ('1993-01-01', '2000-02-29', '2020-09-26', '2020-09-30')
UTC = timezone.utc
REFERENCE_POINT = (37.0443931, -122.072464)
BASE = 'https://tds.gdex.ucar.edu/thredds/dodsC/files/d633000/'
TEMPORAL_DEFINITION = 'era5_hres_preceding_hour_steps_1_to_12_06_18_utc'
TIME_SOURCE = 'https://confluence.ecmwf.int/pages/viewpage.action?pageId=133264711'
KINDS = {'swvl1': ('SWVL1', 'an.sfc', 128, 39),
         'swvl2': ('SWVL2', 'an.sfc', 128, 40),
         'mtpr': ('MTPR', 'fc.sfc.meanflux', 235, 55)}
PRIMITIVES = {'Byte', 'Int16', 'UInt16', 'Int32', 'UInt32', 'Float32', 'Float64'}
TOKEN = re.compile(r'\s*("(?:[^"\\]|\\.)*"|[A-Za-z_][A-Za-z_0-9.]*|'
                   r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?|[{}\[\]=:;,])')
FILENAME = re.compile(r'e5\.oper\.(an\.sfc|fc\.sfc\.meanflux)\.'
                      r'(128|235)_(039|040|055)_(swvl1|swvl2|mtpr)\.ll025sc\.'
                      r'(\d{10})_(\d{10})\.nc\Z')


class _Tokens:
    def __init__(self, text):
        self.text, self.pos, self.look = text, 0, None

    def next(self):
        if self.look is not None:
            token, self.look = self.look, None
            return token
        match = TOKEN.match(self.text, self.pos)
        if not match:
            if not self.text[self.pos:].strip():
                return None
            raise ValueError('Unsupported or malformed DAP metadata')
        self.pos = match.end()
        return match[1]

    def peek(self):
        if self.look is None:
            self.look = self.next()
        return self.look

    def take(self, expected):
        if self.next() != expected:
            raise ValueError('Malformed DAP metadata; expected ' + expected)


def _text(body):
    if isinstance(body, bytes):
        if len(body) > 256 * 1024:
            raise ValueError('Metadata exceeds decoder cap')
        return body.decode('ascii')
    if not isinstance(body, str) or len(body) > 256 * 1024:
        raise ValueError('Invalid metadata body')
    return body


def _simple(tokens):
    kind, name = tokens.next(), tokens.next()
    if kind not in PRIMITIVES or not name or not re.fullmatch(r'[A-Za-z_][\w.]*', name):
        raise ValueError('Unsupported DAP variable type or name')
    dimensions = []
    while tokens.peek() == '[':
        tokens.take('[')
        first = tokens.next()
        if tokens.peek() == '=':
            tokens.take('=')
            label, size = first, tokens.next()
        else:
            label, size = str(len(dimensions)), first
        if not size or not re.fullmatch(r'\d+', size) or int(size) < 1:
            raise ValueError('Invalid DAP dimension')
        dimensions.append({'name': label, 'size': int(size)})
        tokens.take(']')
    tokens.take(';')
    return {'type': kind, 'name': name, 'dimensions': dimensions}


def parse_dds(body):
    """Parse the numeric-array/Grid subset of DDS; reject unsupported types."""
    text = _text(body)
    # The dataset identifier is an arbitrary path. Parse only its declarations.
    ending = text.rfind('}')
    if ending < 0 or not re.fullmatch(r'\s*[^{};]+;\s*', text[ending + 1:]):
        raise ValueError('Missing DDS dataset identifier')
    tokens = _Tokens(text[:ending + 1])
    tokens.take('Dataset')
    tokens.take('{')
    result = []
    while tokens.peek() != '}':
        if tokens.peek() is None:
            raise ValueError('Unclosed DDS')
        if tokens.peek() == 'Grid':
            tokens.take('Grid'); tokens.take('{'); tokens.take('ARRAY'); tokens.take(':')
            array = _simple(tokens)
            tokens.take('MAPS'); tokens.take(':')
            maps = []
            while tokens.peek() != '}':
                maps.append(_simple(tokens))
            tokens.take('}')
            name = tokens.next(); tokens.take(';')
            if name != array['name'] or len(maps) != len(array['dimensions']):
                raise ValueError('Invalid Grid identity or maps')
            if any(m['name'] != d['name'] or m['dimensions'] != [d]
                   for m, d in zip(maps, array['dimensions'])):
                raise ValueError('Grid maps do not match array dimensions')
            result.append({'type': 'Grid', 'name': name, 'array': array, 'maps': maps})
        else:
            result.append(_simple(tokens))
    tokens.take('}')
    if tokens.next() is not None or len({n['name'] for n in result}) != len(result):
        raise ValueError('Duplicate or trailing DDS declarations')
    if not result:
        raise ValueError('Empty DDS')
    return result


def parse_das(body):
    """Read DAS attributes without silently dropping scale/fill information."""
    tokens = _Tokens(_text(body))
    tokens.take('Attributes'); tokens.take('{')

    def block():
        result = {}
        while tokens.peek() != '}':
            kind = tokens.next()
            if kind is None:
                raise ValueError('Unclosed DAS')
            if tokens.peek() == '{':
                tokens.take('{'); value = block(); tokens.take('}')
                name = kind
            else:
                if kind not in PRIMITIVES | {'String', 'Url'}:
                    raise ValueError('Unsupported DAS attribute type')
                name = tokens.next()
                values = []
                while True:
                    raw = tokens.next()
                    if raw is None:
                        raise ValueError('Unclosed DAS attribute')
                    try:
                        value = json.loads(raw) if kind in {'String', 'Url'} else float(raw)
                    except (ValueError, TypeError) as exc:
                        raise ValueError('Invalid DAS attribute value') from exc
                    if kind not in {'String', 'Url'} and not math.isfinite(value):
                        raise ValueError('Nonfinite DAS attribute')
                    values.append(value)
                    sep = tokens.next()
                    if sep == ';':
                        break
                    if sep != ',':
                        raise ValueError('Malformed DAS attribute list')
                value = values[0] if len(values) == 1 else values
            if name in result:
                raise ValueError('Duplicate DAS attribute/container')
            result[name] = value
        return result

    result = block(); tokens.take('}')
    if tokens.next() is not None:
        raise ValueError('Trailing DAS content')
    return result


def decode_dods(body, expected_shapes=None, *, max_values=100_000, max_bytes=1_000_000):
    """Decode capped DAP2 numeric arrays and Grid maps from retained bytes.

    DAP2 non-byte arrays carry both the DAP and XDR element counts. Both must
    agree with the constrained DDS. No unconstrained global field is accepted.
    """
    if not isinstance(body, bytes) or len(body) > max_bytes:
        raise ValueError('DODS response exceeds cap or is not bytes')
    marker = b'\nData:\n'
    if marker not in body:
        marker = b'\r\nData:\r\n'
    if marker not in body:
        raise ValueError('Missing DODS data delimiter')
    header, binary = body.split(marker, 1)
    nodes = parse_dds(header)
    offset, total = 0, 0

    def unpack(fmt):
        nonlocal offset
        size = struct.calcsize('>' + fmt)
        if offset + size > len(binary):
            raise ValueError('Truncated DODS payload')
        result = struct.unpack_from('>' + fmt, binary, offset)
        offset += size
        return result

    def array(node):
        nonlocal offset, total
        shape = [d['size'] for d in node['dimensions']]
        count = math.prod(shape) if shape else 1
        total += count
        if total > max_values:
            raise ValueError('DODS element allowance exceeded')
        if shape:
            if unpack('I')[0] != count:
                raise ValueError('DAP count does not match DDS shape')
            if node['type'] != 'Byte' and unpack('I')[0] != count:
                raise ValueError('XDR count does not match DDS shape')
        if node['type'] == 'Byte':
            if not shape:
                values = [unpack('I')[0]]
            else:
                if offset + count > len(binary):
                    raise ValueError('Truncated DAP Byte array')
                values = list(binary[offset:offset + count]); offset += count
                padding = (-count) % 4
                if binary[offset:offset + padding] != b'\0' * padding:
                    raise ValueError('Invalid Byte array padding')
                offset += padding
        else:
            fmt = {'Float32': 'f', 'Float64': 'd', 'Int16': 'i', 'UInt16': 'I',
                   'Int32': 'i', 'UInt32': 'I'}[node['type']]
            values = list(unpack(str(count) + fmt))
            if node['type'] == 'Int16' and any(not -32768 <= v <= 32767 for v in values):
                raise ValueError('Out-of-range DAP Int16')
            if node['type'] == 'UInt16' and any(not 0 <= v <= 65535 for v in values):
                raise ValueError('Out-of-range DAP UInt16')
        return {'values': values, 'shape': shape, 'type': node['type']}

    result = {}
    for node in nodes:
        if node['type'] == 'Grid':
            value = array(node['array'])
            value['maps'] = {m['name']: array(m) for m in node['maps']}
        else:
            value = array(node)
        result[node['name']] = value
    if offset != len(binary):
        raise ValueError('Trailing or server-error DODS payload')
    if expected_shapes is not None:
        if set(result) != set(expected_shapes):
            raise ValueError('Unexpected DODS variables')
        if any(result[name]['shape'] != list(shape) for name, shape in expected_shapes.items()):
            raise ValueError('Server did not honor requested DODS shape')
    return result


def _day(day):
    if day not in DAYS:
        raise ValueError('Day is outside the fixed four-day ERA5 sample')
    return datetime.fromisoformat(day).replace(tzinfo=UTC)


def canonical_intervals(day):
    """Return the 24 preceding-hour ERA5 forecast intervals for a UTC day."""
    start = _day(day)
    result = []
    for hour in range(1, 25):
        end = start + timedelta(hours=hour)
        if hour <= 6:
            initial = start - timedelta(hours=6)
        elif hour <= 18:
            initial = start + timedelta(hours=6)
        else:
            initial = start + timedelta(hours=18)
        result.append({'initial': initial, 'lead': int((end - initial).total_seconds() / 3600),
                       'start': end - timedelta(hours=1), 'end': end})
    return result


def source_base(record):
    filename = record.get('filename', '')
    match = FILENAME.fullmatch(filename)
    if not match:
        raise ValueError('Unexpected ERA5 source filename')
    variable = match[4]
    _, family, table, parameter = KINDS[variable]
    if (match[1], int(match[2]), int(match[3])) != (family, table, parameter):
        raise ValueError('ERA5 filename variable/parameter mismatch')
    if record.get('variable', variable) != variable:
        raise ValueError('ERA5 inventory variable mismatch')
    return BASE + 'e5.oper.' + family + '/' + match[5][:6] + '/' + filename


def _partition(record, instant):
    source_base(record)
    match = FILENAME.fullmatch(record['filename'])
    start, end = [datetime.strptime(match[i], '%Y%m%d%H').replace(tzinfo=UTC) for i in (5, 6)]
    return start <= instant < end if record['variable'] == 'mtpr' else start <= instant <= end


def _needed(day, variable):
    if variable == 'mtpr':
        return sorted({row['initial'] for row in canonical_intervals(day)})
    start = _day(day)
    return [start + timedelta(hours=h) for h in (6, 12, 18, 24)]


def phase_metadata_tasks(records, days=DAYS):
    """Return (file descriptors, DDS/DAS tasks) from an existing inventory."""
    if isinstance(records, dict):
        records = records['records']
    files = {}
    for day in days:
        _day(day)
        for variable in KINDS:
            for instant in _needed(day, variable):
                candidates = [r for r in records if r.get('variable') == variable
                              and _partition(r, instant)]
                if len(candidates) != 1:
                    raise ValueError('Missing or ambiguous ERA5 inventory partition')
                record = candidates[0]
                base = source_base(record)
                files[record['filename']] = {'id': record['filename'], 'variable': variable,
                                            'base_url': base, 'inventory_record': record}
    tasks = []
    for name, item in sorted(files.items()):
        for extension in ('dds', 'das'):
            tasks.append({'id': name + '.' + extension, 'file_id': name,
                          'url': item['base_url'] + '.' + extension, 'expected_status': 200,
                          'max_body_bytes': 128 * 1024, 'category': 'metadata', 'format': extension})
    return files, tasks


def _nodes(dds):
    return {n['name']: n for n in (parse_dds(dds) if isinstance(dds, (bytes, str)) else dds)}


def coordinate_tasks(files, dds_by_file):
    tasks = []
    for name, item in sorted(files.items()):
        nodes = _nodes(dds_by_file[name])
        variable = KINDS[item['variable']][0]
        if variable not in nodes or nodes[variable]['type'] != 'Grid':
            raise ValueError('Required ERA5 field is not a DDS Grid')
        expected = ['forecast_initial_time', 'forecast_hour', 'latitude', 'longitude'] \
            if item['variable'] == 'mtpr' else ['time', 'latitude', 'longitude']
        array = nodes[variable]['array']
        if [d['name'] for d in array['dimensions']] != expected:
            raise ValueError('Unexpected ERA5 field dimension order')
        shapes = {}
        for coord in expected:
            if coord not in nodes or nodes[coord]['type'] == 'Grid' or len(nodes[coord]['dimensions']) != 1:
                raise ValueError('Missing standalone ERA5 coordinate')
            shapes[coord] = [nodes[coord]['dimensions'][0]['size']]
        tasks.append({'id': name + '.coordinates', 'file_id': name,
                      'url': item['base_url'] + '.dods?' + ','.join(expected),
                      'expected_status': 200, 'max_body_bytes': 128 * 1024,
                      'category': 'era', 'format': 'dods', 'expected_shapes': shapes})
    return tasks


def time_values(values, attrs):
    if attrs.get('calendar', 'gregorian') not in ('gregorian', 'standard', 'proleptic_gregorian'):
        raise ValueError('Unsupported ERA5 calendar')
    match = re.fullmatch(r'(hours|seconds|days|minutes) since (\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})(?: ?UTC|Z)?',
                         str(attrs.get('units', '')))
    if not match:
        raise ValueError('Unresolved ERA5 time units')
    origin = datetime.fromisoformat(match[2]).replace(tzinfo=UTC)
    factor = {'hours': 3600, 'seconds': 1, 'days': 86400, 'minutes': 60}[match[1]]
    if any(not math.isfinite(v) for v in values):
        raise ValueError('Nonfinite ERA5 time coordinate')
    result = [origin + timedelta(seconds=v * factor) for v in values]
    if len(set(result)) != len(result) or result != sorted(result):
        raise ValueError('Duplicate or unsorted ERA5 time coordinates')
    return result


def nearest_cell(latitudes, longitudes, point=REFERENCE_POINT):
    for values, lower, upper in ((latitudes, -90, 90), (longitudes, -180, 360)):
        if not values or any(not math.isfinite(v) or not lower <= v <= upper for v in values):
            raise ValueError('Invalid coordinate values')
        if len(set(values)) != len(values) or (len(values) > 1 and not
                (all(a < b for a, b in zip(values, values[1:])) or
                 all(a > b for a, b in zip(values, values[1:])))):
            raise ValueError('Coordinates are not unique and monotone')
    if len({round(v % 360, 10) for v in longitudes}) != len(longitudes):
        raise ValueError('Duplicate wrapped longitudes')
    j = min(range(len(longitudes)), key=lambda k: (abs((longitudes[k] - point[1] + 180) % 360 - 180), k))
    def distance(i):
        a, b = math.radians(latitudes[i]), math.radians(point[0])
        delta = math.radians((longitudes[j] - point[1] + 180) % 360 - 180)
        return math.sin((a - b) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(delta / 2) ** 2
    i = min(range(len(latitudes)), key=lambda k: (distance(k), k))
    return {'latitude_index': i, 'longitude_index': j, 'latitude': latitudes[i],
            'longitude': longitudes[j], 'distance_km': 6371.0088 * 2 * math.asin(min(1, math.sqrt(distance(i))))}


def validate_attributes(variable, attrs):
    field, _, table, parameter = KINDS[variable]
    data = attrs.get(field)
    if not isinstance(data, dict) or data.get('short_name') != variable or \
            (data.get('ecmwf_local_table'), data.get('ecmwf_parameter')) != (table, parameter):
        raise ValueError('Wrong ERA5 native parameter identity')
    expected = 'kgm-2s-1' if variable == 'mtpr' else 'm3m-3'
    units = str(data.get('units', '')).replace(' ', '').replace('**', '').replace('^', '')
    if units != expected:
        raise ValueError('Wrong ERA5 native units')
    for key in ('scale_factor', 'add_offset'):
        if key in data and (not isinstance(data[key], (int, float)) or not math.isfinite(data[key])):
            raise ValueError('Invalid native packing attribute')
    if attrs.get('latitude', {}).get('units') != 'degrees_north' or \
            attrs.get('longitude', {}).get('units') != 'degrees_east':
        raise ValueError('Unresolved spatial-coordinate units')
    return data


def field_tasks(files, dds_by_file, das_by_file, coords_by_file, days=DAYS, *,
                temporal_definition=None):
    """Plan exact one-cell hyperslabs after actual coordinate values are known.

    The explicit temporal-definition token acknowledges the applicable ECMWF
    HRES preceding-hour definition. DDS validity coordinates alone cannot prove
    rate intervals. The task retains the source of this interpretation.
    """
    if temporal_definition != TEMPORAL_DEFINITION:
        raise ValueError('Unresolved ERA5 MTPR temporal definition')
    tasks = []
    for name, item in sorted(files.items()):
        variable, field = item['variable'], KINDS[item['variable']][0]
        attrs = das_by_file[name]
        if isinstance(attrs, (bytes, str)):
            attrs = parse_das(attrs)
        validate_attributes(variable, attrs)
        nodes = _nodes(dds_by_file[name]); coords = coords_by_file[name]
        axes = [d['name'] for d in nodes[field]['array']['dimensions']]
        if set(coords) != set(axes):
            raise ValueError('Coordinate response does not match field axes')
        for axis, dim in zip(axes, nodes[field]['array']['dimensions']):
            if coords[axis]['shape'] != [dim['size']] or len(coords[axis]['values']) != dim['size']:
                raise ValueError('Unconstrained coordinate size mismatch')
        cell = nearest_cell(coords['latitude']['values'], coords['longitude']['values'])
        temporal_axis = 'forecast_initial_time' if variable == 'mtpr' else 'time'
        times = time_values(coords[temporal_axis]['values'], attrs[temporal_axis])
        time_indices = {t: i for i, t in enumerate(times)}
        if variable == 'mtpr':
            hour_attrs = attrs.get('forecast_hour', {})
            if hour_attrs.get('units') not in ('hour', 'hours') or \
                    hour_attrs.get('units_qualifier') != 'hours since forecast_initial_time':
                raise ValueError('Unresolved forecast-lead units')
            leads = coords['forecast_hour']['values']
            if leads != list(range(1, 13)):
                raise ValueError('ERA5 HRES leads must be the verified hourly steps 1 through 12')
        for day in days:
            if variable == 'mtpr':
                groups = {}
                for row in canonical_intervals(day):
                    if _partition(item['inventory_record'], row['initial']):
                        if row['initial'] not in time_indices:
                            raise ValueError('Required ERA5 initialization absent from native coordinates')
                        groups.setdefault(row['initial'], []).append(row)
                for initial, rows in sorted(groups.items()):
                    a, b = rows[0]['lead'] - 1, rows[-1]['lead'] - 1
                    slices = [[time_indices[initial], 1, time_indices[initial]], [a, 1, b]]
                    expected_rows = [{'initial_utc': r['initial'].isoformat(), 'lead_hours': r['lead'],
                                      'interval_start_utc': r['start'].isoformat(),
                                      'interval_end_utc': r['end'].isoformat()} for r in rows]
                    maps = {'forecast_initial_time': [coords['forecast_initial_time']['values'][time_indices[initial]]],
                            'forecast_hour': leads[a:b + 1]}
                    suffix = initial.strftime('%Y%m%d%H')
                    shape = [1, len(rows), 1, 1]
                    tasks.append(_field_task(item, field, day, slices, shape, maps, cell,
                                             expected_rows, suffix))
            else:
                selected = [t for t in _needed(day, variable) if _partition(item['inventory_record'], t)]
                if not selected:
                    continue
                if any(t not in time_indices for t in selected):
                    raise ValueError('Required ERA5 soil instant absent from native coordinates')
                indices = [time_indices[t] for t in selected]
                step = indices[1] - indices[0] if len(indices) > 1 else 1
                if indices != list(range(indices[0], indices[-1] + 1, step)):
                    raise ValueError('Soil instants do not form an exact hyperslab')
                maps = {'time': [coords['time']['values'][i] for i in indices]}
                expected_rows = [{'valid_time_utc': t.isoformat()} for t in selected]
                tasks.append(_field_task(item, field, day, [[indices[0], step, indices[-1]]],
                                         [len(selected), 1, 1], maps, cell, expected_rows,
                                         selected[0].strftime('%Y%m%d%H')))
    return tasks


def _field_task(item, field, day, slices, shape, maps, cell, rows, suffix):
    slices = slices + [[cell['latitude_index'], 1, cell['latitude_index']],
                       [cell['longitude_index'], 1, cell['longitude_index']]]
    constraint = field + ''.join(f'[{a}:{step}:{b}]' for a, step, b in slices)
    return {'id': item['id'] + '.' + day + '.' + suffix + '.point', 'file_id': item['id'],
            'variable': item['variable'], 'target_date': day, 'url': item['base_url'] + '.dods?' + quote(constraint, safe=',.:'),
            'expected_status': 200, 'max_body_bytes': 64 * 1024, 'category': 'era', 'format': 'dods',
            'expected_shapes': {field: shape}, 'expected_maps': {**maps, 'latitude': [cell['latitude']],
                                                                 'longitude': [cell['longitude']]},
            'cell': cell, 'expected_rows': rows, 'temporal_definition': TEMPORAL_DEFINITION,
            'temporal_definition_source': TIME_SOURCE, 'historical_edition_identity_proven': False,
            'source_recipe_adopted': False}


def physical_values(decoded, attrs):
    """Mask raw sentinels before applying scale/offset exactly once."""
    sentinels = []
    for key in ('_FillValue', 'missing_value'):
        raw = attrs.get(key, [])
        sentinels.extend(raw if isinstance(raw, list) else [raw])
    if decoded['type'] == 'Float32':
        sentinels = [struct.unpack('>f', struct.pack('>f', v))[0] for v in sentinels]
    scale, offset = attrs.get('scale_factor', 1), attrs.get('add_offset', 0)
    if any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v)
           for v in (scale, offset)):
        raise ValueError('Invalid physical scale/offset')
    result = []
    for raw in decoded['values']:
        if raw in sentinels:
            result.append(None)
        elif not math.isfinite(raw) or not math.isfinite(raw * scale + offset):
            raise ValueError('Nonfinite unmasked ERA5 value')
        else:
            result.append(raw * scale + offset)
    return result


def extract_rows(task, body, das):
    attrs = parse_das(das) if isinstance(das, (bytes, str)) else das
    field = KINDS[task['variable']][0]
    data_attrs = validate_attributes(task['variable'], attrs)
    decoded = decode_dods(body, task['expected_shapes'])[field]
    if set(decoded.get('maps', {})) != set(task['expected_maps']):
        raise ValueError('Missing or extra ERA5 grid maps')
    for axis, expected in task['expected_maps'].items():
        if decoded['maps'][axis]['values'] != expected:
            raise ValueError('Returned point/time coordinates differ from requested coordinates')
    values = physical_values(decoded, data_attrs)
    if len(values) != len(task['expected_rows']):
        raise ValueError('ERA5 point count mismatch')
    result = []
    for expected, value in zip(task['expected_rows'], values):
        result.append({'target_date': task['target_date'], 'variable': task['variable'], 'value': value,
                       'masked': value is None, 'file_id': task['file_id'], 'task_id': task['id'],
                       'latitude': task['cell']['latitude'], 'longitude': task['cell']['longitude'],
                       'units': data_attrs['units'], 'temporal_definition': task['temporal_definition'],
                       **expected})
    return result


def _stamp(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None or result.utcoffset() != timedelta(0):
        raise ValueError('A timezone-aware UTC timestamp is required')
    return result


def _physical(row, *, soil=False):
    value = row.get('value')
    if row.get('masked') or not isinstance(value, (int, float)) or isinstance(value, bool) or \
            not math.isfinite(value) or value < 0 or (soil and value > 1):
        raise ValueError('Masked, nonfinite, or physically invalid selected ERA5 value; no clipping permitted')
    return value


def aggregate_day(day, rate_rows, soil_rows):
    """Qualify exact UTC support and calculate a diagnostic daily row.

    The depth-weighted value is labelled approximate. No output from this
    arithmetic routine can certify historical-edition identity or adoption.
    """
    start = _day(day); finish = start + timedelta(days=1)
    expected = canonical_intervals(day)
    if len(rate_rows) != 24 or any(r.get('target_date') != day or r.get('variable') != 'mtpr'
                                 for r in rate_rows):
        raise ValueError('Expected exactly 24 matched MTPR hourly rows')
    ordered = sorted(rate_rows, key=lambda r: r['interval_start_utc'])
    amounts = []
    for row, wanted in zip(ordered, expected):
        if row.get('temporal_definition') != TEMPORAL_DEFINITION or \
                _stamp(row['initial_utc']) != wanted['initial'] or row['lead_hours'] != wanted['lead'] or \
                _stamp(row['interval_start_utc']) != wanted['start'] or \
                _stamp(row['interval_end_utc']) != wanted['end']:
            raise ValueError('Missing, duplicate, overlapping, or incorrect ERA5 interval')
        if str(row.get('units', '')).replace(' ', '').replace('**', '').replace('^', '') != 'kgm-2s-1':
            raise ValueError('Incorrect MTPR row units')
        amounts.append(_physical(row) * (wanted['end'] - wanted['start']).total_seconds())
    if len(soil_rows) != 8:
        raise ValueError('Expected four native instants for each of two soil layers')
    layer_values = {v: {} for v in ('swvl1', 'swvl2')}
    for row in soil_rows:
        variable = row.get('variable')
        if row.get('target_date') != day or variable not in layer_values or \
                str(row.get('units', '')).replace(' ', '').replace('**', '').replace('^', '') != 'm3m-3':
            raise ValueError('Incorrect soil variable, target, or units')
        instant = _stamp(row['valid_time_utc'])
        if instant in layer_values[variable]:
            raise ValueError('Duplicate soil instant')
        layer_values[variable][instant] = _physical(row, soil=True)
    endpoints = {start + timedelta(hours=h) for h in (6, 12, 18, 24)}
    if any(set(values) != endpoints for values in layer_values.values()):
        raise ValueError('Missing or shifted soil endpoints')
    all_rows = ordered + list(soil_rows)
    if len({(r['latitude'], r['longitude']) for r in all_rows}) != 1:
        raise ValueError('Daily variables are not at the same declared native ERA5 cell')
    layer1, layer2 = [math.fsum(layer_values[v].values()) / 4 for v in ('swvl1', 'swvl2')]
    approx = 0.7 * layer1 + 0.3 * layer2
    if not min(layer1, layer2) - 1e-15 <= approx <= max(layer1, layer2) + 1e-15:
        raise ValueError('Depth approximation is outside native components')
    return {'target_date': day, 'interval_start_utc': start.isoformat(),
            'interval_end_utc': finish.isoformat(), 'precip_mm': math.fsum(amounts),
            'swvl1_m3_m3': layer1, 'swvl2_m3_m3': layer2,
            'soil_0_10cm_approx_m3_m3': approx, 'soil_depth_status': 'piecewise_constant_approximation_not_native',
            'soil_daily_statistic': 'six_hour_right_endpoint_mean', 'precip_intervals': 24,
            'soil_instants_per_layer': 4, 'positive_native_precipitation_seen': any(v > 0 for v in amounts),
            'latitude': all_rows[0]['latitude'], 'longitude': all_rows[0]['longitude'],
            'historical_edition_identity_proven': False, 'source_recipe_adopted': False,
            'qualification_role': 'numerical_diagnostic_only'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    args = parser.parse_args()
    files, tasks = phase_metadata_tasks(json.loads(args.inventory.read_text()))
    print(json.dumps({'kind': 'stage1_era5_offline_metadata_plan', 'days': DAYS,
                      'files': files, 'tasks': tasks, 'network_requests': 0,
                      'source_recipe_adopted': False}, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
