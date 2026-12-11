"""Read-only required-scope and durable accounting checks; no provider access."""
from datetime import date,timedelta
import importlib.util
import json
from pathlib import Path
import socket

import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/qualify_gefs_required_scope.py'
spec=importlib.util.spec_from_file_location('_required_scope_tests',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('No network allowed'))


def write(path,value):
    path.write_text(json.dumps(value));return m.identity(path)


def request(url,rid='1'):
    return dict(event='request',request_id=rid,url=url,byte_start=None,byte_end=None,reserved_bytes=131072)


URL='https://noaa-gefs-pds.s3.amazonaws.com/gefs.20221213/00/atmos/pgrb2ap5/gep30.t00z.pgrb2a.0p50.f246.idx'


def ledger(tmp_path,events):
    p=tmp_path/'ledger';p.write_text(''.join(json.dumps(e)+'\n' for e in events));return m.identity(p)


def complete(url=URL):
    return [request(url),dict(event='body_charge',request_id='1',read_bytes=4),
        dict(event='request_complete',request_id='1',response_body_bytes=4)]


def test_body_unread_two503_requests_remain_failed_with_closed_zero_exposure(tmp_path):
    events=[]
    for _ in range(2):
        events += [request(URL),dict(event='response_headers',request_id='1',status=503),
            dict(event='request_error',request_id='1',error_type='ValueError',error='HTTP status')]
    events += [dict(event='http503_response_evidence'),dict(event='http503_retry_decision'),
        dict(event='transport_recovery_decision')]
    proof=m.replay_ledger(ledger(tmp_path,events))
    assert proof['unresolved']==[dict(url=URL,attempts=2,last_event='request_error')]
    assert proof['counters']==dict(bytes=0,index_bytes=0,observed_bytes=0,uncertain_bytes=0,request_attempts=2)
    assert proof['pending_requests']==0 and proof['maximum_exact_attempts']==2


def test_failed_then_successful_lifetime_request_resolves_without_erasing_attempt(tmp_path):
    proof=m.replay_ledger(ledger(tmp_path,[request(URL),dict(event='request_error',request_id='1')]+complete()))
    assert proof['unresolved']==[] and proof['counters']['request_attempts']==2
    assert proof['counters']['bytes']==4


@pytest.mark.parametrize('mutation',['pending','third','overcharge','false_amount','native','unknown','bad_complete','uncertain'])
def test_invalid_or_unsettled_legacy_accounting_blocks_scope_release(tmp_path,mutation):
    e=complete()
    if mutation=='pending':e=[request(URL)]
    elif mutation=='third':e=e*3
    elif mutation=='overcharge':e[1]['read_bytes']=131073
    elif mutation=='false_amount':e[1]['read_bytes']=True
    elif mutation=='native':e[0]['url']=URL[:-4]
    elif mutation=='unknown':e.append(dict(event='invented'))
    elif mutation=='bad_complete':e[2]['response_body_bytes']=5
    else:e[1]=dict(event='uncertain_body_bound_charge',request_id='1',charged_bytes=4)
    with pytest.raises(ValueError):m.replay_ledger(ledger(tmp_path,e))


def test_changed_closed_ledger_is_not_treated_as_appendable_ancestry(tmp_path):
    ref=ledger(tmp_path,complete());Path(ref['path']).write_text(Path(ref['path']).read_text()+'{}\n')
    with pytest.raises(ValueError,match='Bound evidence'):m.replay_ledger(ref)


def test_exact_prefix_identity_can_be_verified_without_calling_tail_complete(tmp_path):
    p=tmp_path/'ledger';p.write_bytes(b'first\n');ref=m.identity(p);p.write_bytes(b'first\ntail\n')
    assert m.checked(ref,prefix=True)==p
    with pytest.raises(ValueError):m.checked(ref)


def scope_fixture():
    cfg=m.read(m.BASE/'gefs_remaining_origins_20261208_r01/sources/gefs_remaining_origins_20261208.json')
    origins=[x['date'] for x in m.read(m.checked(cfg['canonical_origins']))['origins']]
    metadata=m.read(m.META/'plan.r03.json')
    return origins,metadata


def test_actual_required_scope_is_mean_control_and_excludes_failed_perturbed_member():
    origins,metadata=scope_fixture();scope,required=m.required_scope(origins,metadata)
    assert scope['metadata_parents']==960 and scope['history_parents']==6568
    assert scope['future_parents']==11424 and scope['overlapping_parents']==400 and len(required)==17592
    assert URL not in required
    assert all('/geavg.' in u or '/gec00.' in u for u in required)
    assert scope['history_days']==821


@pytest.mark.parametrize('mutation',['duplicate_origin','missing_metadata','changed_role','shifted_issue'])
def test_shifted_or_incomplete_scientific_calendars_are_refused(mutation):
    origins,metadata=scope_fixture()
    if mutation=='duplicate_origin':origins[-1]=origins[-2]
    elif mutation=='missing_metadata':metadata['tasks'].pop()
    elif mutation=='changed_role':metadata['tasks'][0]['task']['role']='perturbed_member'
    else:metadata['tasks'][0]['task']['weather_issue_date']='2020-09-25'
    with pytest.raises(ValueError):m.required_scope(origins,metadata)


def test_live_process_identity_refuses_even_with_a_closed_receipt(tmp_path):
    root=tmp_path/'42';root.mkdir();fields=['S']+['0']*18+['999'];(root/'stat').write_text('42 (fixture) '+' '.join(fields))
    with pytest.raises(ValueError,match='still alive'):m.stopped(42,999,tmp_path)
    assert m.stopped(42,998,tmp_path)['stopped']
    fields[0]='Z';(root/'stat').write_text('42 (fixture) '+' '.join(fields))
    assert m.stopped(42,999,tmp_path)['stopped']


@pytest.fixture
def certificate(tmp_path,monkeypatch):
    dep=tmp_path/'dependency';dep.write_text('immutable\n');e=m.identity(dep)
    value=dict(kind='gefs_required_mean_control_scope_certificate_v1',status=m.STATUS,
        source=m.identity(SOURCE),root_plan=None,retirement=None,
        legacy=dict(stopped_processes=[],closed_evidence_refs=[e],global_individual_member_inventory_complete=False),**m.FLAGS)
    calls=[]
    def prepare(*args):m.checked(e);calls.append(args);return value
    monkeypatch.setattr(m,'prepare',prepare)
    ref=write(tmp_path/'certificate.json',value)
    return value,ref,dep,calls


def test_certificate_remains_explicitly_partial_and_cache_is_identity_bound(certificate):
    value,ref,dep,calls=certificate
    assert m.validate_certificate(ref)==value and len(calls)==1
    assert m.validate_certificate(ref)==value and len(calls)==1
    assert m.validate_certificate(ref,force_deep=True)==value and len(calls)==2
    assert value['global_legacy_inventory_complete'] is False
    assert value['legacy']['global_individual_member_inventory_complete'] is False
    assert value['old_failure_reclassified_as_success'] is False
    dep.write_text('changed\n')
    with pytest.raises(ValueError):m.validate_certificate(ref)


@pytest.mark.parametrize('field,value',[('status','INVENTORY_COMPLETE'),('global_legacy_inventory_complete',True),
    ('legacy_retry_authorized',True),('model_fits_started',False),('source_adopted',True)])
def test_certificate_cannot_turn_partial_failure_into_global_success_or_new_authority(certificate,field,value,tmp_path):
    old,_,_,_=certificate
    changed=dict(old,**{field:value});ref=write(tmp_path/'modified.json',changed)
    with pytest.raises(ValueError):m.validate_certificate(ref)


@pytest.mark.parametrize('raw',['{"a":1,"a":2}','{"a":NaN}'])
def test_ambiguous_or_nonfinite_evidence_is_refused(tmp_path,raw):
    p=tmp_path/'bad.json';p.write_text(raw)
    with pytest.raises(ValueError):m.read(p)



def test_cached_certificate_rechecks_native_readback_paths_not_embedded_in_json(certificate,tmp_path,monkeypatch):
    value,ref,dep,calls=certificate
    native=tmp_path/'native';native.write_bytes(b'qualified native');native_ref=m.identity(native)
    monkeypatch.setattr(m,'_READBACK_PATHS',{str(native)})
    original=m.prepare
    def prepare(*args):m.checked(native_ref);return original(*args)
    monkeypatch.setattr(m,'prepare',prepare)
    m.validate_certificate(ref);m.validate_certificate(ref)
    assert len(calls)==1
    native.write_bytes(b'changed native')
    with pytest.raises(ValueError):m.validate_certificate(ref)


def test_retirement_is_revalidated_on_every_cached_call(certificate,tmp_path,monkeypatch):
    from types import SimpleNamespace
    value,_,dep,calls=certificate
    retired=tmp_path/'retirement.json';source=tmp_path/'retire.py'
    source.write_text('# fixed retirement source\n')
    value['retirement']=write(retired,{'retired':True});value['retirement_source']=m.identity(source)
    ref=write(tmp_path/'with_retirement.json',value);checks=[]
    def validate(retirement):
        checks.append(retirement)
        if len(checks)==3:raise ValueError('Old metadata unexpectedly spent')
    monkeypatch.setattr(m,'load',lambda *args:SimpleNamespace(validate_receipt=validate))
    m.validate_certificate(ref);m.validate_certificate(ref)
    assert len(calls)==1 and len(checks)==2
    with pytest.raises(ValueError,match='unexpectedly spent'):m.validate_certificate(ref)



def test_only_schema_declared_nested_ledger_prefix_may_have_a_closed_appended_descendant(tmp_path):
    path=tmp_path/'ledger';path.write_bytes(b'first\n');prefix=m.identity(path)
    path.write_bytes(b'first\nsettled tail\n');closed=m.identity(path)
    seen=set()
    proof=m.verify_readback_closure([{'phase_baseline':{'ledger_prefix':prefix}}],{str(path):closed},seen)
    assert proof[0]['field_path']==['phase_baseline','ledger_prefix']
    assert proof[0]['prefix_bytes']==6 and proof[0]['closed_descendant']==closed
    with pytest.raises(ValueError,match='Bound evidence'):
        m.verify_readback_closure([{'ordinary_full_identity':prefix}],{str(path):closed},seen)
    with pytest.raises(ValueError,match='closed descendant'):
        m.verify_readback_closure([{'ledger_prefix':prefix}],{},set())
