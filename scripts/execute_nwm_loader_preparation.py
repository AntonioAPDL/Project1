#!/usr/bin/env python3
"""Single-use offline execution within the existing source-evidence allocation."""
from datetime import datetime, timedelta, timezone
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import subprocess
import sys

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE / 'source_evidence_resolution_20261210_r01'
CONTROL = ROOT / 'control/nwm_loader_release_r01'
EVIDENCE = ROOT / 'evidence/nwm_loader_r01'
AUTHORITY = CONTROL / 'authorization.r01.json'
REPO = Path(__file__).resolve().parents[1]
FROZEN = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/source_evidence_resolution_20261210/scripts/source_resolution_resources.py')
FROZEN_SHA = '2b66b5840a10ba0a7bb9136d67a6f96c9414d2d4d23c7c42d73498e3125b243d'
EXPIRY = '2026-12-11T20:00:00+00:00'
LIMIT = 512 * 1024
KIND = 'offline_nwm_loader_preparation_authority_v1'
INPUTS = dict(inventory=BASE / 'qualified_input_preparation_20261210_r01/release/shared_history_acquisition_inventory.r01.json',
    contract=ROOT / 'control/nwm_version_preparation_r01/first_origin_dependency_contract.r01.json',
    source_view=ROOT / 'evidence/source_evidence_view.r02.json',
    nldas_month=BASE / 'source_shared_release_20261210_r01/history/giovanni_month_r01/receipt.json',
    nldas_month_replay=BASE / 'source_shared_release_20261210_r01/history/giovanni_month_r01/independent_replay.json',
    gauge_summary=BASE / 'physical_input_readiness_20261210_r01/gauge/receipt.json',
    gefs_future_summary=BASE / 'physical_input_readiness_20261210_r01/control/gefs_forecast51.verification.json',
    gefs_failed_ancestor=BASE / 'weather_inputs_completion_20261209_r01/future_mean/receipt.json',
    gefs_first_completion=BASE / 'weather_input_recovery_20261209_r01/future_mean/origin=2021-01-23/completion.json',
    gefs_first_validation=BASE / 'weather_input_recovery_20261209_r01/shared_mean_weather/continued_summaries/origin=2021-01-23/validation_receipt.json',
    nwm_metadata=ROOT / 'nwm/metadata_r01/receipt.json',
    nwm_native=ROOT / 'nwm/native_r01/receipt.json',
    glofas_forecasts=BASE / 'origin_input_bundles_20261206_r01/evidence/glofas_native_provenance/receipt.json',
    older_31member_bridge=BASE / 'cfs_source_decision_20261208_r01/history_bridge_r03/qualification.json')
SOURCE_PATHS = (
    'scripts/execute_nwm_loader_preparation.py',
    'scripts/prepare_nwm_targeted_evidence_packet.py', 'scripts/price_first_qualified_bundle.py',
    'scripts/check_qualified_origin_inputs_v2.R', 'R/calibration/qualified_origin_inputs_v2.R',
    'R/calibration/qualified_origin_inputs.R', 'R/calibration/shared_inputs_v2.R',
    'R/calibration/shared_product_forecasts_v2.R', 'R/calibration/shared_model_inputs.R',
    'R/calibration/input_contract.R', 'R/calibration/feature_preflight.R',
    'R/unified/covariate_state_spec.R',
    'R/model_audit/shared_consumer_fixture.R', 'R/model_audit/no_fit_origin_fixture.R',
    'R/calibration/shared_gaussian_consumer.R',
    'config/nwm_version_primary_observations_20261210.json',
    'config/calibration_input_preparation_20261207.json',
    'config/weather_feature_dependency_envelope_20261209.json')
PLAN = REPO / 'docs/model_audit/nwm_loader_release_preparation_plan_20261210.md'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    p = Path(path)
    require(p.is_absolute() and p == p.resolve() and p.is_file() and not p.is_symlink(),
            'Canonical regular evidence required')
    before = p.stat(); require(before.st_size <= 2 * 1024**2, 'Evidence exceeds finite bound')
    raw = p.read_bytes(); after = p.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'Evidence changed during read')
    return dict(path=str(p), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def shared():
    require(identity(FROZEN)['sha256'] == FROZEN_SHA, 'Frozen resource helper changed')
    return load_module('_loader_preparation_frozen_resources', FROZEN)


def sources():
    return [identity(REPO / p) for p in SOURCE_PATHS]


def input_refs():
    return {key: identity(path) for key, path in INPUTS.items()}


def make_authority():
    return dict(kind=KIND, root_review_approved=True, expires_utc=EXPIRY,
        created_utc=datetime.now(timezone.utc).isoformat(), sources=sources(), inputs=input_refs(),
        plan=identity(PLAN), inherited_source=identity(FROZEN),
        inherited_authority=identity(ROOT / 'resource.authorization.json'),
        output_roots=dict(control=str(CONTROL), evidence=str(EVIDENCE)),
        suballocation_bytes=dict(control=LIMIT, evidence=LIMIT),
        additional_ancillary_allowance_bytes=0, scientific_HTTP_requests=0,
        new_provider_messages=0, full_history_acquisition_authorized=False,
        fitting_authorized=False, real_origin_mappings_authorized=0,
        maximum_R_child_seconds=180, maximum_R_child_address_space=2 * 1024**3,
        maximum_R_child_file_bytes=128 * 1024)


def validate(authority, source_refs, inputs, stamp):
    require(authority['kind'] == KIND and authority['root_review_approved'] is True
        and authority['expires_utc'] == EXPIRY and stamp.tzinfo is not None
        and stamp < datetime.fromisoformat(EXPIRY), 'Exact unexpired offline authority required')
    require(authority['sources'] == source_refs and len(source_refs) == len(SOURCE_PATHS)
        and len({x['path'] for x in source_refs}) == len(source_refs)
        and authority['inputs'] == inputs and set(inputs) == set(INPUTS), 'Source/input closure differs')
    require(authority['output_roots'] == dict(control=str(CONTROL), evidence=str(EVIDENCE))
        and authority['suballocation_bytes'] == dict(control=LIMIT, evidence=LIMIT)
        and authority['additional_ancillary_allowance_bytes'] == 0
        and type(authority['scientific_HTTP_requests']) is int and authority['scientific_HTTP_requests'] == 0
        and type(authority['new_provider_messages']) is int and authority['new_provider_messages'] == 0
        and authority['full_history_acquisition_authorized'] is False
        and authority['fitting_authorized'] is False
        and type(authority['real_origin_mappings_authorized']) is int and authority['real_origin_mappings_authorized'] == 0
        and authority['maximum_R_child_seconds'] == 180
        and authority['maximum_R_child_address_space'] == 2 * 1024**3
        and authority['maximum_R_child_file_bytes'] == 128 * 1024, 'Offline scope or limits widened')


def guard(incoming=0, packet='control'):
    require(type(incoming) is int and incoming >= 0 and packet in ('control', 'evidence'), 'Finite admission required')
    identity(AUTHORITY); require(AUTHORITY.stat().st_size <= 16384, 'Authority too large')
    a = json.loads(AUTHORITY.read_bytes())
    validate(a, sources(), input_refs(), datetime.now(timezone.utc))
    require(a['plan'] == identity(PLAN) and a['inherited_source'] == identity(FROZEN)
        and a['inherited_authority'] == identity(ROOT / 'resource.authorization.json'), 'Ancestry changed')
    r = shared(); usage = {key:r.measure(path)['logical_bytes'] for key,path in
                          (('control', CONTROL), ('evidence', EVIDENCE))}
    require(all(n <= LIMIT for n in usage.values()) and usage[packet] + incoming <= LIMIT, 'Suballocation exceeded')
    return r.guard(incoming, packet=packet)


def save(path, value, packet='control'):
    p = Path(path); parent = CONTROL if packet == 'control' else EVIDENCE
    require(packet in ('control', 'evidence') and p.is_absolute() and p == p.resolve()
        and parent in p.parents and not p.is_symlink(), 'Output outside admitted subdirectory')
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    require(len(raw) <= (16384 if p.name == 'execution.r01.json' else 256 * 1024), 'Compact output required')
    guard(len(raw), packet)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return identity(p)


def child_limits():
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (128 * 1024, 128 * 1024))


def require_child_window(stamp):
    require(stamp.tzinfo is not None and stamp + timedelta(seconds=200) < datetime.fromisoformat(EXPIRY),
            'Insufficient inherited time for the bounded child and closeout')


def hold_closeout(value):
    """Only bookkeeping after a consumed admission; never admits further work."""
    path = CONTROL / 'execution.hold.r01.json'
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    require(len(raw) <= 16384 and path == path.resolve() and not path.is_symlink()
        and shared().measure(CONTROL)['logical_bytes'] + len(raw) <= LIMIT,
        'Pre-reserved compact failure-closeout allowance exceeded')
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return identity(path)


def execute():
    r = shared(); marker = CONTROL / 'execution.started.r01.json'
    with r.packet_lock():
        guard(288 * 1024)
        save(marker, dict(kind='offline_nwm_loader_preparation_started_v1',
            authority=identity(AUTHORITY), started_utc=datetime.now(timezone.utc).isoformat()))
    output = CONTROL / 'loader_fixture.r01.json'; log = CONTROL / 'loader_fixture.r01.log'
    stage = 'BUILD_PROPOSAL'; child_disposition = 'NOT_STARTED'; child_code = None
    try:
        # The shared lock is released before running any child or waiting for I/O.
        packet = load_module('_nwm_evidence_packet', REPO / SOURCE_PATHS[1]).build(INPUTS['inventory'], INPUTS['contract'])
        stage = 'BUILD_PRICING'
        price = load_module('_nwm_first_bundle_price', REPO / SOURCE_PATHS[2]).build(INPUTS['inventory'], INPUTS['contract'])
        stage = 'SAVE_PROPOSAL_AND_PRICING'
        with r.packet_lock():
            packet_ref = save(EVIDENCE / 'targeted_evidence_packet.r01.json', packet, 'evidence')
            price_ref = save(EVIDENCE / 'first_bundle_pricing.r01.json', price, 'evidence')
            # Two 128 KiB child files plus independent 16 KiB success/failure closeouts.
            guard(288 * 1024)
        stage = 'RUN_FIXTURE'
        require(not output.exists() and not log.exists(), 'Fresh child outputs required')
        require_child_window(datetime.now(timezone.utc))
        command = ['/usr/bin/Rscript', '--vanilla', str(REPO / 'scripts/check_qualified_origin_inputs_v2.R'),
                   'fixture', str(REPO), str(output), str(INPUTS['source_view'])]
        env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
        with log.open('xb') as stream:
            child_disposition = 'INVOCATION_ATTEMPTED'
            try:
                child = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, env=env, cwd=REPO,
                                       preexec_fn=child_limits, timeout=180, check=False)
                child_code = child.returncode; child_disposition = 'EXITED_AND_WAITED'
            except subprocess.TimeoutExpired:
                child_disposition = 'TIMEOUT_KILLED_AND_WAITED_BY_SUBPROCESS_RUN'
                raise
            stream.flush(); os.fsync(stream.fileno())
        require(child_code == 0, 'Bounded R child failed with return code ' + str(child_code))
        stage = 'VERIFY_FIXTURE'
        require(output.stat().st_size <= 128 * 1024 and log.stat().st_size <= 128 * 1024, 'Child file limit exceeded')
        result = json.loads(output.read_bytes())
        require(result.get('status') == 'PASS' and result.get('model_fits_started') == 0
            and result.get('real_origins_source_inspected') == 51
            and result.get('real_origins_accepted') == 0 and result.get('real_origin_mappings_run') == 0
            and result.get('network_requests') == 0 and result.get('fitting_authorized') is False,
            'Unexpected fixture execution scope')
        stage = 'SAVE_EXECUTION'
        with r.packet_lock():
            return save(CONTROL / 'execution.r01.json', dict(kind='offline_nwm_loader_preparation_execution_v1',
                status='PASS', completed_utc=datetime.now(timezone.utc).isoformat(), authority=identity(AUTHORITY),
                start_marker=identity(marker), evidence_packet=packet_ref, first_bundle_pricing=price_ref,
                loader_fixture=identity(output), loader_log=identity(log), command=command,
                child_disposition=child_disposition, child_return_code=child_code,
                maximum_child_address_space_bytes=2 * 1024**3, maximum_child_seconds=180,
                peak_child_rss_bytes=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024,
                model_fits_started=0, real_origin_mappings_run=0, accepted_origins=0,
                scientific_HTTP_requests=0, fitting_authorized=False))
    except Exception as exc:
        partials = [p for p in (EVIDENCE / 'targeted_evidence_packet.r01.json',
            EVIDENCE / 'first_bundle_pricing.r01.json', output, log, CONTROL / 'execution.r01.json')
            if p.is_file() and not p.is_symlink()]
        with r.packet_lock():
            return hold_closeout(dict(kind='offline_nwm_loader_preparation_failure_v1', status='HOLD',
                failed_stage=stage, error_type=type(exc).__name__, error_message=str(exc)[:500],
                start_marker=identity(marker), partial_artifacts=[identity(p) for p in partials],
                child_disposition=child_disposition, child_return_code=child_code,
                automatic_restart_permitted=False, new_work_authorized=False,
                model_fits_started=0, real_origin_mappings_run=0, accepted_origins=0,
                scientific_HTTP_requests=0, fitting_authorized=False,
                recorded_utc=datetime.now(timezone.utc).isoformat()))


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('mode', choices=('plan', 'execute'))
    args = p.parse_args(); print(json.dumps(make_authority() if args.mode == 'plan' else execute(), sort_keys=True))


if __name__ == '__main__': main()
