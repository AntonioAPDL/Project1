"""Independent verification oracle: literal UTC units, flags and durable costs."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import audit_verification_gauge_outputs as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Audit is offline'))


def payload():
    start=datetime(2021,1,24,tzinfo=timezone.utc)
    return dict(type='FeatureCollection',features=[dict(type='Feature',id=str(k),properties=dict(
        time_series_id='81fdf73e98614040959b5c3b2dcc7423',monitoring_location_id='USGS-11160500',
        parameter_code='00060',statistic_id='00011',unit_of_measure='ft^3/s',
        time=(start+timedelta(hours=k)).isoformat(),value=str(k),approval_status='Approved',
        qualifier=None,last_modified='2026-12-10T00:00:00Z')) for k in range(49)],links=[])


def test_literal_decimal_operator_matches_analytic_linear_day_means_without_production_helper():
    days,ends=m.literal_days(json.dumps(payload()).encode(),'2021-01-24','2021-01-26')
    assert [row['mean'] for row in days]==[Decimal(12)*m.FACTOR,Decimal(36)*m.FACTOR]
    assert all(row['numerically_complete'] and row['quality'] for row in days)
    assert len(ends)==2


def test_actual_midnight_absence_masks_both_days_and_opaque_arrays_only_quality_mask():
    p=payload();p['features'][12]['properties']['qualifier']=['ESTIMATED']
    days,ends=m.literal_days(json.dumps(p).encode(),'2021-01-24','2021-01-26')
    assert days[0]['numerically_complete'] and not days[0]['quality'] and days[1]['quality']
    del p['features'][24]
    days,ends=m.literal_days(json.dumps(p).encode(),'2021-01-24','2021-01-26')
    assert all(not row['numerically_complete'] and row['mean'] is None for row in days)


@pytest.mark.parametrize('change',['unit','series','local','pagination','duplicate'])
def test_independent_native_identity_and_page_checks_refuse_wrong_evidence(change):
    p=payload()
    if change=='unit':p['features'][0]['properties']['unit_of_measure']='mm'
    elif change=='series':p['features'][0]['properties']['time_series_id']='wrong'
    elif change=='local':p['features'][0]['properties']['time']='2021-01-24T00:00:00-08:00'
    elif change=='pagination':p['links']=[dict(rel='next',href='https://example.org')]
    else:p['features'][1]=deepcopy(p['features'][0])
    with pytest.raises(ValueError):m.literal_days(json.dumps(p).encode(),'2021-01-24','2021-01-26')


def test_durable_cost_replay_requires_full_reservation_headers_settlement_and_raw_size_bound(tmp_path):
    url='https://api.waterdata.usgs.gov/ogcapi/v1/collections/continuous/items?fixture'
    rows=[dict(event='request',url=url,method='GET',body_reservation=m.MAX_BODY,header_reservation=16*1024),
          dict(event='response_headers',url=url,status=200),
          dict(event='request_settled',url=url,attempts=1,clean=True,cumulative_body_wire_bytes=1100,
               cumulative_header_bytes=1000,uncertain_body_bytes=0,uncertain_header_bytes=0)]
    p=tmp_path/'ledger.jsonl';p.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    assert m.ledger_check(p,dict(url=url),1000)['body']==1100
    with pytest.raises(ValueError,match='lower bound'):m.ledger_check(p,dict(url=url),1200)
    p.write_text(p.read_text().rstrip('\n'))
    with pytest.raises(ValueError,match='Torn'):m.ledger_check(p,dict(url=url),1000)


@pytest.mark.parametrize('field,value',[('calendar_days',728),('origin_target_pairs',1427),
    ('numerically_complete_days',728),('unadopted_quality_candidate_days',729),
    ('numerically_eligible_pairs',1400),('status','VERIFICATION_CAPTURED_WITH_NUMERICAL_GAPS'),
    ('shared_midnight_checks',[]),('captured_or_reused_chunks',24)])
def test_receipt_summary_cannot_contradict_independently_checked_daily_masks(field,value):
    checks=[dict(timestamp_utc='2021-02-01T00:00:00+00:00',status='MATCH')]
    receipt=dict(calendar_days=729,origin_target_pairs=1428,numerically_complete_days=729,
        unadopted_quality_candidate_days=725,numerically_eligible_pairs=1428,
        captured_or_reused_chunks=25,status='VERIFICATION_NUMERICAL_PREPARATION_COMPLETE',
        shared_midnight_checks=checks)
    m.aggregate_check(receipt,729,725,1428,checks)
    receipt[field]=value
    with pytest.raises(ValueError,match='aggregate counters'):
        m.aggregate_check(receipt,729,725,1428,checks)
