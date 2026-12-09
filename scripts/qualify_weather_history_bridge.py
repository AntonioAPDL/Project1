#!/usr/bin/env python3
"""Offline coverage and arithmetic qualification of the proposed weather splice.

This command reads declared local evidence. It has no transport, source-adoption,
model-fitting or reference-replacement operation. An object not inventoried is
UNKNOWN, rather than absent from NOAA. Forecasts at increasing leads from one
issue cannot substitute for the specified sequence of rolling d-minus-two issues.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import shutil
import statistics

import qualify_gefs_daily_comparison as daily

legacy = daily.legacy
LEADS = (54, 60, 66, 72)
MEMBERS = tuple(range(31))
BOUNDARY = date(2020, 9, 26)
VARIABLES = ('APCP', 'SOILW')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    path = Path(path).resolve()
    return {'path': str(path), 'bytes': path.stat().st_size,
            'sha256': legacy.sha256_file(path)}


def checked(ref):
    actual = identity(ref['path'])
    require(all(actual[k] == ref[k] for k in ('bytes', 'sha256')), 'Frozen input changed: ' + ref['path'])
    return Path(ref['path'])


def read(path):
    return json.loads(Path(path).read_text())


def days(start, end):
    return [start + timedelta(days=i) for i in range((end-start).days+1)]


def study_plan(config):
    start = date.fromisoformat(config['common_start'])
    require(start == date(1993, 1, 1), 'Common historical start must remain 1993-01-01')
    origins = config['origins']
    dates = [date.fromisoformat(row['date']) for row in origins]
    require(len(dates) == 51 and dates == sorted(set(dates)), 'Expected the fixed 51 distinct chronological origins')
    roles = dict(Counter(row['role'] for row in origins))
    require(roles == {'calibration': 21, 'separation': 3, 'assessment': 23, 'illustration': 4}, 'Study roles changed')
    end = max(dates)
    history = days(BOUNDARY, end)
    prefix = days(start, BOUNDARY-timedelta(days=1))
    return {'common_start': start.isoformat(), 'last_historical_target': end.isoformat(),
            'origin_count': len(origins), 'role_counts': roles,
            'CFS_daily_targets': len(prefix), 'GEFS_rolling_daily_targets': len(history),
            'GEFS_first_issue': (BOUNDARY-timedelta(days=2)).isoformat(),
            'GEFS_last_issue': (end-timedelta(days=2)).isoformat(),
            'GEFS_objects': len(history)*len(MEMBERS)*len(LEADS),
            'GEFS_selected_fields': len(history)*len(MEMBERS)*len(LEADS)*2,
            'GEFS_member_day_rows': len(history)*len(MEMBERS),
            'GEFS_first_history_target': BOUNDARY.isoformat(),
            'history_contract': 'candidate_rolling_dminus2_00UTC_f54_f60_f66_f72_all31_physical_mean',
            'forecast_contract': daily.prior.CONTRACT,
            'CFS_prefix_production_qualified': False,
            'source_recipe_adopted': False, 'historical_lead_rule_production_approved': False}


def task(target, member, lead):
    require(member in MEMBERS and lead in LEADS, 'Unexpected history member/endpoint')
    issue = (date.fromisoformat(target)-timedelta(days=2)).isoformat()
    return {'target_date': target, 'weather_issue_date': issue,
            'member': member, 'lead_hours': lead,
            'object_url': legacy.object_url(issue, member, lead)}


def expected_tasks(plan):
    for target in days(BOUNDARY, date.fromisoformat(plan['last_historical_target'])):
        for member in MEMBERS:
            for lead in LEADS:
                yield task(target.isoformat(), member, lead)


def timestamp(value):
    if not value:
        raise ValueError('Missing source timestamp')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        from email.utils import parsedate_to_datetime
        parsed = parsedate_to_datetime(value)
    require(parsed.tzinfo is not None, 'Source timestamp lacks timezone')
    return parsed.astimezone(timezone.utc)


def qualified_day(rows, target, *, redecode=False):
    """Recheck all 248 native identities and independently reproduce arithmetic."""
    require(len(rows) == 248, 'Expected all31 members and both fields at four endpoints')
    require(all(row.get('target_date') in (None, target) for row in rows), 'Native table declares another target date')
    rows = [dict(row, target_date=target) for row in rows]
    members, mean, checks = daily.aggregate_target(rows, target)
    retained = []
    for row in rows:
        message = Path(row['retained_message_path'])
        index = Path(row['retained_index_path'])
        require(message.is_file() and index.is_file(), 'Native/index evidence is no longer retained')
        require(legacy.sha256_file(message) == row['message_sha256'], 'Retained native message changed')
        require(message.stat().st_size == int(row['message_bytes']), 'Retained native size differs')
        require(legacy.sha256_file(index) == row['index_sha256'], 'Retained index changed')
        entries = legacy.parse_idx(index.read_text())
        ranges = legacy.select_ranges(entries, int(row['lead_hours']))
        selected = [v for v in ranges if v['short_name'] == row['short_name']]
        require(len(selected) == 1 and selected[0]['raw'] == row['index_line'], 'Native field differs from retained index')
        require(int(row['byte_start']) == selected[0]['start'] and int(row['byte_end']) == selected[0]['end'], 'Native range differs from retained index')
        if redecode:
            raw = message.read_bytes()
            variable, lead = row['short_name'], int(row['lead_hours'])
            decoded = {**legacy.decode_message(raw, variable, lead),
                       **daily.prior.decode_surface_evidence(raw, variable),
                       **daily.decode_source_evidence(raw, variable, row['weather_issue_date'], int(row['member']), lead)}
            for key, value in decoded.items():
                if key not in row:
                    continue
                original = row[key]
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    require(math.isclose(float(original), value, rel_tol=1e-12, abs_tol=1e-12), 'Native redecoding differs: '+key)
                else:
                    require(str(original) == str(value), 'Native redecoding differs: '+key)
        retained.append((row['object_url'], row['short_name'], int(row['message_bytes'])))
    # Deliberately different summation order: means at native endpoints, then daily.
    by_key = {(int(r['member']), r['short_name'], int(r['lead_hours'])): float(r['value']) for r in rows}
    ppt = sum(sum(by_key[(m, 'APCP', h)] for m in MEMBERS)/31 for h in LEADS)
    soil = sum(sum(by_key[(m, 'SOILW', h)] for m in MEMBERS)/31 for h in LEADS)/4
    require(math.isclose(ppt, mean['ppt_mm'], rel_tol=1e-12, abs_tol=1e-12), 'Independent precipitation aggregation differs')
    require(math.isclose(soil, mean['soil_m3_m3'], rel_tol=1e-12, abs_tol=1e-12), 'Independent soil aggregation differs')
    return {'target_date': target, 'weather_issue_date': mean['weather_issue_date'],
            'members': 31, 'fields': len(rows), 'ppt_mm': mean['ppt_mm'],
            'soil_m3_m3': mean['soil_m3_m3'], 'native_bytes': sum(r[2] for r in retained),
            'independent_arithmetic_passed': True, 'native_redecoded': redecode,
            'retained_source_before_day_minus1_deadline': checks['retained_archive_timestamps_before_information_cutoff'],
            'first_publication_proven': False}, rows


def write_gzip_csv(path, fields, rows):
    with gzip.open(path, 'wt', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run(repo, runtime, output, *, redecode=False):
    repo, runtime, output = Path(repo).resolve(), Path(runtime).resolve(), Path(output).resolve()
    require(output.parent.exists(), 'Create the task runtime parent first')
    require(not output.exists(), 'Choose a fresh output directory; existing evidence is immutable')
    require(any(p.endswith('_runtime') for p in output.parts), 'Output must be in the external runtime area')
    require(shutil.disk_usage(output.parent).free >= 20*1024**3, 'The 20 GiB reserve is not available')
    source_refs = [identity(p) for p in (Path(__file__), Path(daily.__file__),
                                        Path(daily.prior.__file__), Path(legacy.__file__))]
    config_paths = [repo/'config/calibration_input_preparation_20261207.json',
                    repo/'config/gefs_prior_cycle_preparation_20261207.json',
                    repo/'config/gefs_remaining_origins_20261208.json']
    bound = [identity(p) for p in config_paths]
    study, prior_cfg, campaign = [read(p) for p in config_paths]
    for cfg in (prior_cfg, campaign):
        require(all(cfg['canonical_origins'][k] == bound[0][k] for k in ('bytes', 'sha256')),
                'Preparation configurations bind different canonical study origins')
    plan = study_plan(study)
    inventory_refs = [r['identity'] for r in prior_cfg['existing_origin_inventories'] if r['study_origin'] == prior_cfg['pilot_origin']]
    inventory_refs.extend(r['inventory'] for r in campaign['origins'])
    require(len(inventory_refs) == 51, 'Expected exactly51 frozen origin inventories')
    inventories = {}
    for ref in inventory_refs:
        path = checked(ref)
        value = read(path)
        require(value['weather_issue_date'] not in inventories, 'Duplicate forecast issue inventory')
        inventories[value['weather_issue_date']] = value
        bound.append(identity(path))
    source_rows = []
    stage = runtime/'stage1_weather_qualification_20261207_r01/gefs_result.json'
    bound.append(identity(stage))
    source_rows.extend(read(stage)['native_rows'])
    for relative in ('gefs_daily_comparison_20261207_r01/native_points.csv',
                     'gefs_prior_cycle_preparation_20261207_r01/pilot/native_points.csv'):
        path = runtime/relative
        bound.append(identity(path))
        with path.open(newline='') as handle:
            source_rows.extend(r for r in csv.DictReader(handle) if int(r['lead_hours']) in LEADS)
    groups = defaultdict(list)
    for row in source_rows:
        target = (date.fromisoformat(row['weather_issue_date'])+timedelta(days=2)).isoformat()
        groups[target].append(row)
    verified, native, native_sizes = [], {}, []
    for target, rows in sorted(groups.items()):
        check, selected = qualified_day(rows, target, redecode=redecode)
        verified.append(check)
        for row in selected:
            key = (row['object_url'], row['short_name'])
            require(key not in native, 'Duplicate native proof')
            native[key] = row
            native_sizes.append(int(row['message_bytes']))
    output.mkdir()
    legacy.atomic_json(output/'plan.json', plan)
    legacy.atomic_json(output/'reused_native_checks.json', verified)
    earliest_for_day = lambda target: min(o['date'] for o in study['origins'] if o['date'] >= target)
    target_counts = defaultdict(Counter)
    costs, index_sizes, index_bindings = [], [], []
    def inventory_rows():
        for item in expected_tasks(plan):
            url, issue, target = item['object_url'], item['weather_issue_date'], item['target_date']
            key = url.removeprefix(legacy.HTTP_ROOT+'/')
            inv = inventories.get(issue, {}).get('objects', {})
            obj, idx = inv.get(key), inv.get(key+'.idx')
            index_valid = False
            index_bytes = 0
            ranges = None
            # Derive only the named immutable response receipt, avoiding mutable
            # progress files and directory scans while the other controller runs.
            source_origin = (date.fromisoformat(issue)+timedelta(days=1)).isoformat()
            directory = (runtime/'gefs_prior_cycle_preparation_20261207_r01/pilot'
                         if source_origin == prior_cfg['pilot_origin'] else
                         runtime/'gefs_remaining_origins_20261208_r01'/('origin='+source_origin))
            receipt_key = hashlib.sha256(json.dumps([url+'.idx', None, None]).encode()).hexdigest()
            receipt_path = directory/'responses'/(receipt_key+'.json')
            if receipt_path.exists():
                receipt_identity = identity(receipt_path)
                receipt = read(receipt_path)
                require(receipt['request'] == {'url': url+'.idx', 'byte_start': None, 'byte_end': None}, 'Retained index receipt has another request')
                index_path = checked(receipt['payload'])
                raw = index_path.read_bytes()
                entries = legacy.parse_idx(raw.decode())
                require(all(':d='+issue.replace('-', '')+'00:' in e['raw'] for e in entries), 'Index issue differs from history requirement')
                ranges = legacy.select_ranges(entries, item['lead_hours'])
                require(len(ranges) == 2, 'Index lacks unique soil/precipitation pair')
                index_bindings.append({'receipt': receipt_identity, 'payload': receipt['payload']})
                index_bytes = len(raw)
                index_valid = True
            pair = [native.get((url, v)) for v in VARIABLES]
            if all(pair):
                index_valid = True
                index_bytes = Path(pair[0]['retained_index_path']).stat().st_size
            count = target_counts[target]
            count['objects_required'] += 1
            count['objects_inventory_present'] += int(obj is not None or all(pair))
            count['indexes_inventory_present'] += int(idx is not None or all(pair))
            count['indexes_retained_valid'] += int(index_valid)
            count['native_fields_retained_valid'] += sum(r is not None for r in pair)
            if index_valid:
                index_sizes.append(index_bytes)
                if ranges:
                    costs.append(sum(r['end']-r['start']+1 for r in ranges))
                else:
                    costs.append(sum(int(r['message_bytes']) for r in pair))
            cutoff = datetime.fromisoformat(earliest_for_day(target)+'T23:59:00+00:00')
            stamp = obj['last_modified'] if obj else (pair[0]['last_modified'] if all(pair) else None)
            eligible = timestamp(stamp) <= cutoff if stamp else None
            count['native_object_timestamp_before_first_applicable_cutoff'] += int(eligible is True)
            yield {**item, 'first_applicable_study_origin': cutoff.date().isoformat(),
                   'native_object_inventory': 'present' if obj or all(pair) else 'not_inventoried',
                   'auxiliary_index_inventory': 'present' if idx or all(pair) else 'not_inventoried',
                   'retained_index_field_pair': 'validated' if index_valid else 'not_retained',
                   'APCP_native': 'validated' if pair[0] else 'not_retained',
                   'SOILW_native': 'validated' if pair[1] else 'not_retained',
                   'native_object_last_modified': stamp or '',
                   'before_first_applicable_cutoff': eligible if eligible is not None else '',
                   'archive_absence_established': False}
    fieldnames = ['target_date', 'weather_issue_date', 'member', 'lead_hours', 'object_url',
                  'first_applicable_study_origin', 'native_object_inventory', 'auxiliary_index_inventory',
                  'retained_index_field_pair', 'APCP_native', 'SOILW_native',
                  'native_object_last_modified', 'before_first_applicable_cutoff', 'archive_absence_established']
    write_gzip_csv(output/'required_objects.csv.gz', fieldnames, inventory_rows())
    with gzip.open(output/'retained_index_bindings.json.gz', 'wt') as handle:
        json.dump(index_bindings, handle, sort_keys=True, allow_nan=False)
    per_day = []
    for target, counts in sorted(target_counts.items()):
        per_day.append({'target_date': target, 'weather_issue_date': (date.fromisoformat(target)-timedelta(days=2)).isoformat(),
                        **dict(counts), 'complete_native_day': counts['native_fields_retained_valid'] == 248,
                        'complete_index_day': counts['indexes_retained_valid'] == 124})
    legacy.atomic_csv(output/'daily_coverage.csv', per_day)
    origins = []
    for origin in study['origins']:
        selected = [r for r in per_day if r['target_date'] <= origin['date']]
        origins.append({'origin': origin['date'], 'role': origin['role'], 'CFS_days_required': plan['CFS_daily_targets'],
                        'GEFS_rolling_days_required': len(selected),
                        'GEFS_complete_index_days': sum(r['complete_index_day'] for r in selected),
                        'GEFS_complete_native_days': sum(r['complete_native_day'] for r in selected),
                        'complete_history_qualified': False})
    legacy.atomic_csv(output/'origin_history_coverage.csv', origins)
    counts = {k: sum(r[k] for r in per_day) for k in list(per_day[0])[2:-2]}
    # This is a range extrapolation, not an allocation or source download.
    unresolved_objects = plan['GEFS_objects']-counts['native_fields_retained_valid']//2
    cost = {'empirical_object_pairs': len(costs), 'selected_native_bytes_per_object_min': min(costs),
            'selected_native_bytes_per_object_median': statistics.median(costs),
            'selected_native_bytes_per_object_max': max(costs),
            'index_bytes_per_object_median': statistics.median(index_sizes),
            'not_retained_native_object_pairs': unresolved_objects,
            'remaining_body_bytes_low': unresolved_objects*(min(costs)+min(index_sizes)),
            'remaining_body_bytes_median': unresolved_objects*(statistics.median(costs)+statistics.median(index_sizes)),
            'remaining_body_bytes_high': unresolved_objects*(max(costs)+max(index_sizes)),
            'normal_requests_without_reuse': plan['GEFS_objects']*3,
            'basis': 'observed selected two-field ranges and indexes; excludes retries and retained metadata overhead',
            'not_an_authorized_acquisition_budget': True}
    legacy.atomic_json(output/'cost_extrapolation.json', cost)
    pilot = {'status': 'deferred_until_physical_and_edition_gates',
             'existing_reusable_days': [r['target_date'] for r in verified],
             'proposed_additional_targets': ['2020-09-25', '2020-09-27', '2020-09-28', '2020-09-29',
                                             '2021-02-28', '2021-03-01', '2021-07-15', '2021-12-31', '2022-01-01'],
             'purpose': 'boundary, leap/calendar, seasonal and year-end diagnostic coverage; never hydrological selection',
             'prerequisites': ['fixed spatial support accepted', 'CFS source editions and publication bounds resolved',
                               'GEFS historical rule decision recorded', 'explicit finite source-response budget'],
             'candidate_target_2020_09_25': 'pre-splice overlap only; not a change to production boundary',
             'new_native_retrievals': 0, 'model_fits_started': 0}
    legacy.atomic_json(output/'finite_pilot.json', pilot)
    for ref in bound + source_refs:
        checked(ref)
    for binding in index_bindings:
        checked(binding['receipt'])
        checked(binding['payload'])
    result = {'schema_version': 1, 'kind': 'weather_history_bridge_offline_qualification',
              'generated_at_utc': datetime.now(timezone.utc).isoformat(), 'plan': plan,
              'counts': counts, 'complete_index_days': sum(r['complete_index_day'] for r in per_day),
              'complete_native_days': sum(r['complete_native_day'] for r in per_day),
              'rolling_days_without_native_qualification': sum(not r['complete_native_day'] for r in per_day),
              'archive_objects_confirmed_absent': 0,
              'first_publication_proven': False, 'source_recipe_adopted': False,
              'full_history_prepared': False, 'full_history_acquisitions': 0,
              'network_requests': 0, 'model_fits_started': 0, 'reference_results_changed': False,
              'controller_read_only': True, 'native_redecoding': redecode,
              'verified_days': verified, 'cost': cost,
              'bound_inputs': bound,
              'executed_sources': source_refs,
              'outputs': [identity(p) for p in sorted(output.iterdir()) if p.is_file()]}
    legacy.atomic_json(output/'qualification.json', result)
    return result


def verify_snapshot(path, *, redecode=False):
    """Verify a fixed completed snapshot without inspecting newly arriving files."""
    path = Path(path)
    result = read(path/'qualification.json')
    require(result['kind'] == 'weather_history_bridge_offline_qualification', 'Wrong assessment kind')
    for ref in result['bound_inputs'] + result['executed_sources'] + result['outputs']:
        checked(ref)
    with gzip.open(path/'retained_index_bindings.json.gz', 'rt') as handle:
        index_bindings = json.load(handle)
    for binding in index_bindings:
        checked(binding['receipt'])
        checked(binding['payload'])
    groups = defaultdict(list)
    for ref in result['bound_inputs']:
        source = Path(ref['path'])
        if source.name == 'gefs_result.json':
            rows = read(source)['native_rows']
        elif source.name == 'native_points.csv':
            with source.open(newline='') as handle:
                rows = [r for r in csv.DictReader(handle) if int(r['lead_hours']) in LEADS]
        else:
            continue
        for row in rows:
            target = (date.fromisoformat(row['weather_issue_date'])+timedelta(days=2)).isoformat()
            groups[target].append(row)
    verified = [qualified_day(rows, target, redecode=redecode)[0] for target, rows in sorted(groups.items())]
    expected = result['verified_days']
    require(len(verified) == len(expected), 'Native day count differs from fixed snapshot')
    for a, b in zip(verified, expected):
        # A verification without ecCodes still validates the same retained bytes.
        require({k: v for k, v in a.items() if k != 'native_redecoded'} ==
                {k: v for k, v in b.items() if k != 'native_redecoded'}, 'Native daily result differs from fixed snapshot')
    return {'status': 'verified_fixed_snapshot', 'native_days': len(verified),
            'native_fields': sum(r['fields'] for r in verified),
            'retained_index_response_bindings': len(index_bindings),
            'native_redecoded': redecode, 'network_requests': 0,
            'does_not_consume_later_controller_outputs': True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--runtime-root', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify-snapshot', type=Path)
    parser.add_argument('--redecode', action='store_true', help='Re-decode retained GRIB fields with ecCodes; no network')
    args = parser.parse_args(argv)
    if args.verify_snapshot:
        require(args.runtime_root is None and args.output is None, 'Snapshot verification does not create new outputs')
        print(json.dumps(verify_snapshot(args.verify_snapshot, redecode=args.redecode), indent=2))
        return
    if args.runtime_root is None or args.output is None:
        parser.error('Qualification requires --runtime-root and a fresh --output')
    result = run(args.repo, args.runtime_root, args.output, redecode=args.redecode)
    print(json.dumps({k: result[k] for k in ('kind', 'counts', 'complete_index_days', 'complete_native_days',
                                          'rolling_days_without_native_qualification', 'network_requests', 'model_fits_started')}, indent=2))


if __name__ == '__main__':
    main()
