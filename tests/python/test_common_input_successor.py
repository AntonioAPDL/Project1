from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import prepare_common_input_successor as successor


def report():
    return dict(status='PASS_COMPLETE_NUMERICAL_CANDIDATE_SOURCE_HELD',states={'COMPLETE':197416},
        complete_forecast_origins=51,complete_forecast_member_days=2856,complete_history_fill_days=1455,
        pinned_native_edition_candidate_exceptions=168,source_adopted=False,accepted_for_model_inputs=False,
        fitting_authorized=False,model_fits_started=0)


def test_exact_numerical_proof_does_not_authorize_sources_or_fits():
    successor.validate_nwm_report(report())


@pytest.mark.parametrize('field,value',[
    ('status','PASS_PARTIAL_NUMERICAL_READBACK'),('states',{'COMPLETE':197247,'HOLD':169}),
    ('complete_forecast_origins',50),('complete_forecast_member_days',2855),
    ('complete_history_fill_days',1454),('pinned_native_edition_candidate_exceptions',0),
    ('source_adopted',True),('accepted_for_model_inputs',True),('fitting_authorized',True),('model_fits_started',1)])
def test_partial_unsupported_or_promoted_proof_is_refused(field,value):
    x=report();x[field]=value
    with pytest.raises(ValueError,match='COMPLETE_HELD_NWM_PROOF_REQUIRED'):successor.validate_nwm_report(x)


def test_decision_register_keeps_owner_choices_and_fits_pending():
    roles=['calibration']*21+['assessment']*23+['separation']*3+['illustration']*4
    base=dict(origins={'fixture_%02d'%i:dict(role=role) for i,role in enumerate(roles)})
    r=successor.calibration_decisions(base,dict(path='/fixture/release.json',bytes=1,sha256='0'*64))
    assert r['selected']['origin_roles']=={'calibration':21,'assessment':23,'separation':3,'illustration':4}
    assert r['cost_accounting']['assessment_constituents_one_specification']==45*23
    assert r['cost_accounting']['separation_origins_not_fitted']==3
    ids={v['id'] for v in r['pending']}
    assert {'lambda_and_discount_grid','prior_and_covariance_grid','full_fit_approval','source_acceptance','compact_producer'}<=ids
    assert not r['candidates_selected'] and not r['fit_queue_created'] and not r['fitting_authorized']


def test_all_primary_profiles_have_specific_remaining_requirements():
    r=successor.remaining_source_requirements()
    assert len(r)==11 and all(isinstance(v,str) and len(v)>60 for v in r.values())
    assert 'soil' in r['nldas_noah_soil0_10_prefix']
    assert 'precipitation' in r['nldas_noah_soil0_10_prefix']


def test_missing_evidence_cannot_be_replaced_by_a_new_reference(tmp_path):
    p=tmp_path/'source';p.write_text('original');ref=successor.ref(p);p.write_text('modified')
    with pytest.raises(Exception):successor.load(ref)


def test_typed_projection_preserves_exact_values_and_dates(tmp_path):
    import csv
    source=tmp_path/'native.csv'
    with source.open('w') as f:
        w=csv.writer(f);w.writerow(['date']+['member_'+str(i) for i in range(1,8)])
        for i in range(1,9):w.writerow(['2021-01-%02d'%(23+i)]+['0.009999999776482582']*7)
    target=tmp_path/'typed.csv';successor.project_nwm_csv(successor.ref(source),target,'2021-01-23')
    with target.open() as f:values=list(csv.DictReader(f))
    assert values[0]['target_date']=='2021-01-24'
    assert values[-1]['target_date']=='2021-01-31'
    assert all(r['member_07']=='0.009999999776482582' for r in values)
    with pytest.raises(FileExistsError):successor.project_nwm_csv(successor.ref(source),target,'2021-01-23')


def test_typed_projection_refuses_a_wrong_calendar(tmp_path):
    import csv
    source=tmp_path/'native.csv'
    with source.open('w') as f:
        w=csv.writer(f);w.writerow(['date']+['member_'+str(i) for i in range(1,8)])
        for i in range(8):w.writerow(['2021-01-24']+[1]*7)
    with pytest.raises(ValueError,match='MATRIX_DOMAIN'):
        successor.project_nwm_csv(successor.ref(source),tmp_path/'typed.csv','2021-01-23')
