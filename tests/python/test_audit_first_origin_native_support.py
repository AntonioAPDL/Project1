"""Actual-calendar, support and refusal checks; no acquisition or model fitting."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import audit_first_origin_native_support as audit


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError('Native-support audit must remain offline')
    monkeypatch.setattr(socket, 'getaddrinfo', refuse)
    monkeypatch.setattr(socket, 'create_connection', refuse)
    monkeypatch.setattr(socket.socket, 'connect', refuse)


def bins(policy='source_utc'):
    issue = audit.utc('2021-01-23T00:00:00Z')
    effective = 12 if policy == 'source_utc' else 0
    result = []
    for day in range(1, 9):
        start = issue+timedelta(days=day)
        for member in range(1, 8):
            result.append(dict(target_date=start.date().isoformat(), member=str(member),
                calendar_bin_start_utc=audit.canonical_utc(start),
                calendar_bin_end_exclusive_utc=audit.canonical_utc(start+timedelta(days=1)),
                source_issue_hours_utc='12', effective_issue_hours_utc=str(effective),
                first_native_valid_time_utc=audit.canonical_utc(start),
                last_native_valid_time_utc=audit.canonical_utc(start+timedelta(hours=21)),
                lead_hours_min=str(day*24-effective), lead_hours_max=str(day*24+21-effective),
                unique_target_hours='8', native_point_count='8', complete_calendar_day='True'))
    return result


def test_actual_source_utc_eighth_day_is_complete_for_all_members():
    result = audit.nwm_bin_support(bins())
    assert result['all_eight_days_complete']
    assert result['member_days'] == 56
    last = [r for r in result['bins'] if r['target_date'] == '2021-01-31']
    assert len(last) == 7
    assert all(r['lead_hours'] == [180, 201] for r in last)
    assert not result['continuous_time_integral_certified']


def test_legacy_partial_eighth_day_remains_separate():
    rows = bins('reference_date_only')
    for row in rows:
        if row['target_date'] == '2021-01-31' and int(row['member']) != 1:
            row.update(unique_target_hours='5', native_point_count='5', complete_calendar_day='False',
                last_native_valid_time_utc='2021-01-31T12:00:00Z', lead_hours_max='204')
    result = audit.nwm_bin_support(rows, policy='reference_date_only')
    assert not result['all_eight_days_complete']
    assert len(result['incomplete_member_days']) == 6
    assert all(r['samples'] == 5 and r['lead_hours'] == [192, 204] for r in result['incomplete_member_days'])
    assert not result['declared_timestamps_are_actual_UTC']


def test_date_only_rows_cannot_masquerade_as_source_utc():
    with pytest.raises(ValueError, match='clock changed'):
        audit.nwm_bin_support(bins('reference_date_only'))


@pytest.mark.parametrize('mutate,reason', [
    (lambda rows: rows.pop(), 'Missing'),
    (lambda rows: rows.append(dict(rows[0])), 'duplicate'),
    (lambda rows: rows[0].update(member='8'), 'unexpected'),
    (lambda rows: rows[0].update(source_issue_hours_utc='06'), 'clock'),
    (lambda rows: rows[0].update(first_native_valid_time_utc='2021-01-24T03:00:00Z'), 'lead'),
    (lambda rows: rows[0].update(calendar_bin_start_utc='2021-01-24T01:00:00Z'), 'shifted'),
    (lambda rows: rows[0].update(calendar_bin_end_exclusive_utc='2021-01-24T21:00:00Z'), 'partial'),
    (lambda rows: rows[0].update(unique_target_hours='7'), 'completeness'),
])
def test_nwm_native_support_refusals(mutate, reason):
    rows = bins(); mutate(rows)
    with pytest.raises(ValueError, match=reason):
        audit.nwm_bin_support(rows)


@pytest.mark.parametrize('bad', ['2021-01-23T00:00:00', '2021-01-23T00:00:00-08:00'])
def test_native_clock_requires_actual_utc(bad):
    with pytest.raises(ValueError, match='UTC'):
        audit.utc(bad)


def test_finished_interval_does_not_imply_publication_and_T_is_unfinished():
    deadline = '2021-01-23T23:59:00Z'
    assert audit.interval_finished_by_cutoff('2021-01-22T00:00:00Z', '2021-01-23T00:00:00Z', deadline)
    assert not audit.interval_finished_by_cutoff('2021-01-23T00:00:00Z', '2021-01-24T00:00:00Z', deadline)
    with pytest.raises(ValueError, match='24-hour'):
        audit.interval_finished_by_cutoff('2021-01-22T00:00:00Z', '2021-01-22T23:00:00Z', deadline)


def gauge_payload():
    start = datetime(2021, 1, 20, tzinfo=timezone.utc)
    return {'value': {'timeSeries': [{'sourceInfo': {
        'siteCode': [{'value': '11160500'}], 'siteName': 'interface fixture'},
        'variable': {'variableCode': [{'value': '00060'}], 'unit': {'unitCode': 'm3/s'}, 'noDataValue': -999999},
        'values': [{'value': [{'dateTime': (start+timedelta(hours=h)).isoformat(),
            'value': '5.0', 'qualifiers': ['A']} for h in range(25)],
            'qualifier': [{'qualifierCode': 'A',
                'qualifierDescription': audit.gauge_quality.APPROVED_DESCRIPTION}]}]}]}}


def test_real_gauge_parser_interface_uses_calendar_days_from_bound_midnights():
    samples, metadata, result = audit.evaluate_gauge_window(gauge_payload(),
        '2021-01-20T00:00:00Z', '2021-01-21T00:00:00Z')
    assert len(samples) == 25
    assert metadata['native_unit'] == 'm3/s'
    assert result['baseline_accepted_days'] == result['candidate_accepted_days'] == 1
    assert result['days'][0]['baseline']['date'] == '2021-01-20'
    assert result['days'][0]['baseline']['mean_discharge_cms'] == 5.0
    assert not metadata['original_publication_vintage_reconstructed']


def test_gauge_interface_refuses_shifted_receipt_boundaries():
    with pytest.raises(ValueError, match='midnight'):
        audit.evaluate_gauge_window(gauge_payload(), '2021-01-20T01:00:00Z', '2021-01-21T00:00:00Z')


def header():
    return dict(shortName='dis24', units='m**3 s**-1', stepType='avg', lengthOfTimeRange=24,
        indicatorOfUnitForTimeRange=1, dataDate=20210123, dataTime=0,
        startStep=0, endStep=24, validityDate=20210124, validityTime=0)


def test_glofas_interval_start_is_distinct_from_native_validity_endpoint():
    result = audit.validate_glofas_header(header(), '2021-01-23')
    assert result['first_interval_start_utc'] == '2021-01-23T00:00:00Z'
    assert result['first_interval_end_utc'] == '2021-01-24T00:00:00Z'


@pytest.mark.parametrize('change,reason', [
    ({'lengthOfTimeRange': 12}, '24-hour'),
    ({'startStep': 12}, 'partial'),
    ({'endStep': 30}, 'partial'),
    ({'dataTime': 1200}, 'cycle'),
    ({'validityDate': 20210123}, 'validity'),
    ({'units': 'm'}, 'quantity'),
    ({'stepType': 'instant'}, 'operator'),
])
def test_glofas_shifted_partial_or_wrong_quantity_refused(change, reason):
    value = header(); value.update(change)
    with pytest.raises(ValueError, match=reason):
        audit.validate_glofas_header(value, '2021-01-23')


def test_missing_or_declared_version_is_never_a_native_edition_certificate():
    missing = audit.version_disposition(None, '2.0')
    assert missing['status'] == 'MISSING_DECLARATION'
    declared = audit.version_disposition('2.0', '2.0')
    assert declared['status'] == 'DECLARED_CHRONOLOGY_ONLY'
    assert not declared['exact_native_numerical_edition_certified']
    assert not declared['historical_publication_certified']
    with pytest.raises(ValueError, match='version conflicts'):
        audit.version_disposition('2.1', '2.0')


def test_forecast_matrix_requires_every_member_and_date():
    values = [dict(target_date='2021-01-24', member_01='0.0', member_02='1.0')]
    assert audit.finite_matrix(values, [1, 2], 1)[('2021-01-24', 1)] == 0
    values[0].pop('member_02')
    with pytest.raises(ValueError, match='members'):
        audit.finite_matrix(values, [1, 2], 1)


@pytest.mark.parametrize('value', ['-1', 'nan', 'inf'])
def test_matrix_invalid_physical_discharge_refused(value):
    with pytest.raises(ValueError, match='physical discharge'):
        audit.finite_matrix([dict(target_date='2021-01-24', member_01=value)], [1], 1)


def test_changed_or_oversized_evidence_is_refused(tmp_path):
    path = tmp_path/'source.json'; path.write_text('{}')
    reader = audit.Evidence(); ref = reader.bind(path)
    path.write_text('{"changed":true}')
    with pytest.raises(ValueError, match='identity changed'):
        reader.bind(path, ref)
    with pytest.raises(ValueError, match='finite size'):
        audit.Evidence().bind(path, maximum=1)


@pytest.mark.parametrize('raw', [b'{"x":1,"x":2}', b'{"x":NaN}'])
def test_ambiguous_json_is_refused(raw):
    with pytest.raises(ValueError):
        audit.parse_json(raw)


def test_output_is_exclusive_and_confined(tmp_path):
    stage = tmp_path/audit.STAGE; stage.mkdir(parents=True)
    output = stage/'native.r01'
    ref = audit.write_report(dict(status='HOLD'), output, tmp_path)
    assert ref['bytes'] > 0
    with pytest.raises(ValueError, match='exclusive'):
        audit.write_report({}, output, tmp_path)
    with pytest.raises(ValueError, match='named qualification stage'):
        audit.write_report({}, tmp_path/'outside', tmp_path)


def test_default_plan_never_invokes_audit_or_writes(monkeypatch, capsys):
    monkeypatch.setattr(audit, 'audit', lambda *a, **k: pytest.fail('Default plan executed audit'))
    monkeypatch.setattr(audit, 'write_report', lambda *a, **k: pytest.fail('Default plan wrote output'))
    assert audit.main([]) == 0
    result = json.loads(capsys.readouterr().out)
    assert not result['writes_performed']
    assert result['source_editions_qualified'] is False
    assert result['model_fits_started'] == result['network_requests'] == 0


def test_plan_cannot_accept_an_output_path(tmp_path):
    with pytest.raises(ValueError, match='Only explicit audit'):
        audit.main(['plan', '--output-dir', str(tmp_path/'outside')])
