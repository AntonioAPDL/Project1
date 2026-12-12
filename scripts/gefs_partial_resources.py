#!/usr/bin/env python3
"""Prospective, finite resource admission for the 755-request GEFS remainder.

The unchanged inventory measures every old byte. Original closure and free-owner
proof are obtained once before new output names exist, then pinned by its exact
references and a fresh immutable-tree digest. Every child boundary repeats the
full inventory and verifies its actual retained kernel locks. The new physical
policy counts nested candidate/ancillary future growth once; every old logical
cap, the 30 GiB floor, full 40 GiB campaign and 320 MiB scratch remain binding.
No transport, credentials, process launch or source-adoption interface exists.
"""
from __future__ import annotations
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

MIB=1024**2
GIB=1024**3
FIELDS=('logical_bytes','allocated_bytes','file_allocated_bytes','files','entries')
BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
NEW_ROOT=BASE/'gefs_partial_continuation_20261212_r02'
SUPERSEDED_ROOT=BASE/'gefs_partial_continuation_20261212_r01'
SUPERSEDED_AUTHORITY_REF=dict(path=str(SUPERSEDED_ROOT/'resource.authority.json'),bytes=80790,sha256='59f163ae3aeb3a0f6602779f3f7f0092f4b6324685ee87094437c6a96f9572b9')
SUPERSEDED_LAUNCH_REF=dict(path=str(SUPERSEDED_ROOT/'qualification.launch.json'),bytes=16384,sha256='4938e80c6c0e47f51df988439c83c1b5fdd752f908f44e5b86c975c488df1cb8')
SUPERSEDED_EXIT_REF=dict(path=str(SUPERSEDED_ROOT/'qualification.exit.json'),bytes=32768,sha256='ac4973549217de89f8c9b9999162c6012f73cbbbb7ff8ac1ae0692e62f1907c8')
SUPERSEDED_SPEC_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/parallel_evidence_acquisition_20261211/docs/model_audit/gefs_partial_launch_spec_20261212.json',bytes=11621,sha256='370aeb181179b91fc41efb12927464f8e67f6c9e4176c9256dc297935bb85dca')
META=BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
OUTPUT_ROOTS=tuple(str(META/('run=metadata_partial_20261212_batch%02d'%i)) for i in (1,2,3))
REVIEW='2026-12-12T20:00:00+00:00'
EXPIRY='2026-12-12T21:00:00+00:00'
RESOURCE_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_metadata_capacity_resources_20261211/scripts/gefs_successor_resources.py',bytes=42970,sha256='5218b183696304c565cbdc5449a0bea51ba77dbc651bfec0164006393c4ac9ce')
INVENTORY_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_metadata_capacity_resources_20261211/scripts/gefs_successor_inventory.py',bytes=47014,sha256='c1c222df97651050edfb080f5110b29cd953624fd72efa5b0fcd29a1b74b3a67')
BASELINE_REF=dict(path=str(BASE/'gefs_service_retry_20261211_r01/monitor/bounded_metadata_r02/closed_inventory_benchmark.json'),bytes=71652,sha256='db8cc2b0d8b99797393e0bfa506d70553fe0064291ceaf1cf4a58f48b78dd51d')
OLD_PLAN_REF=dict(path=str(BASE/'gefs_service_retry_20261211_r01/monitor/metadata_capacity_r01/plan.json'),bytes=27767,sha256='c4c4fee58d01a4dba9a103bb0ea16f6ee638bc44e16dc6780fa334090a244e19')
FLAGS=dict(source_adopted=False,input_release_promoted=False,fitting_authorized=False,
    native_GRIB_GETs=0,model_fits_started=0,old_allowances_reset=False,
    old_authorities_mutated=False,metadata_HTTP_authorized_by_resource_authority=False)
_MODULES={}


def need(ok,message='PARTIAL_RESOURCE_REFUSED'):
    if not ok:raise ValueError(message)


def integer(value):
    need(type(value) is int and value>=0,'Exact nonnegative integer required')
    return value


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def _stamp(row):
    return (row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,row.st_mtime_ns,row.st_ctime_ns)


def identity(path,maximum=8*MIB):
    path=Path(path)
    need(path.is_absolute() and path==path.resolve() and not path.is_symlink(),'Canonical resource evidence required')
    before=path.lstat();need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=maximum,
        'Bounded unaliased resource evidence required')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW);digest=hashlib.sha256();count=0
    with os.fdopen(fd,'rb') as stream:
        need(_stamp(os.fstat(stream.fileno()))==_stamp(before))
        while True:
            raw=stream.read(min(MIB,maximum-count+1))
            if not raw:break
            count+=len(raw);need(count<=maximum);digest.update(raw)
        after=os.fstat(stream.fileno())
    need(_stamp(before)==_stamp(after)==_stamp(path.lstat()) and count==before.st_size,'Resource evidence changed')
    return dict(path=str(path),bytes=count,sha256=digest.hexdigest())


def checked(ref,maximum=8*MIB):
    need(type(ref) is dict and set(ref)=={'path','bytes','sha256'} and type(ref['bytes']) is int
         and 0<=ref['bytes']<=maximum and type(ref['sha256']) is str,'Exact resource reference required')
    need(identity(ref['path'],maximum)==ref,'Bound resource evidence changed')
    return Path(ref['path'])


def read(path,maximum=8*MIB):
    ref=identity(path,maximum)
    with Path(path).open('rb') as stream:raw=stream.read(maximum+1)
    need(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'])
    def pairs(rows):
        result={}
        for key,value in rows:
            need(key not in result,'Duplicate resource JSON key');result[key]=value
        return result
    result=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:need(False))
    canonical(result)
    need(identity(path,maximum)==ref)
    return result


def bound(ref,maximum=8*MIB):
    return read(checked(ref,maximum),maximum)


def _module(ref,name):
    checked(ref);key=(ref['path'],ref['sha256'])
    if key not in _MODULES:
        specification=importlib.util.spec_from_file_location(name,ref['path'])
        result=importlib.util.module_from_spec(specification);specification.loader.exec_module(result);_MODULES[key]=result
    checked(ref);return _MODULES[key]


def usage(value):
    need(type(value) is dict and all(field in value for field in FIELDS),'Complete measured usage required')
    for field in FIELDS:integer(value[field])
    need(value['entries']>=value['files'] and value['allocated_bytes']>=value['file_allocated_bytes'])
    return value


def union_decision(*,free_bytes,candidate,baseline_metadata,metadata,new_control,
        metadata_file_growth_cap=800,metadata_directory_growth_cap=12,control_cap_bytes=4*MIB,
        incoming=0,packet_incoming=0,pending_write_cap_bytes=MIB):
    """Pure prospective union reserve, with every separate hard cap intact."""
    for value in (free_bytes,metadata_file_growth_cap,metadata_directory_growth_cap,control_cap_bytes,
            incoming,packet_incoming,pending_write_cap_bytes):integer(value)
    need(metadata_file_growth_cap==800 and metadata_directory_growth_cap==12
         and control_cap_bytes==4*MIB and pending_write_cap_bytes==MIB,'Exact finite supplementary allocation required')
    for value in (candidate,baseline_metadata,metadata,new_control):usage(value)
    need(candidate['logical_bytes']+incoming+packet_incoming<=4*GIB,'Candidate4GiB cap exceeded')
    need(metadata['logical_bytes']+incoming<=24*MIB,'Cumulative metadata24MiB cap exceeded')
    need(max(new_control['logical_bytes'],new_control['allocated_bytes'])+packet_incoming<=control_cap_bytes,
         'New control4MiB cap exceeded')
    files=metadata['files']-baseline_metadata['files']
    directories=(metadata['entries']-metadata['files'])-(baseline_metadata['entries']-baseline_metadata['files'])
    need(0<=files<=metadata_file_growth_cap and 0<=directories<=metadata_directory_growth_cap,
         'Finite metadata file or directory growth exceeded')
    padding=metadata_file_growth_cap*4096+metadata_directory_growth_cap*65536
    excess=max(0,(metadata['allocated_bytes']-baseline_metadata['allocated_bytes'])
        -(metadata['logical_bytes']-baseline_metadata['logical_bytes']))
    need(excess<=padding,'Finite metadata allocation overhead exceeded')
    need(incoming+packet_incoming<=pending_write_cap_bytes,'Pending publication exposure exceeded')
    exposure=0 if incoming+packet_incoming==0 else ((incoming+packet_incoming+4095)//4096)*4096+65536
    components=dict(untouched_free_reserve_bytes=30*GIB,full_uncredited_campaign_reservation_bytes=40*GIB,
        unused_candidate_union_bytes=4*GIB-min(candidate['logical_bytes'],candidate['allocated_bytes']),
        scratch_reservation_bytes=320*MIB,metadata_allocation_padding_bytes=padding,
        new_control_full_physical_allocation_bytes=control_cap_bytes,incoming_physical_exposure_bytes=exposure)
    required=sum(components.values())
    need(free_bytes>=required,'Prospective disjoint-union free-space reserve does not fit')
    return dict(status='ALLOW',policy_kind='gefs_partial_disjoint_union_resource_policy_v1',
        free_bytes=free_bytes,free_required=required,headroom_bytes=free_bytes-required,
        components=components,metadata_growth_files=files,metadata_growth_directories=directories,
        measured_metadata_extra_allocation_bytes=excess,campaign_occupancy_measured=False,campaign_credit_bytes=0,
        nested_future_ancillary_growth_charged_once=True,all_old_logical_caps_preserved=True,**FLAGS)


def _context():
    resources=_module(RESOURCE_REF,'_partial_frozen_resources')
    inventory=_module(INVENTORY_REF,'_partial_frozen_inventory')
    helper=resources.Helper();baseline=bound(BASELINE_REF,128*1024);plan=bound(OLD_PLAN_REF,128*1024)
    manifest=bound(plan['resource_manifest']);consumer=bound(plan['consumer_authorization'],128*1024)
    physical=helper._FROZEN
    for level in ('recovery','source','qualified','shared'):
        physical=helper._FROZEN.load(physical.FROZEN,'_partial_resource_'+level)
    _,_,_,measured,_,_=inventory.adapter_modules(helper,physical)
    terminal,_=measured.read_json_status(measured.AUTH)
    need(measured.verified_json(terminal['manifest'])==manifest and measured.verified_json(terminal['consumer_authorization'])==consumer)
    legacy_profile=measured.resource_profile(terminal,physical.OLD)
    return resources,inventory,helper,baseline,manifest,consumer,legacy_profile


def _time(spec):
    need(spec['review_utc']==REVIEW and spec['expires_utc']==EXPIRY,'Exact finite resource clocks required')
    moment=datetime.now(timezone.utc)
    need(moment<datetime.fromisoformat(REVIEW)<datetime.fromisoformat(EXPIRY),'Prospective resource review reached')


def _padded_bound(ref):
    path=checked(ref,256*1024)
    with path.open('rb') as stream:raw=stream.read(ref['bytes']+1)
    need(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'])
    result=json.loads(raw.rstrip(b'\0'));canonical(result);checked(ref,256*1024)
    return result


def validate_superseded_setup(authority,launch,exit_value,*,process_closed,blank_slot_names):
    """Pure closure of the failed setup, never a production retry permission."""
    need(authority['kind']=='gefs_partial_joint_resource_authority_v1'
         and authority['spec']==SUPERSEDED_SPEC_REF
         and all(type(authority.get(key)) is type(value) and authority.get(key)==value for key,value in FLAGS.items()))
    need(launch['kind']=='gefs_partial_qualification_launch_v1' and launch['network_prohibited'] is True
         and launch['authority']==SUPERSEDED_AUTHORITY_REF
         and launch['process']['source']==authority['child_source']
         and launch['process']['pid']==2396594 and type(launch['process']['pid']) is int
         and launch['process']['start_ticks']==1940421488 and type(launch['process']['start_ticks']) is int)
    need(exit_value['kind']=='gefs_partial_qualification_observed_exit_v1' and exit_value['launch']==launch
         and type(exit_value['exit_code']) is int and exit_value['exit_code']==1
         and exit_value['process_closed'] is True and process_closed is True,
         'Failed setup child must have an observed closed nonzero exit')
    need(set(blank_slot_names)==set(authority['slots'])-{'qualification.launch.json','qualification.exit.json'},
         'Failed setup must have no qualification, production, parent or batch publication')


def superseded_setup():
    """Read the exact closed r01 packet; preserve every object without renewal."""
    authority=bound(SUPERSEDED_AUTHORITY_REF,256*1024)
    launch=_padded_bound(SUPERSEDED_LAUNCH_REF);exit_value=_padded_bound(SUPERSEDED_EXIT_REF)
    old_spec=bound(SUPERSEDED_SPEC_REF,128*1024)
    need(old_spec['new_root']==str(SUPERSEDED_ROOT) and tuple(old_spec['output_roots'])==OUTPUT_ROOTS
         and old_spec['review_utc']==REVIEW and old_spec['expires_utc']==EXPIRY)
    allowed={Path(ref['path']).name for ref in authority['source_copies']}|set(authority['slots'])|{'resource.authority.json'}
    need(SUPERSEDED_ROOT==SUPERSEDED_ROOT.resolve() and not SUPERSEDED_ROOT.is_symlink()
         and {path.name for path in SUPERSEDED_ROOT.iterdir()}==allowed,
         'Failed setup namespace changed or gained an output')
    refs=[SUPERSEDED_AUTHORITY_REF,SUPERSEDED_LAUNCH_REF,SUPERSEDED_EXIT_REF,SUPERSEDED_SPEC_REF]
    for ref in authority['source_copies']:
        need(Path(ref['path']).parent==SUPERSEDED_ROOT);checked(ref);refs.append(ref)
    blank=[]
    for name,slot in authority['slots'].items():
        path=SUPERSEDED_ROOT/name;row=path.lstat()
        need(stat.S_ISREG(row.st_mode) and row.st_nlink==1
             and (row.st_dev,row.st_ino,row.st_size)==(slot['device'],slot['inode'],slot['bytes']))
        ref=identity(path,128*1024);refs.append(ref)
        if name not in ('qualification.launch.json','qualification.exit.json'):
            with path.open('rb') as stream:raw=stream.read(slot['bytes']+1)
            need(raw==bytes(slot['bytes']),'Failed setup reserved permission/output slot is nonzero');blank.append(name)
    pid=launch['process']['pid'];ticks=launch['process']['start_ticks']
    try:
        fields=(Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()
        closed=int(fields[19])!=ticks or fields[0] in ('Z','X')
    except FileNotFoundError:closed=True
    validate_superseded_setup(authority,launch,exit_value,process_closed=closed,blank_slot_names=blank)
    unique={ref['path']:ref for ref in refs}
    for ref in unique.values():checked(ref)
    return dict(root=str(SUPERSEDED_ROOT),authority=SUPERSEDED_AUTHORITY_REF,exit=SUPERSEDED_EXIT_REF,
        old_spec=SUPERSEDED_SPEC_REF,process=launch['process'],closed=True,production_started=False,
        permission_slots_blank=True,immutable_references=list(unique.values()),old_allowance_renewed=False)


def _spec(spec):
    need(spec['kind']=='gefs_partial_joint_resource_spec_v1' and spec['root_review_approved'] is True
         and spec['new_root']==str(NEW_ROOT) and tuple(spec['output_roots'])==OUTPUT_ROOTS
         and spec['control_cap_bytes']==4*MIB and type(spec['control_cap_bytes']) is int
         and spec['metadata_file_growth_cap']==800 and type(spec['metadata_file_growth_cap']) is int
         and spec['metadata_directory_growth_cap']==12 and type(spec['metadata_directory_growth_cap']) is int
         and spec['pending_write_cap_bytes']==MIB and type(spec['pending_write_cap_bytes']) is int,
         'Exact proposed resource namespace and finite bounds required')
    _time(spec)
    need(spec['superseded_setup_root']==str(SUPERSEDED_ROOT)
         and spec['superseded_setup_authority_ref']==SUPERSEDED_AUTHORITY_REF
         and spec['superseded_setup_exit_ref']==SUPERSEDED_EXIT_REF
         and spec['superseded_setup_spec_ref']==SUPERSEDED_SPEC_REF,'Exact preserved setup revision required')
    superseded_setup()
    need(spec.get('qualification_root') in (None,'offline_capture'),'Only exact declared offline fixture directory permitted')
    need(type(spec['slots']) is dict and 1<=len(spec['slots'])<=32 and type(spec['source_copies']) is dict
         and 1<=len(spec['source_copies'])<=64)
    names=list(spec['slots'])+list(spec['source_copies'])+['resource.authority.json']
    need(len(set(names))==len(names) and all(type(name) is str and Path(name).name==name and name not in ('.','..') for name in names))
    need(all(type(size) is int and 1024<=size<=128*1024 for size in spec['slots'].values()))
    need(spec['child_source_copy'] in spec['source_copies'] and spec['resource_source_copy'] in spec['source_copies'])
    interpreter=spec.get('interpreter_ref')
    checked(interpreter,32*MIB)
    need(interpreter in spec['source_bindings'],'Interpreter must be an explicit source binding')
    for ref in [*spec['source_copies'].values(),*spec['source_bindings'],spec['handoff_ref'],spec['partial_closeout_ref']]:
        checked(ref,32*MIB if ref==interpreter else 8*MIB)
    need(all(ref['bytes']<=MIB for ref in spec['source_copies'].values()),'Each source publication must fit finite pending cap')
    prospective=sum(((size+4095)//4096)*4096 for size in spec['slots'].values())
    prospective+=sum(((ref['bytes']+4095)//4096)*4096 for ref in spec['source_copies'].values())
    prospective+=256*1024+65536
    need(prospective<=4*MIB,'Entire padded control allocation must fit before creation')
    return spec


def _groups(baseline,spec,witnesses,prior):
    groups={name:list(roots) for name,roots in baseline['comparison']['inventory']['roots'].items()}
    groups['aggregate_candidate'] += [spec['new_root'],spec['superseded_setup_root']]
    groups['superseded_setup']=[spec['superseded_setup_root']]
    groups['new_control']=[spec['new_root']]
    groups['new_outputs']=list(spec['output_roots'])
    groups['output']=[spec['output_roots'][0]]
    for index,ancestor in enumerate(prior['ancestral_packets']):
        groups['ancestor_'+str(index)]=[ancestor['root']]
    # The external interpreter is separately hash-bound on every check; its
    # filesystem is not charged to the scientific candidate allocation.
    witnesses=[path for path in witnesses if path!=spec['interpreter_ref']['path']]
    groups['proof_witnesses']=sorted(set(groups['proof_witnesses']+list(witnesses)))
    # Every ancillary future write is nested in the candidate union; the old
    # campaign is disjoint and remains reserved in full, without measurement.
    union=tuple(Path(path) for path in groups['aggregate_candidate'])
    for name in ('legacy_ancillary','outer_ancillary','packet_total','metadata','new_control','new_outputs','superseded_setup'):
        need(all(any(Path(path)==root or root in Path(path).parents for root in union) for path in groups[name]),
             'Future ancillary root outside candidate union')
    return groups


def _fresh_prior(helper,engine,prior,index,legacy_profile,manifest,consumer):
    current=json.loads(json.dumps(prior));legacy=index.legacy_resources(legacy_profile,manifest,consumer)
    engine.nonmetadata_usage(helper,index.full('legacy_ancillary'),index.full('metadata'))
    for key,cap in (('candidate',4*GIB),('ancillary',88*MIB),('summaries',16*MIB)):
        need(legacy[key]['logical_bytes']<=cap,'Original candidate/ancillary/summary cap exceeded')
    remaining=88*MIB-min(legacy['ancillary']['logical_bytes'],legacy['ancillary']['allocated_bytes'])
    for ancestor in current['ancestral_packets']:
        measured=index.full_for([ancestor['root']]);need(max(measured['logical_bytes'],measured['allocated_bytes'])<=ancestor['total'],
            'Historical ancillary packet cap exceeded')
        ancestor['usage']=measured;remaining+=ancestor['total']-helper.credit(measured)
    current.update(candidate=index.full('aggregate_candidate'),remaining_ancillary_bytes=remaining,
        projected_candidate_upper_bound=legacy['candidate']['logical_bytes']+(88*MIB-legacy['ancillary']['logical_bytes'])+136*MIB,
        free_bytes=shutil.disk_usage(BASE).free)
    return current


def _logical_and_union(context,spec,prior,index,baseline_metadata,incoming,packet_incoming):
    resources,engine,helper,baseline,manifest,consumer,legacy=context
    prior=_fresh_prior(helper,engine,prior,index,legacy,manifest,consumer)
    # All original checks precede the final physical test. Only that exact
    # additive physical predicate is superseded by this new explicit policy.
    old_physical='ALLOW'
    try:resources.capacity_decide(helper,prior,index.packet_usage(),0,'monitor')
    except ValueError as error:
        need(str(error)=='Dynamic unused-capacity free-space reserve does not fit',str(error));old_physical='HOLD_ADDITIVE_RESERVE'
    profile=dict(baseline['producer_profile'],output_root=spec['output_roots'][0])
    # Outer logical checks are unchanged. Their former additive free_required
    # is replaced only here; it is not represented as a new old-policy verdict.
    engine._outer_decide(helper,profile,manifest,consumer,dict(free_required=0),incoming,index)
    need(prior['projected_candidate_upper_bound']+sum(helper.ALLOCATIONS.values())+spec['control_cap_bytes']
         +index.full('superseded_setup')['logical_bytes']<=4*GIB,
         'Combined original and new control projection exceeds candidate cap')
    report=union_decision(free_bytes=shutil.disk_usage(BASE).free,candidate=index.full('aggregate_candidate'),
        baseline_metadata=baseline_metadata,metadata=index.full('metadata'),new_control=index.full('new_control'),
        metadata_file_growth_cap=spec['metadata_file_growth_cap'],metadata_directory_growth_cap=spec['metadata_directory_growth_cap'],
        control_cap_bytes=spec['control_cap_bytes'],pending_write_cap_bytes=spec['pending_write_cap_bytes'],
        incoming=incoming,packet_incoming=packet_incoming)
    report['old_additive_physical_verdict']=old_physical
    report['all_old_logical_and_ancestral_packet_checks_reexecuted']=True
    return report


def diagnose(spec_path):
    """Read-only fresh closure/inventory/admission; creates no grants or files."""
    spec=_spec(read(spec_path,128*1024));context=_context();resources,engine,helper,baseline,*_=context
    need(not NEW_ROOT.exists() and not NEW_ROOT.is_symlink() and all(not Path(path).exists() and not Path(path).is_symlink() for path in OUTPUT_ROOTS),
         'Entire new namespace and output names must be absent before cold closure')
    started=time.monotonic();prior=engine.unowned_evidence(helper)
    witnesses=[ref['path'] for ref in [*prior['immutable_bindings'],*spec['source_bindings'],
        *spec['source_copies'].values(),spec['handoff_ref'],spec['partial_closeout_ref']]]
    witnesses += [str(Path(__file__).resolve()),str(Path(spec_path).resolve())]
    groups=_groups(baseline,spec,witnesses,prior)
    dynamic=[spec['new_root'],*spec['output_roots']]
    index=engine.Inventory(helper,groups,dynamic)
    report=_logical_and_union(context,spec,prior,index,index.full('metadata'),0,0)
    for ref in prior['immutable_bindings']:helper.identity(ref['path'])==ref or need(False,'Cold immutable reference changed')
    _spec(spec)
    return dict(kind='gefs_partial_resource_cold_diagnosis_v1',observed_utc=datetime.now(timezone.utc).isoformat(),
        status='FRESH_RESOURCE_DIAGNOSIS_PASS_NOT_AUTHORITY',spec=identity(spec_path,128*1024),source=identity(Path(__file__).resolve()),
        frozen_resources=RESOURCE_REF,frozen_inventory=INVENTORY_REF,closed_baseline=BASELINE_REF,old_plan=OLD_PLAN_REF,
        cold_prior=prior,groups=groups,dynamic_roots=dynamic,immutable_fingerprint=index.fingerprint,
        entries=index.entries,values=index.values,assessment=report,elapsed_seconds=time.monotonic()-started,
        original_free_owner_observed=True,original_closure_reexecuted=True,resource_admission_performed=False,**FLAGS)


def _before_control_write(spec,required):
    _time(spec)
    need(shutil.disk_usage(BASE).free>=required,'Fresh free space no longer covers admitted creation reserve')


def _write_new(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        offset=0
        while offset<len(raw):
            size=os.write(fd,raw[offset:]);need(size>0);offset+=size
        os.fsync(fd)
    finally:os.close(fd)


def admit(spec_path):
    """Create one explicitly approved finite control grant after cold proof."""
    diagnosis=diagnose(spec_path);spec=_spec(bound(diagnosis['spec'],128*1024))
    values=diagnosis['values']
    union_decision(free_bytes=shutil.disk_usage(BASE).free,candidate=values['aggregate_candidate'],
        baseline_metadata=values['metadata'],metadata=values['metadata'],new_control=values['new_control'])
    _before_control_write(spec,diagnosis['assessment']['free_required'])
    NEW_ROOT.mkdir(mode=0o700,parents=False,exist_ok=False)
    for name,ref in spec['source_copies'].items():
        with checked(ref).open('rb') as stream:raw=stream.read(ref['bytes']+1)
        need(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256']);checked(ref)
        _before_control_write(spec,diagnosis['assessment']['free_required'])
        _write_new(NEW_ROOT/name,raw)
    slots={}
    for name,size in spec['slots'].items():
        _before_control_write(spec,diagnosis['assessment']['free_required'])
        path=NEW_ROOT/name;_write_new(path,b'\0'*size);row=path.lstat()
        slots[name]=dict(bytes=size,device=row.st_dev,inode=row.st_ino)
    refs=[identity(NEW_ROOT/name) for name in spec['source_copies']]
    authority=dict(kind='gefs_partial_joint_resource_authority_v1',created_utc=datetime.now(timezone.utc).isoformat(),
        spec=diagnosis['spec'],source=identity(NEW_ROOT/spec['resource_source_copy']),
        child_source=identity(NEW_ROOT/spec['child_source_copy']),source_copies=refs,slots=slots,
        cold_diagnosis=diagnosis,**FLAGS)
    path=NEW_ROOT/'resource.authority.json';raw=canonical(authority);need(len(raw)<=256*1024)
    _before_control_write(spec,diagnosis['assessment']['free_required']);_write_new(path,raw)
    directory=os.open(NEW_ROOT,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory)
    finally:os.close(directory)
    assessment=check_admission(path)
    return dict(authority=identity(path,256*1024),slots=slots,assessment=assessment)


def _authority(authority_path):
    need(Path(authority_path)==NEW_ROOT/'resource.authority.json','Exact new resource authority required')
    authority=read(authority_path,256*1024)
    need(authority['kind']=='gefs_partial_joint_resource_authority_v1'
         and all(type(authority.get(key)) is type(value) and authority.get(key)==value for key,value in FLAGS.items()))
    diagnosis=authority['cold_diagnosis'];spec=_spec(bound(authority['spec'],128*1024))
    need(diagnosis['spec']==authority['spec'] and diagnosis['resource_admission_performed'] is False
         and diagnosis['original_free_owner_observed'] is True and diagnosis['original_closure_reexecuted'] is True)
    checked(authority['source']);checked(authority['child_source'])
    for ref in authority['source_copies']:checked(ref)
    for ref in diagnosis['cold_prior']['immutable_bindings']:checked(ref,256*MIB)
    allowed=set(spec['source_copies'])|set(spec['slots'])|{'resource.authority.json'}
    if spec.get('qualification_root') is not None:allowed.add(spec['qualification_root'])
    need({path.name for path in NEW_ROOT.iterdir()}<=allowed,'Undeclared new control entry')
    if spec.get('qualification_root') is not None:
        fixture=NEW_ROOT/spec['qualification_root']
        need(not fixture.is_symlink() and (not fixture.exists() or fixture.is_dir()),'Exact offline fixture directory required')
    for name,slot in authority['slots'].items():
        row=(NEW_ROOT/name).lstat()
        need(stat.S_ISREG(row.st_mode) and row.st_nlink==1 and row.st_uid==os.geteuid()
             and (row.st_dev,row.st_ino,row.st_size)==(slot['device'],slot['inode'],slot['bytes']),
             'Reserved parent control extent changed')
    return authority,spec


def check_admission(authority_path,*,incoming=0,packet_incoming=0):
    """Fresh resource-only check for a parent with no live child. No owner claim."""
    authority,spec=_authority(authority_path);context=_context();_,engine,helper,*_=context
    diagnosis=authority['cold_diagnosis'];started=time.monotonic()
    index=engine.Inventory(helper,diagnosis['groups'],diagnosis['dynamic_roots'])
    need(index.fingerprint==diagnosis['immutable_fingerprint'],'Cold closed tree, source or evidence changed')
    report=_logical_and_union(context,spec,diagnosis['cold_prior'],index,diagnosis['values']['metadata'],incoming,packet_incoming)
    _authority(authority_path)
    report.update(entries=index.entries,elapsed_seconds=time.monotonic()-started,original_closure_reexecuted=False,
        cold_original_closure_bound=True,fresh_union_inventory=True,ownership_asserted=False)
    return report


def verify_owned(manifest,owned,expected_source):
    """Verify this new child's exact retained original kernel locks, no aliases."""
    need(type(owned) is dict and type(owned.get('pid')) is int and owned['pid']==os.getpid()
         and type(owned.get('start_ticks')) is int,'Exact current owned child required')
    fields=Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()
    need(fields[0] not in ('Z','X') and int(fields[19])==owned['start_ticks'])
    need(owned.get('source')==expected_source and identity(expected_source['path'])==expected_source,'Actual new child source changed')
    argv=Path('/proc/self/cmdline').read_bytes().split(b'\0')
    need(os.fsencode(expected_source['path']) in argv,'Actual child source is absent from process arguments')
    engine=_module(INVENTORY_REF,'_partial_frozen_inventory');fds=owned.get('fds')
    need(type(fds) is dict and set(fds)==engine.expected_locks(manifest)
         and all(type(fd) is int and fd>=0 for fd in fds.values()) and len(set(fds.values()))==3)
    rows=[]
    for text,fd in sorted(fds.items()):
        path=Path(text);need(path.is_absolute() and path==path.resolve() and not path.is_symlink())
        before=path.stat();current=os.fstat(fd)
        need(stat.S_ISREG(current.st_mode) and before.st_nlink==current.st_nlink==1
             and (before.st_dev,before.st_ino)==(current.st_dev,current.st_ino))
        with (Path('/proc/self/fdinfo')/str(fd)).open() as stream:raw=stream.read(65537)
        need(len(raw)<=65536)
        expression=r'^lock:\s+\d+:\s+FLOCK\s+ADVISORY\s+WRITE\s+'+str(os.getpid())+r'\s+([0-9a-fA-F]+):([0-9a-fA-F]+):(\d+)\s+0\s+EOF\s*$'
        matches=[re.fullmatch(expression,line) for line in raw.splitlines() if line.startswith('lock:')]
        matches=[match for match in matches if match]
        need(len(matches)==1,'Exact retained original FLOCK required');match=matches[0]
        need((int(match[1],16),int(match[2],16),int(match[3]))==(os.major(current.st_dev),os.minor(current.st_dev),current.st_ino))
        after=path.stat();need((after.st_dev,after.st_ino)==(current.st_dev,current.st_ino))
        rows.append(dict(path=text,fd=fd,device=current.st_dev,inode=current.st_ino))
    return dict(pid=owned['pid'],start_ticks=owned['start_ticks'],source=expected_source,locks=rows)


class Session:
    def __init__(self,authority_path,owned,output_root):
        self.path=Path(authority_path);self.authority,self.spec=_authority(self.path)
        need(str(output_root) in OUTPUT_ROOTS,'Registered exact new output required')
        self.output=str(output_root);self.owned=json.loads(json.dumps(owned));self.context=_context()
        self._check();diagnosis=self.authority['cold_diagnosis'];_,engine,helper,*_=self.context
        initial=engine.Inventory(helper,diagnosis['groups'],diagnosis['dynamic_roots'])
        need(initial.fingerprint==diagnosis['immutable_fingerprint'],'Cold closed tree changed before child')
        self.dynamic=(str(NEW_ROOT),self.output)
        baseline=engine.Inventory(helper,diagnosis['groups'],self.dynamic)
        self.fingerprint=baseline.fingerprint;self.guard_seconds=[]
        self.guard()

    def _check(self):
        authority,spec=_authority(self.path);need(authority==self.authority and spec==self.spec,'Immutable new grant changed')
        return verify_owned(self.context[4],self.owned,authority['child_source'])

    def guard(self,incoming=0,*,packet_incoming=0):
        integer(incoming);integer(packet_incoming);started=time.monotonic();owner=self._check()
        _,engine,helper,*_=self.context;diagnosis=self.authority['cold_diagnosis']
        index=engine.Inventory(helper,diagnosis['groups'],self.dynamic)
        need(index.fingerprint==self.fingerprint,'Noncurrent batch, source, closed evidence or resource tree changed')
        result=_logical_and_union(self.context,self.spec,diagnosis['cold_prior'],index,diagnosis['values']['metadata'],incoming,packet_incoming)
        need(self._check()==owner,'Owned source or original locks changed during admission')
        elapsed=time.monotonic()-started;self.guard_seconds.append(elapsed)
        result.update(entries=index.entries,elapsed_seconds=elapsed,fresh_union_inventory=True,
            original_closure_reexecuted=False,cold_original_closure_bound=True,actual_new_child_FLOCKs_verified=True,
            old_source_alias_used=False)
        return result

    def qualification_summary(self):
        return dict(kind='gefs_partial_resource_session_summary_v1',guard_seconds=list(self.guard_seconds),
            fresh_full_inventory_every_guard=True,original_closure_reexecuted_each_guard=False,
            cold_original_closure_bound=True,actual_new_source_and_original_FLOCKs_each_guard=True,**FLAGS)


def make_session(authority_path,owned,output_root):
    return Session(authority_path,owned,output_root)
