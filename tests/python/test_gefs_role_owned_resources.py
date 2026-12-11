"""Real retained-FLOCK proofs and unchanged resource assembly; no HTTP."""
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import socket
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2]/'scripts/gefs_role_owned_resources.py'
spec = importlib.util.spec_from_file_location('_owned_metadata_resource_tests', SOURCE)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)


def identity(path):
    p=Path(path); raw=p.read_bytes()
    return dict(path=str(p.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('No network allowed'))


@pytest.fixture
def owners(tmp_path,monkeypatch):
    family=tmp_path/'family';runtime=tmp_path/'runtime';campaign=tmp_path/'campaign'
    family.mkdir();runtime.mkdir();campaign.mkdir();(family/'claims').mkdir()
    source=tmp_path/'source.py';source.write_text('fixture source\n')
    monkeypatch.setattr(m,'CAMPAIGN',campaign);monkeypatch.setattr(m,'METADATA_SOURCE',source)
    manifest=dict(runtime=str(runtime),family_claim=dict(path=str(family/'claims/manifest.json')),
        retention_roots=[str(runtime)])
    streams=[]
    try:
        for path in (family/'.owner.lock',runtime/'.worker.lock',campaign/'.campaign.lock'):
            path.touch();stream=path.open('r');fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB);streams.append(stream)
        owned=dict(pid=os.getpid(),start_ticks=m.process_ticks(),source=identity(source),
            fds={str(Path(stream.name)):stream.fileno() for stream in streams})
        yield SimpleNamespace(manifest=manifest,owned=owned,streams=streams,source=source,family=family,
            runtime=runtime,campaign=campaign)
    finally:
        for stream in streams:
            if not stream.closed:stream.close()


def test_exact_kernel_flock_descriptors_are_accepted_without_reacquisition(owners):
    f=owners;result=m.verify_owned(f.manifest,f.owned,identity)
    assert result['pid']==os.getpid() and len(result['locks'])==3
    for stream in f.streams:
        with Path(stream.name).open('r') as other:
            with pytest.raises(BlockingIOError):fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert m.verify_owned(f.manifest,f.owned,identity)==result


@pytest.mark.parametrize('field,value',[('pid',-1),('pid',True),('start_ticks',-1),('start_ticks',False)])
def test_changed_pid_or_start_ticks_refuses(owners,field,value):
    owners.owned[field]=value
    with pytest.raises(ValueError,match='PID and start ticks'):m.verify_owned(owners.manifest,owners.owned,identity)


def test_changed_source_refuses(owners):
    owners.source.write_text('changed\n')
    with pytest.raises(ValueError,match='source changed'):m.verify_owned(owners.manifest,owners.owned,identity)


@pytest.mark.parametrize('mode',['missing','extra','duplicate','boolean'])
def test_exact_three_distinct_fd_map_required(owners,mode):
    d=owners.owned['fds'];keys=list(d)
    if mode=='missing':d.pop(keys[0])
    elif mode=='extra':d['/unknown']=123
    elif mode=='duplicate':d[keys[1]]=d[keys[0]]
    else:d[keys[0]]=True
    with pytest.raises(ValueError):m.verify_owned(owners.manifest,owners.owned,identity)


def test_released_live_descriptor_refuses_without_repair(owners):
    stream=owners.streams[0];fcntl.flock(stream,fcntl.LOCK_UN)
    with pytest.raises(ValueError,match='exclusive kernel FLOCK'):m.verify_owned(owners.manifest,owners.owned,identity)
    assert 'lock:' not in (Path('/proc/self/fdinfo')/str(stream.fileno())).read_text()


def test_shared_instead_of_exclusive_lock_refuses(owners):
    stream=owners.streams[0];fcntl.flock(stream,fcntl.LOCK_SH)
    with pytest.raises(ValueError,match='exclusive kernel FLOCK'):m.verify_owned(owners.manifest,owners.owned,identity)


def test_closed_descriptor_refuses(owners):
    owners.streams[0].close()
    with pytest.raises(OSError):m.verify_owned(owners.manifest,owners.owned,identity)


def test_replaced_owner_inode_refuses(owners):
    path=Path(owners.streams[0].name);path.unlink();path.touch()
    with pytest.raises(ValueError,match='inode changed'):m.verify_owned(owners.manifest,owners.owned,identity)


def test_symlink_owner_path_refuses(owners):
    path=Path(owners.streams[0].name);replacement=path.with_suffix('.retained');path.rename(replacement);path.symlink_to(replacement)
    with pytest.raises(ValueError,match='Canonical retained owner'):m.verify_owned(owners.manifest,owners.owned,identity)


def test_aliased_owner_inode_refuses(owners):
    path=Path(owners.streams[0].name);os.link(path,path.with_suffix('.alias'))
    with pytest.raises(ValueError,match='inode changed'):m.verify_owned(owners.manifest,owners.owned,identity)


def test_auditor_proxy_changes_only_probe_and_rechecks_live_ownership(owners):
    token=object();auditor=SimpleNamespace(terminal_receipts=token)
    proxy=m.OwnerAuditorProxy(auditor,owners.manifest,owners.owned,identity)
    assert proxy.terminal_receipts is token
    assert proxy.probe_owner({'runtime':owners.manifest['runtime']},owners.manifest)['pid']==os.getpid()
    fcntl.flock(owners.streams[1],fcntl.LOCK_UN)
    with pytest.raises(ValueError,match='exclusive kernel FLOCK'):
        proxy.probe_owner({'runtime':owners.manifest['runtime']},owners.manifest)


def test_proxy_refuses_different_manifest_or_runtime(owners):
    proxy=m.OwnerAuditorProxy(SimpleNamespace(),owners.manifest,owners.owned,identity)
    with pytest.raises(ValueError,match='owned weather manifest'):
        proxy.probe_owner({'runtime':'/different'},owners.manifest)
    with pytest.raises(ValueError,match='owned weather manifest'):
        proxy.probe_owner({'runtime':owners.manifest['runtime']},dict(owners.manifest,extra=True))


@pytest.fixture
def admission(owners,tmp_path,monkeypatch):
    packet=tmp_path/'packet.lock';packet.touch();stream=packet.open('r');fcntl.flock(stream,fcntl.LOCK_EX)
    st=os.fstat(stream.fileno());events=[]
    helper=SimpleNamespace(identity=identity,LOCK_PATH=packet,AUTHORITY='authority',BASE=tmp_path,
        _TRANSACTION=dict(pid=os.getpid(),fd=stream.fileno(),lock_identity=(st.st_dev,st.st_ino)),
        read_bound=lambda *a: {'bound':'authority'},
        validate_authority=lambda a,t:events.append(('validate',a)),
        shutil=SimpleNamespace(disk_usage=lambda p:SimpleNamespace(free=123456)),
        usage=lambda:{'fresh':'usage'},
        decide=lambda p,u,i,k: dict(status='ALLOW',prior=p,usage=u,incoming=i,packet=k))
    monkeypatch.setattr(m,'inherited_evidence',lambda *a:events.append(('inherited',a)) or {'fresh':'prior'})
    try:yield SimpleNamespace(owners=owners,helper=helper,events=events,stream=stream)
    finally:stream.close()


def test_guard_preserves_authority_fresh_measurements_free_and_original_decision(admission):
    f=admission;result=m.guard_owned(f.helper,f.owners.manifest,f.owners.owned,incoming=13,packet='monitor')
    assert [row[0] for row in f.events]==['validate','inherited']
    assert result['status']=='ALLOW' and result['incoming']==13 and result['packet']=='monitor'
    assert result['prior']==dict(fresh='prior',free_bytes=123456) and result['usage']=={'fresh':'usage'}
    assert result['owned_lock_observation']['pid']==os.getpid()


@pytest.mark.parametrize('mode',['missing','different_pid','different_inode'])
def test_guard_refuses_missing_or_changed_packet_transaction(admission,mode):
    f=admission
    if mode=='missing':f.helper._TRANSACTION=None
    elif mode=='different_pid':f.helper._TRANSACTION['pid']=-1
    else:f.helper._TRANSACTION['lock_identity']=(1,2)
    with pytest.raises(ValueError,match='transaction'):m.guard_owned(f.helper,f.owners.manifest,f.owners.owned)
    assert not f.events


def test_original_authority_refusal_is_preserved(admission):
    f=admission
    def reject(*a):raise ValueError('Frozen authority expired')
    f.helper.validate_authority=reject
    with pytest.raises(ValueError,match='Frozen authority expired'):m.guard_owned(f.helper,f.owners.manifest,f.owners.owned)


def test_original_resource_cap_refusal_is_preserved(admission):
    f=admission
    def reject(*a):raise ValueError('Candidate cap exceeded')
    f.helper.decide=reject
    with pytest.raises(ValueError,match='Candidate cap exceeded'):m.guard_owned(f.helper,f.owners.manifest,f.owners.owned)


def test_owner_rechecked_after_slow_scan(admission,monkeypatch):
    f=admission
    def scan(*a):
        fcntl.flock(f.owners.streams[0],fcntl.LOCK_UN)
        return {'fresh':'prior'}
    monkeypatch.setattr(m,'inherited_evidence',scan)
    with pytest.raises(ValueError,match='exclusive kernel FLOCK'):m.guard_owned(f.helper,f.owners.manifest,f.owners.owned)


def test_historical_assembly_matches_frozen_helper_field_for_field(tmp_path,monkeypatch):
    path=SOURCE.with_name('gefs_service_retry_resources.py')
    spec=importlib.util.spec_from_file_location('_owned_assembly_reference',path)
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    def saved(name,value):
        p=tmp_path/name;p.write_text(json.dumps(value));return identity(p)
    manifest=dict(runtime=str(tmp_path/'runtime'),retention_roots=[str(tmp_path/'candidate')])
    manifest_ref=saved('manifest.json',manifest)
    terminal_ref=saved('terminal.json',dict(manifest=manifest_ref,additional_retention_roots=[]))
    source=tmp_path/'source.py';source.write_text('frozen fixture')
    authority=tmp_path/'authority.json';authority.write_text('{}')
    campaign=tmp_path/'campaign';campaign.mkdir()
    config=saved('campaign.json',dict(resource_limits=dict(index_body_bytes=1100000000,
        maximum_attempts_per_request=2,maximum_total_attempts=1041600,minimum_free_bytes=old.MINIMUM_FREE,
        retained_bytes=old.CAMPAIGN_LIMIT,source_body_bytes=40000000000,workers=1)))
    snapshot=dict(resources=dict(ancillary=dict(logical_bytes=100,allocated_bytes=128),
        candidate=dict(logical_bytes=1000)),source_evidence=[identity(source),identity(source),terminal_ref],
        extra_roots=[],hard_cap_reasons=['HOLD_FREE_SPACE_RESERVE'])
    module=SimpleNamespace(FROZEN=source,OLD_AUTH=authority,original_resources=lambda:snapshot)
    freezer=SimpleNamespace(OLD_AUTH=authority,FROZEN=source,load=lambda *a:module,
        validate_snapshot=lambda s:None)
    sizes=dict(recovery=32,source=24,qualified=16,shared=32,physical=32)
    def ancestor(module,path,level):
        return dict(root=str(tmp_path/level),total=sizes[level]*old.MIB,
            usage=dict(logical_bytes=4,allocated_bytes=8,file_allocated_bytes=4),immutable_bindings=[identity(source)])
    for key,value in dict(FROZEN=source,FROZEN_SHA=identity(source)['sha256'],OLD_AUTH=authority,
        OLD_AUTH_SHA=identity(authority)['sha256'],_FROZEN=freezer,validate_ancestor=ancestor,
        BASE=tmp_path,ROOT=tmp_path/'root',CAMPAIGN=campaign,CAMPAIGN_CONFIG=Path(config['path']),
        shutil=SimpleNamespace(disk_usage=lambda p:SimpleNamespace(free=123456789))).items():
        monkeypatch.setattr(old,key,value)
    monkeypatch.setattr(m,'owned_snapshot',lambda *a:snapshot)
    assert m.inherited_evidence(old,manifest,{})==old.inherited_evidence()


@pytest.fixture
def snapshot(owners,tmp_path,monkeypatch):
    f=owners;events=[];mib=1024**2
    source=f.source;source_ref=identity(source)
    auth=dict(runtime=f.manifest['runtime'],manifest={'manifest':True},
        consumer_authorization={'consumer':True},collector=source_ref,frozen_monitor=source_ref)
    authority=tmp_path/'original_auth.json';authority.write_text(json.dumps(auth))
    auth_ref=identity(authority);physical=SimpleNamespace(OLD=tmp_path/'terminal')
    proof=dict(new_auditor=source_ref,new_completion=source_ref,old_completion=source_ref)
    bridge=SimpleNamespace(COMMON=tmp_path/'common',OLDROOT=tmp_path/'overnight',ROOT=physical.OLD,
        OLD_RESOURCE=source,identity=identity)
    corrected=SimpleNamespace(probe_owner=lambda *a:pytest.fail('Original lock-free observer must not run'))
    state=dict(processes_stopped_verified=True,closed_and_settled=True,closure_evidence=[source_ref])
    resources=dict(ancillary=dict(logical_bytes=1,allocated_bytes=1),
        candidate=dict(logical_bytes=10),summaries=dict(logical_bytes=1),free_bytes=10**12)
    def read_json(path):
        return (auth,auth_ref) if path==authority else (dict(total_origins=51),source_ref)
    def verify(auth,manifest,auditor):
        events.append('closure')
        assert isinstance(auditor,m.OwnerAuditorProxy)
        auditor.probe_owner(auth,manifest)
        return dict(state)
    def measure(*a):events.append('measure');return resources
    limits=dict(ancillary=64*mib,candidate=4*1024**3,summaries=16*mib)
    observer=SimpleNamespace(AUTH=authority,AUTH_SHA=auth_ref['sha256'],MIB=mib,CAPS=limits,
        FREE_COMPONENTS={'fixture':'unchanged'},COMMON=bridge.COMMON,AUDITOR=source,HELPER=source,
        FLAGS=dict(network_requests=0,model_fits_started=0,source_adopted=False,
            process_control=False,existing_controllers_modified=False),
        frozen_modules=lambda:(object(),SimpleNamespace(remaining_terminal_reservation=lambda:0)),
        read_json_status=read_json,
        verified_json=lambda ref:f.manifest if ref==auth['manifest'] else {'consumer':True},
        checked=lambda ref:source,resource_profile=lambda *a:{'fixture':'profile'},
        forecast_existing_growth=lambda progress,s,size:dict(candidate_native_growth_bound_known=s['closed_and_settled'],
            candidate_native_growth_upper_bound_bytes=0 if s['closed_and_settled'] else None),
        glofas_execution_state=lambda:dict(closed_and_stopped_verified=True,reservation_bytes=0),
        measured_resources=measure,hard_cap_reasons=lambda r:[],identity=identity)
    original=SimpleNamespace(verified_future_state=verify)
    monkeypatch.setattr(m,'adapter_modules',lambda *a:(bridge,source_ref,proof,observer,original,corrected))
    return SimpleNamespace(owners=f,events=events,state=state,resources=resources,observer=observer,
        original=original,physical=physical,bridge=bridge,proof=proof,helper=SimpleNamespace(identity=identity))


def test_owned_snapshot_executes_original_closure_before_fresh_measurement(snapshot):
    f=snapshot;result=m.owned_snapshot(f.helper,f.physical,f.owners.manifest,f.owners.owned)
    assert f.events==['closure','measure']
    assert result['future_state']['closed_and_settled'] is True
    assert result['resources'] is f.resources and result['limits'] is f.observer.CAPS
    assert result['corrected_auditor']==f.proof['new_auditor']
    assert result['original_failed_audit_preserved']==f.proof['old_completion']
    assert result['errors']==[] and result['network_requests']==0 and result['source_adopted'] is False
    assert result['extra_roots']==sorted({str(f.observer.COMMON),
        str(f.observer.COMMON.parent/'common_input_qualification_20261209_r01'),
        str(f.physical.OLD),str(f.bridge.COMMON),str(f.bridge.OLDROOT),str(f.bridge.ROOT)})


def test_owned_snapshot_does_not_override_original_failed_closure(snapshot):
    f=snapshot;f.state['closed_and_settled']=False
    result=m.owned_snapshot(f.helper,f.physical,f.owners.manifest,f.owners.owned)
    assert result['future_state']['closed_and_settled'] is False
    assert result['growth']['candidate_native_growth_bound_known'] is False
    path=SOURCE.with_name('gefs_503_recovery_resources.py')
    spec=importlib.util.spec_from_file_location('_owned_original_snapshot_refusal',path)
    frozen=importlib.util.module_from_spec(spec);spec.loader.exec_module(frozen)
    with pytest.raises(ValueError,match='closed and settled'):frozen.validate_snapshot(result)


def test_original_closure_exception_is_held_then_rejected_by_unchanged_snapshot_validator(snapshot):
    f=snapshot
    def reject(*a):raise ValueError('Original closed ledger counter mismatch')
    f.original.verified_future_state=reject
    result=m.owned_snapshot(f.helper,f.physical,f.owners.manifest,f.owners.owned)
    assert result['future_state']['closed_and_settled'] is False
    assert result['errors']==['HOLD_FUTURE_STATE_EVIDENCE']
    assert 'counter mismatch' in result['future_state']['reason']
    path=SOURCE.with_name('gefs_503_recovery_resources.py')
    spec=importlib.util.spec_from_file_location('_owned_original_error_refusal',path)
    frozen=importlib.util.module_from_spec(spec);spec.loader.exec_module(frozen)
    with pytest.raises(ValueError,match='non-free resource evidence'):frozen.validate_snapshot(result)


def test_original_authority_hash_or_manifest_change_refuses_snapshot(snapshot):
    f=snapshot;f.observer.AUTH_SHA='0'*64
    with pytest.raises(ValueError,match='terminal authority changed'):
        m.owned_snapshot(f.helper,f.physical,f.owners.manifest,f.owners.owned)
    assert not f.events


def test_actual_inherited_bridge_source_matches_explicit_closed_identity():
    helper=SimpleNamespace(identity=identity)
    assert m.bound_bridge_ref(helper,Path(m.OLD_BRIDGE_REF['path']))==m.OLD_BRIDGE_REF


@pytest.mark.parametrize('field,value',[('sha256','0'*64),('bytes',1),('path','/wrong/source.py')])
def test_inherited_bridge_source_change_refuses_before_import(field,value):
    changed=dict(m.OLD_BRIDGE_REF);changed[field]=value
    helper=SimpleNamespace(identity=lambda p:changed,
        _FROZEN=SimpleNamespace(load=lambda *a:pytest.fail('Changed source must not be imported')))
    physical=SimpleNamespace(__file__=str(Path(m.OLD_BRIDGE_REF['path']).with_name('physical_input_resources.py')))
    with pytest.raises(ValueError,match='inherited order-only bridge source changed'):
        m.adapter_modules(helper,physical)


FROZEN_PARENT=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/required_weather_20261211/scripts/gefs_metadata_owned_resources.py')


def test_only_documented_purpose_and_current_entry_identity_differ_from_frozen_bridge():
    raw=FROZEN_PARENT.read_bytes()
    assert len(raw)==14716
    assert hashlib.sha256(raw).hexdigest()=='26c39c5e5c947d77bb453af436666a5bcc056f12d418a4fcf0de037f0b7e6fea'
    old=raw.decode();new=SOURCE.read_text()
    assert old.index('from datetime import')>old.index('"""',old.index('"""')+3)
    assert new[new.index('from datetime import'):]==old[old.index('from datetime import'):].replace(
        "with_name('continue_required_gefs_metadata_recovery.py')",
        "with_name('continue_gefs_role_recovery.py')")
    assert 'separately authorized GEFS role recovery' in new[:new.index('from datetime import')]


def test_source_identity_names_only_the_new_role_coordinator():
    assert m.METADATA_SOURCE==SOURCE.resolve().with_name('continue_gefs_role_recovery.py')
    assert m.METADATA_SOURCE.name!='continue_required_gefs_metadata_recovery.py'


def test_a_witness_claiming_the_frozen_old_coordinator_is_rejected(owners):
    old=FROZEN_PARENT.with_name('continue_required_gefs_metadata_recovery.py')
    owners.owned['source']=identity(old)
    with pytest.raises(ValueError,match='Owned metadata source changed'):
        m.verify_owned(owners.manifest,owners.owned,identity)

