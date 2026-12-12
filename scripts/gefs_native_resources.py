#!/usr/bin/env python3
"""Finite native-packet storage checks, independent of expired HTTP grants.

The old closed allocation is inspected through its frozen pure inventory and
logical checks. No old admission clock is consulted or renewed. A full guard
revalidates that closed tree; a hot guard deliberately reports that it does not.
Hot checks are for one finite worker holding the three original weather locks,
between full checks at complete-day boundaries. This module has no network,
credential, subprocess, source-adoption or model-fitting interface.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import time

MIB = 1024**2
GIB = 1024**3
FIELDS = ('logical_bytes', 'allocated_bytes', 'file_allocated_bytes', 'files', 'entries')
OLD_AUTHORITY = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/'
                     'gefs_partial_continuation_20261212_r02/resource.authority.json')
OLD_AUTHORITY_SHA256 = '2d87584d18dca8881be0057e5b65c4c431f8d61803610a159c0327a3786a6d29'
NATIVE_LOGICAL_CAP = 320*MIB
NATIVE_PHYSICAL_CAP = 336*MIB
CONTROL_CAP = 32*MIB
FILE_CAP = 4096
DIRECTORY_CAP = 32
PENDING_CAP = 2*MIB
ALLOCATION_PADDING = FILE_CAP*4096+DIRECTORY_CAP*65536
_CONTEXTS = {}


def need(ok, message='NATIVE_RESOURCE_REFUSED'):
    if not ok:
        raise ValueError(message)


def integer(value):
    need(type(value) is int and value >= 0, 'Exact nonnegative integer required')
    return value


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def _stamp(row):
    return (row.st_dev, row.st_ino, row.st_mode, row.st_nlink, row.st_size,
            row.st_mtime_ns, row.st_ctime_ns, row.st_blocks)


def identity(path, maximum=2*MIB):
    path = Path(path)
    need(path.is_absolute() and path == path.resolve() and not path.is_symlink(),
         'Canonical resource reference required')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= maximum,
         'Bounded unaliased regular resource reference required')
    digest = hashlib.sha256(); size = 0
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, 'rb') as stream:
        need(_stamp(os.fstat(stream.fileno())) == _stamp(before), 'Resource replaced before open')
        while True:
            block = stream.read(min(MIB, maximum-size+1))
            if not block:
                break
            size += len(block); need(size <= maximum); digest.update(block)
        need(_stamp(os.fstat(stream.fileno())) == _stamp(before), 'Resource changed during read')
    need(_stamp(path.lstat()) == _stamp(before) and size == before.st_size,
         'Resource changed during identity check')
    return dict(path=str(path), bytes=size, sha256=digest.hexdigest())


def checked(ref, maximum=2*MIB):
    need(type(ref) is dict and set(ref) == {'path', 'bytes', 'sha256'}, 'Exact reference required')
    integer(ref['bytes']); need(ref['bytes'] <= maximum)
    need(identity(ref['path'], maximum) == ref, 'Bound resource identity changed')
    return Path(ref['path'])


def read(path, maximum=2*MIB, *, padded=False):
    ref = identity(path, maximum)
    raw = Path(path).read_bytes()
    need(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'])
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, 'Duplicate JSON resource key'); result[key] = value
        return result
    value = json.loads(raw.rstrip(b'\0') if padded else raw, object_pairs_hook=pairs,
                       parse_constant=lambda _: need(False, 'Nonfinite JSON resource value'))
    canonical(value); need(identity(path, maximum) == ref)
    return value


def usage(value):
    need(type(value) is dict and set(value) == set(FIELDS), 'Complete resource measurement required')
    for key in FIELDS:
        integer(value[key])
    need(value['entries'] >= value['files'] and value['allocated_bytes'] >= value['file_allocated_bytes'])
    return value


def _sum(left, right, sign=1):
    result = {key: left[key]+sign*right[key] for key in FIELDS}
    return usage(result)


def _raw_roots(root):
    return [str(Path(root)/stage/'native') for stage in ('pilot', 'remaining')]


def _control_bytes(root, native):
    """Only exact content-addressed raw output directories escape control cap.

    The controller separately verifies GRIB framing and content hashes. This
    resource classification checks actual inode size and names; a similarly
    named file elsewhere is always a control. No caller-supplied credit is used.
    """
    raw_bytes = 0
    for text in _raw_roots(root):
        directory = Path(text)
        need(not directory.is_symlink(), 'Native payload directory is a symlink')
        if not directory.exists():
            continue
        need(directory.is_dir(), 'Native payload directory is not a directory')
        with os.scandir(directory) as iterator:
            for entry in iterator:
                need(re.fullmatch(r'[0-9a-f]{64}\.grib2', entry.name) is not None,
                     'Undeclared entry in exact native payload directory')
                row = entry.stat(follow_symlinks=False)
                need(stat.S_ISREG(row.st_mode) and row.st_nlink == 1 and 20 <= row.st_size <= PENDING_CAP,
                     'Native payload is not a bounded unaliased field')
                raw_bytes += row.st_size
    need(raw_bytes <= native['logical_bytes'], 'Native payload classification exceeds root usage')
    return native['logical_bytes']-raw_bytes


def native_decision(*, free_bytes, candidate, native, inherited_components,
                    incoming=0, control_bytes=0):
    """Pure disjoint-union arithmetic; new logical growth is reserved once."""
    integer(free_bytes); integer(incoming); integer(control_bytes)
    usage(candidate); usage(native)
    need(incoming <= PENDING_CAP, 'Native pending-write cap exceeded')
    need(native['logical_bytes']+incoming <= NATIVE_LOGICAL_CAP, 'Native logical cap exceeded')
    need(native['allocated_bytes']+((incoming+4095)//4096)*4096 <= NATIVE_PHYSICAL_CAP,
         'Native physical cap exceeded')
    need(control_bytes <= CONTROL_CAP, 'Native control cap exceeded')
    need(native['files'] <= FILE_CAP and native['entries']-native['files'] <= DIRECTORY_CAP,
         'Native file/directory cap exceeded')
    need(candidate['logical_bytes']+incoming <= 4*GIB, 'Aggregate candidate cap exceeded')
    need(native['allocated_bytes']-native['logical_bytes'] <= ALLOCATION_PADDING,
         'Native allocation padding exceeded')
    required_keys = {'untouched_free_reserve_bytes', 'full_uncredited_campaign_reservation_bytes',
        'unused_candidate_union_bytes', 'scratch_reservation_bytes', 'metadata_allocation_padding_bytes',
        'new_control_full_physical_allocation_bytes', 'incoming_physical_exposure_bytes'}
    need(type(inherited_components) is dict and set(inherited_components) == required_keys,
         'Exact inherited reserve components required')
    for value in inherited_components.values():
        integer(value)
    need(inherited_components['untouched_free_reserve_bytes'] == 30*GIB
         and inherited_components['full_uncredited_campaign_reservation_bytes'] == 40*GIB
         and inherited_components['scratch_reservation_bytes'] == 320*MIB
         and inherited_components['metadata_allocation_padding_bytes'] == 800*4096+12*65536
         and inherited_components['new_control_full_physical_allocation_bytes'] == 4*MIB
         and inherited_components['incoming_physical_exposure_bytes'] == 0,
         'An inherited obligation was changed')
    components = dict(inherited_components)
    components['unused_candidate_union_bytes'] = 4*GIB-min(candidate['logical_bytes'], candidate['allocated_bytes'])
    components['native_allocation_padding_bytes'] = ALLOCATION_PADDING
    components['native_pending_physical_exposure_bytes'] = (
        ((incoming+4095)//4096)*4096+65536 if incoming else 0)
    required = sum(components.values())
    need(free_bytes >= required, 'Native disjoint-union free-space reserve does not fit')
    return dict(status='ALLOW', policy_kind='gefs_native_disjoint_union_resources_v1',
        free_bytes=free_bytes, free_required=required, headroom_bytes=free_bytes-required,
        components=components, native=native, candidate=candidate, incoming=incoming,
        control_bytes=control_bytes, native_future_growth_inside_candidate_union=True,
        full_campaign_reservation_preserved=True, campaign_credit_bytes=0,
        old_logical_caps_preserved=True, old_grants_renewed=False,
        source_adopted=False, input_release_promoted=False, fitting_authorized=False)


def _context(authority_ref):
    key = (authority_ref['path'], authority_ref['sha256'])
    if key not in _CONTEXTS:
        authority = read(checked(authority_ref, 256*1024), 256*1024)
        source = checked(authority['source'])
        spec = importlib.util.spec_from_file_location('_native_closed_partial_resources', source)
        partial = importlib.util.module_from_spec(spec); spec.loader.exec_module(partial)
        _CONTEXTS[key] = (partial, partial._context())
    return _CONTEXTS[key]


def _closed_process(witness):
    integer(witness['pid']); integer(witness['start_ticks'])
    try:
        values = (Path('/proc')/str(witness['pid'])/'stat').read_text().rsplit(')', 1)[1].split()
    except FileNotFoundError:
        return True
    return int(values[19]) != witness['start_ticks'] or values[0] in ('Z', 'X')


def _closed_packet(root):
    refs = {}; values = {}
    for name in ('parent.final.json', 'watch.final.json', 'parent.started.json', 'watch.launch.json',
                 *('batch%02d.%s.json' % (i, suffix) for i in (1, 2, 3) for suffix in ('launch', 'exit', 'accepted'))):
        refs[name] = identity(root/name, 128*1024)
        values[name] = read(root/name, 128*1024, padded=True)
    need(values['parent.final.json']['status'] == 'ALL_THREE_BATCHES_CLOSED'
         and values['parent.final.json']['completed_batch_numbers'] == [1, 2, 3]
         and values['watch.final.json']['status'] == 'CLOSED_OBSERVATION'
         and values['watch.final.json']['signal_events'] == [], 'Original packet did not close normally')
    processes = [values[name]['process'] for name in ('parent.started.json', 'watch.launch.json')]
    for i in (1, 2, 3):
        launch = values['batch%02d.launch.json' % i]
        exit_value = values['batch%02d.exit.json' % i]
        need(exit_value['exit_code'] == 0 and exit_value['launch'] == launch,
             'Original child exit differs from its launch')
        processes.append(launch['process'])
    need(all(_closed_process(row) for row in processes), 'Original metadata process still live')
    return dict(refs=refs, processes=processes, physically_closed=True)


def prepare_profile(oldauthority, newroot):
    """Fresh read-only profile; does not create a directory or HTTP authority."""
    started = time.monotonic(); oldauthority = Path(oldauthority); newroot = Path(newroot)
    authority_ref = identity(oldauthority, 256*1024)
    need(oldauthority == OLD_AUTHORITY and authority_ref['sha256'] == OLD_AUTHORITY_SHA256,
         'Exact closed metadata authority required')
    need(newroot.is_absolute() and newroot == newroot.resolve() and not newroot.is_symlink()
         and newroot.parent == oldauthority.parent.parent and newroot.name.startswith('gefs_native_qualification_'),
         'Separate exact native runtime namespace required')
    closed = _closed_packet(oldauthority.parent)
    partial, context = _context(authority_ref)
    resources, engine, helper, baseline, manifest, consumer, legacy_profile = context
    authority = read(oldauthority, 256*1024)
    for ref in authority['source_copies']:
        partial.checked(ref)
    diagnosis = authority['cold_diagnosis']; prior = engine.unowned_evidence(helper)
    groups = {name: list(roots) for name, roots in diagnosis['groups'].items()}
    need(not any(newroot == Path(root) or newroot in Path(root).parents or Path(root) in newroot.parents
                 for root in groups['aggregate_candidate']), 'New native root overlaps old allocation')
    groups['aggregate_candidate'].append(str(newroot)); groups['native'] = [str(newroot)]
    groups['native_control'] = [str(newroot)]
    index = engine.Inventory(helper, groups, [str(newroot)])
    old_spec = partial.bound(authority['spec'], 128*1024)
    assessment = partial._logical_and_union(context, old_spec, prior, index,
                                          diagnosis['values']['metadata'], 0, 0)
    native = index.full('native'); candidate = index.full('aggregate_candidate')
    closed_candidate = _sum(candidate, native, -1)
    need(closed_candidate['logical_bytes']+NATIVE_LOGICAL_CAP <= 4*GIB,
         'Whole finite native-root allowance does not fit candidate cap')
    result = dict(kind='gefs_native_closed_resource_profile_v1', created_utc=datetime.now(timezone.utc).isoformat(),
        old_authority=authority_ref, old_source=authority['source'], old_spec=authority['spec'],
        new_root=str(newroot), groups=groups, closed_fingerprint=index.fingerprint,
        closed_candidate=closed_candidate, old_prior=prior, old_metadata_baseline=diagnosis['values']['metadata'],
        inherited_components=assessment['components'], old_closed_packet=closed,
        lock_paths=sorted(engine.expected_locks(manifest)),
        caps=dict(logical_bytes=NATIVE_LOGICAL_CAP, allocated_bytes=NATIVE_PHYSICAL_CAP,
                  control_bytes=CONTROL_CAP, files=FILE_CAP, directories=DIRECTORY_CAP,
                  pending_bytes=PENDING_CAP), resource_source=identity(Path(__file__).resolve()),
        old_clocks_consulted=False, old_grants_renewed=False, network_authorized=False,
        source_adopted=False, fitting_authorized=False)
    result['initial_assessment'] = native_decision(free_bytes=shutil.disk_usage(newroot.parent).free,
        candidate=candidate, native=native, inherited_components=assessment['components'],
        control_bytes=_control_bytes(newroot, native))
    result['elapsed_seconds'] = time.monotonic()-started
    return result


def _profile(profile):
    need(type(profile) is dict and profile['kind'] == 'gefs_native_closed_resource_profile_v1')
    need(profile['caps'] == dict(logical_bytes=NATIVE_LOGICAL_CAP, allocated_bytes=NATIVE_PHYSICAL_CAP,
        control_bytes=CONTROL_CAP, files=FILE_CAP, directories=DIRECTORY_CAP, pending_bytes=PENDING_CAP),
        'Native resource caps changed')
    need(profile['old_authority']['path'] == str(OLD_AUTHORITY)
         and profile['old_authority']['sha256'] == OLD_AUTHORITY_SHA256,
         'Closed metadata authority changed')
    need(profile['network_authorized'] is False and profile['fitting_authorized'] is False
         and profile['old_grants_renewed'] is False, 'Resource profile is not HTTP or fitting authority')
    return profile


def _hot_locks(paths):
    """Observe the actual three retained exclusive FLOCKs in this process."""
    need(type(paths) is list and len(paths) == len(set(paths)) == 3,
         'Three distinct original owner locks required')
    wanted = {}
    for text in paths:
        path = Path(text)
        need(path.is_absolute() and path == path.resolve() and not path.is_symlink(),
             'Canonical original owner lock required')
        row = path.lstat()
        need(stat.S_ISREG(row.st_mode) and row.st_nlink == 1, 'Unaliased original owner lock required')
        wanted[(row.st_dev, row.st_ino)] = text
    need(len(wanted) == 3, 'Distinct original owner lock inodes required')
    observed = {}; directory = Path('/proc/self/fd')
    names = list(directory.iterdir()); need(len(names) <= 256, 'Bounded worker descriptor set required')
    for name in names:
        try:
            descriptor = int(name.name); row = os.fstat(descriptor)
        except (ValueError, OSError):
            continue
        marker = row.st_dev, row.st_ino
        if marker not in wanted:
            continue
        info = Path('/proc/self/fdinfo')/name.name
        with info.open() as stream:
            raw = stream.read(65537)
        need(len(raw) <= 65536, 'Bounded owner-lock descriptor evidence required')
        expression = (r'^lock:\s+\d+:\s+FLOCK\s+ADVISORY\s+WRITE\s+'
            +str(os.getpid())+r'\s+([0-9a-fA-F]+):([0-9a-fA-F]+):(\d+)\s+0\s+EOF\s*$')
        matches = [re.fullmatch(expression, line) for line in raw.splitlines() if line.startswith('lock:')]
        matches = [match for match in matches if match]
        if len(matches) == 1:
            match = matches[0]
            need((int(match[1], 16), int(match[2], 16), int(match[3])) ==
                 (os.major(row.st_dev), os.minor(row.st_dev), row.st_ino),
                 'Kernel original owner-lock identity differs')
            path_row = Path(wanted[marker]).lstat()
            need((path_row.st_dev, path_row.st_ino, path_row.st_nlink) == (*marker, 1),
                 'Original owner lock path changed')
            observed[wanted[marker]] = descriptor
    need(set(observed) == set(paths), 'Hot native check requires actual three original FLOCKs')
    return observed


def guard(profile, incoming=0, *, full=True, control_bytes=None):
    """Fresh free/native checks; full=True additionally replays closed-tree caps.

    A caller must retain the original locks for hot checks and perform full
    guards before/after each day. Source/HTTP authority checks belong to the
    caller. Actual controls exclude only the two content-addressed raw output
    directories. An optional ``control_bytes`` must match this measurement;
    it cannot create a storage credit.
    """
    started = time.monotonic(); _profile(profile); integer(incoming)
    partial, context = _context(profile['old_authority'])
    _, engine, helper, *_ = context
    root = Path(profile['new_root'])
    if full:
        checked(profile['old_authority'], 256*1024)
        for ref in profile['old_closed_packet']['refs'].values():
            checked(ref, 128*1024)
        need(all(_closed_process(row) for row in profile['old_closed_packet']['processes']),
             'Original metadata process reopened')
        index = engine.Inventory(helper, profile['groups'], [str(root)])
        need(index.fingerprint == profile['closed_fingerprint'], 'Closed resource tree changed')
        old_spec = partial.bound(profile['old_spec'], 128*1024)
        old = partial._logical_and_union(context, old_spec, profile['old_prior'], index,
                                        profile['old_metadata_baseline'], 0, 0)
        candidate = index.full('aggregate_candidate'); native = index.full('native')
        inherited = old['components']
        need(_sum(candidate, native, -1) == profile['closed_candidate'], 'Closed candidate usage changed')
    else:
        _hot_locks(profile['lock_paths'])
        index = engine.Inventory(helper, {'native': [str(root)]}, [str(root)],
                                 maximum_entries=FILE_CAP+DIRECTORY_CAP+2)
        native = index.full('native'); candidate = _sum(profile['closed_candidate'], native)
        inherited = profile['inherited_components']
    measured_controls = _control_bytes(root, native)
    need(control_bytes is None or control_bytes == measured_controls,
         'Caller control-byte count differs from actual classified files')
    control_bytes = measured_controls
    result = native_decision(free_bytes=shutil.disk_usage(root.parent).free, candidate=candidate,
        native=native, inherited_components=inherited, incoming=incoming, control_bytes=control_bytes)
    result.update(full_closed_tree_revalidated=full, fresh_native_tree_inventory=True,
        fresh_free_space_observed=True, original_owner_locks_required_for_hot_check=not full,
        entries=index.entries, elapsed_seconds=time.monotonic()-started)
    return result


def lock_paths(profile):
    _profile(profile)
    need(type(profile['lock_paths']) is list and len(profile['lock_paths']) == 3
         and len(set(profile['lock_paths'])) == 3, 'Three distinct original owner locks required')
    return list(profile['lock_paths'])
