"""Offline gate fixtures are synthetic and never establish source eligibility."""
import copy
import hashlib
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import prepare_gdex_cfs_daily_gate as mod


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, allow_nan=False))
    return path


def message():
    sections = b''.join((5).to_bytes(4, 'big') + bytes([number]) for number in (1, 3, 4, 5, 6, 7))
    return b'GRIB\0\0\0\2' + (20 + len(sections)).to_bytes(8, 'big') + sections + b'7777'


def fixture(tmp_path, monkeypatch, masked=False):
    raw = message()
    jobs, inputs, records, files = [], [], [], []
    for dataset, day in mod.DAYS.items():
        family = 'early' if dataset == 'd093001' else 'modern'
        for variable in ('precipitation', 'soil'):
            soil = variable == 'soil'
            short = 'soil' if soil else 'prate'
            job = {'id': 'cfs_' + family + '_' + short + '_probe', 'dataset': dataset, 'variable': variable,
                'diagnostic_subset_submission_ready': True, 'source_adopted': False,
                'control': {'dataset': mod.LEGACY[dataset], 'date': day.replace('-', '') + '0000/to/' + day.replace('-', '') + '0600',
                    'param': 'SOILW' if soil else 'PRATE', 'level': 'DBLL:0.1,0' if soil else 'SFC:0',
                    'product': '6-hour Forecast' if soil else '6-hour Average (initial+0 to initial+6)',
                    'gridproj': 'gaussLatLon', 'griddef': 'synthetic_fixture_grid',
                    'nlat': '37.3', 'slat': '36.8', 'wlon': '-122.4', 'elon': '-121.8'},
                'scientific_target': {'day': day, 'initialization_utc': day + 'T00:00:00Z',
                    'start_utc': day + ('T06:00:00Z' if soil else 'T00:00:00Z'),
                    'end_utc': day + 'T06:00:00Z', 'expected_operator': 'instantaneous' if soil else 'mean_rate'},
                'spatial_scope': {'reference_point': list(mod.inspector.native.SITE),
                    'advertised_geometry_nearest': {'latitude': 37., 'longitude': -122.1875}},
                'selected_metadata': {'fixture_only': True}, 'provider_template': {'fixture_only': True},
                'native_output_policy': {'fixture_only': True}}
            jobs.append(job)
            path = tmp_path / (job['id'] + '.grb2'); path.write_bytes(raw)
            identity = mod.access.identity(path); files.append(identity)
            records.append({'job': job['id'], 'filename': path.name, 'body': identity})
            headers = {'edition': 2, 'centre': 7, 'discipline': 2 if soil else 0, 'parameterCategory': 0 if soil else 1,
                'parameterNumber': 192 if soil else 7, 'typeOfFirstFixedSurface': 106 if soil else 1,
                'typeOfSecondFixedSurface': 106, 'scaleFactorOfFirstFixedSurface': 0,
                'scaledValueOfFirstFixedSurface': 0, 'scaleFactorOfSecondFixedSurface': 1,
                'scaledValueOfSecondFixedSurface': 1, 'units': 'Proportion' if soil else 'kg m**-2 s**-1'}
            missing = masked and dataset == 'd093001' and soil
            observation = {'message_bytes': len(raw), 'message_sha256': hashlib.sha256(raw).hexdigest(),
                'headers': headers, 'point': {'latitude': 37., 'normalized_longitude': -122.1875,
                    'masked': missing, 'value': None if missing else .2},
                'time': {'reference_utc': day + 'T00:00:00Z',
                    'start_utc': job['scientific_target']['start_utc'], 'end_utc': day + 'T06:00:00Z',
                    'time_role': 'forecast', 'operator': 'instantaneous' if soil else 'mean_rate'}}
            inputs.append((job, raw, observation))
    source = write(tmp_path / 'metadata_fixture.json', {'scope': 'synthetic_fixture_only'})
    draft = {'kind': 'gdex_cfs_four_diagnostic_subset_drafts', 'source_adopted': False,
        'model_fits_started': 0, 'jobs': jobs, 'metadata_sources': {'fixture': mod.access.identity(source)}}
    draft_path = write(tmp_path / 'draft.json', draft)
    capture_path = write(tmp_path / 'capture.json', {'kind': 'gdex_four_job_native_capture',
        'complete': True, 'source_adopted': False, 'model_fits_started': 0, 'records': records})
    reports = []
    for job, raw, observation in inputs:
        geometry = {'gridType': 'regular_gg', 'N': 288 if job['dataset'] == 'd093001' else 440,
            'numberOfPoints': 4, 'coordinate_extent': {'south': 36.9, 'north': 37.2, 'west': -122.2, 'east': -122.0}}
        monkeypatch.setattr(mod.inspector, '_header_geometry', lambda raw, value=geometry: value)
        report = mod.inspector.inspect(job, raw, observer=lambda raw, point, value=observation: copy.deepcopy(value))
        report['source_files'] = [records[len(reports)]['body']]
        reports.append(report)
    gate = {'kind': 'gdex_cfs_four_probe_inspection', 'reports': reports,
        'all_numeric_targets_qualified': all(r['selected_target_qualified'] for r in reports),
        'total_messages': 4, 'source_adopted': False, 'model_fits_started': 0, 'complete_UTC_days_qualified': 0,
        'original_draft': mod.access.identity(draft_path), 'native_capture_receipt': mod.access.identity(capture_path),
        'execution_sources': [mod.access.identity(module.__file__) for module in (mod.inspector, mod.inspector.native)]}
    return draft_path, write(tmp_path / 'gate.json', gate)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Offline gate attempted network'))
    monkeypatch.setattr(mod.access, 'read_private_token', lambda *a, **k: pytest.fail('Offline gate read credentials'))


def test_all_four_synthetic_probes_allow_only_reviewable_exact_day_controls(tmp_path, monkeypatch):
    draft_path, gate_path = fixture(tmp_path, monkeypatch)
    report = mod.build(draft_path, gate_path)
    original = mod.access.read_json(draft_path)
    assert report['status'] == 'READY_FOR_REVIEW' and report['runnable_plan_prepared']
    assert report['execution_authorized'] is False
    assert [j['control']['date'] for j in report['jobs']] == [
        '199301010000/to/199301020000'] * 2 + ['202009300000/to/202010010000'] * 2
    for probe, daily in zip(original['jobs'], report['jobs']):
        assert daily['id'].endswith('_day') and daily['probe_job_id'] == probe['id']
        assert {k: v for k, v in daily['control'].items() if k != 'date'} == {k: v for k, v in probe['control'].items() if k != 'date'}
        assert all(daily[key] == probe[key] for key in ('selected_metadata', 'provider_template', 'spatial_scope', 'native_output_policy'))
        assert 'initialization_utc' not in daily['scientific_target']
        assert daily['daily_control_gate_passed'] is True and daily['diagnostic_subset_submission_ready'] is False
    assert report['package'] == 'B' and report['network_requests'] == report['jobs_submitted'] == 0
    assert report['source_adopted'] is False and report['complete_UTC_days_qualified'] == 0


def test_masked_early_soil_blocks_all_daily_execution_without_substitution(tmp_path, monkeypatch):
    draft, gate = fixture(tmp_path, monkeypatch, masked=True)
    report = mod.build(draft, gate)
    assert report['status'] == 'BLOCKED' and not report['runnable_plan_prepared']
    assert report['blocked_reasons'] == [{'job': 'cfs_early_soil_probe', 'reason': 'native_nearest_cell_masked',
        'failed_checks': ['point_not_masked', 'value_within_physical_bounds']}]
    assert len(report['jobs']) == 4 and report['execution_authorized'] is False
    assert all(not j['daily_control_gate_passed'] and not j['diagnostic_subset_submission_ready']
               and not j['execution_authorized'] for j in report['jobs'])
    assert report['jobs'][1]['spatial_scope'] == mod.access.read_json(draft)['jobs'][1]['spatial_scope']


@pytest.mark.parametrize('fault', ['boolean_only', 'checks', 'selected', 'message_hash',
    'concat_hash', 'file_identity', 'draft_binding', 'capture_binding', 'duplicate_role', 'missing_file'])
def test_tampered_flags_or_bound_sources_cannot_create_readiness(tmp_path, monkeypatch, fault):
    draft_path, gate_path = fixture(tmp_path, monkeypatch, masked=fault == 'boolean_only')
    gate = mod.access.read_json(gate_path)
    row = gate['reports'][1]
    if fault == 'boolean_only':
        row['selected_target_qualified'] = True; gate['all_numeric_targets_qualified'] = True
    if fault == 'checks': row['observations'][0]['checks']['parameter_matches'] = False
    if fault == 'selected': row['selected_message_index'] = True
    if fault == 'message_hash': row['observations'][0]['message_sha256'] = '0' * 64
    if fault == 'concat_hash': row['source_sha256'] = '0' * 64
    if fault == 'file_identity': row['source_files'][0]['sha256'] = '0' * 64
    if fault == 'draft_binding': gate['original_draft']['sha256'] = '0' * 64
    if fault == 'capture_binding': gate['native_capture_receipt']['sha256'] = '0' * 64
    if fault == 'duplicate_role': row['job_id'] = gate['reports'][0]['job_id']
    if fault == 'missing_file': row['source_files'] = []
    write(gate_path, gate)
    with pytest.raises((ValueError, mod.access.SafeMetadataError)):
        mod.build(draft_path, gate_path)


def test_CLI_writes_immutable_explicitly_blocked_receipt_with_zero_actions(tmp_path, monkeypatch, capsys):
    draft, gate = fixture(tmp_path, monkeypatch, masked=True)
    output = tmp_path / 'gate_runtime' / 'blocked.json'
    assert mod.main(['--draft', str(draft), '--probe-gate', str(gate), '--output', str(output)]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result['status'] == 'BLOCKED' and result['network_requests'] == result['jobs_submitted'] == 0
    before = output.read_bytes()
    assert mod.main(['--draft', str(draft), '--probe-gate', str(gate), '--output', str(output)]) == 2
    assert output.read_bytes() == before
    with pytest.raises(ValueError, match='separate_runtime'):
        mod.main(['--draft', str(draft), '--probe-gate', str(gate), '--output', str(tmp_path / 'not_runtime.json')])
