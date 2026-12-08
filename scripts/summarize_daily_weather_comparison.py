#!/usr/bin/env python3
"""Offline physical comparison of four declared UTC-day weather pairs.

Use extract-cache with pandas/pyarrow, then summarize with matplotlib. Imports
are lazy and neither mode authenticates, retrieves data or changes model inputs.
October cached values always remain provisional, regardless of value agreement.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

TARGETS = ('2020-10-03', '2020-10-22', '2021-01-01', '2021-01-02')
CACHED_TARGETS = TARGETS[:2]
FRESH_TARGETS = TARGETS[2:]
LEADS = (54, 60, 66, 72)
PINNED = {
    'inventory': 'baf160e61608351fa24b593bb098171f03a2bbeaab474c2d4f9f91e6c86586a2',
    'nldas': 'e1c5b3a3868f393def557b57d032b2c45043ad4ed3d8bcc85571d99fe2ce239c',
    'gefs': 'e44ed8d159177641b6b158c9df5e206595082014f4cd57413578c48d80687083',
    'nldas_review': 'c4bb1906787000c0e984e797487bd85f8198d94c2cbd5a08807bd337d1c04e21',
    'gefs_review': 'cf91b86592892c45e283539ad51d677615312ec70b9d9f052d203ecab1428e57',
}
TIME_CONTRACT = 'gefs_point_daily_v3_prior_day00_study_origin_utc_common_6h'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def same_content(path, expected):
    actual = identity(path)
    require(all(actual[key] == expected[key] for key in ('bytes', 'sha256')), 'Input identity changed: ' + str(path))
    return actual


def read_pinned(path, key):
    require(identity(path)['sha256'] == PINNED[key], 'Unrecognized trusted receipt: ' + str(path))
    return json.loads(Path(path).read_text())


def read_csv(path):
    with Path(path).open(newline='') as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows):
    require(bool(rows), 'Refusing an empty comparison output')
    with Path(path).open('x', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, value):
    with Path(path).open('x') as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write('\n')


def fresh_output(path):
    path = Path(path).resolve()
    require(any(part.endswith('_runtime') for part in path.parent.parts), 'Outputs must stay outside the repository in its runtime area')
    path.mkdir(parents=True, exist_ok=False)
    return path


def freeze_inputs(output, inputs):
    directory = output / 'inputs'
    directory.mkdir()
    source = Path(__file__).resolve()
    shutil.copyfile(source, output / source.name)
    rows = []
    for name, path in inputs.items():
        path = Path(path).resolve()
        destination = directory / name
        shutil.copyfile(path, destination)
        rows.append({'original': identity(path), 'frozen': identity(destination)})
    freeze = {'frozen_at_utc': datetime.now(timezone.utc).isoformat(),
              'source': identity(source), 'frozen_source': identity(output / source.name),
              'inputs': rows, 'network_requests': 0}
    write_json(output / 'before_run.json', freeze)
    return freeze


def verify_freeze(freeze):
    same_content(freeze['source']['path'], freeze['source'])
    same_content(freeze['frozen_source']['path'], freeze['frozen_source'])
    for row in freeze['inputs']:
        same_content(row['original']['path'], row['original'])
        same_content(row['frozen']['path'], row['frozen'])


def day_identity(target):
    day = datetime.strptime(target, '%Y-%m-%d').date()
    return {'target_date': target, 'weather_issue_date': (day - timedelta(days=2)).isoformat(),
            'interval_start_utc': target + 'T00:00:00Z',
            'interval_end_utc': (day + timedelta(days=1)).isoformat() + 'T00:00:00Z'}


def number(value, label, soil=False):
    result = float(value)
    require(math.isfinite(result) and result >= 0 and (not soil or result <= 1), 'Invalid physical value: ' + label)
    return result


def extract_cache(inventory_path, output_root):
    import pandas as pd
    inventory = read_pinned(inventory_path, 'inventory')
    require(len(inventory['samples']) == 2, 'Expected exactly two inventoried cache files')
    source_paths = {sample['cycle'] + '.parquet': Path(sample['path']) for sample in inventory['samples']}
    for sample in inventory['samples']:
        same_content(sample['path'], sample)
    output = fresh_output(output_root)
    freeze = freeze_inputs(output, {'inventory.json': inventory_path, **source_paths})
    all_members, means, checks = [], [], []
    for sample, target in zip(inventory['samples'], CACHED_TARGETS):
        expected = day_identity(target)
        require(sample['cycle'] == expected['weather_issue_date'].replace('-', '') + '_00', 'Cache cycle/target mapping differs from the frozen scope')
        frame = pd.read_parquet(output / 'inputs' / (sample['cycle'] + '.parquet'))
        chosen = frame.loc[(frame.variable.eq('APCP') | (frame.variable.eq('SOILW') & frame.level.eq('0-0.1 m below ground'))) & frame.lead_hours.isin(LEADS)].copy()
        require(len(chosen) == 248, 'Incomplete cached field count')
        require(not chosen.duplicated(['variable', 'member', 'lead_hours']).any(), 'Duplicate cached field/member/lead')
        require(chosen.grid_lat.eq(37).all() and chosen.grid_lon.eq(-122).all(), 'Cache cell changed')
        require(not chosen.used_fallback_point.any(), 'Cached neighboring-cell fallback is unqualified')
        require(chosen.error.fillna('').astype(str).str.len().eq(0).all(), 'Cache contains extraction errors')
        require(chosen['product'].eq('atmos.5').all() and chosen.source.eq('aws').all(), 'Cached source/product changed')
        init = pd.Timestamp(expected['weather_issue_date'] + 'T00:00:00Z')
        require(pd.to_datetime(chosen.init_time_utc, utc=True).eq(init).all(), 'Cached issue time changed')
        require(pd.to_datetime(chosen.valid_time_utc, utc=True).eq(init + pd.to_timedelta(chosen.lead_hours, unit='h')).all(), 'Cached native valid time changed')
        points = {}
        for row in chosen.to_dict('records'):
            variable = row['variable']
            require((variable == 'APCP' and row['level'] == 'surface' and row['units'] == 'kg m**-2')
                    or (variable == 'SOILW' and row['level'] == '0-0.1 m below ground' and row['units'] == 'Proportion'), 'Cached units/layer changed')
            points[(row['member'], variable, int(row['lead_hours']))] = number(row['value'], variable, variable == 'SOILW')
        expected_keys = {(member, variable, lead) for member in ['c00'] + [f'p{i:02d}' for i in range(1, 31)] for variable in ('APCP', 'SOILW') for lead in LEADS}
        require(set(points) == expected_keys, 'Cache does not contain all31 members and four endpoints')
        daily = []
        for member in range(31):
            code = 'c00' if member == 0 else f'p{member:02d}'
            daily.append({**expected, 'member': member,
                          'precip_mm': math.fsum(points[(code, 'APCP', lead)] for lead in LEADS),
                          'soil_m3_m3': math.fsum(points[(code, 'SOILW', lead)] for lead in LEADS) / 4,
                          'gefs_daily_native_qualified': False,
                          'evidence_class': 'provisional_cache_without_native_interval_provenance'})
        all_members.extend(daily)
        means.append({**expected, 'members': 31,
                      'ppt_mm': math.fsum(row['precip_mm'] for row in daily) / 31,
                      'soil_m3_m3': math.fsum(row['soil_m3_m3'] for row in daily) / 31,
                      'gefs_daily_native_qualified': False,
                      'evidence_class': 'provisional_cache_without_native_interval_provenance'})
        checks.append({'target_date': target, 'original_parquet': same_content(sample['path'], sample),
                       'all31_four_endpoints_two_fields': True, 'exact_cell_units_issue_validity': True,
                       'native_accumulation_bounds_verified': False, 'native_grid_version_verified': False})
    write_csv(output / 'daily_members.csv', all_members)
    write_csv(output / 'daily_means.csv', means)
    verify_freeze(freeze)
    result = {'kind': 'offline_provisional_october_gefs_daily_cache', 'complete': True,
              'source': identity(__file__), 'freeze': identity(output / 'before_run.json'),
              'checks': checks, 'daily_members': identity(output / 'daily_members.csv'),
              'daily_means': identity(output / 'daily_means.csv'), 'member_rows': 62,
              'network_requests': 0, 'native_accumulation_bounds_verified': False,
              'source_recipe_adopted': False, 'historical_publication_proven': False,
              'environment': {'python': platform.python_version(), 'pandas': pd.__version__}}
    write_json(output / 'receipt.json', result)
    return result


def load_nldas(root, review_path):
    receipt = read_pinned(root / 'receipt.json', 'nldas')
    review = read_pinned(review_path, 'nldas_review')
    require(receipt['complete'] and review['complete'] and review['original_capture_unchanged'], 'NLDAS qualification/review incomplete')
    require(review['native_files_checked'] == 112 and review['independent_assertions'] == 4406, 'Unexpected independent native review scope')
    require(Path(review['capture_path']).resolve() == root.resolve(), 'NLDAS review belongs to another capture')
    same_content(root / 'daily_nldas.csv', receipt['daily_csv'])
    require(len(receipt['records']) == 112, 'NLDAS field coverage incomplete')
    groups = {target: [] for target in TARGETS}
    for row in receipt['records']:
        require(row['target_day'] in groups and row['outcome'] == 'qualified', 'Unexpected/unqualified NLDAS field')
        same_content(row['subset_file'], row['body_identity'])
        field, numeric = row['field'], row['numeric']
        require(numeric['latitude'] == 37.0625 and numeric['longitude'] == -122.0625, 'NLDAS cell changed')
        require(numeric['native_units'] == 'kg m-2', 'NLDAS native units changed')
        require(numeric['native_grid_indices'] == [96, 23], 'NLDAS native cell indices changed')
        require(numeric['neighbor_mask'][0][1][1] is False, 'NLDAS selected point is masked')
        endpoint = datetime.fromisoformat(row['endpoint_utc'])
        expected_endpoint = datetime.fromisoformat(row['target_day'] + 'T00:00:00+00:00') + timedelta(hours=row['hour'])
        require(endpoint == expected_endpoint, 'NLDAS endpoint differs from its target hour')
        hours = (endpoint - datetime(1979, 1, 1, tzinfo=timezone.utc)).total_seconds() / 3600
        require(numeric['time_hours_since_1979'] == hours and numeric['time_bounds_hours'] == [hours - 1, hours], 'NLDAS native time/bounds mismatch')
        if field == 'Rainf':
            require(row['product'] == 'FORA' and numeric['cell_methods'] == 'time: sum'
                    and numeric['conversion'] == 'amount_identity_no_3600' and numeric['physical_units'] == 'mm', 'NLDAS precipitation definition changed')
            require(numeric['physical_value'] == numeric['native_value'], 'NLDAS precipitation amount conversion changed')
        else:
            require(field == 'SoilM_0_10cm' and row['product'] == 'NOAH'
                    and numeric['cell_methods'] == 'time: point' and numeric['native_layer_depth_m'] == [0, .1]
                    and numeric['conversion'] == 'divide_by_100' and numeric['physical_units'] == 'm3 m-3', 'NLDAS soil definition changed')
            require(numeric['physical_value'] == numeric['native_value'] / 100, 'NLDAS soil conversion changed')
        number(numeric['physical_value'], field, field != 'Rainf')
        groups[row['target_day']].append(row)
    daily = read_csv(root / 'daily_nldas.csv')
    require([row['target_day'] for row in daily] == list(TARGETS), 'NLDAS daily dates changed')
    for row in daily:
        items = groups[row['target_day']]
        rain = [item for item in items if item['field'] == 'Rainf']
        soil = [item for item in items if item['field'] == 'SoilM_0_10cm']
        require(sorted(item['hour'] for item in rain) == list(range(1, 25))
                and sorted(item['hour'] for item in soil) == [6, 12, 18, 24], 'NLDAS daily intervals incomplete/duplicated')
        require(math.isclose(math.fsum(item['numeric']['physical_value'] for item in rain), float(row['precipitation_mm']), rel_tol=1e-12, abs_tol=1e-12)
                and math.isclose(math.fsum(item['numeric']['physical_value'] for item in soil) / 4, float(row['soil_volumetric_fraction']), rel_tol=1e-12, abs_tol=1e-12), 'NLDAS daily arithmetic differs from native evidence')
        require(row['rain_hours'] == '24' and row['soil_snapshots'] == '4'
                and row['daily_extraction_qualified'] == 'True' and row['historical_publication_proven'] == 'False', 'NLDAS daily qualification changed')
    return {row['target_day']: row for row in daily}


def load_fresh_gefs(root, review_path):
    receipt = read_pinned(root / 'receipt.json', 'gefs')
    review = read_pinned(review_path, 'gefs_review')
    require(receipt['status'] == 'complete' and receipt['all31_means_qualified'], 'GEFS daily native qualification incomplete')
    require(review['input_receipt']['sha256'] == PINNED['gefs'] and review['native_rows_redecoded'] == 496
            and review['all_fields_and_native_point_values_reproduced'] and review['each_selected_range_is_exactly_one_encoded_GRIB_message'], 'GEFS native replay incomplete')
    for key, name in [('native_points', 'native_points.csv'), ('daily_members', 'daily_members.csv'), ('daily_means', 'daily_means.csv')]:
        same_content(root / name, receipt[key])
    native = read_csv(root / 'native_points.csv')
    expected = {(target, member, variable, lead) for target in FRESH_TARGETS for member in range(31) for variable in ('APCP', 'SOILW') for lead in LEADS}
    points = {}
    for row in native:
        target, member, lead, variable = row['target_date'], int(row['member']), int(row['lead_hours']), row['short_name']
        key = (target, member, variable, lead)
        require(key in expected and key not in points, 'GEFS daily native keys duplicated/unexpected')
        issue = day_identity(target)['weather_issue_date']
        require(row['weather_issue_date'] == issue and row['grib_data_date'] == issue.replace('-', '') and row['grib_data_time'] == '0'
                and int(row['grib_perturbation_number']) == member, 'GEFS initialization/member mismatch')
        valid = datetime.fromisoformat(issue) + timedelta(hours=lead)
        require(row['native_valid_date'] == valid.strftime('%Y%m%d') and int(row['native_valid_time']) == int(valid.strftime('%H%M')), 'GEFS native valid time mismatch')
        require(float(row['selected_cell_lat']) == 37 and float(row['selected_cell_lon_0_360']) == 238
                and row['native_point_mask_valid'] == 'True' and row['native_grid_points'] == '259920', 'GEFS fixed native point changed')
        require(row['time_contract'] == TIME_CONTRACT and int(row['end_step_hours']) == lead, 'GEFS time contract changed')
        if variable == 'APCP':
            require(row['units'] in ('kg m**-2', 'kg m-2', 'mm') and row['step_type'] == 'accum'
                    and int(row['start_step_hours']) == lead - 6 and row['grib_type_of_level'] == 'surface', 'GEFS precipitation interval/units changed')
        else:
            require(row['units'] in ('Proportion', 'm**3 m**-3', 'm3/m3') and row['step_type'] == 'instant'
                    and int(row['start_step_hours']) == lead and float(row['grib_top_depth_m']) == 0
                    and float(row['grib_bottom_depth_m']) == .1, 'GEFS soil interval/units/depth changed')
        points[key] = number(row['value'], variable, variable == 'SOILW')
    require(set(points) == expected and len(native) == 496, 'Incomplete all31 GEFS native series')
    members = read_csv(root / 'daily_members.csv')
    means = read_csv(root / 'daily_means.csv')
    require(len(members) == 62 and [row['target_date'] for row in means] == list(FRESH_TARGETS), 'GEFS daily outputs incomplete')
    for target in FRESH_TARGETS:
        day = [row for row in members if row['target_date'] == target]
        require(sorted(int(row['member']) for row in day) == list(range(31)), 'GEFS member coverage incomplete')
        for row in day:
            require(all(row[key] == value for key, value in day_identity(target).items())
                    and row['native_precip_intervals'] == '4' and row['native_soil_samples'] == '4'
                    and row['first_native_endpoint_hours'] == '54' and row['last_native_endpoint_hours'] == '72', 'GEFS member interval identity changed')
            member = int(row['member'])
            require(float(row['precip_mm']) == math.fsum(points[(target, member, 'APCP', lead)] for lead in LEADS)
                    and float(row['soil_m3_m3']) == math.fsum(points[(target, member, 'SOILW', lead)] for lead in LEADS) / 4, 'GEFS member-day arithmetic mismatch')
        mean = next(row for row in means if row['target_date'] == target)
        require(all(mean[key] == value for key, value in day_identity(target).items()), 'GEFS mean interval identity changed')
        require(mean['members'] == '31' and mean['all31_daily_native_qualified'] == 'True', 'GEFS daily mean qualification changed')
        require(float(mean['ppt_mm']) == math.fsum(float(row['precip_mm']) for row in day) / 31
                and float(mean['soil_m3_m3']) == math.fsum(float(row['soil_m3_m3']) for row in day) / 31, 'GEFS all31 mean arithmetic mismatch')
    return means, members


def plot_pairs(rows, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    blue, orange = '#1f5a85', '#b45119'
    fig, axes = plt.subplots(2, 1, figsize=(8.5, 6.2), sharex=True)
    for axis, nldas_key, gefs_key, label in [
        (axes[0], 'nldas_precip_mm', 'gefs_precip_mm', 'Daily precipitation (mm)'),
        (axes[1], 'nldas_soil_m3_m3', 'gefs_soil_m3_m3', '0–10 cm soil water (m³/m³)'),
    ]:
        for i, row in enumerate(rows):
            axis.plot(i - .07, row[nldas_key], marker='s', color=blue, markersize=6, linestyle='none')
            axis.plot(i + .07, row[gefs_key], marker='o', color=orange, markersize=7, linestyle='none',
                      markerfacecolor=orange if row['gefs_daily_native_qualified'] else 'white', markeredgewidth=1.5)
        axis.set_ylabel(label)
        axis.grid(axis='y', alpha=.22)
        axis.spines[['top', 'right']].set_visible(False)
        axis.set_ylim(bottom=-.03 if axis is axes[0] else 0)
    axes[0].set_ylim(-.25, max(row['nldas_precip_mm'] for row in rows) * 1.16 + .2)
    axes[0].annotate(f"{rows[-1]['nldas_precip_mm']:.3f} mm", xy=(2.93, rows[-1]['nldas_precip_mm']), xytext=(-8, 10), textcoords='offset points', ha='right', fontsize=9, color=blue)
    axes[0].annotate(f"{rows[-1]['gefs_precip_mm']:.3f} mm", xy=(3.07, rows[-1]['gefs_precip_mm']), xytext=(7, 7), textcoords='offset points', fontsize=9, color=orange)
    axes[1].set_xticks(range(4), [row['target_date'] for row in rows])
    axes[1].set_xlim(-.4, 3.6)
    axes[1].set_xlabel('Selected UTC day; calendar gaps are unequal')
    handles = [Line2D([], [], marker='s', linestyle='none', color=blue, label='NLDAS current archive'),
               Line2D([], [], marker='o', linestyle='none', color=orange, label='GEFS native-qualified mean'),
               Line2D([], [], marker='o', linestyle='none', color=orange, markerfacecolor='white', label='GEFS cache: provisional')]
    fig.legend(handles=handles, loc='lower center', ncol=1, frameon=False, bbox_to_anchor=(.5, .005), fontsize=9)
    fig.suptitle('Four UTC-day weather comparisons', fontsize=13, y=.985)
    fig.text(.5, .94, 'NLDAS: 37.0625° N, 122.0625° W    GEFS: 37° N, 122° W', ha='center', fontsize=9)
    fig.subplots_adjust(top=.89, bottom=.25, left=.13, right=.95, hspace=.18)
    fig.savefig(output / 'daily_weather_comparison.png', dpi=200)
    fig.savefig(output / 'daily_weather_comparison.pdf', metadata={'Title': 'Four UTC-day weather comparisons', 'Creator': 'summarize_daily_weather_comparison.py'})
    plt.close(fig)
    return matplotlib.__version__


def summarize(nldas_root, gefs_root, cache_root, nldas_review, gefs_review, output_root):
    nldas_root, gefs_root, cache_root = map(Path, (nldas_root, gefs_root, cache_root))
    cache_receipt = json.loads((cache_root / 'receipt.json').read_text())
    require(cache_receipt['complete'] and not cache_receipt['native_accumulation_bounds_verified'], 'Cache qualification status changed')
    for key in ('daily_means', 'daily_members'):
        same_content(cache_root / (key + '.csv'), cache_receipt[key])
    output = fresh_output(output_root)
    paths = {'nldas_receipt.json': nldas_root / 'receipt.json', 'gefs_receipt.json': gefs_root / 'receipt.json',
             'nldas_review.json': nldas_review, 'gefs_review.json': gefs_review,
             'nldas_daily.csv': nldas_root / 'daily_nldas.csv', 'gefs_native.csv': gefs_root / 'native_points.csv',
             'gefs_daily.csv': gefs_root / 'daily_means.csv', 'gefs_members.csv': gefs_root / 'daily_members.csv',
             'cache_receipt.json': cache_root / 'receipt.json', 'cache_daily.csv': cache_root / 'daily_means.csv',
             'cache_members.csv': cache_root / 'daily_members.csv'}
    freeze = freeze_inputs(output, paths)
    nldas = load_nldas(nldas_root, Path(nldas_review))
    fresh_means, fresh_members = load_fresh_gefs(gefs_root, Path(gefs_review))
    cached_means, cached_members = read_csv(cache_root / 'daily_means.csv'), read_csv(cache_root / 'daily_members.csv')
    require([row['target_date'] for row in cached_means] == list(CACHED_TARGETS)
            and all(row['gefs_daily_native_qualified'] == 'False' for row in cached_means), 'Cached dates or provisional labels changed')
    for target in CACHED_TARGETS:
        day = [row for row in cached_members if row['target_date'] == target]
        require(sorted(int(row['member']) for row in day) == list(range(31))
                and all(row['gefs_daily_native_qualified'] == 'False' for row in day), 'Cached all31 provisional member rows changed')
        mean = next(row for row in cached_means if row['target_date'] == target)
        require(float(mean['ppt_mm']) == math.fsum(float(row['precip_mm']) for row in day) / 31
                and float(mean['soil_m3_m3']) == math.fsum(float(row['soil_m3_m3']) for row in day) / 31, 'Cached mean differs from member-day values')
    gefs = {row['target_date']: row for row in cached_means + fresh_means}
    rows = []
    for target in TARGETS:
        reference, forecast = nldas[target], gefs[target]
        nprecip, nwater = number(reference['precipitation_mm'], 'NLDAS rain'), number(reference['soil_volumetric_fraction'], 'NLDAS soil', True)
        gprecip, gwater = number(forecast['ppt_mm'], 'GEFS rain'), number(forecast['soil_m3_m3'], 'GEFS soil', True)
        require(forecast['weather_issue_date'] == day_identity(target)['weather_issue_date'] and int(forecast['members']) == 31, 'Forecast daily identity changed')
        rows.append({**day_identity(target), 'nldas_precip_mm': nprecip, 'gefs_precip_mm': gprecip,
                     'gefs_minus_nldas_precip_mm': gprecip - nprecip,
                     'nldas_soil_m3_m3': nwater, 'gefs_soil_m3_m3': gwater,
                     'gefs_minus_nldas_soil_m3_m3': gwater - nwater,
                     'nldas_daily_extraction_qualified': True,
                     'gefs_daily_native_qualified': target in FRESH_TARGETS,
                     'gefs_evidence_class': 'native_qualified' if target in FRESH_TARGETS else 'provisional_cache',
                     'gefs_members': 31, 'gefs_leads_hours': '54;60;66;72',
                     'nldas_latitude': 37.0625, 'nldas_longitude': -122.0625,
                     'gefs_latitude': 37., 'gefs_longitude': -122.,
                     'historical_publication_proven': False, 'source_recipe_adopted': False})
    members = []
    for row in cached_members + fresh_members:
        target = row['target_date']
        members.append({**day_identity(target), 'member': int(row['member']),
                        'precip_mm': float(row['precip_mm']), 'soil_m3_m3': float(row['soil_m3_m3']),
                        'gefs_daily_native_qualified': target in FRESH_TARGETS})
    require(len(members) == 124 and len({(row['target_date'], row['member']) for row in members}) == 124, 'Combined all31 daily members incomplete')
    write_csv(output / 'daily_comparison.csv', rows)
    write_csv(output / 'daily_gefs_members.csv', members)
    matplotlib_version = plot_pairs(rows, output)
    verify_freeze(freeze)
    result = {'kind': 'offline_four_day_physical_weather_comparison', 'complete': True,
              'finished_at_utc': datetime.now(timezone.utc).isoformat(),
              'source': identity(__file__), 'freeze': identity(output / 'before_run.json'),
              'artifacts': [identity(output / name) for name in ('daily_comparison.csv', 'daily_gefs_members.csv', 'daily_weather_comparison.png', 'daily_weather_comparison.pdf')],
              'daily_rows': rows, 'gefs_native_qualified_targets': list(FRESH_TARGETS),
              'gefs_provisional_targets': list(CACHED_TARGETS), 'network_requests': 0,
              'source_response_bytes_added': 0, 'model_fits_started': 0,
              'historical_publication_proven': False, 'source_recipe_adopted': False,
              'input_release_modified': False, 'environment': {'python': platform.python_version(), 'matplotlib': matplotlib_version},
              'interpretation': 'Four selected physical comparisons; distinct supports and current NLDAS edition. No seasonal equivalence, general skill, source adjustment or historical-edition adoption.'}
    write_json(output / 'receipt.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    cache = sub.add_parser('extract-cache', help='Offline, requires pandas/pyarrow')
    cache.add_argument('--inventory', type=Path, required=True)
    cache.add_argument('--output-root', type=Path, required=True)
    summary = sub.add_parser('summarize', help='Offline, requires matplotlib')
    for name in ('nldas-root', 'gefs-root', 'cache-root', 'nldas-review', 'gefs-review', 'output-root'):
        summary.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'extract-cache':
        result = extract_cache(args.inventory, args.output_root)
    else:
        result = summarize(args.nldas_root, args.gefs_root, args.cache_root, args.nldas_review, args.gefs_review, args.output_root)
    print(json.dumps({'complete': result['complete'], 'network_requests': 0, 'source_recipe_adopted': False}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
