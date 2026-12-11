"""Read-only retirement proof and guarded immutable publication; no network."""
from contextlib import contextmanager
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import retire_unlaunched_gefs_metadata as m


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,sort_keys=True))
    return m.identity(path)


@pytest.fixture
def fixture(tmp_path,monkeypatch):
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('Retirement permits no network'))
    root=tmp_path/'runtime';control=root/'monitor/metadata_service_r01';control.mkdir(parents=True)
    meta=tmp_path/'metadata';meta.mkdir();proc=tmp_path/'proc';proc.mkdir()
    source=tmp_path/'continue_gefs_service_metadata.py';source.write_bytes(b'#'+b' '*45036)
    parent=tmp_path/'old_root_plan.md';parent.write_text('Original preparation\n')
    helper=tmp_path/'resources.py';helper.write_text('# frozen\n')
    for key,value in dict(ROOT=root,OLD_CONTROL=control,OLD_AUTHORITY=control/'authority.json',
        OLD_PLAN=control/'plan.json',OLD_SOURCE=source,META=meta,PROC=proc,
        RESOURCE_SOURCE=helper,OUTPUT=root/'monitor/required_scope_r01/prior_metadata_zero_request_retirement.json').items():
        monkeypatch.setattr(m,key,value)
    flags={key:False for key in ('source_adopted','fitting_authorized','old_authorities_changed',
        'old_allowances_reset','article_changed','reference_fits_modified','input_release_promoted')}
    plan=dict(kind='gefs_service_metadata_plan_v1',runtime=str(control),source=m.identity(source),
        root_plan=m.identity(parent),maximum_parents=9,maximum_attempts=18,limits={'retained_bytes':24*m.MIB},sources={'resources':m.identity(helper)},
        output_roots={name:str(meta/('run=service_retry_'+name+'_r01')) for name in ('pilot','inventory')},**flags)
    put(m.OLD_PLAN,plan)
    authority=dict(kind='gefs_service_metadata_authority_v1',root_review_approved=True,
        plan=m.identity(m.OLD_PLAN),source=m.identity(source),runtime=str(control),**flags)
    put(m.OLD_AUTHORITY,authority)
    def bind():
        monkeypatch.setattr(m,'OLD_SOURCE_SHA',m.identity(source)['sha256'])
        monkeypatch.setattr(m,'OLD_PLAN_SHA',m.identity(m.OLD_PLAN)['sha256'])
        monkeypatch.setattr(m,'OLD_AUTHORITY_SHA',m.identity(m.OLD_AUTHORITY)['sha256'])
        monkeypatch.setattr(m,'RESOURCE_SHA',m.identity(helper)['sha256'])
    successor_source=tmp_path/'continue_required_gefs_metadata.py';successor_source.write_text('# prospective source\n')
    monkeypatch.setattr(m,'SUCCESSOR_SOURCE',successor_source)
    monkeypatch.setattr(m,'SUCCESSOR_CONTROL',root/'monitor/required_metadata_r02')
    monkeypatch.setattr(m,'SUCCESSOR_OUTPUTS',{name:str(meta/('run=required_weather_'+name+'_r02')) for name in ('pilot','inventory')})
    bind()
    return SimpleNamespace(root=root,control=control,meta=meta,source=source,helper=helper,
        parent=parent,proc=proc,plan=plan,authority=authority,bind=bind)


def process(f,pid=12,*,argv=None,state='S',ticks=123):
    p=f.proc/str(pid);p.mkdir()
    fields=[state]+['0']*18+[str(ticks)]
    (p/'stat').write_text(f'{pid} (python) '+' '.join(fields))
    (p/'cmdline').write_bytes(b'\0'.join(os.fsencode(x) for x in
        (argv or ['python',str(f.source),'--authority',str(m.OLD_AUTHORITY)]))+b'\0')
    (p/'cwd').symlink_to(f.source.parent,target_is_directory=True)
    return p


def test_prepare_is_pure_and_confirms_only_unlaunched_scope(fixture):
    f=fixture;before={p:m.identity(p) for p in (m.OLD_PLAN,m.OLD_AUTHORITY,f.source)}
    result=m.prepare()
    assert result['status']=='UNLAUNCHED_ZERO_REQUESTS_CONFIRMED'
    assert result['shared_metadata_maximum_parents']==9 and result['shared_metadata_maximum_new_attempts']==18
    assert result['prior_request_allowance_spent']==result['prior_owned_children_started']==0
    assert result['prospective_plan'] is None and not m.OUTPUT.exists()
    assert result['source']==m.identity(Path(m.__file__).resolve())
    assert all(result[key]==value and type(result[key]) is type(value) for key,value in m.FLAGS.items())
    assert all(m.identity(path)==value for path,value in before.items())


def test_optional_plan_is_bound_in_validation_without_circular_dependency(fixture):
    f=fixture;new=f.root/'new_plan.md';new.write_text('Required source plan\n')
    receipt=m.prepare(new);put(m.OUTPUT,receipt)
    assert m.validate_receipt(m.identity(m.OUTPUT))==receipt
    new.write_text('Changed plan\n')
    with pytest.raises(ValueError,match='Bound evidence'):m.validate_receipt(m.identity(m.OUTPUT))


@pytest.mark.parametrize('name',['started.json','receipt.json','qualification.json','pilot.launch.json','.owner.lock'])
def test_any_old_execution_or_other_control_marker_refuses_retirement(fixture,name):
    (fixture.control/name).write_text('Evidence remains\n')
    with pytest.raises(ValueError,match='exactly unlaunched'):m.prepare()


@pytest.mark.parametrize('kind',['plan','authority','source','source_alias','parentplan','frozen_dependency'])
def test_old_evidence_changes_or_aliases_fail_before_retirement(fixture,kind):
    f=fixture
    if kind=='plan':m.OLD_PLAN.write_text('{}')
    elif kind=='authority':m.OLD_AUTHORITY.write_text('{}')
    elif kind=='source':f.source.write_text('changed')
    elif kind=='parentplan':f.parent.write_text('changed')
    elif kind=='frozen_dependency':f.helper.write_text('changed')
    else:
        f.source.rename(f.source.with_name('alias_target.py'))
        f.source.symlink_to(f.source.with_name('alias_target.py'))
    with pytest.raises(ValueError):m.prepare()


@pytest.mark.parametrize('name',['pilot','inventory'])
def test_any_prior_output_even_empty_or_symlinked_prevents_retirement(fixture,name):
    path=Path(fixture.plan['output_roots'][name]);path.mkdir()
    with pytest.raises(ValueError,match='output exists'):m.prepare()
    path.rmdir();path.symlink_to(fixture.meta/'missing')
    with pytest.raises(ValueError):m.prepare()


def test_any_shared_metadata_ledger_including_other_run_prevents_zero_cost_claim(fixture):
    path=fixture.meta/'run=other/requests.jsonl';path.parent.mkdir();path.touch()
    with pytest.raises(ValueError,match='Existing shared metadata requests'):m.prepare()


def test_symlinked_shared_run_is_not_an_unmeasured_exclusion(fixture):
    (fixture.meta/'run=alias').symlink_to(fixture.root,target_is_directory=True)
    with pytest.raises(ValueError,match='Canonical existing'):m.prepare()


@pytest.mark.parametrize('key,value',[('maximum_parents',10),('maximum_parents',True),
    ('maximum_attempts',19),('source_adopted',True),('fitting_authorized',True)])
def test_exact_pinned_scope_still_checked_when_fixture_hashes_rebound(fixture,key,value):
    f=fixture;plan=dict(f.plan,**{key:value});put(m.OLD_PLAN,plan)
    put(m.OLD_AUTHORITY,dict(f.authority,plan=m.identity(m.OLD_PLAN)));f.bind()
    with pytest.raises(ValueError):m.prepare()


def test_live_exact_source_and_authority_blocks_even_without_started_marker(fixture):
    process(fixture)
    rows=m.process_matches(m.OLD_SOURCE,m.OLD_AUTHORITY)
    assert rows[0]['pid']==12 and rows[0]['start_ticks']==123
    with pytest.raises(ValueError,match='active process'):m.prepare()


@pytest.mark.parametrize('argvmode',['relative','equals','module'])
def test_relative_equals_and_module_invocations_are_recognized(fixture,argvmode):
    f=fixture
    if argvmode=='relative':argv=['python',f.source.name,'--authority',os.path.relpath(m.OLD_AUTHORITY,f.source.parent)]
    elif argvmode=='equals':argv=['python',str(f.source),'--authority='+str(m.OLD_AUTHORITY)]
    else:argv=['python','-m',f.source.stem,'--authority',str(m.OLD_AUTHORITY)]
    process(f,argv=argv)
    with pytest.raises(ValueError,match='active process'):m.prepare()


def test_unrelated_authority_or_zombie_does_not_claim_active_metadata(fixture):
    process(fixture,argv=['python',str(fixture.source),'--authority','/another/authority.json'])
    process(fixture,pid=13,state='Z')
    assert m.process_matches(m.OLD_SOURCE,m.OLD_AUTHORITY)==[]
    assert m.prepare()['active_prior_source_authority_processes']==[]


def test_unknown_same_user_process_read_is_not_treated_as_absence(fixture,monkeypatch):
    p=process(fixture);original=Path.read_bytes
    def unreadable(path):
        if path==p/'cmdline':raise PermissionError('fixture proc denied')
        return original(path)
    monkeypatch.setattr(Path,'read_bytes',unreadable)
    with pytest.raises(PermissionError):m.prepare()


def test_receipt_revalidates_current_no_spend_state_and_exact_namespace(fixture):
    value=m.prepare();ref=put(m.OUTPUT,value)
    assert m.validate_receipt(ref)==value
    other=fixture.root/'wrong.json';put(other,value)
    with pytest.raises(ValueError,match='Exact new retirement'):m.validate_receipt(m.identity(other))
    (fixture.control/'started.json').write_text('started')
    with pytest.raises(ValueError,match='unlaunched'):m.validate_receipt(ref)


@pytest.mark.parametrize('key,value',[('prior_request_allowance_spent',1),('network_requests',False),
    ('old_clocks_changed',True),('shared_metadata_maximum_new_attempts',19)])
def test_forged_receipt_scope_or_bool_integer_confusion_refused(fixture,key,value):
    changed=dict(m.prepare(),**{key:value});put(m.OUTPUT,changed)
    with pytest.raises(ValueError,match='receipt or current'):m.validate_receipt(m.identity(m.OUTPUT))


def helper_fixture(f,monkeypatch,guard=None):
    calls=[]
    @contextmanager
    def lock():calls.append('lock');yield
    def save(path,value,packet):
        assert packet=='monitor';calls.append('save')
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('x') as stream:stream.write(json.dumps(value))
        return m.identity(path)
    helper=SimpleNamespace(ROOT=m.ROOT,ALLOCATIONS={'monitor':4*m.MIB},
        METADATA_EXECUTION_QUALIFIED=False,packet_lock=lock,
        guard=guard or (lambda *a,**k:calls.append('guard')),save=save)
    original=m.importlib.util.spec_from_file_location
    class Loader:
        def create_module(self,spec):return None
        def exec_module(self,module):module.__dict__.update(helper.__dict__)
    def spec(name,path):
        return importlib.util.spec_from_loader(name,Loader())
    monkeypatch.setattr(m.importlib.util,'spec_from_file_location',spec)
    return calls


def test_publish_uses_existing_guarded_monitor_allocation_and_is_immutable(fixture,monkeypatch):
    calls=helper_fixture(fixture,monkeypatch)
    ref=m.publish()
    assert m.validate_receipt(ref)['status']=='UNLAUNCHED_ZERO_REQUESTS_CONFIRMED'
    assert calls==['lock','guard','save']
    with pytest.raises(FileExistsError):m.publish()
    with pytest.raises(ValueError,match='exact new monitor'):m.publish(fixture.root/'wrong.json')


def test_publication_rechecks_after_slow_resource_admission(fixture,monkeypatch):
    def start(*args,**kwargs):(fixture.control/'started.json').write_text('new activity')
    calls=helper_fixture(fixture,monkeypatch,guard=start)
    with pytest.raises(ValueError,match='unlaunched'):m.publish()
    assert not m.OUTPUT.exists() and 'save' not in calls


def test_changed_resource_source_cannot_be_imported(fixture,monkeypatch):
    monkeypatch.setattr(m,'RESOURCE_SHA','0'*64)
    monkeypatch.setattr(m.importlib.util,'spec_from_file_location',lambda *a,**k:pytest.fail('Changed helper imported'))
    with pytest.raises(ValueError,match='Frozen resource helper changed'):m.publish()


def successor(f,retirement_ref):
    flags={key:False for key in ('source_adopted','fitting_authorized','old_authorities_changed',
        'old_allowances_reset','article_changed','reference_fits_modified','input_release_promoted')}
    plan=dict(kind='gefs_required_metadata_plan_v1',runtime=str(m.SUCCESSOR_CONTROL),
        source=m.identity(m.SUCCESSOR_SOURCE),retirement=retirement_ref,output_roots=m.SUCCESSOR_OUTPUTS,
        maximum_parents=9,maximum_attempts=18,limits=f.plan['limits'],**flags)
    ref=put(m.SUCCESSOR_CONTROL/'plan.json',plan)
    put(m.SUCCESSOR_CONTROL/'authority.json',dict(kind='gefs_required_metadata_authority_v1',
        root_review_approved=True,plan=ref,source=plan['source'],runtime=str(m.SUCCESSOR_CONTROL),**flags))


def test_retirement_remains_valid_after_legitimate_successor_spends(fixture):
    f=fixture;receipt=m.prepare();ref=put(m.OUTPUT,receipt);successor(f,ref)
    assert receipt['all_shared_metadata_run_ledgers_absent_at_retirement'] is True
    for name in ('pilot','inventory'):
        path=Path(m.SUCCESSOR_OUTPUTS[name])/'requests.jsonl';path.parent.mkdir();path.write_text('new actual spending\n')
    assert m.validate_receipt(ref)==receipt
    # A later receipt cannot recapture the historical zero-cost state.
    with pytest.raises(ValueError,match='Existing shared'):m.prepare()


def test_named_successor_without_exact_new_authority_does_not_bypass_retirement(fixture):
    ref=put(m.OUTPUT,m.prepare())
    path=Path(m.SUCCESSOR_OUTPUTS['pilot'])/'requests.jsonl';path.parent.mkdir();path.touch()
    with pytest.raises(ValueError,match='Canonical bounded'):m.validate_receipt(ref)


@pytest.mark.parametrize('run',['run=service_retry_pilot_r01','run=unknown'])
def test_old_or_unknown_later_spending_always_invalidates_retirement(fixture,run):
    ref=put(m.OUTPUT,m.prepare());successor(fixture,ref)
    path=fixture.meta/run/'requests.jsonl';path.parent.mkdir();path.touch()
    with pytest.raises(ValueError):m.validate_receipt(ref)


def test_successor_cannot_expand_shared_parent_or_attempt_cap(fixture):
    ref=put(m.OUTPUT,m.prepare());successor(fixture,ref)
    p=m.SUCCESSOR_CONTROL/'plan.json';a=m.SUCCESSOR_CONTROL/'authority.json'
    changed=m.read(p);changed['maximum_new_attempts']=19;changed['maximum_attempts']=19
    auth=m.read(a);auth['plan']=put(p,changed);put(a,auth)
    path=Path(m.SUCCESSOR_OUTPUTS['pilot'])/'requests.jsonl';path.parent.mkdir();path.touch()
    with pytest.raises(ValueError,match='Exact new r02'):m.validate_receipt(ref)
