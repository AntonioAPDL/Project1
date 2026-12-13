#!/usr/bin/env python3
"""Seal a physically closed, never-issued waiting campaign without resetting it.

This narrowly qualified handoff applies to the reviewed first dual-site worker.
Its frozen control-flow identity, the absent post-wait checkpoints and an empty
native store jointly prove zero issuance.  No stop, network, process launch,
source modification, deletion or acquisition permission is provided.

The output path is immutable and cannot be overwritten. This receipt proves
only this predecessor's zero issuance; it is not a globally consumable download
grant. Any future controller must separately exclude other live/spent native
grants, admit all preserved bytes and bind the receipt into its new authority.
No successor is created or resumed by either function.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import io
import marshal
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import types

MIB = 1024**2
MAX_FILE = 64*MIB
MAX_JSON = 16*MIB
MAX_FILES = 256
MAX_DIRECTORIES = 32
MAX_ROOT_BYTES = 64*MIB
# Reviewed frozen r01 controller. Later implementations need a new review;
# a self-reported WAITING_METADATA label cannot qualify arbitrary source code.
REVIEWED_CONTROLLER_SHA256 = '9bf3d44a1e9f5954fc257928997daef183a2f653709e1e212886627a2c387b8a'
SOURCES = frozenset(('run_gefs_dual_site.py', 'gefs_parallel_native.py',
    'prepare_gefs_dual_site.py', 'gefs_hummingbird.py', 'qualify_gefs_dual_site.py',
    'qualify_gefs_native_daily.py', 'gefs_mean_control_math.py', 'run_gefs_native_packet.py'))
FLAGS = dict(native_acquisition_authorized=False, new_HTTP_requests=0,
    native_requests_issued=0, source_adopted=False, input_release_promoted=False,
    fitting_authorized=False, model_fits_started=0, old_allowances_reset=False,
    old_namespace_modified=False, article_changed=False)
REQUIRED = frozenset(('campaign.authority.json', 'campaign.heartbeat.json',
    'campaign.launch.json', 'campaign.preflight.json', 'campaign.stderr.log',
    'campaign.stdout.log', 'campaign.watch.launch.json', 'campaign.watch.ready.json',
    'campaign.final.json', 'campaign.watch.final.json'))
ALLOWED_TOP = REQUIRED | frozenset(('campaign.preflight.r01.hold.json',
                                  'sources', 'hummingbird.fixture.package'))


def need(ok, message='ZERO_ISSUANCE_HANDOFF_REFUSED'):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def _stamp(s):
    return dict(device=s.st_dev, inode=s.st_ino, mode=s.st_mode, bytes=s.st_size,
                mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns,
                allocated_bytes=s.st_blocks*512)


def identity(path, cap=MAX_FILE):
    p = Path(path)
    need(p.is_absolute() and p.resolve() == p and not p.is_symlink(), 'Canonical nonsymlink evidence required')
    before = p.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
         'Finite single-link regular evidence required')
    h = hashlib.sha256()
    with os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        need(_stamp(os.fstat(stream.fileno())) == _stamp(before), 'Evidence changed before read')
        for raw in iter(lambda:stream.read(MIB), b''):
            h.update(raw)
        need(_stamp(os.fstat(stream.fileno())) == _stamp(before), 'Evidence changed during read')
    need(_stamp(p.lstat()) == _stamp(before), 'Evidence changed after read')
    return dict(path=str(p), bytes=before.st_size, sha256=h.hexdigest())


def checked(reference):
    need(type(reference) is dict and set(reference) == {'path', 'bytes', 'sha256'}
         and type(reference['path']) is str and type(reference['bytes']) is int
         and reference['bytes'] >= 0 and type(reference['sha256']) is str
         and re.fullmatch('[0-9a-f]{64}', reference['sha256']) is not None,
         'Exact typed reference required')
    need(identity(reference['path']) == reference, 'Bound handoff evidence changed')
    return Path(reference['path'])


def read(path):
    ref = identity(path, MAX_JSON)
    def pairs(rows):
        value = {}
        for key, item in rows:
            need(key not in value, 'Duplicate JSON key')
            value[key] = item
        return value
    def finite(raw):
        value = float(raw)
        need(math.isfinite(value), 'Nonfinite JSON')
        return value
    def no_constant(_):
        raise ValueError('Nonfinite JSON')
    value = json.loads(Path(path).read_bytes(), object_pairs_hook=pairs,
                       parse_float=finite, parse_constant=no_constant)
    need(type(value) is dict and identity(path, MAX_JSON) == ref, 'JSON evidence changed')
    return value


def closed_process(record):
    need(type(record) is dict and type(record['pid']) is int and record['pid'] > 0
         and type(record['start_ticks']) is int and type(record['argv']) is list,
         'Exact process witness required')
    path = Path('/proc')/str(record['pid'])/'stat'
    try:
        values = path.read_text().rsplit(')', 1)[1].split()
    except FileNotFoundError:
        return True
    need(len(values) > 19, 'Malformed process identity')
    need(int(values[19]) != record['start_ticks'] or values[0] in ('Z', 'X'),
         'Original campaign producer or watcher remains alive')
    return True


def inventory(root):
    root = Path(root)
    need(root.is_absolute() and root.resolve() == root and root.is_dir()
         and not root.is_symlink(), 'Canonical closed directory required')
    entries = []
    pending = [root]
    logical = allocated = files = directories = 0
    while pending:
        path = pending.pop()
        before = path.lstat()
        need(not stat.S_ISLNK(before.st_mode), 'Closed namespace symlink refused')
        if stat.S_ISDIR(before.st_mode):
            directories += 1
            need(directories <= MAX_DIRECTORIES, 'Closed directory bound exceeded')
            children = []
            with os.scandir(path) as stream:
                for entry in stream:
                    need(len(entries)+len(pending)+len(children) < MAX_FILES+MAX_DIRECTORIES,
                         'Closed namespace entry bound exceeded')
                    children.append(Path(entry.path))
            need(_stamp(before) == _stamp(path.lstat()), 'Closed directory changed during inventory')
            pending.extend(sorted(children, reverse=True))
            item = dict(path=str(path), kind='directory', stamp=_stamp(before))
        else:
            need(stat.S_ISREG(before.st_mode), 'Closed special file refused')
            files += 1
            need(files <= MAX_FILES, 'Closed file bound exceeded')
            ref = identity(path)
            need(_stamp(before) == _stamp(path.lstat()), 'Closed file changed during inventory')
            logical += ref['bytes']
            need(logical <= MAX_ROOT_BYTES, 'Closed logical inventory bound exceeded')
            item = dict(path=str(path), kind='file', identity=ref, stamp=_stamp(before))
        allocated += before.st_blocks*512
        entries.append(item)
    return dict(root=str(root), entries=sorted(entries, key=lambda x:x['path']),
        usage=dict(logical_bytes=logical, allocated_bytes=allocated, files=files,
                   directories=directories))



def _cache_code_equal(actual, expected, source_path):
    """Compare code without executing it, including metadata CodeType omits."""
    budget = dict(nodes=0, literal_bytes=0)
    def count(depth):
        budget['nodes'] += 1
        need(depth <= 128 and budget['nodes'] <= 200000, 'Bytecode structural bound exceeded')
    def constant_key(value, depth):
        count(depth)
        kind = type(value)
        if kind in (str, bytes):
            budget['literal_bytes'] += len(value)
            need(budget['literal_bytes'] <= 8*MIB, 'Bytecode literal bound exceeded')
            return (kind.__name__, value)
        if value is None or value is Ellipsis or kind in (bool, int):
            return (kind.__name__, repr(value))
        if kind is float:
            return ('float', value.hex())
        if kind is complex:
            return ('complex', value.real.hex(), value.imag.hex())
        if kind is tuple:
            return ('tuple', tuple(constant_key(item, depth+1) for item in value))
        if kind is frozenset:
            return ('frozenset', tuple(sorted((constant_key(item, depth+1) for item in value), key=repr)))
        need(False, 'Uncompiled bytecode constant type')
    def equal(left, right, depth):
        count(depth)
        need(type(left) is type(right), 'Bytecode structural type changed')
        if isinstance(right, types.CodeType):
            need(left.co_filename == right.co_filename == str(source_path),
                 'Bytecode compiled filename changed')
            for name in dir(right):
                if name.startswith('co_') and name != 'co_consts':
                    expected_value = getattr(right, name)
                    if not callable(expected_value):
                        equal(getattr(left, name), expected_value, depth+1)
            equal(left.co_consts, right.co_consts, depth+1)
            need(left == right, 'Bytecode compilation differs from pinned source')
        elif type(right) is tuple:
            need(len(left) == len(right), 'Bytecode constant tuple changed')
            for one, other in zip(left, right):
                equal(one, other, depth+1)
        else:
            need(constant_key(left, depth+1) == constant_key(right, depth+1),
                 'Bytecode compiled constant or metadata changed')
    equal(actual, expected, 0)


def validate_source_cache(source_root, source_refs):
    """Qualify only optional normal timestamp caches of the pinned sources.

    The header and literal file bounds precede marshal parsing. No cached code
    is imported or executed. Hashes plus full inventory preserve all caches;
    source registry and zero-issuance evidence retain their original meaning.
    """
    root = Path(source_root)
    directory = root/'__pycache__'
    if not directory.exists() and not directory.is_symlink():
        return dict(directory=None, files=[], code_executed=False)
    before = directory.lstat()
    need(directory.resolve() == directory and stat.S_ISDIR(before.st_mode)
         and not directory.is_symlink(), 'Only a regular source cache directory is allowed')
    table = {Path(ref['path']).stem+'.'+sys.implementation.cache_tag+'.pyc':ref
             for ref in source_refs}
    paths = []
    with os.scandir(directory) as stream:
        for entry in stream:
            need(len(paths) < len(table) and entry.name in table
                 and entry.is_file(follow_symlinks=False) and not entry.is_symlink(),
                 'Unknown or nonregular retained source bytecode cache')
            paths.append(Path(entry.path))
    need(_stamp(directory.lstat()) == _stamp(before), 'Source cache directory changed')
    records = []
    for path in sorted(paths):
        reference = identity(path, MIB)
        raw = path.read_bytes()
        need(len(raw) == reference['bytes'] and len(raw) >= 16
             and identity(path, MIB) == reference, 'Retained bytecode changed during read')
        source_ref = table[path.name]
        source_path = checked(source_ref)
        source_stat = source_path.lstat()
        need(raw[:4] == importlib.util.MAGIC_NUMBER
             and int.from_bytes(raw[4:8], 'little') == 0
             and int.from_bytes(raw[8:12], 'little') == int(source_stat.st_mtime) & 0xffffffff
             and int.from_bytes(raw[12:16], 'little') == source_ref['bytes'] & 0xffffffff,
             'Retained bytecode timestamp header differs from pinned source')
        source = source_path.read_bytes()
        need(identity(source_path) == source_ref, 'Pinned source changed during cache validation')
        payload = io.BytesIO(raw[16:])
        try:
            cached = marshal.load(payload)
            need(payload.tell() == len(raw)-16 and type(cached) is types.CodeType,
                 'Retained bytecode payload or trailing bytes differ')
            compiled = compile(source, str(source_path), 'exec', dont_inherit=True, optimize=0)
            _cache_code_equal(cached, compiled, source_path)
        except (EOFError, TypeError, ValueError, RecursionError) as error:
            raise ValueError('Retained bytecode does not equal pinned source compilation') from None
        need(identity(path, MIB) == reference and identity(source_path) == source_ref,
             'Retained bytecode or source changed after structural validation')
        records.append(dict(cache=reference, source=source_ref,
                            structural_compilation_equal=True, timestamp_header_equal=True,
                            absolute_nested_filenames_equal=True, code_executed=False))
    need(_stamp(directory.lstat()) == _stamp(before), 'Source cache directory changed')
    return dict(directory=dict(path=str(directory), stamp=_stamp(before)),
                files=records, code_executed=False)

def _validate(predecessor_root):
    root = Path(predecessor_root)
    authority_ref = identity(root/'campaign.authority.json')
    a = read(checked(authority_ref))
    need(a['kind'] == 'gefs_dual_site_campaign_v1' and a['root'] == str(root)
         and a['remote_configuration'] is None
         and a['remote_disposition'] == 'UNAVAILABLE_AUTHENTICATION_OR_CONFIGURATION',
         'Exact local-only waiting predecessor required')
    store = Path(a['store'])
    need(root != store and root not in store.parents and store not in root.parents,
         'Separate predecessor namespaces required')
    need(root.stat().st_dev == a['data_device'] and store.stat().st_dev == a['home_device']
         and a['data_device'] != a['home_device'], 'Bound predecessor filesystems changed')
    need(type(a['sources']) is list and len(a['sources']) == 8
         and {Path(r['path']).name for r in a['sources']} == SOURCES,
         'Exact frozen eight-source registry required')
    for ref in a['sources']:
        need(Path(ref['path']) == root/'sources'/Path(ref['path']).name,
             'Frozen source outside predecessor namespace')
        checked(ref)
    controller = next(ref for ref in a['sources'] if Path(ref['path']).name == 'run_gefs_dual_site.py')
    need(controller['sha256'] == REVIEWED_CONTROLLER_SHA256,
         'Unreviewed waiting-worker control-flow identity')
    source_names = {p.name for p in (root/'sources').iterdir()}
    need(SOURCES <= source_names and source_names <= SOURCES | {'__pycache__'},
         'Extra or missing predecessor source')
    source_cache = validate_source_cache(root/'sources', a['sources'])
    names = {p.name for p in root.iterdir()}
    need(REQUIRED <= names and names <= ALLOWED_TOP, 'Post-wait or unknown execution artifact exists')
    with os.scandir(store) as stream:
        need(next(stream, None) is None, 'Predecessor native store is not empty')
    proof = {}
    def document(name):
        ref = identity(root/name)
        proof[name] = ref
        return read(checked(ref))
    worker_launch = document('campaign.launch.json')
    watch_launch = document('campaign.watch.launch.json')
    ready = document('campaign.watch.ready.json')
    final = document('campaign.final.json')
    watch = document('campaign.watch.final.json')
    heartbeat = document('campaign.heartbeat.json')
    preflight = document('campaign.preflight.json')
    need(ready['watcher'] == watch_launch['watcher'], 'Independent watcher readiness differs from launch')
    worker = worker_launch['worker']
    watcher = watch_launch['watcher']
    for record, mode in ((worker, '--worker'), (watcher, '--watch')):
        need(record['argv'][1:] == ['-B', controller['path'], '--authority', authority_ref['path'], mode]
             and Path(record['argv'][0]).is_absolute(), 'Actual frozen process command differs')
        closed_process(record)
    need(final['status'] == 'HOLD' and final['phase'] == 'WAITING_METADATA'
         and final['category'] == 'WAIT_DEADLINE_OR_STOP' and final['error_type'] == 'ValueError'
         and type(final['accepted_fields']) is int and final['accepted_fields'] == 0
         and final['accepted'] == [] and final['remote_disposition'] == a['remote_disposition'],
         'Predecessor did not close cleanly at its original pre-issuance wait')
    need(watch['status'] == 'HOLD' and watch['worker_physically_closed'] is True
         and watch['signals'] == [] and watch['children'] == [] and watch['remote_cleanup'] == []
         and watch['final'] == proof['campaign.final.json'], 'Independent zero-child physical closure required')
    need(heartbeat['phase'] == 'WAITING_METADATA' and type(heartbeat['accepted_fields']) is int
         and heartbeat['accepted_fields'] == 0
         and type(heartbeat['metadata_requests_started_by_campaign']) is int
         and heartbeat['metadata_requests_started_by_campaign'] == 0,
         'Last durable heartbeat crossed the pre-issuance wait')
    need(preflight['status'] == 'PASS_ACTUAL_OFFLINE_CAMPAIGN_PREFLIGHT'
         and preflight['authority'] == authority_ref and preflight['sources'] == a['sources']
         and preflight['fixture_package'] == a['remote_fixture_package']
         and type(preflight['actual_HTTP_requests']) is int and preflight['actual_HTTP_requests'] == 0
         and preflight['metadata_unchanged'] is True
         and preflight['network_and_child_audit_block'] is True,
         'Actual source-bound offline predecessor preflight required')
    for value in (a, final, watch, heartbeat, preflight):
        for key in ('source_adopted', 'input_release_promoted', 'fitting_authorized',
                    'old_allowances_reset', 'article_changed'):
            need(value.get(key) is False, 'Predecessor preservation flags changed')
        need(type(value.get('model_fits_started')) is int and value['model_fits_started'] == 0,
             'Predecessor fit counter changed')
    external = [a['qualification'], a['metadata_authority'], preflight['interpreter']]
    for ref in external:
        checked(ref)
    q = read(a['qualification']['path'])
    need(q['status'] == 'PASS_OFFLINE_FIXTURE' and type(q['actual_HTTP_requests']) is int
         and q['actual_HTTP_requests'] == 0
         and q['source_identity_pre_post_equal'] is True and q['network_and_subprocess_audit_block'] is True,
         'Predecessor numerical qualification changed')
    checked(q['fixture'])
    external.append(q['fixture'])
    checked(a['remote_fixture_package'])
    # The entire retained package is included in the immutable inventory. Its
    # native-looking files are named retained fixtures, not acquisition outputs.
    package = read(a['remote_fixture_package']['path'])
    need(package['entrypoint'] == 'sources/qualify_gefs_dual_site.py'
         and package['archive_requests_made'] is False and package['slurm_jobs_submitted'] is False,
         'Predecessor package has execution authority')
    package_root = Path(a['remote_fixture_package']['path']).parent
    members = package['members']
    need(type(members) is list and len(members) == 41, 'Exact retained fixture package required')
    expected_package = {'package.json'}
    source_table = {Path(ref['path']).name:ref for ref in a['sources']}
    fixture_count = source_count = 0
    for member in members:
        need(type(member) is dict and set(member) == {'path', 'bytes', 'sha256', 'role'}
             and type(member['path']) is str and re.fullmatch(r'(sources|fixtures)/[A-Za-z0-9_.=-]+', member['path'])
             and member['path'] not in expected_package, 'Unsafe or duplicate package member')
        expected_package.add(member['path'])
        ref = identity(package_root/member['path'])
        need(type(member['bytes']) is int and all(ref[k] == member[k] for k in ('bytes', 'sha256')),
             'Retained package member changed')
        name = Path(member['path']).name
        if member['role'] == 'source':
            source_count += 1
            need(member['path'] == 'sources/'+name and name in source_table
                 and all(member[k] == source_table[name][k] for k in ('bytes', 'sha256')),
                 'Package numerical source differs from frozen predecessor')
        else:
            fixture_count += 1
            need(member['role'] == 'fixture' and member['path'].startswith('fixtures/')
                 and (name == 'fixture.json' or re.fullmatch('[0-9a-f]{64}\\.grib2', name)),
                 'Only named retained native fixtures are allowed')
            if name == 'fixture.json':
                need(all(member[k] == q['fixture'][k] for k in ('bytes', 'sha256')),
                     'Retained fixture document differs from actual qualification')
    need(source_count == 8 and fixture_count == 33 and 'fixtures/fixture.json' in expected_package,
         'Retained fixture package source/fixture count differs')
    package_inventory = inventory(package_root)
    actual_package = {str(Path(item['path']).relative_to(package_root))
                      for item in package_inventory['entries'] if item['kind'] == 'file'}
    need(actual_package == expected_package, 'Unmanifested retained package artifact')
    for record in (worker, watcher):
        need(Path(record['argv'][0]).resolve() == Path(preflight['interpreter']['path']),
             'Original interpreter command differs from bounded preflight')
    control_inventory = inventory(root)
    store_inventory = inventory(store)
    for ref in a['sources']:
        checked(ref)
    for record in source_cache['files']:
        checked(record['cache'])
    if source_cache['directory'] is not None:
        need(_stamp(Path(source_cache['directory']['path']).lstat()) == source_cache['directory']['stamp'],
             'Source cache directory changed after inventory')
    need(store_inventory['usage']['files'] == 0 and store_inventory['usage']['directories'] == 1,
         'Native namespace contains unaccounted entries')
    return dict(authority=authority_ref, source_contract=controller, proof=proof,
        process_witnesses=[worker, watcher], external_evidence=external,
        retained_source_bytecode_cache=source_cache,
        control_inventory=control_inventory, store_inventory=store_inventory,
        zero_issuance_basis='REVIEWED_FROZEN_PHASE_ORDER_AND_ABSENT_POST_WAIT_CHECKPOINTS_AND_EMPTY_STORE')


def _usage(value):
    control = value['control_inventory']['usage']
    store = value['store_inventory']['usage']
    return dict(control=control, store=store,
        aggregate={key:control[key]+store[key] for key in control})


def seal_handoff(predecessor_root, output_path):
    root = Path(predecessor_root)
    output = Path(output_path)
    need(output.is_absolute() and output.parent.resolve() == output.parent
         and output.parent.is_dir() and not output.exists(), 'New immutable handoff output required')
    first = _validate(root)
    store = Path(first['store_inventory']['root'])
    need(root != output and root not in output.parents and store != output and store not in output.parents,
         'Handoff output must preserve both predecessor namespaces unchanged')
    need(_validate(root) == first, 'Closed predecessor changed during handoff preparation')
    value = dict(kind='gefs_dual_site_closed_zero_issuance_handoff_v1',
        status='PASS_CLOSED_ZERO_ISSUANCE_HANDOFF', predecessor_root=str(root),
        predecessor_store=str(store), helper_source=identity(Path(__file__).resolve()),
        evidence=first, usage=_usage(first), prior_native_requests=0,
        prior_remote_jobs=0, all_original_processes_physically_closed=True,
        all_old_files_preserved=True, **FLAGS)
    raw = canonical(value)
    need(len(raw) <= MAX_JSON, 'Finite handoff output exceeded')
    with output.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return identity(output)


def verify_handoff(reference):
    value = read(checked(reference))
    need(value['kind'] == 'gefs_dual_site_closed_zero_issuance_handoff_v1'
         and value['status'] == 'PASS_CLOSED_ZERO_ISSUANCE_HANDOFF'
         and type(value['prior_native_requests']) is int and type(value['prior_remote_jobs']) is int
         and value['prior_native_requests'] == value['prior_remote_jobs'] == 0
         and value['all_original_processes_physically_closed'] is True
         and value['all_old_files_preserved'] is True, 'Exact closed handoff required')
    for key, expected in FLAGS.items():
        need(type(value.get(key)) is type(expected) and value[key] == expected,
             'Handoff cannot reset allowances or grant acquisition')
    source = identity(Path(__file__).resolve())
    checked(value['helper_source'])
    need(all(source[key] == value['helper_source'][key] for key in ('bytes', 'sha256')),
         'Handoff verifier implementation changed')
    fresh = _validate(Path(value['predecessor_root']))
    need(fresh == value['evidence'] and _usage(fresh) == value['usage']
         and fresh['store_inventory']['root'] == value['predecessor_store'],
         'Closed predecessor inventory or allocated usage changed')
    return value['usage']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--predecessor-root', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    if args.verify:
        result = verify_handoff(identity(args.verify))
    else:
        need(args.predecessor_root is not None and args.output is not None, 'Root and output are required')
        result = seal_handoff(args.predecessor_root, args.output)
    print(json.dumps(result, sort_keys=True))
