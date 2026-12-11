#!/usr/bin/env python3
"""Finite sibling allocation; preserve all existing acquisition obligations."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE / 'gefs_503_index_recovery_20261210_r01'
FROZEN = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/source_evidence_resolution_20261210/scripts/source_resolution_resources.py')
FROZEN_SHA = '2b66b5840a10ba0a7bb9136d67a6f96c9414d2d4d23c7c42d73498e3125b243d'
OLD_AUTH = BASE / 'source_evidence_resolution_20261210_r01/resource.authorization.json'
AUTHORITY = ROOT / 'resource.authorization.json'
MIB = 1024**2
ALLOCATIONS = dict(control=4*MIB, indices=24*MIB, monitor=4*MIB)
EXPIRES = '2026-12-11T20:00:00+00:00'
KIND = 'gefs_503_recovery_allocation_v1'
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


def measure(path):
    root = Path(path)
    require(not root.is_symlink(), 'Symlinked allocation')
    logical = files = entries = 0
    allocated = root.stat().st_blocks*512 if root.exists() else 0
    for p in root.rglob('*') if root.exists() else []:
        entries += 1
        require(entries <= 4096 and not p.is_symlink(), 'Entry bound or symlink violation')
        if p.is_file():
            st = p.stat(); require(st.st_nlink == 1, 'Aliased allocation file')
            logical += st.st_size; allocated += st.st_blocks*512; files += 1
        else:
            require(p.is_dir(), 'Special allocation entry')
            allocated += p.stat().st_blocks*512
    return dict(logical_bytes=logical,allocated_bytes=allocated,files=files,entries=entries)


def usage():
    total = measure(ROOT)
    groups = {name:measure(ROOT/name) for name in ('indices','monitor')}
    groups['control'] = {k:total[k]-sum(group[k] for group in groups.values()) for k in total}
    require(all(n >= 0 for group in groups.values() for n in group.values()), 'Inconsistent usage')
    charged = {k:max(v['logical_bytes'],v['allocated_bytes']) for k,v in groups.items()}
    return dict(packets=charged,charged_bytes=sum(charged.values()),
        allocated_bytes=sum(v['allocated_bytes'] for v in groups.values()),details=groups)


def decide(prior, current, incoming=0, packet='control'):
    integer(incoming)
    require(packet in ALLOCATIONS and set(current['packets']) == set(ALLOCATIONS), 'Exact packet required')
    require(prior['status'] == 'ALLOW' and prior['aggregate_ancillary_limit'] == 168*MIB
        and prior['unchanged_candidate_limit'] == 4*1024**3, 'Exact inherited allocation required')
    require(all(integer(value) <= ALLOCATIONS[k] for k,value in current['packets'].items())
        and current['charged_bytes'] == sum(current['packets'].values()), 'Existing packet cap exceeded')
    # Reserve physical block rounding before a fresh/temporary file is opened.
    exposure = 0 if incoming == 0 else ((incoming+4095)//4096)*4096+DIRECTORY_ALLOWANCE
    require(current['packets'][packet]+exposure <= ALLOCATIONS[packet], 'Incoming packet cap exceeded')
    extra = sum(ALLOCATIONS.values())
    projected = prior['projected_candidate_upper_bound']+extra
    physical = integer(current['allocated_bytes'])
    require(physical <= current['charged_bytes'], 'Physical allocation exceeds quota charge')
    reserve = prior['free_required']+extra-physical
    require(projected <= prior['unchanged_candidate_limit'] and prior['free_bytes'] >= reserve,
        'Joint storage or free-space obligations do not fit')
    return dict(status='ALLOW',packet=packet,incoming=incoming,usage=current,
        aggregate_ancillary_limit=200*MIB,additional_limit=extra,
        projected_candidate_upper_bound=projected,unchanged_candidate_limit=prior['unchanged_candidate_limit'],
        free_required=reserve,free_bytes=prior['free_bytes'],old_reservations_preserved=True,
        old_limits_or_clocks_changed=False,full_history_acquisition_authorized=False,model_fits_started=0)


def expected_fields():
    return dict(kind=KIND,root_review_approved=True,runtime=str(ROOT),source=identity(Path(__file__).resolve()),
        inherited_source=identity(FROZEN),inherited_authority=identity(OLD_AUTH),
        allocations=ALLOCATIONS,total_retained_bytes=sum(ALLOCATIONS.values()),
        aggregate_ancillary_limit=200*MIB,expires_utc=EXPIRES,
        acquisition_scope='Existing index-only continuation and previously bounded metadata sample',
        original_campaign_allowances_renewed=False,source_adoption_inferred=False,
        full_history_acquisition_authorized=False,fitting_authorized=False,native_GRIB_GETs=0)


def make_authority(plan):
    return dict(**expected_fields(),plan=identity(Path(plan).resolve()),
        created_utc=datetime.now(timezone.utc).isoformat(),
        owner_instruction='Implement reviewed recovery and finite monitoring; safe background execution authorized')


def validate_authority(authority, now):
    require(all(authority.get(k) == v for k,v in expected_fields().items()),
        'Resource source, scope or limits changed')
    require(authority['plan'] == identity(authority['plan']['path']), 'Bound plan changed')
    require(now.tzinfo is not None and now < datetime.fromisoformat(EXPIRES), 'Resource authority expired')


def guard(incoming=0, *, packet='control'):
    require(AUTHORITY.is_file() and not AUTHORITY.is_symlink() and AUTHORITY.stat().st_size < 16384,
        'Resource authority required')
    a = json.loads(AUTHORITY.read_bytes()); validate_authority(a,datetime.now(timezone.utc))
    return decide(inherited_module().guard(0,packet='control'),usage(),incoming,packet)


@contextmanager
def packet_lock():
    # Shared lock covers admission and compact writes, never an HTTP request/wait.
    with inherited_module().packet_lock():
        yield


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
        decide(inherited_module().guard(0,packet='control'),usage(),len(raw),'control')
        ROOT.mkdir(parents=True,exist_ok=True)
        with AUTHORITY.open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
    return identity(AUTHORITY)


def cleanup_save(path, value, *, packet='control'):
    """Failure bookkeeping only, including after expiry; never new admission.

    Call while holding packet_lock. The caller reserves this 32 KiB inside its
    packet before launching work. No scientific operation may use this path.
    """
    p = target(path,packet)
    a = json.loads(AUTHORITY.read_bytes())
    require(all(a.get(k) == v for k,v in expected_fields().items())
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
