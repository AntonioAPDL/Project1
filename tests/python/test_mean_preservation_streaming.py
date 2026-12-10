"""Synthetic streamed-object checks; no source access or scientific approval."""
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import socket

import pytest


ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('mean_preservation_adapter_test',
    ROOT/'scripts/check_mean_weather_to_refit_readiness.py')
adapter = importlib.util.module_from_spec(spec); spec.loader.exec_module(adapter)


def save(path, value, *, raw=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = value if raw else (json.dumps(value, sort_keys=True) + '\n').encode()
    path.write_bytes(data)
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def ref(path, roots):
    path = Path(path)
    key = next(key for key, root in roots.items() if root in path.parents)
    data = path.read_bytes()
    return dict(root=key, path=path.relative_to(roots[key]).as_posix(), bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest())


@pytest.fixture
def world(tmp_path, monkeypatch):
    gate = adapter.engine()
    h = gate.streamed_preservation_helper
    roots = dict(repository=tmp_path/'main', runtime=tmp_path/'runtime')
    for path in roots.values(): path.mkdir()
    # These are two explicitly synthetic originals, not replacements for the
    # production profile's 50 objects. Only reviewed-profile constants are
    # changed; the path, streaming, identity and qualification logic is real.
    monkeypatch.setattr(h, 'REVIEWED_ROOTS', {key:str(path) for key,path in roots.items()})
    small = roots['repository']/'user_original.txt'
    large = roots['runtime']/'closed_capture'/'original.bin'
    save(small, b'preserved user original\n', raw=True)
    save(large, b'0123456789abcdef' * ((4*1024**2+4096)//16), raw=True)
    refs = sorted([ref(small, roots), ref(large, roots)], key=lambda r:(r['root'],r['path']))
    monkeypatch.setattr(h, 'REVIEWED_COUNT', len(refs))
    monkeypatch.setattr(h, 'REVIEWED_TOTAL_BYTES', sum(r['bytes'] for r in refs))
    monkeypatch.setattr(h, 'REVIEWED_SET_SHA256', h.digest(refs))
    baseline_path = roots['runtime']/'immutable_inventory.json'
    save(baseline_path, dict(status='HOLD_old_controller_only', protected_identity_checks=[dict(
        expected=dict(path=str(roots[r['root']]/r['path']),bytes=r['bytes'],sha256=r['sha256']),
        unchanged=True) for r in refs]))
    monkeypatch.setattr(h,'BASELINE',ref(baseline_path,roots))
    for name in h.CODE_FILES:
        save(roots['repository']/name, (ROOT/name).read_bytes(), raw=True)
    monkeypatch.setattr(socket,'getaddrinfo',lambda *a,**kw:pytest.fail('No network during preservation'))
    monkeypatch.setattr(socket,'create_connection',lambda *a,**kw:pytest.fail('No network during preservation'))
    return dict(gate=gate, h=h, roots=roots, refs=refs, small=small, large=large,
                snapshot=h.reviewed_snapshot(roots,gate))


def prove(w):
    return w['h'].verify_snapshot(w['snapshot'],w['roots'],w['gate'])


def qualification(w, proof=None):
    gate = w['gate']; proof = prove(w) if proof is None else proof
    path = w['roots']['runtime']/'fresh_proof.json'; save(path,proof)
    proof_ref = ref(path,w['roots'])
    identifier='reference_preservation_snapshot'
    record = dict(schema_version=1,kind='weather_to_refit_qualification',contract_id=gate.CONTRACT_ID,
        requirement_id=identifier,study_invariants_sha256=gate.invariant_digest(),status='qualified',
        scope=gate.QUALIFICATIONS[identifier]['scope'],qualified_at_utc=datetime.now(timezone.utc).isoformat(),
        policy_bindings={},prerequisite_qualifications={},
        claims={key:True for key in gate.QUALIFICATIONS[identifier]['claims']},evidence=[proof_ref],
        preservation_profile_id=w['h'].PROFILE_ID,preservation_snapshot=proof_ref,code_files=proof['code_files'])
    receipt=w['roots']['runtime']/'fresh_qualification.json';save(receipt,record)
    return record,dict(status='qualified',receipt=ref(receipt,w['roots']))


def validate(w,slot):
    return w['gate'].validate_qualification('reference_preservation_snapshot',slot,{},w['roots'],{})


def test_definition_does_not_claim_completed_original_checks(world):
    assert world['snapshot']['hash_checks_completed'] is False
    assert 'verified_originals' not in world['snapshot']


def test_explicit_streamed_proof_verifies_large_original(world):
    proof=prove(world)
    assert proof['hash_checks_completed'] is True
    assert proof['actual_verified_objects']==2 and proof['actual_verified_bytes']==sum(r['bytes'] for r in world['refs'])
    assert proof['checked_references']==world['refs']
    assert proof['raw_objects_copied'] is proof['source_adopted'] is proof['fitting_authorized'] is False
    assert proof['source_requests_made']==proof['model_fits_started']==0


def test_streamed_read_sizes_are_bounded_and_count_actual_bytes(world,monkeypatch):
    h=world['h'];actual=h.read_chunk;counts=[]
    def checked_read(handle,count):
        assert 0<count<=1024**2
        value=actual(handle,count);counts.append(len(value));return value
    monkeypatch.setattr(h,'read_chunk',checked_read)
    proof=prove(world)
    assert sum(counts)==proof['actual_verified_bytes'] and max(counts)<=1024**2


def test_legacy_reader_still_refuses_large_raw_object(world):
    large=next(r for r in world['refs'] if r['root']=='runtime')
    with pytest.raises(world['gate'].ContractError,match='invalid_evidence_size'):
        world['gate'].read_ref(large,world['roots'],json_document=False)
    assert prove(world)['hash_checks_completed']


def test_selected_profile_qualifies_without_weakening_other_gates(world):
    record,slot=qualification(world)
    assert validate(world,slot)==record
    assert world['gate'].streamed_preservation_verification['actual_verified_objects']==2
    contract=json.loads((ROOT/'config/weather_to_refit_mean_control_contract_20261209.json').read_bytes())
    contract['qualifications']['reference_preservation_snapshot']=slot
    report=world['gate'].evaluate(contract,world['roots'],target='versioned_input_preparation')
    assert report['qualifications']['reference_preservation_snapshot']['status']=='qualified'
    assert report['qualifications']['source_edition_availability']['status']=='blocked'
    assert report['qualifications']['versioned_input_release']['status']=='blocked'
    assert not report['production_ready'] and not report['ready_for_requested_stage']
    assert report['source_requests_made']==report['model_runs_launched']==0


def test_reusing_prior_proof_rehashes_originals(world,monkeypatch):
    proof=prove(world);calls=[];actual=world['h'].stream_original
    monkeypatch.setattr(world['h'],'stream_original',lambda ref,roots:calls.append(ref) or actual(ref,roots))
    result=world['h'].verify_snapshot(proof,world['roots'],world['gate'])
    assert len(calls)==2 and result['hash_checks_completed']


@pytest.mark.parametrize('change',['omitted','duplicate','extra','size','hash','metadata_substitute'])
def test_exact_original_set_cannot_change(world,change):
    snapshot=world['snapshot'];refs=snapshot['checked_references']
    if change=='omitted':refs.pop()
    elif change=='duplicate':refs[1]=copy.deepcopy(refs[0])
    elif change=='extra':refs.append(copy.deepcopy(refs[0]))
    elif change=='size':refs[0]['bytes']+=1
    elif change=='hash':refs[0]['sha256']='0'*64
    else:refs[1]=world['h'].BASELINE
    with pytest.raises(ValueError):prove(world)


@pytest.mark.parametrize('field,value',[
    ('profile_id','unknown'),('kind','weather_to_refit_reference_preservation_snapshot'),
    ('declared_total_bytes',1),('declared_object_count',50),('checked_set_sha256','0'*64),
    ('source_adopted',True),('fitting_authorized',True),('raw_objects_copied',True),('model_fits_started',1)])
def test_unknown_or_promoted_snapshot_refused(world,field,value):
    world['snapshot'][field]=value
    with pytest.raises(ValueError):prove(world)


def test_one_byte_original_corruption_refused(world):
    path=world['large']
    with path.open('r+b') as out:out.seek(100);out.write(b'x')
    with pytest.raises(ValueError,match='hash_or_length_changed'):prove(world)


@pytest.mark.parametrize('change',['grow','truncate','replace','touch'])
def test_mutation_during_streaming_refused(world,monkeypatch,change):
    h=world['h'];read=h.read_chunk;changed=[];path=world['large']
    def mutate(handle,count):
        block=read(handle,count)
        if not changed and os.fstat(handle.fileno()).st_ino==path.stat().st_ino and path.stat().st_size>h.CHUNK_BYTES:
            changed.append(True)
            if change=='grow':
                with path.open('ab') as out:out.write(b'x')
            elif change=='truncate':
                with path.open('r+b') as out:out.truncate(h.CHUNK_BYTES)
            elif change=='replace':
                data=path.read_bytes();path.rename(path.with_suffix('.old'));path.write_bytes(data)
            else:
                stamp=path.stat();os.utime(path,ns=(stamp.st_atime_ns,stamp.st_mtime_ns+1000))
        return block
    monkeypatch.setattr(h,'read_chunk',mutate)
    with pytest.raises(ValueError,match='grew|mutated|replaced'):prove(world)
    assert changed


def test_preexisting_size_change_refused(world):
    with world['large'].open('ab') as out:out.write(b'x')
    with pytest.raises(ValueError,match='size_or_type_changed'):prove(world)


@pytest.mark.parametrize('path',['../original','/absolute','x/../original','x//original','x\\original'])
def test_unsafe_relative_paths_refused(world,path):
    bad=dict(world['refs'][0],path=path)
    with pytest.raises(ValueError,match='object_path'):
        world['h'].stream_original(bad,world['roots'])


def test_symlink_original_refused_even_if_target_bytes_match(world):
    path=world['small'];other=path.with_suffix('.elsewhere');path.rename(other);path.symlink_to(other)
    with pytest.raises(ValueError,match='symlink_refused'):prove(world)


def test_parent_symlink_escape_refused(world,tmp_path):
    path=world['large'];data=path.read_bytes();path.unlink();path.parent.rmdir()
    elsewhere=tmp_path/'outside';elsewhere.mkdir();(elsewhere/'original.bin').write_bytes(data)
    path.parent.symlink_to(elsewhere,target_is_directory=True)
    with pytest.raises(ValueError,match='symlink_refused'):prove(world)


def test_isolated_worktree_cannot_substitute_main_root(world,tmp_path):
    other=tmp_path/'worktree';other.mkdir();roots=dict(world['roots'],repository=other)
    with pytest.raises(ValueError,match='reviewed_main_and_runtime_roots'):
        world['h'].verify_snapshot(world['snapshot'],roots,world['gate'])


def test_root_binding_in_snapshot_must_match_actual_roots(world):
    world['snapshot']['evidence_roots']['repository']='/another/worktree'
    with pytest.raises(ValueError,match='roots_changed'):prove(world)


def test_changed_baseline_metadata_refused(world):
    path=world['roots']['runtime']/world['h'].BASELINE['path'];path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(world['gate'].ContractError,match='identity_mismatch'):prove(world)


def test_unknown_receipt_profile_refused(world):
    record,slot=qualification(world);record['preservation_profile_id']='unknown'
    path=world['roots']['runtime']/slot['receipt']['path'];save(path,record);slot['receipt']=ref(path,world['roots'])
    with pytest.raises(world['gate'].ContractError,match='unknown_streamed'):validate(world,slot)


def test_receipt_cannot_use_unverified_definition(world):
    definition=world['snapshot'];definition['code_files']=[]
    _,slot=qualification(world,definition)
    with pytest.raises(world['gate'].ContractError,match='completed_streamed'):validate(world,slot)


@pytest.mark.parametrize('key',['protected_reference_identities_verified','new_outputs_separate','no_reference_deletion_or_replacement'])
def test_common_claim_rules_still_apply(world,key):
    record,slot=qualification(world);record['claims'][key]=False
    path=world['roots']['runtime']/slot['receipt']['path'];save(path,record);slot['receipt']=ref(path,world['roots'])
    with pytest.raises(world['gate'].ContractError,match='claims_incomplete'):validate(world,slot)


def test_qualification_cannot_predate_actual_proof(world):
    record,slot=qualification(world);record['qualified_at_utc']='2000-01-01T00:00:00Z'
    path=world['roots']['runtime']/slot['receipt']['path'];save(path,record);slot['receipt']=ref(path,world['roots'])
    with pytest.raises(world['gate'].ContractError,match='predates_proof'):validate(world,slot)


def test_current_code_binding_changes_refuse_qualification(world):
    record,slot=qualification(world)
    record['code_files'][1]['sha256']='0'*64
    path=world['roots']['runtime']/slot['receipt']['path'];save(path,record);slot['receipt']=ref(path,world['roots'])
    with pytest.raises(world['gate'].ContractError,match='current_code_mismatch'):validate(world,slot)


def test_proof_cannot_replace_direct_original_references_with_surrogates(world):
    proof=prove(world);proof['verified_originals'][0]['reference']=world['h'].BASELINE
    _,slot=qualification(world,proof)
    with pytest.raises(world['gate'].ContractError,match='actual_original_references'):validate(world,slot)


def test_malformed_streamed_proof_fails_as_a_blocked_qualification(world):
    proof=prove(world);proof['verified_originals'][0]=None
    _,slot=qualification(world,proof)
    with pytest.raises(world['gate'].ContractError,match='invalid_streamed_preservation_evidence'):
        validate(world,slot)


def test_executed_adapter_must_match_deployed_main_bytes(world):
    path=world['roots']['repository']/'scripts/check_mean_weather_to_refit_readiness.py'
    path.write_bytes(path.read_bytes()+b'\n# changed without review\n')
    with pytest.raises(ValueError,match='executed_mean_adapter_differs_from_main'):prove(world)


def test_default_receipts_delegate_to_unchanged_qualification(world,monkeypatch):
    gate=world['gate'];identifier='reference_preservation_snapshot';raw=world['refs'][0]
    path=world['roots']['runtime']/'ordinary_snapshot.json'
    save(path,dict(kind='weather_to_refit_reference_preservation_snapshot',hash_checks_completed=True,checked_references=[raw]))
    snapshot_ref=ref(path,world['roots'])
    record=dict(schema_version=1,kind='weather_to_refit_qualification',contract_id=gate.CONTRACT_ID,
        requirement_id=identifier,study_invariants_sha256=gate.invariant_digest(),status='qualified',
        scope=gate.QUALIFICATIONS[identifier]['scope'],qualified_at_utc=datetime.now(timezone.utc).isoformat(),
        policy_bindings={},claims={key:True for key in gate.QUALIFICATIONS[identifier]['claims']},
        evidence=[snapshot_ref],preservation_snapshot=snapshot_ref)
    receipt=world['roots']['runtime']/'ordinary_qualification.json';save(receipt,record)
    slot=dict(status='qualified',receipt=ref(receipt,world['roots']))
    monkeypatch.setattr(world['h'],'validate_qualification',lambda *a,**k:pytest.fail('Ordinary receipt cannot invoke streaming'))
    assert validate(world,slot)==record


def test_legacy_evaluator_bytes_remain_unchanged():
    assert hashlib.sha256((ROOT/'scripts/check_weather_to_refit_readiness.py').read_bytes()).hexdigest()==adapter.LEGACY_SHA256


def test_reviewed_production_profile_remains_exact_finite_original_set():
    gate=adapter.engine();h=gate.streamed_preservation_helper
    assert h.REVIEWED_COUNT==50 and h.REVIEWED_TOTAL_BYTES==394047041
    assert h.REVIEWED_SET_SHA256=='f04f94528274b5d1a46e96952394b350b1c6aa29b337cefd3886718c321374e8'
    assert h.CHUNK_BYTES==1024**2
