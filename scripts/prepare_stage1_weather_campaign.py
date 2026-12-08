#!/usr/bin/env python3
"""Reproduce the finite Stage 1 initial manifests; no network or model fits."""
import argparse
import hashlib
import json
from pathlib import Path

import stage1_era5_weather as era
import stage1_gefs_overlap as gefs
import stage1_weather_evidence as evidence
from stage1_weather_capture import LIMITS


def make_initial(prior):
    inventory = prior / 'era5_inventory/analysis_final_r01/inventory.json'
    raw = inventory.read_bytes()
    files, tasks = era.phase_metadata_tasks(json.loads(raw))
    tasks += evidence.cfs_metadata_tasks()
    tasks += [
        {'id': 'ecmwf_historical_time_steps', 'url': era.TIME_SOURCE,
         'max_body_bytes': 1500000, 'expected_status': 200, 'category': 'metadata',
         'role': 'historical_hourly_mean_rate_definition'},
        {'id': 'ecmwf_march2021_data_description',
         'url': 'https://confluence.ecmwf.int/pages/viewpage.action?pageId=216495524',
         'max_body_bytes': 2000000, 'expected_status': 200, 'category': 'metadata',
         'role': 'historical_era5_streams_and_availability'}]
    manifest = {'kind': 'stage1_finite_initial_metadata',
                'inventory': {'path': str(inventory.resolve()), 'sha256': hashlib.sha256(raw).hexdigest()},
                'tasks': tasks}
    return files, manifest


def immutable(path, value):
    if path.exists():
        if json.loads(path.read_text()) != value:
            raise ValueError('Existing campaign manifest differs: ' + str(path))
        return
    path.write_text(json.dumps(value, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prior-runtime', type=Path, required=True)
    parser.add_argument('--runtime', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    files, manifest = make_initial(args.prior_runtime.resolve())
    if args.write:
        if not args.runtime:
            parser.error('--runtime is required for --write')
        root = args.runtime.resolve()
        if not any(p.endswith('_runtime') for p in root.parts[:-1]):
            raise ValueError('Preparation requires a separate runtime area')
        root.mkdir(parents=True, exist_ok=True)
        immutable(root / 'era_files.json', files)
        immutable(root / 'initial_metadata_manifest.json', manifest)
    print(json.dumps({'kind': 'stage1_weather_campaign_plan', 'limits': LIMITS,
        'era5_parent_files': len(files), 'initial_metadata_requests': len(manifest['tasks']),
        'gefs': gefs.plan(), 'network_requests': 0, 'model_fits_started': 0,
        'source_recipe_adopted': False}, indent=2))


if __name__ == '__main__':
    main()
