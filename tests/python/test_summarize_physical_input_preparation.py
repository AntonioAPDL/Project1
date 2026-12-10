"""Status semantics: native preparation never becomes scientific acceptance."""
from copy import deepcopy
import csv
from datetime import date,timedelta
import hashlib
import io
import json
from pathlib import Path
import socket
import sys
import types

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import summarize_physical_input_preparation as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Snapshot is offline'))


def registry():
    matrix=m.capture(m.QUAL/'cohort_matrix.r01.json')[1]
    readiness=m.capture(m.QUAL/'origin_readiness.r01.json')[1]
    return matrix,readiness


@pytest.mark.parametrize('complete',[50,51])
def test_numerical_coverage_does_not_promote_any_of_51_registered_source_releases(complete):
    matrix,readiness=registry()
    numerical=set(m.handoff.gate.ORIGINS[:complete])
    rows=m.origin_rows(matrix,readiness,numerical)
    assert len(rows)==51 and sum(r['future_weather_numerical_complete'] for r in rows)==complete
    assert all(r['source_acceptance']=='HOLD_NO_ACCEPTED_SOURCE_RELEASE' for r in rows)
    assert all(r['all_nine_model_input_release']=='NOT_PREPARED_SOURCE_GATES_UNRESOLVED' for r in rows)
    assert {r['origin']:r['study_role'] for r in rows}==m.handoff.roles()


@pytest.mark.parametrize('change',['missing','duplicate','role','source','accepted','CFS','outside'])
def test_missing_origins_role_changes_and_false_acceptance_are_refused(change):
    matrix,readiness=registry();numerical=set()
    if change=='missing':readiness['rows'].pop()
    elif change=='duplicate':readiness['rows'][-1]=deepcopy(readiness['rows'][0])
    elif change=='role':readiness['rows'][0]['role']='assessment'
    elif change=='source':readiness['rows'][0]['source_status'][readiness['required_source_ids'][0]]='QUALIFIED'
    elif change=='accepted':readiness['accepted_origins']=1
    elif change=='CFS':matrix['CFS_cells'][0]['numerical_edition']='qualified'
    else:numerical.add('2099-01-01')
    with pytest.raises(ValueError):m.origin_rows(matrix,readiness,numerical)


def complete_record():
    return dict(kind='gefs_held_origin_composite_numerical_proof_v1',origin='2022-12-25',
        status='complete',mean_control_parents=224,native_fields=448,daily_rows=28,
        first_publication_proven=False,fitting_authorized=False,source_adopted=False,
        model_fits_started=0,source_eligibility='UNRESOLVED')


@pytest.mark.parametrize('field,value',[('native_fields',72),('mean_control_parents',36),
    ('daily_rows',27),('source_adopted',True),('source_eligibility','qualified'),
    ('first_publication_proven',True),('kind','index_inventory_complete')])
def test_partial_or_source_elevated_current_completion_cannot_count_as_numerical_proof(field,value):
    r=complete_record();r[field]=value
    with pytest.raises(ValueError):m.forecast(r)


def test_actual_gauge_pilots_are_93_dates_with92_unadopted_quality_days_not_full_history():
    paths=[m.BASE/'overnight_input_preparation_20261210_r01/usgs_month_r01/receipt.json',
        m.ROOT/'gauge/array_qualifier_reconciliation_r01/receipt.json',m.ROOT/'gauge/202212/receipt.json']
    receipts=[m.capture(p)[1] for p in paths]
    result=m.gauge_summary(receipts)
    assert result['numerically_complete_pilot_dates']==93
    assert result['unadopted_quality_candidate_dates']==92 and not result['full_history_qualified']
    assert result['historical_publication']=='UNKNOWN' and result['source_acceptance']=='HOLD'
    receipts[0]['full_1993_history_qualified']=True
    with pytest.raises(ValueError,match='full history'):m.gauge_summary(receipts)


@pytest.mark.parametrize('change',['calendar','nan','adopted','negative','soil_range'])
def test_complete_counts_do_not_hide_wrong_forecast_calendar_or_invalid_physical_values(tmp_path,change):
    rows=[dict(date=(date(2022,12,25)+timedelta(days=k)).isoformat(),
               source_adopted='False',ppt_mm='1',soil_m3_m3='.3') for k in range(1,29)]
    if change=='calendar':rows[-1]['date']='2023-01-23'
    elif change=='nan':rows[0]['ppt_mm']='nan'
    elif change=='negative':rows[0]['ppt_mm']='-1'
    elif change=='soil_range':rows[0]['soil_m3_m3']='1.5'
    else:rows[0]['source_adopted']='True'
    stream=io.StringIO(newline='');writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
    writer.writeheader();writer.writerows(rows);raw=stream.getvalue().encode()
    p=tmp_path/'daily.csv';p.write_bytes(raw)
    ref=dict(path=str(p),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError):m.daily_forecast(ref,'2022-12-25')


def test_actual_dated_build_preserves_three_separate_inventory_denominators_and_no_release():
    r=m.build()
    assert r['future_weather_numerically_complete_origins'] in (50,51)
    assert not r['accepted_common_input_release'] and not r['full_history_prepared']
    jobs=r['existing_jobs']
    assert (jobs['older_fullmember_forecast_index_tasks'],jobs['registered_historical_metadata_parents'],
        jobs['distinct_historical_weather_issues'])==(173600,960,821)
    assert jobs['maximum_next_metadata_sample_parents']==9
    assert jobs['review_pacific']=='2026-12-11 08:00 PST' and jobs['stop_pacific']=='2026-12-11 12:00 PST'
    assert r['fixture_scope']['new_day_T_preparation_cases']==3
    assert not r['fixture_scope']['actual_source_release_qualified']
    assert all(r[key]['source_acceptance']=='HOLD' for key in ('CFS','NLDAS','GloFAS','NWM'))
    assert 'private_response_binding' not in r['NLDAS']


def test_provider_conversion_statement_cannot_change_original_edition_policy(monkeypatch):
    original=m.capture
    def capture(path,*args,**kwargs):
        ref,value=original(path,*args,**kwargs)
        if Path(path)==m.ROOT/'provider/assessment.json':value['policy_modified']=True
        return ref,value
    monkeypatch.setattr(m,'capture',capture)
    with pytest.raises(ValueError,match='original-edition policy'):m.build()


def test_resource_refusal_occurs_before_any_summary_is_written(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'ROOT',tmp_path)
    def refuse(*args,**kwargs):raise ValueError('No control allocation available')
    monkeypatch.setattr(m.resources,'guard',refuse)
    monkeypatch.setattr(m,'build',lambda:pytest.fail('Admission must precede source reads'))
    with pytest.raises(ValueError,match='allocation'):m.execute(tmp_path/'handoff_r01')
    assert not list(tmp_path.iterdir())


def test_successful_current_geometry_stays_scoped_and_cannot_be_elevated_to_a_basin_release():
    costs=dict(attempts=1,body=30000,header=1000,uncertain_body=0,uncertain_header=0)
    receipt=dict(kind='one_gauge_split_basin_geometry_v1',source_adopted=False,
        model_fits_started=0,gauge_specific_boundary_qualified=False,historical_edition_certified=False,
        historical_publication_certified=False,costs=costs,
        status='CURRENT_GEOMETRY_DIAGNOSTIC_CAPTURED_PHYSICAL_QUALIFICATION_HELD',
        response_status=200,full_native_response_retained=True,
        accounting=dict(status='SETTLED',costs=costs),assessment=dict(
            status='CURRENT_POLYGON_CAPTURED_SPLIT_METHOD_AND_OUTLET_REQUIRE_INDEPENDENT_CONFIRMATION'))
    result=m.geography_summary(receipt)
    assert result['source_acceptance']=='HOLD' and result['accounting_settled']
    assert not result['gauge_specific_boundary_qualified']
    receipt['gauge_specific_boundary_qualified']=True
    with pytest.raises(ValueError,match='cannot qualify'):m.geography_summary(receipt)


def test_scoped_owner_policy_changes_only_criterion_and_never_elevates_source_acceptance():
    provider=m.capture(m.ROOT/'provider/assessment.json')[1]
    view=dict(kind='nldas_provider_supported_equivalence_policy_view_v1',source_adopted=False,
        model_fits_started=0,effective_policy=dict(
            older_nldas_edition_policy='provider_supported_equivalence_for_fixed_prefix',
            scope={'valid_start_inclusive':'1993-01-01','valid_end_inclusive':'2020-09-25'},
            outside_scope_policy='recovered_original_editions_only',
            remaining_required_qualification={'physical':'UNKNOWN','edition':'UNKNOWN','publication':'UNKNOWN'}))
    result=m.nldas_summary(provider,view)
    assert result['policy']=='provider_supported_equivalence_for_fixed_prefix'
    assert result['source_acceptance']=='HOLD' and result['earlier_provider_assessment_preserved']
    assert provider['historical_prefix_candidates'][0]['policy']=='require_recovered_original_editions'
    view['effective_policy']['remaining_required_qualification']['publication']='waived'
    with pytest.raises(ValueError,match='cannot waive'):m.nldas_summary(provider,view)


def test_indexed_point_diagnostic_never_recovers_a_basin_or_authorizes_followup():
    costs=dict(attempts=1,body=1200,header=1000,uncertain_body=0,uncertain_header=0)
    record=dict(kind='one_gauge_hydrolocation_diagnostic_v1',source_adopted=False,model_fits_started=0,
        gauge_specific_boundary_qualified=False,historical_edition_certified=False,
        historical_publication_certified=False,snapped_point_split_post_authorized=False,
        full_history_acquisition_authorized=False,calibration_authorized=False,costs=costs,
        status='CURRENT_HYDROLOCATION_CAPTURED_ALL_SOURCE_GATES_HELD',response_status=200,
        full_native_response_retained=True,accounting=dict(status='SETTLED',costs=costs),
        assessment=dict(comid=17682474,geodesic_displacement_m=40,
            hydrolocation_is_not_a_drainage_basin=True,prospective_only_split_post={'inputs':'not included'}))
    result=m.hydrolocation_summary(record)
    assert result['accounting_settled'] and result['assessment']['comid']==17682474
    assert result['source_acceptance']=='HOLD' and not result['drainage_basin_recovered']
    assert not result['subsequent_split_request_authorized'] and 'prospective_only_split_post' not in result['assessment']
    record['gauge_specific_boundary_qualified']=True
    with pytest.raises(ValueError,match='cannot qualify'):m.hydrolocation_summary(record)


def test_policy_readback_uses_recorded_frozen_adapter_instead_of_relocated_default(monkeypatch):
    stored=m.capture(m.ROOT/'provider/effective_policy_view.json')[1]
    module=types.SimpleNamespace(effective_policy_view=lambda *a,**k:pytest.fail('Unbound checkout adapter'))
    monkeypatch.setitem(sys.modules,'nldas_provider_equivalence_policy',module)
    view=m.policy_readback(m.ROOT/'provider/equivalence.owner_decision.json',stored)
    assert view==stored and view['effective_policy']['older_nldas_edition_policy']=='provider_supported_equivalence_for_fixed_prefix'
    bad=deepcopy(stored);bad['adapter_source']['sha256']='0'*64
    with pytest.raises(ValueError,match='adapter changed'):
        m.policy_readback(m.ROOT/'provider/equivalence.owner_decision.json',bad)


def test_verification_complete_and_partial_scopes_never_become_training_or_add_pilot_counts():
    record=dict(kind='current_vintage_gauge_verification_only_v1',source_adopted=False,model_fits_started=0,
        verification_only=True,training_use_permitted=False,verification_truth_adopted=False,
        full_1993_training_history_prepared=False,quality_policy_adopted=False,
        status='VERIFICATION_NUMERICAL_PREPARATION_COMPLETE',calendar_days=729,origin_target_pairs=1428,
        numerically_complete_days=729,unadopted_quality_candidate_days=725,numerically_eligible_pairs=1428,
        captured_or_reused_chunks=25,costs=dict(attempts=24,body=33000000,header=26000,uncertain_body=0,uncertain_header=0))
    result=m.verification_summary(record)
    assert result['counts_not_additive_to_93_pilots'] and result['expected_calendar_overlap_with_pilot_dates']==31
    assert not result['training_use_permitted']
    replay=dict(kind='independent_verification_gauge_decimal_replay_v1',status='PASS',unique_days=729,
        origin_target_pairs=1428,independent_decimal_means_checked=729,unadopted_quality_days=725,
        numerically_eligible_origin_target_pairs=1428,aggregate_charged_costs=record['costs'],
        training_use_permitted=False,source=m.resources.identity(m.__file__),source_adopted=False,model_fits_started=0)
    assert m.verification_summary(record,replay)['independent_decimal_calendar_replay']=='PASS'
    replay['independent_decimal_means_checked']=728
    with pytest.raises(ValueError,match='independent replay differs'):m.verification_summary(record,replay)
    partial=deepcopy(record);partial['status']='HOLD';partial['captured_or_reused_chunks']=2
    for key in ('calendar_days','origin_target_pairs','numerically_complete_days',
                'unadopted_quality_candidate_days','numerically_eligible_pairs'):partial.pop(key)
    assert m.verification_summary(partial)['calendar_days'] is None
    record['training_use_permitted']=True
    with pytest.raises(ValueError,match='cannot become training'):m.verification_summary(record)


def test_independent51_composition_requires_all_fields_and_original_environment():
    source=m.resources.identity(m.__file__)
    extra=dict(composite_request_attempts=30469,composite_body_charge=2224640572)
    proof=dict(kind='gefs_forecast51_composite_independent_verification_v1',status='PASS',origin_count=51,
        complete_registered_origin_calendar=True,scope=dict(inherited_fields=22776,last_origin_fields=448,
            overlapping_fields=376,additional_fields=72,union_fields=22848,field_set_sha256='opaque'),
        independent_rational_daily_means_checked=56,last_origin_native_fields_redecoded_in_qualified_environment=448,
        qualified_replay_environment_matches_original=True,composite_uncertain_bytes=0,
        composite_attempts=30469,composite_charged_body_bytes=2224640572,source=source,
        source_adopted=False,model_fits_started=0)
    assert m.composition_verified(proof,extra)
    proof['qualified_replay_environment_matches_original']=False
    with pytest.raises(ValueError,match='proof is incomplete'):m.composition_verified(proof,extra)
