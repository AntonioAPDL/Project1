"""Policy tests use analytic native fixtures and refuse all network calls."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import prepare_verification_mask_policy as producer
import audit_verification_mask_policy as independent


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Quality policy is offline'))


def payload():
    start=datetime(2021,1,24,tzinfo=timezone.utc)
    return dict(type='FeatureCollection',features=[dict(type='Feature',id=str(k),properties=dict(
        time_series_id='81fdf73e98614040959b5c3b2dcc7423',monitoring_location_id='USGS-11160500',
        parameter_code='00060',statistic_id='00011',unit_of_measure='ft^3/s',
        time=(start+timedelta(hours=k)).isoformat(),value=str(k+1),approval_status='Approved',
        qualifier=None,last_modified='2026-12-10T00:00:00Z')) for k in range(49)],links=[])


@pytest.mark.parametrize('flag,primary,strict',[(None,True,True),('',True,True),([],True,False),
    (['REVISED'],True,False),('REVISED',True,False),(['ESTIMATED'],False,False),
    (['REVISED','ESTIMATED'],False,False),('revised',False,False),('[]',False,False),
    ('["REVISED"]',False,False),(['UNKNOWN'],False,False)])
def test_native_qualifiers_have_explicit_scientific_policy_and_preserve_strict_sensitivity(flag,primary,strict):
    native=payload();native['features'][12]['properties']['qualifier']=flag
    raw=json.dumps(native).encode();actual,_=producer.assess_native(raw,'2021-01-24','2021-01-26')
    oracle=independent.literal_quality(raw,['2021-01-24','2021-01-25'])
    assert actual[0]['numerically_complete'] and actual[0]['primary_eligible'] is primary
    assert actual[0]['strict_sensitivity_eligible'] is strict
    assert oracle['2021-01-24']['approved_revised_only'] is primary
    assert actual[1]['primary_eligible']


def test_estimated_shared_midnight_excludes_both_closed_daily_integrals_without_altering_numbers():
    native=payload();native['features'][24]['properties']['qualifier']=['ESTIMATED']
    actual,_=producer.assess_native(json.dumps(native).encode(),'2021-01-24','2021-01-26')
    assert all(r['numerically_complete'] and not r['primary_eligible'] for r in actual)


def test_provisional_and_missing_midnight_never_become_eligible_because_of_revised_label():
    native=payload();native['features'][12]['properties'].update(approval_status='Provisional',qualifier=['REVISED'])
    actual,_=producer.assess_native(json.dumps(native).encode(),'2021-01-24','2021-01-26')
    assert actual[0]['numerically_complete'] and not actual[0]['primary_eligible']
    del native['features'][24]
    actual,_=producer.assess_native(json.dumps(native).encode(),'2021-01-24','2021-01-26')
    assert all(not r['numerically_complete'] and not r['primary_eligible'] for r in actual)


@pytest.mark.parametrize('qualifier',[42,{'flag':'REVISED'},[None],[1]])
def test_unreviewed_native_container_fails_instead_of_normalizing(qualifier):
    native=payload();native['features'][12]['properties']['qualifier']=qualifier
    raw=json.dumps(native).encode()
    with pytest.raises(ValueError):producer.assess_native(raw,'2021-01-24','2021-01-26')
    with pytest.raises(ValueError):independent.literal_quality(raw,['2021-01-24'])


def test_native_evidence_and_labels_remain_unchanged():
    native=payload();native['features'][12]['properties']['qualifier']=['REVISED']
    before=deepcopy(native);producer.assess_native(json.dumps(native).encode(),'2021-01-24','2021-01-26')
    assert native==before


def test_horizon_and_role_denominators_count_outcomes_and_preserve_incomplete_origins():
    daily=[dict(date='2021-01-24',numerically_complete=True,primary_eligible=True,strict_sensitivity_eligible=False),
           dict(date='2021-01-25',numerically_complete=False,primary_eligible=False,strict_sensitivity_eligible=False)]
    pairs=[dict(origin='2021-01-23',study_role='calibration',forecast_day=1,target_date='2021-01-24'),
           dict(origin='2021-01-23',study_role='calibration',forecast_day=9,target_date='2021-01-25')]
    result=producer.aggregate(daily,pairs);eight=result[0];full=result[4]
    assert eight['registered_pairs']==eight['primary_pairs']==eight['primary_complete_origins']==1
    assert full['registered_pairs']==2 and full['primary_pairs']==1 and full['primary_complete_origins']==0
    assert full['origins']==1 and full['strict_sensitivity_pairs']==0


def test_independent_verifier_refuses_tampered_retained_bytes(tmp_path):
    path=tmp_path/'evidence';path.write_text('original');ref=independent.ref(path);path.write_text('changed')
    with pytest.raises(ValueError,match='changed'):independent.checked(ref)


@pytest.mark.parametrize('value',['true','1','False ',None,True])
def test_output_boolean_cells_have_one_unambiguous_encoding(value):
    with pytest.raises(ValueError):independent.truth(value)
