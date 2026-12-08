"""Offline scope, exact-range, native-decoding and independent arithmetic tests."""
import copy
from datetime import datetime, timedelta
from email.utils import format_datetime
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import stage1_gefs_overlap as mod


def stamp(target):
    issue = mod.daily.target_identity(target)['weather_issue_date']
    return format_datetime(datetime.fromisoformat(issue + 'T05:00:00+00:00'), usegmt=True)


def headers(target, **extra):
    return {'ETag': '"fixed-original-object"', 'Last-Modified': stamp(target), **extra}


def index_body(task, soil_size=20, rain_size=30):
    issue = mod.daily.target_identity(task['target_date'])['weather_issue_date'].replace('-', '')
    return (f'1:0:d={issue}00:SOILW:0-0.1 m below ground:{task["lead_hours"]} hour fcst:\n'
            f'2:{soil_size}:d={issue}00:APCP:surface:{task["lead_hours"]-6}-{task["lead_hours"]} hour acc fcst:\n'
            f'3:{soil_size+rain_size}:d={issue}00:TMP:surface:other:\n').encode()


def native_rows():
    """Known fixture: member m has rain4m+6 and soil.115+.001m."""
    result = []
    for task in mod.object_tasks():
        target, member, lead = task['target_date'], task['member'], task['lead_hours']
        identity = mod.daily.target_identity(target)
        issue = identity['weather_issue_date']
        valid = datetime.fromisoformat(issue) + timedelta(hours=lead)
        phase = (lead - 54) // 6
        for variable in mod.VARIABLES:
            rain = variable == 'APCP'
            start = 10 if rain else 0
            result.append({**task, 'study_origin': identity['study_origin'], 'weather_issue_date': issue,
                'cycle_hour_utc': 0, 'short_name': variable,
                'value': member + phase if rain else .1 + .001*member + .01*phase,
                'units': 'kg m**-2' if rain else 'Proportion',
                'start_step_hours': lead-6 if rain else lead, 'end_step_hours': lead,
                'step_type': 'accum' if rain else 'instant',
                'grib_data_date': int(issue.replace('-', '')), 'grib_data_time': 0,
                'grib_perturbation_number': member, 'selected_cell_lat': 37., 'selected_cell_lon_0_360': 238.,
                'message_sha256': 'a'*64, 'message_bytes': 10, 'byte_start': start, 'byte_end': start+9,
                'object_size': 100, 'index_sha256': 'b'*64, 'etag': '"same-object"',
                'index_etag': '"same-index"', 'index_last_modified': stamp(target), 'last_modified': stamp(target),
                'index_line': f'1:{start}:d={issue.replace("-", "")}00:{variable}:' + ('surface:' if rain else '0-0.1 m below ground:'),
                'grib_type_of_level': 'surface' if rain else 'depthBelowLandLayer',
                'grib_first_fixed_surface_code': 1 if rain else 106,
                'grib_second_fixed_surface_code': 255 if rain else 106,
                'grib_top_depth_m': '' if rain else 0., 'grib_bottom_depth_m': '' if rain else .1,
                'decoded_surface_evidence': 'native_grib_fixed_surface_codes',
                'interval_evidence': 'decoded_grib_message', 'time_contract': mod.prior.CONTRACT,
                'native_source_evidence': 'decoded_provider_ensemble_grid_validity_bitmap',
                'native_point_mask_valid': True, 'native_provider_code': 'kwbc', 'native_subcentre': 2,
                'native_process_identifier': 107, 'native_ensemble_perturbations': 30,
                'native_ensemble_type': 1 if member == 0 else 3,
                'native_grid_points': 259920, 'native_grid_type': 'regular_ll',
                'native_product_template': 11 if rain else 1,
                'native_valid_date': int(valid.strftime('%Y%m%d')), 'native_valid_time': int(valid.strftime('%H%M')),
                'native_bitmap_present': 0})
    return result


def test_plan_is_fixed_offline_and_does_not_change_old_scope(monkeypatch, capsys):
    monkeypatch.setattr(mod.daily.metadata, 'open_metadata', lambda *a, **k: pytest.fail('Network attempted'))
    old_targets = mod.daily.TARGETS
    plan = mod.plan()
    assert [r['weather_issue_date'] for r in plan['targets']] == ['2020-09-24', '2020-09-28']
    assert plan['normal_http_gets'] == 744 and plan['selected_field_records'] == 496
    assert len(mod.object_tasks()) == len(mod.index_requests()) == 248
    assert len({r['id'] for r in mod.index_requests()}) == 248
    assert mod.daily.TARGETS == old_targets == ('2021-01-01', '2021-01-02')
    assert not plan['source_recipe_adopted'] and not plan['first_publication_proven']
    assert mod.main([]) == 0 and json.loads(capsys.readouterr().out) == plan
    with pytest.raises(SystemExit):
        mod.main(['--execute'])


def test_fixed_index_requests_and_exact_field_ranges():
    task = mod.index_requests()[0]
    assert task['expected_status'] == 200 and task['category'] == 'gefs'
    assert task['url'].endswith('gec00.t00z.pgrb2a.0p50.f054.idx')
    requests = mod.range_requests(task, index_body(task), headers(task['target_date']))
    assert [(r['short_name'], r['byte_start'], r['byte_end']) for r in requests] == [('SOILW', 0, 19), ('APCP', 20, 49)]
    assert [r['headers']['Range'] for r in requests] == ['bytes=0-19', 'bytes=20-49']
    assert all(r['expected_status'] == 206 and r['category'] == 'gefs' for r in requests)
    assert mod.plan()['targets'][1]['interval_end_utc'] == '2020-10-01T00:00:00Z'


@pytest.mark.parametrize('change', ['target', 'member', 'lead', 'url', 'index_issue', 'index_offsets', 'index_missing', 'late_index', 'etag', 'large_index'])
def test_planning_rejects_scope_and_index_mismatches(change):
    task = mod.object_tasks()[0]
    raw, source_headers = index_body(task), headers(task['target_date'])
    if change == 'target': task['target_date'] = '2020-09-27'
    elif change == 'member': task['member'] = True
    elif change == 'lead': task['lead_hours'] = 78
    elif change == 'url': task['object_url'] += '?other=1'
    elif change == 'index_issue': raw = raw.replace(b'2020092400', b'2020092500')
    elif change == 'index_offsets': raw = raw.replace(b'2:20:', b'2:0:')
    elif change == 'index_missing': raw = raw.replace(b'SOILW', b'SMLIQ')
    elif change == 'late_index': source_headers['Last-Modified'] = 'Mon, 28 Sep 2020 00:00:00 GMT'
    elif change == 'etag': source_headers.pop('ETag')
    elif change == 'large_index': raw = b'a'*(mod.daily.INDEX_LIMIT+1)
    with pytest.raises(ValueError): mod.range_requests(task, raw, source_headers)


def test_assemble_known_independent_arithmetic_and_ordering():
    result = mod.assemble(reversed(native_rows()))
    assert result['native_field_count'] == 496 and result['daily_member_count'] == 62
    assert result['daily_mean_count'] == 2
    for mean in result['daily_means']:
        assert mean['members'] == 31
        assert mean['ppt_mm'] == pytest.approx(66)
        assert mean['soil_m3_m3'] == pytest.approx(.13)
    assert result['daily_members'][0]['precip_mm'] == 6
    assert result['daily_members'][30]['precip_mm'] == 126
    assert all(r['complete_all31_single_day_coverage'] for r in result['checks'])
    assert not result['source_recipe_adopted'] and not result['first_publication_proven']


@pytest.mark.parametrize('change', ['missing', 'duplicate', 'mixed_issue', 'wrong_member', 'wrong_depth', 'wrong_interval', 'wrong_units', 'masked', 'different_etag', 'different_object_size', 'range_length', 'wrong_target', 'late_native', 'late_index'])
def test_incomplete_or_inconsistent_native_sets_never_publish_mean(change):
    rows = native_rows()
    if change == 'missing': rows.pop()
    elif change == 'duplicate': rows[-1] = copy.deepcopy(rows[0])
    else:
        field, value = {'mixed_issue': ('weather_issue_date', '2020-09-25'),
            'wrong_member': ('grib_perturbation_number', 1), 'wrong_depth': ('grib_bottom_depth_m', .2),
            'wrong_interval': ('start_step_hours', 47), 'wrong_units': ('units', 'kg m-2 s-1'),
            'masked': ('native_point_mask_valid', False), 'different_etag': ('etag', '"changed"'),
            'different_object_size': ('object_size', 101), 'range_length': ('message_bytes', 11),
            'wrong_target': ('target_date', '2020-09-27'),
            'late_native': ('last_modified', 'Mon, 28 Sep 2020 00:00:00 GMT'),
            'late_index': ('index_last_modified', 'Mon, 28 Sep 2020 00:00:00 GMT')}[change]
        row = 1 if change == 'wrong_depth' else 0
        rows[row][field] = value
    with pytest.raises(ValueError): mod.assemble(rows)


def synthetic_message(variable, member=0, lead=54):
    codes = pytest.importorskip('eccodes')
    numpy = pytest.importorskip('numpy')
    handle = codes.codes_grib_new_from_samples('regular_ll_sfc_grib2')
    try:
        settings = {'centre': 'kwbc', 'subCentre': 2, 'dataDate': 20200924, 'dataTime': 0,
            'generatingProcessIdentifier': 107, 'typeOfGeneratingProcess': 4, 'productionStatusOfProcessedData': 0,
            'productDefinitionTemplateNumber': 11 if variable == 'APCP' else 1,
            'numberOfForecastsInEnsemble': 30, 'perturbationNumber': member,
            'typeOfEnsembleForecast': 1 if member == 0 else 3,
            'typeOfProcessedData': 'cf' if member == 0 else 'pf',
            'Ni': 720, 'Nj': 361, 'latitudeOfFirstGridPointInDegrees': 90,
            'longitudeOfFirstGridPointInDegrees': 0, 'latitudeOfLastGridPointInDegrees': -90,
            'longitudeOfLastGridPointInDegrees': 359.5, 'iDirectionIncrementInDegrees': .5,
            'jDirectionIncrementInDegrees': .5, 'jScansPositively': 0,
            'shortName': 'tp' if variable == 'APCP' else 'soilw',
            'stepType': 'accum' if variable == 'APCP' else 'instant',
            'startStep': lead-6 if variable == 'APCP' else lead, 'endStep': lead}
        if variable == 'SOILW': settings.update(typeOfFirstFixedSurface=106, typeOfSecondFixedSurface=106,
            scaleFactorOfFirstFixedSurface=0, scaledValueOfFirstFixedSurface=0,
            scaleFactorOfSecondFixedSurface=1, scaledValueOfSecondFixedSurface=1)
        for name, value in settings.items(): codes.codes_set(handle, name, value)
        codes.codes_set_values(handle, numpy.full(259920, 1.25 if variable == 'APCP' else .25))
        return codes.codes_get_message(handle)
    finally:
        codes.codes_release(handle)


@pytest.mark.parametrize('variable,member', [('APCP', 0), ('SOILW', 0), ('APCP', 30), ('SOILW', 30)])
def test_real_eccodes_decodes_synthetic_native_field_without_network(variable, member):
    task = next(r for r in mod.object_tasks() if r['member'] == member)
    raw = synthetic_message(variable, member)
    index = index_body(task, soil_size=len(raw), rain_size=len(raw))
    request = next(r for r in mod.range_requests(task, index, headers(task['target_date'])) if r['short_name'] == variable)
    start, end = request['byte_start'], request['byte_end']
    source_headers = headers(task['target_date'], **{'Content-Range': f'bytes {start}-{end}/{len(raw)*2+100}', 'Content-Length': str(len(raw))})
    row = mod.decode_range(request, raw, source_headers)
    assert row['value'] == (1.25 if variable == 'APCP' else .25)
    assert row['member'] == row['grib_perturbation_number'] == member
    assert row['weather_issue_date'] == '2020-09-24'
    assert row['native_valid_date'] == 20200926 and row['native_valid_time'] == 600
    assert row['native_point_mask_valid'] and row['message_bytes'] == len(raw)


@pytest.mark.parametrize('change', ['range', 'length', 'body', 'etag', 'encoding', 'changed_request'])
def test_decode_rejects_response_mismatch_before_native_decode(change, monkeypatch):
    task = mod.object_tasks()[0]
    request = mod.range_requests(task, index_body(task), headers(task['target_date']))[0]
    response_headers = headers(task['target_date'], **{'Content-Range': 'bytes 0-19/100', 'Content-Length': '20'})
    raw = b'x'*20
    if change == 'range': response_headers['Content-Range'] = 'bytes 1-20/100'
    elif change == 'length': response_headers['Content-Length'] = '19'
    elif change == 'body': raw = raw[:-1]
    elif change == 'etag': response_headers.pop('ETag')
    elif change == 'encoding': response_headers['Content-Encoding'] = 'gzip'
    elif change == 'changed_request': request['headers']['Range'] = 'bytes=0-20'
    monkeypatch.setattr(mod.legacy, 'decode_message', lambda *a: pytest.fail('Invalid response reached native decoder'))
    with pytest.raises(ValueError): mod.decode_range(request, raw, response_headers)
