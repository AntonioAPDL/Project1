#!/usr/bin/env python3
"""Prospective service-retry allocation; old authorities are historical evidence.

Only this new root receives new admission. The exact old sources, authorities,
plans, expiry values and retained data stay bound and continue to count against
storage. Historical expiry is validated as evidence, never renewed or executed.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile
import time

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE/'gefs_service_retry_20261211_r01'
AUTHORITY = ROOT/'resource.authorization.json'
FROZEN = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/flexible_space_20261211/scripts/gefs_503_recovery_resources.py')
FROZEN_SHA = '651f2659b0c9876d81cc101c2eb524a3d20c9f1869aa34ed3db131f3d3930c0b'
OLD_AUTH = BASE/'gefs_503_index_recovery_20261210_r01/resource.authorization.json'
OLD_AUTH_SHA = 'b083d8f27225efdf335f4e90bc38d0c7515932825c22ae12dc045cbcc2af9c18'
EXPIRES = '2026-12-12T02:00:00+00:00'
LATEST_LAUNCH = '2026-12-11T22:00:00+00:00'
REVIEW = '2026-12-12T00:00:00+00:00'
HISTORICAL_EXPIRY = '2026-12-11T20:00:00+00:00'
MIB = 1024**2
GIB = 1024**3
ALLOCATIONS = dict(control=4*MIB,indices=24*MIB,monitor=4*MIB)
KIND = 'gefs_service_retry_allocation_v1'
POLICY = 'gefs_service_retry_unused_capacity_v1'
MINIMUM_FREE = 30*GIB
CAMPAIGN_LIMIT = 40*GIB
CANDIDATE_LIMIT = 4*GIB
SCRATCH = 320*MIB
DIRECTORY_ALLOWANCE = 16*4096
LOCK_TIMEOUT = 120
LOCK_PATH = BASE/'terminal_reconciliation_20261210_r01/.packet.owner.lock'
CAMPAIGN = BASE/'gefs_remaining_origins_20261208_r01'
CAMPAIGN_CONFIG = CAMPAIGN/'sources/gefs_remaining_origins_20261208.json'
METADATA_EXECUTION_QUALIFIED = False
FLAGS = dict(full_history_acquisition_authorized=False,fitting_authorized=False,
    source_adoption_inferred=False,native_GRIB_GETs=0,model_fits_started=0,
    old_authorities_mutated=False,original_campaign_allowances_renewed=False)
_TRANSACTION = None


def require(ok,message):
    if not ok:raise ValueError(message)


def integer(value):
    require(type(value) is int and value>=0,'Nonnegative integer required')
    return value


def frozen_module():
    # Hash-check BEFORE importing; none of the old module globals is patched.
    require(FROZEN.is_absolute() and FROZEN==FROZEN.resolve() and FROZEN.is_file()
        and not FROZEN.is_symlink() and FROZEN.stat().st_size<=2*MIB,'Frozen regular source required')
    require(hashlib.sha256(FROZEN.read_bytes()).hexdigest()==FROZEN_SHA,'Frozen resource source changed')
    spec=importlib.util.spec_from_file_location('_service_retry_frozen_resources',FROZEN)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


# These are pure, hash-bound operations. Admission and expiry checks are local.
_FROZEN = frozen_module()
identity = _FROZEN.identity
read_bound = _FROZEN.read_bound
checked = _FROZEN.checked
measure = _FROZEN.measure
credit = _FROZEN.credit
dedup_roots = _FROZEN.dedup_roots
combined_usage = _FROZEN.combined_usage


def packet_usage(root,allocations):
    total=measure(root,maximum_entries=4096)
    groups={name:measure(Path(root)/name,maximum_entries=4096) for name in allocations if name!='control'}
    groups['control']={k:total[k]-sum(v[k] for v in groups.values()) for k in total}
    require(all(value>=0 for group in groups.values() for value in group.values()),'Inconsistent packet usage')
    charged={k:max(v['logical_bytes'],v['allocated_bytes']) for k,v in groups.items()}
    require(all(value<=allocations[k] for k,value in charged.items()),'Existing packet cap exceeded')
    return dict(packets=charged,charged_bytes=sum(charged.values()),
        allocated_bytes=sum(v['allocated_bytes'] for v in groups.values()),details=groups,total=total)


def usage():return packet_usage(ROOT,ALLOCATIONS)


def validate_ancestor(module,authority_path,level):
    """Validate static original scope, including its unchanged historical expiry."""
    a=read_bound(authority_path,16384)
    if level=='recovery':
        expected=module.expected_fields()
        require(expected['aggregate_ancillary_limit']==200*MIB
            and expected['expires_utc']==HISTORICAL_EXPIRY,'Exact historical recovery scope required')
    else:
        expected=dict(kind='physical_input_supplemental_allocation_v1' if level=='physical' else module.KIND,
            root_review_approved=True,runtime=str(module.ROOT),source=identity(Path(module.__file__).resolve()),
            allocations=module.ALLOCATIONS,total_retained_bytes=sum(module.ALLOCATIONS.values()),
            expires_utc=HISTORICAL_EXPIRY,full_history_acquisition_authorized=False,fitting_authorized=False,
            aggregate_ancillary_limit=dict(source=168,qualified=144,shared=128,physical=96)[level]*MIB)
        if level!='physical':
            expected.update(inherited_source=identity(module.FROZEN),inherited_authority=identity(module.OLD_AUTH))
            require(expected['inherited_source']['sha256']==module.FROZEN_SHA,'Frozen ancestor source changed')
        if level in ('source','qualified'):expected['source_adoption_inferred']=False
        elif level=='shared':expected.update(source_adoption_inferred_from_resource_admission=False,old_counters_reset=False)
        else:expected.update(old_four_root_limit=64*MIB,source_adoption_authorized=False,old_requests_or_clocks_reset=False)
    require(all(type(a.get(k)) is type(v) and a.get(k)==v for k,v in expected.items()),
        'Historical source, scope or limits changed: '+level)
    require(a['plan']==identity(a['plan']['path']),'Bound historical plan changed')
    require(datetime.fromisoformat(a['expires_utc']).tzinfo is not None,'Aware historical expiry required')
    used=packet_usage(module.ROOT,module.ALLOCATIONS)
    bindings=[identity(Path(module.__file__).resolve()),identity(Path(authority_path)),a['plan']]
    if level!='physical':bindings.extend([identity(module.FROZEN),identity(module.OLD_AUTH)])
    return dict(root=str(module.ROOT),usage=used['total'],packets=used['details'],total=sum(module.ALLOCATIONS.values()),
        historical_expiry_utc=a['expires_utc'],historical_authority_not_renewed=True,immutable_bindings=bindings)


def inherited_evidence():
    """Fresh real measurements; no old admission or elapsed-clock checks run."""
    require(identity(FROZEN)['sha256']==FROZEN_SHA,'Frozen resource source changed')
    require(identity(OLD_AUTH)['sha256']==OLD_AUTH_SHA,'Historical recovery authority changed')
    module=_FROZEN;path=OLD_AUTH;ancestors=[]
    for level in ('recovery','source','qualified','shared','physical'):
        ancestors.append(validate_ancestor(module,path,level))
        if level!='physical':path=module.OLD_AUTH;module=_FROZEN.load(module.FROZEN,'_service_retry_'+level)
    snapshot=module.original_resources();_FROZEN.validate_snapshot(snapshot)
    r=snapshot['resources']
    terminal=checked(snapshot['source_evidence'][2]);manifest=checked(terminal['manifest'])
    roots=[*manifest['retention_roots'],*terminal['additional_retention_roots'],*snapshot['extra_roots'],
        *[a['root'] for a in ancestors],str(ROOT)]
    require(not any(CAMPAIGN==p or CAMPAIGN in p.parents or p in CAMPAIGN.parents
        for p in dedup_roots(roots)),'Campaign and candidate allocations overlap')
    candidate=combined_usage(roots)
    require(candidate['logical_bytes']<=CANDIDATE_LIMIT,'Logical candidate cap exceeded')
    config=read_bound(CAMPAIGN_CONFIG)
    require(config['resource_limits']==dict(index_body_bytes=1100000000,maximum_attempts_per_request=2,
        maximum_total_attempts=1041600,minimum_free_bytes=MINIMUM_FREE,retained_bytes=CAMPAIGN_LIMIT,
        source_body_bytes=40000000000,workers=1),'Original campaign resource contract changed')
    device=BASE.stat().st_dev
    for p in [*dedup_roots(roots),CAMPAIGN]:
        while not p.exists():p=p.parent
        require(p.stat().st_dev==device,'Participating resource roots must share filesystem')
    old_remaining=64*MIB-min(integer(r['ancillary']['logical_bytes']),integer(r['ancillary']['allocated_bytes']))
    remaining=old_remaining+sum(a['total']-credit(a['usage']) for a in ancestors)
    # Original64 + physical32 + shared32 + qualified16 + source24 + old recovery32 =200MiB.
    supplemental=sum(a['total'] for a in ancestors)
    require(supplemental==136*MIB,'Exact historical supplemental allocation required')
    projected=r['candidate']['logical_bytes']+(64*MIB-r['ancillary']['logical_bytes'])+supplemental
    return dict(status='HISTORICAL_NON_FREE_CONDITIONS_VERIFIED',aggregate_ancillary_limit=200*MIB,
        projected_candidate_upper_bound=projected,unchanged_candidate_limit=CANDIDATE_LIMIT,
        remaining_ancillary_bytes=remaining,candidate=candidate,campaign_occupancy_measured=False,
        campaign_credit_bytes=0,full_campaign_reservation_preserved=True,unchanged_campaign_limit=CAMPAIGN_LIMIT,
        free_bytes=shutil.disk_usage(BASE).free,ancestral_packets=ancestors,
        immutable_bindings=[ref for a in ancestors for ref in a['immutable_bindings']]+snapshot['source_evidence']+[identity(CAMPAIGN_CONFIG)],
        original_free_hold_superseded=set(snapshot['hard_cap_reasons'])=={'HOLD_FREE_SPACE_RESERVE'},
        old_expiry_values_retained_as_history=True,old_authorities_renewed=False)


def decide(prior,current,incoming=0,packet='control'):
    integer(incoming)
    require(packet in ALLOCATIONS and set(current['packets'])==set(ALLOCATIONS),'Exact packet required')
    require(prior['status']=='HISTORICAL_NON_FREE_CONDITIONS_VERIFIED'
        and prior['aggregate_ancillary_limit']==200*MIB and prior['unchanged_candidate_limit']==CANDIDATE_LIMIT,
        'Exact historical allocation required')
    require(all(integer(v)<=ALLOCATIONS[k] for k,v in current['packets'].items())
        and current['charged_bytes']==sum(current['packets'].values()),'Existing packet cap exceeded')
    exposure=0 if incoming==0 else ((incoming+4095)//4096)*4096+DIRECTORY_ALLOWANCE
    require(current['packets'][packet]+exposure<=ALLOCATIONS[packet],'Incoming packet cap exceeded')
    require(prior['campaign_occupancy_measured'] is False and prior['campaign_credit_bytes']==0
        and prior['full_campaign_reservation_preserved'] is True
        and prior['unchanged_campaign_limit']==CAMPAIGN_LIMIT,'Full unmeasured campaign reservation required')
    extra=sum(ALLOCATIONS.values());projected=integer(prior['projected_candidate_upper_bound'])+extra
    require(projected<=CANDIDATE_LIMIT,'Combined candidate projection exceeds cap')
    candidate=prior['candidate'];require(integer(candidate['logical_bytes'])<=CANDIDATE_LIMIT,'Logical candidate cap exceeded')
    physical=integer(current['allocated_bytes'])
    require(physical<=current['charged_bytes'],'Physical allocation exceeds quota charge')
    components=dict(untouched_free_reserve_bytes=MINIMUM_FREE,unused_campaign_capacity_bytes=CAMPAIGN_LIMIT,
        unused_candidate_capacity_bytes=CANDIDATE_LIMIT-credit(candidate),scratch_bytes=SCRATCH,
        remaining_ancillary_bytes=integer(prior['remaining_ancillary_bytes'])+extra-min(physical,extra),
        incoming_physical_reservation_bytes=exposure)
    required=sum(components.values())
    require(integer(prior['free_bytes'])>=required,'Dynamic unused-capacity free-space reserve does not fit')
    return dict(status='ALLOW',packet=packet,incoming=incoming,usage=current,aggregate_ancillary_limit=232*MIB,
        additional_limit=extra,projected_candidate_upper_bound=projected,unchanged_candidate_limit=CANDIDATE_LIMIT,
        free_required=required,free_bytes=prior['free_bytes'],dynamic_physical_reservation=components,
        policy_kind=POLICY,campaign_occupancy_measured=False,campaign_credit_bytes=0,
        full_campaign_reservation_preserved=True,old_logical_and_HTTP_limits_preserved=True,
        old_clocks_changed=False,old_authorities_renewed=False,**FLAGS)


def preflight(incoming=65536,*,packet='control'):
    require(datetime.now(timezone.utc)<datetime.fromisoformat(EXPIRES),'Resource authority expired')
    if _TRANSACTION is None:prior=inherited_evidence()
    else:
        require(_TRANSACTION['pid']==os.getpid(),'Resource transaction owner changed')
        st=os.fstat(_TRANSACTION['fd'])
        require((st.st_dev,st.st_ino)==_TRANSACTION['lock_identity'],'Resource transaction lock changed')
        if _TRANSACTION['evidence'] is None:_TRANSACTION['evidence']=inherited_evidence()
        prior=_TRANSACTION['evidence']
        for ref in prior.get('immutable_bindings',[]):
            require(identity(ref['path'])==ref,'Cached historical source, authority or plan changed')
    return decide(dict(prior,free_bytes=shutil.disk_usage(BASE).free),usage(),incoming,packet)


def expected_fields():
    return dict(kind=KIND,root_review_approved=True,runtime=str(ROOT),source=identity(Path(__file__).resolve()),
        inherited_source=identity(FROZEN),inherited_authority=identity(OLD_AUTH),historical_expiry_utc=HISTORICAL_EXPIRY,
        allocations=ALLOCATIONS,total_retained_bytes=sum(ALLOCATIONS.values()),aggregate_ancillary_limit=232*MIB,
        expires_utc=EXPIRES,latest_launch_utc=LATEST_LAUNCH,review_utc=REVIEW,
        physical_reservation_policy=POLICY,minimum_free_bytes=MINIMUM_FREE,
        unchanged_campaign_logical_limit=CAMPAIGN_LIMIT,unchanged_candidate_limit=CANDIDATE_LIMIT,
        scratch_reservation_bytes=SCRATCH,original_campaign_configuration=identity(CAMPAIGN_CONFIG),
        campaign_policy='Full40GiB reservation; no live campaign occupancy scan or credit',
        metadata_execution_qualified=METADATA_EXECUTION_QUALIFIED,packet_lock_wait_seconds=LOCK_TIMEOUT,
        evidence_cache_scope='One owned packet-lock transaction; no cross-transaction cache',
        acquisition_scope='Existing index-only continuation; no metadata HTTP authorized',
        prior_aggregate_ancillary_limit=200*MIB,old_authorities_renewed=False,**FLAGS)


def make_authority(plan):
    return dict(**expected_fields(),plan=identity(Path(plan).resolve()),created_utc=datetime.now(timezone.utc).isoformat(),
        owner_instruction='Implement and launch the reviewed continuation; safe background preparation authorized')


def validate_authority(authority,now):
    require(all(type(authority.get(k)) is type(v) and authority.get(k)==v for k,v in expected_fields().items()),
        'Resource source, scope or limits changed')
    require(authority['plan']==identity(authority['plan']['path']),'Bound plan changed')
    require(now.tzinfo is not None and now<datetime.fromisoformat(EXPIRES),'Resource authority expired')


def guard(incoming=0,*,packet='control'):
    a=read_bound(AUTHORITY,16384);validate_authority(a,datetime.now(timezone.utc))
    if _TRANSACTION is None:
        with packet_lock():return guard(incoming,packet=packet)
    return preflight(incoming,packet=packet)


@contextmanager
def packet_lock():
    """Shared bounded owner lock; do not perform HTTP under ownership."""
    global _TRANSACTION
    require(_TRANSACTION is None,'Resource packet lock is not reentrant')
    p=LOCK_PATH
    require(p.is_absolute() and p==p.resolve() and p.is_file() and not p.is_symlink()
        and p.stat().st_nlink==1,'Canonical existing packet lock required')
    with p.open('r+b') as f:
        deadline=time.monotonic()+LOCK_TIMEOUT
        while True:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);break
            except BlockingIOError:
                remaining=deadline-time.monotonic();require(remaining>0,'Shared packet-lock wait reached120-second limit')
                time.sleep(min(0.05,remaining))
        try:
            st=os.fstat(f.fileno());path_stat=p.stat()
            require((st.st_dev,st.st_ino)==(path_stat.st_dev,path_stat.st_ino),'Packet lock replaced during acquisition')
            _TRANSACTION=dict(pid=os.getpid(),fd=f.fileno(),lock_identity=(st.st_dev,st.st_ino),evidence=None)
            yield
        finally:_TRANSACTION=None;fcntl.flock(f,fcntl.LOCK_UN)


def target(path,packet):
    p=Path(path)
    require(packet in ALLOCATIONS and p.is_absolute() and p==p.resolve() and ROOT in p.parents
        and not p.is_symlink() and len(p.relative_to(ROOT).parts)<=16,'Canonical recovery output required')
    selected='indices' if ROOT/'indices' in p.parents else 'monitor' if ROOT/'monitor' in p.parents else 'control'
    require(selected==packet,'Output packet differs from admission')
    return p


def save(path,value,*,packet='control',immutable=True):
    if _TRANSACTION is None:
        with packet_lock():return save(path,value,packet=packet,immutable=immutable)
    p=target(path,packet);raw=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    require(len(raw)<=8*MIB,'Bounded output required');guard(len(raw),packet=packet)
    p.parent.mkdir(parents=True,exist_ok=True)
    if immutable:
        with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    else:
        fd,name=tempfile.mkstemp(prefix='.'+p.name+'.',dir=p.parent)
        try:
            with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
            os.replace(name,p)
        finally:
            if os.path.exists(name):os.unlink(name)
    return identity(p) if len(raw)<=2*MIB else dict(path=str(p),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def admit(plan):
    authority=make_authority(plan)
    raw=(json.dumps(authority,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    require(len(raw)<16384 and not AUTHORITY.exists(),'Fresh compact authority required')
    with packet_lock():
        validate_authority(authority,datetime.now(timezone.utc));preflight(len(raw),packet='control')
        ROOT.mkdir(parents=True,exist_ok=True)
        with AUTHORITY.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return identity(AUTHORITY)


def metadata_guard(*_args,**_kwargs):
    raise ValueError('HOLD_METADATA_TIMING_QUALIFICATION: no metadata HTTP authorized by service-retry allocation')


def cleanup_save(path,value,*,packet='control'):
    """Preallocated failure bookkeeping only; this cannot admit scientific work."""
    if _TRANSACTION is None:
        with packet_lock():return cleanup_save(path,value,packet=packet)
    p=target(path,packet);a=read_bound(AUTHORITY,16384)
    require(all(type(a.get(k)) is type(v) and a.get(k)==v for k,v in expected_fields().items())
        and a['plan']==identity(a['plan']['path']),'Cleanup ancestry changed')
    report=dict(kind='preallocated_gefs_service_retry_cleanup_v1',status='HOLD',cleanup_from_preallocated_reserve=True,
        new_work_authorized=False,scientific_HTTP_requests=0,native_GRIB_GETs=0,model_fits_started=0,detail=value)
    raw=(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    require(p.parent.is_dir(),'Cleanup parent must be prepared before work');current=usage()
    require(len(raw)<=32768 and current['packets'][packet]+((len(raw)+4095)//4096)*4096<=ALLOCATIONS[packet],
        'Preallocated cleanup allowance exceeded')
    with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return identity(p)
