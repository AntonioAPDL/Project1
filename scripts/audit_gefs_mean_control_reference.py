#!/usr/bin/env python3
"""Offline mean/control reference, inventory and storage observation.

Reuses the existing dated storage auditor. No downloads, model checks,
controller locks, ledger writes, retention-policy changes or source adoption.
The only output is an exclusively created report at a new path.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import audit_weather_storage_20261209 as storage

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
PILOT = BASE/'gefs_prior_cycle_preparation_20261207_r01'
CAMPAIGN = BASE/'gefs_remaining_origins_20261208_r01'
CONTROLLER = BASE/'gefs_partial_index_inventory_20261209_r01/controller_status.json'
LEADS = tuple(range(54, 721, 6))
VARIABLES = ('APCP', 'SOILW')


def checked(ref):
    value = storage.handoff.identity(ref['path'])
    storage.require(value == ref, 'retained_reference_identity_changed')
    return Path(ref['path'])


def required_keys(issue):
    day = issue.replace('-', '')
    return [f'gefs.{day}/00/atmos/pgrb2ap5/{member}.t00z.pgrb2a.0p50.f{lead:03d}{suffix}'
            for member in ('geavg', 'gec00') for lead in LEADS for suffix in ('', '.idx')]


def catalogue_origin(path):
    inventory, ref = storage.bound_json(path)
    origin, issue = inventory['study_origin'], inventory['weather_issue_date']
    storage.require(issue == storage.prior.prior.weather_issue(origin), 'inventory_issue_mismatch')
    needed = set(required_keys(issue)); selected = {}; page_refs = []
    for page in inventory['pages']:
        raw = checked(page['identity']).read_bytes()
        tree = ET.fromstring(raw)
        for cell in tree.findall('{*}Contents'):
            key = cell.findtext('{*}Key')
            if key not in needed:
                continue
            storage.require(key not in selected, 'duplicate_required_object_in_raw_listing')
            size = int(cell.findtext('{*}Size'))
            stamp = cell.findtext('{*}LastModified')
            modified = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
            storage.require(size > 0 and modified.tzinfo is not None and bool(cell.findtext('{*}ETag')),
                            'invalid_required_object_metadata')
            selected[key] = {'size': size, 'etag': cell.findtext('{*}ETag'), 'last_modified': stamp}
        page_refs.append(page['identity'])
    cutoff = datetime.fromisoformat(origin+'T23:59:00+00:00')
    missing = sorted(needed-set(selected))
    late = sorted(key for key, obj in selected.items()
                  if datetime.fromisoformat(obj['last_modified'].replace('Z', '+00:00')) > cutoff)
    # Existing member-zero inventory and raw XML must agree; mean entries were
    # not selected into the previous 31-member extracted inventory.
    for key, obj in selected.items():
        if '/gec00.' in key:
            storage.require(inventory['objects'].get(key) == obj, 'raw_control_and_existing_inventory_differ')
    return {'origin': origin, 'weather_issue_date': issue, 'inventory': ref,
        'raw_xml_pages': page_refs, 'required_entries': len(needed),
        'present_entries': len(selected), 'missing_keys': missing, 'after_cutoff_keys': late,
        'objects': selected, 'native_fields_qualified': False,
        'first_publication_proven': False, 'source_adopted': False}


def pilot_reference(root):
    root = Path(root)
    receipt, receipt_ref = storage.bound_json(root/'pilot/receipt.json')
    storage.require(receipt['kind'] == 'gefs_prior_cycle_complete_path_pilot'
        and receipt['status'] == 'complete' and receipt['study_origin'] == '2021-01-23'
        and receipt['weather_issue_date'] == '2021-01-22'
        and receipt['complete_28_day_path'] is True and receipt['all31_means_qualified'] is True
        and receipt['completed_tasks'] == 3472 and receipt['native_rows'] == 6944,
        'complete_original_pilot_required')
    for key in ('native_points', 'daily_members', 'daily_means', 'inventory'):
        checked(receipt[key])
    freeze, freeze_ref = storage.bound_json(root/'source_freeze.json')
    for row in freeze['sources']:
        checked(row['executed_source']); checked(row['retained_source'])
    with checked(receipt['native_points']).open(newline='') as handle:
        rows = list(csv.DictReader(handle))
    expected = {(member, variable, lead) for member in range(31) for variable in VARIABLES for lead in LEADS}
    keys = [(int(row['member']), row['short_name'], int(row['lead_hours'])) for row in rows]
    storage.require(len(keys) == len(set(keys)) == len(expected) and set(keys) == expected,
                    'original_native_point_coverage_changed')
    total = 0; control = 0; by_field = Counter(); unique = set()
    for row in rows:
        path = Path(row['retained_message_path'])
        ref = {'path': str(path), 'bytes': int(row['message_bytes']), 'sha256': row['message_sha256']}
        checked(ref)
        storage.require(str(path) not in unique and ref['bytes'] == int(row['byte_end'])-int(row['byte_start'])+1,
                        'duplicate_or_mis_sized_native_message')
        unique.add(str(path)); total += ref['bytes']; by_field[row['short_name']] += ref['bytes']
        if row['member'] == '0':
            control += ref['bytes']
    native_dir = root/'pilot/native_messages'
    storage.require({str(p) for p in native_dir.glob('*.grib')} == unique,
                    'native_message_directory_differs_from_reference_table')
    return {'receipt': receipt_ref, 'source_freeze': freeze_ref,
        'source_records': freeze['sources'], 'native_points': receipt['native_points'],
        'daily_members': receipt['daily_members'], 'daily_means': receipt['daily_means'],
        'inventory': receipt['inventory'], 'native_message_directory': str(native_dir),
        'native_messages_rehashed': len(unique), 'native_selected_body_bytes': total,
        'native_selected_body_bytes_by_field': dict(by_field),
        'control_native_messages': 224, 'control_selected_body_bytes': control,
        'point_and_daily_reference_files_changed': False,
        'reference_is_original_complete31_candidate_not_adopted_model_inputs': True}


def representation_counts(reference):
    full_fields = 31*len(LEADS)*2
    candidate_fields = 2*len(LEADS)*2
    mean_limit = len(LEADS)*2*storage.prior.daily.MESSAGE_LIMIT
    bound = reference['control_selected_body_bytes']+mean_limit
    return {'original_member_paths': 31, 'conditional_candidate_object_paths': 2,
        'original_native_fields': full_fields, 'conditional_candidate_native_fields': candidate_fields,
        'field_and_object_count_reduction_fraction': 1-candidate_fields/full_fields,
        'conditional_mean_new_index_reads_for_original_pilot': len(LEADS),
        'conditional_mean_new_native_fields_for_original_pilot': len(LEADS)*2,
        'control_is_already_retained_for_original_pilot': True,
        'provider_mean_selected_body_bytes': None,
        'conditional_provider_mean_body_upper_bound_at_existing_field_cap': mean_limit,
        'conditional_candidate_native_body_upper_bound_with_measured_control': bound,
        'conditional_native_body_saving_lower_bound': reference['native_selected_body_bytes']-bound,
        'bound_applies_only_if_every_required_mean_message_passes_existing_field_cap': True,
        'mean_participation_precision_and_numerical_equivalence_not_established': True,
        'index_receipt_retention_and_scratch_costs_excluded': True,
        'all51_byte_saving_estimate': None, 'retention_policy_adopted': False}


def observe(pilot_root, campaign, controller, retention_roots):
    started = storage.utc_now(); before = storage.filesystem(campaign)
    pilot = pilot_reference(pilot_root)
    paths = sorted((Path(pilot_root)/'inventory').glob('origin=*.json'))
    expected = list(storage.handoff.gate.ORIGINS)
    storage.require([p.name.removeprefix('origin=').removesuffix('.json') for p in paths] == expected,
                    'frozen51_inventory_calendar_changed')
    catalogue = [catalogue_origin(path) for path in paths]
    controller_value, controller_ref = storage.bound_json(controller)
    cfg, cfg_ref = storage.bound_json(Path(campaign)/'sources/gefs_remaining_origins_20261208.json')
    plans = storage.index_plan_measurements(campaign, cfg)
    footprint = storage.retained(retention_roots)
    after = storage.filesystem(campaign)
    storage.require(all(row['device'] == before['device'] for row in footprint['roots']),
                    'separate_filesystem_requires_separate_capacity_check')
    return {'kind': 'gefs_mean_control_offline_reference_and_storage', 'schema_version': 1,
        'started_at_utc': started, 'finished_at_utc': storage.utc_now(),
        'pilot_reference': pilot, 'catalogue': catalogue,
        'raw_xml_pages_rehashed': sum(len(row['raw_xml_pages']) for row in catalogue),
        'required_metadata_entries': sum(row['required_entries'] for row in catalogue),
        'missing_entries': sum(len(row['missing_keys']) for row in catalogue),
        'after_cutoff_entries': sum(len(row['after_cutoff_keys']) for row in catalogue),
        'conditional_representation_counts': representation_counts(pilot),
        'filesystem_before': before, 'filesystem_after': after,
        'available_bytes_conservative_snapshot': min(before['available_to_this_user_bytes'],
                                                     after['available_to_this_user_bytes']),
        'retention_measurement': footprint, 'complete_index_plans_at_observation': plans,
        'campaign_configuration': cfg_ref,
        'dated_controller_observation': {'identity_at_read': controller_ref,
            'content_at_read': controller_value, 'ongoing_controller_is_not_an_immutable_dependency': True,
            'not_an_enduring_live_health_claim': True},
        'progress_readings_are_separately_dated_not_atomic': True,
        'actions': {'network_requests': 0, 'model_checks': 0, 'controller_locks_taken': 0,
            'collector_changed': False, 'source_adopted': False, 'retention_policy_changed': False},
        'script_identity': storage.handoff.identity(Path(__file__)),
        'storage_helper_identity': storage.handoff.identity(Path(storage.__file__))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot-root', type=Path, default=PILOT)
    parser.add_argument('--campaign', type=Path, default=CAMPAIGN)
    parser.add_argument('--controller', type=Path, default=CONTROLLER)
    parser.add_argument('--retention-root', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    value = observe(args.pilot_root, args.campaign, args.controller, args.retention_root)
    storage.write_new_report(args.output, value)
    print(json.dumps({'output': storage.handoff.identity(args.output),
        'raw_xml_pages_rehashed': value['raw_xml_pages_rehashed'],
        'required_metadata_entries': value['required_metadata_entries'],
        'missing_entries': value['missing_entries'], 'after_cutoff_entries': value['after_cutoff_entries']},
        sort_keys=True))


if __name__ == '__main__':
    main()
