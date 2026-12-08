"""Offline gate fixtures are synthetic and never establish source eligibility."""
import copy
import hashlib
import importlib.util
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


def fixed_fixture(tmp_path,monkeypatch,masked=False):
    draft_path,gate_path=fixture(tmp_path,monkeypatch)
    path=Path(__file__).with_name('test_inspect_gdex_cfs_probe_outputs.py')
    spec=importlib.util.spec_from_file_location('day_gate_fixed_recipe_fixture',path)
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    recipe=helper.synthetic_spatial_recipe();fixed=mod.inspector.fixed_spatial_module()
    # This fixture tests adapter wiring, with explicitly synthetic bitmap
    # claims. Separate native-generated tests exercise the real raw rebuild.
    monkeypatch.setattr(fixed,'verify_recipe_evidence',lambda value:value,raising=False)
    draft,gate=mod.access.read_json(draft_path),mod.access.read_json(gate_path)
    digest=fixed.recipe_digest(recipe)
    draft.update(spatial_recipe=recipe,spatial_recipe_sha256=digest)
    for job in draft['jobs']:
        helper.bind_spatial(job,recipe)
        report=next(row for row in gate['reports'] if row['job_id']==job['id'])
        selection=job['spatial_selection']
        report.update(spatial_selection=selection,spatial_recipe_sha256=digest)
        for retained in report['observations']:
            obs=retained['observation'];obs['spatial_selection']=copy.deepcopy(selection)
            obs['point'].update(latitude=selection['latitude'],normalized_longitude=selection['longitude'])
            if masked and job['dataset']=='d093001' and job['variable']=='soil':
                obs['point'].update(masked=True,value=None)
            checks,exact=mod.inspector._checks(job,obs,retained['native_subset_geometry'],recipe)
            retained.update(checks=checks,exact_target_time=exact,numeric_checks_passed=all(checks.values()))
        report['selected_target_qualified']=all(row['numeric_checks_passed'] for row in report['observations'])
    write(draft_path,draft)
    gate.update(original_draft=mod.access.identity(draft_path),spatial_recipe=recipe,spatial_recipe_sha256=digest,
        all_numeric_targets_qualified=all(row['selected_target_qualified'] for row in gate['reports']),
        execution_sources=[mod.access.identity(module.__file__) for module in
            (mod.inspector,mod.inspector.native,fixed,fixed.original)])
    write(gate_path,gate)
    return draft_path,gate_path


def test_bound_fixed_recipe_gate_produces_review_only_daily_plan(tmp_path,monkeypatch):
    draft_path,gate_path=fixed_fixture(tmp_path,monkeypatch)
    report=mod.build(draft_path,gate_path)
    assert report['status']=='READY_FOR_REVIEW' and report['runnable_plan_prepared']
    assert report['execution_authorized'] is False and report['jobs_submitted']==0
    assert report['spatial_recipe_sha256']==mod.inspector.fixed_spatial_module().recipe_digest(report['spatial_recipe'])
    assert all(job['spatial_recipe_sha256']==report['spatial_recipe_sha256']
               and job['daily_control_gate_passed'] and not job['diagnostic_subset_submission_ready']
               and not job['execution_authorized'] for job in report['jobs'])
    assert all('selected_fixed_cell_masked' in outcome for outcome in report['probe_outcomes'])
    assert report['source_adopted'] is False


def test_masked_fixed_cell_blocks_new_gate_without_relaxing_old_gate(tmp_path,monkeypatch):
    draft_path,gate_path=fixed_fixture(tmp_path,monkeypatch,masked=True)
    report=mod.build(draft_path,gate_path)
    assert report['status']=='BLOCKED' and report['blocked_reasons'][0]['reason']=='fixed_native_cell_masked'
    assert all(not job['daily_control_gate_passed'] for job in report['jobs'])
    gate=mod.access.read_json(gate_path);gate['all_numeric_targets_qualified']=True
    write(gate_path,gate)
    with pytest.raises(ValueError,match='aggregate_probe_gate_flag_changed'):mod.build(draft_path,gate_path)


@pytest.mark.parametrize('fault',['recipe_hash','recipe_body','job_selection','observation_selection','missing_dependency'])
def test_fixed_recipe_gates_refuse_unbound_cells_hashes_and_sources(tmp_path,monkeypatch,fault):
    draft_path,gate_path=fixed_fixture(tmp_path,monkeypatch)
    draft,gate=mod.access.read_json(draft_path),mod.access.read_json(gate_path)
    if fault=='recipe_hash':gate['spatial_recipe_sha256']='0'*64
    if fault=='recipe_body':gate['spatial_recipe']['radius_km']=30.
    if fault=='job_selection':
        draft['jobs'][0]['spatial_selection']['global_column']+=1
        write(draft_path,draft);gate['original_draft']=mod.access.identity(draft_path)
    if fault=='observation_selection':gate['reports'][0]['observations'][0]['observation']['spatial_selection']['recipe_sha256']='0'*64
    if fault=='missing_dependency':gate['execution_sources'].pop()
    write(gate_path,gate)
    with pytest.raises((ValueError,mod.access.SafeMetadataError)):mod.build(draft_path,gate_path)


def native_fixed_gate(tmp_path):
    codes=pytest.importorskip('eccodes')
    path=Path(__file__).with_name('test_inspect_gdex_cfs_probe_outputs.py')
    spec=importlib.util.spec_from_file_location('native_fixed_gate_fixture',path)
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    fixed=mod.inspector.fixed_spatial_module();jobs=[];captures=[];inputs=[]
    for dataset in mod.DAYS:
        for variable in ('precipitation','soil'):
            job=helper.job(dataset,variable)
            job['scientific_target']['expected_operator']='instantaneous' if variable=='soil' else 'mean_rate'
            job['control'].update(dataset=mod.LEGACY[dataset],griddef='native_fixture_grid',
                date=mod.DAYS[dataset].replace('-','')+'0000/to/'+mod.DAYS[dataset].replace('-','')+'0600')
            base=helper.generated_grib(job);parts=[]
            nearest=mod.inspector._observe_bounded_message(base)['point']['index']
            for end_hour in (0,6):
                reference=mod.inspector._stamp(mod.DAYS[dataset]+'T00:00:00Z')+mod.inspector.timedelta(hours=end_hour-6)
                handle=codes.codes_new_from_message(base)
                try:
                    codes.codes_set(handle,'dataDate',int(reference.strftime('%Y%m%d')))
                    codes.codes_set(handle,'dataTime',reference.hour*100)
                    if variable=='precipitation':
                        codes.codes_set(handle,'startStep',0);codes.codes_set(handle,'endStep',6)
                    else:codes.codes_set(handle,'forecastTime',6)
                    values=[.2]*codes.codes_get_long(handle,'numberOfPoints')
                    if dataset=='d093001' and variable=='soil':
                        values[nearest]=9999.;codes.codes_set(handle,'missingValue',9999.)
                        codes.codes_set(handle,'bitmapPresent',1)
                    codes.codes_set_values(handle,values);parts.append(codes.codes_get_message(handle))
                finally:codes.codes_release(handle)
            raw=b''.join(parts);output=tmp_path/(job['id']+'.grb2');output.write_bytes(raw)
            jobs.append(job);inputs.append((job,raw))
            captures.append({'job':job['id'],'filename':output.name,'body':mod.access.identity(output)})
    source=write(tmp_path/'source_fixture.json',{'scope':'synthetic native fixture'})
    original={'kind':'gdex_cfs_four_diagnostic_subset_drafts','jobs':jobs,'source_adopted':False,
        'model_fits_started':0,'metadata_sources':{'fixture':mod.access.identity(source)}}
    original_path=write(tmp_path/'original_native_draft.json',original)
    capture_path=write(tmp_path/'native_capture.json',{'kind':'gdex_four_job_native_capture',
        'complete':True,'records':captures,'source_adopted':False,'model_fits_started':0})
    recipe=fixed.build_recipe(original_path,capture_path)
    draft=copy.deepcopy(original)
    for job in draft['jobs']:helper.bind_spatial(job,recipe)
    draft.update(spatial_recipe=recipe,spatial_recipe_sha256=fixed.recipe_digest(recipe))
    draft_path=write(tmp_path/'new_fixed_native_draft.json',draft)
    by_id={job['id']:job for job in draft['jobs']}
    gate=mod.inspector.inspect_collection([(by_id[job['id']],raw) for job,raw in inputs],spatial_recipe=recipe)
    for report in gate['reports']:
        report['source_files']=[item['body'] for item in captures if item['job']==report['job_id']]
    gate.update(original_draft=mod.access.identity(draft_path),native_capture_receipt=mod.access.identity(capture_path),
        execution_sources=[mod.access.identity(module.__file__) for module in
            (mod.inspector,mod.inspector.native,fixed,fixed.original)])
    return draft_path,write(tmp_path/'native_fixed_gate.json',gate)


def test_actual_native_recipe_rebuild_precedes_review_gate(tmp_path):
    draft_path,gate_path=native_fixed_gate(tmp_path)
    report=mod.build(draft_path,gate_path)
    assert report['status']=='READY_FOR_REVIEW' and not report['execution_authorized']
    assert report['spatial_recipe']['geographic_suitability_approved'] is False
    assert report['source_adopted'] is False


def test_consistently_forged_bitmaps_selection_and_hash_cannot_pass_raw_recipe_gate(tmp_path,monkeypatch):
    draft_path,gate_path=native_fixed_gate(tmp_path)
    draft,gate=mod.access.read_json(draft_path),mod.access.read_json(gate_path)
    fixed=mod.inspector.fixed_spatial_module();recipe=gate['spatial_recipe']
    cohort=recipe['cohorts']['d093001'];nearest=cohort['radius_candidates'][0]
    assert not nearest['soil_supported']
    nearest['soil_supported']=True
    for sample in nearest['soil_samples']:sample['bitmap']=1
    cohort['selections']['soil']=fixed._descriptor('d093001','soil',nearest)
    fixed.validate_recipe(recipe)  # Semantic consistency alone is insufficient.
    digest=fixed.recipe_digest(recipe)
    draft.update(spatial_recipe=recipe,spatial_recipe_sha256=digest)
    for job in draft['jobs']:
        job.update(spatial_recipe_sha256=digest,spatial_selection=fixed.selection_for(recipe,job['dataset'],job['variable']))
    write(draft_path,draft)
    gate.update(spatial_recipe=recipe,spatial_recipe_sha256=digest,original_draft=mod.access.identity(draft_path))
    write(gate_path,gate)
    monkeypatch.setattr(mod.inspector,'_checks',lambda *a,**k:pytest.fail('Unverified recipe reached numeric flag checks'))
    with pytest.raises(ValueError):mod.build(draft_path,gate_path)
