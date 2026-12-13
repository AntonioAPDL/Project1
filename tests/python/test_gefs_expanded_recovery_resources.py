"""Finite successor arithmetic and immutable closed-prefix proof; no HTTP."""
from copy import deepcopy
import fcntl
import os
from pathlib import Path
from types import SimpleNamespace
import sys

import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_expanded_recovery_resources as q
import gefs_native_resources as native
import gefs_successor_inventory as inventory


def usage(logical=0,allocated=None,files=0,dirs=0):
    allocated=logical if allocated is None else allocated
    return dict(logical_bytes=logical,allocated_bytes=allocated,file_allocated_bytes=allocated,
                files=files,entries=files+dirs)


def values():
    meta=usage(q.MIB,2*q.MIB,files=10,dirs=3);controls=usage(q.MIB,files=10,dirs=3)
    return dict(free_bytes=100*q.GIB,candidate=usage(3*q.GIB,files=1000,dirs=100),
        recovery=q.add(meta,controls),metadata=meta,controls=controls,closed_metadata=usage(),
        current_chunk='2022-02',chunk_usage=meta,incoming=0)


def test_exact_preserved_obligations_and_only_finite_physical_growth():
    r=q.decision(**values())
    assert r['free_required']==70*q.GIB+320*q.MIB+189*q.MIB
    assert r['components']==dict(untouched_free_reserve_bytes=30*q.GIB,
        full_uncredited_campaign_reservation_bytes=40*q.GIB,scratch_reservation_bytes=320*q.MIB,
        finite_recovery_future_physical_growth_bytes=189*q.MIB)
    assert r['campaign_credit_bytes']==r['actual_old_bytes_removed']==0
    assert r['old_allowances_reset'] is r['old_authorities_mutated'] is False
    assert r['fitting_authorized'] is r['network_authorized'] is r['source_adopted'] is False


def test_allocated_growth_is_credited_once_without_using_logical_credit():
    v=values();before=q.decision(**v)
    growth=10*q.MIB
    for key in ('candidate','recovery','controls'):
        v[key]['allocated_bytes']+=growth;v[key]['file_allocated_bytes']+=growth
    after=q.decision(**v)
    assert before['free_required']-after['free_required']==growth
    assert after['recovery']['logical_bytes']==before['recovery']['logical_bytes']


def test_candidate_logical_capacity_is_a_hard_cap_without_ungranted_growth_reservation():
    v=values();a=q.decision(**v);v['candidate']['logical_bytes']+=500*q.MIB
    b=q.decision(**v)
    assert a['free_required']==b['free_required']
    v['candidate']['logical_bytes']=4*q.GIB+1
    with pytest.raises(ValueError,match='4 GiB'):q.decision(**v)


def test_pending_exposure_is_within_existing_physical_bound_not_double_reserved():
    v=values();v['incoming']=4097;r=q.decision(**v)
    assert r['free_required']==q.decision(**values())['free_required']
    assert r['pending_physical_exposure_bytes']==8192+65536
    assert r['pending_and_allocation_padding_inside_physical_cap'] is True


def test_finite_offline_preparation_write_bound_does_not_expand_transport_or_free_reserve():
    v=values();v['incoming']=16*q.MIB;r=q.decision(**v)
    assert r['free_required']==q.decision(**values())['free_required']
    assert r['pending_physical_exposure_bytes']==16*q.MIB+65536
    v['incoming']+=1
    with pytest.raises(ValueError,match='pending write'):q.decision(**v)


def test_exact_free_boundary_and_one_byte_shortage():
    v=values();v['free_bytes']=q.decision(**v)['free_required']
    assert q.decision(**v)['headroom_bytes']==0
    v['free_bytes']-=1
    with pytest.raises(ValueError,match='free-space'):q.decision(**v)


@pytest.mark.parametrize('bad',['aggregate','logical','physical','metadata','controls','files','dirs',
    'controlfiles','controldirs','chunkfiles','chunkdirs','pending','negative','bool','float',
    'classification','candidate_small','undeclared_metadata','no_chunk','wrong_month'])
def test_every_hard_cap_and_exact_domain_remains_binding(bad):
    v=values()
    if bad=='aggregate':v['candidate']['logical_bytes']=4*q.GIB+1
    elif bad=='logical':v['controls']['logical_bytes']=q.LOGICAL_CAP;v['recovery']=q.add(v['metadata'],v['controls'])
    elif bad=='physical':v['controls']['allocated_bytes']=q.PHYSICAL_CAP;v['recovery']=q.add(v['metadata'],v['controls'])
    elif bad=='metadata':v['metadata']['logical_bytes']=q.METADATA_CAP+1;v['recovery']=q.add(v['metadata'],v['controls'])
    elif bad=='controls':v['controls']['logical_bytes']=q.CONTROL_CAP+1;v['recovery']=q.add(v['metadata'],v['controls'])
    elif bad=='files':v['metadata']['files']=6001;v['metadata']['entries']=6001;v['recovery']=q.add(v['metadata'],v['controls'])
    elif bad=='dirs':v['metadata']['entries']=v['metadata']['files']+129;v['recovery']=q.add(v['metadata'],v['controls'])
    elif bad=='controlfiles':v['controls']=usage(files=q.CONTROL_FILE_CAP+1);v['recovery']=q.add(v['metadata'],v['controls'])
    elif bad=='controldirs':v['controls']=usage(dirs=q.CONTROL_DIRECTORY_CAP+1);v['recovery']=q.add(v['metadata'],v['controls'])
    elif bad=='chunkfiles':v['metadata']=v['chunk_usage']=usage(files=513);v['recovery']=q.add(v['metadata'],v['controls'])
    elif bad=='chunkdirs':v['metadata']=v['chunk_usage']=usage(dirs=9);v['recovery']=q.add(v['metadata'],v['controls'])
    elif bad=='pending':v['incoming']=q.PENDING_CAP+1
    elif bad=='negative':v['incoming']=-1
    elif bad=='bool':v['free_bytes']=True
    elif bad=='float':v['candidate']['files']=1.0
    elif bad=='classification':v['recovery']['logical_bytes']+=1
    elif bad=='candidate_small':v['candidate']=usage()
    elif bad=='undeclared_metadata':v['chunk_usage']=usage()
    elif bad=='no_chunk':v['current_chunk']=None
    elif bad=='wrong_month':v['current_chunk']='2023-01'
    with pytest.raises(ValueError):q.decision(**v)


def test_closed_chunk_retires_no_old_bytes_and_no_extra_padding_reservation():
    v=values();before=q.decision(**v);v['closed_metadata']=v['metadata']
    v['current_chunk']=v['chunk_usage']=None;after=q.decision(**v)
    assert before['free_required']==after['free_required']
    assert after['actual_old_bytes_removed']==0


def test_identity_rejects_aliases_changed_bytes_and_nonfinite_json(tmp_path):
    source=tmp_path/'source';source.write_bytes(b'{}\n');ref=q.identity(source)
    alias=tmp_path/'alias';alias.symlink_to(source)
    with pytest.raises(ValueError):q.identity(alias)
    source.write_bytes(b'[]\n')
    with pytest.raises(ValueError):q.checked(ref)
    alias.unlink();os.link(source,alias)
    with pytest.raises(ValueError):q.identity(source)


@pytest.mark.parametrize('raw',[b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":Infinity}'])
def test_strict_json_rejects_ambiguous_evidence(tmp_path,raw):
    p=tmp_path/'value';p.write_bytes(raw)
    with pytest.raises(ValueError):q.read(p)


def helper(tmp_path):
    def dedup(roots):
        roots=sorted(set(Path(p) for p in roots),key=lambda p:(len(p.parts),str(p)))
        return[p for p in roots if not any(other in p.parents for other in roots)]
    return SimpleNamespace(BASE=tmp_path,dedup_roots=dedup)


def fixture_profile(tmp_path,monkeypatch):
    root=tmp_path/'new';root.mkdir();old=tmp_path/'old';old.mkdir();(old/'HOLD').write_text('preserved')
    h=helper(tmp_path);groups=dict(aggregate_candidate=[str(old),str(root)],recovery=[str(root)],
                                recovery_metadata=[str(root/'metadata')])
    index=inventory.Inventory(h,groups,[str(root)]);context=(None,inventory,h,None,None,None,None)
    oldmodule=SimpleNamespace(_native=lambda:SimpleNamespace(_closed_process=native._closed_process,
        _hot_locks=native._hot_locks))
    profile=dict(new_root=str(root),scope_plan={'path':str(root/'scope')},predecessor=dict(refs={},processes=[]),
        groups=groups,closed_candidate=q.add(index.full('aggregate_candidate'),index.full('recovery'),-1),
        old_closed_fingerprint=index.fingerprint,closed_chunks={},lock_paths=[str(tmp_path/('owner%d'%i)) for i in range(3)])
    monkeypatch.setattr(q,'_profile',lambda p:p)
    previous=dict(groups={'aggregate_candidate':[str(old)]},lock_paths=profile['lock_paths'])
    monkeypatch.setattr(q,'_context',lambda p:(oldmodule,previous,context))
    monkeypatch.setattr(q,'_inherited',lambda *a:dict(all_old_logical_and_ancestral_checks_reexecuted=True))
    monkeypatch.setattr(q,'checked',lambda ref,maximum=32*q.MIB:Path(ref['path']))
    monkeypatch.setattr(q.shutil,'disk_usage',lambda _:SimpleNamespace(free=100*q.GIB))
    return profile,root,old,context


def test_full_boundary_preserves_old_hold_and_detects_changed_closed_tree(tmp_path,monkeypatch):
    p,root,old,context=fixture_profile(tmp_path,monkeypatch)
    r=q.guard(p,full=True)
    assert r['full_closed_tree_revalidated'] is True and r['all_old_logical_and_ancestral_checks_reexecuted'] is True
    (old/'HOLD').write_text('modified')
    with pytest.raises(ValueError,match='Closed predecessor'):q.guard(p,full=True)


def test_hot_guard_requires_actual_three_original_kernel_locks(tmp_path,monkeypatch):
    p,root,old,context=fixture_profile(tmp_path,monkeypatch)
    streams=[Path(path).open('wb') for path in p['lock_paths']]
    try:
        with pytest.raises(ValueError,match='actual three original FLOCKs'):q.guard(p,current_chunk='2022-02')
        for stream in streams:fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        r=q.guard(p,current_chunk='2022-02');assert r['full_closed_tree_revalidated'] is False
        assert r['actual_three_original_FLOCKs_required_for_hot_check'] is True
    finally:
        for stream in streams:stream.close()


def test_full_guard_rejects_an_inherited_live_writer(tmp_path,monkeypatch):
    p,root,old,context=fixture_profile(tmp_path,monkeypatch)
    p['predecessor']['processes']=[dict(pid=os.getpid(),start_ticks=int(Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19]))]
    with pytest.raises(ValueError,match='writer remains live'):q.guard(p,full=True)


def test_independent_chunk_freezes_disjoint_directory_union_and_cannot_reopen(tmp_path,monkeypatch):
    p,root,old,context=fixture_profile(tmp_path,monkeypatch)
    chunk=root/'metadata'/'chunk=2022-02';chunk.mkdir(parents=True)
    for name in ('handoff','receipt.json','entry.py'):(root/name).write_text('{}\n')
    accepted=chunk/'accepted.json';value=dict(kind='gefs_expanded_recovery_chunk_acceptance_v1',status='PASS',
        chunk='2022-02',parents=121,scope_plan=p['scope_plan'],handoff=q.identity(root/'handoff'),
        receipt=q.identity(root/'receipt.json'),source=q.identity(root/'entry.py'),
        source_adopted=False,input_release_promoted=False,fitting_authorized=False,
        model_fits_started=0,old_allowances_reset=False)
    import json
    accepted.write_text(json.dumps(value)+'\n');new=q.close_chunk(p,'2022-02',q.identity(accepted),121)
    assert not p['closed_chunks'] and new['closed_chunks']['2022-02']['parents']==121
    q.guard(new,full=True)
    with pytest.raises(ValueError,match='cannot reopen'):q.guard(new,full=True,current_chunk='2022-02')
    accepted.write_text(json.dumps(dict(value,parents=120))+'\n')
    with pytest.raises(ValueError,match='Immutable successor'):q.guard(new,full=True)


def test_resource_module_has_no_http_process_launch_or_signal_interface():
    source=Path(q.__file__).read_text()
    assert 'import requests' not in source and 'import urllib' not in source
    assert 'import subprocess' not in source and 'os.kill(' not in source


def test_profile_keeps_exact_caps_flags_and_predecessor_binding(monkeypatch):
    own=dict(path=str(Path(q.__file__).resolve()),bytes=1,sha256='x')
    monkeypatch.setattr(q,'identity',lambda path:own)
    p=dict(kind='gefs_expanded_recovery_resource_profile_v1',new_root=str(q.NEW_ROOT),
        resource_source=own,closed_chunks={},predecessor=dict(source=q.OLD_SOURCE,profile=q.OLD_PROFILE,
            original_HOLD_preserved=True,physically_closed=True),caps=dict(logical_bytes=q.LOGICAL_CAP,
            allocated_bytes=q.PHYSICAL_CAP,metadata_bytes=q.METADATA_CAP,control_bytes=q.CONTROL_CAP,
            files=q.FILE_CAP,directories=q.DIRECTORY_CAP,pending_bytes=q.PENDING_CAP,
            maximum_chunks=q.MAX_CHUNKS),**q.FLAGS)
    assert q._profile(p) is p
    for key in('network_authorized','fitting_authorized','source_adopted','old_allowances_reset'):
        wrong=deepcopy(p);wrong[key]=True
        with pytest.raises(ValueError):q._profile(wrong)
    wrong=deepcopy(p);wrong['predecessor']['original_HOLD_preserved']=False
    with pytest.raises(ValueError):q._profile(wrong)
    wrong=deepcopy(p);wrong['predecessor']['profile']['sha256']='changed'
    with pytest.raises(ValueError):q._profile(wrong)
    wrong=deepcopy(p);wrong['caps']['logical_bytes']+=1
    with pytest.raises(ValueError):q._profile(wrong)


def test_resource_membership_and_actual_owner_lock_names_cannot_change(tmp_path,monkeypatch):
    p,root,old,context=fixture_profile(tmp_path,monkeypatch)
    p['groups']['aggregate_candidate']=[str(root)]
    with pytest.raises(ValueError,match='membership or owner locks'):q.guard(p,full=True)
