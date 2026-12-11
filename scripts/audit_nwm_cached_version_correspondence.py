#!/usr/bin/env python3
"""Offline version/reach evidence from already retained, finite NWM records.

No archive scan, array-wide coordinate scan, remote store, socket, national
geometry access or scientific adoption is implemented. Absent cached native
bytes fail through the frozen independent retained-block reader.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import re
import resource
import time

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE/'source_evidence_resolution_20261210_r01'
OLD_CHECKOUT = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/source_evidence_resolution_20261210')
READER = OLD_CHECKOUT/'scripts/replay_nwm_native_attribution.py'
READER_SHA = '419c138e7c6a75ba3c394071c6a5adfe2ddc62de65091c5b9b39019626e86165'
RESOURCES = Path(__file__).resolve().parent/'nwm_version_preparation_resources.py'
NATIVE = ROOT/'nwm/native_r01/receipt.json'
CROSSWALK = BASE/'source_shared_release_20261210_r01/control/nwm_crosswalk.qualification.r01.json'
REACH_ROOT = BASE/'common_input_release_20261209_r01/source_correspondence_20261209_r01'
OLD_PLAN = REACH_ROOT/'nwm_plan.r02.json'
GEOMETRY = REACH_ROOT/'nwm_final.r02/nwm_audit.r01.json'
OUTPUT = ROOT/'evidence/nwm_version_r01/cached_version_correspondence.r01.json'
STARTED = ROOT/'control/nwm_version_preparation_r01/cached_version.started.r01.json'
LIMITS = dict(maximum_report_bytes=65536, maximum_audit_content_read_bytes=16*1024**2,
              maximum_seconds=180, maximum_rss_bytes=256*1024**2, HTTP_requests=0,
              maximum_parents=2, maximum_native_datasets=32)
IDS = (17682474, 17684066)
FALSE_FLAGS = ('source_adopted', 'accepted_for_model_inputs', 'fitting_authorized',
               'article_changed', 'reference_results_modified',
               'whole_archive_attribution_certified', 'historical_publication_certified',
               'numerical_edition_qualified',
               'all_operational_patches_qualified', 'full_history_acquisition_authorized')


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Budget:
    def __init__(self, maximum=LIMITS['maximum_audit_content_read_bytes']):
        self.maximum = maximum
        self.used = 0

    def charge(self, count):
        require(type(count) is int and count >= 0 and self.used+count <= self.maximum,
                'Audit content-read bound exceeded')
        self.used += count


def read(path, budget=None, maximum=2*1024**2):
    p = Path(path)
    require(p.is_absolute() and p.is_file() and not p.is_symlink()
            and 0 <= p.stat().st_size <= maximum, 'Bounded regular source required')
    size = p.stat().st_size
    if budget is not None:
        budget.charge(size)
    raw = p.read_bytes()
    require(len(raw) == size, 'Source size changed during read')
    return raw


def identity(path, budget=None):
    raw = read(path, budget)
    return dict(path=str(Path(path).resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(ref, budget=None):
    raw = read(ref['path'], budget)
    require(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'],
            'Bound source identity differs')
    return raw


def load_module(path, sha, name):
    require(identity(path)['sha256'] == sha, 'Frozen offline dependency identity differs')
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_plan():
    old = json.loads(read(OLD_PLAN))
    refs = dict(native=identity(NATIVE), crosswalk=identity(CROSSWALK),
                prior_reach_plan=identity(OLD_PLAN), retained_geometry_report=identity(GEOMETRY))
    refs['retrospectives'] = old['retrospective_receipts']
    for ref in refs['retrospectives'].values():
        checked(ref)
    return dict(kind='nwm_cached_version_correspondence_plan_v1', source=identity(__file__),
                reader=identity(READER), resource_helper=identity(RESOURCES), evidence=refs,
                output=str(OUTPUT), limits=LIMITS, network_requests=0,
                source_adoption_authorized=False, fitting_authorized=False)


def scalar_text(value):
    import numpy as np
    a = np.asarray(value)
    require(a.size == 1, 'Scalar native metadata required')
    v = a.item()
    require(isinstance(v, (str, bytes)), 'Text native metadata required')
    text = v.decode('utf-8') if isinstance(v, bytes) else v
    require(0 < len(text.encode('utf-8')) <= 4096, 'Finite text native metadata required')
    return text


def native_utc(text):
    instant = datetime.fromisoformat(text.replace('_', 'T').replace('Z', '+00:00'))
    return instant.replace(tzinfo=timezone.utc) if instant.tzinfo is None else instant.astimezone(timezone.utc)


class CountingReader(io.RawIOBase):
    """Count in-memory HDF5 callback reads; delegate missing-byte refusal."""
    def __init__(self, reader, budget):
        self.reader = reader
        self.budget = budget

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.reader.tell()
    def seek(self, position, whence=0): return self.reader.seek(position, whence)

    def read(self, count=-1):
        remaining = self.reader.length-self.reader.tell()
        charge = remaining if count is None or count < 0 else min(count, remaining)
        self.budget.charge(charge)
        return self.reader.read(count)

    def readinto(self, target):
        data = self.read(len(target))
        target[:len(data)] = data
        return len(data)


def inspect_native(record, reader_type, budget):
    import h5py
    require(record['selected']['purpose'] == 'primary_consumed'
            and record['selected']['consumed_forecast_support'] is True,
            'Consumed primary selector required')
    selectors = {'primary_v20': '2021-01-23', 'primary_v21': '2022-12-25'}
    require(record['selected']['name'] in selectors
            and record['selected']['issue'] == selectors[record['selected']['name']],
            'Exact two prior primary selectors required')
    require(record['outcome'] == 'UNIQUE_EXACT_MATCH'
            and record['exact_match_feature_ids'] == [17684066],
            'Preserved sampled-attribution result differs')
    require(len(record['native_ranges']) <= 128, 'Finite retained range count required')
    # Frozen content() hashes and then rereads each retained range/header. This
    # deliberately conservative charge includes both reads before construction.
    for row in record['native_ranges']:
        budget.charge(2*(row['body']['bytes']+row['header']['bytes']))
    reader = CountingReader(reader_type(record), budget)
    with h5py.File(reader, 'r', rdcc_nbytes=2*1024**2) as h:
        names = list(h.keys())
        require(0 < len(names) <= LIMITS['maximum_native_datasets'],
                'Native dataset count exceeded')
        required = ('NWM_version_number', 'code_version', 'model_configuration',
                    'model_output_type', 'ensemble_member_number',
                    'model_initialization_time', 'model_output_valid_time')
        attrs = {name: scalar_text(h.attrs[name]) for name in required}
        require(re.fullmatch(r'v\d+\.\d+(?:\.\d+)?', attrs['NWM_version_number']) is not None,
                'Explicit native numerical version required')
        for name in ('TITLE', 'Conventions', 'station_dimension'):
            if name in h.attrs:
                attrs[name] = scalar_text(h.attrs[name])
        require(attrs['model_configuration'] == 'medium_range'
                and attrs['model_output_type'] == 'channel_rt'
                and attrs['ensemble_member_number'] == str(record['selected']['member']),
                'Native configuration/member differs from consumed record')
        init = native_utc(attrs['model_initialization_time'])
        valid = native_utc(attrs['model_output_valid_time'])
        require(init.isoformat() == record['reference_utc'] and valid.isoformat() == record['valid_utc'],
                'Native header time differs from retained comparison')
        feature = h['feature_id']
        require(feature.ndim == 1 and feature.dtype.kind in 'iu'
                and list(feature.shape) == record['feature_shape'], 'Native feature metadata differs')
        candidates = []
        for c in record['candidates']:
            index = c['feature_index']
            require(type(index) is int and 0 <= index < feature.shape[0]
                    and int(feature[index]) == c['feature_id'], 'Native candidate ID/index differs')
            candidates.append(dict(feature_id=c['feature_id'], feature_index=index,
                                   archived_scalar_match=c['exact_archive_match']))
        require(tuple(c['feature_id'] for c in candidates) == IDS, 'Both fixed candidate IDs required')
        coords = [name for name in ('latitude', 'longitude', 'lat', 'lon', 'gages', 'gage_id') if name in h]
        # Presence alone is metadata. This task does not request additional
        # coordinate/gauge chunks or turn a CRS label into point locations.
        feature_comment = scalar_text(feature.attrs['comment']) if 'comment' in feature.attrs else None
        crs = {}
        if 'crs' in h:
            for key in ('grid_mapping_name', 'spatial_ref', 'esri_pe_string'):
                if key in h['crs'].attrs:
                    crs[key] = scalar_text(h['crs'].attrs[key])
    nominal = 'v2.0' if record['selected']['name'] == 'primary_v20' else 'v2.1'
    return dict(selected=record['selected'], generation=record['generation'],
                native_attributes=attrs, selector_nominal_version=nominal,
                native_version_matches_selector_label=attrs['NWM_version_number'] == nominal,
                native_dataset_names=names, candidate_native_indices=candidates,
                feature_id_comment=feature_comment, native_crs_attributes=crs,
                optional_coordinate_or_gauge_datasets=coords,
                point_coordinates_established=False, gauge_mapping_established=False,
                complete_version_cohort_certified=False,
                conclusion_scope='ONLY_THIS_CAPTURED_PARENT_GENERATION_AND_TWO_NATIVE_IDS')


def retrospective_rows(plan, budget):
    result = []
    for version, ref in sorted(plan['evidence']['retrospectives'].items()):
        row = json.loads(checked(ref, budget))
        require(row['version'] == version and row['selected_feature_id'] == 17682474,
                'Retrospective receipt version or selected ID differs')
        coords = [row.get('selected_longitude'), row.get('selected_latitude')]
        finite = all(isinstance(v, (float, int)) and math.isfinite(v) for v in coords)
        result.append(dict(version=version, selected_feature_id=row['selected_feature_id'],
                    selected_feature_index=row['selected_feature_index'],
                    native_longitude_latitude=coords if finite else None,
                    extraction_created_utc=row['created_utc'],
                    data_target_interval=[row['start_date'], row['end_date']],
                    source_url=row.get('zarr_url'), evidence=ref,
                    native_coordinates_available=finite, historical_gauge_mapping_certified=False,
                    extraction_receipt_is_historical_publication_evidence=False,
                    extraction_receipt_is_forecast_static_edition_proof=False))
    require([r['version'] for r in result] == ['1.2', '2.0', '2.1', '3.0'],
            'Exact four retained retrospective receipts required')
    return result


def audit(plan, reader_type, budget=None):
    budget = budget or Budget()
    require(plan['limits'] == LIMITS and plan['network_requests'] == 0
            and plan['source_adoption_authorized'] is False and plan['fitting_authorized'] is False,
            'Plan scope differs')
    native = json.loads(checked(plan['evidence']['native'], budget))
    require(native['status'] == 'NATIVE_PAIRS_CAPTURED_SOURCE_HELD' and len(native['records']) == 2,
            'Closed pair comparison required')
    require(all(native[key] is False for key in ('source_adopted', 'accepted_for_model_inputs',
            'historical_publication_certified', 'fitting_authorized', 'article_changed')),
            'Prior scoped comparison was promoted')
    parents = [inspect_native(r, reader_type, budget) for r in native['records']]
    require([p['selected']['issue'] for p in parents] == ['2021-01-23', '2022-12-25'],
            'Exact two existing parent cohorts required')
    crosswalk = json.loads(checked(plan['evidence']['crosswalk'], budget))
    require(crosswalk['declared_resource_scope'] == 'published_v2.1.6_gauge_crosswalk'
            and crosswalk['all_operational_patches_qualified'] is False
            and crosswalk['v2_0_network_qualified'] is False, 'Scoped crosswalk evidence differs')
    rows = crosswalk['conus']['target_rows']
    require(rows['17682474']['usgs_site_code'] == '11160500'
            and rows['17684066']['usgs_site_code'] == '11161000', 'Scoped gauge associations differ')
    geometry = json.loads(checked(plan['evidence']['retained_geometry_report'], budget))
    require(geometry['scope'] == 'Retained v3 geometry and retained selection receipts; not historical v2.0/v2.1 network certification',
            'Retained geometry scope differs')
    retros = retrospective_rows(plan, budget)
    mismatches = [dict(issue=p['selected']['issue'], selector_label=p['selector_nominal_version'],
                      native_version=p['native_attributes']['NWM_version_number'])
                  for p in parents if not p['native_version_matches_selector_label']]
    return dict(kind='nwm_cached_version_correspondence_audit_v1',
        status='HOLD_NATIVE_VERSION_AND_GAUGE_CORRESPONDENCE_REQUIRE_QUALIFICATION',
        source=plan['source'], sources=plan['evidence'], reader=plan['reader'], limits=LIMITS,
        audit_content_read_charge_bytes=budget.used, network_requests=0, native_parents=parents,
        read_charge_scope='AUDIT_EVIDENCE_DOCUMENTS_AND_HDF5_CALLBACKS_EXCLUDES_CONTROL_SOURCE_CLOSURE_AND_RESOURCE_GUARDS',
        scalar_archive_scans=0, national_geometry_reads=0, remote_zarr_reads=0,
        native_version_observations={p['selected']['issue']: p['native_attributes']['NWM_version_number'].removeprefix('v')
                                     for p in parents},
        native_version_observation_scope='ONLY_TWO_CAPTURED_PARENT_HEADERS_NOT_ALL_ORIGIN_CHRONOLOGY',
        native_version_label_mismatches=mismatches,
        retained_retrospective_selection_receipts=retros,
        published_crosswalk=dict(declared_scope=crosswalk['declared_resource_scope'],
            native_version_lines=crosswalk['conus']['native_version_lines'],
            target_rows=rows, covers_v2_0_production=False, covers_v2_2_production=False,
            complete_network_topology_qualified=False),
        retained_v3_geometry=dict(scope=geometry['scope'], reaches=geometry['geometry']['reaches'],
            topology=geometry['geometry']['topology'], historical_static_mapping_certified=False),
        local_zarr_gauge_metadata_recovered=False,
        limitations=[
            'A native version attribute identifies this object, not every origin or historical publication.',
            'The published v2.1.6 station crosswalk does not itself certify v2.0 or v2.2 operational networks.',
            'Retrospective extraction receipts report selected native coordinates, not original operational static-file editions.',
            'The two forecast parents contain no native latitude/longitude or gauge datasets; their CRS is not a point location.',
            'The earlier retained v3 geometry cannot establish historical v2.x routing or upstream drainage areas.',
            'Local Zarr metadata absence is a scoped search result, not a claim that no archive has gauge metadata.',
            'Existing archive values, recipe labels and scientific acceptance are unchanged.'],
        next_evidence=[
            'Establish the actual NWM operational version chronology and its retrospective pairing for all origins.',
            'Qualify production-applicable gauge/static records for v2.0, v2.1 and the observed v2.2 parent.',
            'Then price an explicitly selected gauge-reach recovery; do not relabel the existing scalars.'],
        model_fits_started=0, **{key: False for key in FALSE_FLAGS})


def check_limits(started):
    require(time.monotonic()-started <= LIMITS['maximum_seconds'], 'Offline phase time exceeded')
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    require(rss <= LIMITS['maximum_rss_bytes'], 'Offline RSS ceiling exceeded')
    return rss


def execute(plan_path, authority_path):
    started = time.monotonic()
    plan_ref = identity(plan_path)
    plan = json.loads(checked(plan_ref))
    authority = json.loads(read(authority_path))
    require(authority['kind'] == 'nwm_cached_version_audit_authority_v1'
            and authority['root_review_approved'] is True and authority['plan'] == plan_ref
            and authority['source'] == identity(__file__) == plan['source']
            and authority['output'] == plan['output'] == str(OUTPUT)
            and authority['no_HTTP'] is True, 'Exact root execution authority required')
    require(plan == make_plan(), 'Exact fixed offline source plan required')
    shared = json.loads(checked(authority['shared_phase_authority']))
    require(shared['root_review_approved'] is True, 'Reviewed shared phase authority required')
    expiry = datetime.fromisoformat(authority['expires_utc'])
    require(expiry.tzinfo is not None and datetime.now(timezone.utc) < expiry
            <= datetime(2026, 12, 11, 20, tzinfo=timezone.utc), 'Authority expired or extends inherited expiry')
    require(plan['reader'] == identity(READER) and plan['reader']['sha256'] == READER_SHA
            and plan['resource_helper'] == identity(RESOURCES), 'Frozen dependency differs')
    require(not OUTPUT.exists() and not OUTPUT.is_symlink()
            and not STARTED.exists() and not STARTED.is_symlink(),
            'Single-use offline packet has already started')
    resources = load_module(RESOURCES, plan['resource_helper']['sha256'], '_cached_version_resources')
    reader = load_module(READER, READER_SHA, '_cached_version_frozen_reader')
    require(identity(resources.AUTHORITY) == authority['shared_phase_authority'],
            'Shared phase authority reference differs from admitted helper')
    with resources.packet_lock():
        resources.guard(LIMITS['maximum_report_bytes'], packet='evidence')
        check_limits(started)
        resources.save(STARTED, dict(kind='nwm_cached_version_execution_started_v1',
            plan=plan_ref, source=plan['source'], authority=identity(authority_path),
            started_utc=datetime.now(timezone.utc).isoformat(), no_HTTP=True,
            full_history_acquisition_authorized=False, fitting_authorized=False), packet='control')
        report = audit(plan, reader.RetainedReader)
        report.update(plan=plan_ref, authority=identity(authority_path),
            finished_utc=datetime.now(timezone.utc).isoformat(), peak_rss_bytes=check_limits(started),
            elapsed_seconds=time.monotonic()-started)
        require(datetime.now(timezone.utc) < expiry, 'Authority expired before offline report')
        raw = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
        require(len(raw) <= LIMITS['maximum_report_bytes'], 'Compact report bound exceeded')
        return resources.save(OUTPUT, report, packet='evidence')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--propose', action='store_true')
    parser.add_argument('--plan', type=Path)
    parser.add_argument('--authority', type=Path)
    args = parser.parse_args()
    if args.propose:
        print(json.dumps(make_plan(), indent=2, sort_keys=True, allow_nan=False))
    else:
        require(args.plan is not None and args.authority is not None, 'Plan and root authority required')
        print(json.dumps(execute(args.plan, args.authority), sort_keys=True))
