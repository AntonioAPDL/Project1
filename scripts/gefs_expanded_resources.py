#!/usr/bin/env python3
"""Finite, sequential metadata resources after the closed 120-day packet.

This module grants no HTTP access. It preserves every inherited logical cap,
the untouched 30 GiB floor, the entire uncredited 40 GiB campaign reservation
and 320 MiB scratch. All earlier output trees are frozen. Only their obsolete
*future filesystem-padding* reservations are retired after physical closure;
their actual bytes remain in the measured candidate union. New payload growth
is reserved inside that same 4 GiB union, with filesystem padding for one
active chunk and bounded controls. Completed chunks must become immutable
before the next chunk can begin. There is no fitting or source-adoption API.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import shutil
import time

MIB = 1024**2
GIB = 1024**3
BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
OLD_NATIVE_ROOT = BASE/'gefs_native_qualification_20261212_r01'
NEW_ROOT = BASE/'gefs_expanded_preparation_20261212_r01'
OLD_RESOURCE_SOURCE = dict(path=str(OLD_NATIVE_ROOT/'sources/gefs_native_resources.py'),
    bytes=20421, sha256='d5ae4ea8c397cce44df8c52cf37949a05e886c1ddca52b762e5195f44a752d31')
LOGICAL_CAP = 160*MIB
PHYSICAL_CAP = 192*MIB
METADATA_CAP = 112*MIB
CONTROL_CAP = 48*MIB
FILE_CAP = 12000
DIRECTORY_CAP = 256
PENDING_CAP = MIB
MAX_CHUNKS = 25  # one finite pilot plus at most 24 calendar months
CHUNK_FILE_OVERHEAD = 16
CHUNK_DIRECTORY_CAP = 8
CONTROL_FILE_CAP = 512
CONTROL_DIRECTORY_CAP = 32
CONTROL_PADDING = CONTROL_FILE_CAP*4096+CONTROL_DIRECTORY_CAP*65536
RETIRED_PADDING = dict(metadata_allocation_padding_bytes=800*4096+12*65536,
    metadata_control_full_physical_allocation_bytes=4*MIB,
    native_allocation_padding_bytes=4096*4096+32*65536)
FLAGS = dict(old_allowances_reset=False, old_authorities_mutated=False,
    source_adopted=False, input_release_promoted=False, fitting_authorized=False,
    model_fits_started=0, native_GRIB_GETs_authorized=0, network_authorized=False)
_MODULES = {}


def need(ok, message='EXPANDED_RESOURCE_REFUSED'):
    if not ok:
        raise ValueError(message)


def integer(value):
    need(type(value) is int and value >= 0, 'Exact nonnegative integer required')
    return value


def _native():
    """Load only the source frozen into the physically closed native packet."""
    key = (OLD_RESOURCE_SOURCE['path'], OLD_RESOURCE_SOURCE['sha256'])
    if key not in _MODULES:
        path = Path(OLD_RESOURCE_SOURCE['path'])
        raw = path.read_bytes()
        need(len(raw) == OLD_RESOURCE_SOURCE['bytes']
             and hashlib.sha256(raw).hexdigest() == OLD_RESOURCE_SOURCE['sha256'],
             'Closed native resource source changed')
        spec = importlib.util.spec_from_file_location('_expanded_closed_native_resources', path)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        module.checked(OLD_RESOURCE_SOURCE)
        _MODULES[key] = module
    return _MODULES[key]


def identity(path, maximum=16*MIB):
    return _native().identity(path, maximum)


def checked(ref, maximum=16*MIB):
    return _native().checked(ref, maximum)


def read(path, maximum=16*MIB):
    return _native().read(path, maximum)


def usage(value):
    return _native().usage(value)


def _sum(left, right, sign=1):
    return _native()._sum(left, right, sign)


def chunk_name(name):
    need(type(name) is str and (name == 'pilot' or re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])', name)),
         'Exact pilot or calendar-month chunk name required')
    return name


def chunk_limits(name, parents=None):
    chunk_name(name)
    maximum = 32 if name == 'pilot' else 248
    if parents is None:
        parents = maximum
    integer(parents); need(1 <= parents <= maximum, 'Finite chunk parent count exceeded')
    return dict(parents=parents, files=2*parents+CHUNK_FILE_OVERHEAD,
        directories=CHUNK_DIRECTORY_CAP,
        allocation_padding_bytes=(2*parents+CHUNK_FILE_OVERHEAD)*4096+CHUNK_DIRECTORY_CAP*65536)


def decision(*, free_bytes, candidate, expanded, metadata, controls,
             closed_metadata, current_chunk=None, chunk_usage=None, incoming=0):
    """Pure actual-union accounting. ALLOW is a resource verdict only."""
    integer(free_bytes); integer(incoming)
    for value in (candidate, expanded, metadata, controls, closed_metadata):
        usage(value)
    need(incoming <= PENDING_CAP, 'Pending write exceeds finite metadata bound')
    need(candidate['logical_bytes']+incoming <= 4*GIB, 'Aggregate candidate 4 GiB cap exceeded')
    need(expanded['logical_bytes']+incoming <= LOGICAL_CAP, 'Expanded logical cap exceeded')
    need(expanded['allocated_bytes']+((incoming+4095)//4096)*4096 <= PHYSICAL_CAP,
         'Expanded physical cap exceeded')
    need(metadata['logical_bytes']+incoming <= METADATA_CAP, 'Metadata logical cap exceeded')
    need(controls['logical_bytes']+incoming <= CONTROL_CAP, 'Control logical cap exceeded')
    need(expanded['files'] <= FILE_CAP and expanded['entries']-expanded['files'] <= DIRECTORY_CAP,
         'Expanded file or directory cap exceeded')
    need(controls['files'] <= CONTROL_FILE_CAP
         and controls['entries']-controls['files'] <= CONTROL_DIRECTORY_CAP,
         'Control file or directory cap exceeded')
    need(_sum(metadata, closed_metadata, -1) == (chunk_usage or dict.fromkeys(_native().FIELDS, 0)),
         'Metadata outside the active or immutable closed chunks')
    active_padding = 0
    if current_chunk is not None:
        limits = chunk_limits(current_chunk)
        need(chunk_usage is not None, 'Active chunk usage required'); usage(chunk_usage)
        need(chunk_usage['files'] <= limits['files']
             and chunk_usage['entries']-chunk_usage['files'] <= limits['directories'],
             'Active chunk file or directory cap exceeded')
        active_padding = limits['allocation_padding_bytes']
    else:
        need(chunk_usage is None, 'No active chunk permits no mutable metadata usage')
    components = dict(untouched_free_reserve_bytes=30*GIB,
        full_uncredited_campaign_reservation_bytes=40*GIB,
        unused_candidate_union_bytes=4*GIB-min(candidate['logical_bytes'], candidate['allocated_bytes']),
        scratch_reservation_bytes=320*MIB,
        active_chunk_future_allocation_padding_bytes=active_padding,
        control_future_allocation_padding_bytes=CONTROL_PADDING,
        pending_physical_exposure_bytes=((incoming+4095)//4096)*4096+65536 if incoming else 0)
    required = sum(components.values())
    need(free_bytes >= required, 'Expanded disjoint-union free-space reserve does not fit')
    return dict(status='ALLOW', policy_kind='gefs_expanded_sequential_disjoint_union_resources_v1',
        free_bytes=free_bytes, free_required=required, headroom_bytes=free_bytes-required,
        components=components, candidate=candidate, expanded=expanded, metadata=metadata,
        controls=controls, current_chunk=current_chunk, chunk_usage=chunk_usage,
        incoming=incoming, all_old_logical_caps_preserved=True,
        old_closed_future_padding_retired=RETIRED_PADDING,
        actual_closed_bytes_removed=0, campaign_credit_bytes=0,
        new_logical_growth_inside_existing_candidate_union=True, **FLAGS)


def _closed_native():
    n = _native(); refs = {}; values = {}
    names = ['packet.closed.json', 'packet.monitor.final.json', 'remaining.resource_profile.json']
    for stage in ('pilot', 'remaining'):
        names += [stage+'.'+suffix+'.json' for suffix in ('accepted', 'launch', 'watch.launch', 'watch.final')]
    for name in names:
        refs[name] = n.identity(OLD_NATIVE_ROOT/name, 2*MIB)
        values[name] = n.read(OLD_NATIVE_ROOT/name, 2*MIB)
    packet = values['packet.closed.json']; monitor = values['packet.monitor.final.json']
    need(packet['status'] == monitor['status'] == 'PASS_COMPLETE_TECHNICAL_NATIVE_PACKET'
         and packet['fields'] == 1920 and packet['days'] == 120
         and packet['native_requests'] == 1888 and packet['signals_sent'] == 0
         and packet['automatic_restarts'] == 0 and monitor['signals_sent'] == 0
         and monitor['packet'] == refs['packet.closed.json'], 'Exact original native closeout required')
    processes = list(packet['closed_processes'])+[monitor['observer']]
    for stage in ('pilot', 'remaining'):
        accepted = values[stage+'.accepted.json']
        need(accepted['independent_raw_replay'] is True
             and accepted['independent_daily_replay']['status'] == 'PASS',
             'Independent old native replay required')
        watch = values[stage+'.watch.final.json']
        need(watch['status'] == 'CLOSED' and watch['process_closed'] is True and watch['signals'] == [],
             'Old native stage watcher did not close normally')
        processes += [values[stage+'.launch.json']['worker'], values[stage+'.watch.launch.json']['watcher']]
    need(all(n._closed_process(row) for row in processes), 'Old native process remains live')
    for value in [packet, monitor]:
        need(value['source_adopted'] is False and value['input_release_promoted'] is False
             and value['fitting_authorized'] is False and value['model_fits_started'] == 0
             and value['old_allowances_reset'] is False, 'Old native qualification flags changed')
    profile = values['remaining.resource_profile.json']; n._profile(profile)
    return dict(refs=refs, processes=processes, native_profile=profile, physically_closed=True)


def _old_logical(profile, index, context):
    """Replay unchanged old logical checks without renewing an old clock.

    The old additive physical predicate is intentionally not an admission for
    this prospective namespace. The explicit sequential decision above replaces
    only that physical reservation arithmetic after closed-tree proof.
    """
    n = _native(); p, _ = n._context(profile['old_authority'])
    resources, engine, helper, baseline, manifest, consumer, legacy = context
    oldspec = p.bound(profile['old_spec'], 128*1024)
    prior = p._fresh_prior(helper, engine, profile['old_prior'], index, legacy, manifest, consumer)
    old_physical = 'ALLOW'
    try:
        resources.capacity_decide(helper, prior, index.packet_usage(), 0, 'monitor')
    except ValueError as error:
        need(str(error) == 'Dynamic unused-capacity free-space reserve does not fit', str(error))
        old_physical = 'HOLD_ADDITIVE_RESERVE'
    producer = dict(baseline['producer_profile'], output_root=oldspec['output_roots'][0])
    engine._outer_decide(helper, producer, manifest, consumer, dict(free_required=0), 0, index)
    need(prior['projected_candidate_upper_bound']+sum(helper.ALLOCATIONS.values())+oldspec['control_cap_bytes']
         +index.full('superseded_setup')['logical_bytes'] <= 4*GIB,
         'Original projection and supplementary controls exceed candidate cap')
    metadata = index.full('metadata'); baseline_metadata = profile['old_metadata_baseline']
    need(metadata['logical_bytes'] <= 24*MIB, 'Original cumulative metadata cap exceeded')
    files = metadata['files']-baseline_metadata['files']
    dirs = (metadata['entries']-metadata['files'])-(baseline_metadata['entries']-baseline_metadata['files'])
    excess = max(0, (metadata['allocated_bytes']-baseline_metadata['allocated_bytes'])
                    -(metadata['logical_bytes']-baseline_metadata['logical_bytes']))
    need(0 <= files <= 800 and 0 <= dirs <= 12 and excess <= RETIRED_PADDING['metadata_allocation_padding_bytes'],
         'Original metadata allocation bound exceeded')
    need(max(index.full('new_control')['logical_bytes'], index.full('new_control')['allocated_bytes']) <= 4*MIB,
         'Original metadata control cap exceeded')
    native = index.full('closed_native')
    need(native['logical_bytes'] <= n.NATIVE_LOGICAL_CAP
         and native['allocated_bytes'] <= n.NATIVE_PHYSICAL_CAP
         and native['files'] <= n.FILE_CAP and native['entries']-native['files'] <= n.DIRECTORY_CAP
         and native['allocated_bytes']-native['logical_bytes'] <= n.ALLOCATION_PADDING
         and n._control_bytes(OLD_NATIVE_ROOT, native) <= n.CONTROL_CAP,
         'Original native logical, physical, control or allocation cap exceeded')
    return dict(all_old_logical_and_ancestral_checks_reexecuted=True,
        old_additive_physical_verdict=old_physical, old_physical_predicate_used_for_new_admission=False)


def _groups(profile, closed):
    groups = deepcopy(closed['native_profile']['groups'])
    # The old native root is now immutable, not an allowed output location.
    groups['closed_native'] = [str(OLD_NATIVE_ROOT)]
    groups['expanded'] = [profile['new_root']]
    groups['expanded_metadata'] = [str(Path(profile['new_root'])/'metadata')]
    groups['aggregate_candidate'].append(profile['new_root'])
    return groups


def _profile(profile):
    need(type(profile) is dict and profile['kind'] == 'gefs_expanded_closed_resource_profile_v1')
    need(profile['new_root'] == str(NEW_ROOT), 'Exact prospective expanded namespace required')
    need(profile['resource_source'] == identity(Path(__file__).resolve()), 'Expanded resource source changed')
    need(profile['caps'] == dict(logical_bytes=LOGICAL_CAP, allocated_bytes=PHYSICAL_CAP,
        metadata_bytes=METADATA_CAP, control_bytes=CONTROL_CAP, files=FILE_CAP,
        directories=DIRECTORY_CAP, pending_bytes=PENDING_CAP, maximum_chunks=MAX_CHUNKS),
        'Expanded finite caps changed')
    need(all(type(profile.get(k)) is type(v) and profile.get(k) == v for k, v in FLAGS.items()),
         'Expanded resource profile is not network, fitting or adoption authority')
    need(type(profile['closed_chunks']) is dict and len(profile['closed_chunks']) <= MAX_CHUNKS,
         'Finite immutable chunk registry required')
    return profile


def _context(profile):
    n = _native(); return n._context(profile['closed_native']['native_profile']['old_authority'])


def _chunk_inventory(engine, helper, root, name):
    path = root/'metadata'/('chunk='+chunk_name(name))
    return engine.Inventory(helper, {'chunk': [str(path)]}, maximum_entries=600)


def _chunk_usage(index, root, name):
    # Inventory omits a group's own root from its directory-entry count; that
    # directory is an ordinary member of the enclosing metadata group.
    result = index.full('chunk')
    if (root/'metadata'/('chunk='+name)).exists():
        result['entries'] += 1
    return result


def _metadata_usage(index, root):
    result = index.full('expanded_metadata')
    path = root/'metadata'
    if path.exists():
        # The common metadata directory is control infrastructure, not a
        # mutable or closed chunk. Keep its allocation in controls exactly once.
        result['allocated_bytes'] -= path.lstat().st_blocks*512
    return usage(result)


def prepare_profile(newroot, scopeplanref):
    """Observe actual closed trees and reserves; do not write or authorize HTTP."""
    started = time.monotonic(); n = _native(); newroot = Path(newroot)
    need(newroot == NEW_ROOT and newroot == newroot.resolve() and not newroot.is_symlink(),
         'Exact separate prospective expanded runtime root required')
    checked(scopeplanref)
    closed = _closed_native(); old = closed['native_profile']
    p, context = n._context(old['old_authority']); _, engine, helper, *_ = context
    # Recheck the original immutable digest with exactly its original exclusions.
    original = engine.Inventory(helper, old['groups'], [str(OLD_NATIVE_ROOT)])
    need(original.fingerprint == old['closed_fingerprint'], 'Old metadata or original evidence tree changed')
    profile = dict(kind='gefs_expanded_closed_resource_profile_v1',
        created_utc=datetime.now(timezone.utc).isoformat(), new_root=str(newroot),
        scope_plan=scopeplanref, closed_native=closed, closed_chunks={},
        lock_paths=list(old['lock_paths']), resource_source=identity(Path(__file__).resolve()),
        caps=dict(logical_bytes=LOGICAL_CAP, allocated_bytes=PHYSICAL_CAP,
            metadata_bytes=METADATA_CAP, control_bytes=CONTROL_CAP, files=FILE_CAP,
            directories=DIRECTORY_CAP, pending_bytes=PENDING_CAP, maximum_chunks=MAX_CHUNKS), **FLAGS)
    groups = _groups(profile, closed)
    index = engine.Inventory(helper, groups, [str(newroot)])
    profile.update(groups=groups, old_closed_fingerprint=index.fingerprint,
        closed_candidate=_sum(index.full('aggregate_candidate'), index.full('expanded'), -1))
    need(profile['closed_candidate']['logical_bytes']+LOGICAL_CAP <= 4*GIB,
         'Whole finite expanded allowance does not fit the existing candidate union')
    oldchecks = _old_logical(old, index, context)
    profile['initial_assessment'] = _assess(profile, index, current_chunk=None, incoming=0)
    profile['initial_assessment'].update(oldchecks)
    profile['elapsed_seconds'] = time.monotonic()-started
    return profile


def _metadata_chunks(root, allowed):
    path = root/'metadata'
    need(not path.is_symlink() and (not path.exists() or path.is_dir()), 'Exact metadata subtree required')
    if path.exists():
        names = {entry.name for entry in path.iterdir()}
        need(names <= {'chunk='+name for name in allowed}, 'Undeclared metadata chunk or root output')


def _assess(profile, index, *, current_chunk, incoming):
    _, context = _native()._context(profile['closed_native']['native_profile']['old_authority'])
    _, engine, helper, *_ = context
    root = Path(profile['new_root']); closed = dict.fromkeys(_native().FIELDS, 0)
    names = set(profile['closed_chunks'])
    if current_chunk is not None:
        chunk_name(current_chunk); need(current_chunk not in names, 'Immutable chunk cannot reopen')
        names.add(current_chunk)
    need(len(names) <= MAX_CHUNKS, 'Maximum finite chunk count exceeded')
    _metadata_chunks(root, names)
    for name, witness in profile['closed_chunks'].items():
        checked(witness['acceptance'], 2*MIB)
        observed = _chunk_inventory(engine, helper, root, name)
        need(observed.fingerprint == witness['fingerprint']
             and _chunk_usage(observed, root, name) == witness['usage'], 'Closed metadata chunk changed')
        closed = _sum(closed, witness['usage'])
    chunk_usage = None
    if current_chunk is not None:
        observed = _chunk_inventory(engine, helper, root, current_chunk)
        chunk_usage = _chunk_usage(observed, root, current_chunk)
    expanded = index.full('expanded'); metadata = _metadata_usage(index, root)
    controls = _sum(expanded, metadata, -1)
    candidate = _sum(profile['closed_candidate'], expanded)
    return decision(free_bytes=shutil.disk_usage(root.parent).free, candidate=candidate,
        expanded=expanded, metadata=metadata, controls=controls, closed_metadata=closed,
        current_chunk=current_chunk, chunk_usage=chunk_usage, incoming=incoming)


def guard(profile, incoming=0, *, full=False, current_chunk=None):
    """Fresh resource observation; full checks freeze all old trees at boundaries."""
    started = time.monotonic(); _profile(profile); integer(incoming)
    n = _native(); _, context = n._context(profile['closed_native']['native_profile']['old_authority'])
    _, engine, helper, *_ = context
    if full:
        checked(profile['scope_plan'])
        for ref in profile['closed_native']['refs'].values():
            checked(ref, 2*MIB)
        need(all(n._closed_process(row) for row in profile['closed_native']['processes']),
             'An old native process remains live')
        # This also rechecks source and closure witnesses for the closed metadata packet.
        old = profile['closed_native']['native_profile']
        checked(old['old_authority'], 256*1024)
        for ref in old['old_closed_packet']['refs'].values():
            checked(ref, 128*1024)
        need(all(n._closed_process(row) for row in old['old_closed_packet']['processes']),
             'An old metadata process remains live')
        index = engine.Inventory(helper, profile['groups'], [profile['new_root']])
        need(index.fingerprint == profile['old_closed_fingerprint'], 'Closed old resource tree changed')
        need(_sum(index.full('aggregate_candidate'), index.full('expanded'), -1) == profile['closed_candidate'],
             'Closed candidate measurement changed')
        oldchecks = _old_logical(old, index, context)
    else:
        n._hot_locks(profile['lock_paths'])
        index = engine.Inventory(helper, {'expanded': [profile['new_root']],
            'expanded_metadata': [str(Path(profile['new_root'])/'metadata')]},
            [profile['new_root']], maximum_entries=FILE_CAP+DIRECTORY_CAP+2)
        oldchecks = dict(all_old_logical_and_ancestral_checks_reexecuted=False,
            closed_old_tree_bound_to_last_full_guard=True)
    result = _assess(profile, index, current_chunk=current_chunk, incoming=incoming)
    result.update(oldchecks, full_closed_tree_revalidated=full,
        actual_three_original_FLOCKs_required_for_hot_check=not full,
        fresh_expanded_inventory=True, fresh_free_space_observed=True,
        entries=index.entries, elapsed_seconds=time.monotonic()-started)
    return result


def close_chunk(profile, name, receipt_ref, expected_parent_count):
    """Return a new profile freezing an independently accepted completed chunk."""
    _profile(profile); chunk_limits(name, expected_parent_count)
    need(name not in profile['closed_chunks'], 'Closed chunk cannot be accepted twice')
    value = read(checked(receipt_ref, 2*MIB), 2*MIB)
    need(value['kind'] == 'gefs_expanded_metadata_chunk_acceptance_v1'
         and value['status'] == 'PASS' and value['chunk'] == name
         and type(value['parents']) is int and value['parents'] == expected_parent_count
         and value['plan'] == profile['scope_plan'], 'Exact independently accepted chunk required')
    need(value['source_adopted'] is False and value['input_release_promoted'] is False
         and value['fitting_authorized'] is False, 'Chunk cannot adopt a source or authorize fitting')
    root = Path(profile['new_root'])
    need(Path(receipt_ref['path']).parent == root/'metadata'/('chunk='+name),
         'Acceptance must reside in its exact metadata chunk')
    for key in ('receipt', 'source'):
        checked(value[key], 2*MIB)
    guard(profile, full=True, current_chunk=name)
    _, context = _native()._context(profile['closed_native']['native_profile']['old_authority'])
    _, engine, helper, *_ = context
    index = _chunk_inventory(engine, helper, root, name)
    result = deepcopy(profile)
    result['closed_chunks'][name] = dict(acceptance=receipt_ref, parents=expected_parent_count,
        fingerprint=index.fingerprint, usage=_chunk_usage(index, root, name))
    guard(result, full=True)
    return result


def lock_paths(profile):
    _profile(profile)
    need(type(profile['lock_paths']) is list and len(profile['lock_paths']) == 3
         and len(set(profile['lock_paths'])) == 3, 'Three distinct original owner locks required')
    return list(profile['lock_paths'])
