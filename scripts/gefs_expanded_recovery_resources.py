#!/usr/bin/env python3
"""Finite sibling resources for recovery of the closed GEFS metadata prefix.

The earlier HOLD, spent allowances and actual files stay unchanged. After all
old writers close and their trees become immutable, only this new namespace's
finite physical growth is reserved. Every old hard cap and the aggregate 4 GiB
logical ceiling remain binding, together with the untouched 30 GiB floor,
full uncredited 40 GiB campaign and 320 MiB scratch. No HTTP or fitting API.
"""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import time

MIB=1024**2; GIB=1024**3
FIELDS=('logical_bytes','allocated_bytes','file_allocated_bytes','files','entries')
BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
OLD_ROOT=BASE/'gefs_expanded_preparation_20261212_r01'
NEW_ROOT=BASE/'gefs_expanded_recovery_20261212_r01'
OLD_SOURCE=dict(path=str(OLD_ROOT/'sources/gefs_expanded_resources.py'),bytes=23203,
    sha256='36841ddb58c0be6abea3d5cf6194ffaffc00f2a899f5a0a25d48c896778c8255')
OLD_PROFILE=dict(path=str(OLD_ROOT/'remaining.profile.13.json'),bytes=159039,
    sha256='9e5104060ce3eb341caafbd7a45d065d9c50f92fb90d62fc7bc5f26531e51546')
LOGICAL_CAP=160*MIB; PHYSICAL_CAP=192*MIB; METADATA_CAP=112*MIB; CONTROL_CAP=48*MIB
FILE_CAP=6000; DIRECTORY_CAP=128; CONTROL_FILE_CAP=256; CONTROL_DIRECTORY_CAP=32
# Bounded offline handoff publication may be larger than an HTTP index. The
# acquisition transport separately retains its 128 KiB body / 16 KiB headers
# and 640 KiB request exposure; this limit authorizes no network operation.
PENDING_CAP=16*MIB; MAX_CHUNKS=11
FLAGS=dict(old_allowances_reset=False,old_authorities_mutated=False,source_adopted=False,
    input_release_promoted=False,fitting_authorized=False,model_fits_started=0,
    native_GRIB_GETs_authorized=0,network_authorized=False)
_MODULE=None


def need(ok,message='RECOVERY_RESOURCE_REFUSED'):
    if not ok:raise ValueError(message)


def integer(value):
    need(type(value) is int and value>=0,'Exact nonnegative integer required');return value


def _stamp(s):
    return(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_blocks)


def identity(path,maximum=32*MIB):
    path=Path(path);need(path.is_absolute() and path==path.resolve() and not path.is_symlink())
    before=path.lstat();need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=maximum)
    digest=hashlib.sha256();size=0
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        need(_stamp(os.fstat(stream.fileno()))==_stamp(before))
        while True:
            raw=stream.read(min(MIB,maximum-size+1))
            if not raw:break
            size+=len(raw);need(size<=maximum);digest.update(raw)
        need(_stamp(os.fstat(stream.fileno()))==_stamp(before))
    need(_stamp(path.lstat())==_stamp(before) and size==before.st_size,'Resource reference changed')
    return dict(path=str(path),bytes=size,sha256=digest.hexdigest())


def checked(ref,maximum=32*MIB):
    need(type(ref) is dict and set(ref)=={'path','bytes','sha256'} and identity(ref['path'],maximum)==ref,
         'Bound recovery evidence changed');return Path(ref['path'])


def read(path,maximum=32*MIB):
    ref=identity(path,maximum);raw=Path(path).read_bytes()
    def pairs(rows):
        value={}
        for key,item in rows:need(key not in value,'Duplicate resource JSON key');value[key]=item
        return value
    result=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:need(False,'Nonfinite resource JSON'))
    need(identity(path,maximum)==ref);return result


def _old():
    global _MODULE
    checked(OLD_SOURCE)
    if _MODULE is None:
        spec=importlib.util.spec_from_file_location('_recovery_closed_expanded_resources',OLD_SOURCE['path'])
        _MODULE=importlib.util.module_from_spec(spec);spec.loader.exec_module(_MODULE)
    return _MODULE


def usage(value):
    need(type(value) is dict and set(value)==set(FIELDS))
    for key in FIELDS:integer(value[key])
    need(value['allocated_bytes']>=value['file_allocated_bytes'] and value['entries']>=value['files'])
    return value


def add(left,right,sign=1):
    return usage({key:left[key]+sign*right[key] for key in FIELDS})


def chunk_name(name):
    need(type(name) is str and re.fullmatch(r'2022-(0[2-9]|1[0-2])',name),
         'Exact finite recovery month required');return name


def decision(*,free_bytes,candidate,recovery,metadata,controls,closed_metadata,
             current_chunk=None,chunk_usage=None,incoming=0):
    for value in(free_bytes,incoming):integer(value)
    for value in(candidate,recovery,metadata,controls,closed_metadata):usage(value)
    need(recovery==add(metadata,controls),'Recovery allocation classification is not a disjoint union')
    need(all(candidate[key]>=recovery[key] for key in FIELDS),'Successor exceeds aggregate measured allocation')
    need(incoming<=PENDING_CAP,'Recovery pending write cap exceeded')
    pending=((incoming+4095)//4096)*4096+65536 if incoming else 0
    need(candidate['logical_bytes']+incoming<=4*GIB,'Aggregate candidate 4 GiB ceiling exceeded')
    need(recovery['logical_bytes']+incoming<=LOGICAL_CAP,'Recovery logical cap exceeded')
    need(recovery['allocated_bytes']+pending<=PHYSICAL_CAP,'Recovery physical cap including pending exposure exceeded')
    need(metadata['logical_bytes']+incoming<=METADATA_CAP,'Recovery metadata cap exceeded')
    need(controls['logical_bytes']+incoming<=CONTROL_CAP,'Recovery control cap exceeded')
    need(recovery['files']<=FILE_CAP and recovery['entries']-recovery['files']<=DIRECTORY_CAP,
         'Recovery file or directory cap exceeded')
    need(controls['files']<=CONTROL_FILE_CAP and controls['entries']-controls['files']<=CONTROL_DIRECTORY_CAP,
         'Recovery control file or directory cap exceeded')
    empty=dict.fromkeys(FIELDS,0)
    need(add(metadata,closed_metadata,-1)==(chunk_usage if chunk_usage is not None else empty),
         'Metadata outside the mutable or immutable chunk domain')
    if current_chunk is None:need(chunk_usage is None,'Undeclared mutable metadata chunk')
    else:
        chunk_name(current_chunk);need(chunk_usage is not None);usage(chunk_usage)
        need(chunk_usage['files']<=512 and chunk_usage['entries']-chunk_usage['files']<=8,
             'Recovery active chunk allocation exceeded')
    components=dict(untouched_free_reserve_bytes=30*GIB,
        full_uncredited_campaign_reservation_bytes=40*GIB,scratch_reservation_bytes=320*MIB,
        finite_recovery_future_physical_growth_bytes=PHYSICAL_CAP-recovery['allocated_bytes'])
    required=sum(components.values())
    need(free_bytes>=required,'Finite recovery free-space reserve does not fit')
    return dict(status='ALLOW',policy_kind='gefs_expanded_finite_successor_resources_v1',free_bytes=free_bytes,
        free_required=required,headroom_bytes=free_bytes-required,components=components,candidate=candidate,
        recovery=recovery,metadata=metadata,controls=controls,current_chunk=current_chunk,incoming=incoming,
        pending_physical_exposure_bytes=pending,pending_and_allocation_padding_inside_physical_cap=True,
        whole_unused_candidate_capacity_not_a_new_write_authority=True,all_old_hard_caps_preserved=True,
        actual_old_bytes_removed=0,campaign_credit_bytes=0,**FLAGS)


def _closure():
    old=_old();oldprofile=read(checked(OLD_PROFILE));old._profile(oldprofile)
    names=('remaining.final.json','remaining.watch.final.json','remaining.launch.json','remaining.watch.launch.json')
    refs={name:identity(OLD_ROOT/name,2*MIB) for name in names}
    values={name:read(ref['path'],2*MIB) for name,ref in refs.items()}
    final=values['remaining.final.json'];watch=values['remaining.watch.final.json']
    need(final['status']=='HOLD' and final['reason']=='Expanded disjoint-union free-space reserve does not fit'
         and len(final['chunks'])==13 and final['partial_costs']['requests']==175
         and final['partial_costs']['settled']==175
         and final['partial_costs']['uncertain_body_bytes']==final['partial_costs']['uncertain_header_bytes']
         ==final['partial_costs']['unsettled_requests']==0,'Exact preserved finite-reserve HOLD required')
    need(watch['status']=='HOLD' and watch['process_closed'] is True and watch['signals']==[],
         'Original recovery predecessor has not closed without signals')
    for value in(final,watch):
        need(value['source_adopted'] is False and value['input_release_promoted'] is False
             and value['fitting_authorized'] is False and value['model_fits_started']==0
             and value['old_allowances_reset'] is False,'Old HOLD flags changed')
    processes=[values['remaining.launch.json']['worker'],values['remaining.watch.launch.json']['watcher'],
        *oldprofile['closed_native']['processes'],
        *oldprofile['closed_native']['native_profile']['old_closed_packet']['processes']]
    need(all(old._native()._closed_process(row) for row in processes),'An old weather writer remains live')
    return dict(source=OLD_SOURCE,profile=OLD_PROFILE,refs=refs,processes=processes,
        original_HOLD_preserved=True,physically_closed=True),oldprofile


def _context(profile):
    old=_old();p=read(checked(profile['predecessor']['profile']))
    _,context=old._native()._context(p['closed_native']['native_profile']['old_authority'])
    return old,p,context


def _inherited(profile,index,old,p,context):
    result=old._old_logical(p['closed_native']['native_profile'],index,context)
    try:
        assessment=old._assess(p,index,current_chunk='2022-02',incoming=0)
        verdict=assessment['status']
    except ValueError as exc:
        need(str(exc)=='Expanded disjoint-union free-space reserve does not fit',str(exc))
        verdict='HOLD_FREE_RESERVE_ONLY'
    result.update(predecessor_resource_verdict=verdict,old_free_predicate_used_for_successor=False)
    return result


def _profile(p):
    need(type(p) is dict and p['kind']=='gefs_expanded_recovery_resource_profile_v1'
         and p['new_root']==str(NEW_ROOT) and p['resource_source']==identity(Path(__file__).resolve()))
    need(p['caps']==dict(logical_bytes=LOGICAL_CAP,allocated_bytes=PHYSICAL_CAP,metadata_bytes=METADATA_CAP,
        control_bytes=CONTROL_CAP,files=FILE_CAP,directories=DIRECTORY_CAP,pending_bytes=PENDING_CAP,
        maximum_chunks=MAX_CHUNKS),'Finite successor caps changed')
    need(all(type(p.get(k)) is type(v) and p.get(k)==v for k,v in FLAGS.items()))
    need(type(p['closed_chunks']) is dict and len(p['closed_chunks'])<=MAX_CHUNKS)
    need(p['predecessor']['source']==OLD_SOURCE and p['predecessor']['profile']==OLD_PROFILE
         and p['predecessor']['original_HOLD_preserved'] is True
         and p['predecessor']['physically_closed'] is True,'Exact closed predecessor scope required')
    return p


def _chunk_inventory(engine,helper,root,name):
    return engine.Inventory(helper,{'chunk':[str(root/'metadata'/('chunk='+chunk_name(name)))]},maximum_entries=600)


def _chunk_usage(index,root,name):
    result=index.full('chunk')
    if(root/'metadata'/('chunk='+name)).exists():result['entries']+=1
    return result


def _assess(p,index,context,current_chunk,incoming):
    _,engine,helper,*_=context;root=Path(p['new_root']);names=set(p['closed_chunks']);closed=dict.fromkeys(FIELDS,0)
    if current_chunk is not None:
        chunk_name(current_chunk);need(current_chunk not in names,'Closed recovery chunk cannot reopen');names.add(current_chunk)
    need(len(names)<=MAX_CHUNKS)
    directory=root/'metadata';need(not directory.is_symlink() and(not directory.exists() or directory.is_dir()))
    if directory.exists():need({path.name for path in directory.iterdir()}<={'chunk='+name for name in names},
                               'Undeclared recovery metadata chunk')
    for name,witness in p['closed_chunks'].items():
        checked(witness['acceptance'],2*MIB);observed=_chunk_inventory(engine,helper,root,name)
        need(observed.fingerprint==witness['fingerprint'] and _chunk_usage(observed,root,name)==witness['usage'],
             'Immutable successor chunk changed');closed=add(closed,witness['usage'])
    active=None if current_chunk is None else _chunk_usage(_chunk_inventory(engine,helper,root,current_chunk),root,current_chunk)
    recovery=index.full('recovery');metadata=index.full('recovery_metadata')
    if directory.exists():metadata['allocated_bytes']-=directory.lstat().st_blocks*512
    controls=add(recovery,metadata,-1);candidate=add(p['closed_candidate'],recovery)
    return decision(free_bytes=shutil.disk_usage(root.parent).free,candidate=candidate,recovery=recovery,
        metadata=metadata,controls=controls,closed_metadata=closed,current_chunk=current_chunk,
        chunk_usage=active,incoming=incoming)


def prepare_profile(newroot,scopeplanref):
    started=time.monotonic();newroot=Path(newroot)
    need(newroot==NEW_ROOT and newroot==newroot.resolve() and not newroot.is_symlink())
    checked(scopeplanref);closure,p=_closure();old=_old()
    _,context=old._native()._context(p['closed_native']['native_profile']['old_authority'])
    _,engine,helper,*_=context
    groups=deepcopy(p['groups']);groups['aggregate_candidate'].append(str(newroot))
    groups.update(recovery=[str(newroot)],recovery_metadata=[str(newroot/'metadata')])
    index=engine.Inventory(helper,groups,[str(newroot)])
    result=dict(kind='gefs_expanded_recovery_resource_profile_v1',created_utc=datetime.now(timezone.utc).isoformat(),
        new_root=str(newroot),scope_plan=scopeplanref,predecessor=closure,groups=groups,
        old_closed_fingerprint=index.fingerprint,closed_candidate=add(index.full('aggregate_candidate'),index.full('recovery'),-1),
        closed_chunks={},lock_paths=list(p['lock_paths']),resource_source=identity(Path(__file__).resolve()),
        caps=dict(logical_bytes=LOGICAL_CAP,allocated_bytes=PHYSICAL_CAP,metadata_bytes=METADATA_CAP,
            control_bytes=CONTROL_CAP,files=FILE_CAP,directories=DIRECTORY_CAP,pending_bytes=PENDING_CAP,
            maximum_chunks=MAX_CHUNKS),**FLAGS)
    need(result['closed_candidate']['logical_bytes']+LOGICAL_CAP<=4*GIB,
         'Whole successor logical allowance does not fit preserved 4 GiB ceiling')
    oldchecks=_inherited(result,index,old,p,context)
    result['initial_assessment']=_assess(result,index,context,None,0);result['initial_assessment'].update(oldchecks)
    result['elapsed_seconds']=time.monotonic()-started;return result


def guard(p,incoming=0,*,full=False,current_chunk=None):
    started=time.monotonic();_profile(p);integer(incoming);old,previous,context=_context(p)
    _,engine,helper,*_=context
    expected_groups=deepcopy(previous['groups']);expected_groups['aggregate_candidate'].append(p['new_root'])
    expected_groups.update(recovery=[p['new_root']],recovery_metadata=[str(Path(p['new_root'])/'metadata')])
    need(p['groups']==expected_groups and p['lock_paths']==previous['lock_paths'],
         'Original resource membership or owner locks changed')
    if full:
        checked(p['scope_plan'])
        for ref in p['predecessor']['refs'].values():checked(ref,2*MIB)
        need(all(old._native()._closed_process(row) for row in p['predecessor']['processes']),
             'An inherited writer remains live')
        index=engine.Inventory(helper,p['groups'],[p['new_root']])
        need(index.fingerprint==p['old_closed_fingerprint'],'Closed predecessor or original tree changed')
        need(add(index.full('aggregate_candidate'),index.full('recovery'),-1)==p['closed_candidate'],
             'Closed candidate usage changed')
        oldchecks=_inherited(p,index,old,previous,context)
    else:
        old._native()._hot_locks(p['lock_paths'])
        index=engine.Inventory(helper,{'recovery':[p['new_root']],
            'recovery_metadata':[str(Path(p['new_root'])/'metadata')]},[p['new_root']],
            maximum_entries=FILE_CAP+DIRECTORY_CAP+2)
        oldchecks=dict(all_old_logical_and_ancestral_checks_reexecuted=False,closed_old_tree_bound_to_full_guard=True)
    result=_assess(p,index,context,current_chunk,incoming)
    result.update(oldchecks,full_closed_tree_revalidated=full,fresh_recovery_inventory=True,
        fresh_free_space_observed=True,actual_three_original_FLOCKs_required_for_hot_check=not full,
        entries=index.entries,elapsed_seconds=time.monotonic()-started);return result


def close_chunk(p,name,acceptance_ref,expected_parent_count):
    _profile(p);chunk_name(name);integer(expected_parent_count)
    need(1<=expected_parent_count<=248 and name not in p['closed_chunks'])
    value=read(checked(acceptance_ref,2*MIB),2*MIB);root=Path(p['new_root'])
    need(value['kind']=='gefs_expanded_recovery_chunk_acceptance_v1' and value['status']=='PASS'
         and value['chunk']==name and type(value['parents']) is int and value['parents']==expected_parent_count
         and value['scope_plan']==p['scope_plan'],'Exact independent successor acceptance required')
    need(value['source_adopted'] is False and value['input_release_promoted'] is False
         and value['fitting_authorized'] is False and type(value['model_fits_started']) is int
         and value['model_fits_started']==0 and value['old_allowances_reset'] is False)
    need(Path(acceptance_ref['path']).parent==root/'metadata'/('chunk='+name))
    for key in('handoff','receipt','source'):checked(value[key])
    guard(p,full=True,current_chunk=name);_,_,context=_context(p);_,engine,helper,*_=context
    observed=_chunk_inventory(engine,helper,root,name);result=deepcopy(p)
    result['closed_chunks'][name]=dict(acceptance=acceptance_ref,handoff=value['handoff'],parents=expected_parent_count,
        fingerprint=observed.fingerprint,usage=_chunk_usage(observed,root,name))
    guard(result,full=True);return result


def lock_paths(p):
    _profile(p);need(type(p['lock_paths']) is list and len(p['lock_paths'])==len(set(p['lock_paths']))==3)
    return list(p['lock_paths'])
