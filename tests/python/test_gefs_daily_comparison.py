"""Synthetic, offline tests for bounded daily GEFS qualification."""
import importlib.util
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('daily_gefs_comparison', ROOT / 'scripts/qualify_gefs_daily_comparison.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def native_rows(target='2021-01-01'):
    identity = mod.target_identity(target)
    issue = identity['weather_issue_date']
    rows = []
    for member in range(31):
        for lead in mod.LEADS:
            valid = datetime.fromisoformat(issue) + timedelta(hours=lead)
            for variable in ('APCP', 'SOILW'):
                rows.append({
                    'target_date': target, 'study_origin': identity['study_origin'], 'weather_issue_date': issue,
                    'cycle_hour_utc': 0, 'member': member, 'lead_hours': lead, 'short_name': variable,
                    'value': lead / 10 + member if variable == 'APCP' else lead / 1000 + member / 10000,
                    'units': 'kg m**-2' if variable == 'APCP' else 'Proportion',
                    'start_step_hours': lead - 6 if variable == 'APCP' else lead,
                    'end_step_hours': lead, 'step_type': 'accum' if variable == 'APCP' else 'instant',
                    'grib_data_date': int(issue.replace('-', '')), 'grib_data_time': 0,
                    'grib_perturbation_number': member, 'selected_cell_lat': 37., 'selected_cell_lon_0_360': 238.,
                    'message_sha256': 'a' * 64, 'message_bytes': 1234, 'index_sha256': 'b' * 64,
                    'object_url': mod.legacy.object_url(issue, member, lead),
                    'index_line': f'1:0:d={issue.replace("-", "")}00:{variable}:' + ('surface:' if variable == 'APCP' else '0-0.1 m below ground:'),
                    'last_modified': 'Wed, 30 Dec 2020 04:00:00 GMT',
                    'index_last_modified': 'Wed, 30 Dec 2020 04:00:00 GMT',
                    'grib_type_of_level': 'surface' if variable == 'APCP' else 'depthBelowLandLayer',
                    'grib_first_fixed_surface_code': 1 if variable == 'APCP' else 106,
                    'grib_second_fixed_surface_code': 255 if variable == 'APCP' else 106,
                    'grib_top_depth_m': '' if variable == 'APCP' else 0.,
                    'grib_bottom_depth_m': '' if variable == 'APCP' else .1,
                    'decoded_surface_evidence': 'native_grib_fixed_surface_codes',
                    'interval_evidence': 'decoded_grib_message', 'time_contract': mod.prior.CONTRACT,
                    'native_source_evidence': 'decoded_provider_ensemble_grid_validity_bitmap',
                    'native_point_mask_valid': True, 'native_provider_code': 'kwbc', 'native_subcentre': 2,
                    'native_process_identifier': 107, 'native_ensemble_perturbations': 30,
                    'native_ensemble_type': 1 if member == 0 else 3,
                    'native_grid_points': 259920, 'native_grid_type': 'regular_ll',
                    'native_product_template': 11 if variable == 'APCP' else 1,
                    'native_valid_date': int(valid.strftime('%Y%m%d')), 'native_valid_time': int(valid.strftime('%H%M')),
                    'native_bitmap_present': 1,
                })
    return rows


def test_plan_fixes_only_authorized_dates_tasks_and_strict_caps():
    plan = mod.plan()
    assert plan['targets'][0]['weather_issue_date'] == '2020-12-30'
    assert plan['targets'][1]['weather_issue_date'] == '2020-12-31'
    assert plan['object_tasks'] == len(mod.task_plan()) == 248
    assert plan['selected_field_records'] == 496
    assert plan['workers'] == 1 and plan['retries'] == 0
    assert not plan['first_publication_proven'] and not plan['cache_october_used']
    for invalid in (0, -1, 60_000_001, True, 1.5):
        with pytest.raises(ValueError):
            mod.plan(invalid)


@pytest.mark.parametrize('target', mod.TARGETS)
def test_complete_daily_arithmetic_members_and_year_boundary(target):
    daily, mean, check = mod.aggregate_target(native_rows(target), target)
    assert len(daily) == 31
    assert daily[0]['precip_mm'] == pytest.approx(25.2)
    assert daily[0]['soil_m3_m3'] == pytest.approx(.063)
    assert mean['ppt_mm'] == pytest.approx(85.2)
    assert mean['soil_m3_m3'] == pytest.approx(.0645)
    assert mean['members'] == 31 and mean['all31_daily_native_qualified']
    assert mean['interval_start_utc'] == target + 'T00:00:00Z'
    assert check['complete_all31_single_day_coverage']
    assert not check['full_28_day_path_qualified'] and not mean['first_publication_proven']


@pytest.mark.parametrize('field,value', [
    ('target_date', '2021-01-02'), ('weather_issue_date', '2020-12-31'),
    ('grib_perturbation_number', 1), ('start_step_hours', 47), ('selected_cell_lat', 37.5),
    ('grib_first_fixed_surface_code', 106), ('units', 'kg m-2 s-1'), ('step_type', 'instant'),
    ('last_modified', 'Fri, 01 Jan 2021 01:00:00 GMT'),
    ('index_last_modified', 'Fri, 01 Jan 2021 01:00:00 GMT'),
    ('native_source_evidence', 'index_only'), ('native_point_mask_valid', False),
    ('native_process_identifier', 108), ('native_ensemble_perturbations', 20),
    ('native_provider_code', 'ecmf'), ('native_grid_points', 259919),
    ('native_product_template', 1), ('native_valid_time', 1200), ('native_ensemble_type', 3),
    ('value', float('nan')),
])
def test_daily_rejects_wrong_identity_time_physics_or_native_evidence(field, value):
    rows = native_rows()
    rows[0][field] = value
    with pytest.raises(ValueError):
        mod.aggregate_target(rows, '2021-01-01')


def test_missing_duplicate_or_extra_native_rows_cannot_make_a_mean():
    rows = native_rows()
    for broken in (rows[:-1], [*rows, rows[0]], [*rows, dict(rows[0], member=31)]):
        with pytest.raises(ValueError):
            mod.aggregate_target(broken, '2021-01-01')


class Response:
    def __init__(self, body=b'abcdefghij', status=206, headers=None, fail=False):
        self.status, self.body, self.calls, self.fail = status, body, 0, fail
        self.headers = {'Content-Length': str(len(body)), 'Content-Range': 'bytes 20-29/100', **(headers or {})}
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, count):
        self.calls += 1
        if self.fail:
            if self.calls == 1: return b'abc'
            raise OSError('unknown partial transport read')
        chunk, self.body = self.body[:count], self.body[count:]
        return chunk


URL = mod.legacy.object_url('2020-12-30', 0, 54)


def test_exact_range_returns_only_bounded_bytes_and_charges(tmp_path):
    budget = mod.prior.AuditedBudget(1000, tmp_path / 'ledger')
    response = Response()
    raw, headers = mod.fetch_exact(URL, budget, start=20, end=29, opener=lambda *a, **k: response)
    assert raw == b'abcdefghij' and headers['content_range'] == 'bytes 20-29/100'
    assert budget.bytes == budget.observed_bytes == 10 and not budget.reservations


@pytest.mark.parametrize('status,headers', [
    (200, {}), (302, {}), (503, {}),
    (206, {'Content-Range': 'bytes 0-9/100'}),
    (206, {'Content-Range': 'bytes 20-29/*'}),
    (206, {'Content-Range': 'bytes 20-29/29'}),
    (206, {'Content-Length': '11'}), (206, {'Content-Length': None}),
    (206, {'Content-Encoding': 'gzip'}),
])
def test_bad_status_or_headers_never_reads_a_body(tmp_path, status, headers):
    budget = mod.prior.AuditedBudget(1000, tmp_path / 'ledger')
    response = Response(status=status, headers=headers)
    with pytest.raises(ValueError):
        mod.fetch_exact(URL, budget, start=20, end=29, opener=lambda *a, **k: response)
    assert response.calls == budget.bytes == 0 and not budget.reservations


def test_unknown_partial_stream_is_charged_to_reserved_bound(tmp_path):
    budget = mod.prior.AuditedBudget(1000, tmp_path / 'ledger')
    with pytest.raises(OSError):
        mod.fetch_exact(URL, budget, start=20, end=29, opener=lambda *a, **k: Response(fail=True))
    assert budget.observed_bytes == 3 and budget.uncertain_bytes == 7 and budget.bytes == 10
    assert not budget.reservations


def test_budget_exhaustion_happens_before_opening_a_request(tmp_path):
    budget = mod.prior.AuditedBudget(9, tmp_path / 'ledger')
    with pytest.raises(RuntimeError, match='unreserved'):
        mod.fetch_exact(URL, budget, start=20, end=29,
                        opener=lambda *a, **k: pytest.fail('must not make a request'))


def test_truncated_stream_is_incomplete_with_conservative_charge(tmp_path):
    budget = mod.prior.AuditedBudget(1000, tmp_path / 'ledger')
    response = Response(body=b'abc', headers={'Content-Length': '10'})
    with pytest.raises(ValueError, match='Truncated'):
        mod.fetch_exact(URL, budget, start=20, end=29, opener=lambda *a, **k: response)
    assert budget.bytes == 10 and budget.observed_bytes == 3


def test_index_has_no_range_and_is_bounded(tmp_path):
    budget = mod.prior.AuditedBudget(200000, tmp_path / 'ledger')
    response = Response(body=b'index', status=200)
    raw, _ = mod.fetch_exact(URL + '.idx', budget, opener=lambda *a, **k: response)
    assert raw == b'index' and budget.bytes == 5
    with pytest.raises(ValueError):
        mod.fetch_exact(URL, budget)


@pytest.mark.parametrize('field,value', [
    ('generatingProcessIdentifier', 108), ('numberOfForecastsInEnsemble', 20),
    ('validityDate', 20201231), ('validityTime', 1200),
    ('typeOfEnsembleForecast', 3), ('bitmap_value', 0),
])
def test_independent_native_evidence_rejects_source_validity_mask_mismatch(monkeypatch, field, value):
    import eccodes
    native = {'edition': 2, 'centre': 'kwbc', 'subCentre': 2,
              'generatingProcessIdentifier': 107, 'typeOfGeneratingProcess': 4,
              'productionStatusOfProcessedData': 0, 'numberOfForecastsInEnsemble': 30,
              'productDefinitionTemplateNumber': 11, 'numberOfPoints': 259920,
              'gridType': 'regular_ll', 'stepUnits': 1, 'typeOfProcessedData': 'cf',
              'typeOfEnsembleForecast': 1, 'validityDate': 20210101, 'validityTime': 600,
              'bitmapPresent': 1, 'bitmap_value': 1}
    native[field] = value
    monkeypatch.setattr(eccodes, 'codes_new_from_message', lambda raw: object())
    monkeypatch.setattr(eccodes, 'codes_get', lambda handle, key: native[key])
    monkeypatch.setattr(eccodes, 'codes_get_double_element', lambda handle, key, index: native['bitmap_value'])
    monkeypatch.setattr(eccodes, 'codes_release', lambda handle: None)
    with pytest.raises(ValueError):
        mod.decode_source_evidence(b'fixture', 'APCP', '2020-12-30', 0, 54)


def test_execute_failure_preserves_partial_evidence_and_no_daily_means(monkeypatch, tmp_path):
    def fresh(path):
        path.mkdir()
        return path
    monkeypatch.setattr(mod.prior, 'fresh_output', fresh)
    calls = []
    def extract(task, budget, output):
        assert (output / 'source_freeze.json').exists()
        assert (output / 'tasks.json').exists()
        calls.append(task)
        if len(calls) == 2:
            raise ValueError('synthetic blocking source failure')
        return native_rows()[:2]
    monkeypatch.setattr(mod, 'extract_task', extract)
    output = tmp_path / 'capture'
    result = mod.execute(output)
    assert result['status'] == 'incomplete' and result['completed_tasks'] == 1
    assert result['native_rows'] == 2 and not result['all31_means_qualified']
    assert not (output / 'daily_means.csv').exists()
    assert (output / 'native_points.csv').exists()
    assert json.loads((output / 'receipt.json').read_text())['status'] == 'incomplete'


def test_complete_execution_exports_only_complete_all31_days(monkeypatch, tmp_path):
    def fresh(path):
        path.mkdir()
        return path
    monkeypatch.setattr(mod.prior, 'fresh_output', fresh)
    lookup = {(target, row['member'], row['lead_hours'], row['short_name']): row
              for target in mod.TARGETS for row in native_rows(target)}
    def extract(task, budget, output):
        freeze = json.loads((output / 'source_freeze.json').read_text())
        assert freeze['timing'] == 'before_first_network_request'
        return [lookup[(task['target_date'], task['member'], task['lead_hours'], variable)]
                for variable in ('APCP', 'SOILW')]
    monkeypatch.setattr(mod, 'extract_task', extract)
    output = tmp_path / 'capture'
    result = mod.execute(output)
    assert result['status'] == 'complete' and result['completed_tasks'] == 248
    assert result['native_rows'] == 496 and result['all31_means_qualified']
    import csv
    daily = list(csv.DictReader((output / 'daily_members.csv').open()))
    means = list(csv.DictReader((output / 'daily_means.csv').open()))
    assert len(daily) == 62 and len(means) == 2
    assert [row['target_date'] for row in means] == list(mod.TARGETS)
    assert all(float(row['ppt_mm']) == pytest.approx(85.2) for row in means)
    assert not result['first_publication_proven'] and not result['complete_28_day_path']
    assert result['final_source_identity_check']['executed_sources_unchanged']
    assert result['environment']['packages']['eccodes']


def test_source_drift_blocks_final_qualification(tmp_path):
    mod.freeze_sources(tmp_path)
    assert mod.verify_source_freeze(tmp_path)['retained_sources_unchanged']
    path = tmp_path / 'sources' / 'origin_bundle_gefs.py'
    with path.open('a') as handle:
        handle.write('\n# synthetic post-freeze drift\n')
    with pytest.raises(ValueError, match='changed after'):
        mod.verify_source_freeze(tmp_path)
