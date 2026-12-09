#!/usr/bin/env python3
"""One frozen original-archive index request preserving the closed A42 history."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sys

SOURCE_NAMES = (
    'source_parent_recovery_capture.py', 'source_evidence_capture.py',
    'run_cfs_fixed_day_campaign.py', 'cfs_bounded_capture.py',
    'gdex_authenticated_metadata.py', 'gdex_cfs_subset_capture.py',
    'gdex_cfs_job_metadata.py', 'capture_gdex_cfs_outputs.py',
    'prepare_gdex_cfs_daily_gate.py', 'inspect_gdex_cfs_probe_outputs.py',
    'cfs_native_weather.py', 'cfs_fixed_spatial.py',
    'prepare_gdex_cfs_subset_probes.py', 'analyze_gdex_cfs_days.py',
    'replay_cfs_fixed_evidence.py',
)
PHASE = 'original_parent_archive_index'
BODY_CAP = 256 * 1024
FREE_RESERVE = 30 * 1024**3


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _bootstrap(runtime):
    folder = Path(runtime).resolve() / 'sources'
    rows = json.loads((folder.parent / 'source_freeze.json').read_bytes())
    require(Path(__file__).resolve().parent == folder, 'frozen_entrypoint_required')
    require(len(rows) == len(SOURCE_NAMES) + 1
            and {Path(row['path']).name for row in rows} == set(SOURCE_NAMES) | {'campaign.json'},
            'exact_original_parent_frozen_sources_required')
    for row in rows:
        path = Path(row['path']).resolve(); raw = path.read_bytes()
        require(path.parent == folder and len(raw) == row['bytes']
                and hashlib.sha256(raw).hexdigest() == row['sha256'], 'original_parent_source_changed')


if __name__ == '__main__' and '--execute' in sys.argv:
    try:
        _bootstrap(sys.argv[sys.argv.index('--runtime') + 1])
    except Exception:
        print(json.dumps({'complete': False, 'failure': 'original_parent_preimport_binding_refused'}))
        raise SystemExit(2)

import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access
import run_cfs_fixed_day_campaign as base
import source_evidence_capture as documentary


def scope(manifest_path, authorization_path):
    return capture.BoundedCapture._original_parent_scope(
        access.identity(authorization_path), access.identity(manifest_path))[1]


def prepare(runtime, manifest_path, authorization_path, parent):
    runtime = Path(runtime).resolve()
    require(not (runtime / 'sources').exists(), 'original_parent_already_prepared')
    manifest = scope(manifest_path, authorization_path)
    require(Path(parent).resolve() == Path(manifest['parent_runtime']).resolve(), 'exact_original_parent_runtime_required')
    for key in ('parent_state', 'parent_journal'):
        access.verify(manifest[key])
    require(shutil.disk_usage(Path(parent)).free >= FREE_RESERVE + BODY_CAP,
            'shared_30GiB_free_space_reserve_required')
    base.fork_preserved(parent, runtime, preserved_policy=capture.SOURCE_EVIDENCE_POLICY)
    collector = capture.BoundedCapture(runtime / 'capture', policy=capture.SOURCE_EVIDENCE_POLICY)
    before = collector.snapshot(); a = before['packages']['A']
    require(len(a['logical_keys']) == 42 and a['attempts'] + 1 <= capture.POLICY['A']['attempts']
            and a['charged_bytes'] + BODY_CAP <= capture.POLICY['A']['bytes']
            and capture.transport_key(manifest['tasks'][0]) not in before['requests'],
            'remaining_unattempted_original_archive_allowance_required')
    baseline = {key: before[key] for key in ('attempts', 'charged_bytes', 'observed_bytes')}
    collector.amend_original_parent_policy(
        expected_state=access.identity(runtime / 'capture/state.json'),
        expected_journal=access.identity(runtime / 'capture/journal.jsonl'),
        parent=access.identity(runtime / 'capture_fork.json'),
        authorization=access.identity(authorization_path), manifest=access.identity(manifest_path),
        reason='Inspect the literal original CFSR holdings link from retained C00765 for original-parent provenance; one bounded documentary GET only.')
    collector.register_manifest(PHASE, manifest['tasks'], policy='A')
    folder = runtime / 'sources'; folder.mkdir()
    for name in SOURCE_NAMES:
        shutil.copyfile(Path(__file__).resolve().parent / name, folder / name)
    campaign = {'kind': 'cfs_original_parent_frozen_campaign',
                'manifest': access.identity(manifest_path), 'authorization': access.identity(authorization_path),
                'fork': access.identity(runtime / 'capture_fork.json'), 'baseline': baseline,
                'deadline_utc': (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
                'source_adopted': False, 'model_fits_started': 0}
    access.immutable_json(folder / 'campaign.json', campaign)
    access.immutable_json(runtime / 'source_freeze.json',
                          [access.identity(path) for path in sorted(folder.iterdir())])
    return {'prepared': True, 'network_requests': 0, 'baseline_attempts': before['attempts'],
            'entrypoint': str(folder / Path(__file__).name)}


def verify(runtime):
    runtime = Path(runtime).resolve(); folder = runtime / 'sources'
    rows = access.read_json(runtime / 'source_freeze.json')
    require(len(rows) == len(SOURCE_NAMES) + 1
            and {Path(row['path']).name for row in rows} == set(SOURCE_NAMES) | {'campaign.json'},
            'exact_original_parent_frozen_sources_required')
    for row in rows:
        require(Path(row['path']).resolve().parent == folder, 'original_parent_frozen_path_changed')
        access.verify(row)
    campaign = access.read_json(folder / 'campaign.json')
    require(campaign.get('kind') == 'cfs_original_parent_frozen_campaign'
            and campaign.get('source_adopted') is False and campaign.get('model_fits_started') == 0,
            'original_parent_campaign_scope_changed')
    for key in ('manifest', 'authorization', 'fork'):
        access.verify(campaign[key])
    scope(campaign['manifest']['path'], campaign['authorization']['path'])
    return campaign


def execute(runtime):
    runtime = Path(runtime).resolve(); folder = runtime / 'sources'
    require(Path(__file__).resolve().parent == folder, 'frozen_entrypoint_required')
    for name in SOURCE_NAMES:
        module = sys.modules.get(Path(name).stem)
        if module is not None:
            require(Path(module.__file__).resolve().parent == folder, 'original_parent_dependency_not_frozen')
    with (runtime / 'campaign.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(not (runtime / 'capture_receipt.json').exists(), 'original_parent_capture_already_closed')
        campaign = verify(runtime)
        require(datetime.now(timezone.utc) <= datetime.fromisoformat(campaign['deadline_utc']),
                'original_parent_capture_deadline')
        collector = capture.BoundedCapture(runtime / 'capture', policy=capture.ORIGINAL_PARENT_POLICY)
        before = collector.snapshot()
        require(not before['active'] and not before['reserved_bytes']
                and all(before[key] == value for key, value in campaign['baseline'].items()),
                'original_parent_unattempted_stage_required_no_implicit_resume')
        require(shutil.disk_usage(runtime).free >= FREE_RESERVE + BODY_CAP,
                'shared_30GiB_free_space_reserve_required')
        manifest = scope(campaign['manifest']['path'], campaign['authorization']['path'])
        rows, complete = documentary.run_requests(collector, manifest)
        after = collector.snapshot()
        delta = {key: after[key] - before[key] for key in campaign['baseline']}
        require(delta['attempts'] <= 1 and delta['charged_bytes'] <= BODY_CAP,
                'original_parent_documentary_envelope_exceeded')
        result = {'kind': 'cfs_original_parent_recovery_capture', 'schema_version': 1,
                  'complete': complete, 'records': rows,
                  'campaign': access.identity(folder / 'campaign.json'),
                  'source_freeze': access.identity(runtime / 'source_freeze.json'),
                  'delta_resources': delta, 'cumulative_resources': collector.summary(),
                  'historical_eligibility': 'UNKNOWN', 'source_adopted': False,
                  'model_fits_started': 0, 'provider_messages_sent': 0, 'automatic_child_requests': False}
        access.immutable_json(runtime / 'capture_receipt.json', result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--prepare', action='store_true')
    action.add_argument('--execute', action='store_true')
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--authorization', type=Path)
    parser.add_argument('--parent', type=Path)
    args = parser.parse_args()
    if args.prepare:
        require(all((args.manifest, args.authorization, args.parent)), 'original_parent_prepare_inputs_required')
        result = prepare(args.runtime, args.manifest, args.authorization, args.parent)
    else:
        result = execute(args.runtime)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'complete': False, 'failure_category': type(error).__name__,
                          'source_adopted': False, 'model_fits_started': 0}))
        raise SystemExit(2)
