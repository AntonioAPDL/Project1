#!/usr/bin/env python3
"""Bounded, network-free qualification of both sites using retained native data.

The resulting fixture requests are simulated; they are not new NOAA attempts
and never enter a production manifest or its acquisition counters.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import gefs_parallel_native as engine

MIB = 1024**2
DAYS = ('2020-09-26', '2021-01-02')
SOURCE_NAMES = ('qualify_gefs_dual_site.py', 'gefs_parallel_native.py',
                'run_gefs_native_packet.py', 'qualify_gefs_native_daily.py',
                'gefs_mean_control_math.py')


def require(ok, category):
    if not ok:
        raise ValueError(category)


def identity(path):
    path = Path(path).absolute()
    raw = engine.bound_bytes(path, 16*MIB)
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def prepare_fixture(reference_root, destination):
    """Copy only the 32 named, already accepted raw messages for two fixed days."""
    reference_root = Path(reference_root).resolve()
    accepted_path = reference_root/'packet.closed.json'
    accepted_ref = identity(accepted_path)
    accepted = engine.read_json(accepted_path)
    require(accepted.get('status') == 'PASS_COMPLETE_TECHNICAL_NATIVE_PACKET',
            'ACCEPTED_REFERENCE_REQUIRED')
    manifest_ref = identity(reference_root/'native_manifest.json')
    require(accepted['manifest'] == manifest_ref, 'ACCEPTED_MANIFEST_CHANGED')
    manifest = engine.read_json(reference_root/'native_manifest.json')
    selected = [row for row in manifest['fields'] if row['target_date'] in DAYS]
    require(len(selected) == 32 and len({row['field_id'] for row in selected}) == 32,
            'EXACT_TWO_DAY_FIXTURE_REQUIRED')
    accepted_daily = []
    daily_refs = []
    for ref in accepted['daily_products']:
        require(identity(ref['path']) == ref, 'ACCEPTED_DAILY_REFERENCE_CHANGED')
        daily_refs.append(ref)
        document = engine.read_json(ref['path'])
        require(document.get('independent_replay', {}).get('status') == 'PASS'
                and document.get('source_adopted') is False, 'ACCEPTED_DAILY_REPLAY_REQUIRED')
        accepted_daily.extend(day for day in document['days']
                              if day['target_date'] in DAYS)
    require(len(accepted_daily) == 2
            and sorted(day['target_date'] for day in accepted_daily) == list(DAYS),
            'ACCEPTED_TWO_DAY_REFERENCE_REQUIRED')
    destination = Path(destination).absolute()
    require(destination.parent.resolve() == destination.parent and not destination.exists(),
            'NEW_FIXTURE_DESTINATION_REQUIRED')
    destination.mkdir(mode=0o700)
    rows = []
    for row in selected:
        qpath = reference_root/'pilot'/'qualified'/(row['field_id']+'.json')
        record = engine.read_json(qpath)
        ref = record['native_payload']
        engine.qualification._checked_scalar(record)
        require(record['field_id'] == row['field_id']
                and all(record['metadata_plan_binding'][key] == row[key]
                        for key in ('url', 'parent', 'range')), 'ACCEPTED_NATIVE_BINDING_CHANGED')
        raw = engine.bound_bytes(Path(ref['path']), 2*MIB)
        require(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'],
                'RETAINED_NATIVE_CHANGED')
        name = row['field_id']+'.grib2'
        engine.write_new(destination/name, raw)
        rows.append(dict(field=deepcopy(row), native=dict(path=name, bytes=len(raw),
                    sha256=ref['sha256'])))
    require(identity(accepted_path) == accepted_ref
            and identity(reference_root/'native_manifest.json') == manifest_ref
            and all(identity(ref['path']) == ref for ref in daily_refs),
            'ACCEPTED_REFERENCE_CHANGED_DURING_PREPARATION')
    value = dict(kind='gefs_dual_site_fixture_v1', fixture_only=True,
                 actual_HTTP_requests=0, days=list(DAYS), rows=rows,
                 accepted_reference=accepted_ref, source_manifest=manifest_ref,
                 accepted_daily_sources=daily_refs,
                 accepted_daily=sorted(accepted_daily, key=lambda day:day['target_date']))
    engine.write_new(destination/'fixture.json', engine.canonical(value))
    return identity(destination/'fixture.json')


def offline_guard(event, args):
    if event in ('socket.connect', 'socket.connect_ex', 'socket.getaddrinfo',
                 'socket.gethostbyname', 'socket.gethostbyname_ex',
                 'subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn'):
        raise RuntimeError('OFFLINE_FIXTURE_NETWORK_OR_PROCESS_REFUSED')


def qualify(fixture_path, output):
    sys.addaudithook(offline_guard)
    source_root = Path(__file__).resolve().parent
    sources = [identity(source_root/name) for name in SOURCE_NAMES]
    fixture_path = Path(fixture_path).absolute()
    fixture_ref = identity(fixture_path)
    fixture = engine.read_json(fixture_path)
    require(fixture.get('kind') == 'gefs_dual_site_fixture_v1'
            and fixture.get('fixture_only') is True
            and fixture.get('actual_HTTP_requests') == 0
            and fixture.get('days') == list(DAYS), 'FIXTURE_ONLY_REQUIRED')
    rows = fixture['rows']
    require(len(rows) == 32 and len({r['field']['field_id'] for r in rows}) == 32,
            'FIXTURE_DOMAIN_CHANGED')
    require(sorted(day['target_date'] for day in fixture['accepted_daily']) == list(DAYS),
            'FIXTURE_ACCEPTED_DAILY_DOMAIN_CHANGED')
    payloads = {}
    payload_refs = []
    for item in rows:
        ref = item['native']
        require(Path(ref['path']).name == ref['path'] and ref['path'].endswith('.grib2'),
                'FIXTURE_PATH_ESCAPE')
        require(ref['path'] == item['field']['field_id'] + '.grib2', 'FIXTURE_NATIVE_NAME_CHANGED')
        raw = engine.bound_bytes(fixture_path.parent/ref['path'], 2*MIB)
        field = engine.qualification.field_identity(item['field'])
        require(field['target_date'] in DAYS, 'FIXTURE_DAY_CHANGED')
        payload_refs.append(identity(fixture_path.parent/ref['path']))
        require(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'],
                'FIXTURE_BYTES_CHANGED')
        payloads[item['field']['field_id']] = raw
    output = Path(output).absolute()
    require(output.parent.resolve() == output.parent and not output.exists(),
            'NEW_QUALIFICATION_OUTPUT_REQUIRED')
    output.mkdir(mode=0o700)

    def retained(row, deadline):
        raw = payloads[row['field_id']]
        headers = {'Content-Length': str(len(raw)),
                   'Content-Range': 'bytes %s-%s/%s' % (
                       row['range']['start'], row['range']['end'], row['parent']['size']),
                   'ETag': row['parent']['etag'],
                   'Last-Modified': row['parent']['last_modified']}
        return dict(raw=raw, response=dict(status=206, headers=headers, url=row['url']),
                    observed_header_bytes=4096+sum(len(k)+len(v)+4 for k,v in headers.items()))

    started = time.monotonic()
    results = []
    for workers in (1, 4):
        fields = [item['field'] for item in rows]
        batch = dict(kind='gefs_parallel_native_batch_v1', batch_id='retained-fixture-%d'%workers,
                     site='local', fields=fields, deadline_epoch=time.time()+300,
                     fixture_only=True, actual_HTTP_requests=0)
        batch['caps'] = dict(requests=len(fields),
            body_bytes=sum(len(raw) for raw in payloads.values()),
            header_bytes=len(fields)*engine.HEADER_RESERVE, maximum_workers=workers,
            wall_seconds=300, free_floor_bytes=30*1024**3, **engine.minimum_storage(batch))
        result = engine.run_batch(batch, output/('workers=%d'%workers), workers, fetcher=retained)
        require(result['status'] == 'PASS_TECHNICAL_NATIVE_BATCH', 'FIXTURE_ENGINE_FAILED')
        replay = engine.audit_batch(batch, output/('workers=%d'%workers))
        require(replay['status'] == result['status'] and replay['qualified_fields'] == 32,
                'INDEPENDENT_FIXTURE_REPLAY_FAILED')
        results.append(dict(workers=workers, result=result, replay=replay))
    left = engine.read_json(output/'workers=1'/'daily.json')
    right = engine.read_json(output/'workers=4'/'daily.json')
    require(left == right, 'PARALLEL_DAILY_VALUES_CHANGED')
    require(left == fixture['accepted_daily'], 'ACCEPTED_REFERENCE_DAILY_VALUES_CHANGED')
    require(identity(fixture_path) == fixture_ref
            and all(identity(ref['path']) == ref for ref in payload_refs)
            and all(identity(ref['path']) == ref for ref in sources),
            'QUALIFICATION_INPUT_OR_SOURCE_CHANGED')
    import eccodes
    value = dict(kind='gefs_dual_site_offline_qualification_v1', status='PASS_OFFLINE_FIXTURE',
        fixture=fixture_ref, fixture_only=True, actual_HTTP_requests=0,
        source_refs=sources, source_identity_pre_post_equal=True,
        accepted_original_daily_equal=True, network_and_subprocess_audit_block=True,
        fields=32, days=2, tested_workers=[1,4], daily_equal=True,
        daily_sha256=hashlib.sha256(engine.canonical(left)).hexdigest(),
        environment=dict(python=sys.version.split()[0], eccodes_python=eccodes.__version__,
                         eccodes_api=eccodes.codes_get_api_version()),
        elapsed_seconds=time.monotonic()-started,
        peak_resident_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        results=results, **engine.FLAGS)
    engine.write_new(output/'qualification.final.json', engine.canonical(value))
    return value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepare-reference', type=Path)
    p.add_argument('--fixture', type=Path)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    require((a.prepare_reference is None) != (a.fixture is None), 'ONE_MODE_REQUIRED')
    if a.prepare_reference:
        result = prepare_fixture(a.prepare_reference, a.output)
    else:
        resource.setrlimit(resource.RLIMIT_AS, (2*1024**3,)*2)
        resource.setrlimit(resource.RLIMIT_CPU, (300,330))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16*MIB,)*2)
        result = qualify(a.fixture, a.output)
    print(json.dumps({k:v for k,v in result.items() if k not in ('results',)}, sort_keys=True))


if __name__ == '__main__':
    main()
