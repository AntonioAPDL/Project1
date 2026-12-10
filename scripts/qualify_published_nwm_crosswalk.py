#!/usr/bin/env python3
"""Offline qualification of the small published NWM gauge crosswalk.

Read the exact retained object in memory, without extracting archives to disk.
The result establishes the declared crosswalk's gauge associations. It does
not promote every operational patch, the scalar archive, an input release or
any model fit.
"""
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path

import audit_targeted_nwm_capture as audit
import shared_release_resources as resources

ROOT = resources.ROOT
CAPTURE = ROOT/'nwm/cloud_r02/receipt.json'
INVENTORY = ROOT/'nwm/inventory_r01/receipt.json'
SOURCE_DOCUMENT = Path(__file__).resolve().parents[1]/'docs/model_audit/nwm_targeted_metadata_options_20261210.md'
RESOURCE = 'd154f19f762c4ee9b74be55f504325d3'
FILE = 'RouteLinks.tar.gz'
ENTITY_BYTES = 499332
ENTITY_MD5 = '3146ee792c649dca7586d40eeec985a4'
MAXIMUM_TAR_BYTES = 16*1024**2
MEMBERS = {'csv/RouteLink_HI.csv': 11536, 'csv/RouteLink_CONUS.csv': 1364138,
           'csv/RouteLink_PRVI.csv': 15248}
COLUMNS = ('feature_id', 'nwm_feature_id', 'from', 'to', 'longitude', 'latitude', 'alt', 'order',
    'Qi', 'MusK', 'MusX', 'Length', 'n', 'So', 'ChSlp', 'BtmWdth', 'NHDWaterbodyComID', 'time',
    'usgs_site_code', 'Kchan', 'ascendingIndex', 'nCC', 'TopWdthCC', 'TopWdth')
ROWS = 7994
EXPECTED_GAUGES = {'17682474': '11160500', '17684066': '11161000'}
CONNECTORS = ('17682484', '17682690', '17682692', '17682556')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def decompress_bounded(packed, maximum):
    with gzip.GzipFile(fileobj=io.BytesIO(packed)) as stream:
        raw = stream.read(maximum+1)
    require(len(raw) <= maximum, 'Native decompression bound exceeded')
    return raw


def archive_tables(entity):
    require(len(entity) == ENTITY_BYTES and hashlib.md5(entity).hexdigest() == ENTITY_MD5,
        'Exact published object size/MD5 required')
    raw = decompress_bounded(entity, MAXIMUM_TAR_BYTES)
    tables = {}
    directory = False
    with tarfile_open(raw) as archive:
        seen = set()
        for member in archive:
            require(member.name not in seen, 'Duplicate crosswalk archive member')
            seen.add(member.name)
            if member.name == 'csv':
                require(member.isdir() and member.size == 0 and not directory, 'Expected plain CSV directory')
                directory = True
                continue
            require(member.name in MEMBERS and member.isfile() and not member.issym() and not member.islnk()
                and member.size == MEMBERS[member.name], 'Unexpected or nonregular crosswalk member')
            handle = archive.extractfile(member)
            require(handle is not None, 'Regular crosswalk member unreadable')
            with handle:
                data = handle.read(member.size+1)
            require(len(data) == member.size, 'Crosswalk member length differs')
            tables[member.name] = data
        require(directory and set(tables) == set(MEMBERS), 'Incomplete crosswalk archive')
        require(not any(raw[archive.offset:]), 'Unexpected data after archive members')
    return tables, len(raw)


def tarfile_open(raw):
    import tarfile
    return tarfile.open(fileobj=io.BytesIO(raw), mode='r:')


def conus_table(data):
    require(len(data) <= MEMBERS['csv/RouteLink_CONUS.csv'], 'CONUS table bound exceeded')
    lines = data.decode('utf-8').splitlines()
    comments = []
    while lines and lines[0].startswith('#'):
        comments.append(lines.pop(0))
    require('# version: NWM v2.1' in comments
        and any('NWM v2.1 alpha' in line for line in comments)
        and '# Extracted from NetCDF on 2021-10-14 21:22:40.373655+00:00' in comments,
        'Native version/extraction metadata differs')
    reader = csv.DictReader(lines)
    require(tuple(reader.fieldnames or ()) == COLUMNS, 'Exact native crosswalk column identities required')
    count = leading_zero = alphanumeric_codes = 0
    links = set()
    row_indices = set()
    targets = {}
    connectors = {}
    candidate_gauge_links = {gauge: [] for gauge in EXPECTED_GAUGES.values()}
    for row in reader:
        count += 1
        require(count <= ROWS and set(row) == set(COLUMNS) and all(value is not None for value in row.values()),
            'CONUS row count/shape differs')
        native = row['nwm_feature_id']
        index = row['feature_id']
        gauge = row['usgs_site_code']
        require(native.isdecimal() and index.isdecimal() and native not in links and index not in row_indices,
            'Unique native IDs and separate row indices required')
        require(gauge.isalnum() and gauge == gauge.strip(), 'Preserve nonempty literal gauge codes')
        lon, lat = float(row['longitude']), float(row['latitude'])
        require(math.isfinite(lon) and math.isfinite(lat) and -180 <= lon <= 180 and -90 <= lat <= 90,
            'Invalid native gauge coordinate')
        links.add(native)
        row_indices.add(index)
        leading_zero += gauge.startswith('0')
        alphanumeric_codes += not gauge.isdecimal()
        if gauge in candidate_gauge_links:
            candidate_gauge_links[gauge].append(native)
        if native in EXPECTED_GAUGES:
            require(native not in targets and gauge == EXPECTED_GAUGES[native], 'Target native feature/gauge association differs')
            targets[native] = dict(row)
        if native in CONNECTORS:
            connectors[native] = dict(row)
    require(count == ROWS and set(targets) == set(EXPECTED_GAUGES), 'Complete CONUS scope and both candidate rows required')
    require(all(candidate_gauge_links[gauge] == [native] for native, gauge in EXPECTED_GAUGES.items()),
        'Unique candidate-gauge associations required across complete crosswalk')
    return dict(rows_checked=count, gauge_codes_preserved_as_strings=True,
        leading_zero_gauge_codes=leading_zero, column_names=list(COLUMNS),
        alphanumeric_nondecimal_gauge_codes=alphanumeric_codes,
        native_id_column='nwm_feature_id', feature_id_column_meaning='EXTRACTED_ROW_INDEX_NOT_NATIVE_NWM_ID',
        target_rows=targets, connector_rows_found=connectors,
        connectors_not_in_filtered_crosswalk=[key for key in CONNECTORS if key not in connectors],
        absent_gauged_row_does_not_establish_network_absence=True,
        native_version_lines=[line for line in comments if line.startswith(('# version:', '# history:', '# Extracted'))])


def qualify(capture_path=CAPTURE, inventory_path=INVENTORY):
    replay = audit.audit(capture_path)
    capture_ref = resources.identity(capture_path)
    capture = json.loads(audit.checked(capture_ref, 16384))
    require(capture['status'] == 'CAPTURED' and capture['full_native_response_retained'] is True,
        'Complete settled crosswalk capture required')
    inventory_ref = resources.identity(inventory_path)
    inventory = json.loads(audit.checked(inventory_ref, 16384))
    require(inventory['status'] == 'CAPTURED' and inventory['response']['status'] == 200
        and inventory['accounting_settled'] is True, 'Settled native inventory required')
    listing = json.loads(decompress_bounded(audit.checked(inventory['native'], 512*1024), 512*1024))
    require(listing['count'] == 9 and listing['next'] is None and listing['previous'] is None
        and len(listing['results']) == 9, 'Complete nine-object resource inventory required')
    candidates = [row for row in listing['results'] if row.get('file_name') == FILE]
    require(len(candidates) == 1 and candidates[0]['size'] == ENTITY_BYTES and candidates[0]['checksum'] == ENTITY_MD5
        and '/'+RESOURCE+'/' in candidates[0]['url'], 'Exact published archive metadata required')
    entity = decompress_bounded(audit.checked(capture['native'], 600*1024+1024), 600*1024)
    tables, tar_bytes = archive_tables(entity)
    parsed = conus_table(tables['csv/RouteLink_CONUS.csv'])
    attempt_names = ('inventory_r01', 'crosswalk_r01', 'crosswalk_canonical_r01',
                     'delivery_r01', 'cloud_r01', 'cloud_r02')
    attempts = []
    total_costs = {key: 0 for key in ('body', 'header', 'uncertain_body', 'uncertain_header')}
    for name in attempt_names:
        path = Path(capture_path).parent.parent/name/'receipt.json'
        check = audit.audit(path)
        attempts.append(dict(packet=name, receipt=check['receipt'], costs=check['costs'],
            native_complete=check['native_complete'], capture_status=check['capture_status']))
        for key in total_costs:
            total_costs[key] += check['costs'][key]
    require(total_costs['body'] == 1116404 and total_costs['uncertain_body'] == 222880
        and total_costs['uncertain_header'] == 0, 'All six attempts and the prior uncertainty must remain charged')
    return dict(kind='published_nwm_gauge_crosswalk_qualification_v1', schema_version=1,
        status='QUALIFIED_DECLARED_CROSSWALK_GAUGE_ASSOCIATIONS_ONLY',
        source=resources.identity(__file__), independent_capture_replay=replay,
        independent_replay_source=resources.identity(audit.__file__), capture=capture_ref, inventory=inventory_ref,
        resource_id=RESOURCE, declared_resource_scope='published_v2.1.6_gauge_crosswalk',
        resource_scope_repository_evidence=resources.identity(SOURCE_DOCUMENT),
        artifact=dict(name=FILE, bytes=len(entity), md5=hashlib.md5(entity).hexdigest(),
            sha256=hashlib.sha256(entity).hexdigest(), inventory_modified_time=candidates[0]['modified_time']),
        decompressed_tar_bytes=tar_bytes, decompression_cap_bytes=MAXIMUM_TAR_BYTES,
        members={key: dict(bytes=len(value), sha256=hashlib.sha256(value).hexdigest()) for key, value in tables.items()},
        conus=parsed, accepted_gauge_feature_for_declared_crosswalk='17682474',
        acquisition_attempts=attempts, cumulative_acquisition_gets=len(attempts),
        cumulative_acquisition_charged_costs=total_costs,
        operational_bootstrap_candidate='17684066', operational_bootstrap_candidate_gauge='11161000',
        different_gauge_association_established_within_crosswalk=True,
        all_operational_patches_qualified=False, v2_0_network_qualified=False,
        old_scalar_archive_feature_identity_established=False, complete_network_topology_qualified=False,
        source_adopted=False, input_release_accepted=False, fitting_authorized=False,
        model_fits_started=0, network_requests=0, archive_extracted_to_disk=False, article_changed=False)


if __name__ == '__main__':
    report = qualify()
    with resources.packet_lock():
        ref = resources.save(ROOT/'control/nwm_crosswalk.qualification.r01.json', report)
    print(json.dumps(dict(status=report['status'],conus_rows=report['conus']['rows_checked'],
        target_gauge_feature='17682474',other_gauge_feature='17684066',report=ref)))
