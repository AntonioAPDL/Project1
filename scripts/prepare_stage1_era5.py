#!/usr/bin/env python3
"""Prepare or replay Stage 1 ERA5 from retained responses; never fetch data.

Without --write, print the proposed result and change no files. A missing or
incomplete dependency yields an explicit blocked report, not a partial success.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
import stage1_era5_weather as era


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def identity(path, raw=None):
    path = Path(path)
    raw = path.read_bytes() if raw is None else raw
    return {'path': str(path.resolve()), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def within(path, parent):
    path, parent = Path(path).resolve(), Path(parent).resolve()
    try:
        path.relative_to(parent)
    except ValueError as exc:
        raise ValueError('Retained response path escapes its runtime directory') from exc
    return path


def immutable(path, raw):
    path = Path(path)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError('Refusing to overwrite differing completed evidence: ' + path.name)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as handle:
            handle.write(raw)


def freeze_sources(root):
    root = Path(root).resolve()
    directory = root / 'frozen_era_analysis' / 'scripts'
    rows = []
    for source in (Path(__file__).resolve(), Path(era.__file__).resolve()):
        raw = source.read_bytes()
        destination = directory / source.name
        immutable(destination, raw)
        rows.append({'source_path': str(source), 'frozen_path': str(destination),
                     'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
    report = {'kind': 'stage1_era_analysis_source_freeze', 'files': rows,
              'network_requests': 0, 'model_fits_started': 0}
    path = root / 'era_analysis_source_freeze.json'
    # A frozen invocation verifies the original record rather than replacing its
    # source_path with the path of the preserved copy.
    if path.exists():
        old = json.loads(path.read_text())
        for row, prior in zip(rows, old.get('files', [])):
            if {k: row[k] for k in ('frozen_path', 'bytes', 'sha256')} != \
                    {k: prior[k] for k in ('frozen_path', 'bytes', 'sha256')}:
                raise ValueError('ERA analysis source freeze changed')
        if len(old.get('files', [])) != 2:
            raise ValueError('Incomplete ERA analysis source freeze')
        return old
    immutable(path, canonical(report))
    return report


def verify_freeze(root, *, executed=False):
    root = Path(root).resolve()
    path = root / 'era_analysis_source_freeze.json'
    frozen = json.loads(path.read_text())
    if frozen.get('kind') != 'stage1_era_analysis_source_freeze' or len(frozen.get('files', [])) != 2:
        raise ValueError('Invalid ERA analysis source freeze')
    observed = {}
    for item in frozen['files']:
        source = within(item['frozen_path'], root / 'frozen_era_analysis' / 'scripts')
        ident = identity(source)
        if any(ident[k] != item[k] for k in ('bytes', 'sha256')) or source.name in observed:
            raise ValueError('Frozen ERA source identity differs')
        observed[source.name] = item
    if set(observed) != {'prepare_stage1_era5.py', 'stage1_era5_weather.py'}:
        raise ValueError('Unexpected frozen ERA implementation')
    if executed:
        for path in (Path(__file__).resolve(), Path(era.__file__).resolve()):
            expected = observed[path.name]
            if str(path) != expected['frozen_path'] or identity(path)['sha256'] != expected['sha256']:
                raise ValueError('Execution did not import the frozen ERA implementation')
    return frozen


def _load(path):
    path = Path(path)
    raw = path.read_bytes()
    return json.loads(raw), identity(path, raw)


def read_body(root, record):
    if record.get('complete') is not True or record.get('status') != 200:
        raise ValueError('Source response is incomplete or unsuccessful')
    path = within(record['body_path'], Path(root) / 'capture' / 'responses')
    if path.stat().st_size > min(record['task']['max_body_bytes'], 2_000_000):
        raise ValueError('Retained response exceeds its bounded read allowance')
    raw = path.read_bytes()
    if len(raw) != record.get('bytes') or hashlib.sha256(raw).hexdigest() != record.get('sha256'):
        raise ValueError('Retained response identity differs')
    if len(raw) > record['task']['max_body_bytes']:
        raise ValueError('Retained response exceeds its task cap')
    return raw


def read_receipt(root, path, expected_tasks):
    receipt, ident = _load(within(path, root))
    if receipt.get('all_requests_complete') is not True:
        raise ValueError('Incomplete receipt: ' + Path(path).name)
    records = receipt.get('records', [])
    if len(records) != len(expected_tasks):
        raise ValueError('Receipt does not cover the complete fixed task list')
    by_id = {}
    expected = {task['id']: task for task in expected_tasks}
    if len(expected) != len(expected_tasks):
        raise ValueError('Duplicate task identifiers')
    for record in records:
        name = record.get('id')
        if name in by_id or name not in expected or record.get('task') != expected[name] or \
                record.get('url') != expected[name]['url']:
            raise ValueError('Receipt task binding differs from the fixed plan')
        by_id[name] = read_body(root, record)
    if set(by_id) != set(expected):
        raise ValueError('Missing retained task responses')
    return by_id, ident


class _VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.hidden = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, value):
        if not self.hidden:
            self.parts.append(value)


def temporal_evidence(root):
    receipt, receipt_identity = _load(Path(root) / 'institutional_metadata_receipt.json')
    matches = [r for r in receipt.get('records', []) if r.get('id') == 'ecmwf_historical_time_steps']
    if len(matches) != 1:
        raise ValueError('Required retained ECMWF time-definition document is missing')
    record = matches[0]
    if record.get('url') != era.TIME_SOURCE or record.get('task', {}).get('url') != era.TIME_SOURCE:
        raise ValueError('Wrong ECMWF temporal-definition source URL')
    raw = read_body(root, record)
    parser = _VisibleText(); parser.feed(raw.decode('utf-8'))
    text = re.sub(r'\s+', ' ', ' '.join(parser.parts)).lower()
    checks = {'initializations_06_18': bool(re.search(r'initialization times of 06:00 and 18:00', text)),
              'mean_rate_preceding_step': bool(re.search(r'mean rate.{0,700}from the previous.{0,30}step', text)),
              'hourly_hres': bool(re.search(r'hres.{0,250}(?:one hour|1.hour)', text))}
    if not all(checks.values()):
        raise ValueError('Retained ECMWF document does not establish all required HRES interval definitions: ' + str(checks))
    return {'definition': era.TEMPORAL_DEFINITION, 'url': era.TIME_SOURCE,
            'body': {'path': record['body_path'], 'bytes': record['bytes'], 'sha256': record['sha256']},
            'receipt': receipt_identity, 'checks': checks}


def _metadata(root, receipt_path):
    files, files_identity = _load(Path(root) / 'era_files.json')
    expected_files, tasks = era.phase_metadata_tasks([v['inventory_record'] for v in files.values()])
    if files != expected_files or len(files) != 14 or len(tasks) != 28:
        raise ValueError('ERA file list differs from the fixed four-day, fourteen-file plan')
    bodies, receipt_identity = read_receipt(root, receipt_path, tasks)
    dds = {name: era.parse_dds(bodies[name + '.dds']) for name in files}
    das = {name: era.parse_das(bodies[name + '.das']) for name in files}
    return files, dds, das, [files_identity, receipt_identity]


def _coordinates(root, files, dds):
    tasks = era.coordinate_tasks(files, dds)
    bodies, receipt_identity = read_receipt(root, Path(root) / 'era_coordinates_receipt.json', tasks)
    coords = {task['file_id']: era.decode_dods(bodies[task['id']], task['expected_shapes']) for task in tasks}
    return coords, receipt_identity


def _csv(rows, columns=None):
    if not rows:
        raise ValueError('Cannot serialize an empty qualified ERA table')
    columns = sorted(columns if columns is not None else rows[0])
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=columns)
    writer.writeheader()
    writer.writerows([{key: row.get(key) for key in columns} for row in rows])
    return buffer.getvalue().encode()


def prepare(root, stage, metadata_receipt=None):
    """Return (report, proposed files) without writing or fetching anything."""
    root = Path(root).resolve()
    metadata_receipt = Path(metadata_receipt) if metadata_receipt else root / 'era_metadata_retry_receipt.json'
    if not metadata_receipt.is_absolute():
        metadata_receipt = root / metadata_receipt
    try:
        files, dds, das, bindings = _metadata(root, metadata_receipt)
        freeze = root / 'era_analysis_source_freeze.json'
        if freeze.exists():
            verify_freeze(root)
            bindings.append(identity(freeze))
        if stage == 'coordinates':
            tasks = era.coordinate_tasks(files, dds)
            return _manifest('coordinates', tasks, bindings)
        evidence = temporal_evidence(root)
        coords, coordinate_receipt = _coordinates(root, files, dds)
        bindings += [coordinate_receipt, evidence['receipt']]
        tasks = era.field_tasks(files, dds, das, coords, temporal_definition=evidence['definition'])
        if len(tasks) != 24 or sum(t['variable'] == 'mtpr' for t in tasks) != 12:
            raise ValueError('Unexpected field-task count in the fixed ERA sample')
        if stage == 'fields':
            report, outputs = _manifest('fields', tasks, bindings)
            report['temporal_evidence'] = evidence
            outputs['era_fields_manifest.json'] = canonical(report)
            return report, outputs
        if stage not in ('aggregate', 'replay'):
            raise ValueError('Unknown offline ERA preparation stage')
        bodies, fields_receipt = read_receipt(root, root / 'era_fields_receipt.json', tasks)
        bindings.append(fields_receipt)
        native = []
        for task in tasks:
            native.extend(era.extract_rows(task, bodies[task['id']], das[task['file_id']]))
        native.sort(key=lambda row: (row['target_date'], row['variable'],
                                    row.get('interval_start_utc', row.get('valid_time_utc', ''))))
        daily = [era.aggregate_day(day, [r for r in native if r['target_date'] == day and r['variable'] == 'mtpr'],
                                   [r for r in native if r['target_date'] == day and r['variable'] != 'mtpr'])
                 for day in era.DAYS]
        if len(native) != 128:
            raise ValueError('Incomplete fixed native ERA row set')
        native_csv = _csv(native, {key for row in native for key in row})
        daily_csv = _csv(daily)
        report = {'kind': 'stage1_era5_numerical_diagnostic', 'status': 'complete',
                  'schema_version': 1, 'days': list(era.DAYS), 'native_rows': len(native),
                  'daily_rows': daily, 'input_bindings': bindings, 'temporal_evidence': evidence,
                  'historical_edition_identity_proven': False, 'source_recipe_adopted': False,
                  'new_model_input_release_complete': False, 'network_requests': 0, 'model_fits_started': 0,
                  'actual_coordinate_selection_executed': True, 'real_native_dods_decoding_executed': True,
                  'real_daily_aggregation_executed': True,
                  'positive_native_precipitation_seen': any(r['positive_native_precipitation_seen'] for r in daily),
                  'tables': {name: {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
                             for name, raw in [('era_utc_native.csv', native_csv), ('era_utc_daily.csv', daily_csv)]}}
        outputs = {'era_utc_native.csv': native_csv, 'era_utc_daily.csv': daily_csv,
                   'era_result.json': canonical(report)}
        if stage == 'replay':
            for name, raw in outputs.items():
                if (root / name).read_bytes() != raw:
                    raise ValueError('Offline replay differs from completed ERA evidence: ' + name)
            return {'kind': 'stage1_era5_offline_replay', 'status': 'complete',
                    'native_rows_redecoded': 128, 'utc_days_reproduced': 4,
                    'result': identity(root / 'era_result.json'), 'network_requests': 0,
                    'model_fits_started': 0, 'source_recipe_adopted': False}, {}
        return report, outputs
    except (FileNotFoundError, ValueError, KeyError, TypeError) as exc:
        return {'kind': 'stage1_era5_preparation', 'stage': stage, 'status': 'blocked',
                'reason': str(exc), 'network_requests': 0, 'model_fits_started': 0,
                'source_recipe_adopted': False, 'historical_edition_identity_proven': False,
                'real_daily_aggregation_executed': False}, {}


def _manifest(stage, tasks, bindings):
    maximum = sum(task['max_body_bytes'] for task in tasks)
    if maximum > 10_000_000:
        raise ValueError('ERA manifest exceeds the 10 MB numerical allocation')
    report = {'kind': 'stage1_era5_' + stage + '_request_manifest', 'schema_version': 1,
              'status': 'prepared', 'days': list(era.DAYS), 'tasks': tasks,
              'input_bindings': bindings, 'maximum_response_bytes': maximum,
              'total_era_numerical_allocation_bytes': 10_000_000,
              'network_requests': 0, 'model_fits_started': 0, 'source_recipe_adopted': False}
    return report, {'era_' + stage + '_manifest.json': canonical(report)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--stage', choices=('coordinates', 'fields', 'aggregate', 'replay'), required=True)
    parser.add_argument('--metadata-receipt', type=Path)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--frozen', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    root = args.runtime.resolve()
    if args.stage == 'replay' and args.write:
        parser.error('Replay does not write any files')
    if args.write or args.stage == 'replay':
        if args.write:
            freeze_sources(root)
        else:
            verify_freeze(root)
        if not args.frozen:
            entry = root / 'frozen_era_analysis' / 'scripts' / Path(__file__).name
            command = [sys.executable, '-B', str(entry), '--runtime', str(root), '--stage', args.stage, '--frozen']
            if args.write:
                command.append('--write')
            if args.metadata_receipt:
                path = args.metadata_receipt if args.metadata_receipt.is_absolute() else root / args.metadata_receipt
                command += ['--metadata-receipt', str(path.resolve())]
            sys.exit(subprocess.run(command, check=False).returncode)
        verify_freeze(root, executed=True)
    report, outputs = prepare(root, args.stage, args.metadata_receipt)
    if args.write and report['status'] != 'blocked':
        for name, raw in outputs.items():
            immutable(root / name, raw)
        verify_freeze(root, executed=True)
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    if report['status'] == 'blocked':
        sys.exit(2)


if __name__ == '__main__':
    main()
