"""Independent synthetic DAP2 and calendar checks; never contact an archive."""
import calendar
import importlib.util
import json
import math
import struct
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/stage1_era5_weather.py'
SPEC = importlib.util.spec_from_file_location('stage1_era5_weather', SCRIPT)
era = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(era)
UTC = timezone.utc


def xdr_array(kind, values):
    """Fixture encoder independent of the production reader."""
    prefix = struct.pack('>I', len(values))
    if kind == 'Byte':
        raw = bytes(values)
        return prefix + raw + b'\0' * (-len(raw) % 4)
    return prefix * 2 + struct.pack('>' + str(len(values)) +
                                   {'Float32': 'f', 'Float64': 'd', 'Int32': 'i',
                                    'UInt32': 'I', 'Int16': 'i', 'UInt16': 'I'}[kind], *values)


def array_response(arrays):
    declarations = ''.join(f'{kind} {name}[{name} = {len(values)}];\n'
                           for name, kind, values in arrays)
    header = ('Dataset {\n' + declarations + '} synthetic/file.nc;\n').encode()
    return header + b'Data:\n' + b''.join(xdr_array(k, v) for _, k, v in arrays)


def grid_response(task, values, *, maps=None):
    name = era.KINDS[task['variable']][0]
    maps = maps if maps is not None else task['expected_maps']
    axes = ['forecast_initial_time', 'forecast_hour', 'latitude', 'longitude'] \
        if name == 'MTPR' else ['time', 'latitude', 'longitude']
    decl = ''.join(f'[{axis} = {len(maps[axis])}]' for axis in axes)
    definitions = [(axis, 'Float64' if axis in ('latitude', 'longitude') else 'Int32', maps[axis])
                   for axis in axes]
    header = f'Dataset {{ Grid {{ ARRAY: Float32 {name}{decl}; MAPS: '
    header += ''.join(f'{kind} {axis}[{axis} = {len(v)}]; ' for axis, kind, v in definitions)
    header += f'}} {name}; }} synthetic/file.nc;\n'
    return header.encode() + b'Data:\n' + xdr_array('Float32', values) + \
        b''.join(xdr_array(kind, v) for _, kind, v in definitions)


def attrs(variable):
    field, _, table, code = era.KINDS[variable]
    return {field: {'short_name': variable, 'units': 'kg m**-2 s**-1' if variable == 'mtpr' else 'm**3 m**-3',
                    'ecmwf_local_table': table, 'ecmwf_parameter': code, '_FillValue': 9.999e20},
            'time': {'units': 'hours since 1900-01-01 00:00:00', 'calendar': 'gregorian'},
            'forecast_initial_time': {'units': 'hours since 1900-01-01 00:00:00', 'calendar': 'gregorian'},
            'forecast_hour': {'units': 'hour', 'units_qualifier': 'hours since forecast_initial_time'},
            'latitude': {'units': 'degrees_north'}, 'longitude': {'units': 'degrees_east'}}


def record(variable, start, end):
    _, family, table, code = era.KINDS[variable]
    return {'filename': f'e5.oper.{family}.{table}_{code:03}_{variable}.ll025sc.{start}_{end}.nc',
            'variable': variable, 'archive_date': '2021-01-05'}


def inventory():
    result = []
    for year, month in ((1993, 1), (2000, 2), (2000, 3), (2020, 9), (2020, 10)):
        for variable in ('swvl1', 'swvl2'):
            result.append(record(variable, f'{year}{month:02}0100',
                                 f'{year}{month:02}{calendar.monthrange(year, month)[1]:02}23'))
    for start, end in (('1992121606', '1993010106'), ('1993010106', '1993011606'),
                       ('2000021606', '2000030106'), ('2020091606', '2020100106')):
        result.append(record('mtpr', start, end))
    return result


def metadata_fixture():
    files, _ = era.phase_metadata_tasks(inventory())
    dds, das, coords = {}, {}, {}
    zero = datetime(1900, 1, 1, tzinfo=UTC)
    for name, item in files.items():
        match = era.FILENAME.fullmatch(name)
        begin, end = [datetime.strptime(match[i], '%Y%m%d%H').replace(tzinfo=UTC) for i in (5, 6)]
        precipitation = item['variable'] == 'mtpr'
        temporal = 'forecast_initial_time' if precipitation else 'time'
        times = []
        while begin < end if precipitation else begin <= end:
            times.append(int((begin - zero).total_seconds() / 3600))
            begin += timedelta(hours=12 if precipitation else 1)
        arrays = [(temporal, 'Int32', times)]
        if precipitation:
            arrays.append(('forecast_hour', 'Int32', list(range(1, 13))))
        arrays += [('latitude', 'Float64', [37.5, 37.0, 36.5]),
                   ('longitude', 'Float64', [237.5, 238.0, 238.5])]
        field = era.KINDS[item['variable']][0]
        declarations = ''.join(f'[{axis} = {len(values)}]' for axis, _, values in arrays)
        header = f'Dataset {{ Grid {{ ARRAY: Float32 {field}{declarations}; MAPS: '
        header += ''.join(f'{kind} {axis}[{axis} = {len(v)}]; ' for axis, kind, v in arrays)
        header += f'}} {field}; ' + ''.join(f'{kind} {axis}[{axis} = {len(v)}]; '
                                           for axis, kind, v in arrays) + '} synthetic/file.nc;'
        dds[name] = header.encode()
        das[name] = attrs(item['variable'])
        coords[name] = era.decode_dods(array_response(arrays))
    return files, dds, das, coords


def daily_rows(day='1993-01-01'):
    start = datetime.fromisoformat(day).replace(tzinfo=UTC)
    # Independently specified three initialization blocks and their hourly leads.
    blocks = ((start - timedelta(hours=6), range(7, 13)),
              (start + timedelta(hours=6), range(1, 13)),
              (start + timedelta(hours=18), range(1, 7)))
    rain = []
    for initial, leads in blocks:
        for lead in leads:
            end = initial + timedelta(hours=lead)
            rain.append({'target_date': day, 'variable': 'mtpr', 'value': 1 / 3600,
                         'units': 'kg m**-2 s**-1', 'masked': False,
                         'initial_utc': initial.isoformat(), 'lead_hours': lead,
                         'interval_start_utc': (end - timedelta(hours=1)).isoformat(),
                         'interval_end_utc': end.isoformat(), 'temporal_definition': era.TEMPORAL_DEFINITION,
                         'latitude': 37.0, 'longitude': 238.0})
    soil = [{'target_date': day, 'variable': variable, 'value': value,
             'units': 'm**3 m**-3', 'masked': False,
             'valid_time_utc': (start + timedelta(hours=hour)).isoformat(),
             'latitude': 37.0, 'longitude': 238.0}
            for variable, value in (('swvl1', 0.2), ('swvl2', 0.4)) for hour in (6, 12, 18, 24)]
    return rain, soil


def test_dds_numeric_grid_maps_and_unconstrained_size():
    files, dds, _, _ = metadata_fixture()
    node = era.parse_dds(next(dds[n] for n in files if files[n]['variable'] == 'mtpr'))[0]
    assert node['type'] == 'Grid'
    assert [d['name'] for d in node['array']['dimensions']] == ['forecast_initial_time', 'forecast_hour', 'latitude', 'longitude']


def test_retained_ncar_metadata_structure_and_global_extrema_do_not_define_the_point():
    # Verbatim structural/attribute values from the retained January 1993 metadata.
    dds = b'''Dataset {
      Grid { ARRAY:
        Float32 MTPR[forecast_initial_time = 30][forecast_hour = 12][latitude = 721][longitude = 1440];
        MAPS:
        Int32 forecast_initial_time[forecast_initial_time = 30];
        Int32 forecast_hour[forecast_hour = 12];
        Float64 latitude[latitude = 721]; Float64 longitude[longitude = 1440];
      } MTPR;
      Int32 forecast_hour[forecast_hour = 12];
      Int32 forecast_initial_time[forecast_initial_time = 30];
      Float64 latitude[latitude = 721]; Float64 longitude[longitude = 1440];
      Int32 utc_date[forecast_initial_time = 30];
    } files/d633000/e5.oper.fc.sfc.meanflux/199301/native.nc;'''
    parsed = era.parse_dds(dds)
    assert [d['size'] for d in parsed[0]['array']['dimensions']] == [30, 12, 721, 1440]
    a = attrs('swvl1')
    a['SWVL1']['minimum_value'] = -0.01534177
    a['SWVL1']['maximum_value'] = 0.77879554
    # A negative value somewhere globally does not establish one at this point.
    assert era.validate_attributes('swvl1', a)['minimum_value'] < 0


def test_grid_map_dimension_mismatch_is_rejected():
    body = b'Dataset { Grid { ARRAY: Float32 X[time=2]; MAPS: Int32 time[time=3]; } X; } x;'
    with pytest.raises(ValueError, match='maps'):
        era.parse_dds(body)


@pytest.mark.parametrize('body', [b'<html>login</html>', b'Dataset { String x[x=1]; } a;',
                                 b'Dataset { Float32 a[a=0]; } a;', b'Dataset {} a;',
                                 b'Dataset { Float32 a[a=1]; Float32 a[a=1]; } a;'])
def test_bad_dds_fails(body):
    with pytest.raises(ValueError):
        era.parse_dds(body)


def test_das_preserves_escaped_strings_and_packing():
    parsed = era.parse_das(b'Attributes { x { String history "a \\"quoted\\" value"; Float32 scale_factor 0.1; Float32 missing_value 1, 2; } }')
    assert parsed['x']['history'] == 'a "quoted" value'
    assert parsed['x']['missing_value'] == [1.0, 2.0]


@pytest.mark.parametrize('body', [b'Attributes { x { Float32 a 1; Float32 a 2; } }',
                                 b'Attributes { x { Alias a b; } }', b'Attributes { x { Float32 a nan; } }'])
def test_ambiguous_das_fails(body):
    with pytest.raises(ValueError):
        era.parse_das(body)


@pytest.mark.parametrize('kind,values', [('Float32', [0.25, 0.5]), ('Float64', [-1.5, 2.25]),
                                       ('Int32', [-2, 5]), ('UInt32', [0, 2**32 - 1]),
                                       ('Byte', [0, 5, 255]), ('Int16', [-3, 2]), ('UInt16', [0, 65535])])
def test_dap2_numeric_types(kind, values):
    decoded = era.decode_dods(array_response([('x', kind, values)]), {'x': [len(values)]})
    assert decoded['x']['values'] == values


def test_dap_counts_truncation_trailing_bytes_and_ignored_constraints_fail():
    good = array_response([('x', 'Float32', [0.2, 0.4])])
    head, data = good.split(b'\nData:\n')
    wrong = head + b'\nData:\n' + struct.pack('>I', 3) + data[4:]
    for raw in (good[:-1], good + b'junk', wrong):
        with pytest.raises(ValueError):
            era.decode_dods(raw)
    with pytest.raises(ValueError, match='shape'):
        era.decode_dods(good, {'x': [1]})
    with pytest.raises(ValueError, match='variables'):
        era.decode_dods(good, {'y': [2]})
    with pytest.raises(ValueError, match='allowance'):
        era.decode_dods(good, max_values=1)
    with pytest.raises(ValueError, match='cap'):
        era.decode_dods(good, max_bytes=3)


def test_float32_fill_mask_precedes_scale_and_offset():
    fill = struct.unpack('>f', struct.pack('>f', 9.999e20))[0]
    values = era.physical_values({'type': 'Float32', 'values': [fill, 0, 2]},
                                {'_FillValue': 9.999e20, 'scale_factor': 0.5, 'add_offset': 0.1})
    assert values == [None, 0.1, 1.1]


def test_nonfinite_unmasked_values_fail():
    with pytest.raises(ValueError, match='Nonfinite'):
        era.physical_values({'type': 'Float64', 'values': [math.nan]}, {})


@pytest.mark.parametrize('packing', [{'scale_factor': math.nan}, {'add_offset': '0'}, {'scale_factor': True}])
def test_invalid_packing_is_not_applied(packing):
    with pytest.raises(ValueError, match='scale/offset'):
        era.physical_values({'type': 'Float32', 'values': [0.2]}, packing)


def test_metadata_plan_is_fixed_and_includes_calendar_carry_in():
    files, tasks = era.phase_metadata_tasks(inventory())
    assert len(files) == 14
    assert len(tasks) == 28
    assert any('1992121606' in name for name in files)
    assert sum('2000030100' in name for name in files) == 2
    assert sum('2020100100' in name for name in files) == 2
    assert all(t['url'].startswith(era.BASE) and t['category'] == 'metadata' for t in tasks)
    with pytest.raises(ValueError, match='fixed'):
        era.phase_metadata_tasks(inventory(), ['2021-01-01'])
    with pytest.raises(ValueError, match='ambiguous'):
        era.phase_metadata_tasks(inventory() + inventory()[:1])


def test_source_filename_identity_prevents_paths_and_variable_substitution():
    for entry in ({'filename': '../a.nc'}, record('mtpr', '1993010106', '1993011606') | {'variable': 'swvl1'}):
        with pytest.raises(ValueError):
            era.source_base(entry)
    malformed = inventory()
    malformed[0]['filename'] = '../unexpected.nc'
    with pytest.raises(ValueError, match='filename'):
        era.phase_metadata_tasks(malformed)


def test_coordinate_tasks_and_field_tasks_fit_the_fixed_sample():
    files, dds, das, coords = metadata_fixture()
    ctasks = era.coordinate_tasks(files, dds)
    assert len(ctasks) == 14
    assert all(t['max_body_bytes'] == 128 * 1024 for t in ctasks)
    tasks = era.field_tasks(files, dds, das, coords, temporal_definition=era.TEMPORAL_DEFINITION)
    assert len(tasks) == 24
    assert sum(t['variable'] == 'mtpr' for t in tasks) == 12
    assert sum(t['variable'] != 'mtpr' for t in tasks) == 12
    assert all(t['cell']['latitude'] == 37 and t['cell']['longitude'] == 238 for t in tasks)
    assert all(sum(math.prod(s) for s in t['expected_shapes'].values()) <= 12 for t in tasks)
    assert all('%5B' in t['url'] and '[' not in t['url'] for t in tasks)


def test_full_four_day_synthetic_native_replay():
    files, dds, das, coords = metadata_fixture()
    tasks = era.field_tasks(files, dds, das, coords, temporal_definition=era.TEMPORAL_DEFINITION)
    rows = []
    for task in tasks:
        count = sum(math.prod(shape) for shape in task['expected_shapes'].values())
        value = {'mtpr': 1 / 3600, 'swvl1': 0.2, 'swvl2': 0.4}[task['variable']]
        rows.extend(era.extract_rows(task, grid_response(task, [value] * count), das[task['file_id']]))
    for day in era.DAYS:
        rain = [r for r in rows if r['target_date'] == day and r['variable'] == 'mtpr']
        soil = [r for r in rows if r['target_date'] == day and r['variable'] != 'mtpr']
        summary = era.aggregate_day(day, rain, soil)
        assert summary['precip_mm'] == pytest.approx(24, rel=1e-7)
        assert summary['soil_0_10cm_approx_m3_m3'] == pytest.approx(0.26, rel=1e-7)
        assert summary['qualification_role'] == 'numerical_diagnostic_only'
        assert not summary['source_recipe_adopted']
        assert not summary['historical_edition_identity_proven']


def test_field_maps_must_match_actual_planned_point():
    files, dds, das, coords = metadata_fixture()
    task = era.field_tasks(files, dds, das, coords, temporal_definition=era.TEMPORAL_DEFINITION)[0]
    maps = dict(task['expected_maps']); maps['longitude'] = [237.5]
    raw = grid_response(task, [0.2] * len(task['expected_rows']), maps=maps)
    with pytest.raises(ValueError, match='coordinates'):
        era.extract_rows(task, raw, das[task['file_id']])


def test_ambiguous_temporal_definition_or_leads_fail_planning():
    files, dds, das, coords = metadata_fixture()
    with pytest.raises(ValueError, match='temporal'):
        era.field_tasks(files, dds, das, coords)
    name = next(n for n in files if files[n]['variable'] == 'mtpr')
    coords[name]['forecast_hour']['values'] = list(range(0, 12))
    with pytest.raises(ValueError, match='steps'):
        era.field_tasks(files, dds, das, coords, temporal_definition=era.TEMPORAL_DEFINITION)


@pytest.mark.parametrize('change', [('units', 'mm'), ('ecmwf_parameter', 228), ('short_name', 'tp')])
def test_wrong_native_parameter_or_units_fail(change):
    a = attrs('mtpr'); a['MTPR'][change[0]] = change[1]
    with pytest.raises(ValueError):
        era.validate_attributes('mtpr', a)


def test_time_coordinate_calendar_and_order():
    converted = era.time_values([0, 24, 48], {'units': 'hours since 2000-02-28 00:00:00'})
    assert converted[1].isoformat() == '2000-02-29T00:00:00+00:00'
    assert converted[2].isoformat() == '2000-03-01T00:00:00+00:00'
    for values, attribute in (([0, 0], {'units': 'hours since 2000-01-01 00:00:00'}),
                               ([1, 0], {'units': 'hours since 2000-01-01 00:00:00'}),
                               ([0], {'units': 'hours since 2000-01-01 00:00:00', 'calendar': 'noleap'}),
                               ([0], {'units': 'fortnights since 2000-01-01'})):
        with pytest.raises(ValueError):
            era.time_values(values, attribute)


def test_nearest_cell_reversed_latitude_and_longitude_convention():
    first = era.nearest_cell([37.5, 37, 36.5], [237.5, 238, 238.5])
    second = era.nearest_cell([36.5, 37, 37.5], [-122.5, -122, -121.5])
    assert first['latitude'] == second['latitude'] == 37
    assert first['longitude'] % 360 == second['longitude'] % 360 == 238
    assert first['distance_km'] == pytest.approx(second['distance_km'])
    with pytest.raises(ValueError, match='wrapped'):
        era.nearest_cell([37], [0, 360])


@pytest.mark.parametrize('day', era.DAYS)
def test_utc_daily_formula_and_approximate_soil_definition(day):
    rain, soil = daily_rows(day)
    result = era.aggregate_day(day, rain, soil)
    assert result['precip_mm'] == 24
    assert result['soil_0_10cm_approx_m3_m3'] == pytest.approx(0.26)
    assert result['soil_daily_statistic'] == 'six_hour_right_endpoint_mean'
    assert 'not_native' in result['soil_depth_status']


def test_midnight_pulse_belongs_to_previous_interval_day():
    rain, soil = daily_rows('2000-02-29')
    for row in rain:
        row['value'] = 0
    rain[-1]['value'] = 2 / 3600
    assert rain[-1]['interval_end_utc'] == '2000-03-01T00:00:00+00:00'
    assert era.aggregate_day('2000-02-29', rain, soil)['precip_mm'] == 2


@pytest.mark.parametrize('fault', ['missing', 'duplicate', 'overlap', 'duration', 'initialization', 'definition', 'rate_unit'])
def test_incomplete_or_incorrect_rate_support_fails(fault):
    rain, soil = daily_rows()
    if fault == 'missing':
        rain.pop()
    elif fault == 'duplicate':
        rain[-1] = rain[-2]
    elif fault == 'overlap':
        rain[-1]['interval_start_utc'] = rain[-2]['interval_start_utc']
    elif fault == 'duration':
        rain[-1]['interval_end_utc'] = '1993-01-02T01:00:00+00:00'
    elif fault == 'initialization':
        rain[-1]['initial_utc'] = '1993-01-01T06:00:00+00:00'
    elif fault == 'definition':
        rain[-1]['temporal_definition'] = 'cumulative_since_initialization'
    else:
        rain[-1]['units'] = 'mm day-1'
    with pytest.raises(ValueError):
        era.aggregate_day('1993-01-01', rain, soil)


@pytest.mark.parametrize('value', [-0.001, math.nan, math.inf, None, True])
def test_invalid_selected_precipitation_is_never_clipped(value):
    rain, soil = daily_rows(); rain[0]['value'] = value
    with pytest.raises(ValueError, match='no clipping'):
        era.aggregate_day('1993-01-01', rain, soil)


@pytest.mark.parametrize('fault', ['missing', 'duplicate', 'shifted', 'wrong_cell', 'masked', 'negative', 'over_one'])
def test_incomplete_or_invalid_soil_fails(fault):
    rain, soil = daily_rows()
    if fault == 'missing': soil.pop()
    elif fault == 'duplicate': soil[-1] = soil[-2]
    elif fault == 'shifted': soil[-1]['valid_time_utc'] = '1993-01-02T01:00:00+00:00'
    elif fault == 'wrong_cell': soil[-1]['latitude'] = 37.5
    elif fault == 'masked': soil[-1]['masked'] = True
    elif fault == 'negative': soil[-1]['value'] = -0.01
    else: soil[-1]['value'] = 1.01
    with pytest.raises(ValueError):
        era.aggregate_day('1993-01-01', rain, soil)


def test_dry_native_sample_is_flagged_without_fabricating_positive_evidence():
    rain, soil = daily_rows()
    for row in rain: row['value'] = 0
    result = era.aggregate_day('1993-01-01', rain, soil)
    assert result['precip_mm'] == 0
    assert result['positive_native_precipitation_seen'] is False
