#!/usr/bin/env python3
"""Offline suballocation within the frozen, already admitted source packet."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE / 'source_evidence_resolution_20261210_r01'
EVIDENCE = ROOT / 'evidence/nwm_version_r01'
CONTROL = ROOT / 'control/nwm_version_preparation_r01'
AUTHORITY = CONTROL / 'authorization.r01.json'
FROZEN = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/source_evidence_resolution_20261210/scripts/source_resolution_resources.py')
FROZEN_SHA = '2b66b5840a10ba0a7bb9136d67a6f96c9414d2d4d23c7c42d73498e3125b243d'
EXPIRY = '2026-12-11T20:00:00+00:00'
LIMIT = 512 * 1024
KIND = 'offline_nwm_version_bundle_preparation_authority_v1'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    p = Path(path)
    require(p.is_absolute() and p.is_file() and not p.is_symlink()
        and p.stat().st_size <= 2 * 1024**2, 'Bounded absolute regular evidence required')
    raw = p.read_bytes()
    require(len(raw) <= 2 * 1024**2, 'Evidence grew beyond bound')
    return dict(path=str(p.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def shared():
    require(identity(FROZEN)['sha256'] == FROZEN_SHA, 'Frozen shared resource helper changed')
    spec = importlib.util.spec_from_file_location('_frozen_nwm_version_resources', FROZEN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def usage(path):
    return shared().measure(path)['logical_bytes']


def validate(authority, stamp, sources):
    require(authority['kind'] == KIND and authority['root_review_approved'] is True
        and authority['expires_utc'] == EXPIRY and stamp.tzinfo is not None
        and stamp < datetime.fromisoformat(EXPIRY), 'Exact unexpired offline authority required')
    require(authority['maximum_new_packet_bytes'] == dict(evidence=LIMIT, control=LIMIT)
        and authority['evidence_output_root'] == str(EVIDENCE)
        and authority['control_output_root'] == str(CONTROL)
        and authority['scientific_requests_authorized'] == 0
        and authority['new_provider_messages_authorized'] == 0
        and authority['full_history_acquisition_authorized'] is False
        and authority['fitting_authorized'] is False
        and authority['additional_ancillary_allowance_bytes'] == 0,
        'Offline preparation scope was widened')
    require(authority['sources'] == sources and len(sources) >= 3
        and len({r['path'] for r in sources}) == len(sources), 'Source closure differs')


def guard(incoming=0, *, packet='control'):
    require(type(incoming) is int and incoming >= 0 and packet in ('evidence', 'control'),
        'Finite offline packet reservation required')
    require(AUTHORITY.is_file() and not AUTHORITY.is_symlink()
        and AUTHORITY.stat().st_size <= 16384, 'Reviewed offline authority required')
    authority = json.loads(AUTHORITY.read_bytes())
    refs = authority['sources']
    checked = [identity(r['path']) for r in refs]
    validate(authority, datetime.now(timezone.utc), checked)
    require(identity(Path(__file__).resolve()) in checked
        and identity(FROZEN) == authority['inherited_source']
        and identity(ROOT / 'resource.authorization.json') == authority['inherited_authority']
        and identity(authority['plan']['path']) == authority['plan'], 'Phase/source ancestry differs')
    current = {name:usage(path) for name,path in (('evidence', EVIDENCE), ('control', CONTROL))}
    require(all(n <= LIMIT for n in current.values()) and current[packet] + incoming <= LIMIT,
        'Offline suballocation exceeded')
    return dict(status='ALLOW', packet=packet, incoming=incoming, current=current,
        additional_ancillary_allowance_bytes=0,
        inherited=shared().guard(incoming, packet=packet), scientific_requests_authorized=0,
        full_history_acquisition_authorized=False, model_fits_started=0)


def packet_lock():
    return shared().packet_lock()


def save(path, value, *, packet='control'):
    p = Path(path); prefix = EVIDENCE if packet == 'evidence' else CONTROL
    require(packet in ('evidence', 'control') and p.is_absolute() and prefix in p.parents
        and p == p.resolve() and not p.is_symlink(), 'Output outside exclusive offline suballocation')
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    require(len(raw) <= 256 * 1024, 'Compact offline report required')
    guard(len(raw), packet=packet)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return identity(p)
