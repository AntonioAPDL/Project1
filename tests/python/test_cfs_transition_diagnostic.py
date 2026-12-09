"""Offline encoded-time, ancestry, reservation and exception-scope tests."""
import copy
from datetime import datetime, timedelta
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import cfs_transition_diagnostic as m
import test_cfs_fixed_spatial as fixture
import test_gdex_cfs_subset_capture as post_fixture


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def denied(*a, **k):
        pytest.fail('Transition diagnostic test attempted network')
    monkeypatch.setattr(socket.socket, 'connect', denied)
    monkeypatch.setattr(socket, 'create_connection', denied)


def source_file(tmp_path, name, value):
    path = tmp_path / name
    path.write_text(json.dumps(value, sort_keys=True))
    return path


def setup_plan(tmp_path, monkeypatch):
    monkeypatch.setattr(m.fixed, 'verify_recipe_evidence', lambda value: value)
    monkeypatch.setattr(m, 'validate_date_filter_evidence', lambda value: None)
    recipe = fixture.make_recipe(); recipe_path = source_file(tmp_path, 'recipe.json', recipe)
    readiness = source_file(tmp_path, 'readiness.json', {'kind': 'cfs_combined_source_readiness', 'overall_disposition': 'HOLD'})
    exception = source_file(tmp_path, 'exception.json', {'kind': 'cfs_transition_diagnostic_exception',
        'readiness': m.access.identity(readiness), 'purpose': 'finite_native_transition_observation_only',
        'overrides_historical_eligibility': False, 'full_history_authorized': False,
        'source_adopted': False, 'model_fits_started': 0})
    rows = []; templates = []
    for dataset, spec in m.original.DATASETS.items():
        for variable, rule in m.original.VARIABLES.items():
            level = {'level': rule['level'], 'level_value': rule['value'],
                'level_description': 'Depth below land surface' if variable == 'soil' else 'Ground or water surface',
                'units': 'm' if variable == 'soil' else '~'}
            row = {'param': rule['param'], 'param_description': rule['description'],
                'product': rule['product'], 'gridproj': 'gaussLatLon', 'griddef': spec['griddef'],
                'native_format': 'WMO_GRIB2', 'levels': [level],
                'start_date': 197901010100 if dataset == 'd093001' else 201101010100,
                'end_date': 201101010000 if dataset == 'd093001' else 202612010000}
            index = len(rows); rows.append(row)
            templates.append({'id': dataset + variable, 'dataset': dataset, 'variable': variable,
                'control': {'dataset': spec['legacy'], 'date': spec['day'].replace('-', '') + '0000/to/' + spec['day'].replace('-', '') + '0600',
                    'param': rule['param'], 'level': rule['control_level'], 'product': rule['product'],
                    'gridproj': 'gaussLatLon', 'griddef': spec['griddef'], **m.original.BBOX},
                'selected_metadata': {'row_json_pointer': '/data/data/' + str(index),
                    'row': row, 'row_sha256': m.capture.sha(m.capture.canonical(row)), 'selected_level': level}})
    body = source_file(tmp_path, 'metadata.json', {'status': 'ok', 'http_response': 200, 'error_messages': [], 'data': {'data': rows}})
    for template in templates:
        template['selected_metadata']['body'] = m.access.identity(body)
    draft = source_file(tmp_path, 'draft.json', {'kind': 'gdex_cfs_four_diagnostic_subset_drafts', 'source_adopted': False, 'jobs': templates})
    proof = source_file(tmp_path, 'day.json', {})
    return m.make_plan(draft, recipe_path, readiness, exception, proof)


def job_for(sample, variable='soil'):
    recipe = fixture.make_recipe()
    window = next(window for window in m.WINDOWS if any(target['id'] == sample for target in window['targets']))
    return {'dataset': window['dataset'], 'variable': variable, 'targets': copy.deepcopy(window['targets']),
            'spatial_selection': m.fixed.selection_for(recipe, window['dataset'], variable)}


def native_field(sample, variable='soil', *, ref_shift=0, lead=6, process=82, soil_depth=.1):
    import eccodes as codes
    job = job_for(sample, variable)
    target = next(target for target in job['targets'] if target['id'] == sample)
    reference = datetime.fromisoformat(target['reference_utc']) + timedelta(hours=ref_shift)
    raw = fixture.native_fixture(job['dataset'], soil=variable == 'soil')
    handle = codes.codes_new_from_message(raw)
    try:
        codes.codes_set(handle, 'dataDate', int(reference.strftime('%Y%m%d')))
        codes.codes_set(handle, 'dataTime', int(reference.strftime('%H%M')))
        codes.codes_set(handle, 'generatingProcessIdentifier', process)
        if variable == 'soil':
            codes.codes_set(handle, 'forecastTime', lead)
            codes.codes_set(handle, 'scaledValueOfSecondFixedSurface', round(soil_depth * 10))
        else:
            codes.codes_set(handle, 'startStep', 0)
            codes.codes_set(handle, 'endStep', lead)
        return codes.codes_get_message(handle)
    finally:
        codes.codes_release(handle)


@pytest.mark.parametrize('sample', ['year_end_before', 'year_start_after', 'march_before', 'march_after'])
@pytest.mark.parametrize('variable', m.VARIABLES)
def test_exact_native_reference_valid_grid_layer_and_operator(sample, variable):
    result = m.decode(native_field(sample, variable), job_for(sample, variable))
    target = next(target for window in m.WINDOWS for target in window['targets'] if target['id'] == sample)
    assert result['time']['reference_utc'] == target['reference_utc']
    assert result['time']['end_utc'] == target['valid_utc']
    assert result['operational_model_ancestry'] == result['original_monthly_parent_identity'] == 'UNKNOWN'
    assert result['subset_export_provenance_only'] is True
    selection = job_for(sample, variable)['spatial_selection']
    assert result['point']['global_row'] == selection['global_row']
    assert result['point']['global_column'] == selection['global_column']


def test_handoff_classification_uses_initialization_not_valid_endpoint():
    before = m.decode(native_field('march_before'), job_for('march_before'))
    after = m.decode(native_field('march_after', process=197), job_for('march_after'))
    assert before['time']['end_utc'] == m.cohort_time.HANDOFF.isoformat()
    assert before['announced_operational_timing'] == 'before_announced_operational_handoff'
    assert after['time']['reference_utc'] == m.cohort_time.HANDOFF.isoformat()
    assert after['announced_operational_timing'] == 'at_or_after_announced_operational_handoff'
    assert after['operational_model_ancestry'] == 'UNKNOWN'


@pytest.mark.parametrize('fault', ['reference', 'lead', 'layer', 'grid', 'variable'])
def test_wrong_encoded_native_contract_is_rejected(fault):
    job = job_for('year_start_after')
    raw = native_field('year_start_after', ref_shift=6 if fault == 'reference' else 0,
                       lead=3 if fault == 'lead' else 6, soil_depth=.4 if fault == 'layer' else .1)
    if fault == 'grid':
        raw = native_field('year_end_before')
    if fault == 'variable':
        raw = native_field('year_start_after', 'precipitation')
    with pytest.raises(ValueError):
        m.decode(raw, job)


def test_process_code_is_observed_without_becoming_operational_ancestry():
    result = m.decode(native_field('year_start_after', process=82), job_for('year_start_after'))
    assert result['generating_process_identifier_observed'] == 82
    assert result['announced_operational_timing'] == 'before_announced_operational_handoff'
    assert result['operational_model_ancestry'] == 'UNKNOWN'


def test_six_job_plan_has_exact_frozen_endpoints_and_common_selected_spatial_rule(tmp_path, monkeypatch):
    plan = setup_plan(tmp_path, monkeypatch)
    assert len(plan['jobs']) == 6
    assert sum(len(job['targets']) for job in plan['jobs']) == 8
    assert {job['control']['date'] for job in plan['jobs']} == {window['date'] for window in m.WINDOWS}
    assert plan['historical_eligibility'] == 'UNKNOWN'
    for job in plan['jobs']:
        assert set(job['control']) == m.original.CONTROL_KEYS
        assert 'oformat' not in job['control']
        assert float(job['control']['nlat']) - float(job['control']['slat']) == pytest.approx(.002)


@pytest.mark.parametrize('fault', ['reference', 'cell', 'conversion', 'window', 'budget', 'adopted'])
def test_altered_control_scope_or_budget_cannot_pass_plan_validation(tmp_path, monkeypatch, fault):
    plan = setup_plan(tmp_path, monkeypatch)
    if fault == 'reference':
        plan['jobs'][0]['targets'][0]['reference_utc'] = '2011-01-01T00:00:00+00:00'
    if fault == 'cell':
        plan['jobs'][0]['spatial_selection']['global_column'] += 1
    if fault == 'conversion':
        plan['jobs'][0]['control']['oformat'] = 'netCDF'
    if fault == 'window':
        plan['jobs'][0]['control']['date'] = '201101010000/to/201101020000'
    if fault == 'budget':
        plan['maximum_new_attempts'] += 1
    if fault == 'adopted':
        plan['source_adopted'] = True
    with pytest.raises(ValueError):
        m.validate_plan(plan)


def test_exception_cannot_clear_historical_hold_or_authorize_full_history():
    base = {'kind': 'cfs_transition_diagnostic_exception', 'readiness': {'sha256': 'x'},
        'purpose': 'finite_native_transition_observation_only', 'overrides_historical_eligibility': False,
        'full_history_authorized': False, 'source_adopted': False, 'model_fits_started': 0}
    m.diagnostic_exception(base, {'sha256': 'x'})
    for key in ('overrides_historical_eligibility', 'full_history_authorized', 'source_adopted'):
        with pytest.raises(ValueError):
            m.diagnostic_exception(dict(base, **{key: True}), {'sha256': 'x'})
    with pytest.raises(ValueError):
        m.diagnostic_exception(base, {'sha256': 'another readiness'})


def test_bootstrap_requires_every_necessary_frozen_module(tmp_path, monkeypatch):
    folder = tmp_path / 'sources'; folder.mkdir()
    for name in (*m.SOURCE_NAMES, 'campaign.json'):
        (folder / name).write_bytes(b'fixture')
    records = [m.access.identity(path) for path in folder.iterdir()]
    m.access.immutable_json(tmp_path / 'source_freeze.json', records)
    monkeypatch.setattr(m, '__file__', str(folder / 'cfs_transition_diagnostic.py'))
    m._bootstrap(tmp_path)
    (tmp_path / 'source_freeze.json').write_text(json.dumps(records[:-1]))
    with pytest.raises(ValueError, match='exact_frozen_module_set'):
        m._bootstrap(tmp_path)


def test_secret_bearing_wire_errors_are_reported_as_fixed_categories():
    secret = '?token=SYNTHETIC_PRIVATE_WIRE_TOKEN'
    assert secret not in m.safe_failure_code(OSError(secret))
    assert m.safe_failure_code(m.access.SafeMetadataError('job_metadata_capture_or_qualification_stopped')) == 'job_metadata_capture_or_qualification_stopped'
    assert secret not in m.safe_failure_code(m.access.SafeMetadataError(secret))


def transition_collector(tmp_path):
    original = post_fixture.collector(tmp_path)
    return m.TransitionCapture(original.root, policy=post_fixture.capture.validate_policy(original.policy),
        stage_baseline={'attempts': 0, 'charged_bytes': 0, 'B_logical_requests': 0}, pace_seconds=0)


def test_GET_stage_reservation_refuses_before_wire_and_preserves_ledger(tmp_path, monkeypatch):
    collector = transition_collector(tmp_path)
    task = {'id': 'transition_test', 'url': 'https://gdex.ucar.edu/test', 'method': 'GET',
        'category': 'metadata', 'metadata_only': True, 'max_body_bytes': 4096,
        'timeout_seconds': 30, 'headers': {'Accept-Encoding': 'identity'}}
    collector.register_manifest('transition_guard', [task], 'B')
    monkeypatch.setattr(m, 'MAX_NEW_CHARGED', 4095)
    collector.opener = lambda *a, **k: pytest.fail('Over-stage-cap GET reached wire')
    before = collector.snapshot()
    with pytest.raises(ValueError, match='prospective charged'):
        collector.fetch(task)
    after = collector.snapshot()
    assert after['attempts'] == before['attempts'] == 0
    assert after['reserved_bytes'] == after['active'] == 0


def test_POST_stage_reservation_refuses_before_wire_and_preserves_key_allowance(tmp_path, monkeypatch):
    collector = transition_collector(tmp_path)
    monkeypatch.setattr(m, 'MAX_NEW_CHARGED', m.submitter.CAP - 1)
    with pytest.raises(ValueError, match='prospective charged'):
        m.submitter.submit_once(collector, post_fixture.CONTROL, post_fixture.FAKE,
            package='B', wire=lambda *a, **k: pytest.fail('Over-stage-cap POST reached wire'))
    after = collector.snapshot()
    assert after['attempts'] == 0 and after['active'] == after['reserved_bytes'] == 0
    assert not after['packages']['B']['logical_keys']


def test_prospective_attempt_and_logical_caps_are_checked_before_wire(tmp_path, monkeypatch):
    collector = transition_collector(tmp_path)
    monkeypatch.setattr(m, 'MAX_NEW_ATTEMPTS', 0)
    with pytest.raises(ValueError, match='prospective attempt'):
        m.submitter.submit_once(collector, post_fixture.CONTROL, post_fixture.FAKE, package='B',
            wire=lambda *a, **k: pytest.fail('Over-stage-attempt POST reached wire'))
    assert collector.snapshot()['attempts'] == 0
    monkeypatch.setattr(m, 'MAX_NEW_ATTEMPTS', 32); monkeypatch.setattr(m, 'MAX_NEW_LOGICAL', 0)
    with pytest.raises(ValueError, match='prospective logical'):
        m.submitter.submit_once(collector, post_fixture.CONTROL, post_fixture.FAKE, package='B',
            wire=lambda *a, **k: pytest.fail('Over-stage-logical POST reached wire'))
    assert not collector.snapshot()['packages']['B']['logical_keys']


def test_six_accepted_jobs_need_distinct_provider_ids_and_exact_control_hashes(tmp_path, monkeypatch):
    plan = setup_plan(tmp_path, monkeypatch)
    folder = tmp_path / 'sources'; folder.mkdir()
    monkeypatch.setattr(m, '__file__', str(folder / 'cfs_transition_diagnostic.py'))
    manifest = {'plan': plan}; campaign = source_file(folder, 'campaign.json', manifest)
    rows = []
    for index, job in enumerate(plan['jobs']):
        request_id = str(10001 + index)
        body = source_file(tmp_path, 'body' + str(index) + '.json',
            {'status': 'ok', 'http_response': 200, 'error_messages': [], 'data': {'request_id': request_id}})
        raw = m.capture.canonical(job['control'])
        submission = source_file(tmp_path, 'submission' + str(index) + '.json',
            {'application_qualified': True, 'request_id': request_id,
             'request_body_sha256': m.capture.sha(raw), 'request_body_bytes': len(raw),
             'body': m.access.identity(body)})
        rows.append({'job': job['id'], 'request_id': request_id, 'receipt': m.access.identity(submission)})
    receipt = {'complete': True, 'campaign': m.access.identity(campaign), 'records': rows}
    assert len(m.accepted_jobs(manifest, receipt)) == 6
    repeated = copy.deepcopy(receipt); repeated['records'][1]['request_id'] = repeated['records'][0]['request_id']
    with pytest.raises(ValueError, match='distinct'):
        m.accepted_jobs(manifest, repeated)
    bad_submission = json.loads(Path(rows[0]['receipt']['path']).read_text())
    bad_submission['request_body_sha256'] = '0' * 64
    altered = source_file(tmp_path, 'altered_submission.json', bad_submission)
    bad = copy.deepcopy(receipt); bad['records'][0]['receipt'] = m.access.identity(altered)
    with pytest.raises(ValueError, match='control identity mismatch'):
        m.accepted_jobs(manifest, bad)
