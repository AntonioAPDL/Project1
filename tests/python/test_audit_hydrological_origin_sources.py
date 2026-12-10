"""Calendar, proof scope, compatibility and refusal tests; strictly offline."""
from copy import deepcopy
import csv
from datetime import date, timedelta
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import audit_hydrological_origin_sources as a


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError('Hydrological audit must perform no network request')
    monkeypatch.setattr(socket, 'getaddrinfo', refuse)
    monkeypatch.setattr(socket, 'create_connection', refuse)
    monkeypatch.setattr(socket.socket, 'connect', refuse)


def bins(origin='2021-05-08', cadence=1):
    issue = a.shared.utc(origin+'T12:00:00Z')
    result = []
    for d in range(1, 9):
        start = a.shared.utc((issue+timedelta(days=d)).date().isoformat()+'T00:00:00Z')
        end = start+timedelta(days=1)
        for member in a.MEMBERS:
            result.append(dict(target_date=start.date().isoformat(), member=str(member),
                calendar_bin_start_utc=a.shared.canonical_utc(start),
                calendar_bin_end_exclusive_utc=a.shared.canonical_utc(end),
                first_native_valid_time_utc=a.shared.canonical_utc(start),
                last_native_valid_time_utc=a.shared.canonical_utc(end-timedelta(hours=cadence)),
                lead_hours_min=str(int((start-issue).total_seconds()/3600)),
                lead_hours_max=str(int((end-issue).total_seconds()/3600)-cadence),
                source_issue_hours_utc='12', effective_issue_hours_utc='12',
                unique_target_hours=str(24//cadence), native_point_count=str(24//cadence),
                complete_calendar_day='True'))
    return result


@pytest.mark.parametrize('origin,cadence', [('2021-01-23', 3), ('2021-05-08', 1)])
def test_actual_UTC_support_respects_version_cadence(origin, cadence):
    result = a.nwm_support(bins(origin, cadence), origin, cadence)
    assert result['complete_UTC_sample_support']
    assert result['member_days'] == result['complete_member_days'] == 56
    assert result['actual_issue_utc'] == origin+'T12:00:00Z'
    assert result['cadence_hours'] == cadence
    assert not result['exact_continuous_time_integral_certified']
    assert not result['legacy_date_only_rule_used']


@pytest.mark.parametrize('mutate,error', [
    (lambda r: r.pop(), 'Missing'),
    (lambda r: r.append(dict(r[0])), 'duplicate'),
    (lambda r: r[0].update(member='8'), 'unexpected'),
    (lambda r: r[0].update(effective_issue_hours_utc='0'), 'Date-only'),
    (lambda r: r[0].update(source_issue_hours_utc='6'), 'issue clock'),
    (lambda r: r[0].update(calendar_bin_start_utc='2021-05-09T01:00:00Z'), 'interval'),
    (lambda r: r[0].update(calendar_bin_end_exclusive_utc='2021-05-10T01:00:00Z'), 'interval'),
    (lambda r: r[0].update(lead_hours_min='13'), 'lead'),
    (lambda r: r[0].update(unique_target_hours='23'), 'completeness'),
    (lambda r: r[0].update(native_point_count='25'), 'completeness'),
    (lambda r: r[0].update(complete_calendar_day='false'), 'completeness'),
])
def test_shifted_or_inconsistent_NWM_support_refused(mutate, error):
    rows = bins(); mutate(rows)
    with pytest.raises(ValueError, match=error): a.nwm_support(rows, '2021-05-08', 1)


def test_truthfully_recorded_incomplete_NWM_bin_is_partial():
    rows = bins()
    rows[-1].update(last_native_valid_time_utc='2021-05-16T22:00:00Z', lead_hours_max='202',
        unique_target_hours='23', native_point_count='23', complete_calendar_day='False')
    result = a.nwm_support(rows, '2021-05-08', 1)
    assert not result['complete_UTC_sample_support']
    assert result['complete_member_days'] == 55
    assert result['incomplete_member_days'] == [dict(target_date='2021-05-16', member=7)]


@pytest.mark.parametrize('cadence', [0, 2, 6, 24])
def test_unsupported_native_cadence_rejected(cadence):
    with pytest.raises(ValueError, match='cadence'): a.nwm_support([], '2021-01-23', cadence)


@pytest.mark.parametrize('origin,nwm,glofas', [
    ('2021-04-19','2.0','2.2'), ('2021-04-20','2.1','2.2'),
    ('2021-05-25','2.1','2.2'), ('2021-05-26','2.1','3.1'),
    ('2021-10-26','2.1','3.1'), ('2021-10-27','2.1','3.2'),
    ('2022-10-18','2.1','3.2'), ('2022-10-19','2.1','3.3'),
    ('2022-12-13','2.1','3.3'), ('2022-12-14','2.1','3.4')])
def test_declared_version_chronology_boundaries(origin, nwm, glofas):
    assert a.expected_versions(origin) == dict(nwm=nwm, glofas=glofas)
    disposition = a.shared.version_disposition(glofas, glofas)
    assert not disposition['exact_native_numerical_edition_certified']
    assert not disposition['historical_publication_certified']


def test_native_proof_scope_must_be_unique_and_exact():
    with pytest.raises(ValueError, match='Duplicate'):
        a.unique_origins([dict(origin='2021-01-23'),dict(origin='2021-01-23')])
    with pytest.raises(ValueError, match='scope'):
        a.unique_origins([dict(origin='2021-01-23')], ['2021-02-07'])


def history_rows():
    return [dict(date=(date(1993,1,1)+timedelta(days=k)).isoformat(), value=str(k+1),
        source_id='nws_retro_v20') for k in range(3)]


def test_history_calendar_numeric_support_does_not_certify_publication():
    c = a.history_component(history_rows())
    result = a.history_prefix(c, '1993-01-03', nwm=True)
    assert result['rows'] == 3
    assert result['numerical_calendar_present']
    assert result['final_asof_eligible_endpoint'] is None
    assert not result['asof_publication_qualified']
    assert not result['exact_numerical_edition_certified']


@pytest.mark.parametrize('mutation,error', [
    (lambda r: r.append(dict(r[0])), 'Duplicate'),
    (lambda r: r[0].update(value='NaN'), 'Invalid'),
    (lambda r: r[0].update(value='-1'), 'Invalid'),
    (lambda r: r[0].update(source_id=''), 'Invalid'),
])
def test_historical_component_refusals(mutation, error):
    rows = history_rows(); mutation(rows)
    with pytest.raises(ValueError, match=error): a.history_component(rows)


def test_missing_history_day_rejected():
    with pytest.raises(ValueError, match='incomplete'):
        a.history_prefix(a.history_component(history_rows()[1:]), '1993-01-03')


def test_exception_requires_exact_approved_source_and_remains_version_labelled():
    rows = history_rows()
    rows[0].update(date='2019-03-11', issue_date='2019-03-09',
        approved_earlier_issue_exception='True', issue_exception_approved_cycle_hour_utc='0',
        issue_exception_approval_reference='bound-approval', issue_lead_days='2',
        forecast_version='1.2', matches_origin_forecast_version='False')
    # Directly supply a complete tiny prefix around 1993 with the invalid
    # exception date to check that approval cannot be invented there.
    bad = history_rows()
    bad[0].update({k:v for k,v in rows[0].items() if k != 'date'})
    with pytest.raises(ValueError, match='approved issue'):
        a.history_prefix(a.history_component(bad), '1993-01-03', nwm=True)


def test_actual_history_view_must_match_bound_components(tmp_path):
    components = a.history_component(history_rows())
    path = tmp_path/'history.csv'
    fields = ['date','nws_cms','nws_cms_source_id','glofas_cms','glofas_cms_source_id']
    rows = [dict(date=d, nws_cms=r['value'],nws_cms_source_id=r['source_id'],
        glofas_cms=r['value'],glofas_cms_source_id=r['source_id']) for d,r in components.items()]
    def write():
        with path.open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    write()
    comparison = a.verify_view_history(path,'1993-01-03',components,components)
    assert comparison['rows_checked'] == 3
    assert comparison['maximum_absolute_difference_cms'] == 0
    rows[-1]['nws_cms']='9';write()
    with pytest.raises(ValueError, match='differs'):
        a.verify_view_history(path,'1993-01-03',components,components)


def test_plan_cannot_start_acquisition_or_model_fitting(capsys):
    assert a.main(['plan']) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['network_requests'] == result['model_fits_started'] == 0
    assert not result['source_adopted'] and not result['accepted_common_input_release']
    assert result['native_proof_cohorts'] == [28,23]


def test_output_requires_named_runtime_stage_new_exclusive_directory(tmp_path):
    with pytest.raises(ValueError,match='direct child'):
        a.write_report({},tmp_path/'outside',tmp_path)
    stage=tmp_path/a.STAGE;stage.mkdir(parents=True)
    existing=stage/'existing';existing.mkdir()
    with pytest.raises(ValueError,match='replaced'):
        a.write_report({},existing,tmp_path)


def test_approved_two_day_fill_retains_actual_version():
    end = date(2019,3,11)
    rows = [dict(date=(date(1993,1,1)+timedelta(days=k)).isoformat(),value='1',source_id='nws_retro_v20')
        for k in range((end-date(1993,1,1)).days+1)]
    rows[-1].update(source_id='nwm_forecast_daily_two_day_exception_v1.2',
        issue_date='2019-03-09',forecast_version='1.2',issue_lead_days='2',
        approved_earlier_issue_exception='True',issue_exception_approved_cycle_hour_utc='0',
        issue_exception_approval_reference='bound-approval',matches_origin_forecast_version='False')
    result=a.history_prefix(a.history_component(rows),'2019-03-11',nwm=True)
    assert result['forecast_fill_actual_version_counts']=={'1.2':1}
    assert result['forecast_fill_rows_not_matching_origin_version']==1
    assert result['approved_earlier_issue_exceptions']==[dict(target='2019-03-11',
        issue='2019-03-09',lead_days=2,cycle_hour_utc=0)]
    rows[-1]['issue_exception_approved_cycle_hour_utc']='6'
    with pytest.raises(ValueError,match='approved issue'):
        a.history_prefix(a.history_component(rows),'2019-03-11',nwm=True)


def arithmetic_fixture():
    origin='2021-05-08'
    matrix=[]; comparisons=[]
    for d in range(1,9):
        target=(date.fromisoformat(origin)+timedelta(days=d)).isoformat()
        matrix.append(dict(target_date=target,**{'member_%02d'%m:str(d+m) for m in a.MEMBERS}))
        for m in a.MEMBERS:
            comparisons.append(dict(target_date=target,member=str(m),staged_mean_cms=str(d+m),
                independent_raw_mean_cms=str(d+m),absolute_difference_cms='0',native_hour_count='24'))
    return matrix,comparisons,dict(origin=origin,cadence_hours=1)


def test_exact_retained_arithmetic_matrix_replayed():
    matrix,comparisons,proof=arithmetic_fixture()
    assert a.compare_nwm(comparisons,matrix,proof,1e-10)==56


@pytest.mark.parametrize('mutation,error',[
    (lambda m,c:c.pop(),'missing'),
    (lambda m,c:c.append(dict(c[0])),'Duplicate'),
    (lambda m,c:c[0].update(independent_raw_mean_cms='99'),'disagree'),
    (lambda m,c:c[0].update(native_hour_count='8'),'cadence'),
    (lambda m,c:m[0].update(member_01='NaN'),'invalid'),
])
def test_retained_arithmetic_proof_cannot_cover_changed_values_or_scope(mutation,error):
    matrix,comparisons,proof=arithmetic_fixture();mutation(matrix,comparisons)
    with pytest.raises(ValueError,match=error):a.compare_nwm(comparisons,matrix,proof,1e-10)


def test_changed_native_receipt_is_rejected_against_preexisting_release_identity(tmp_path):
    repository=tmp_path/'repo';runtime=tmp_path/'runtime'
    docs=repository/'docs/model_audit';docs.mkdir(parents=True)
    base=runtime/'origin_input_bundles_20261206_r01'
    proofdir=base/'evidence/nwm_independent_forecast_daily';proofdir.mkdir(parents=True)
    proof=proofdir/'receipt.json';proof.write_text('{"passed":true}\n')
    changed_ref=dict(path=str(proof.resolve()),bytes=proof.stat().st_size,sha256='0'*64)
    original={'evidence':{'evidence/nwm_independent_forecast_daily/receipt.json':changed_ref,
        'evidence/glofas_native_provenance/receipt.json':changed_ref}}
    (docs/'origin_input_bundles_release.json').write_text(json.dumps(original))
    (docs/'calibration_input_preparation_release.json').write_text(json.dumps({'native_discharge_validation':{}}))
    config={'parent_nwm_manifest':{'path':str(base/'nwm_final/manifest.json')}}
    with pytest.raises(ValueError,match='identity changed'):
        a.load_cohorts(repository,runtime,config,a.shared.Evidence())
