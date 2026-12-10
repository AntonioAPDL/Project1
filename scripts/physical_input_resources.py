#!/usr/bin/env python3
"""Explicit supplemental envelope, preserving the four-root 64-MiB allocation.

The fifth root has a separately authorized 32-MiB ceiling. Both allocations
count toward one 96-MiB aggregate and the unchanged candidate/free-space caps.
Existing controllers and their frozen limits remain unchanged.
"""
from datetime import datetime, timezone
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from contextlib import contextmanager

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE / 'physical_input_readiness_20261210_r01'
OLD = BASE / 'terminal_reconciliation_20261210_r01'
MIB = 1024**2
ALLOCATIONS = {'gauge':4*MIB, 'gefs':24*MIB, 'atlas':128*1024,
               'geography':512*1024, 'provider':32*1024,
               'control':3*MIB+352*1024}
TOTAL = 32*MIB
assert sum(ALLOCATIONS.values()) == TOTAL
_RESOURCE = None


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    p=Path(path)
    require(p.is_file() and not p.is_symlink(), 'Regular source required')
    require(p.stat().st_size <= 2*MIB, 'Small source bound exceeded')
    raw=p.read_bytes()
    return dict(path=str(p.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def measure(root):
    root=Path(root); require(not root.is_symlink(), 'Symlinked allocation')
    logical=allocated=0
    for p in root.rglob('*') if root.exists() else []:
        require(not p.is_symlink(), 'Symlink in new allocation')
        if p.is_file():
            s=p.stat(); logical+=s.st_size; allocated+=s.st_blocks*512
    return dict(logical_bytes=logical,allocated_bytes=allocated)


def decide(old, usage, incoming=0, *, packet='control'):
    require(type(incoming) is int and incoming>=0, 'Nonnegative finite incoming bytes required')
    require(packet in ALLOCATIONS, 'Unknown packet allocation')
    require(not old['errors'] and not old['hard_cap_reasons'], 'Original resource evidence is held')
    require(old['future_state']['closed_and_settled'] is True and
            old['future_state']['processes_stopped_verified'] is True and
            old['growth']['candidate_native_growth_bound_known'] is True and
            old['growth']['candidate_native_growth_upper_bound_bytes']==0,
            'Original future writer must be closed and settled')
    r=old['resources']; caps=old['limits']
    require(caps['ancillary']==64*MIB and caps['candidate']==4*1024**3,
            'Original allocations changed')
    require(usage['packets'][packet]+incoming <= ALLOCATIONS[packet], 'Packet retention exhausted')
    require(usage['logical_bytes']+incoming<=TOTAL, 'Supplemental 32MiB exhausted')
    old_remaining=caps['ancillary']-r['ancillary']['logical_bytes']
    require(old_remaining>=0, 'Original ancillary cap exceeded')
    # Reserve the entire remaining old allocation, not just a metadata estimate.
    projected_candidate=r['candidate']['logical_bytes']+old_remaining+TOTAL
    projected_ancillary=caps['ancillary']+TOTAL
    require(projected_candidate<=caps['candidate'], 'Aggregate candidate envelope does not fit')
    require(r['summaries']['logical_bytes']<=caps['summaries'], 'Summary cap exceeded')
    reserve=caps['free']+old_remaining+(TOTAL-usage['logical_bytes'])
    require(r['free_bytes']>=reserve, 'Combined physical free-space reservation does not fit')
    return dict(status='ALLOW', packet=packet, incoming=incoming,
        original_ancillary_limit=caps['ancillary'],supplemental_limit=TOTAL,
        aggregate_ancillary_limit=projected_ancillary,
        projected_candidate_upper_bound=projected_candidate,
        unchanged_candidate_limit=caps['candidate'],free_required=reserve,
        old_remaining_reserved=old_remaining,new_remaining_reserved=TOTAL-usage['logical_bytes'],
        usage=usage,resources=r,network_requests=0,model_fits_started=0,
        source_adopted=False,existing_authorities_modified=False)


def original_resources():
    global _RESOURCE
    if _RESOURCE is None:
        p=Path(__file__).with_name('bridge_gefs_terminal_acceptance.py')
        spec=importlib.util.spec_from_file_location('_physical_bound_bridge',p)
        bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge)
        cert=identity(OLD/'acceptance_bridge.r01.json')
        _RESOURCE=bridge.resource_adapter(cert)
    return _RESOURCE.resource_snapshot(OLD)


def make_authority(plan):
    return dict(kind='physical_input_supplemental_allocation_v1',root_review_approved=True,
        runtime=str(ROOT),source=identity(__file__),plan=identity(plan),
        created_utc=datetime.now(timezone.utc).isoformat(),
        expires_utc='2026-12-11T20:00:00+00:00',allocations=ALLOCATIONS,
        total_retained_bytes=TOTAL,old_four_root_limit=64*MIB,
        aggregate_ancillary_limit=96*MIB,
        reason='Prospective bounded preparation allocation under owner instruction; old limits preserved',
        owner_instruction='Make sure to implement it all and launch it all; I grant you authority for all important decisions',
        full_history_acquisition_authorized=False,fitting_authorized=False,
        source_adoption_authorized=False,old_requests_or_clocks_reset=False)


def guard(incoming=0, *, packet='control', authority=None):
    path=Path(authority) if authority else ROOT/'resource.authorization.json'
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=16384,
            'Bound small resource authority required')
    a=json.loads(path.read_text())
    require(a['kind']=='physical_input_supplemental_allocation_v1' and
        a['root_review_approved'] is True and a['source']==identity(__file__) and
        a['runtime']==str(ROOT) and a['allocations']==ALLOCATIONS and
        a['total_retained_bytes']==TOTAL and a['old_four_root_limit']==64*MIB and
        a['aggregate_ancillary_limit']==96*MIB and
        a['full_history_acquisition_authorized'] is False and
        a['fitting_authorized'] is False and a['source_adoption_authorized'] is False and
        a['old_requests_or_clocks_reset'] is False,'Exact preparation authority required')
    require(a['plan']==identity(a['plan']['path']), 'Reviewed plan changed')
    expiry=datetime.fromisoformat(a['expires_utc'])
    require(expiry.tzinfo is not None and datetime.now(timezone.utc)<expiry, 'Preparation allocation expired')
    used=measure(ROOT); used['packets']={key:measure(ROOT/key)['logical_bytes'] for key in ALLOCATIONS if key!='control'}
    used['packets']['control']=used['logical_bytes']-sum(used['packets'].values())
    for key,value in used['packets'].items():
        require(value<=ALLOCATIONS[key], 'Existing packet allocation exceeded: '+key)
    return decide(original_resources(),used,incoming,packet=packet)


@contextmanager
def packet_lock():
    # Same lock as the still-live metadata continuation; no parallel new HTTP.
    with (OLD/'.packet.owner.lock').open('a+b') as f:
        fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:yield
        finally:fcntl.flock(f.fileno(),fcntl.LOCK_UN)


def save(path,value,*,packet='control'):
    p=Path(path)
    require(p.is_absolute() and ROOT in p.parents and not p.is_symlink(), 'Output must belong to new allocation')
    raw=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    require(len(raw)<=128*1024, 'Compact output exceeded128KiB')
    guard(len(raw),packet=packet)
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return identity(p)


def main():
    p=argparse.ArgumentParser();p.add_argument('--packet',choices=ALLOCATIONS,default='control')
    p.add_argument('--incoming',type=int,default=0);args=p.parse_args()
    print(json.dumps(guard(args.incoming,packet=args.packet),indent=2))


if __name__=='__main__':main()
