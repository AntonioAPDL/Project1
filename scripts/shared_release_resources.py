#!/usr/bin/env python3
"""Finite preparation extension; reuse frozen resource evidence and packet lock.

The prior 96 MiB remains reserved. This new 32 MiB is counted in both the
candidate and physical-space projections; no prior counters or clocks change.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE/'source_shared_release_20261210_r01'
FROZEN = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/physical_input_readiness_20261210/scripts/physical_input_resources.py')
FROZEN_SHA = '2e99ad740d9942acf5f6d852585a530ca5b6cba7db26af8036ca7ec07e292de2'
OLD_AUTH = BASE/'physical_input_readiness_20261210_r01/resource.authorization.r03.json'
MIB = 1024**2
ALLOCATIONS = dict(geography=2*MIB, nwm=4*MIB, history=16*MIB, control=10*MIB)
TOTAL = sum(ALLOCATIONS.values())
KIND = 'shared_source_preparation_allocation_v1'


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink(), 'Regular file required')
    raw = p.read_bytes()
    require(len(raw) <= 2*MIB, 'Small identity bound exceeded')
    return dict(path=str(p.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def measure(root):
    p = Path(root)
    require(not p.is_symlink(), 'Symlinked resource root')
    logical = allocated = 0
    for item in p.rglob('*') if p.exists() else []:
        require(not item.is_symlink(), 'Symlink in resource allocation')
        if item.is_file():
            s = item.stat()
            logical += s.st_size
            allocated += s.st_blocks*512
    return dict(logical_bytes=logical, allocated_bytes=allocated)


def inherited():
    require(identity(FROZEN)['sha256'] == FROZEN_SHA, 'Frozen resource helper changed')
    spec = importlib.util.spec_from_file_location('_shared_frozen_resources', FROZEN)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(FROZEN.parent))
    try:
        spec.loader.exec_module(mod)
        return mod.guard(0, packet='control', authority=OLD_AUTH)
    finally:
        sys.path.pop(0)


def decide(prior, usage, incoming=0, *, packet='control'):
    require(type(incoming) is int and incoming >= 0, 'Finite nonnegative incoming bytes required')
    require(packet in ALLOCATIONS and prior['status'] == 'ALLOW', 'Valid packet and inherited admission required')
    require(prior['aggregate_ancillary_limit'] == 96*MIB and
            prior['unchanged_candidate_limit'] == 4*1024**3, 'Inherited limits changed')
    require(usage['logical_bytes'] == sum(usage['packets'].values()), 'Packet totals differ')
    require(all(type(v) is int and 0 <= v <= ALLOCATIONS[k]
                for k,v in usage['packets'].items()) and set(usage['packets']) == set(ALLOCATIONS),
            'Existing packet usage exceeds allocation')
    require(usage['packets'][packet]+incoming <= ALLOCATIONS[packet], 'Packet retention exhausted')
    require(usage['logical_bytes']+incoming <= TOTAL, 'New allocation exhausted')
    projected = prior['projected_candidate_upper_bound']+TOTAL
    free_required = prior['free_required']+(TOTAL-usage['logical_bytes'])
    require(projected <= prior['unchanged_candidate_limit'], 'Combined candidate projection exceeds cap')
    require(prior['resources']['free_bytes'] >= free_required, 'Combined physical free-space reserve does not fit')
    return dict(status='ALLOW', packet=packet, incoming=incoming, usage=usage,
        old_aggregate_ancillary_limit=96*MIB, additional_limit=TOTAL,
        aggregate_ancillary_limit=128*MIB, projected_candidate_upper_bound=projected,
        unchanged_candidate_limit=prior['unchanged_candidate_limit'],
        free_required=free_required, free_bytes=prior['resources']['free_bytes'],
        earlier_unspent_allocations_reserved=True, old_limits_or_clocks_changed=False,
        model_fits_started=0, network_requests=0)


def make_authority(plan):
    return dict(kind=KIND, root_review_approved=True, runtime=str(ROOT),
        source=identity(__file__), plan=identity(plan), inherited_source=identity(FROZEN),
        inherited_authority=identity(OLD_AUTH), allocations=ALLOCATIONS,
        total_retained_bytes=TOTAL, aggregate_ancillary_limit=128*MIB,
        created_utc=datetime.now(timezone.utc).isoformat(),
        expires_utc='2026-12-11T20:00:00+00:00',
        owner_instruction='Implement and launch all preparation; authority for important preparation decisions',
        full_history_acquisition_authorized=False, fitting_authorized=False,
        source_adoption_inferred_from_resource_admission=False, old_counters_reset=False)


def guard(incoming=0, *, packet='control', authority=None):
    p = Path(authority) if authority else ROOT/'resource.authorization.json'
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 16384, 'Small resource authority required')
    a = json.loads(p.read_text())
    require(a.get('kind') == KIND and a.get('root_review_approved') is True and
        a.get('runtime') == str(ROOT) and a.get('source') == identity(__file__) and
        a.get('inherited_source') == identity(FROZEN) and
        a.get('inherited_authority') == identity(OLD_AUTH) and
        a.get('allocations') == ALLOCATIONS and a.get('total_retained_bytes') == TOTAL and
        a.get('aggregate_ancillary_limit') == 128*MIB and
        a.get('full_history_acquisition_authorized') is False and
        a.get('fitting_authorized') is False and a.get('old_counters_reset') is False and
        a.get('source_adoption_inferred_from_resource_admission') is False,
        'Exact supplemental resource authority required')
    require(a['plan'] == identity(a['plan']['path']), 'Bound plan changed')
    expiry = datetime.fromisoformat(a['expires_utc'])
    require(expiry.tzinfo is not None and datetime.now(timezone.utc) < expiry, 'Resource authority expired')
    u = measure(ROOT)
    u['packets'] = {k:measure(ROOT/k)['logical_bytes'] for k in ALLOCATIONS if k != 'control'}
    u['packets']['control'] = u['logical_bytes']-sum(u['packets'].values())
    return decide(inherited(), u, incoming, packet=packet)


@contextmanager
def packet_lock():
    p = BASE/'terminal_reconciliation_20261210_r01/.packet.owner.lock'
    with p.open('a+b') as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            yield
        finally:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)


def save(path, value, *, packet='control'):
    p = Path(path)
    require(p.is_absolute() and ROOT in p.parents and not p.is_symlink(), 'Output outside new allocation')
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
    require(len(raw) <= 128*1024, 'Compact JSON bound exceeded')
    guard(len(raw), packet=packet)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return identity(p)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--packet', choices=ALLOCATIONS, default='control')
    parser.add_argument('--incoming', type=int, default=0)
    args = parser.parse_args()
    print(json.dumps(guard(args.incoming, packet=args.packet), indent=2))
