"""Offline source binding and scientific scope of the four CFS subset drafts."""
import copy
import importlib.util
import json
import math
from pathlib import Path
import socket

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/prepare_gdex_cfs_subset_probes.py'
SPEC = importlib.util.spec_from_file_location('cfs_subset_drafts', SCRIPT)
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


def write(path, value):
    path.write_bytes(m.canonical(value))
    return path


@pytest.fixture
def fixture(tmp_path, monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Offline builder attempted network'))
    selectors = {'kind': 'cfs_exact_selector_execution', 'complete': True,
        'source_adopted': False, 'native_fields': 0, 'model_fits': 0, 'results': []}
    templates = {'all_metadata_complete': True, 'source_adopted': False,
        'subset_submitted': False, 'native_downloaded': False, 'records': []}
    bodies = {}
    for ds, cfg in m.DATASETS.items():
        rows = []
        for variable, rule in m.VARIABLES.items():
            row = {'param': rule['param'], 'param_description': rule['description'],
                'product': rule['product'], 'native_format': 'WMO_GRIB2',
                'gridproj': 'gaussLatLon', 'griddef': cfg['griddef'],
                'start_date': 197901010000 if ds == 'd093001' else 201101010000,
                'end_date': 201101010000 if ds == 'd093001' else 202612010000,
                'levels': [{'level': rule['level'], 'level_value': rule['value'],
                    'level_description': 'Ground or water surface' if variable == 'precipitation'
                        else 'Depth below land surface'}]}
            if variable == 'precipitation':
                row.update(units='kg m^-2 s^-1', standard_name='precipitation_flux')
            else:
                row['levels'][0]['units'] = 'm'
            rows.append(row)
        payload = {'status': 'ok', 'http_response': 200, 'error_messages': [],
            'data': {'dsid': ds, 'subsetting_available': True, 'data': rows}}
        path = write(tmp_path / (ds+'.json'), payload)
        bodies[ds] = path
        selectors['results'].append({'dataset': ds, 'body': m.identity(path)})
        template = '\n'.join(['dataset='+cfg['legacy'], 'date=x', 'param=TMP',
            'level=ISBL:700/500', '#oformat=netCDF', '#product=Analysis',
            '#nlat=60', '#slat=-25', '#wlon=-170', '#elon=-30',
            'gridproj=latLon', 'griddef=example', 'targetdir=/glade/scratch'])+'\n'
        body = {'status': 'ok', 'http_response': 200, 'error_messages': [],
            'data': {'template': template}}
        path = write(tmp_path / (ds+'_template.json'), body)
        templates['records'].append({'url': f'https://gdex.ucar.edu/api/control_file_template/{ds}/',
            'complete': True, 'body': m.identity(path)})
    sp = write(tmp_path/'selectors.json', selectors)
    tp = write(tmp_path/'templates.json', templates)
    readme = tmp_path/'provider.md'
    readme.write_text('Control File Template\nPOST https://gdex.ucar.edu/api/submit\n')
    return sp, tp, readme, bodies


def revise_metadata(fixture, mutator, dataset='d093001'):
    selectors, _, _, bodies = fixture
    payload = m.read(bodies[dataset]); mutator(payload)
    write(bodies[dataset], payload)
    receipt = m.read(selectors)
    for result in receipt['results']:
        if result['dataset'] == dataset:
            result['body'] = m.identity(bodies[dataset])
    write(selectors, receipt)


def test_exact_four_source_bound_drafts_preserve_scientific_and_execution_boundaries(fixture):
    result = m.build(*fixture[:3])
    assert [job['id'] for job in result['jobs']] == ['cfs_early_prate_probe',
        'cfs_early_soil_probe', 'cfs_modern_prate_probe', 'cfs_modern_soil_probe']
    assert result['network_requests'] == result['jobs_submitted'] == result['model_fits_started'] == 0
    assert not result['credentials_read'] and not result['source_adopted']
    assert result['maximum_listed_output_bytes_all_jobs'] == 8388608
    for job in result['jobs']:
        control = job['control']
        assert set(control) == {'dataset', 'date', 'param', 'level', 'product',
            'gridproj', 'griddef', 'nlat', 'slat', 'wlon', 'elon'}
        assert control['dataset'] == ('ds093.1' if job['dataset']=='d093001' else 'ds094.1')
        assert control['date'] == ('199301010000/to/199301010600' if job['dataset']=='d093001'
            else '202009300000/to/202009300600')
        assert control['param'] == ('PRATE' if job['variable']=='precipitation' else 'SOILW')
        assert control['level'] == ('SFC:0' if job['variable']=='precipitation' else 'DBLL:0.1,0')
        assert 'oformat' not in control and 'targetdir' not in control
        assert job['diagnostic_subset_submission_ready'] and not job['native_semantics_qualified']
        assert job['native_output_policy']['required_actual_format'] == 'WMO_GRIB2'
        assert job['native_output_policy']['native_output_format_selection_qualified'] is False
        assert job['scientific_target']['date_control_semantics'].startswith('UNKNOWN')
        assert job['historical_edition'] == job['historical_publication'] == 'UNKNOWN'
        assert not job['spatial_scope']['ocean_or_mask_replacement_authorized']


def test_metadata_pointers_and_hashes_reproduce_actual_selected_rows(fixture):
    result = m.build(*fixture[:3])
    for job in result['jobs']:
        binding = job['selected_metadata']
        payload = m.bound_body(binding['body'])
        row = payload['data']['data'][int(binding['row_json_pointer'].rsplit('/',1)[1])]
        assert row == binding['row']
        assert m.hashlib.sha256(m.canonical(row)).hexdigest() == binding['row_sha256']
        level_index = int(binding['level_json_pointer'].rsplit('/',1)[1])
        assert row['levels'][level_index] == binding['selected_level']
    assert result['metadata_sources']['selectors'] == m.identity(fixture[0])
    assert result['metadata_sources']['builder'] == m.identity(SCRIPT)


@pytest.mark.parametrize('fault', ['liquid_only', 'wrong_layer', 'shifted_depth', 'one_hour_average',
    'wrong_grid', 'coarse_grid_only', 'wrong_units', 'convective', 'non_GRIB', 'wrong_dates',
    'missing', 'duplicate', 'dataset', 'empty_groups', 'mixed_error'])
def test_scientifically_different_or_ambiguous_source_rows_cannot_be_submitted(fixture, fault):
    def mutate(payload):
        rows = payload['data']['data']
        if fault == 'liquid_only': rows[1]['param'] = 'SOILL'
        if fault == 'wrong_layer': rows[1]['levels'][0]['level_value'] = '0.4,0.1'
        if fault == 'shifted_depth': rows[1]['levels'][0]['level_value'] = '0,0.1'
        if fault == 'one_hour_average': rows[0]['product'] = '1-hour Average (initial+5 to initial+6)'
        if fault == 'wrong_grid': rows[0]['gridproj'] = 'latLon'
        if fault == 'coarse_grid_only': rows[0]['griddef'] = '192:94:88.542N:0E:88.542S:358.125E:1.875:47'
        if fault == 'wrong_units': rows[0]['units'] = 'kg m^-2'
        if fault == 'convective': rows[0]['standard_name'] = 'convective_precipitation_flux'
        if fault == 'non_GRIB': rows[0]['native_format'] = 'netCDF'
        if fault == 'wrong_dates': rows[0]['start_date'] = 200001010000
        if fault == 'missing': rows.pop()
        if fault == 'duplicate': rows.append(copy.deepcopy(rows[0]))
        if fault == 'dataset': payload['data']['dsid'] = 'd094001'
        if fault == 'empty_groups': payload['data']['data'] = []
        if fault == 'mixed_error': payload['messages'] = ['error']
    revise_metadata(fixture, mutate)
    with pytest.raises(ValueError): m.build(*fixture[:3])


def test_row_order_is_not_a_selector_and_coarser_alternatives_do_not_replace_native_rows(fixture):
    def mutate(payload):
        rows = payload['data']['data']
        coarse = copy.deepcopy(rows[0]); coarse['griddef'] = '192:94:88.542N:0E:88.542S:358.125E:1.875:47'
        rows[:] = [coarse, rows[1], rows[0]]
    revise_metadata(fixture, mutate)
    result = m.build(*fixture[:3])
    assert result['jobs'][0]['selected_metadata']['row_json_pointer'] == '/data/data/2'
    assert result['jobs'][1]['selected_metadata']['row_json_pointer'] == '/data/data/1'


def test_changed_source_body_is_refused_before_row_selection(fixture):
    fixture[3]['d093001'].write_text('{}')
    with pytest.raises(ValueError, match='identity changed'):m.build(*fixture[:3])


@pytest.mark.parametrize('fault', ['undocumented_key', 'other_dataset', 'netCDF_only_protocol', 'incomplete'])
def test_template_protocol_and_capture_evidence_are_required(fixture, fault):
    if fault == 'netCDF_only_protocol':
        fixture[2].write_text('No provider submission protocol retained')
    else:
        receipt = m.read(fixture[1])
        if fault == 'incomplete': receipt['all_metadata_complete'] = False
        else:
            body = receipt['records'][0]['body']; payload = m.bound_body(body)
            text = payload['data']['template']
            if fault == 'undocumented_key':text = text.replace('#product=Analysis\n', '')
            if fault == 'other_dataset':text = text.replace('dataset=ds093.1', 'dataset=ds094.1')
            payload['data']['template'] = text; write(Path(body['path']), payload)
            receipt['records'][0]['body'] = m.identity(body['path'])
        write(fixture[1], receipt)
    with pytest.raises(ValueError):m.build(*fixture[:3])


def test_gaussian_geometry_matches_independent_closed_form_small_grids():
    assert m.gaussian_latitudes(2) == pytest.approx([math.degrees(math.asin(1/math.sqrt(3))),
        -math.degrees(math.asin(1/math.sqrt(3)))], abs=1e-12)
    x = [math.sqrt((3+2*math.sqrt(6/5))/7), math.sqrt((3-2*math.sqrt(6/5))/7)]
    expected = [math.degrees(math.asin(value)) for value in x+[-x[1],-x[0]]]
    assert m.gaussian_latitudes(4) == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize('dataset,longitude', [('d093001',-122.1875), ('d094001',-122.11363636363636)])
def test_fixed_bbox_contains_the_advertised_geometric_nearest_without_mask_substitution(dataset, longitude):
    scope = m.spatial_scope(m.DATASETS[dataset]); cell = scope['advertised_geometry_nearest']
    assert cell['longitude'] == pytest.approx(longitude, abs=1e-10)
    assert 36.8 < cell['latitude'] < 37.3
    assert scope['native_cell_identity_qualified'] is False
    assert scope['require_actual_native_nearest_and_bbox_check'] is True


def test_box_that_omits_nearest_cell_is_not_rescued_by_another_cell(monkeypatch):
    monkeypatch.setattr(m, 'BBOX', dict(m.BBOX, slat='38', nlat='39'))
    with pytest.raises(ValueError, match='omits the nearest'):m.spatial_scope(m.DATASETS['d093001'])


def test_immutable_runtime_output_and_cli_do_not_submit_or_read_credentials(fixture, tmp_path, capsys):
    output = tmp_path/'evidence_runtime'/'draft.json'
    args = ['--selector-receipt',str(fixture[0]),'--template-receipt',str(fixture[1]),
        '--provider-readme',str(fixture[2]),'--output',str(output)]
    assert m.main(args) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed['network_requests'] == printed['jobs_submitted'] == 0 and not printed['credentials_read']
    before = output.read_bytes(); assert m.main(args) == 0
    assert output.read_bytes() == before
    altered = m.read(output); altered['jobs'][0]['control']['param'] = 'TMP'
    with pytest.raises(ValueError, match='overwrite'):m.write_immutable(output, altered)
    with pytest.raises(ValueError, match='outside Git'):m.write_immutable(tmp_path/'repo'/'draft.json', altered)
