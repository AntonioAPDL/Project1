#!/usr/bin/env python3
"""Register the 51-origin calibration DATA release without fitting any model.

The existing 28-origin and common-1993 releases are immutable parents. New
views reference those bytes and add only the 23 missing forecast origins.
Verification is a separately named output and is excluded from fit resolution.
"""
from __future__ import annotations

import argparse
import copy
import fcntl
import hashlib
import json
import math
import os
import shutil
import tempfile
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from origin_bundle_history import PRIMARY_POLICY, coverage, read_origin_history
from prepare_origin_input_bundles import (
    checked_stage_files, expected_dates, expected_operational_versions,
    independently_check_native_daily, qualify_nwm_stage,
    validate_covariate_members, validate_member_matrix,
)

RUNTIME = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
FORECAST_NAMES = (
    'inputs/glofas_members.csv', 'inputs/nws_members.csv',
    'inputs/covariates_forecast_members.csv', 'inputs/covariates_forecast_mean.csv',
)
VERIFICATION_NAME = 'verification/usgs_daily.csv'
HISTORY_COLUMNS = ('usgs_cms', 'glofas_cms', 'nws_cms', 'ppt_mm', 'soil_m3_m3')
EXPECTED_ROLES = {'calibration': 21, 'separation': 3, 'assessment': 23, 'illustration': 4}


def read_json(path):
    return json.loads(Path(path).read_text())


def identity(path):
    path = Path(path).resolve(strict=True)
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''):
            digest.update(chunk)
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': digest.hexdigest()}


def require_identity(record, label='source'):
    path = Path(record['path'])
    expected = {key: record[key] for key in ('path', 'bytes', 'sha256')}
    if not path.is_absolute() or path.is_symlink() or identity(path) != expected:
        raise ValueError(f'{label} identity changed or is not an absolute regular file')
    return path


def atomic_json(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + '\n')
    os.replace(temporary, path)


def declared_origins():
    regular = [(date(2021, 1, 23) + timedelta(days=15*k)).isoformat() for k in range(47)]
    cases = {'2021-01-23', '2021-11-12', '2021-12-21', '2022-05-11', '2022-12-25'}
    rows = []
    for origin in sorted(set(regular) | cases):
        role = ('illustration' if origin not in regular else
                'calibration' if origin <= '2021-11-19' else
                'assessment' if origin >= '2022-01-18' else 'separation')
        rows.append({'date': origin, 'role': role, 'regular_grid': origin in regular,
                     'original_case': origin in cases})
    return rows


def load_configuration(path, *, verify_sources=True):
    cfg = read_json(path)
    if (cfg.get('kind') != 'calibration_input_preparation'
            or cfg.get('common_start') != '1993-01-01'
            or any(cfg.get('permissions', {}).get(k) is not False
                   for k in ('model_fitting', 'reference_replacement', 'article_changes'))):
        raise ValueError('Expected a data-only common-1993 calibration configuration')
    actual = [{k: row.get(k) for k in ('date', 'role', 'regular_grid', 'original_case')}
              for row in cfg['origins']]
    if actual != declared_origins() or Counter(r['role'] for r in actual) != EXPECTED_ROLES:
        raise ValueError('Origin dates, ordering, calendar roles or grid differ from the declared design')
    root = Path(cfg['output_root']).resolve()
    relative = root.relative_to(RUNTIME)
    if (relative.parts[:1] != ('calibration_preparation_20261207_r01',)
            or relative.parts[1:] != ('inputs',)):
        raise ValueError('Refusing output outside the new calibration input campaign')
    limits = cfg['resource_limits']
    if (limits['minimum_free_bytes'] < 20 * 1024**3 or limits['workers_max'] > 16
            or limits['gefs_payload_bytes_cumulative_cap'] > 40_000_000_000):
        raise ValueError('Resource limits exceed the authorized preparation scope')
    if verify_sources:
        for key in ('parent_common_history_configuration', 'parent_common_history_release',
                    'parent_catalogue', 'parent_history_manifest', 'parent_nwm_manifest', 'nwm_archive'):
            require_identity(cfg[key], key)
        for record in cfg['frozen_helpers']:
            require_identity(record, 'frozen helper')
    return cfg


def validate_history(frame, origin, start='1993-01-01'):
    expected = pd.date_range(start, origin).strftime('%Y-%m-%d').tolist()
    if frame['date'].tolist() != expected:
        raise ValueError('History has wrong start/end, missing/duplicate dates or future rows')
    values = frame[list(HISTORY_COLUMNS)].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any() or (values[:, 4] > 1).any():
        raise ValueError('Nonfinite, negative or out-of-bounds physical history')
    for column in HISTORY_COLUMNS:
        if frame[f'{column}_source_id'].isna().any():
            raise ValueError('History lacks source lineage')
    for column in HISTORY_COLUMNS[:3]:
        if not np.allclose(frame[f'{column}_log1p'], np.log1p(frame[column]), atol=1e-12, rtol=1e-12):
            raise ValueError('Historical log1p storage disagrees with physical values')
    return {'rows': len(frame), 'start': start, 'end': origin, 'physical_values_valid': True}


def validate_forecast_means(means, members, origin):
    validate_covariate_members(members, origin)
    if means['date'].tolist() != expected_dates(origin, 28):
        raise ValueError('Mean forecast date coverage differs')
    target = np.asarray([[math.fsum(group[col])/31 for col in ('precip_mm', 'soil_m3_m3')]
                         for _, group in members.groupby('target_date', sort=True)])
    actual = means[['ppt_mm', 'soil_m3_m3']].to_numpy(dtype=float)
    if not np.allclose(actual, target, atol=1e-12, rtol=1e-12):
        raise ValueError('Mean forecast differs from all31 physical member means')
    return {'days': 28, 'members': 31, 'summary': 'arithmetic_mean_on_physical_scale'}


def register_history(cfg, output, config_path):
    """Fresh origin metadata references unchanged qualified source components."""
    path = output / 'history_registration.json'
    parent = read_json(require_identity(cfg['parent_history_manifest']))
    if parent.get('selected_history_policy') != PRIMARY_POLICY:
        raise ValueError('Parent history policy differs')
    components = parent['components']
    frames = {key: pd.read_csv(require_identity(value, f'historical component {key}'))
              for key, value in components.items()}
    result = copy.deepcopy(parent)
    result.update(data_start=cfg['common_start'], origins={},
                  parent_registration=cfg['parent_history_manifest'],
                  registration_configuration=identity(config_path))
    # Old reference audit is preserved in its parent, not replicated as study data.
    result.pop('original_reference_audit', None)
    for item in cfg['origins']:
        origin = item['date']
        nw = '20' if origin < '2021-04-20' else '21'
        gl = 'glofas_v21' if origin < '2021-05-26' else 'glofas_v31'
        nwm = f'nwm_{PRIMARY_POLICY}_v{nw}'
        checks = {name: coverage(frames[key], cfg['common_start'], origin)
                  for name, key in [('gauge', 'gauge'), ('glofas', gl), ('nwm', nwm),
                                    ('ppt', 'ppt'), ('soil', 'soil')]}
        if not all(v['complete'] for v in checks.values()):
            raise ValueError(f'Incomplete common1993 history at {origin}: {checks}')
        result['origins'][origin] = {
            'origin': origin, 'historical_end_date': origin, 'glofas_component': gl,
            'gauge_component': 'gauge', 'covariate_components': ['ppt', 'soil'],
            'policies': {PRIMARY_POLICY: {'nwm_component': nwm,
                'coverage': {cfg['common_start']: checks}, 'complete_since_2010': True,
                'complete_since_requested_start': True}},
            'verification': {'component': 'gauge_verification',
                'start_date': expected_dates(origin, 28)[0], 'end_date': expected_dates(origin, 28)[-1]},
        }
    if path.exists():
        if read_json(path) != result:
            raise ValueError('Existing history registration differs')
    else:
        atomic_json(path, result)
    return path


def verification_view(cfg, origin, destination, history_manifest):
    component = read_json(history_manifest)['components']['gauge_verification']
    obs = pd.read_csv(require_identity(component, 'gauge verification'))
    obs = obs.loc[obs['date'].isin(expected_dates(origin, 28)), ['date', 'value']].rename(
        columns={'value': 'discharge_cms'})
    if (obs['date'].tolist() != expected_dates(origin, 28)
            or not np.isfinite(obs['discharge_cms']).all() or (obs['discharge_cms'] < 0).any()):
        raise ValueError('Incomplete or nonphysical verification observations')
    obs.to_csv(destination, index=False)


def create_origin(cfg, config_path, item, history_manifest, output):
    temporary = None
    if not (output / f"origin={item['date']}").exists():
        if shutil.disk_usage(output).free < cfg['resource_limits']['minimum_free_bytes'] + 16 * 1024**2:
            raise RuntimeError('Free disk reserve would be threatened by a new origin view')
        temporary = Path(tempfile.mkdtemp(prefix=f".origin={item['date']}.", dir=output))
    try:
        return _create_origin(cfg, config_path, item, history_manifest, output, temporary)
    finally:
        if temporary is not None and temporary.exists():
            # This private unpublished staging directory was created by this call only.
            shutil.rmtree(temporary)


def _create_origin(cfg, config_path, item, history_manifest, output, temporary):
    origin = item['date']
    final = output / f'origin={origin}'
    if final.exists():
        manifest = read_json(final / 'manifest.json')
        if manifest['configuration'] != identity(config_path) or manifest['study_role'] != item:
            raise ValueError('Existing origin belongs to a different configuration')
        verify_view(manifest)
        return {'origin': origin, 'role': item['role'], 'start': cfg['common_start'],
                'rows': manifest['rows'], 'manifest': identity(final / 'manifest.json')}
    parent_records = {x['origin']: x for x in read_json(cfg['parent_catalogue']['path'])['origins']}
    if origin in parent_records:
        parent_manifest_path = require_identity(parent_records[origin]['manifest'], 'parent origin manifest')
        parent = read_json(parent_manifest_path)
        history_record = parent['history_file']
        frame = pd.read_csv(require_identity(history_record, 'parent1993 history'))
        refs = parent['forecast_and_verification_inputs']
        for record in refs.values():
            require_identity(record, 'parent forecast/verification')
        source = {'parent_common1993_manifest': identity(parent_manifest_path),
                  'existing_qualified_origin': True}
        # Independently compare all historical columns with the current primary source rule.
        current = read_origin_history(history_manifest, origin, policy=PRIMARY_POLICY,
                                      data_start=cfg['common_start'])
        if not frame['date'].equals(current['date']) or not np.allclose(
                frame[list(HISTORY_COLUMNS)], current[list(HISTORY_COLUMNS)], atol=1e-12, rtol=1e-12):
            raise ValueError('Preserved1993 history differs from registered components')
    else:
        frame = read_origin_history(history_manifest, origin, policy=PRIMARY_POLICY,
                                    data_start=cfg['common_start'])
        frame.to_csv(temporary / 'history.csv', index=False)
        history_record = identity(temporary / 'history.csv')
        history_record['path'] = str(final / 'history.csv')
        nwm_root = output / 'nwm_additional'
        nwm_meta = read_json(nwm_root / 'manifest.json')
        qualify_nwm_stage(nwm_meta, origin)
        nwm_file = nwm_root / f'origin={origin}/nws_members.csv'
        if identity(nwm_file)['sha256'] != nwm_meta['origins'][origin]['output_sha256']['nws_members.csv']:
            raise ValueError('Additional NWM forecast matrix differs from its extracted-stage identity')
        gf_folder, gf_meta = checked_stage_files(output / 'origin_input_bundles_gefs_15day',
            origin, ['daily_members.csv', 'native_points.csv'])
        members = pd.read_csv(gf_folder / 'daily_members.csv')
        native_check = independently_check_native_daily(
            pd.read_csv(gf_folder / 'native_points.csv'), members, origin)
        means = members.groupby('target_date', sort=True)[['precip_mm', 'soil_m3_m3']].mean().reset_index().rename(
            columns={'target_date': 'date', 'precip_mm': 'ppt_mm'})
        validate_forecast_means(means, members, origin)
        means.to_csv(temporary / 'covariates_forecast_mean.csv', index=False)
        verification_view(cfg, origin, temporary / 'usgs_daily.csv', history_manifest)
        refs = {
            'inputs/glofas_members.csv': identity(Path(cfg['glofas_root']) / f'issue_date={origin}/glofas_members.csv'),
            'inputs/nws_members.csv': identity(nwm_file),
            'inputs/covariates_forecast_members.csv': identity(gf_folder / 'daily_members.csv'),
            'inputs/covariates_forecast_mean.csv': identity(temporary / 'covariates_forecast_mean.csv'),
            VERIFICATION_NAME: identity(temporary / 'usgs_daily.csv'),
        }
        for key, filename in [('inputs/covariates_forecast_mean.csv', 'covariates_forecast_mean.csv'),
                              (VERIFICATION_NAME, 'usgs_daily.csv')]:
            refs[key]['path'] = str(final / filename)
        source = {'existing_qualified_origin': False, 'nwm_manifest': identity(nwm_root / 'manifest.json'),
                  'gefs_manifest': identity(gf_folder / 'manifest.json'),
                  'independent_native_daily_check': native_check}
    history_check = validate_history(frame, origin, cfg['common_start'])
    manifest = {'schema_version': 1, 'kind': 'common_1993_model_input_view',
        'origin': origin, 'study_role': item, 'status': 'data_qualified',
        'start': cfg['common_start'], 'end': origin, 'rows': len(frame),
        'history_file': history_record, 'history_source': identity(history_manifest),
        'configuration': identity(config_path), 'forecast_and_verification_inputs': refs,
        'historical_units': dict(zip(HISTORY_COLUMNS, ['m3/s', 'm3/s', 'm3/s', 'mm/day', 'm3/m3'])),
        'log1p_storage_columns': [c + '_log1p' for c in HISTORY_COLUMNS[:3]],
        'operational_version_labels': expected_operational_versions(origin),
        'qualification_limits': cfg['qualification_limits'], 'provenance': source,
        'history_checks': history_check, 'model_fitting_authorized': False,
        'reference_replacement_authorized': False, 'article_changes': False}
    # Validate the saved paths before committing by substituting their private staging prefix.
    staged = copy.deepcopy(manifest)
    for record in [staged['history_file'], *staged['forecast_and_verification_inputs'].values()]:
        if Path(record['path']).parent == final:
            record['path'] = str(temporary / Path(record['path']).name)
    verify_view(staged)
    atomic_json(temporary / 'manifest.json', manifest)
    os.replace(temporary, final)
    verify_view(manifest)
    return {'origin': origin, 'role': item['role'], 'start': cfg['common_start'],
            'rows': len(frame), 'manifest': identity(final / 'manifest.json')}


def verify_view(manifest, *, include_verification=True):
    if (manifest.get('kind') != 'common_1993_model_input_view'
            or manifest.get('status') != 'data_qualified'
            or manifest.get('start') != '1993-01-01'
            or manifest.get('end') != manifest.get('origin')
            or manifest.get('model_fitting_authorized') is not False
            or manifest.get('reference_replacement_authorized') is not False):
        raise ValueError('Unsupported or executable model input view')
    origin = manifest['origin']
    declared = {row['date']: row for row in declared_origins()}
    if origin not in declared or any(manifest.get('study_role', {}).get(key) != value
                                      for key, value in declared[origin].items()):
        raise ValueError('View date and study role differ from the frozen calendar')
    history = pd.read_csv(require_identity(manifest['history_file'], 'history'))
    validate_history(history, origin)
    if manifest.get('rows') != len(history):
        raise ValueError('Declared history length differs from the saved file')
    refs = manifest['forecast_and_verification_inputs']
    if set(refs) != set(FORECAST_NAMES) | {VERIFICATION_NAME}:
        raise ValueError('Forecast and verification roles differ from contract')
    frames = {name: pd.read_csv(require_identity(refs[name], name)) for name in FORECAST_NAMES}
    validate_member_matrix(frames['inputs/glofas_members.csv'], origin, 28, 51)
    validate_member_matrix(frames['inputs/nws_members.csv'], origin, 8, 7)
    validate_forecast_means(frames['inputs/covariates_forecast_mean.csv'],
                            frames['inputs/covariates_forecast_members.csv'], origin)
    if include_verification:
        obs = pd.read_csv(require_identity(refs[VERIFICATION_NAME], 'verification'))
        if (obs['date'].tolist() != expected_dates(origin, 28)
                or not np.isfinite(obs['discharge_cms']).all() or (obs['discharge_cms'] < 0).any()):
            raise ValueError('Invalid verification observations')
    return {'origin': origin, 'history_rows': len(history), 'forecast_inputs_checked': 4,
            'verification_checked': include_verification}


def resolve_calibration_origin(catalogue, origin, *, include_verification=False, required_role=None):
    """Resolve only the chosen view; fitting has no verification-file read dependency."""
    cat = read_json(catalogue)
    if (cat.get('kind') != 'calibration_common1993_inputs'
            or cat.get('status') != 'complete_data_preparation' or cat.get('common_start') != '1993-01-01'
            or cat.get('origin_count') != 51 or len(cat.get('origins', [])) != 51
            or Counter(r['role'] for r in cat['origins']) != EXPECTED_ROLES
            or cat.get('model_fitting_executed') is not False):
        raise ValueError('Expected the qualified51 common1993 catalogue')
    expected_roles = [(row['date'], row['role']) for row in declared_origins()]
    if [(row['origin'], row['role']) for row in cat['origins']] != expected_roles:
        raise ValueError('Catalogue calendar roles differ from the frozen date-role mapping')
    matches = [record for record in cat['origins'] if record['origin'] == origin]
    if len(matches) != 1:
        raise ValueError('Origin is absent or duplicated')
    record = matches[0]
    if required_role is not None and record['role'] != required_role:
        raise ValueError('Origin has the wrong study role')
    manifest_path = require_identity(record['manifest'], 'registered origin')
    manifest = read_json(manifest_path)
    if manifest['origin'] != origin or manifest['study_role']['role'] != record['role']:
        raise ValueError('Catalogue/view identity or role mismatch')
    verify_view(manifest, include_verification=include_verification)
    return {'origin': origin, 'role': record['role'], 'manifest': identity(manifest_path),
            'history_file': manifest['history_file'],
            'forecast_inputs': {name: manifest['forecast_and_verification_inputs'][name] for name in FORECAST_NAMES},
            'verification': manifest['forecast_and_verification_inputs'][VERIFICATION_NAME] if include_verification else None,
            'qualification_limits': manifest['qualification_limits'],
            'model_fitting_authorized': False}


def read_calibration_origin(catalogue, origin, *, include_verification=False, required_role=None):
    resolved = resolve_calibration_origin(catalogue, origin, include_verification=include_verification,
                                         required_role=required_role)
    resolved['history'] = pd.read_csv(resolved['history_file']['path'])
    resolved['forecasts'] = {name: pd.read_csv(record['path'])
                             for name, record in resolved['forecast_inputs'].items()}
    if include_verification:
        resolved['verification_frame'] = pd.read_csv(resolved['verification']['path'])
    return resolved


def verify_catalogue(catalogue):
    cat = read_json(catalogue)
    if (cat.get('origin_count') != 51 or len(cat.get('origins', [])) != 51
            or Counter(r['role'] for r in cat['origins']) != EXPECTED_ROLES
            or [(r['origin'], r['role']) for r in cat['origins']]
                != [(r['date'], r['role']) for r in declared_origins()]):
        raise ValueError('Incomplete catalogue/calendar roles')
    for record in cat['origins']:
        resolve_calibration_origin(catalogue, record['origin'], include_verification=True,
                                   required_role=record['role'])
    return {'status': 'pass', 'origins': 51, 'roles': EXPECTED_ROLES,
            'common_start': '1993-01-01', 'model_fitting_executed': False}


def assemble(config_path):
    cfg = load_configuration(config_path)
    output = Path(cfg['output_root'])
    output.mkdir(parents=True, exist_ok=True)
    with (output / 'assembly.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError('Another assembler owns this input campaign') from exc
        return _assemble(config_path, cfg, output)


def _assemble(config_path, cfg, output):
    if (output / 'catalogue.json').exists():
        cat = read_json(output / 'catalogue.json')
        if cat['configuration'] != identity(config_path):
            raise ValueError('Completed release configuration differs')
        return verify_catalogue(output / 'catalogue.json')
    history_manifest = register_history(cfg, output, config_path)
    rows, failures = [], []
    for item in cfg['origins']:
        try:
            rows.append(create_origin(cfg, config_path, item, history_manifest, output))
        except (FileNotFoundError, KeyError, ValueError, RuntimeError) as exc:
            failures.append({'origin': item['date'], 'reason': f'{type(exc).__name__}: {exc}'})
    summary = {'qualified': len(rows), 'expected': 51, 'complete': False,
               'phase': 'origins_pending' if failures else 'origins_qualified_awaiting_final_verification',
               'failures': failures, 'configuration': identity(config_path), 'model_fitting_executed': False}
    atomic_json(output / 'assembly_status.json', summary)
    if failures:
        return summary
    # Recheck immutable parents and helpers after the complete preparation.
    load_configuration(config_path)
    cat = {'schema_version': 1, 'kind': 'calibration_common1993_inputs',
        'status': 'complete_data_preparation', 'created_utc': datetime.now(timezone.utc).isoformat(),
        'origin_count': 51, 'common_start': cfg['common_start'], 'origins': rows,
        'roles': EXPECTED_ROLES, 'configuration': identity(config_path),
        'history_registration': identity(history_manifest), 'preparation_script': identity(__file__),
        'parent_catalogue': cfg['parent_catalogue'], 'qualification_limits': cfg['qualification_limits'],
        'model_fitting_executed': False, 'reference_results_changed': False, 'article_changes': False}
    candidate = output / '.catalogue.candidate.json'
    atomic_json(candidate, cat)
    try:
        verification = verify_catalogue(candidate)
        load_configuration(config_path)
        os.replace(candidate, output / 'catalogue.json')
    except BaseException as exc:
        summary.update(phase='final_verification_failed', failures=[{
            'phase': 'saved_catalogue_verification', 'reason': f'{type(exc).__name__}: {exc}'}])
        atomic_json(output / 'assembly_status.json', summary)
        raise
    summary.update(complete=True, phase='complete_data_preparation', verification=verification)
    atomic_json(output / 'assembly_status.json', summary)
    return verification


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for cmd in ('register', 'assemble'):
        p = sub.add_parser(cmd); p.add_argument('--config', type=Path, required=True)
    p = sub.add_parser('verify'); p.add_argument('--catalogue', type=Path, required=True)
    p = sub.add_parser('resolve'); p.add_argument('--catalogue', type=Path, required=True)
    p.add_argument('--origin', required=True); p.add_argument('--role', choices=EXPECTED_ROLES)
    p.add_argument('--include-verification', action='store_true')
    args = parser.parse_args()
    if args.command == 'register':
        cfg = load_configuration(args.config); output = Path(cfg['output_root']); output.mkdir(parents=True, exist_ok=True)
        result = {'history_registration': str(register_history(cfg, output, args.config)), 'model_fitting_executed': False}
    elif args.command == 'assemble':
        result = assemble(args.config)
    elif args.command == 'verify':
        result = verify_catalogue(args.catalogue)
    else:
        result = resolve_calibration_origin(args.catalogue, args.origin,
            include_verification=args.include_verification, required_role=args.role)
    print(json.dumps(result, indent=2, sort_keys=True))
    if result.get('complete') is False:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
