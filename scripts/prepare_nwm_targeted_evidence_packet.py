#!/usr/bin/env python3
"""Prepare a finite NWM evidence proposal offline; authorize no requests or data."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
PRIMARY = REPOSITORY/'config/nwm_version_primary_observations_20261210.json'
ORIGINS = REPOSITORY/'config/calibration_input_preparation_20261207.json'
BOUNDARY = '2022-06-02'
URL = ('https://storage.googleapis.com/national-water-model/nwm.20220602/'
       'medium_range_mem1/nwm.t12z.medium_range.channel_rt_1.f012.conus.nc')
ZARR = 'https://noaa-nwm-retrospective-2-1-zarr-pds.s3.amazonaws.com/chrtout.zarr/'
OUTPUT_LIMIT = 65536
BOUNDARY_LIMITS = dict(attempts=2, body_bytes=65536, header_bytes=32768,
    response_header_bytes=16384, block_bytes=65536, retained_bytes=262144,
    ram_bytes=256*1024**2, seconds=120, cleanup_seconds=20, workers=1)
FLAGS = dict(scientific_requests_authorized=0, scientific_requests_started=0,
    source_adopted=False, accepted_for_model_inputs=False,
    historical_publication_certified=False, complete_consumed_support=False,
    full_history_acquisition_authorized=False, fitting_authorized=False,
    model_fits_started=0, article_changed=False, provider_messages_sent=0)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _pairs(rows):
    value = {}
    for key, item in rows:
        require(key not in value, 'Duplicate JSON key')
        value[key] = item
    return value


def identity(path):
    path = Path(path)
    require(path.is_absolute() and path.is_file() and not path.is_symlink()
        and path == path.resolve(), 'Canonical regular input required')
    before = path.stat()
    require(before.st_size <= 2*1024**2, 'Finite metadata input required')
    raw = path.read_bytes(); after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
        (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'Input changed during read')
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def document(path):
    ref = identity(path)
    value = json.loads(Path(path).read_bytes(), object_pairs_hook=_pairs,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Nonfinite JSON: '+x)))
    require(identity(path) == ref and isinstance(value, dict), 'Named immutable document required')
    return value, ref


def checked(ref):
    require(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'}, 'Exact source identity required')
    value, actual = document(ref['path'])
    require(actual == ref, 'Source binding differs')
    return value


def boundary_proposal():
    """A price ceiling, not a capture authority or an observation."""
    return dict(kind='nwm_boundary_root_header_proposal_v1',
        status='PROSPECTIVE_SEPARATE_REVIEW_AND_ADMISSION_REQUIRED',
        origin=BOUNDARY, role='assessment', cycle_utc=12, member=1, lead_hours=12,
        expected_initialization_utc='2022-06-02T12:00:00+00:00',
        expected_valid_utc='2022-06-03T00:00:00+00:00',
        url=URL, source_generation=None, expected_native_model_version=None,
        object_size_bytes=None, question='Which native numerical version labels this exact test-reversion forecast parent?',
        target_fields=['NWM_version_number', 'code_version', 'model_configuration',
            'model_output_type', 'ensemble_member_number', 'model_initialization_time',
            'model_output_valid_time'],
        tasks=[dict(sequence=1, method='HEAD', url=URL, body_limit_bytes=0,
                    response_header_limit_bytes=16384, attempts=1),
               dict(sequence=2, method='GET', url_template=URL+'?generation={HEAD_generation}',
                    range='bytes=0-65535', body_limit_bytes=65536,
                    response_header_limit_bytes=16384, attempts=1,
                    conditions=['Successful reviewed HEAD generation and strong ETag',
                        'Parent length at least 65536 bytes', 'If-Match equals the HEAD ETag',
                        'HTTP206 and exact range, length, generation and ETag'])],
        limits=BOUNDARY_LIMITS,
        maximum_response_bytes=BOUNDARY_LIMITS['body_bytes']+BOUNDARY_LIMITS['header_bytes'],
        no_retry=True, no_redirect=True, no_whole_file_fallback=True,
        decode='Retained first-block HDF5 root attributes only; absent bytes cause HOLD without another request',
        feature_arrays_read=0, archive_scans=0, national_geometry_reads=0,
        charged_uncertainty_remains_spent=True,
        scope='One captured parent generation; not all origins, gauges, patches or original publication',
        **FLAGS)


def calendar_case(day):
    """Planning strata only; never return a native version."""
    if day < '2021-04-20': return 'before_announced_v21_transition'
    if day == BOUNDARY: return 'first_WCOSS2_test_reversion_boundary'
    if day < '2022-06-28': return 'between_announced_v21_and_final_WCOSS2_migration'
    return 'after_announced_final_WCOSS2_migration'


def build(inventory_path, dependency_contract_path):
    inventory, inventory_ref = document(inventory_path)
    contract, contract_ref = document(dependency_contract_path)
    require(inventory.get('kind') == 'shared_history_acquisition_cost_inventory_v1'
        and inventory.get('diagnostic_only') is True and inventory.get('source_adopted') is False
        and inventory.get('full_history_acquisition_authorized') is False,
        'Held retained acquisition inventory required')
    require(contract.get('kind') == 'first_origin_dependency_preparation_contract_v1'
        and contract.get('retained_inventory') == inventory_ref
        and all(contract.get(k) is v for k,v in dict(accepted_for_model_inputs=False,
            accepted_origin_manifest_created=False, source_adopted=False,
            full_history_acquisition_authorized=False, fitting_authorized=False).items())
        and contract.get('model_fits_started') == contract.get('real_origin_mappings_run') == 0,
        'Exact held dependency contract and inventory binding required')
    require(contract['all_origin_readiness']['registered_origins'] == 51
        and contract['all_origin_readiness']['accepted_origins'] == 0
        and contract['all_origin_readiness']['mappings_per_statistical_specification'] == 459,
        'Conditional 51-origin scope differs')
    primary, primary_ref = document(PRIMARY)
    require(primary.get('kind') == 'nwm_version_primary_documentary_observations_v1'
        and primary['inspection']['scientific_data_requests'] == 0
        and primary['interpretation']['source_adoption'] is False,
        'Scoped primary observations required')
    claims = {item['id']:item for item in primary['observations']}
    require(len(claims) == 4 and claims['nco_wcoss2_transition']['priority_native_header_boundary'] ==
        '2022-06-02T12:00:00Z' and claims['nco_wcoss2_transition']['final_migration_cycle_established_by_this_page'] is False,
        'Primary transition scope changed')
    observed = checked(contract['nwm_reach_review'])
    require(observed.get('kind') == 'nwm_cached_version_correspondence_audit_v1'
        and observed.get('native_version_observations') == {'2021-01-23':'2.0', '2022-12-25':'2.2'}
        and observed.get('accepted_for_model_inputs') is False
        and observed.get('whole_archive_attribution_certified') is False,
        'Actual two-parent native observation scope required')
    registry, registry_ref = document(ORIGINS)
    roles = {row['date']:row['role'] for row in registry['origins']}
    require(len(roles) == len(registry['origins']) == 51 and roles.get(BOUNDARY) == 'assessment',
        'Exact registered study calendar required')
    columns = inventory['origin_scope_columns']
    require(isinstance(columns, list) and len(columns) == len(set(columns)) == 8
        and set(columns) == {'origin', 'role', 'history_start', 'history_end', 'forecast_target_start',
            'forecast_target_end', 'nwm_complete_days', 'glofas_days'}
        and all(isinstance(row, list) and len(row) == 8 for row in inventory['origin_manifest_drafts']),
        'Exact inventory column and row shapes required')
    rows = [dict(zip(columns, row)) for row in inventory['origin_manifest_drafts']]
    require(len(rows) == 51 and {r['origin']:r['role'] for r in rows} == roles
        and all(r['history_start'] == '1993-01-01' and r['history_end'] == r['origin']
            and r['forecast_target_start'] == (date.fromisoformat(r['origin'])+timedelta(days=1)).isoformat()
            and r['forecast_target_end'] == (date.fromisoformat(r['origin'])+timedelta(days=28)).isoformat()
            for r in rows), 'Inventory calendar or roles differ')
    coverage = [dict(origin=day, role=role, planning_case=calendar_case(day),
                    native_version_observed=observed['native_version_observations'].get(day),
                    accepted_for_model_inputs=False) for day,role in sorted(roles.items())]
    result = dict(kind='nwm_targeted_next_evidence_packet_v1', diagnostic_only=True,
        source=identity(__file__), inputs=dict(inventory=inventory_ref, dependency_contract=contract_ref,
            primary_observations=primary_ref, registry=registry_ref,
            native_version_review=contract['nwm_reach_review']),
        boundary_capture_proposal=boundary_proposal(),
        coverage=dict(registered_origins=51, directly_observed_native_origins=2,
            remaining_unobserved_native_origins=49, origin_rows=coverage,
            planning_case_counts=dict(Counter(row['planning_case'] for row in coverage)),
            planning_cases_are_native_version_facts=False,
            cohort_evidence_policy=[
                'A provider statement must name the production/static cohort, applicable interval and relevant gauge/reach fields.',
                'Versioned retrospective/forecast correspondence must cover all consuming origins and historical fills explicitly.',
                'Boundary specimens can contradict a proposed chronology but cannot certify unsampled origins alone.',
                'The v2.2.0 parameter-continuity statement is documentary support, not all-patch or output-value identity.',
                'A qualified cohort record can cover many origins; 49 arbitrary header downloads are not a prerequisite.']),
        v20_target_association=dict(status='NO_QUALIFIED_SMALL_NATIVE_TARGET_ENDPOINT',
            study_site_id='11160500', candidate_feature_ids=[17682474,17684066],
            required_native_fields=['link','gages','lat','lon','to'],
            known_parameter_filename='DOMAIN/RouteLink_NHDPLUS.nc', exact_url=None,
            response_upper_bound_bytes=None, incremental_attempts=None,
            national_archive_rejected_as_initial_probe=True,
            reasons=['The v2.1.6 crosswalk cannot by itself certify the v2.0 network.',
                'The v2.0 USGS subset identifies model features/outlet locations; its release did not review gauge relationships.',
                'No native RouteLink target-specific service or small v2.0 gauge extract has been qualified.',
                'A full compressed national parameter archive is not priced as a two-row response.'],
            required_next='A version-bound local native extract or authoritative target/cohort correspondence record; then price its exact retrieval.'),
        deferred_v21_zarr_schema=dict(status='DEFERRED_NOT_NEEDED_FOR_BOUNDARY_AND_NOT_V20_EVIDENCE',
            metadata_url=ZARR+'.zmetadata', metadata_method='GET',
            proposed_metadata_body_cap_bytes=131072, proposed_metadata_header_cap_bytes=16384,
            conditional_chunk_size_url=ZARR+'gage_id/0', conditional_chunk_size_method='HEAD',
            proposed_chunk_head_body_cap_bytes=0, proposed_chunk_head_header_cap_bytes=16384,
            prospective_attempts=2, prospective_body_cap_bytes=131072,
            prospective_header_cap_bytes=32768,
            compressed_chunk_bytes=None, gauge_chunk_get_authorized=False,
            nominal_coordinate_uncompressed_bytes=41651070,
            limitation='Only if schema confirms this one-dimensional chunk key; no coordinate-array GET is included.'),
        targeted_primary_leads=[
            dict(url='https://www.usgs.gov/data/national-water-model-v20-retrospective-selected-nwis-gage-locations-1993-2018',
                 method='browser_primary_documentation', finding='Gauge relationships explicitly unreviewed; no scientific body acquired.'),
            dict(url='https://github.com/dblodgett-usgs/nwm_subset/blob/0f2e08e83f71e10475d2e9d675a2d22ecc06b3b2/nwm_v2/README.md',
                 method='connected_github_pinned_code', git_blob_sha='ac42b0306ef769199dd032f87dbee625e2b67fb3',
                 finding='Author workflow documents feature-coordinate extraction and NWIS subsetting, not a production RouteLink gauge certificate.'),
            dict(url='https://github.com/dblodgett-usgs/nwm_subset/blob/0f2e08e83f71e10475d2e9d675a2d22ecc06b3b2/R/subset_catchments_dap.R',
                 method='connected_github_pinned_code', git_blob_sha='459a052117a35ba5fbc20aedb71555533f4aaffb',
                 finding='The subsetter selects feature IDs from a COMID list and carries model latitude/longitude; no native gages field is copied.')],
        browser_transfer_bytes_measured=False, browser_transfer_bytes=None,
        selected_new_scientific_package=None,
        stop_rule='No broad search or acquisition from this proposal; review/admit a fresh exact boundary authority or retain HOLD.',
        **FLAGS)
    require(len(json.dumps(result, sort_keys=True, allow_nan=False).encode()) <= OUTPUT_LIMIT,
        'Compact proposal output exceeded')
    for ref in result['inputs'].values(): require(identity(ref['path']) == ref, 'Input changed before proposal return')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--dependency-contract', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.inventory, args.dependency_contract), sort_keys=True, allow_nan=False))


if __name__ == '__main__': main()
