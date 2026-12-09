"""Finite dates, source bindings, physical operators and non-adoption checks."""
import copy
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import socket
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
import cfs_gefs_compatibility_diagnostic as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Network attempted'))


def write(tmp_path, name, value):
    p = tmp_path/name
    p.write_text(json.dumps(value))
    return m.readiness.identity(p)


def study():
    return json.loads((ROOT/'config/calibration_input_preparation_20261207.json').read_text())


def selections():
    return {role: {'dataset': dataset, 'global_row': row, 'global_column': col,
                   'latitude': 37., 'longitude': -122., 'variable': 'soil' if role.endswith('soil') else 'precipitation'}
            for role, (dataset, row, col) in m.POINTS.items()}


def test_registered_nine_dates_are_fixed_and_preupgrade_day_is_not_31_member_manifest():
    pilot = {'proposed_additional_targets': list(m.TARGETS)}
    rows = m.finite_manifest(pilot, selections(), study())
    assert len(rows) == 9
    assert rows[0]['target_date'] == '2020-09-25'
    assert rows[0]['role'] == 'CFS_only_pre_splice_diagnostic'
    assert rows[0]['GEFS']['weather_issue_date'] == '2020-09-23'
    assert rows[0]['GEFS']['version_contract'] == 'UNQUALIFIED_PRE_UPGRADE_ISSUE'
    assert rows[0]['GEFS']['members'] == [] and rows[0]['GEFS']['native_objects'] == 0
    assert rows[0]['GEFS']['archive_absence_claimed'] is False
    assert sum(r['GEFS']['native_objects'] for r in rows) == 992
    assert sum(r['GEFS']['selected_fields'] for r in rows) == 1984
    assert all(r['authorizes_source_calibration'] is False and r['source_eligibility'] == 'UNKNOWN' for r in rows)
    assert rows[-1]['GEFS']['weather_issue_date'] == '2021-12-30'
    assert len(rows[-1]['GEFS']['members']) == 31


@pytest.mark.parametrize('change', ['date', 'order', 'start', 'role'])
def test_rejects_changed_finite_dates_or_study_definitions(change):
    p = {'proposed_additional_targets': list(m.TARGETS)}; s = study()
    if change == 'date':
        p['proposed_additional_targets'][0] = '2020-09-24'
    elif change == 'order':
        p['proposed_additional_targets'].reverse()
    elif change == 'start':
        s['common_start'] = '2010-01-01'
    else:
        s['origins'][0]['role'] = 'assessment'
    with pytest.raises(ValueError):
        m.finite_manifest(p, selections(), s)


def fake_cfs(tmp_path, monkeypatch):
    sel = selections()
    point_map = {(v['dataset'], v['variable']): v for v in sel.values()}
    monkeypatch.setattr(m.fixed, 'selection_for', lambda recipe, dataset, variable: point_map[(dataset, variable)])
    report = {'kind': 'gdex_cfs_two_UTC_day_native_parameter_diagnostics', 'reports': [], 'daily': [],
              'spatial_recipe': {}, 'spatial_recipe_sha256': m.fixed.recipe_digest({}), 'spatial_selections': {}}
    decoded = {}
    for index, target in enumerate(('1993-01-01', '2020-09-30')):
        dataset = 'd093001' if index == 0 else 'd094001'
        start = datetime.fromisoformat(target+'T00:00:00+00:00')
        for variable in ('soil', 'precipitation'):
            job = dataset+'_'+variable
            selection = point_map[(dataset, variable)]
            report['spatial_selections'][job] = selection
            records = []
            for k in range(4):
                raw = (target+variable+str(k)).encode()
                p = tmp_path/(hashlib.sha256(raw).hexdigest()+'.grib')
                p.write_bytes(raw)
                end = start+timedelta(hours=6*(k+1))
                headers = ({'units': 'kg m**-2 s**-1', 'discipline': 0, 'parameterCategory': 1, 'parameterNumber': 7}
                           if variable == 'precipitation' else
                           {'units': 'Proportion', 'discipline': 2, 'parameterCategory': 0, 'parameterNumber': 192,
                            'edition': 2, 'typeOfFirstFixedSurface': 106, 'typeOfSecondFixedSurface': 106,
                            'scaleFactorOfFirstFixedSurface': 0, 'scaledValueOfFirstFixedSurface': 0,
                            'scaleFactorOfSecondFixedSurface': 1, 'scaledValueOfSecondFixedSurface': 1})
                observation = {'headers': headers, 'native_time_status': 'structurally_verified',
                    'point': {'masked': False, 'value': (k+1)/100000 if variable == 'precipitation' else .1+.01*k},
                    'time': {'operator': 'mean_rate' if variable == 'precipitation' else 'instantaneous',
                             'duration_seconds': 21600 if variable == 'precipitation' else 0,
                             'start_utc': (end-timedelta(hours=6) if variable == 'precipitation' else end).isoformat(),
                             'end_utc': end.isoformat()}}
                decoded[raw] = observation
                records.append({'selection': 'selected', 'file': m.readiness.identity(p), 'byte_offset': 0,
                                'message_bytes': len(raw), 'message_sha256': hashlib.sha256(raw).hexdigest(),
                                'observation': observation})
            report['reports'].append({'job': job, 'dataset': dataset, 'target_date': target, 'variable': variable,
                                     'selected_count': 4, 'native_parameter_records_qualified': True, 'records': records})
        report['daily'].append({'target_date': target, 'native_prate_integral_mm': 2.16,
                               'native_soilw_right_endpoint_mean': .115})
    return report, lambda raw, selection: copy.deepcopy(decoded[raw])


def test_independent_daily_rates_and_right_endpoint_means(tmp_path, monkeypatch):
    report, observer = fake_cfs(tmp_path, monkeypatch)
    rows = m.replay_cfs_days(report, observer=observer)
    assert len(rows) == 2
    assert rows[0]['ppt_mm'] == pytest.approx(2.16)
    assert rows[0]['soil_m3_m3'] == pytest.approx(.115)
    assert rows[0]['soil_point']['global_column'] == 762
    assert rows[0]['precipitation_point']['global_column'] == 761
    assert all(r['historically_eligible'] == 'UNKNOWN' for r in rows)


@pytest.mark.parametrize('fault', ['bytes', 'point', 'operator', 'endpoints', 'quantity', 'missing', 'stored_mean'])
def test_native_change_wrong_operator_or_incomplete_day_is_rejected(tmp_path, monkeypatch, fault):
    report, original_observer = fake_cfs(tmp_path, monkeypatch)
    first = report['reports'][0]
    if fault == 'bytes':
        Path(first['records'][0]['file']['path']).write_bytes(b'changed')
    elif fault == 'point':
        report['spatial_selections'][first['job']] = {**report['spatial_selections'][first['job']], 'global_column': 761}
    elif fault == 'operator':
        first['records'][0]['observation']['time']['operator'] = 'mean_rate'
    elif fault == 'endpoints':
        first['records'].reverse()
    elif fault == 'quantity':
        first['records'][0]['observation']['headers']['parameterNumber'] = 193
    elif fault == 'missing':
        first['records'].pop()
    else:
        report['daily'][0]['native_soilw_right_endpoint_mean'] = .9
    with pytest.raises(ValueError):
        m.replay_cfs_days(report, observer=original_observer)


def test_same_day_native_difference_cannot_be_called_bias_or_equivalence():
    cfs = [{'target_date': '2020-09-30', 'ppt_mm': 0., 'soil_m3_m3': .14215, 'soil_point': {'latitude': 37.1039}}]
    gefs = [{'target_date': '2020-09-30', 'ppt_mm': 0., 'soil_m3_m3': .051879030350715886}]
    [row] = m.overlap_diagnostics(cfs, gefs)
    assert row['GEFS_minus_CFS_ppt_mm'] == 0
    assert row['GEFS_minus_CFS_soil_native_fraction'] == pytest.approx(-.09027096964928411)
    assert row['GEFS_to_CFS_soil_native_ratio'] == pytest.approx(.36496, abs=2e-5)
    assert row['historically_eligible_comparison'] == row['quantity_phase_comparability'] == 'UNKNOWN'
    assert row['interpretation'] == 'single_day_native_field_discrepancy_not_bias_or_equivalence_estimate'


@pytest.mark.parametrize('mutation', ['different_report', 'different_point', 'recipe_changed'])
def test_crossbinding_does_not_transfer_another_point_day(tmp_path, monkeypatch, mutation):
    report, _ = fake_cfs(tmp_path, monkeypatch)
    ref = write(tmp_path, 'cfs.json', report)
    spatial = {'kind': 'cfs_regional_soil_physical_support_assessment',
               'reused_selected_point_day_evidence': {'report_identity': ref},
               'candidates': [{'candidate_id': 'early_nearest_soil', 'dataset': 'd093001', 'global_row': 169, 'global_column': 762},
                              {'candidate_id': 'modern_nearest_and_centroid_soil', 'dataset': 'd094001', 'global_row': 258, 'global_column': 1163}]}
    if mutation == 'different_report':
        spatial['reused_selected_point_day_evidence']['report_identity'] = {**ref, 'sha256': 'a'*64}
    elif mutation == 'different_point':
        spatial['candidates'][0]['global_column'] = 761
    else:
        report['spatial_recipe']['changed'] = True
    with pytest.raises(ValueError):
        m.validate_spatial_crossbinding(spatial, report, ref)


def test_asserted_pass_is_not_a_request_parameter(tmp_path):
    request = {'kind': 'cfs_gefs_compatibility_diagnostic_request', 'schema_version': 1,
               **{k: {} for k in m.REQUISITES}, 'historical_eligibility': 'PASS'}
    p = Path(write(tmp_path, 'request.json', request)['path'])
    with pytest.raises(ValueError, match='asserted PASS'):
        m.assess(p)


def test_bound_source_changes_are_rejected(tmp_path):
    ref = write(tmp_path, 'source.json', {'physical': 'original'})
    Path(ref['path']).write_text('{"physical":"changed"}')
    with pytest.raises(ValueError, match='changed'):
        m.readiness.verify_reference(ref)


def test_decimal_integration_uses_original_rate_strings():
    result = m.decimal_total(['0.000002', '0.000001', '0', '0.000003'], multiplier=21600)
    assert str(result) == '0.129600'
