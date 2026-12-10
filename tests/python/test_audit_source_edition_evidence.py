"""Meaningful evidence-boundary checks; no network or native decoding."""
from copy import deepcopy
from datetime import date, timedelta
import importlib.util
import json
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[2]/'scripts/audit_source_edition_evidence.py'
SPEC = importlib.util.spec_from_file_location('edition_audit', PATH)
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


def fixture_row(origin='2021-01-23', source='nwm_discharge'):
    issue = origin+('T12:00:00Z' if source == 'nwm_discharge' else 'T00:00:00Z')
    return dict(origin=origin, role='calibration', source_id=source,
        information_cutoff_utc=origin+'T23:59:00Z', availability_by_cutoff_established=False,
        native_support=dict(actual_issue_utc=issue,
            version=dict(declared=m.documentary_version(source, issue),
                expected_from_registered_chronology=m.documentary_version(source, issue),
                exact_native_numerical_edition_certified=False, historical_publication_certified=False),
            forecast_publication_status='UNKNOWN', historical_publication_status='UNKNOWN',
            history=dict(exact_numerical_edition_certified=False, asof_publication_qualified=False)))


def hydro():
    result = dict(kind='retained_hydrological_51_origin_criterion_audit_v1', origins=51,
        source_origin_rows=102, network_requests=0, model_fits_started=0,
        source_adopted=False, article_changed=False, accepted_common_input_release=False,
        input_release_promoted=False, controller_mutated=False, reference_results_modified=False)
    result['rows'] = [fixture_row((date(2021, 1, 23)+timedelta(days=i)).isoformat(), source)
        for i in range(51) for source in ('nwm_discharge', 'glofas_discharge')]
    return result


def cfs():
    return dict(kind='cfs_finite_closing_evidence_packet_v1', network_requests=0,
        six_cell_edition_and_publication_status='UNKNOWN_IN_ALL_SIX_CELLS',
        inherited_six_cells=[dict(cohort_id=c, variable=v, numerical_edition='UNKNOWN', release_bound='UNKNOWN')
            for c in ('C1', 'C2', 'C3') for v in ('prate', 'soilm1')],
        carry_in_extension=dict(days=28, variable='PRATE_ONLY', numerical_edition='UNKNOWN', publication='UNKNOWN'))


@pytest.mark.parametrize('issue,expected', [
    ('2021-04-20T11:59:59Z', '2.0'), ('2021-04-20T12:00:00Z', '2.1'),
    ('2021-04-20T05:00:00-07:00', '2.1'), ('2022-12-25T12:00:00Z', '2.1')])
def test_exact_nwm_transition(issue, expected):
    assert m.documentary_version('nwm_discharge', issue) == expected


@pytest.mark.parametrize('issue,expected', [
    ('2021-05-25T00:00:00Z', '2.2'), ('2021-05-27T00:00:00Z', '3.1'),
    ('2021-10-26T00:00:00Z', '3.1'), ('2021-10-28T00:00:00Z', '3.2'),
    ('2022-10-18T00:00:00Z', '3.2'), ('2022-10-20T00:00:00Z', '3.3'),
    ('2022-12-13T00:00:00Z', '3.3'), ('2022-12-15T00:00:00Z', '3.4')])
def test_glofas_documentary_transition(issue, expected):
    assert m.documentary_version('glofas_discharge', issue) == expected


@pytest.mark.parametrize('issue', ['2021-05-26T00:00:00Z', '2021-10-27T00:00:00Z',
    '2022-10-19T00:00:00Z', '2022-12-14T00:00:00Z'])
def test_date_only_notice_does_not_invent_release_cycle(issue):
    with pytest.raises(ValueError, match='release-day cycle'):
        m.documentary_version('glofas_discharge', issue)


def test_registered_release_day_preserves_explicit_uncertainty():
    row = fixture_row('2022-12-13', 'glofas_discharge')
    row['origin'] = '2022-12-14'
    row['native_support']['actual_issue_utc'] = '2022-12-14T00:00:00Z'
    row['native_support']['version']['declared'] = '3.4'
    row['native_support']['version']['expected_from_registered_chronology'] = '3.4'
    assert m.chronology(row) == '3.4'
    assert m.chronology_status(row) == 'DATE_ALIGNED_RELEASE_CYCLE_UNKNOWN'
    row['native_support']['version']['declared'] = '2.2'
    with pytest.raises(ValueError, match='adjacent'): m.chronology(row)


@pytest.mark.parametrize('source,issue', [('other', '2021-02-01T00:00:00Z'),
    ('nwm_discharge', '2023-01-01T00:00:00Z'), ('glofas_discharge', '2020-01-01T00:00:00Z')])
def test_no_extrapolated_sources_or_period(source, issue):
    with pytest.raises(ValueError):
        m.documentary_version(source, issue)


def test_valid_full_roles_are_preserved():
    d = hydro()
    for i, role in enumerate(('assessment', 'illustration', 'separation')):
        d['rows'][2*i]['role'] = d['rows'][2*i+1]['role'] = role
    result = m.validate_hydro(d)
    assert len(result) == 51 and result['2021-01-23'] == 'assessment'


@pytest.mark.parametrize('mutation', ['duplicate', 'missing', 'role', 'cutoff', 'version',
    'forecast_publication', 'historical_publication', 'numeric_edition', 'history_edition',
    'history_eligibility', 'source_adopted', 'network', 'wrong_kind'])
def test_false_hydro_qualification_refused(mutation):
    d = hydro()
    row = d['rows'][0]
    if mutation == 'duplicate': d['rows'][-1] = deepcopy(row)
    elif mutation == 'missing': d['rows'].pop()
    elif mutation == 'role': row['role'] = 'assessment'
    elif mutation == 'cutoff': row['information_cutoff_utc'] = '2021-01-24T00:00:00Z'
    elif mutation == 'version': row['native_support']['version']['declared'] = '2.1'
    elif mutation == 'forecast_publication': row['native_support']['forecast_publication_status'] = 'PASS'
    elif mutation == 'historical_publication': row['native_support']['historical_publication_status'] = 'PASS'
    elif mutation == 'numeric_edition': row['native_support']['version']['exact_native_numerical_edition_certified'] = True
    elif mutation == 'history_edition': row['native_support']['history']['exact_numerical_edition_certified'] = True
    elif mutation == 'history_eligibility': row['native_support']['history']['asof_publication_qualified'] = True
    elif mutation == 'source_adopted': d['source_adopted'] = True
    elif mutation == 'network': d['network_requests'] = 1
    elif mutation == 'wrong_kind': d['kind'] = 'other'
    with pytest.raises(ValueError): m.validate_hydro(d)


def test_unknown_role_refused():
    d = hydro()
    d['rows'][0]['role'] = 'optimal'
    with pytest.raises(ValueError, match='Unknown origin role'): m.validate_hydro(d)


def test_utc_timezone_required():
    with pytest.raises(ValueError, match='Timezone'): m.utc('2021-04-20T12:00:00')


def test_june_issue_does_not_imply_june_retrieval_exposure():
    d = m.label_incident('2021-06-07', dict(system_version='operational'),
        [dict(issue_date='2021-06-07', status='downloaded', timestamp_utc='2026-04-09T15:47:40')])
    assert d['issue_date_within_incident_calendar'] is True
    assert d['actual_acquisition_within_incident_calendar'] is False
    assert d['incident_alone_proves_current_data_wrong'] is False


def test_incident_acquisition_requires_specific_mapping():
    d = m.label_incident('2021-01-23', dict(system_version='operational'),
        [dict(issue_date='2021-01-23', status='downloaded', timestamp_utc='2021-06-29T23:59:59Z')])
    assert d['actual_acquisition_within_incident_calendar'] and d['exposure_status'] == 'REQUIRES_REQUEST_MAPPING'


@pytest.mark.parametrize('selector,downloads', [('version_3_1', []), ('operational', []),
    ('operational', [dict(issue_date='2021-06-08', status='downloaded', timestamp_utc='2026-01-01T00:00:00Z')]),
    ('operational', [dict(issue_date='2021-06-07', status='failed', timestamp_utc='2026-01-01T00:00:00Z')])])
def test_missing_or_different_download_evidence_refused(selector, downloads):
    with pytest.raises(ValueError): m.label_incident('2021-06-07', dict(system_version=selector), downloads)


def test_cfs_six_cells_and_extra_precipitation_scope():
    assert len(m.validate_cfs(cfs())) == 6


@pytest.mark.parametrize('mutation', ['missing', 'duplicate', 'edition', 'publication', 'carry_missing',
    'carry_edition', 'carry_publication', 'wrong_kind'])
def test_cfs_scope_or_structural_promotion_refused(mutation):
    d = cfs()
    if mutation == 'missing': d['inherited_six_cells'].pop()
    elif mutation == 'duplicate': d['inherited_six_cells'][-1] = deepcopy(d['inherited_six_cells'][0])
    elif mutation == 'edition': d['inherited_six_cells'][0]['numerical_edition'] = 'PASS'
    elif mutation == 'publication': d['inherited_six_cells'][0]['release_bound'] = 'PASS'
    elif mutation == 'carry_missing': d['carry_in_extension']['days'] = 0
    elif mutation == 'carry_edition': d['carry_in_extension']['numerical_edition'] = 'PASS'
    elif mutation == 'carry_publication': d['carry_in_extension']['publication'] = 'PASS'
    elif mutation == 'wrong_kind': d['kind'] = 'other'
    with pytest.raises(ValueError): m.validate_cfs(d)


def test_hash_tamper_and_size_refused(tmp_path):
    p = tmp_path/'evidence.json'
    p.write_text('{}')
    good = m.identity(p)
    assert m.document(good) == {}
    bad_size = dict(good, bytes=999)
    with pytest.raises(ValueError, match='size'): m.checked(bad_size)
    p.write_text('{"promoted":true}')
    with pytest.raises(ValueError, match='SHA'): m.checked(good)


def test_output_exclusive_bound_and_path(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'STAGE', tmp_path)
    p = tmp_path/'edition_audit.json'
    m.write_report(dict(ok=True), p)
    with pytest.raises(FileExistsError): m.write_report(dict(ok=False), p)
    with pytest.raises(ValueError, match='filename'): m.write_report({}, tmp_path/'other.json')
    with pytest.raises(ValueError, match='direct child'): m.write_report({}, tmp_path/'sub/edition_other.json')
    monkeypatch.setattr(m, 'MAXIMUM_OUTPUT_BYTES', 1)
    with pytest.raises(ValueError, match='limit'): m.write_report({}, tmp_path/'edition_large.json')


def test_primary_source_records_do_not_claim_raw_capture_or_certification():
    for source in m.SOURCES.values():
        assert len(source['quote'].split()) <= 25
        assert source['raw_response_retained'] is False
        assert source['candidate_bound_numerical_certificate'] is False
        assert source['url'].startswith('https://')
    text = PATH.read_text()
    assert 'import requests' not in text and 'import urllib' not in text and 'import pickle' not in text
