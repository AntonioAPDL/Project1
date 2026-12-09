"""Date/edition scope, retained selector limits and finite handoff checks."""
import copy
import json
from pathlib import Path
import socket
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
import weather_pilot_eligibility as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Offline test attempted network'))


def coverage():
    return {'kind': m.KINDS['coverage_report'], 'candidate_daily_history_start': '1993-01-01',
            'candidate_daily_history_end': '2020-09-25', 'complete_daily_targets_required': 10130,
            'coverage_matrix': [{'cohort_id': c, 'variable': v, 'collection': 'd093001' if c == 'C1' else 'd094001',
                                 'numerical_edition': 'UNKNOWN', 'release_bound': 'UNKNOWN',
                                 'candidate_bound_release_upper_utc': None}
                                for c in ('C1', 'C2', 'C3') for v in ('prate', 'soilm1')]}


def study():
    return json.loads((ROOT/'config/calibration_input_preparation_20261207.json').read_text())


def draft():
    jobs = []
    for dataset in ('d093001', 'd094001'):
        for variable in ('precipitation', 'soil'):
            control = {'dataset': 'ds093.1' if dataset == 'd093001' else 'ds094.1',
                'date': '202009300000/to/202009300600', 'nlat': '37.3', 'slat': '36.8',
                'wlon': '-122.4', 'elon': '-121.8', 'griddef': 'native', 'gridproj': 'gaussLatLon',
                'level': 'DBLL:0.1,0' if variable == 'soil' else 'SFC:0',
                'param': 'SOILW' if variable == 'soil' else 'PRATE',
                'product': '6-hour Forecast' if variable == 'soil' else '6-hour Average (initial+0 to initial+6)'}
            jobs.append({'dataset': dataset, 'variable': variable, 'control': control,
                         'selected_metadata': {'row': {'start_date': 201101010000, 'end_date': 202612010000}}})
    return {'jobs': jobs}


@pytest.fixture
def local_selectors(monkeypatch):
    calls = []
    def crosswalk(job):
        calls.append((job['dataset'], job['variable']))
        return {'numeric_diagnostic_only': True, 'physical_crosswalk_approved': False}
    monkeypatch.setattr(m.analyzer, 'metadata_crosswalk', crosswalk)
    monkeypatch.setattr(m.fixed, 'selection_for', lambda recipe, ds, var:
        {'dataset': ds, 'global_row': 258, 'global_column': 1163,
         'latitude': 37.10391124071613, 'longitude': -122.11363636363637})
    return calls


def comparison():
    return {'registered_nine_target_manifest': [{'target_date': d} for d in m.compatibility.TARGETS],
            'observed_common_days': [{'target_date': '2020-09-30'}]}


def test_exact_forty_rows_do_not_expand_six_prefix_cells(local_selectors):
    scope, rows, cfs, gefs = m.source_matrix(comparison(), coverage(), draft(), study(), {})
    assert scope['daily_targets'] == 10130
    assert scope['all_later_CFS_diagnostic_editions_covered'] is False
    assert len(rows) == 40 and len(cfs) == 18 and len(gefs) == 992
    assert len(local_selectors) == 20  # both variables, nine proposed days and one existing overlap
    assert all(r['older_six_cells_qualify_this_value'] is False for r in rows)
    after_prefix = [r for r in rows if r['source'] == 'CFS' and r['target_date'] > '2020-09-25']
    assert len(after_prefix) == 18
    assert all(r['older_prefix_edition_scope'] == 'OUTSIDE_REQUESTED_PREFIX_SCOPE' for r in after_prefix)
    assert all(r['numerical_edition'] == r['publication_before_applicable_origin'] == 'UNKNOWN' for r in rows)
    assert all(c['launch_authorized'] is False for c in cfs)
    assert all(c['control']['dataset'] == 'ds094.1' and 'oformat' not in c['control'] for c in cfs)


def test_2021_2022_diagnostics_need_separate_edition_and_publication(local_selectors):
    _, rows, _, _ = m.source_matrix(comparison(), coverage(), draft(), study(), {})
    later = [r for r in rows if r['source'] == 'CFS' and r['target_date'] >= '2021-01-01']
    assert len(later) == 10
    assert all('even a future PASS' in r['scope_explanation'] for r in later)
    assert all(r['eligible_for_calibration_or_source_correction'] == 'UNKNOWN' for r in later)


def test_sep25_has_no_unqualified_31_member_requests(local_selectors):
    _, rows, _, gefs = m.source_matrix(comparison(), coverage(), draft(), study(), {})
    early = [r for r in rows if r['source'] == 'GEFS' and r['target_date'] == '2020-09-25']
    assert len(early) == 2
    assert all(r['common_31_member_version_contract'] == 'UNKNOWN_PRE_UPGRADE_ISSUE' for r in early)
    assert all('2020-09-23T00:00:00Z' in r['planned_issue_or_reference_times_utc'] for r in early)
    assert all(g['target_date'] != '2020-09-25' for g in gefs)
    assert len({g['target_date'] for g in gefs}) == 8
    assert len({g['object_url'] for g in gefs}) == 992


def test_existing_overlap_numeric_pass_is_distinct_from_source_eligibility(local_selectors):
    _, rows, _, _ = m.source_matrix(comparison(), coverage(), draft(), study(), {})
    existing = [r for r in rows if r['target_date'] == '2020-09-30']
    assert len(existing) == 4
    assert all(r['native_numerical_day'] == 'PASS' for r in existing)
    assert all(r['eligible_for_calibration_or_source_correction'] == 'UNKNOWN' for r in existing)
    assert all(r['origin'] == '2021-01-23' and r['role'] == 'calibration' for r in existing)
    assert all(r['information_deadline_utc'] == '2021-01-23T23:59:00Z' for r in existing)


def test_named_monthly_collection_conflicts_with_three_first_origins(local_selectors):
    _, rows, _, _ = m.source_matrix(comparison(), coverage(), draft(), study(), {},
        cadence={'primary_anchor_verified': True})
    conflicts = [r for r in rows if r['source'] == 'CFS'
                 and r['selected_monthly_collection_availability']['candidate_use_at_first_origin'] == 'FAIL']
    assert len(conflicts) == 6
    assert {r['target_date'] for r in conflicts} == {'2021-03-01', '2021-07-15', '2022-01-01'}
    assert all(r['numerical_edition'] == r['eligible_for_calibration_or_source_correction'] == 'UNKNOWN' for r in conflicts)
    assert all(r['selected_monthly_collection_availability']['source_agnostic_failure_claimed'] is False for r in conflicts)
    assert all(r['selected_monthly_collection_availability']['later_origin_remapping_automatic'] is False for r in conflicts)
    dec31 = next(r for r in rows if r['source'] == 'CFS' and r['target_date'] == '2021-12-31')
    assert dec31['selected_monthly_collection_availability']['candidate_use_at_first_origin'] == 'UNKNOWN'
    assert dec31['selected_monthly_collection_availability']['documented_monthly_collection_cadence'] == 'NO_CURRENT_MONTH_CONFLICT'


def test_fixed_production_prefix_has_no_current_month_conflict():
    gate = m.monthly_cadence_gate('2020-09-25', m.first_origin(study(), '2020-09-25'),
        {'primary_anchor_verified': True})
    assert gate['documented_monthly_collection_cadence'] == 'NO_CURRENT_MONTH_CONFLICT'
    assert gate['candidate_use_at_first_origin'] == gate['exact_release_upper_bound'] == 'UNKNOWN'


def test_cadence_diagnosis_requires_actual_primary_anchor(tmp_path):
    source = tmp_path/'source.html'
    source.write_text('monthly data are not available until a few days into the subsequent month')
    ref = m.evidence.identity(source)
    assessment = {'claims': [{'id': 'monthly_delay', 'scope': 'release_cadence_not_hard_upper_bound',
                             'selections': [{'source_id': 'ncar_d094001_page', 'anchor': 'not available until a few days into the subsequent month'}]}],
                  'sources': [{**ref, 'id': 'ncar_d094001_page', 'format': 'html'}]}
    p = tmp_path/'assessment.json'; p.write_text(json.dumps(assessment))
    c = {'retained_audit': {'original_assessment': m.evidence.identity(p)}}
    assert m.monthly_cadence_evidence(c)['primary_anchor_verified']
    # Even a matching copied "PASS" cannot replace an absent source statement.
    source.write_text('no monthly release statement')
    assessment['sources'][0].update(m.evidence.identity(source))
    p.write_text(json.dumps(assessment)); c['retained_audit']['original_assessment'] = m.evidence.identity(p)
    with pytest.raises(ValueError, match='publication anchor'):
        m.monthly_cadence_evidence(c)


@pytest.mark.parametrize('fault', ['expand_end', 'expand_start', 'cell_pass', 'release_date', 'missing_cell', 'collection'])
def test_asserted_scope_or_pass_cannot_supply_historical_evidence(fault):
    c = coverage()
    if fault == 'expand_end': c['candidate_daily_history_end'] = '2022-01-01'
    elif fault == 'expand_start': c['candidate_daily_history_start'] = '1987-01-01'
    elif fault == 'cell_pass': c['coverage_matrix'][-1]['numerical_edition'] = 'PASS'
    elif fault == 'release_date': c['coverage_matrix'][-1]['candidate_bound_release_upper_utc'] = '2020-12-31T23:59:00Z'
    elif fault == 'missing_cell': c['coverage_matrix'].pop()
    else: c['coverage_matrix'][-1]['collection'] = 'other'
    with pytest.raises(ValueError):
        m.validate_older_scope(c)


def test_complete_day_metadata_coverage_checks_next_midnight(local_selectors):
    template = next(j for j in draft()['jobs'] if j['dataset'] == 'd094001' and j['variable'] == 'soil')
    template['selected_metadata']['row']['end_date'] = 202201011800
    c = m.build_cfs_contract('2022-01-01', 'soil', template, {})
    assert c['metadata_date_coverage'] == 'FAIL'
    assert c['control'] is None and c['selector_contract_prepared'] is False
    assert local_selectors == [('d094001', 'soil')]


def test_malformed_extra_controls_or_wrong_point_are_rejected(local_selectors, monkeypatch):
    template = next(j for j in draft()['jobs'] if j['dataset'] == 'd094001' and j['variable'] == 'soil')
    bad = copy.deepcopy(template); bad['control']['oformat'] = 'netCDF'
    with pytest.raises(ValueError, match='control-key'):
        m.build_cfs_contract('2021-07-15', 'soil', bad, {})
    monkeypatch.setattr(m.fixed, 'selection_for', lambda *args: {'global_row': 169, 'global_column': 762})
    with pytest.raises(ValueError, match='modern fixed'):
        m.build_cfs_contract('2021-07-15', 'soil', template, {})


def test_provider_crosswalk_failure_stops_contract_preparation(local_selectors, monkeypatch):
    monkeypatch.setattr(m.analyzer, 'metadata_crosswalk', lambda job: (_ for _ in ()).throw(ValueError('changed actual selector row')))
    template = next(j for j in draft()['jobs'] if j['dataset'] == 'd094001' and j['variable'] == 'soil')
    with pytest.raises(ValueError, match='selector row'):
        m.build_cfs_contract('2021-07-15', 'soil', template, {})


def test_stale_bound_report_fails_before_any_data_use(tmp_path):
    p = tmp_path/'proof.json'; p.write_text('{"proof":"original"}')
    ref = m.evidence.identity(p); p.write_text('{"proof":"changed"}')
    with pytest.raises(ValueError, match='changed'):
        m.evidence.verify_reference(ref)


@pytest.mark.parametrize('extra', ['eligible', 'source_adopted', 'targets', 'controller_status'])
def test_no_manual_pass_dates_or_mutable_controller_parameters(tmp_path, extra):
    request = {'kind': 'weather_pilot_eligibility_request', 'schema_version': 1,
               **{key: {} for key in m.REQUIRED}, extra: 'PASS'}
    path = tmp_path/'request.json'; path.write_text(json.dumps(request))
    with pytest.raises(ValueError, match='no PASS or date overrides'):
        m.assess(path)
