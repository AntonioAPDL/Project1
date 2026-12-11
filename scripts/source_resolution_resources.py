#!/usr/bin/env python3
"""Finite evidence/point-probe supplement preserving all inherited obligations."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE / 'source_evidence_resolution_20261210_r01'
FROZEN = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/qualified_input_preparation_20261210/scripts/qualified_input_resources.py')
FROZEN_SHA = '0412f127a429b6ad17964b1c910712d98b5d712d65e08d333e8567c63f4467e1'
OLD_AUTH = BASE / 'qualified_input_preparation_20261210_r01/resource.authorization.json'
MIB = 1024**2
ALLOCATIONS = dict(evidence=4*MIB, nwm=16*MIB, control=4*MIB)
EXPIRES = '2026-12-11T20:00:00+00:00'
KIND = 'source_evidence_resolution_allocation_v1'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    p = Path(path)
    require(p.is_absolute() and p.is_file() and not p.is_symlink()
        and p.stat().st_size <= 2*MIB, 'Bounded absolute regular evidence required')
    raw = p.read_bytes()
    require(len(raw) <= 2*MIB, 'Evidence grew beyond bound')
    return dict(path=str(p.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def measure(root):
    root = Path(root)
    require(not root.is_symlink(), 'Symlinked allocation')
    total = allocated = 0
    for count, p in enumerate(root.rglob('*') if root.exists() else [], 1):
        require(count <= 4096 and not p.is_symlink(), 'Allocation entry bound or symlink violation')
        if p.is_file():
            s = p.stat(); total += s.st_size; allocated += s.st_blocks*512
    return dict(logical_bytes=total, allocated_bytes=allocated)


def inherited():
    require(identity(FROZEN)['sha256'] == FROZEN_SHA, 'Frozen resource source differs')
    spec = importlib.util.spec_from_file_location('_resolution_frozen_resources', FROZEN)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(FROZEN.parent))
    try:
        spec.loader.exec_module(mod)
        return mod.guard(0, packet='control')
    finally:
        sys.path.pop(0)


def decide(prior, usage, incoming=0, packet='control'):
    require(prior['status'] == 'ALLOW' and prior['aggregate_ancillary_limit'] == 144*MIB,
        'Exact inherited admission required')
    require(type(incoming) is int and incoming >= 0 and packet in ALLOCATIONS, 'Finite packet reservation required')
    require(set(usage['packets']) == set(ALLOCATIONS)
        and usage['logical_bytes'] == sum(usage['packets'].values()), 'Usage differs')
    require(all(type(v) is int and 0 <= v <= ALLOCATIONS[k] for k, v in usage['packets'].items()),
        'Existing allocation exceeded')
    require(usage['packets'][packet] + incoming <= ALLOCATIONS[packet], 'Packet cap exceeded')
    total = sum(ALLOCATIONS.values())
    projected = prior['projected_candidate_upper_bound'] + total
    reserve = prior['free_required'] + total - usage['logical_bytes']
    require(projected <= prior['unchanged_candidate_limit'] and prior['free_bytes'] >= reserve,
        'Joint resource obligation does not fit')
    return dict(status='ALLOW', packet=packet, incoming=incoming, usage=usage,
        aggregate_ancillary_limit=168*MIB, additional_limit=total,
        projected_candidate_upper_bound=projected, unchanged_candidate_limit=prior['unchanged_candidate_limit'],
        free_required=reserve, free_bytes=prior['free_bytes'], old_reservations_preserved=True,
        old_limits_or_clocks_changed=False, full_history_acquisition_authorized=False, model_fits_started=0)


def expected_fields():
    return dict(kind=KIND, root_review_approved=True, runtime=str(ROOT), source=identity(Path(__file__).resolve()),
        inherited_source=identity(FROZEN), inherited_authority=identity(OLD_AUTH), allocations=ALLOCATIONS,
        total_retained_bytes=sum(ALLOCATIONS.values()), aggregate_ancillary_limit=168*MIB,
        expires_utc=EXPIRES, source_adoption_inferred=False,
        full_history_acquisition_authorized=False, fitting_authorized=False)


def make_authority(plan):
    return dict(**expected_fields(), plan=identity(Path(plan).resolve()),
        created_utc=datetime.now(timezone.utc).isoformat(),
        owner_instruction='Implement and launch the reviewed evidence and point-probe preparation; important preparation decisions delegated')


def validate_authority(authority, expected, plan_ref, now):
    require(all(authority.get(k) == v for k, v in expected.items())
        and authority.get('plan') == plan_ref, 'Authority source or scope differs')
    expiry = datetime.fromisoformat(authority['expires_utc'])
    require(expiry.tzinfo is not None and now < expiry, 'Resource authority expired')


def guard(incoming=0, *, packet='control'):
    p = ROOT / 'resource.authorization.json'
    require(p.is_file() and not p.is_symlink() and p.stat().st_size < 16384, 'Resource authority required')
    a = json.loads(p.read_text())
    validate_authority(a, expected_fields(), identity(a['plan']['path']), datetime.now(timezone.utc))
    u = measure(ROOT)
    u['packets'] = {k: measure(ROOT/k)['logical_bytes'] for k in ALLOCATIONS if k != 'control'}
    u['packets']['control'] = u['logical_bytes'] - sum(u['packets'].values())
    return decide(inherited(), u, incoming, packet)


@contextmanager
def packet_lock():
    import fcntl
    p = BASE / 'terminal_reconciliation_20261210_r01/.packet.owner.lock'
    with p.open('a+b') as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)


def save(path, value, *, packet='control'):
    p = Path(path)
    require(p.is_absolute() and ROOT in p.parents and not p.is_symlink(), 'New allocation output required')
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    require(len(raw) <= 256*1024, 'Compact report bound exceeded')
    guard(len(raw), packet=packet)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return identity(p)
