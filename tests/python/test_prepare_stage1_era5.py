"""Offline retained-response integration, calendar-boundary and replay checks."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import prepare_stage1_era5 as prepare
import stage1_era5_weather as era

spec = importlib.util.spec_from_file_location('era_test_fixtures', Path(__file__).with_name('test_stage1_era5_weather.py'))
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


def das_bytes(data):
    def block(value):
        parts = []
        for key, item in value.items():
            if isinstance(item, dict):
                parts.append(key + ' { ' + block(item) + ' }')
            elif isinstance(item, str):
                parts.append('String ' + key + ' ' + json.dumps(item) + ';')
            else:
                parts.append('Float64 ' + key + ' ' + str(item) + ';')
        return ' '.join(parts)
    return ('Attributes { ' + block(data) + ' }').encode()


def receipt(root, name, tasks, bodies, *, complete=True):
    responses = root / 'capture' / 'responses'; responses.mkdir(parents=True, exist_ok=True)
    records = []
    for task in tasks:
        body = bodies[task['id']]
        digest = hashlib.sha256(body).hexdigest()
        path = responses / (hashlib.sha256(task['id'].encode()).hexdigest() + '.response')
        path.write_bytes(body)
        records.append({'id': task['id'], 'url': task['url'], 'task': task, 'complete': True,
                        'status': 200, 'body_path': str(path), 'bytes': len(body), 'sha256': digest})
    value = {'all_requests_complete': complete, 'records': records}
    path = root / name
    path.write_bytes(prepare.canonical(value))
    return path


def fixture_runtime(root, *, coordinates=True, fields=True, doc=True):
    files, dds, das, coords = fixtures.metadata_fixture()
    (root / 'era_files.json').write_bytes(prepare.canonical(files))
    _, tasks = era.phase_metadata_tasks(fixtures.inventory())
    bodies = {t['id']: dds[t['file_id']] if t['format'] == 'dds' else das_bytes(das[t['file_id']]) for t in tasks}
    metadata = receipt(root, 'era_metadata_retry_receipt.json', tasks, bodies)
    if doc:
        text = b'''<html><body>A new forecast has initialization times of 06:00 and 18:00 UTC.
        In HRES the interval between steps is one hour. Mean rate values are averages
        from the previous step.</body></html>'''
        task = {'id': 'ecmwf_historical_time_steps', 'url': era.TIME_SOURCE,
                'max_body_bytes': 1_500_000, 'category': 'metadata'}
        receipt(root, 'institutional_metadata_receipt.json', [task], {task['id']: text})
    if coordinates:
        tasks = era.coordinate_tasks(files, dds)
        bodies = {t['id']: fixtures.array_response([(key, value['type'], value['values'])
                                                   for key, value in coords[t['file_id']].items()]) for t in tasks}
        receipt(root, 'era_coordinates_receipt.json', tasks, bodies)
    if fields:
        tasks = era.field_tasks(files, dds, das, coords, temporal_definition=era.TEMPORAL_DEFINITION)
        bodies = {}
        for t in tasks:
            value = {'mtpr': 1 / 3600, 'swvl1': 0.2, 'swvl2': 0.4}[t['variable']]
            bodies[t['id']] = fixtures.grid_response(t, [value] * len(t['expected_rows']))
        receipt(root, 'era_fields_receipt.json', tasks, bodies)
    return metadata


def test_missing_metadata_emits_blocked_without_files(tmp_path):
    before = set(tmp_path.rglob('*'))
    report, outputs = prepare.prepare(tmp_path, 'coordinates')
    assert report['status'] == 'blocked'
    assert report['network_requests'] == 0
    assert report['real_daily_aggregation_executed'] is False
    assert outputs == {}
    assert set(tmp_path.rglob('*')) == before


def test_partial_metadata_does_not_prepare_coordinates(tmp_path):
    path = fixture_runtime(tmp_path, coordinates=False, fields=False)
    value = json.loads(path.read_text()); value['all_requests_complete'] = False
    path.write_text(json.dumps(value))
    result, outputs = prepare.prepare(tmp_path, 'coordinates')
    assert result['status'] == 'blocked' and 'Incomplete receipt' in result['reason']
    assert not outputs


def test_partial_coordinate_receipt_does_not_prepare_fields(tmp_path):
    fixture_runtime(tmp_path, fields=False)
    path = tmp_path / 'era_coordinates_receipt.json'
    value = json.loads(path.read_text()); value['records'].pop()
    path.write_text(json.dumps(value))
    result, outputs = prepare.prepare(tmp_path, 'fields')
    assert result['status'] == 'blocked' and 'complete fixed task list' in result['reason']
    assert outputs == {}


@pytest.mark.parametrize('fault', ['missing', 'wrong_url', 'insufficient', 'script_only', 'body_hash'])
def test_temporal_definition_requires_qualified_visible_ecmwf_document(tmp_path, fault):
    fixture_runtime(tmp_path, fields=False)
    path = tmp_path / 'institutional_metadata_receipt.json'
    data = json.loads(path.read_text())
    if fault == 'missing':
        data['records'] = []
    elif fault == 'wrong_url':
        data['records'][0]['url'] = 'https://example.org/time'
    elif fault in ('insufficient', 'script_only'):
        record = data['records'][0]
        body = b'<p>ERA5 precipitation</p>' if fault == 'insufficient' else \
            b'<script>initialization times of 06:00 and 18:00. HRES one hour. Mean rate from the previous step</script>'
        Path(record['body_path']).write_bytes(body)
        record['bytes'] = len(body); record['sha256'] = hashlib.sha256(body).hexdigest()
    else:
        data['records'][0]['sha256'] = '0' * 64
    path.write_text(json.dumps(data))
    report, outputs = prepare.prepare(tmp_path, 'fields')
    assert report['status'] == 'blocked'
    assert outputs == {}


def test_manifests_have_exact_fixed_scope_and_never_write_by_default(tmp_path):
    fixture_runtime(tmp_path, fields=False)
    before = {str(p): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    coordinates, outputs = prepare.prepare(tmp_path, 'coordinates')
    assert coordinates['status'] == 'prepared' and len(coordinates['tasks']) == 14
    fields, field_outputs = prepare.prepare(tmp_path, 'fields')
    assert fields['status'] == 'prepared' and len(fields['tasks']) == 24
    assert fields['days'] == list(era.DAYS)
    assert fields['maximum_response_bytes'] + coordinates['maximum_response_bytes'] < 10_000_000
    assert list(outputs) == ['era_coordinates_manifest.json']
    assert list(field_outputs) == ['era_fields_manifest.json']
    assert {str(p): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()} == before


def test_retained_native_boundary_integration_and_no_write_replay(tmp_path):
    fixture_runtime(tmp_path)
    prepare.freeze_sources(tmp_path)
    result, outputs = prepare.prepare(tmp_path, 'aggregate')
    assert result['status'] == 'complete'
    assert result['native_rows'] == 128
    assert [r['target_date'] for r in result['daily_rows']] == list(era.DAYS)
    assert all(r['precip_mm'] == pytest.approx(24, rel=1e-7) for r in result['daily_rows'])
    assert all(r['soil_0_10cm_approx_m3_m3'] == pytest.approx(0.26, rel=1e-7) for r in result['daily_rows'])
    assert result['source_recipe_adopted'] is False
    assert result['historical_edition_identity_proven'] is False
    native = outputs['era_utc_native.csv'].decode()
    assert '2000-03-01T00:00:00+00:00' in native
    assert '2020-10-01T00:00:00+00:00' in native
    for name, raw in outputs.items(): prepare.immutable(tmp_path / name, raw)
    before = {str(p): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    replay, no_outputs = prepare.prepare(tmp_path, 'replay')
    assert replay['status'] == 'complete' and replay['native_rows_redecoded'] == 128
    assert no_outputs == {}
    assert {str(p): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()} == before


def test_mutated_result_or_retained_response_cannot_replay(tmp_path):
    fixture_runtime(tmp_path)
    _, outputs = prepare.prepare(tmp_path, 'aggregate')
    for name, raw in outputs.items(): prepare.immutable(tmp_path / name, raw)
    (tmp_path / 'era_result.json').write_bytes(b'{}\n')
    report, _ = prepare.prepare(tmp_path, 'replay')
    assert report['status'] == 'blocked' and 'replay differs' in report['reason']
    records = json.loads((tmp_path / 'era_fields_receipt.json').read_text())['records']
    Path(records[0]['body_path']).write_bytes(b'changed')
    report, _ = prepare.prepare(tmp_path, 'aggregate')
    assert report['status'] == 'blocked' and 'identity differs' in report['reason']


def test_receipt_task_binding_and_path_escape_are_rejected(tmp_path):
    fixture_runtime(tmp_path)
    path = tmp_path / 'era_coordinates_receipt.json'
    original = path.read_bytes(); value = json.loads(original)
    value['records'][0]['task']['url'] += '?changed'
    path.write_text(json.dumps(value))
    result, _ = prepare.prepare(tmp_path, 'fields')
    assert result['status'] == 'blocked' and 'binding' in result['reason']
    value = json.loads(original); value['records'][0]['body_path'] = str(tmp_path / '..' / 'escape')
    path.write_text(json.dumps(value))
    result, _ = prepare.prepare(tmp_path, 'fields')
    assert result['status'] == 'blocked' and 'escapes' in result['reason']


def test_frozen_cli_writes_and_replays_without_mutating_sources(tmp_path):
    fixture_runtime(tmp_path)
    command = [sys.executable, '-B', str(ROOT / 'scripts/prepare_stage1_era5.py'),
               '--runtime', str(tmp_path), '--stage', 'aggregate',
               '--metadata-receipt', 'era_metadata_retry_receipt.json', '--write']
    completed = subprocess.run(command, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr + completed.stdout
    result = json.loads(completed.stdout)
    assert result['status'] == 'complete'
    assert (tmp_path / 'era_analysis_source_freeze.json').exists()
    before = {str(p): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    command = command[:command.index('--stage')] + ['--stage', 'replay']
    completed = subprocess.run(command, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr + completed.stdout
    assert json.loads(completed.stdout)['status'] == 'complete'
    assert {str(p): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()} == before


def test_frozen_source_tampering_is_rejected(tmp_path):
    prepare.freeze_sources(tmp_path)
    source = tmp_path / 'frozen_era_analysis/scripts/stage1_era5_weather.py'
    source.write_text(source.read_text() + '\n# mutation\n')
    with pytest.raises(ValueError, match='identity differs'):
        prepare.verify_freeze(tmp_path)
