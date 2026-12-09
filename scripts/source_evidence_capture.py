#!/usr/bin/env python3
"""Two frozen original-archive evidence requests with inherited source history.

Preparation is offline. Explicit frozen execution fetches only the two named
records, stops at the first failure and never retries or follows redirects.
Successful transport establishes retained documentation, not source eligibility.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sys

URLS = (
    'https://www.ncei.noaa.gov/archive/atrac/export/2016-03-17T14-17-02.pdf?id=30189',
    'https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC00765',
)
PHASE = 'targeted_original_archive_evidence'
BODY_CAP = 1024**2
SHARED_FREE_RESERVE = 30 * 1024**3
SOURCE_NAMES = (
    'source_evidence_capture.py', 'run_cfs_fixed_day_campaign.py',
    'cfs_bounded_capture.py', 'gdex_authenticated_metadata.py',
    'gdex_cfs_subset_capture.py', 'gdex_cfs_job_metadata.py',
    'capture_gdex_cfs_outputs.py', 'prepare_gdex_cfs_daily_gate.py',
    'inspect_gdex_cfs_probe_outputs.py', 'cfs_native_weather.py',
    'cfs_fixed_spatial.py', 'prepare_gdex_cfs_subset_probes.py',
    'analyze_gdex_cfs_days.py', 'replay_cfs_fixed_evidence.py',
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _bootstrap(runtime):
    folder = Path(runtime).resolve() / 'sources'
    rows = json.loads((folder.parent / 'source_freeze.json').read_bytes())
    require(Path(__file__).resolve().parent == folder, 'frozen_entrypoint_required')
    require(len(rows) == len(SOURCE_NAMES) + 1
            and {Path(row['path']).name for row in rows} == set(SOURCE_NAMES) | {'campaign.json'},
            'exact_frozen_source_set_required')
    for row in rows:
        path = Path(row['path']).resolve(); raw = path.read_bytes()
        require(path.parent == folder and len(raw) == row['bytes']
                and hashlib.sha256(raw).hexdigest() == row['sha256'], 'preimport_source_identity_changed')


if __name__ == '__main__' and '--execute' in sys.argv:
    try:
        _bootstrap(sys.argv[sys.argv.index('--runtime') + 1])
    except Exception:
        print(json.dumps({'complete': False, 'failure': 'source_evidence_preimport_binding_refused'}))
        raise SystemExit(2)

import run_cfs_fixed_day_campaign as base
import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access


def tasks():
    return [{'id': name, 'method': 'GET', 'url': url, 'category': 'metadata',
             'metadata_only': True, 'expected_status': 200,
             'automatic_retries': 0,
             'headers': {'Accept-Encoding': 'identity'},
             'max_body_bytes': BODY_CAP, 'timeout_seconds': 30}
            for name, url in zip(('ncei_atrac_2016', 'ncei_cfsr_iso_C00765'), URLS)]


def make_manifest(discovery_path):
    discovery = access.read_json(discovery_path)
    require(discovery.get('kind') == 'weather_source_targeted_discovery'
            and discovery.get('query_count') == 4 and discovery.get('direct_body_requests_executed') == 0,
            'bounded_targeted_discovery_required')
    candidates = [row['url'] for row in discovery['results'] if row['disposition'] == 'PROPOSE_CAPTURE']
    require(candidates == list(URLS), 'exact_discovered_original_archive_records_required')
    return validate_manifest({
        'kind': 'cfs_targeted_source_evidence_manifest', 'schema_version': 1,
        'discovery': access.identity(discovery_path), 'tasks': tasks(),
        'maximum_new_requests': 2, 'maximum_new_body_bytes': 2 * BODY_CAP,
        'workers': 1, 'automatic_retries': 0, 'redirects_followed': False,
        'stop_on_first_failure': True, 'shared_free_space_reserve_bytes': SHARED_FREE_RESERVE,
        'historical_eligibility': 'UNKNOWN', 'source_adopted': False, 'model_fits_started': 0,
    })


def validate_manifest(manifest):
    expected = {'kind': 'cfs_targeted_source_evidence_manifest', 'schema_version': 1,
                'tasks': tasks(), 'maximum_new_requests': 2, 'maximum_new_body_bytes': 2 * BODY_CAP,
                'workers': 1, 'automatic_retries': 0, 'redirects_followed': False,
                'stop_on_first_failure': True, 'shared_free_space_reserve_bytes': SHARED_FREE_RESERVE,
                'historical_eligibility': 'UNKNOWN', 'source_adopted': False, 'model_fits_started': 0}
    require(set(manifest) == set(expected) | {'discovery'}
            and all(manifest.get(key) == value for key, value in expected.items()),
            'targeted_evidence_scope_or_limits_changed')
    access.verify(manifest['discovery'])
    discovery = access.read_json(manifest['discovery']['path'])
    require(discovery.get('kind') == 'weather_source_targeted_discovery'
            and discovery.get('query_count') == 4
            and [row['url'] for row in discovery['results'] if row['disposition'] == 'PROPOSE_CAPTURE'] == list(URLS),
            'targeted_discovery_binding_changed')
    return manifest


def validate_authorization(path):
    value = access.read_json(path)
    expected = {'kind': 'cfs_source_evidence_capture_authorization', 'scope_urls': list(URLS),
                'maximum_new_requests': 2, 'maximum_new_body_bytes': 2 * BODY_CAP,
                'old_A_logical_requests': 40, 'new_A_logical_requests': 42,
                'source_adopted': False, 'model_fits_started': 0}
    require(all(value.get(key) == item for key, item in expected.items()),
            'exact_targeted_capture_authorization_required')
    return value


def prepare(runtime, manifest_path, authorization_path, parent):
    runtime = Path(runtime).resolve()
    require(not (runtime / 'sources').exists(), 'source_evidence_already_prepared')
    manifest = validate_manifest(access.read_json(manifest_path))
    validate_authorization(authorization_path)
    base.fork_preserved(parent, runtime)
    collector = capture.BoundedCapture(runtime / 'capture', policy=base.POLICY)
    state = collector.snapshot()
    require(len(state['packages']['A']['logical_keys']) == 40
            and state['packages']['A']['attempts'] + 2 <= base.POLICY['A']['attempts']
            and state['packages']['A']['charged_bytes'] + 2 * BODY_CAP <= base.POLICY['A']['bytes'],
            'remaining_inherited_A_allowance_required')
    require(all(capture.transport_key(task) not in state['requests'] for task in manifest['tasks']),
            'two_new_unattempted_original_archive_records_required')
    require(shutil.disk_usage(runtime).free >= SHARED_FREE_RESERVE + 2 * BODY_CAP,
            'shared_30GiB_free_space_reserve_required')
    baseline = {key: state[key] for key in ('attempts', 'charged_bytes', 'observed_bytes')}
    collector.amend_source_evidence_policy(
        expected_state=access.identity(runtime / 'capture/state.json'),
        expected_journal=access.identity(runtime / 'capture/journal.jsonl'),
        parent=access.identity(runtime / 'capture_fork.json'),
        authorization=access.identity(authorization_path), manifest=access.identity(manifest_path),
        reason='Two named NCEI accession/lineage records discovered in bounded official-domain research; preserve all inherited costs and service closures.')
    collector.register_manifest(PHASE, manifest['tasks'], policy='A')
    folder = runtime / 'sources'; folder.mkdir()
    for name in SOURCE_NAMES:
        shutil.copyfile(Path(__file__).resolve().parent / name, folder / name)
    campaign = {'kind': 'cfs_targeted_source_evidence_frozen_campaign',
                'manifest': access.identity(manifest_path), 'authorization': access.identity(authorization_path),
                'fork': access.identity(runtime / 'capture_fork.json'), 'baseline': baseline,
                'deadline_utc': (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
                'source_adopted': False, 'model_fits_started': 0}
    access.immutable_json(folder / 'campaign.json', campaign)
    access.immutable_json(runtime / 'source_freeze.json',
                          [access.identity(path) for path in sorted(folder.iterdir())])
    return {'prepared': True, 'network_requests': 0, 'entrypoint': str(folder / Path(__file__).name),
            'baseline_attempts': state['attempts']}


def verify(runtime):
    runtime = Path(runtime).resolve(); folder = runtime / 'sources'
    rows = access.read_json(runtime / 'source_freeze.json')
    require(len(rows) == len(SOURCE_NAMES) + 1
            and {Path(row['path']).name for row in rows} == set(SOURCE_NAMES) | {'campaign.json'},
            'exact_frozen_source_set_required')
    for row in rows:
        require(Path(row['path']).resolve().parent == folder, 'frozen_path_changed')
        access.verify(row)
    campaign = access.read_json(folder / 'campaign.json')
    require(campaign.get('kind') == 'cfs_targeted_source_evidence_frozen_campaign'
            and campaign.get('source_adopted') is False and campaign.get('model_fits_started') == 0,
            'source_evidence_campaign_scope_changed')
    for key in ('manifest', 'authorization', 'fork'):
        access.verify(campaign[key])
    validate_manifest(access.read_json(campaign['manifest']['path']))
    validate_authorization(campaign['authorization']['path'])
    return campaign


def verify_loaded_modules(runtime):
    folder = Path(runtime).resolve() / 'sources'
    require(Path(__file__).resolve().parent == folder, 'frozen_entrypoint_required')
    for name in SOURCE_NAMES:
        module = sys.modules.get(Path(name).stem)
        if module is not None:
            require(Path(module.__file__).resolve().parent == folder, 'dependency_import_not_frozen')


def run_requests(collector, manifest):
    rows = []
    for task in manifest['tasks']:
        try:
            body, headers = collector.fetch(task)
            state = collector.snapshot()
            cache = state['requests'][capture.transport_key(task)]['cache']
            require(cache and cache['bytes'] == len(body) and cache['sha256'] == capture.sha(body),
                    'retained_response_binding_required')
            rows.append({'id': task['id'], 'url': task['url'], 'complete': True,
                         'body': {key: cache[key] for key in ('path', 'bytes', 'sha256')},
                         'headers': headers})
        except BaseException as exc:
            rows.append({'id': task['id'], 'url': task['url'], 'complete': False,
                         'failure_category': type(exc).__name__})
            return rows, False
    return rows, True


def execute(runtime):
    runtime = Path(runtime).resolve()
    verify_loaded_modules(runtime)
    with (runtime / 'campaign.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(not (runtime / 'capture_receipt.json').exists(), 'targeted_capture_already_closed')
        campaign = verify(runtime)
        require(datetime.now(timezone.utc) <= datetime.fromisoformat(campaign['deadline_utc']),
                'source_evidence_execution_deadline')
        collector = capture.BoundedCapture(runtime / 'capture', policy=capture.SOURCE_EVIDENCE_POLICY)
        before = collector.snapshot()
        require(not before['active'] and not before['reserved_bytes']
                and all(before[key] == value for key, value in campaign['baseline'].items()),
                'fresh_unattempted_campaign_required_no_implicit_resume')
        require(shutil.disk_usage(runtime).free >= SHARED_FREE_RESERVE + 2 * BODY_CAP,
                'shared_30GiB_free_space_reserve_required')
        manifest = access.read_json(campaign['manifest']['path'])
        rows, complete = run_requests(collector, manifest)
        after = collector.snapshot()
        delta = {key: after[key] - before[key] for key in campaign['baseline']}
        require(delta['attempts'] <= 2 and delta['charged_bytes'] <= 2 * BODY_CAP,
                'targeted_evidence_envelope_exceeded')
        result = {'kind': 'cfs_targeted_source_evidence_capture', 'schema_version': 1,
                  'complete': complete, 'records': rows, 'campaign': access.identity(runtime / 'sources/campaign.json'),
                  'source_freeze': access.identity(runtime / 'source_freeze.json'),
                  'delta_resources': delta, 'cumulative_resources': collector.summary(),
                  'historical_eligibility': 'UNKNOWN', 'source_adopted': False,
                  'model_fits_started': 0, 'provider_messages_sent': 0}
        access.immutable_json(runtime / 'capture_receipt.json', result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument('--make-manifest', type=Path, metavar='DISCOVERY')
    actions.add_argument('--prepare', action='store_true')
    actions.add_argument('--execute', action='store_true')
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--authorization', type=Path)
    parser.add_argument('--parent', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.make_manifest:
        require(args.output is not None and not args.output.exists(), 'fresh_manifest_output_required')
        value = make_manifest(args.make_manifest); access.immutable_json(args.output, value)
    elif args.prepare:
        require(all((args.manifest, args.authorization, args.parent)), 'prepare_inputs_required')
        value = prepare(args.runtime, args.manifest, args.authorization, args.parent)
    else:
        value = execute(args.runtime)
    print(json.dumps(value, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'complete': False, 'failure_category': type(error).__name__,
                          'source_adopted': False, 'model_fits_started': 0}))
        raise SystemExit(2)
