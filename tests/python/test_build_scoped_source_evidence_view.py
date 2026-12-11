"""Actual-source diagnostic views never turn partial evidence into input acceptance."""
from collections import Counter
import copy
import json
from pathlib import Path
import socket
import sys

import pytest
sys.path.insert(0,str(Path(__file__).parents[2]/'scripts'))
import build_scoped_source_evidence_view as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Unexpected network'))


def test_actual_view_preserves_register_counts_and_roles_without_promoting_sources():
    before=m.identity(m.MATRIX);v=m.build()
    assert v['kind']=='scoped_source_evidence_view_v1' and len(v['profiles'])==15
    assert v['shared_closing_groups']==22 and v['hydrological_criterion_instances']==408 and v['source_origin_rows']==102
    assert dict(Counter(v['origin_roles'].values()))==dict(calibration=21,separation=3,assessment=23,illustration=4)
    assert len(v['origin_roles'])==51
    assert v['diagnostic_only'] and not v['accepted_for_model_inputs'] and v['accepted_source_decisions']==[]
    assert not v['source_adopted'] and not v['fitting_authorized']
    assert m.identity(m.MATRIX)==before
    for name,p in v['profiles'].items():
        assert p['profile_id']==name and p['diagnostic_only']
        assert not p['accepted_for_model_inputs'] and not p['complete_consumed_support']
        assert p['accepted_source_decisions']==[] and all(p[k]!='QUALIFIED' for k in m.CRITERIA)
        for ref in p['evidence']:assert m.identity(ref['path'])==ref


def test_nldas_has_actual_provider_ids_fields_and_scoped_closing_support():
    v=m.build();p=v['profiles']
    assert p['nldas_fora_rainf_prefix']['provider_dataset_id']=='NLDAS_FORA0125_H.2.0'
    assert p['nldas_fora_rainf_prefix']['native_field_id']=='Rainf'
    assert p['nldas_noah_soil0_10_prefix']['provider_dataset_id']=='NLDAS_NOAH0125_H.2.0'
    assert p['nldas_noah_soil0_10_prefix']['native_field_id']=='SoilM_0_10cm'
    for name in ('nldas_fora_rainf_prefix','nldas_noah_soil0_10_prefix'):
        assert p[name]['scope']['daily_target_end']=='2020-09-25'
        assert p[name]['scope']['closing_support_end_utc']=='2020-09-26T00:00:00Z'
        assert not p[name]['scope']['carry_in_before1993_covered']
        assert p[name]['source_family_not_CFS'] is True


def test_recent_and_future_weather_use_distinct_issue_rules():
    p=m.build()['profiles']
    assert p['gefs_recent_ppt']['scope']['issue_rule']=='d-2T00UTC'
    assert p['gefs_future_ppt']['scope']['issue_rule']=='T-1T00UTC'
    assert p['gefs_recent_soil']['scope']['required_unique_daily_targets']==821
    assert p['gefs_future_soil']['scope']['latest_lead_hour']==720
    assert all(p[n]['all_individual_member_participation_independently_proven'] is False for n in p if n.startswith('gefs_'))


def test_nwm_numeric_proof_and_feature_attribution_are_separate():
    p=m.build()['profiles']['nwm_future']
    assert p['scope']['complete_UTC_days']==8 and p['scope']['members']==7
    assert p['scope']['time_policy']=='source_utc' and p['scope']['aggregation']=='raw_cms_arithmetic'
    assert p['candidate_feature_ids']==[17682474,17684066]
    assert p['attribution_status']=='REPORTED_TWO_RECORD_NATIVE_MATCH_NOT_FULL_ARCHIVE_ATTRIBUTION'
    assert not p['whole_scalar_archive_native_feature_attribution_proven']


def test_all_required_sources_and_alternative_cfs_recipe_remain_distinct():
    v=m.build();default=v['recipes']['nldas_prefix_gefs_recent']['required_profile_ids']
    assert default==m.DEFAULT_PROFILE_IDS and len(default)==11
    alternate=v['recipes']['cfs_prefix_gefs_recent']['required_profile_ids']
    assert not any(n.startswith('nldas_') for n in alternate)
    assert all(n in alternate for n in ('cfs_d093001_ppt','cfs_d093001_soil','cfs_d094001_ppt','cfs_d094001_soil'))
    assert v['profiles']['glofas_future']['production_mainstem_correspondence_proven'] is False


def test_probe_uses_exact_reported_parent_generations_and_records_no_redecode():
    p=m.nwm_probe_manifest()
    assert len(p['parents'])==2 and p['known_measurement_cost']['reported_range_requests']==60
    assert p['known_measurement_cost']['reported_range_reservation_bytes']==3932160
    assert [row['object_generation'] for row in p['parents']]==['1611424199012168','1671992086862640']
    assert p['native_acquisition_authorized'] is p['whole_archive_reach_attribution_certified'] is False
    assert not p['native_range_bytes_available_from_report']
    for parent in p['parents']:
        assert parent['candidate_feature_ids']==[17682474,17684066]
        assert parent['independent_native_redecode_performed_here'] is False
        assert parent['reported_exact_scalar_match'] is True


@pytest.mark.parametrize('mutation',['feature','mismatch','generation','ranges','cost'])
def test_altered_prior_native_probe_report_is_refused(tmp_path,mutation):
    data=json.loads(m.NWM_CONTROLS.read_bytes());r=data['controls'][0]
    if mutation=='feature':r['receipt']['feature_id']=17682474
    elif mutation=='mismatch':r['absolute_difference_cms']=0.1
    elif mutation=='generation':r['receipt']['headers']['x-goog-generation']='unknown'
    elif mutation=='ranges':r['receipt']['ranges'].append(copy.deepcopy(r['receipt']['ranges'][0]))
    elif mutation=='cost':data['network_bytes_reserved']+=1
    path=tmp_path/'controls.json';path.write_text(json.dumps(data))
    with pytest.raises(ValueError):m.nwm_probe_manifest(path)


def test_future_acceptance_requires_positive_decision_evidence_not_boolean():
    a=m.build()['future_acceptance_contract']
    assert a['required_decision_kind']=='qualified_source_cohort_decision_v1'
    assert a['decision']=='ACCEPTED' and a['root_review_approved'] is True
    assert a['all_four_scientific_statuses_must_be']=='QUALIFIED'
    assert a['manual_boolean_alone_is_insufficient'] and a['complete_consumed_support_required']
