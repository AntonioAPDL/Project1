"""Scientific/data contracts for the new51 common1993 input release."""
import copy
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('calibration_inputs', ROOT / 'scripts/prepare_calibration_inputs.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def physical_history(origin):
    dates = pd.date_range('1993-01-01', origin).strftime('%Y-%m-%d').tolist()
    result = pd.DataFrame({'date': dates})
    for i, name in enumerate(mod.HISTORY_COLUMNS):
        result[name] = 0.2 if name == 'soil_m3_m3' else float(i + 1)
        result[name + '_source_id'] = 'qualified_fixture_source'
    for name in mod.HISTORY_COLUMNS[:3]:
        result[name + '_log1p'] = np.log1p(result[name])
    return result


@pytest.fixture
def view(tmp_path):
    origin = '2021-01-23'
    dates = mod.expected_dates(origin, 28)
    history = physical_history(origin)
    history.to_csv(tmp_path / 'history.csv', index=False)
    forecast_files = {}
    for name, days, first, count in [('glofas', 28, 0, 51), ('nws', 8, 1, 7)]:
        frame = pd.DataFrame({'target_date': dates[:days]})
        for member in range(first, first+count):
            frame[f'member_{member:02d}'] = member + 0.5
        path = tmp_path / f'{name}.csv'; frame.to_csv(path, index=False)
        forecast_files[f'inputs/{name}_members.csv'] = mod.identity(path)
    records = []
    for day, target in enumerate(dates, 1):
        for member in range(31):
            records.append({'origin': origin, 'target_date': target, 'forecast_day': day,
                'member': member, 'precip_mm': float(member), 'soil_m3_m3': member/100,
                'interval_start_utc': target+'T00:00:00Z',
                'interval_end_utc': (pd.Timestamp(target)+pd.Timedelta(days=1)).strftime('%Y-%m-%dT00:00:00Z'),
                'native_precip_intervals': 4, 'native_soil_samples': 4,
                'soil_daily_statistic': 'six_hour_right_endpoint_mean',
                'time_contract': 'gefs_point_daily_v2_calendar_start_utc_common_6h'})
    members = pd.DataFrame(records)
    means = pd.DataFrame({'date': dates, 'ppt_mm': 15., 'soil_m3_m3': .15})
    members.to_csv(tmp_path/'members.csv', index=False); means.to_csv(tmp_path/'means.csv', index=False)
    forecast_files['inputs/covariates_forecast_members.csv'] = mod.identity(tmp_path/'members.csv')
    forecast_files['inputs/covariates_forecast_mean.csv'] = mod.identity(tmp_path/'means.csv')
    pd.DataFrame({'date': dates, 'discharge_cms': 2.}).to_csv(tmp_path/'verification.csv', index=False)
    forecast_files[mod.VERIFICATION_NAME] = mod.identity(tmp_path/'verification.csv')
    role = mod.declared_origins()[0]
    manifest = {'schema_version': 1, 'kind': 'common_1993_model_input_view', 'status': 'data_qualified',
        'origin': origin, 'start': '1993-01-01', 'end': origin, 'rows': len(history),
        'study_role': role, 'history_file': mod.identity(tmp_path/'history.csv'),
        'forecast_and_verification_inputs': forecast_files, 'qualification_limits': {'vintages': 'not_certified'},
        'model_fitting_authorized': False, 'reference_replacement_authorized': False}
    mod.atomic_json(tmp_path/'manifest.json', manifest)
    catalogue = {'schema_version': 1, 'kind': 'calibration_common1993_inputs',
        'status': 'complete_data_preparation', 'common_start': '1993-01-01', 'origin_count': 51,
        'model_fitting_executed': False,
        'origins': [{'origin': row['date'], 'role': row['role'], 'manifest': mod.identity(tmp_path/'manifest.json')}
                    for row in mod.declared_origins()]}
    mod.atomic_json(tmp_path/'catalogue.json', catalogue)
    return {'root': tmp_path, 'origin': origin, 'history': history, 'members': members,
            'means': means, 'manifest': manifest, 'catalogue': tmp_path/'catalogue.json'}


def test_declared_grid_roles_and_original_case_deduplication():
    rows = mod.declared_origins()
    assert len(rows) == 51
    assert mod.Counter(row['role'] for row in rows) == mod.EXPECTED_ROLES
    regular = [pd.Timestamp(row['date']) for row in rows if row['regular_grid']]
    assert len(regular) == 47 and all((b-a).days == 15 for a, b in zip(regular, regular[1:]))
    assert [r['date'] for r in rows if r['role'] == 'separation'] == ['2021-12-04', '2021-12-19', '2022-01-03']
    assert sum(r['original_case'] for r in rows) == 5


def test_history_enforces_common_start_not_parent2010(view):
    history = view['history']
    with pytest.raises(ValueError, match='wrong start/end'):
        mod.validate_history(history.loc[history['date'] >= '2010-01-01'], view['origin'])


@pytest.mark.parametrize('mutation', ['future', 'duplicate', 'negative', 'soil', 'transform', 'lineage'])
def test_history_rejects_scientific_failures(view, mutation):
    frame = view['history'].copy()
    if mutation == 'future': frame.loc[len(frame)] = frame.iloc[-1]; frame.loc[len(frame)-1, 'date'] = '2021-01-24'
    elif mutation == 'duplicate': frame.loc[1, 'date'] = frame.loc[0, 'date']
    elif mutation == 'negative': frame.loc[0, 'usgs_cms'] = -1
    elif mutation == 'soil': frame.loc[0, 'soil_m3_m3'] = 1.1
    elif mutation == 'transform': frame.loc[0, 'usgs_cms_log1p'] = 7
    else: frame.loc[0, 'ppt_mm_source_id'] = None
    with pytest.raises(ValueError): mod.validate_history(frame, view['origin'])


def test_all31_member_physical_means_are_required(view):
    check = mod.validate_forecast_means(view['means'], view['members'], view['origin'])
    assert check['summary'] == 'arithmetic_mean_on_physical_scale'
    wrong = view['means'].copy(); wrong.loc[0, 'ppt_mm'] += .01
    with pytest.raises(ValueError, match='differs from all31'):
        mod.validate_forecast_means(wrong, view['members'], view['origin'])
    with pytest.raises(ValueError, match='duplicate|Invalid'):
        mod.validate_forecast_means(view['means'], view['members'].iloc[1:], view['origin'])


def test_forecast_date_is_interval_start_after_cutoff(view):
    wrong = view['means'].copy()
    wrong.loc[0, 'date'] = view['origin']
    with pytest.raises(ValueError, match='date coverage'):
        mod.validate_forecast_means(wrong, view['members'], view['origin'])


def test_incomplete_catalogue_cannot_claim_a51_release(view):
    cat = mod.read_json(view['catalogue']); cat['origins'] = cat['origins'][:1]
    mod.atomic_json(view['catalogue'], cat)
    with pytest.raises(ValueError, match='qualified51'):
        mod.resolve_calibration_origin(view['catalogue'], view['origin'])


def test_fit_resolver_never_reads_or_requires_verification(view):
    # Even complete absence of verification cannot make fitting use later outcomes.
    (view['root']/'verification.csv').unlink()
    resolved = mod.resolve_calibration_origin(view['catalogue'], view['origin'], required_role='calibration')
    assert resolved['verification'] is None and set(resolved['forecast_inputs']) == set(mod.FORECAST_NAMES)
    with pytest.raises(FileNotFoundError):
        mod.resolve_calibration_origin(view['catalogue'], view['origin'], include_verification=True)


def test_wrong_role_and_mutated_forecasts_are_rejected(view):
    with pytest.raises(ValueError, match='wrong study role'):
        mod.resolve_calibration_origin(view['catalogue'], view['origin'], required_role='assessment')
    with (view['root']/'means.csv').open('a') as handle: handle.write('\n')
    with pytest.raises(ValueError, match='identity changed'):
        mod.resolve_calibration_origin(view['catalogue'], view['origin'])


@pytest.mark.parametrize('reader', ['resolve', 'verify'])
def test_paired_calendar_role_swap_cannot_hide_behind_matching_counts(view, reader):
    cat = mod.read_json(view['catalogue'])
    assessment = next(row for row in cat['origins'] if row['role'] == 'assessment')
    cat['origins'][0]['role'], assessment['role'] = 'assessment', 'calibration'
    # Forge a matching selected-view role too; the frozen mapping must still reject it.
    manifest = copy.deepcopy(view['manifest']); manifest['study_role']['role'] = 'assessment'
    mod.atomic_json(view['root']/'manifest.json', manifest)
    cat['origins'][0]['manifest'] = mod.identity(view['root']/'manifest.json')
    mod.atomic_json(view['catalogue'], cat)
    assert mod.Counter(row['role'] for row in cat['origins']) == mod.EXPECTED_ROLES
    with pytest.raises(ValueError, match='calendar roles'):
        if reader == 'resolve': mod.resolve_calibration_origin(view['catalogue'], view['origin'])
        else: mod.verify_catalogue(view['catalogue'])


def test_view_role_must_match_its_date_without_catalogue(view):
    manifest = copy.deepcopy(view['manifest']); manifest['study_role']['role'] = 'assessment'
    with pytest.raises(ValueError, match='frozen calendar'): mod.verify_view(manifest)


def test_metadata_cannot_mask_incomplete_history(view):
    manifest = copy.deepcopy(view['manifest']); manifest['rows'] -= 1
    with pytest.raises(ValueError, match='Declared history length'):
        mod.verify_view(manifest)


def test_verified_release_is_data_only_and_full_forecasts(view):
    checked = mod.verify_view(view['manifest'])
    assert checked['verification_checked'] and checked['forecast_inputs_checked'] == 4
    manifest = copy.deepcopy(view['manifest']); manifest['model_fitting_authorized'] = True
    with pytest.raises(ValueError, match='Unsupported or executable'):
        mod.verify_view(manifest)


def test_configuration_rejects_changed_grid_and_fit_permission(tmp_path, monkeypatch):
    cfg = json.loads((ROOT/'config/calibration_input_preparation_20261207.json').read_text())
    monkeypatch.setattr(mod, 'RUNTIME', tmp_path)
    cfg['output_root'] = str(tmp_path/'calibration_preparation_20261207_r01/inputs')
    path = tmp_path/'config.json'; mod.atomic_json(path, cfg)
    assert len(mod.load_configuration(path, verify_sources=False)['origins']) == 51
    cfg['permissions']['model_fitting'] = True; mod.atomic_json(path, cfg)
    with pytest.raises(ValueError, match='data-only'): mod.load_configuration(path, verify_sources=False)
    cfg['permissions']['model_fitting'] = False; cfg['origins'][0]['role'] = 'assessment'; mod.atomic_json(path, cfg)
    with pytest.raises(ValueError, match='calendar roles'): mod.load_configuration(path, verify_sources=False)


def test_new_view_preserves_free_space_and_removes_only_its_unpublished_stage(tmp_path, monkeypatch):
    from collections import namedtuple
    usage = namedtuple('usage', 'total used free')
    cfg = {'resource_limits': {'minimum_free_bytes': 20 * 1024**3}}
    item = {'date': '2021-02-07'}
    monkeypatch.setattr(mod.shutil, 'disk_usage', lambda _: usage(100, 99, 1))
    with pytest.raises(RuntimeError, match='Free disk reserve'):
        mod.create_origin(cfg, tmp_path/'configuration.json', item, tmp_path/'history.json', tmp_path)
    assert list(tmp_path.iterdir()) == []
    monkeypatch.setattr(mod.shutil, 'disk_usage', lambda _: usage(100 * 1024**3, 0, 100 * 1024**3))
    sentinel = tmp_path/'existing_reference.txt'; sentinel.write_text('preserved')
    def fail(*args): raise ValueError('simulated source qualification failure')
    monkeypatch.setattr(mod, '_create_origin', fail)
    with pytest.raises(ValueError, match='source qualification'):
        mod.create_origin(cfg, tmp_path/'configuration.json', item, tmp_path/'history.json', tmp_path)
    assert list(tmp_path.iterdir()) == [sentinel] and sentinel.read_text() == 'preserved'


def test_final_verification_failure_never_publishes_complete_catalogue(tmp_path, monkeypatch):
    cfg = json.loads((ROOT/'config/calibration_input_preparation_20261207.json').read_text())
    config_path = tmp_path/'configuration.json'; mod.atomic_json(config_path, cfg)
    history = tmp_path/'history_registration.json'; mod.atomic_json(history, {})
    monkeypatch.setattr(mod, 'register_history', lambda *_: history)
    monkeypatch.setattr(mod, 'load_configuration', lambda *_: cfg)
    monkeypatch.setattr(mod, 'create_origin', lambda _, __, item, *rest:
                        {'origin': item['date'], 'role': item['role'], 'rows': 10000})
    def rejected(candidate):
        assert candidate.name == '.catalogue.candidate.json'
        assert not (tmp_path/'catalogue.json').exists()
        status = mod.read_json(tmp_path/'assembly_status.json')
        assert status['qualified'] == 51 and status['complete'] is False
        raise ValueError('independent final read-back failed')
    monkeypatch.setattr(mod, 'verify_catalogue', rejected)
    with pytest.raises(ValueError, match='final read-back'):
        mod._assemble(config_path, cfg, tmp_path)
    assert not (tmp_path/'catalogue.json').exists()
    status = mod.read_json(tmp_path/'assembly_status.json')
    assert status['complete'] is False and status['phase'] == 'final_verification_failed'
