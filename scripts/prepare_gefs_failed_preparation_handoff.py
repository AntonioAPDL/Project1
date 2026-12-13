#!/usr/bin/env python3
"""Seal only the reviewed r02 preparation failure, without changing its files.

The pinned controller failed before manifest publication or any dispatch. This
receipt adds its retained bytes to the independently sealed r01 ancestor once.
It supplies evidence of zero issuance, never a download or fitting permission.
"""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import prepare_gefs_dual_site_handoff as old

AUTHORITY_SHA256 = '2ab92f5438aebb224b0f9e03382c9c3bf9899d83d5351de680789de116dc6435'
CONTROLLER_SHA256 = '1ff38f0e56dad282298fb5f3bdc06ffff713dfa87ea69b42b1a0bb1e7f895a0c'
ADAPTER_SHA256 = 'aaeb95965ab099cdf0c97e094c08b2927cbd354c30f802b6273d7d7697e416d4'
KIND = 'gefs_closed_preparation_failure_handoff_v1'
SOURCES = old.SOURCES | {'gefs_hummingbird_sftp.py', 'prepare_gefs_dual_site_handoff.py',
                         'gefs_hummingbird_capacity.py'}
TOP = old.REQUIRED | {'sources', 'hummingbird.fixture.package', 'remote.configuration.json'}
need = old.need
identity = old.identity
checked = old.checked
read = old.read


def validate(root):
    root = Path(root)
    ref = identity(root/'campaign.authority.json')
    need(ref['sha256'] == AUTHORITY_SHA256, 'REVIEWED_PREPARATION_AUTHORITY_REQUIRED')
    a = read(checked(ref)); store = Path(a['store'])
    need(a['root'] == str(root) and root.resolve() == root and store.resolve() == store
         and root.stat().st_dev != store.stat().st_dev, 'BOUND_PREDECESSOR_NAMESPACES_REQUIRED')
    need({p.name for p in root.iterdir()} == TOP, 'POST_PREPARATION_ARTIFACT_OR_MISSING_EVIDENCE')
    source_table = {Path(x['path']).name:x for x in a['sources']}
    need(set(source_table) == SOURCES and len(a['sources']) == len(SOURCES), 'EXACT_R02_SOURCE_REGISTRY_REQUIRED')
    need(SOURCES <= {p.name for p in (root/'sources').iterdir()} <= SOURCES | {'__pycache__'},
         'EXTRA_OR_MISSING_FROZEN_SOURCE')
    for name, source in source_table.items():
        need(Path(source['path']) == root/'sources'/name, 'SOURCE_OUTSIDE_PINNED_PACKAGE')
        checked(source)
    need(source_table['run_gefs_dual_site.py']['sha256'] == CONTROLLER_SHA256
         and source_table['prepare_gefs_dual_site.py']['sha256'] == ADAPTER_SHA256,
         'REVIEWED_PRE_DISPATCH_CONTROL_FLOW_REQUIRED')
    caches = old.validate_source_cache(root/'sources', a['sources'])
    ancestor = old.verify_handoff(a['zero_issuance_handoff'])
    ancestor_doc = read(a['zero_issuance_handoff']['path'])
    need(str(root) not in (ancestor_doc['predecessor_root'], ancestor_doc['predecessor_store'])
         and str(store) not in (ancestor_doc['predecessor_root'], ancestor_doc['predecessor_store']),
         'DISTINCT_ANCESTOR_NAMESPACES_REQUIRED')
    evidence = {}
    for name in old.REQUIRED-{'campaign.stdout.log', 'campaign.stderr.log', 'campaign.authority.json'}:
        evidence[name] = identity(root/name)
    docs = {name:read(checked(r)) for name, r in evidence.items()}
    final = docs['campaign.final.json']; watch = docs['campaign.watch.final.json']
    heartbeat = docs['campaign.heartbeat.json']; preflight = docs['campaign.preflight.json']
    need(final['status'] == 'HOLD' and final['phase'] == 'PREPARING_EXACT_NATIVE_DOMAIN'
         and final['error_type'] == 'KeyError' and final['category'] == 'CAMPAIGN_EXECUTION_FAILURE'
         and type(final['accepted_fields']) is int and final['accepted_fields'] == 0
         and final['accepted'] == [] and final['remote_disposition'] == a['remote_disposition'],
         'EXACT_PRE_DISPATCH_FAILURE_REQUIRED')
    need(watch['status'] == 'HOLD' and watch['worker_physically_closed'] is True
         and watch['children'] == watch['signals'] == watch['remote_cleanup'] == []
         and watch['final'] == evidence['campaign.final.json'], 'INDEPENDENT_ZERO_CHILD_CLOSURE_REQUIRED')
    need(heartbeat['phase'] == final['phase'] and heartbeat['accepted_fields'] == 0,
         'PRE_DISPATCH_HEARTBEAT_REQUIRED')
    processes = [docs['campaign.launch.json']['worker'], docs['campaign.watch.launch.json']['watcher']]
    need(docs['campaign.watch.ready.json']['watcher'] == processes[1], 'WATCHER_BINDING_CHANGED')
    for record, mode in zip(processes, ('--worker', '--watch')):
        need(record['argv'][1:] == ['-B', source_table['run_gefs_dual_site.py']['path'],
             '--authority', ref['path'], mode], 'FROZEN_PROCESS_COMMAND_CHANGED')
        old.closed_process(record)
    need(preflight['status'] == 'PASS_ACTUAL_OFFLINE_CAMPAIGN_PREFLIGHT'
         and preflight['authority'] == ref and preflight['sources'] == a['sources']
         and preflight['actual_HTTP_requests'] == 0 and preflight['network_and_child_audit_block'] is True,
         'SOURCE_BOUND_OFFLINE_PREFLIGHT_REQUIRED')
    for document in (a, final, watch, heartbeat, preflight):
        for key in ('source_adopted', 'input_release_promoted', 'fitting_authorized',
                    'old_allowances_reset', 'article_changed'):
            need(document.get(key) is False, 'PRESERVATION_FLAGS_CHANGED')
        need(type(document.get('model_fits_started')) is int and document['model_fits_started'] == 0,
             'NO_MODEL_FITS_REQUIRED')
    external = [a[k] for k in ('qualification', 'metadata_authority', 'remote_configuration',
                              'remote_fixture_package', 'zero_issuance_handoff')]
    external += [preflight['interpreter'], preflight['source']]
    for reference in external: checked(reference)
    package = read(a['remote_fixture_package']['path']); base = Path(a['remote_fixture_package']['path']).parent
    expected = {'package.json'}; source_count = fixture_count = 0
    need(len(package['members']) == len(SOURCES)+33 and package['archive_requests_made'] is False
         and package['slurm_jobs_submitted'] is False, 'EXACT_OFFLINE_PACKAGE_REQUIRED')
    for member in package['members']:
        name = member['path']; p = Path(name)
        need(len(p.parts) == 2 and p.parts[0] in ('sources', 'fixtures') and p.name not in ('', '.', '..')
             and name not in expected, 'SAFE_UNIQUE_PACKAGE_MEMBER_REQUIRED')
        expected.add(name); actual = identity(base/name)
        need(all(actual[k] == member[k] for k in ('bytes', 'sha256')), 'PACKAGE_MEMBER_CHANGED')
        if member['role'] == 'source':
            source_count += 1
            need(p.parts[0] == 'sources' and p.name in source_table
                 and all(member[k] == source_table[p.name][k] for k in ('bytes', 'sha256')),
                 'PACKAGE_SOURCE_CHANGED')
        else:
            fixture_count += 1
            need(member['role'] == 'fixture' and p.parts[0] == 'fixtures', 'FIXTURE_MEMBER_REQUIRED')
    package_inventory = old.inventory(base)
    need({str(Path(x['path']).relative_to(base)) for x in package_inventory['entries'] if x['kind'] == 'file'}
         == expected and source_count == len(SOURCES) and fixture_count == 33, 'PACKAGE_INVENTORY_CHANGED')
    control = old.inventory(root); native = old.inventory(store)
    need(native['usage']['files'] == 0 and native['usage']['directories'] == 1, 'EMPTY_NATIVE_STORE_REQUIRED')
    need(not any(store.iterdir()), 'EMPTY_NATIVE_STORE_REQUIRED')
    for reference in a['sources']: checked(reference)
    return dict(authority=ref, sources=a['sources'], proof=evidence, processes=processes,
        source_cache=caches, external_evidence=external, ancestor_receipt=a['zero_issuance_handoff'],
        ancestor_usage=ancestor, control_inventory=control, store_inventory=native)


def usage(evidence):
    control = evidence['control_inventory']['usage']; store = evidence['store_inventory']['usage']
    direct = {k:control[k]+store[k] for k in control}
    return dict(control=control, store=store, direct=direct, ancestor=evidence['ancestor_usage'],
        aggregate={k:direct[k]+evidence['ancestor_usage']['aggregate'][k] for k in direct})


def seal_handoff(root, output):
    output = Path(output)
    need(output.is_absolute() and output.parent.resolve() == output.parent and not output.exists(),
         'NEW_EXTERNAL_RECEIPT_REQUIRED')
    first = validate(root)
    for key in ('control_inventory', 'store_inventory'):
        need(Path(first[key]['root']) not in output.parents, 'PRESERVE_PREDECESSOR_NAMESPACES')
    need(validate(root) == first, 'PREDECESSOR_CHANGED_DURING_SEAL')
    value = dict(kind=KIND, status='PASS_CLOSED_ZERO_ISSUANCE_HANDOFF', predecessor_root=str(root),
        helper_source=identity(Path(__file__).resolve()), legacy_helper_source=identity(Path(old.__file__).resolve()),
        evidence=first, usage=usage(first), prior_native_requests=0, prior_remote_jobs=0, **old.FLAGS)
    raw = old.canonical(value)
    need(len(raw) <= old.MAX_JSON, 'FINITE_HANDOFF_REQUIRED')
    with output.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return identity(output)


def verify_handoff(reference):
    value = read(checked(reference))
    need(value['kind'] == KIND and value['status'] == 'PASS_CLOSED_ZERO_ISSUANCE_HANDOFF'
         and type(value['prior_native_requests']) is int and type(value['prior_remote_jobs']) is int
         and value['prior_native_requests'] == value['prior_remote_jobs'] == 0, 'EXACT_ZERO_ISSUANCE_RECEIPT_REQUIRED')
    for key, expected in old.FLAGS.items():
        need(type(value.get(key)) is type(expected) and value[key] == expected, 'RECEIPT_FLAGS_CHANGED')
    for source, bound in ((Path(__file__).resolve(), value['helper_source']),
                          (Path(old.__file__).resolve(), value['legacy_helper_source'])):
        actual = identity(source); checked(bound)
        need(all(actual[k] == bound[k] for k in ('bytes', 'sha256')), 'HANDOFF_IMPLEMENTATION_CHANGED')
    fresh = validate(Path(value['predecessor_root']))
    need(fresh == value['evidence'] and usage(fresh) == value['usage'], 'CLOSED_PREDECESSOR_CHANGED')
    return value['usage']


if __name__ == '__main__':
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--predecessor-root', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    result = verify_handoff(identity(args.verify)) if args.verify else seal_handoff(args.predecessor_root, args.output)
    print(json.dumps(result, sort_keys=True))
