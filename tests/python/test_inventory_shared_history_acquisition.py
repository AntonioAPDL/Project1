"""Independent calendars and conservative costs for an offline acquisition inventory."""
from datetime import date,datetime,timedelta
import json
from pathlib import Path
import socket
import sys

import pytest
sys.path.insert(0,str(Path(__file__).parents[2]/'scripts'))
import inventory_shared_history_acquisition as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Unexpected network'))


def test_actual_month_union_is_complete_nonoverlapping_and_shared():
    a=m.build();rows=a['monthly_chunks']
    assert len(rows)==333 and sum(r[3] for r in rows)==10130
    dates=[]
    for row in rows:
        start,end=date.fromisoformat(row[1]),date.fromisoformat(row[2])
        dates.extend(start+timedelta(days=i) for i in range((end-start).days+1))
        first,last=datetime.fromisoformat(row[4].replace('Z','+00:00')),datetime.fromisoformat(row[5].replace('Z','+00:00'))
        assert int((last-first).total_seconds()/3600)+1==row[6]==row[3]*24
        first,last=datetime.fromisoformat(row[7].replace('Z','+00:00')),datetime.fromisoformat(row[8].replace('Z','+00:00'))
        assert int((last-first).total_seconds()/3600)+1==row[9]==row[3]*24-5
        assert row[10]==4*row[3]
    assert dates==[date(1993,1,1)+timedelta(days=i) for i in range(10130)]
    assert a['prefix_summary']['rain_hourly_values']==243120
    assert a['prefix_summary']['soil_hourly_profile_values']==241455
    assert a['prefix_summary']['soil_selected_daily_endpoints']==40520
    assert a['shared_store_layout']['hourly_inputs_not_duplicated_for_all51_origins']


def test_leap_february_and_31day_month_counts_are_exact():
    leap=m.monthly_chunk(date(1996,2,1),date(1996,2,29))
    assert leap[3]==29 and leap[6]==696 and leap[9]==691 and leap[10]==116
    january=m.monthly_chunk(date(1993,1,1),date(1993,1,31))
    assert january[6]==744 and january[9]==739 and january[10]==124
    assert january[5]==january[8]=='1993-02-01T00:00:00Z'


def test_final_seam_preserves_sep25_target_and_sep26_closing_support():
    last=m.monthly_chunks()[-1]
    assert last[:4]==['2020-09','2020-09-01','2020-09-25',25]
    assert last[5]==last[8]=='2020-09-26T00:00:00Z'
    assert last[6]==600 and last[9]==595 and last[10]==100
    with pytest.raises(ValueError):m.monthly_chunk(date(2020,9,1),date(2020,9,26))


def test_carry_in_is_separate_unknown_is_not_zero():
    a=m.build();carry=a['carry_in']
    assert carry['start']=='1992-12-04' and carry['end']=='1992-12-31'
    assert carry['potential_precipitation_target_days']==28
    assert not carry['covered_by_prefix'] and not carry['acquired'] and not carry['zero_filling_selected']
    assert a['CFS_alternative']['cost_bytes'] is None and a['CFS_alternative']['unknown_cost_is_not_zero']
    assert a['nldas_month_cost_proposal']['native_retention_cost_bytes'] is None


def test_source_body_and_header_budget_arithmetic_is_separate_and_prospective():
    b=m.build()['nldas_month_cost_proposal']
    assert b['authentication_requests']==333 and b['scientific_requests']==666 and b['total_requests']==999
    assert b['proposed_response_body_upper_bound_bytes']==333*144*1024==49102848
    assert b['proposed_response_header_upper_bound_bytes']==999*16*1024==16367616
    assert b['authentication_reuse_guaranteed'] is b['retries_included'] is b['full_history_authorization_granted'] is False


def test_rolling_gefs_scopes_and_counts_are_not_inventory_visits():
    a=m.build();first=a['rolling_GEFS_first_origin'];full=a['rolling_GEFS_full_union']
    assert (first['day_issue_pairs'],first['mean_control_parents_before_verified_reuse'],first['variable_fields_before_verified_reuse'])==(120,960,1920)
    assert first['issue_start']=='2020-09-24T00:00:00Z' and first['issue_end']=='2021-01-21T00:00:00Z'
    assert (full['day_issue_pairs'],full['mean_control_parents_before_verified_reuse'],full['variable_fields_before_verified_reuse'])==(821,6568,13136)
    assert full['issue_end']=='2022-12-23T00:00:00Z'
    assert first['source_body_cost_bytes'] is full['source_body_cost_bytes'] is None
    reuse=a['potential_recent_history_reuse_from_completed_future_candidates']
    assert reuse['matching_calendar_days']==50 and reuse['credits_already_applied']==0


def test_51_draft_scopes_and_459_mappings_are_for_one_specification_not_fits():
    a=m.build();rows=a['origin_manifest_drafts'];counts=a['mapping_counts']
    assert len(rows)==51 and rows[0][0]=='2021-01-23' and rows[-1][0]=='2022-12-25'
    assert rows[0][2:]==['1993-01-01','2021-01-23','2021-01-24','2021-02-20',8,28]
    assert counts['one_statistical_input_specification_mappings']==51*9==459
    assert counts['actual_mappings_launched']==counts['model_fits_launched']==0
    assert a['full_history_acquisition_authorized'] is a['source_adopted'] is False


@pytest.mark.parametrize('change',['foreign_source','extended_prefix','carry_in','accepted_view'])
def test_changed_source_policy_or_identity_is_refused(tmp_path,change):
    v=json.loads(m.VIEW.read_bytes())
    if change=='foreign_source':v['profiles']['nldas_fora_rainf_prefix']['provider_dataset_id']='CFSR:d093001'
    elif change=='extended_prefix':v['profiles']['nldas_fora_rainf_prefix']['scope']['daily_target_end']='2020-09-26'
    elif change=='carry_in':v['profiles']['nldas_fora_rainf_prefix']['scope']['carry_in_before1993_covered']=True
    elif change=='accepted_view':v['accepted_for_model_inputs']=True
    p=tmp_path/'view.json';p.write_text(json.dumps(v))
    with pytest.raises(ValueError):m.build(p)
