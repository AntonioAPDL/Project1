#!/usr/bin/env python3
"""Qualify the complete accepted-metadata-to-batch boundary without HTTP.

Use the successor's frozen copy, before launch. Only a small digest/report is
retained: the worker repeats the real preparation and must reproduce its digest.
No synthetic native fields, dispatch, Slurm jobs or download grants are made.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
import run_gefs_dual_site as campaign


def offline_guard(event, args):
    if event in ('socket.connect', 'socket.connect_ex', 'socket.getaddrinfo',
                 'socket.gethostbyname', 'socket.gethostbyname_ex', 'subprocess.Popen',
                 'os.system', 'os.exec', 'os.posix_spawn'):
        raise RuntimeError('PREPARATION_NETWORK_OR_CHILD_REFUSED')


def qualify_layout(a, manifest, remote):
    partition = campaign.planning.partition_manifest(manifest, remote)
    byid = {f['field_id']:f for f in manifest['fields']}
    jobs, deferred, tails, allocated, logical = campaign.preparation_layout(partition, byid, remote)
    need = campaign.need
    deadline = min(a['expires_epoch']-300, time.time()+1800)
    branches = [('local-'+str(n), dict(mixed_production_enabled=False, production_site='local',
                 local_workers=n, remote_workers=0)) for n in (1, 2, 4, 8)]
    if remote:
        branches += [('hummingbird-'+str(n), dict(mixed_production_enabled=False,
            production_site='hummingbird', local_workers=0, remote_workers=n)) for n in (1, 2, 4, 8)]
        branches += [('mixed-'+str(2*n), dict(mixed_production_enabled=True,
            production_site='mixed', local_workers=n, remote_workers=n)) for n in (2, 4)]
    largest = count = 0
    def check(j):
        nonlocal largest, count
        batch = campaign.batch_for(a, [byid[k] for k in j['ids']], j['name'], j['site'], j['workers'], deadline)
        raw = campaign.engine.canonical(batch)
        campaign.engine.validate_batch(json.loads(raw), j['workers'])
        need(len(raw) <= campaign.engine.MAX_JSON, 'FINITE_COMPOSED_BATCH_REQUIRED')
        largest = max(largest, len(raw)); count += 1
    for job in jobs: check(job)
    pilot_ids = [k for j in jobs for k in j['ids']]
    reports = []
    for name, allocation in branches:
        ids = list(pilot_ids); packets = 0
        for item in tails:
            members = campaign.split_production(item, byid, allocation)
            need(sum(x['workers'] for x in members) <= 8, 'COMPOSED_WORKER_CAP_CHANGED')
            for job in members:
                check(job); ids.extend(job['ids']); packets += 1
        need(len(ids) == len(set(ids)) == len(byid) and set(ids) == set(byid),
             'COMPOSED_BRANCH_IS_NOT_EXACT_DISJOINT_UNION')
        reports.append(dict(branch=name, production_packets=packets, fields=len(ids)))
    return dict(remote_available=remote, pilot_components=len(jobs), deferred_packets=len(deferred),
        production_groups=len(tails), branches=reports, validated_batches=count,
        largest_canonical_batch_bytes=largest, remaining_allocated_bytes=allocated,
        remaining_logical_bytes=logical)


def qualify(path):
    started = time.monotonic()
    sys.dont_write_bytecode = True
    sys.addaudithook(offline_guard)
    a, root, store = campaign.authority(path)
    campaign.need(not (root/'campaign.launch.json').exists() and not any(store.iterdir()),
                  'UNSPENT_SUCCESSOR_REQUIRED')
    for ref in a['sources']: campaign.checked(ref)
    manifest = campaign.planning.build_manifest(campaign.METADATA)
    raw = campaign.engine.canonical(manifest)
    campaign.need(len(raw) <= campaign.engine.MAX_JSON, 'FINITE_COMPOSED_MANIFEST_REQUIRED')
    manifest = json.loads(raw)
    campaign.need(len(manifest['fields']) == a['maximum_requests']
        and manifest['summary']['selected_native_body_bytes'] <= a['maximum_body_bytes'],
        'COMPOSED_NATIVE_DOMAIN_EXCEEDS_AUTHORITY')
    layouts = [qualify_layout(a, manifest, remote) for remote in
               ((False, True) if a['remote_configuration'] is not None else (False,))]
    module, profile, locks, closed = campaign.load_closed_resources(manifest)
    try:
        campaign.need(closed['candidate']['logical_bytes'] <= 4*campaign.GIB, 'CLOSED_OLD_CAP_FAILED')
        actual = layouts[-1]
        admission = campaign.admit(a, root, store, closed['candidate'],
            actual['remaining_allocated_bytes'], actual['remaining_logical_bytes'])
    finally:
        for handle in locks: handle.close()
    for ref in a['sources']: campaign.checked(ref)
    result = dict(status='PASS_COMPOSED_NATIVE_PREPARATION', authority=campaign.identity(path),
        source=campaign.identity(Path(__file__).resolve()), sources=a['sources'],
        manifest=dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()), summary=manifest['summary'],
        layouts=layouts, admission=admission, composed_preparation_passed=True,
        network_and_child_audit_block=True, actual_HTTP_requests=0, elapsed_seconds=time.monotonic()-started,
        interpreter=campaign.identity(Path(sys.executable).resolve()), utc=campaign.now(),
        process_limits={name:list(resource.getrlimit(getattr(resource, 'RLIMIT_'+name)))
                        for name in ('AS', 'CPU', 'FSIZE', 'NOFILE')}, **campaign.engine.FLAGS)
    campaign.new(root/'campaign.preflight.json', result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authority', required=True, type=Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_AS, (4*campaign.GIB,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (300, 330))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32*campaign.MIB,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (128,)*2)
    try:
        result = qualify(args.authority)
        print(json.dumps(dict(status=result['status'], fields=result['summary']['fields'],
            days=result['summary']['days'], actual_HTTP_requests=0), sort_keys=True))
    except BaseException as error:
        print(json.dumps(dict(status='HOLD', error_type=type(error).__name__,
            category=campaign.error_category(error), actual_HTTP_requests=0), sort_keys=True))
        raise SystemExit(1)
