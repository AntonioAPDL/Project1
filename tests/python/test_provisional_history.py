"""Candidate permission, exact finite scope and independent physical checks."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import sys
import tempfile

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import history_batch_runtime as runtime
import provisional_history_policy as policy
import provisional_history_controller as controller
import audit_provisional_history as audit
import qualify_history_tls_runtime as fixture


@pytest.fixture
def case():
    with tempfile.TemporaryDirectory(prefix='provisional_policy_test_',dir='/home/jaguir26') as t:
        root=Path(t);now=datetime.now(timezone.utc);prep=controller.read(controller.PREPARATION)
        basis=fixture.save(root/'basis.json',dict(collection_only=True))
        c=dict(kind='finite_history_batch_runtime_v1',component='nldas',selection=[1],
            preparation=runtime.owned.identity(controller.PREPARATION),source_view=runtime.owned.identity(controller.VIEW),
            analysis_context=None,credential_path=str(root/'absent.netrc'),artifact_root=str(root/'batch'),
            mode='provider',tls_fixture=None,review_deadline=__import__('time').monotonic()+60,
            closeout_deadline=__import__('time').monotonic()+65,
            limits=dict(retained_bytes=16*runtime.MIB,free_floor_bytes=30*runtime.GIB,
                address_space_bytes=512*runtime.MIB,cpu_seconds=30,file_size_bytes=5*runtime.MIB,
                wall_seconds=55,term_seconds=.2,kill_seconds=1))
        p=dict(kind='provisional_history_collection_permission_v1',created_utc=now.isoformat(),
            expires_utc=(now+timedelta(hours=36)).isoformat(),basis=basis,preparation=c['preparation'],source_view=c['source_view'],
            candidate_root=str(root),control_root=str(controller.CONTROL),components=['nldas','gauge'],
            maximum_request_slots=1328,maximum_body_reservations=prep['nldas']['fresh_reservation_caps']['body_wire_bytes']+
                prep['gauge']['prospective_no_retry_body_ceiling'],maximum_header_reservations=
                prep['nldas']['fresh_reservation_caps']['header_bytes']+prep['gauge']['prospective_no_retry_header_ceiling'],
            retained_envelope_bytes=2*runtime.GIB,control_cap_bytes=32*runtime.MIB,
            candidate_cap_bytes=2*runtime.GIB-32*runtime.MIB,collection_only=True,
            historical_availability_established=False,automatic_retries=0,automatic_pagination=False,**runtime.FLAGS)
        yield root,c,p,prep


def permitted(case):
    root,c,p,prep=case;c['collection_policy']=fixture.save(root/'permission.json',p)
    return c,prep


def test_candidate_permission_preserves_actual_unresolved_statuses(case):
    c,p=permitted(case);before=runtime.document(c['source_view'])
    held,allowed=runtime.collection_review(c,p)
    assert allowed and len(held)==2 and runtime.document(c['source_view'])==before
    assert all(before['profiles'][x]['numerical_edition_status']=='UNKNOWN' for x in runtime.PROFILES['nldas'])
    assert not Path(c['artifact_root']).exists() and not Path(c['credential_path']).exists()


def test_absent_new_permission_keeps_old_source_hold(case):
    root,c,p,prep=case
    held,allowed=runtime.collection_review(c,prep)
    assert held and not allowed


@pytest.mark.parametrize('change',['expiry','adoption','training','fitting','publication','scope',
    'requests','body','header','root','retry','fixture','changed_reference'])
def test_invalid_candidate_permission_cannot_relax_another_requirement(case,change):
    root,c,p,prep=case
    if change=='expiry':p['expires_utc']=p['created_utc']
    if change=='adoption':p['source_adopted']=True
    if change=='training':p['training_use_permitted']=True
    if change=='fitting':p['fitting_authorized']=True
    if change=='publication':p['historical_availability_established']=True
    if change=='scope':p['components']=['nldas','gauge','nwm']
    if change=='requests':p['maximum_request_slots']+=1
    if change=='body':p['maximum_body_reservations']+=1
    if change=='header':p['maximum_header_reservations']+=1
    if change=='root':c['artifact_root']=str(root.parent/'outside')
    if change=='retry':p['automatic_retries']=1
    if change=='fixture':c['mode']='loopback_tls'
    if change=='changed_reference':p['source_view']=dict(p['source_view'],sha256='0'*64)
    c['collection_policy']=fixture.save(root/'permission.json',p)
    with pytest.raises(ValueError):policy.permit(c,prep)


def test_finite_schedule_has_two_single_pilots_and_exact_unique_residual(case):
    items=controller.schedule(case[3])
    assert len(items)==334 and items[0]['selection']==[1] and items[1]['selection']==[0]
    assert items[0]['id']=='nldas.0000' and items[1]['id']=='gauge.0000'
    for name,wanted in [('nldas',list(range(1,332))),('gauge',list(range(335)))]:
        selected=[i for x in items if x['component']==name for i in x['selection']]
        assert selected==wanted and len(selected)==len(set(selected))
    assert sum(x['plan']['request_count'] for x in items)==1328


def task():
    return dict(start_day='1993-02-01',end_exclusive='1993-03-01')


def test_independent_native_gauge_linear_means_and_log1p():
    data=fixture.gauge_payload(task());rows=audit.physical_gauge(json.dumps(data).encode(),task())
    assert len(rows)==28 and all(x['numerically_complete'] for x in rows)
    for i,r in enumerate(rows):
        assert float(r['mean_discharge_cms'])==pytest.approx((24*i+13)*.0283168466)
        assert r['log1p_discharge']==pytest.approx(__import__('math').log1p(float(r['mean_discharge_cms'])))


@pytest.mark.parametrize('change',['boundary','gap','negative','wrong_series','wrong_unit','pagination'])
def test_independent_native_reader_preserves_missingness_and_refuses_wrong_source(change):
    data=fixture.gauge_payload(task())
    if change=='boundary':data['features'].pop(0)
    if change=='gap':del data['features'][1:3]
    if change=='negative':data['features'][1]['properties']['value']='-1'
    if change=='wrong_series':data['features'][0]['properties']['time_series_id']='another'
    if change=='wrong_unit':data['features'][0]['properties']['unit_of_measure']='mm'
    if change=='pagination':data['links']=[dict(rel='next',href='https://example.invalid')]
    if change in ('wrong_series','wrong_unit','pagination'):
        with pytest.raises(ValueError):audit.physical_gauge(json.dumps(data).encode(),task())
    else:
        rows=audit.physical_gauge(json.dumps(data).encode(),task())
        assert not rows[0]['numerically_complete'] and rows[0]['mean_discharge_cms'] is None
