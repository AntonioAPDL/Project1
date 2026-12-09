"""Fail-closed evidence decisions, point matching and offline reproducibility."""
import copy
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import cfs_source_readiness as mod

RULE = 'candidate_rolling_dminus2_00UTC_f54_f60_f66_f72_all31_physical_mean'


def put(tmp_path, name, value):
    path = tmp_path/name
    path.write_text(json.dumps(value))
    return mod.identity(path)


def reports(tmp_path, *, editions='UNKNOWN', selected=True, old_daily=True, complete=False, compatibility=False):
    edition = {'kind': mod.KINDS['edition_assessment'], 'schema_version': 1,
               'gates': {'documentary_anchor_integrity': 'PASS', 'native_field_semantics': 'PASS',
                         'historical_candidate_editions': editions, 'historical_candidate_publication_bounds': editions},
               'source_recipe_adopted': False, 'model_fits_started': 0}
    spatial = {'kind': mod.KINDS['spatial_assessment'], 'schema_version': 1, 'source_adopted': False,
               'candidates': [{'candidate_id': 'early_nearest_soil', 'dataset': 'd093001',
                               'global_row': 169, 'global_column': 762, 'sampled_soil_support': 'SUPPORTED',
                               'physical_support_screen': 'UNKNOWN', 'native_land_class': 'UNKNOWN',
                               'complete_history_support_qualified': complete},
                              {'candidate_id': 'modern_nearest_and_centroid_soil', 'dataset': 'd094001',
                               'global_row': 258, 'global_column': 1163, 'sampled_soil_support': 'SUPPORTED',
                               'complete_history_support_qualified': complete}]}
    history = {'kind': mod.KINDS['history_assessment'], 'schema_version': 1,
               'plan': {'GEFS_rolling_daily_targets': 821, 'GEFS_objects': 101804, 'history_contract': RULE},
               'complete_native_days': 821 if complete else 5,
               'counts': {'native_fields_retained_valid': 821*248 if complete else 1240},
               'source_recipe_adopted': False}
    request = {'kind': 'cfs_source_readiness_request', 'schema_version': 1,
               'edition_assessment': put(tmp_path, 'edition.json', edition),
               'spatial_assessment': put(tmp_path, 'spatial.json', spatial),
               'history_assessment': put(tmp_path, 'history.json', history)}
    if selected:
        decision = {'kind': mod.KINDS['decision_receipt'], 'schema_version': 1,
                    'spatial_assessment': request['spatial_assessment'], 'source_adopted': False,
                    'decisions': {'regional_representativeness': {'status': 'PASS',
                        'candidate_id': 'early_nearest_soil', 'interpretation': 'regional_covariate',
                        'basis': 'Fixed regional soil predictor selected with independent physical terrain evidence; not a basin mean'},
                        'historical_lead_rule': {'status': 'PASS', 'rule': RULE,
                            'basis': 'Rolling d−2 reproduces the first-target lead interpretation'}}}
        request['decision_receipt'] = put(tmp_path, 'decision.json', decision)
    rows = []
    for row, col in ((168, 761), (258, 1163)) if old_daily else ((169, 762), (258, 1163)):
        rows.append({'soil_global_row': row, 'soil_global_column': col,
                     'numerical_UTC_day_diagnostic_qualified': True,
                     'soil_native_records': 4, 'precipitation_native_records': 4,
                     'soil_depth_top_m': 0, 'soil_depth_bottom_m': .1,
                     'independent_reference': {'comparison_passed': True}})
    daily = {'kind': mod.KINDS['daily_operator_assessment'], 'daily': rows, 'source_adopted': False}
    request['daily_operator_assessment'] = put(tmp_path, 'daily.json', daily)
    if compatibility:
        record = {'kind': mod.KINDS['compatibility_assessment'], 'schema_version': 1,
                  'spatial_assessment': request['spatial_assessment'],
                  'qualification': {'status': 'PASS', 'common_day_count': 20,
                                    'variables_reviewed': ['precipitation', 'soil'],
                                    'conditions_reviewed': ['wet', 'dry'], 'fixed_transition_reviewed': True,
                                    'basis': 'Declared hypothetical reviewed multiday fixture; not real-data acceptance'}}
        request['compatibility_assessment'] = put(tmp_path, 'compatibility.json', record)
    request_ref = put(tmp_path, 'request.json', request)
    return Path(request_ref['path']), request


def replace_report(tmp_path, request, name, update):
    report = json.loads(Path(request[name]['path']).read_text())
    update(report)
    request[name] = put(tmp_path, name+'.json', report)
    return Path(put(tmp_path, 'request.json', request)['path'])


def test_actual_state_stays_hold_with_point_change_and_unknown_editions(tmp_path, monkeypatch):
    monkeypatch.setattr(socket, 'create_connection', lambda *a, **k: pytest.fail('Network attempted'))
    path, _ = reports(tmp_path)
    out = mod.evaluate(path)
    assert out['gates']['fixed_regional_representativeness']['status'] == 'PASS'
    assert out['gates']['selected_point_daily_operator']['status'] == 'UNKNOWN'
    assert '(169,762)' in out['gates']['selected_point_daily_operator']['basis']
    assert out['gates']['historical_numerical_editions']['status'] == 'UNKNOWN'
    assert out['gates']['historical_publication_bounds']['status'] == 'UNKNOWN'
    assert out['gates']['multi_day_source_compatibility']['status'] == 'UNKNOWN'
    assert out['gates']['rolling_history_native_coverage']['status'] == 'UNKNOWN'
    assert out['stages']['new_temporal_pilot']['disposition'] == 'HOLD'
    assert out['source_adopted'] is False and out['model_fits_started'] == 0
    assert out['network_requests'] == out['new_temporal_jobs_launched'] == 0
    assert out == mod.evaluate(path)  # no wall-clock discovery or mutable-controller intake


def test_unknown_native_land_is_not_permanent_veto_on_reasoned_regional_proxy(tmp_path):
    path, _ = reports(tmp_path, editions='PASS')
    out = mod.evaluate(path)
    assert out['gates']['fixed_regional_representativeness']['status'] == 'PASS'
    assert out['stages']['new_temporal_pilot']['status'] == 'PASS'
    assert out['stages']['new_temporal_pilot']['launch_authorized_by_this_evaluator'] is False
    assert out['stages']['full_history_preparation']['status'] == 'UNKNOWN'


def test_all_sampled_and_numerical_gates_still_cannot_certify_complete_input_release(tmp_path):
    path, _ = reports(tmp_path, editions='PASS', old_daily=False, complete=True, compatibility=True)
    out = mod.evaluate(path)
    assert out['unmet_gates'] == ['full_history_edition_and_availability_coverage']
    assert out['overall_disposition'] == 'HOLD'
    assert out['stages']['new_temporal_pilot']['status'] == 'PASS'
    assert out['stages']['full_history_preparation']['status'] == 'PASS'
    assert out['stages']['complete_input_release']['status'] == 'UNKNOWN'
    assert out['stages']['complete_input_release']['unmet_gates'] == ['full_history_edition_and_availability_coverage']
    coverage = out['gates']['full_history_edition_and_availability_coverage']
    assert coverage['scope'] == 'complete_period_source_edition_and_publication_eligibility'
    assert 'origin role and information deadline' in coverage['basis']
    assert out['source_adopted'] is False and out['full_history_preparation_launched'] is False


def test_earlier_fixed_point_full_day_can_supply_correct_selected_point(tmp_path):
    path, req = reports(tmp_path)
    def actual_fixed_schema(r):
        r['kind'] = mod.FIXED_DAILY_KIND
        r['spatial_selections'] = {}
        r['reports'] = []
        for row, name, dataset, target in zip(r['daily'], ['early', 'modern'], ['d093001', 'd094001'], ['1993-01-01', '2020-09-30']):
            row.update(target_date=target)
            r['spatial_selections'][name] = {'dataset': dataset,
                'global_row': 169 if dataset == 'd093001' else row['soil_global_row'],
                'global_column': 762 if dataset == 'd093001' else row['soil_global_column']}
            row.pop('soil_global_row')
            row.pop('soil_global_column')
            r['reports'].append({'job': name, 'variable': 'soil', 'dataset': dataset, 'target_date': target,
                                 'selected_count': 4, 'native_parameter_records_qualified': True})
    path = replace_report(tmp_path, req, 'daily_operator_assessment', actual_fixed_schema)
    out = mod.evaluate(path)
    assert out['gates']['selected_point_daily_operator']['status'] == 'PASS'
    assert out['stages']['new_temporal_pilot']['disposition'] == 'HOLD'  # edition/publication remain unknown


def test_without_explicit_selection_no_automatic_node_choice(tmp_path):
    path, _ = reports(tmp_path, selected=False)
    out = mod.evaluate(path)
    assert out['selected_candidate_id'] is None
    assert out['gates']['fixed_regional_representativeness']['status'] == 'UNKNOWN'


@pytest.mark.parametrize('change', ['hash', 'bytes', 'kind', 'schema', 'adopted', 'fits', 'relative_path'])
def test_refuses_invalid_or_changed_bound_report(tmp_path, change):
    path, req = reports(tmp_path)
    if change == 'hash':
        Path(req['edition_assessment']['path']).write_text('{}')
    elif change == 'bytes':
        req['edition_assessment']['bytes'] += 1
        path = Path(put(tmp_path, 'request.json', req)['path'])
    elif change == 'relative_path':
        req['edition_assessment']['path'] = 'edition.json'
        path = Path(put(tmp_path, 'request.json', req)['path'])
    else:
        update = {'kind': 'other', 'schema_version': 2, 'source_recipe_adopted': True, 'model_fits_started': 1}
        field = {'kind': 'kind', 'schema': 'schema_version', 'adopted': 'source_recipe_adopted', 'fits': 'model_fits_started'}[change]
        path = replace_report(tmp_path, req, 'edition_assessment', lambda r: r.update({field: update[field]}))
    with pytest.raises(ValueError):
        mod.evaluate(path)


def test_fail_is_distinct_from_missing_evidence(tmp_path):
    path, req = reports(tmp_path)
    path = replace_report(tmp_path, req, 'edition_assessment', lambda r: r['gates'].update(native_field_semantics='FAIL'))
    out = mod.evaluate(path)
    assert out['gates']['native_field_semantics']['status'] == 'FAIL'
    assert out['stages']['new_temporal_pilot']['status'] == 'FAIL'
    assert out['stages']['new_temporal_pilot']['disposition'] == 'HOLD'


def test_single_common_soil_case_cannot_accept_multiday_compatibility(tmp_path):
    path, req = reports(tmp_path, editions='PASS', old_daily=False, compatibility=True)
    path = replace_report(tmp_path, req, 'compatibility_assessment', lambda r: r['qualification'].update(common_day_count=1))
    with pytest.raises(ValueError, match='more than one'):
        mod.evaluate(path)


@pytest.mark.parametrize('mutation', ['wrong_spatial', 'basin_mean', 'unsupported', 'unknown_candidate', 'wrong_rule'])
def test_rejects_unqualified_or_mismatched_explicit_decisions(tmp_path, mutation):
    path, req = reports(tmp_path)
    def alter(r):
        d = r['decisions']['regional_representativeness']
        if mutation == 'wrong_spatial':
            r['spatial_assessment'] = req['edition_assessment']
        elif mutation == 'basin_mean':
            d['interpretation'] = 'complete_basin_mean'
        elif mutation == 'unsupported':
            d['basis'] = ''
        elif mutation == 'unknown_candidate':
            d['candidate_id'] = 'unexamined_cell'
        else:
            r['decisions']['historical_lead_rule']['rule'] = 'another_lead'
    path = replace_report(tmp_path, req, 'decision_receipt', alter)
    with pytest.raises(ValueError):
        mod.evaluate(path)


def test_inconsistent_native_daily_coverage_is_rejected(tmp_path):
    path, req = reports(tmp_path, complete=True)
    path = replace_report(tmp_path, req, 'history_assessment', lambda r: r['counts'].update(native_fields_retained_valid=1240))
    with pytest.raises(ValueError, match='field counts'):
        mod.evaluate(path)


def test_output_refuses_overwrite(tmp_path, capsys):
    path, _ = reports(tmp_path)
    output = tmp_path/'assessment.json'
    mod.main(['--request', str(path), '--output', str(output)])
    assert json.loads(output.read_text())['overall_disposition'] == 'HOLD'
    with pytest.raises(FileExistsError):
        mod.main(['--request', str(path), '--output', str(output)])
