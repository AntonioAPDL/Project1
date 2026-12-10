"""Finite approved-only policy impact with no retrieval, interpolation or fits."""
import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import audit_usgs_qualifier_policy as audit

DEFINITIONS = [dict(qualifierCode='A', qualifierDescription=audit.APPROVED_DESCRIPTION)]


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Offline impact test attempted network'))


def samples(hours=range(25), function=lambda h: 4.0):
    start = datetime(2021, 1, 20, tzinfo=timezone.utc)
    raw = {'value': {'timeSeries': [{'sourceInfo': {'siteCode': [{'value': '11160500'}]},
        'variable': {'variableCode': [{'value': '00060'}], 'unit': {'unitCode': 'ft3/s'}},
        'values': [{'qualifier': DEFINITIONS, 'value': [dict(dateTime=(start+timedelta(hours=h)).isoformat(),
            value=str(function(h)), qualifiers=['A']) for h in hours]}]}]}}
    end = '2021-01-22' if max(hours) > 24 else '2021-01-21'
    return audit.gauge.parse_samples(raw, '2021-01-20', end)[0]


def evaluate(rows, **kwargs):
    return audit.evaluate_window(rows, '2021-01-20', '2021-01-21', DEFINITIONS, **kwargs)


def test_all_approved_values_and_unit_conversion_remain_exactly_unchanged():
    rows = samples(function=lambda h: 1+2*h)
    before = copy.deepcopy(rows)
    result = evaluate(rows)
    assert rows == before and result['quality_excluded_samples'] == 0
    assert result['baseline_accepted_days'] == result['candidate_accepted_days'] == 1
    day = result['days'][0]
    assert day['baseline'] == day['candidate_quality_masked']
    assert day['baseline']['mean_discharge_cms'] == pytest.approx(25*audit.gauge.CFS_TO_CMS)


def test_excluded_interior_sample_stays_invalid_instead_of_removing_and_interpolating():
    rows = samples(hours=(0,12,24), function=lambda h: float(h))
    rows[1]['qualifiers'] = 'A,[91]'
    before = copy.deepcopy(rows)
    masked = audit.apply_quality_policy(rows, DEFINITIONS)
    assert rows == before and len(masked) == len(rows) == 3
    assert masked[1]['timestamp_utc'] == rows[1]['timestamp_utc']
    assert masked[1]['discharge_cms'] == rows[1]['discharge_cms']
    assert masked[1]['sample_valid'] is False
    result = evaluate(rows, maximum_gap_seconds=86400)
    assert result['baseline_accepted_days'] == 1 and result['candidate_accepted_days'] == 0
    assert result['quality_additional_masked_days'] == 1
    assert result['days'][0]['candidate_quality_masked']['mean_discharge_cms'] is None
    assert result['days'][0]['candidate_quality_masked']['unqualified_reasons'] == 'invalid_native_sample'
    # Dropping the row would bridge over its value; the candidate forbids this.
    dropped = audit.gauge.daily_means([masked[0],masked[2]],'2021-01-20','2021-01-21',maximum_gap_seconds=86400)
    assert dropped[0]['qualification_complete']


def test_unknown_boundary_sample_masks_both_adjacent_days_without_losing_boundary():
    rows = samples(hours=range(49)); rows[24]['qualifiers'] = 'A,[91]'
    result = audit.evaluate_window(rows,'2021-01-20','2021-01-22',DEFINITIONS)
    assert result['baseline_accepted_days'] == 2 and result['candidate_accepted_days'] == 0
    assert result['quality_excluded_samples'] == 1
    assert [d['excluded_samples_including_boundaries'] for d in result['days']] == [1,1]
    assert all(d['candidate_quality_masked']['unqualified_reasons']=='invalid_native_sample' for d in result['days'])


@pytest.mark.parametrize('remove,reason', [(0,'missing_actual_start_boundary'),(-1,'missing_actual_end_boundary')])
def test_missing_actual_boundaries_remain_unavailable(remove, reason):
    rows=samples();rows.pop(remove)
    result=evaluate(rows)
    assert result['baseline_accepted_days']==result['candidate_accepted_days']==0
    assert result['quality_additional_masked_days']==0
    assert result['days'][0]['candidate_quality_masked']['unqualified_reasons']==reason


@pytest.mark.parametrize('qualifiers',['A,[91]','[91]','P','A,e','','A,A'])
def test_only_explicitly_mapped_single_A_qualifier_sequence_passes(qualifiers):
    rows=samples();rows[5]['qualifiers']=qualifiers
    result=evaluate(rows)
    assert result['quality_excluded_samples']==1 and result['candidate_accepted_days']==0
    assert result['days'][0]['candidate_quality_masked']['native_samples_including_boundaries']==25


def test_unknown_approved_definition_is_not_inferred_from_letter_alone():
    rows=samples()
    masked=audit.apply_quality_policy(rows,[dict(qualifierCode='A',qualifierDescription='unrecognized')])
    assert all(r['quality_excluded'] and not r['sample_valid'] for r in masked)
    assert all(r['quality_exclusion_reason']=='approved_code_definition_unavailable' for r in masked)


def test_native_invalid_value_stays_invalid_even_when_approved():
    rows=samples();rows[7]['sample_valid']=False;rows[7]['discharge_cms']=None
    result=evaluate(rows)
    assert result['quality_excluded_samples']==0
    assert result['baseline_accepted_days']==result['candidate_accepted_days']==0
    assert result['days'][0]['baseline']==result['days'][0]['candidate_quality_masked']


def test_actual_retained_five_window_impact_and_exact_qualified_algorithm():
    report=audit.audit();totals=report['totals']
    assert totals==dict(samples=1442,retained_raw_samples=1458,outside_target_samples=16,
        quality_excluded_samples=289,baseline_accepted_days=12,candidate_accepted_days=9,
        quality_additional_masked_days=3,attempted_days=15,boundary_failure_days=3)
    assert report['windows'][0]['qualifier_sequence_counts']=={'A,[91]':289}
    assert report['windows'][0]['unaccepted_qualifier_code_counts']=={'[91]':289}
    assert report['windows'][0]['candidate_accepted_days']==0
    assert report['windows'][3]['baseline_boundary_failure_days']==['2021-06-04','2021-06-05']
    assert report['windows'][4]['baseline_boundary_failure_days']==['2021-10-19']
    assert report['network_requests']==report['model_fits_started']==0
    assert report['source_policy_adopted'] is False
    assert report['full_1993_history_qualified'] is False
    assert report['original_publication_vintage_reconstructed'] is False


def test_bound_source_identity_change_is_rejected(tmp_path):
    path=tmp_path/'retained.csv';path.write_text('old')
    ref=audit.gauge.identity(path);path.write_text('new')
    with pytest.raises(ValueError,match='identity changed'):audit.checked(ref)


def test_csv_replay_checks_every_retained_value(tmp_path):
    path=tmp_path/'samples.csv';path.write_text('timestamp_utc,discharge_cms\nx,4.0\n')
    audit.csv_matches(path,[dict(timestamp_utc='x',discharge_cms=4.0)])
    with pytest.raises(ValueError,match='Retained CSV differs'):
        audit.csv_matches(path,[dict(timestamp_utc='x',discharge_cms=5.0)])


def test_output_is_exclusive_and_never_replaces_existing_report(tmp_path,monkeypatch):
    root=tmp_path/'fixture_runtime';root.mkdir();out=root/'impact.json'
    report=dict(status='fixture',totals={})
    monkeypatch.setattr(audit,'audit',lambda:report)
    monkeypatch.setattr(sys,'argv',['audit_usgs_qualifier_policy.py','--output',str(out)])
    assert audit.main()==0 and json.loads(out.read_text())==report
    before=out.read_bytes()
    with pytest.raises(ValueError,match='exclusive output'):audit.main()
    assert out.read_bytes()==before
