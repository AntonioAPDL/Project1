#!/usr/bin/env python3
"""Prospective unused-capacity policy; retain all logical caps and HTTP limits.

Earlier authorities remain evidence under their original terms.  This adapter
validates their non-free-space conditions explicitly; it never supplies invented
free-space observations to a frozen admission function.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
import fcntl
import shutil
import sys
from pathlib import Path
import tempfile
import time

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE / 'gefs_503_index_recovery_20261210_r01'
FROZEN = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/source_evidence_resolution_20261210/scripts/source_resolution_resources.py')
FROZEN_SHA = '2b66b5840a10ba0a7bb9136d67a6f96c9414d2d4d23c7c42d73498e3125b243d'
OLD_AUTH = BASE / 'source_evidence_resolution_20261210_r01/resource.authorization.json'
AUTHORITY = ROOT / 'resource.authorization.json'
MIB = 1024**2
ALLOCATIONS = dict(control=4*MIB, indices=24*MIB, monitor=4*MIB)
EXPIRES = '2026-12-11T20:00:00+00:00'
KIND = 'gefs_503_recovery_allocation_v2'
POLICY = 'gefs_503_dynamic_unused_capacity_v2'
GIB = 1024**3
CAMPAIGN = BASE / 'gefs_remaining_origins_20261208_r01'
CAMPAIGN_CONFIG = CAMPAIGN / 'sources/gefs_remaining_origins_20261208.json'
OLD_META = BASE / 'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
META_AUTH = OLD_META / 'deferred_authorization.r03.json'
RECONCILIATION = BASE / 'terminal_reconciliation_20261210_r01'
LOCK_PATH = RECONCILIATION / '.packet.owner.lock'
LOCK_TIMEOUT = 120
METADATA_EXECUTION_QUALIFIED = False
_TRANSACTION = None
MINIMUM_FREE = 30*GIB
CAMPAIGN_LIMIT = 40*GIB
CANDIDATE_LIMIT = 4*GIB
SCRATCH = 320*MIB
DIRECTORY_ALLOWANCE = 16*4096


def require(ok, message):
    if not ok:
        raise ValueError(message)


def integer(value):
    require(type(value) is int and value >= 0, 'Nonnegative integer required')
    return value


def identity(path):
    p = Path(path)
    require(p.is_absolute() and p == p.resolve() and p.is_file()
        and not p.is_symlink() and p.stat().st_size <= 2*MIB,
        'Canonical bounded regular evidence required')
    before = p.stat(); raw = p.read_bytes(); after = p.stat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns) ==
        (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns) and len(raw) <= 2*MIB,
        'Evidence changed during read')
    return dict(path=str(p),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def inherited_module():
    require(identity(FROZEN)['sha256'] == FROZEN_SHA, 'Frozen resource source changed')
    spec = importlib.util.spec_from_file_location('_gefs_503_parent_resources',FROZEN)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def measure(path, *, maximum_entries=1000000):
    root = Path(path)
    require(not root.is_symlink(), 'Symlinked allocation')
    if root.is_file():
        s=root.stat();require(s.st_nlink==1,'Aliased allocation file')
        return dict(logical_bytes=s.st_size,allocated_bytes=s.st_blocks*512,
            file_allocated_bytes=s.st_blocks*512,files=1,entries=1)
    require(not root.exists() or root.is_dir(),'Special allocation root')
    logical = files = entries = file_allocated = 0
    root_stat=root.stat() if root.exists() else None
    allocated = root_stat.st_blocks*512 if root_stat else 0
    for p in root.rglob('*') if root.exists() else []:
        entries += 1
        require(entries <= maximum_entries and not p.is_symlink(), 'Entry bound or symlink violation')
        if p.is_file():
            st = p.stat(); require(st.st_nlink == 1, 'Aliased allocation file')
            require(st.st_dev == root_stat.st_dev, 'Allocation crosses filesystem')
            logical += st.st_size; allocated += st.st_blocks*512
            file_allocated += st.st_blocks*512; files += 1
        else:
            require(p.is_dir(), 'Special allocation entry')
            directory_stat=p.stat()
            require(directory_stat.st_dev==root_stat.st_dev,'Allocation crosses filesystem')
            allocated += directory_stat.st_blocks*512
    return dict(logical_bytes=logical,allocated_bytes=allocated,file_allocated_bytes=file_allocated,
        files=files,entries=entries)


def usage():
    total = measure(ROOT,maximum_entries=4096)
    groups = {name:measure(ROOT/name,maximum_entries=4096) for name in ('indices','monitor')}
    groups['control'] = {k:total[k]-sum(group[k] for group in groups.values()) for k in total}
    require(all(n >= 0 for group in groups.values() for n in group.values()), 'Inconsistent usage')
    charged = {k:max(v['logical_bytes'],v['allocated_bytes']) for k,v in groups.items()}
    return dict(packets=charged,charged_bytes=sum(charged.values()),
        allocated_bytes=sum(v['allocated_bytes'] for v in groups.values()),details=groups)


def credit(value):
    """Credit only materialized regular-file bytes within a logical ceiling."""
    return min(integer(value['logical_bytes']),integer(value['file_allocated_bytes']))


def decide(prior, current, incoming=0, packet='control'):
    integer(incoming)
    require(packet in ALLOCATIONS and set(current['packets']) == set(ALLOCATIONS), 'Exact packet required')
    require(prior['status'] == 'NON_FREE_CONDITIONS_VERIFIED'
        and prior['aggregate_ancillary_limit'] == 168*MIB
        and prior['unchanged_candidate_limit'] == CANDIDATE_LIMIT, 'Exact inherited allocation required')
    require(all(integer(value) <= ALLOCATIONS[k] for k,value in current['packets'].items())
        and current['charged_bytes'] == sum(current['packets'].values()), 'Existing packet cap exceeded')
    # Reserve physical block rounding before a fresh/temporary file is opened.
    exposure = 0 if incoming == 0 else ((incoming+4095)//4096)*4096+DIRECTORY_ALLOWANCE
    require(current['packets'][packet]+exposure <= ALLOCATIONS[packet], 'Incoming packet cap exceeded')
    extra = sum(ALLOCATIONS.values())
    projected = prior['projected_candidate_upper_bound']+extra
    physical = integer(current['allocated_bytes'])
    require(physical <= current['charged_bytes'], 'Physical allocation exceeds quota charge')
    candidate = prior['candidate']
    require(integer(candidate['logical_bytes'])<=CANDIDATE_LIMIT,'Logical campaign or candidate cap exceeded')
    measured=prior.get('campaign_occupancy_measured',True)
    require(type(measured) is bool,'Explicit campaign measurement classification required')
    if measured:
        campaign=prior['campaign']
        require(integer(campaign['logical_bytes'])<=CAMPAIGN_LIMIT,'Logical campaign or candidate cap exceeded')
        campaign_credit=credit(campaign)
    else:
        require(prior['campaign_credit_bytes']==0 and prior['full_campaign_reservation_preserved'] is True
            and prior['unchanged_campaign_limit']==CAMPAIGN_LIMIT,'Full unmeasured campaign reservation required')
        campaign_credit=0
    ancillary_remaining = integer(prior['remaining_ancillary_bytes'])+extra-min(physical,extra)
    components = dict(untouched_free_reserve_bytes=MINIMUM_FREE,
        unused_campaign_capacity_bytes=CAMPAIGN_LIMIT-campaign_credit,
        unused_candidate_capacity_bytes=CANDIDATE_LIMIT-credit(candidate),
        scratch_bytes=SCRATCH,remaining_ancillary_bytes=ancillary_remaining,
        incoming_physical_reservation_bytes=exposure)
    reserve = sum(components.values())
    require(projected <= prior['unchanged_candidate_limit'],'Combined candidate projection exceeds cap')
    require(integer(prior['free_bytes']) >= reserve,'Dynamic unused-capacity free-space reserve does not fit')
    return dict(status='ALLOW',packet=packet,incoming=incoming,usage=current,
        aggregate_ancillary_limit=200*MIB,additional_limit=extra,
        projected_candidate_upper_bound=projected,unchanged_candidate_limit=prior['unchanged_candidate_limit'],
        free_required=reserve,free_bytes=prior['free_bytes'],dynamic_physical_reservation=components,
        policy_kind=POLICY,old_logical_and_HTTP_limits_preserved=True,
        campaign_occupancy_measured=measured,campaign_credit_bytes=campaign_credit,
        full_campaign_reservation_preserved=not measured,
        physical_reservation_policy_changed_prospectively=True,old_clocks_changed=False,
        full_history_acquisition_authorized=False,model_fits_started=0)


def load(path, name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.path.insert(0,str(Path(path).parent))
    try:spec.loader.exec_module(module)
    finally:sys.path.pop(0)
    return module


def read_bound(path,maximum=8*MIB):
    p=Path(path)
    require(p.is_absolute() and p==p.resolve() and p.is_file() and not p.is_symlink()
        and p.stat().st_size<=maximum,'Bounded canonical JSON required')
    raw=p.read_bytes();require(len(raw)<=maximum,'JSON exceeded bound during read')
    return json.loads(raw)


def checked(ref,maximum=8*MIB):
    p=Path(ref['path'])
    require(p.is_absolute() and p==p.resolve() and p.is_file() and not p.is_symlink()
        and p.stat().st_size<=maximum,'Bounded canonical evidence required')
    before=p.stat();raw=p.read_bytes();after=p.stat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==
        (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns) and len(raw)<=maximum,
        'Ancestral evidence changed during read')
    require(dict(path=str(p),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())==ref,
        'Bound ancestral evidence changed')
    return json.loads(raw)


def validate_ancestor(module,authority_path,level):
    """Explicit source/authority/plan validation, without frozen free admission."""
    a=read_bound(authority_path,16384)
    expected=dict(kind='physical_input_supplemental_allocation_v1' if level=='physical' else module.KIND,
        root_review_approved=True,runtime=str(module.ROOT),
        source=identity(Path(module.__file__).resolve()),allocations=module.ALLOCATIONS,
        total_retained_bytes=sum(module.ALLOCATIONS.values()),expires_utc=EXPIRES,
        full_history_acquisition_authorized=False,fitting_authorized=False)
    if level != 'physical':
        expected.update(inherited_source=identity(module.FROZEN),inherited_authority=identity(module.OLD_AUTH))
        require(expected['inherited_source']['sha256']==module.FROZEN_SHA,'Frozen ancestor source changed')
    aggregate=dict(source=168,qualified=144,shared=128,physical=96)[level]*MIB
    expected['aggregate_ancillary_limit']=aggregate
    if level in ('source','qualified'):expected['source_adoption_inferred']=False
    elif level=='shared':expected.update(source_adoption_inferred_from_resource_admission=False,old_counters_reset=False)
    else:expected.update(old_four_root_limit=64*MIB,source_adoption_authorized=False,old_requests_or_clocks_reset=False)
    require(all(type(a.get(k)) is type(v) and a.get(k)==v for k,v in expected.items()),
        'Ancestral source, scope or limits changed: '+level)
    require(a['plan']==identity(a['plan']['path']),'Bound ancestral plan changed')
    require(datetime.now(timezone.utc)<datetime.fromisoformat(a['expires_utc']),'Ancestral authority expired')
    used=measure(module.ROOT,maximum_entries=4096)
    packets={k:measure(module.ROOT/k,maximum_entries=4096) for k in module.ALLOCATIONS if k!='control'}
    packets['control']={k:used[k]-sum(v[k] for v in packets.values()) for k in used}
    require(all(0<=v['logical_bytes']<=module.ALLOCATIONS[k] for k,v in packets.items()),
        'Ancestral packet cap exceeded: '+level)
    bindings=[identity(Path(module.__file__).resolve()),identity(Path(authority_path)),a['plan']]
    if level!='physical':bindings.extend([identity(module.FROZEN),identity(module.OLD_AUTH)])
    return dict(root=str(module.ROOT),usage=used,packets=packets,total=sum(module.ALLOCATIONS.values()),
        immutable_bindings=bindings)


def dedup_roots(paths):
    result=[]
    for p in sorted({Path(p) for p in paths},key=lambda x:len(x.parts)):
        require(p.is_absolute() and p==p.resolve() and not p.is_symlink(),'Canonical storage root required')
        if not any(p==q or q in p.parents for q in result):result.append(p)
    return result


def combined_usage(paths):
    values=[measure(p) for p in dedup_roots(paths)]
    return {key:sum(v[key] for v in values) for key in ('logical_bytes','allocated_bytes','file_allocated_bytes','files','entries')}


def validate_snapshot(snapshot):
    """Only the superseded free-space reason may be present in the old report."""
    require(snapshot['errors']==[] and set(snapshot['hard_cap_reasons'])<= {'HOLD_FREE_SPACE_RESERVE'},
        'Original non-free resource evidence is held')
    future=snapshot['future_state'];growth=snapshot['growth'];limits=snapshot['limits'];r=snapshot['resources']
    require(future['closed_and_settled'] is True and future['processes_stopped_verified'] is True
        and growth['candidate_native_growth_bound_known'] is True
        and type(growth['candidate_native_growth_upper_bound_bytes']) is int
        and growth['candidate_native_growth_upper_bound_bytes']==0,'Original future writer must be closed and settled')
    require(limits['ancillary']==64*MIB and limits['candidate']==CANDIDATE_LIMIT
        and limits['summaries']==16*MIB,'Original logical limits changed')
    require(r['ancillary']['logical_bytes']<=limits['ancillary']
        and r['summaries']['logical_bytes']<=limits['summaries'],'Original non-free logical cap exceeded')
    require(snapshot['glofas']['closed_and_stopped_verified'] is True
        and type(snapshot['glofas']['reservation_bytes']) is int
        and snapshot['glofas']['reservation_bytes']==0
        and type(snapshot['terminal_reservation_bytes']) is int
        and snapshot['terminal_reservation_bytes']==0,'Original GloFAS or terminal reservation remains active')


def inherited_evidence():
    """Real measurements and non-free assertions from the exact frozen lineage."""
    module=inherited_module(); path=OLD_AUTH; ancestors=[]
    for level in ('source','qualified','shared','physical'):
        ancestors.append(validate_ancestor(module,path,level))
        if level!='physical':path=module.OLD_AUTH;module=load(module.FROZEN,'_flexible_'+level)
    snapshot=module.original_resources();validate_snapshot(snapshot)
    r=snapshot['resources']
    # Frozen terminal authority identifies the original candidate membership.
    terminal=checked(snapshot['source_evidence'][2]);manifest=checked(terminal['manifest'])
    roots=[*manifest['retention_roots'],*terminal['additional_retention_roots'],
        *snapshot['extra_roots'],*[a['root'] for a in ancestors],str(ROOT)]
    require(not any(CAMPAIGN==p or CAMPAIGN in p.parents or p in CAMPAIGN.parents
        for p in dedup_roots(roots)),'Campaign and candidate allocations overlap')
    candidate=combined_usage(roots)
    # The index writer publishes temporary files outside this packet lock.
    # Reserve its entire40GiB instead of scanning or crediting its live tree.
    config=read_bound(CAMPAIGN_CONFIG)
    require(config['resource_limits']==dict(index_body_bytes=1100000000,
        maximum_attempts_per_request=2,maximum_total_attempts=1041600,
        minimum_free_bytes=MINIMUM_FREE,retained_bytes=CAMPAIGN_LIMIT,
        source_body_bytes=40000000000,workers=1),'Original campaign resource contract changed')
    device=BASE.stat().st_dev
    for p in [*dedup_roots(roots),CAMPAIGN]:
        while not p.exists():p=p.parent
        require(p.stat().st_dev==device,'Participating resource roots must share filesystem')
    # Retain every remaining ancestral ancillary allowance, conservatively even
    # where it overlaps the independently retained candidate reservation.
    remaining=64*MIB-min(integer(r['ancillary']['logical_bytes']),integer(r['ancillary']['allocated_bytes']))
    remaining+=sum(a['total']-credit(a['usage']) for a in ancestors)
    projected=r['candidate']['logical_bytes']+(64*MIB-r['ancillary']['logical_bytes'])+104*MIB
    return dict(status='NON_FREE_CONDITIONS_VERIFIED',aggregate_ancillary_limit=168*MIB,
        projected_candidate_upper_bound=projected,unchanged_candidate_limit=CANDIDATE_LIMIT,
        remaining_ancillary_bytes=remaining,candidate=candidate,
        campaign_occupancy_measured=False,campaign_credit_bytes=0,
        full_campaign_reservation_preserved=True,unchanged_campaign_limit=CAMPAIGN_LIMIT,
        free_bytes=shutil.disk_usage(BASE).free,ancestral_packets=ancestors,
        immutable_bindings=[ref for a in ancestors for ref in a['immutable_bindings']]+snapshot['source_evidence']+[identity(CAMPAIGN_CONFIG)],
        original_free_hold_superseded=set(snapshot['hard_cap_reasons'])=={'HOLD_FREE_SPACE_RESERVE'})


def preflight(incoming=65536, *, packet='control'):
    """Read-only prospective admission; no recovery authority or writes needed."""
    require(datetime.now(timezone.utc)<datetime.fromisoformat(EXPIRES),'Resource authority expired')
    transaction=_TRANSACTION
    if transaction is None:
        prior=inherited_evidence()
    else:
        require(transaction['pid']==os.getpid(),'Resource transaction owner changed')
        current=os.fstat(transaction['fd'])
        require((current.st_dev,current.st_ino)==transaction['lock_identity'],'Resource transaction lock changed')
        if transaction['evidence'] is None:transaction['evidence']=inherited_evidence()
        prior=transaction['evidence']
        for ref in prior.get('immutable_bindings',[]):
            require(identity(ref['path'])==ref,'Cached ancestral source, authority or plan changed')
    # Never cache filesystem availability or writable recovery allocation usage.
    observed=dict(prior,free_bytes=shutil.disk_usage(BASE).free)
    return decide(observed,usage(),incoming,packet)


def expected_fields():
    return dict(kind=KIND,root_review_approved=True,runtime=str(ROOT),source=identity(Path(__file__).resolve()),
        inherited_source=identity(FROZEN),inherited_authority=identity(OLD_AUTH),
        allocations=ALLOCATIONS,total_retained_bytes=sum(ALLOCATIONS.values()),
        aggregate_ancillary_limit=200*MIB,expires_utc=EXPIRES,
        physical_reservation_policy=POLICY,minimum_free_bytes=MINIMUM_FREE,
        unchanged_campaign_logical_limit=CAMPAIGN_LIMIT,unchanged_candidate_limit=CANDIDATE_LIMIT,
        scratch_reservation_bytes=SCRATCH,old_authorities_mutated=False,
        original_campaign_configuration=identity(CAMPAIGN_CONFIG),
        campaign_policy='Full40GiB reservation; no live campaign occupancy scan or credit',
        inherited_metadata_authority=identity(META_AUTH),
        metadata_ancillary_classification='Only exact recovery ROOT uses separate32MiB; legacy roots retain64MiB',
        metadata_execution_qualified=METADATA_EXECUTION_QUALIFIED,packet_lock_wait_seconds=LOCK_TIMEOUT,
        evidence_cache_scope='One owned packet-lock transaction; no cross-transaction cache',
        acquisition_scope='Existing index-only continuation and previously bounded metadata sample',
        original_campaign_allowances_renewed=False,source_adoption_inferred=False,
        full_history_acquisition_authorized=False,fitting_authorized=False,native_GRIB_GETs=0)


def make_authority(plan):
    return dict(**expected_fields(),plan=identity(Path(plan).resolve()),
        created_utc=datetime.now(timezone.utc).isoformat(),
        owner_instruction='Implement reviewed recovery and finite monitoring; safe background execution authorized')


def validate_authority(authority, now):
    require(all(type(authority.get(k)) is type(v) and authority.get(k) == v for k,v in expected_fields().items()),
        'Resource source, scope or limits changed')
    require(authority['plan'] == identity(authority['plan']['path']), 'Bound plan changed')
    require(now.tzinfo is not None and now < datetime.fromisoformat(EXPIRES), 'Resource authority expired')


def guard(incoming=0, *, packet='control'):
    require(AUTHORITY.is_file() and not AUTHORITY.is_symlink() and AUTHORITY.stat().st_size < 16384,
        'Resource authority required')
    a = json.loads(AUTHORITY.read_bytes()); validate_authority(a,datetime.now(timezone.utc))
    if _TRANSACTION is None:
        # Contention may last120s: revalidate the authority after ownership.
        with packet_lock():return guard(incoming,packet=packet)
    return preflight(incoming,packet=packet)


@contextmanager
def packet_lock():
    """Same shared owner lock; bounded contention, no HTTP under ownership."""
    global _TRANSACTION
    require(_TRANSACTION is None,'Resource packet lock is not reentrant')
    p=LOCK_PATH
    require(p.is_absolute() and p==p.resolve() and p.is_file() and not p.is_symlink()
        and p.stat().st_nlink==1,'Canonical existing packet lock required')
    with p.open('r+b') as f:
        deadline=time.monotonic()+LOCK_TIMEOUT
        while True:
            try:
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);break
            except BlockingIOError:
                remaining=deadline-time.monotonic()
                require(remaining>0,'Shared packet-lock wait reached120-second limit')
                time.sleep(min(0.05,remaining))
        try:
            st=os.fstat(f.fileno());path_stat=p.stat()
            require((st.st_dev,st.st_ino)==(path_stat.st_dev,path_stat.st_ino),'Packet lock replaced during acquisition')
            _TRANSACTION=dict(pid=os.getpid(),fd=f.fileno(),lock_identity=(st.st_dev,st.st_ino),evidence=None)
            yield
        finally:
            _TRANSACTION=None
            fcntl.flock(f,fcntl.LOCK_UN)


def target(path, packet):
    p = Path(path)
    require(packet in ALLOCATIONS and p.is_absolute() and p == p.resolve()
        and ROOT in p.parents and not p.is_symlink() and len(p.relative_to(ROOT).parts) <= 16,
        'Canonical recovery output required')
    selected = 'indices' if ROOT/'indices' in p.parents else 'monitor' if ROOT/'monitor' in p.parents else 'control'
    require(selected == packet, 'Output packet differs from admission')
    return p


def save(path, value, *, packet='control', immutable=True):
    p = target(path,packet)
    raw = (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    require(len(raw) <= 8*MIB, 'Bounded output required')
    guard(len(raw),packet=packet); p.parent.mkdir(parents=True,exist_ok=True)
    if immutable:
        with p.open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
    else:
        fd, name = tempfile.mkstemp(prefix='.'+p.name+'.',dir=p.parent)
        try:
            with os.fdopen(fd,'wb') as f:
                f.write(raw); f.flush(); os.fsync(f.fileno())
            os.replace(name,p)
        finally:
            if os.path.exists(name):os.unlink(name)
    # Large index plans use the collector's streaming identity function.
    if len(raw) <= 2*MIB:return identity(p)
    return dict(path=str(p),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def admit(plan):
    """Bootstrap only this allocation after inherited admission under the lock."""
    authority = make_authority(plan)
    raw = (json.dumps(authority,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    require(len(raw) < 16384 and not AUTHORITY.exists(), 'Fresh compact authority required')
    with packet_lock():
        validate_authority(authority,datetime.now(timezone.utc))
        preflight(len(raw),packet='control')
        ROOT.mkdir(parents=True,exist_ok=True)
        with AUTHORITY.open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
    return identity(AUTHORITY)


def metadata_guard(profile,manifest,consumer,*,incoming=0):
    """Exact legacy metadata logical/log/device checks under the v2 free policy.

    Metadata retains its original 24 MiB output and 64 MiB shared ancillary
    caps.  This prospective adapter does not enlarge either scope.
    """
    require(METADATA_EXECUTION_QUALIFIED is True,
        'HOLD_METADATA_TIMING_QUALIFICATION: full resource checks have not qualified the120-second pilot')
    integer(incoming)
    report=guard(0,packet='monitor')
    base=read_bound(META_AUTH)
    expected_roots=sorted(set(base['additional_preparation_roots']+[str(ROOT),str(RECONCILIATION)]))
    require(profile['additional_ancillary_roots']==expected_roots
        and profile['additional_retention_roots']==expected_roots
        and profile['additional_summary_roots']==[],'Exact source-bound metadata preparation roots required')
    require(profile['runtime']==manifest['runtime']
        and profile['maximum_output_bytes']==24*MIB
        and Path(profile['output_root']) in (OLD_META/'run=503_recovery_pilot_r01',OLD_META/'run=503_recovery_inventory_r01'),
        'Exact metadata runtime and bounded outputs required')
    candidate_paths=[*manifest['retention_roots'],*profile['additional_retention_roots']]
    # ROOT is charged against its separate32MiB allocation and the candidate
    # ceiling.  Every other legacy ancillary byte still uses the64MiB ceiling.
    ancillary_paths=[*consumer['ancillary_roots'],
        *[p for p in profile['additional_ancillary_roots'] if p!=str(ROOT)]]
    for row in consumer.get('ancillary_stages',[]):
        p=Path(row['path'])
        if p.exists():ancillary_paths.extend(str(x) for x in p.iterdir() if x.name not in row['excluded_children'])
    for root in consumer.get('converter_log_runtimes',[]):
        ancillary_paths.extend(str(p) for p in Path(root).glob('origin=*/converter.log'))
    summary_paths=[*consumer['summary_roots'],*profile['additional_summary_roots']]
    require(all(not (Path(p)==ROOT or ROOT in Path(p).parents or Path(p) in ROOT.parents)
        for p in ancillary_paths),'Recovery allocation hidden inside legacy ancillary roots')
    device=Path(profile['runtime']).stat().st_dev
    for p in [*dedup_roots(candidate_paths),*dedup_roots(ancillary_paths),
            *dedup_roots(summary_paths),Path(profile['output_root'])]:
        while not p.exists():p=p.parent
        require(p.stat().st_dev==device,'Participating storage roots must share runtime filesystem')
    candidate=combined_usage(candidate_paths);ancillary=combined_usage(ancillary_paths)
    summaries=combined_usage(summary_paths)
    require(candidate['logical_bytes']+incoming<=CANDIDATE_LIMIT,'Shared candidate4GiB retention exceeded')
    require(ancillary['logical_bytes']+incoming<=64*MIB,'Shared ancillary64MiB retention exceeded')
    require(summaries['logical_bytes']<=16*MIB,'Shared compact summaries16MiB exceeded')
    require(measure(profile['output_root'])['logical_bytes']+incoming<=profile['maximum_output_bytes'],
        'One-shot terminal output bound exceeded')
    runtime=Path(profile['runtime']);logs=[]
    logs.extend((p,MIB) for p in runtime.glob('windows/*/monitor/worker.log'))
    logs.extend((p,65536) for p in runtime.glob('origin=*/converter.log'))
    logs.extend((p,MIB) for p in Path(profile['output_root']).glob('*.log'))
    require(all(p.stat().st_size<=cap for p,cap in logs),'Bounded runtime/audit log exceeded')
    exposure=0 if incoming==0 else ((incoming+4095)//4096)*4096+DIRECTORY_ALLOWANCE
    free=shutil.disk_usage(BASE).free
    require(free>=report['free_required']+exposure,'Dynamic unused-capacity free-space reserve does not fit')
    return dict(status='ALLOW',candidate=candidate,ancillary=ancillary,summaries=summaries,
        free_bytes=free,free_required=report['free_required']+exposure,checked_logs=len(logs),
        policy_kind=POLICY,unchanged_metadata_caps=True,legacy_ancillary_limit=64*MIB,
        separate_recovery_limit=32*MIB,separate_recovery_root=str(ROOT),
        recovery_counted_in_candidate=True,recovery_own_packet_caps_checked=True,
        snapshot_utc=datetime.now(timezone.utc).isoformat())


def cleanup_save(path, value, *, packet='control'):
    """Failure bookkeeping only, including after expiry; never new admission.

    Call while holding packet_lock. The caller reserves this 32 KiB inside its
    packet before launching work. No scientific operation may use this path.
    """
    p = target(path,packet)
    a = json.loads(AUTHORITY.read_bytes())
    require(all(type(a.get(k)) is type(v) and a.get(k) == v for k,v in expected_fields().items())
        and a['plan'] == identity(a['plan']['path']), 'Cleanup ancestry changed')
    report = dict(kind='preallocated_gefs_503_cleanup_v1',status='HOLD',
        cleanup_from_preallocated_reserve=True,new_work_authorized=False,
        scientific_HTTP_requests=0,native_GRIB_GETs=0,model_fits_started=0,detail=value)
    raw = (json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    require(p.parent.is_dir(), 'Cleanup parent must be prepared before work')
    current = usage()
    require(len(raw) <= 32768 and current['packets'][packet]+((len(raw)+4095)//4096)*4096 <= ALLOCATIONS[packet],
        'Preallocated cleanup allowance exceeded')
    require(all(v <= ALLOCATIONS[k] for k,v in current['packets'].items()), 'Existing allocation exceeded')
    with p.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return identity(p)
