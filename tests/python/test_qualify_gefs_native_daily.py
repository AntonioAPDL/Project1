"""Offline packet-binding, complete-day and retained-native qualifications."""
from copy import deepcopy
from datetime import datetime, timedelta
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import qualify_gefs_native_daily as q


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def refused(*args, **kwargs):
        raise AssertionError('Native qualification tests must not open the network')
    monkeypatch.setattr(socket, 'create_connection', refused)


def field(variable='SOILW', role='provider_mean', lead=54, target='2021-01-24'):
    issue = (datetime.fromisoformat(target) - timedelta(days=2)).date().isoformat()
    stem = 'geavg' if role == 'provider_mean' else 'gec00'
    key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{lead:03d}'
    start = 100 if variable == 'SOILW' else 300
    description = f'{lead} hour fcst' if variable == 'SOILW' else f'{lead-6}-{lead} hour acc fcst'
    layer = '0-0.1 m below ground' if variable == 'SOILW' else 'surface'
    return {'field_id': f'{target}/{role}/{lead}/{variable}', 'url': q.HOST + key,
            'parent': {'size': 10000, 'etag': '"' + '0'*32 + '"',
                       'last_modified': 'Fri, 22 Jan 2021 04:04:34 GMT'},
            'task': {'weather_issue_date': issue, 'cycle_hour_utc': 0, 'lead_hours': lead,
                     'role': role, 'url': q.HOST + key, 'source_key': key,
                     'variables': ['SOILW', 'APCP']},
            'range': {'start': start, 'offset': start, 'end': start+99,
                      'short_name': variable, 'level': layer, 'description': description,
                      'raw': f'1:{start}:d={issue.replace("-", "")}00:{variable}:{layer}:{description}:ens mean'}}


def native_record(variable='SOILW', role='provider_mean', lead=54, target='2021-01-24', value=None):
    row = field(variable, role, lead, target)
    ref = q.field_identity(row)
    native_role = 'provider_perturbed_mean' if role == 'provider_mean' else 'control'
    metadata = {**q.native.GEOMETRY, 'edition': 2, 'centre': 'kwbc', 'subCentre': 2,
        'generatingProcessIdentifier': 107, 'typeOfGeneratingProcess': 4,
        'productionStatusOfProcessedData': 0, 'numberOfForecastsInEnsemble': 30,
        'numberOfPoints': 720*361, 'gridType': 'regular_ll', 'stepUnits': 1,
        'dataDate': int(ref['issue_date'].replace('-', '')), 'dataTime': 0,
        'bitmapPresent': 0, 'typeOfProcessedData': 'pf' if role == 'provider_mean' else 'cf',
        'shortName': 'soilw' if variable == 'SOILW' else 'tp', 'endStep': lead,
        'startStep': lead if variable == 'SOILW' else lead-6,
        'stepType': 'instant' if variable == 'SOILW' else 'accum',
        'units': 'Proportion' if variable == 'SOILW' else 'kg m**-2',
        'typeOfLevel': 'depthBelowLandLayer' if variable == 'SOILW' else 'surface',
        'typeOfFirstFixedSurface': 106 if variable == 'SOILW' else 1,
        'typeOfSecondFixedSurface': 106 if variable == 'SOILW' else 255,
        'md5Section3': '0'*32, 'packingType': 'grid_complex_spatial_differencing',
        'dataRepresentationTemplateNumber': 3, 'binaryScaleFactor': 0,
        'decimalScaleFactor': 3, 'bitsPerValue': 11, 'referenceValue': 0.,
        'referenceValueError': 0., 'packingError': None,
        'unitsOfFirstFixedSurface': 'm', 'unitsOfSecondFixedSurface': 'm',
        'scaleFactorOfFirstFixedSurface': 0, 'scaledValueOfFirstFixedSurface': 0,
        'scaleFactorOfSecondFixedSurface': 1, 'scaledValueOfSecondFixedSurface': 1,
        'numberOfTimeRange': 1, 'numberOfMissingInStatisticalProcess': 0,
        'typeOfStatisticalProcessing': 1, 'indicatorOfUnitForTimeRange': 1,
        'lengthOfTimeRange': 6}
    valid = datetime.fromisoformat(ref['issue_date']) + timedelta(hours=lead)
    metadata.update(validityDate=int(valid.strftime('%Y%m%d')), validityTime=int(valid.strftime('%H%M')))
    if role == 'provider_mean':
        metadata.update(productDefinitionTemplateNumber=2 if variable == 'SOILW' else 12, derivedForecast=0)
    else:
        metadata.update(productDefinitionTemplateNumber=1 if variable == 'SOILW' else 11,
                        perturbationNumber=0, typeOfEnsembleForecast=1)
    if value is None:
        value = .2 if variable == 'SOILW' else 2.
        value *= 1 if role == 'provider_mean' else 2
    decoded = q.native.validate_native_metadata(metadata, role=native_role, variable=variable,
        issue_date=ref['issue_date'], lead_hours=lead, value=value, point_present=True)
    return {**decoded, 'message_sha256': hashlib.sha256(row['field_id'].encode()).hexdigest(),
            'message_bytes': 100, 'field_id': row['field_id'], 'target_date': target,
            'day_start_lead': ref['day_start_lead'],
            'metadata_plan_binding': {k: row[k] for k in ('field_id', 'url', 'parent', 'range')},
            'matching_http_generation_checked': False, 'historical_publication_proven': False,
            'source_edition_qualified': False, 'source_adopted': False, 'model_fits_started': 0}


def records(target='2021-01-24'):
    return [native_record(variable, role, lead, target)
            for role in q.ROLES for variable in q.VARIABLES for lead in (54, 60, 66, 72)]


def response(row):
    selected, parent = row['range'], row['parent']
    return {'status': 206, 'headers': {
        'Content-Range': f'bytes {selected["start"]}-{selected["end"]}/{parent["size"]}',
        'Content-Length': str(selected['end']-selected['start']+1),
        'ETag': parent['etag'], 'Last-Modified': parent['last_modified']}}


def test_utc_midnight_endpoint_belongs_to_previous_day():
    assert q.field_identity(field(lead=72))['target_date'] == '2021-01-24'
    assert q.field_identity(field(lead=54))['day_start_lead'] == 48


@pytest.mark.parametrize('change', ['url', 'role', 'cycle', 'variables', 'lead', 'etag', 'range', 'layer', 'interval', 'index'])
def test_metadata_binding_changes_refused(change):
    row = field()
    if change == 'url': row['url'] += '.idx'
    elif change == 'role': row['task']['role'] = 'perturbed_member'
    elif change == 'cycle': row['task']['cycle_hour_utc'] = 12
    elif change == 'variables': row['task']['variables'] = ['SOILW']
    elif change == 'lead': row['task']['lead_hours'] = True
    elif change == 'etag': row['parent']['etag'] = 'W/"' + '0'*32 + '"'
    elif change == 'range': row['range']['end'] = row['parent']['size']
    elif change == 'layer': row['range']['level'] = '0-1 m below ground'
    elif change == 'interval': row['range']['description'] = '48-54 hour acc fcst'
    else: row['range']['raw'] = row['range']['raw'].replace('2021012200', '2021012300')
    with pytest.raises(ValueError): q.field_identity(row)


@pytest.mark.parametrize('change', ['status', 'range', 'size', 'etag', 'modified', 'length', 'encoding'])
def test_native_response_requires_exact_generation_and_range(change):
    row = field(); observed = response(row)
    assert q.validate_response(row, observed)
    if change == 'status': observed['status'] = 200
    elif change == 'range': observed['headers']['Content-Range'] = 'bytes 101-200/10000'
    elif change == 'size': observed['headers']['Content-Range'] = 'bytes 100-199/10001'
    elif change == 'etag': observed['headers']['ETag'] = '"' + '1'*32 + '"'
    elif change == 'modified': observed['headers']['Last-Modified'] = 'Sat, 23 Jan 2021 04:04:34 GMT'
    elif change == 'length': observed['headers']['Content-Length'] = '101'
    else: observed['headers']['Content-Encoding'] = 'gzip'
    with pytest.raises(ValueError): q.validate_response(row, observed)


def test_case_insensitive_headers_and_equivalent_http_iso_generation_instants():
    row = field(); observed = response(row)
    observed['headers'] = {key.lower(): value for key, value in observed['headers'].items()}
    row['parent']['last_modified'] = '2021-01-22T04:04:34Z'
    assert q.validate_response(row, observed)
    observed['headers']['last-modified'] = '2021-01-22T05:04:34+01:00'
    assert q.validate_response(row, observed)


@pytest.mark.parametrize('value', ['2021-01-22T04:04:34', 'garbage', '', None,
                                  '2021-01-22T04:04:35Z', 'Fri, 22 Jan 2021 04:04:35 GMT'])
def test_missing_naive_invalid_or_changed_generation_instants_refused(value):
    row = field(); observed = response(row)
    observed['headers']['Last-Modified'] = value
    with pytest.raises(ValueError): q.validate_response(row, observed)


def test_duplicate_casefolded_headers_refused():
    row = field(); observed = response(row)
    observed['headers']['etag'] = observed['headers']['ETag']
    with pytest.raises(ValueError, match='Duplicate case-folded'):
        q.validate_response(row, observed)


def test_selected_byte_length_is_checked_before_decode(monkeypatch):
    def unexpected(*args, **kwargs): raise AssertionError('Decoder should not be called')
    monkeypatch.setattr(q.native, 'decode_grib_field', unexpected)
    with pytest.raises(ValueError, match='exact selected range'):
        q.qualify_field(b'123', field())


def test_qualifier_records_exact_manifest_and_message_binding(monkeypatch):
    result = native_record()
    monkeypatch.setattr(q.native, 'decode_grib_field', lambda raw, **kwargs: deepcopy(result))
    row = field(); out = q.qualify_field(b'x'*100, row, response=response(row))
    assert out['matching_http_generation_checked']
    assert out['metadata_plan_binding']['parent'] == row['parent']
    assert not out['historical_publication_proven'] and not out['source_adopted']


def test_fixed_calendar_selection_is_complete_and_does_not_read_values():
    fields = [field(variable, role, lead, target) for target in q.PILOT_DAYS
              for role in q.ROLES for variable in q.VARIABLES for lead in (54, 60, 66, 72)]
    expected = q.select_pilot(fields)
    assert len(expected) == 64
    for row in fields: row['forecast_value'] = float('nan')
    assert q.select_pilot(list(reversed(fields))) == expected
    with pytest.raises(ValueError): q.select_pilot(fields[:-1])
    with pytest.raises(ValueError): q.select_pilot(fields + [fields[0]])


def test_exact_daily_arithmetic_independent_role_first_check_and_transform_order():
    day = q.aggregate_days(records())[0]
    expected_ppt = 4*(30*Fraction(2.)+Fraction(4.))/31
    expected_soil = (30*Fraction(.2)+Fraction(.4))/31
    assert Fraction(day['physical_values_exact']['APCP']) == expected_ppt
    assert Fraction(day['physical_values_exact']['SOILW']) == expected_soil
    assert day['log1p_ppt_mm'] == math.log1p(float(expected_ppt))
    assert day['log1p_soil_m3_m3'] == math.log1p(float(expected_soil))
    assert day['ppt_mm'] != (30*math.log1p(8)+math.log1p(16))/31
    assert day['interval_start_utc'] == '2021-01-24T00:00:00Z'
    assert day['interval_end_utc'] == '2021-01-25T00:00:00Z'
    assert len(day['source_fields']) == 16
    assert not day['input_release_promoted'] and not day['source_edition_qualified']


@pytest.mark.parametrize('change', ['missing', 'duplicate_id', 'duplicate_endpoint', 'different_issue',
                                  'wrong_target', 'wrong_range', 'different_grid', 'bad_units',
                                  'reset', 'cumulative', 'interval', 'bad_count', 'adopted', 'fit'])
def test_incomplete_or_invalid_daily_records_refused(change):
    rows = records()
    if change == 'missing': rows.pop()
    elif change == 'duplicate_id': rows[1]['field_id'] = rows[0]['field_id']
    elif change == 'duplicate_endpoint':
        rows[-1] = deepcopy(rows[0]); rows[-1]['field_id'] += '-duplicate'
        rows[-1]['metadata_plan_binding']['field_id'] = rows[-1]['field_id']
    elif change == 'different_issue': rows[-1] = native_record(target='2021-01-25')
    elif change == 'wrong_target': rows[0]['target_date'] = '2021-01-25'
    elif change == 'wrong_range': rows[0]['metadata_plan_binding']['range']['end'] += 1
    elif change == 'different_grid': rows[0]['grid_section_md5'] = '1'*32
    elif change == 'bad_units': rows[0]['metadata']['units'] = 'm'
    elif change in ('reset', 'cumulative'): rows[0]['metadata']['startStep'] = 0
    elif change == 'interval': rows[0]['metadata']['lengthOfTimeRange'] = 12
    elif change == 'bad_count': rows[0]['metadata']['numberOfForecastsInEnsemble'] = 29
    elif change == 'adopted': rows[0]['source_adopted'] = True
    elif change == 'fit': rows[0]['model_fits_started'] = 1
    with pytest.raises(ValueError): q.aggregate_days(rows)


def test_multiple_complete_days_sorted_without_dropping_any_day():
    rows = records('2021-01-25') + records('2021-01-24')
    assert [row['target_date'] for row in q.aggregate_days(rows)] == ['2021-01-24', '2021-01-25']


def test_empty_or_nonfinite_physical_values_refused():
    with pytest.raises(ValueError): q.aggregate_days([])
    rows = records(); rows[0]['value'] = float('nan')
    with pytest.raises(ValueError): q.aggregate_days(rows)


def test_retained_actual_native_fields_decode_with_manifest_generation():
    path = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_mean_control_qualification_20261209_r01/native_plan.json')
    if not path.exists(): pytest.skip('Optional retained runtime unavailable')
    pytest.importorskip('eccodes')
    fields = json.loads(path.read_text())['fields']
    selected = [next(x for x in fields if x['variable'] == variable and x['task']['role'] == role)
                for variable in q.VARIABLES for role in q.ROLES]
    for old in selected:
        task = old['task']
        target = (datetime.fromisoformat(task['issue']) + timedelta(hours=task['lead'])
                  - timedelta(microseconds=1)).date().isoformat()
        row = field(old['variable'], task['role'], task['lead'], target)
        row['url'] = task['url']
        row['task'].update(weather_issue_date=task['issue'], url=task['url'], source_key=task['key'])
        row['range'] = old['range']
        row['parent'] = {'size': int(old['headers']['content_range'].split('/')[-1]),
                         'etag': old['headers']['etag'], 'last_modified': old['headers']['last_modified']}
        raw = Path(old['message']['path']).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == old['message']['sha256']
        got = q.qualify_field(raw, row, response=response(row))
        assert got['value'] == old['decoded']['value']
        assert got['message_sha256'] == old['message']['sha256']
        assert got['metadata'] == old['decoded']['metadata']
