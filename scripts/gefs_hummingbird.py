#!/usr/bin/env python3
"""Offline package, Slurm rendering and return-custody helpers for public GEFS.

This module does not connect, submit, cancel or download anything. Its only
execution mode is a source-bound entry point intended for a Slurm compute job.
Earthdata/GDEX credentials, home-directory copies and arbitrary login commands
are outside this interface.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import shlex
import stat
import subprocess
import sys
import time

MIB = 1024**2
MAX_PACKAGE_BYTES = 64 * MIB
MAX_MEMBER_BYTES = 16 * MIB
MAX_MEMBERS = 128
HOSTS = frozenset(('hb.ucsc.edu', 'hbfeeder.ucsc.edu'))
FLAGS = dict(archive_requests_made=False, slurm_jobs_submitted=False,
             fitting_authorized=False, source_adopted=False)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def relative(value):
    require(isinstance(value, str) and 0 < len(value) <= 200
            and re.fullmatch(r'[A-Za-z0-9_./=-]+', value), 'Unsafe relative member path')
    path = PurePosixPath(value)
    require(not path.is_absolute() and path.as_posix() == value
            and all(x not in ('.', '..', '') for x in path.parts), 'Relative member traversal refused')
    return value


def remote_path(value):
    require(isinstance(value, str) and len(value) <= 350
            and re.fullmatch(r'/(?:hb|home|scratch|data|usr|opt|mnt/beegfs/home)/[A-Za-z0-9_./=-]+', value),
            'Explicit safe absolute remote path required')
    path = PurePosixPath(value)
    require(path.as_posix() == value and '..' not in path.parts,
            'Remote path traversal refused')
    return value


def token(value, name='scheduler token'):
    require(isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', value),
            'Unsafe '+name)
    return value


def identity(path, cap=MAX_MEMBER_BYTES):
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path, 'Absolute unaliased file required')
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
            'Bounded single-link regular file required')
    with path.open('rb') as stream:
        raw = stream.read(cap+1)
        opened = os.fstat(stream.fileno())
    after = path.lstat()
    stamp = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    require(stamp(before) == stamp(opened) == stamp(after) and len(raw) == before.st_size,
            'File changed during binding')
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_json(path):
    before = identity(path)
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    value = json.loads(Path(path).read_bytes(), object_pairs_hook=pairs,
                       parse_constant=lambda _: require(False, 'Nonfinite JSON'))
    require(identity(path) == before, 'JSON source changed')
    return value


def _new(path, raw):
    require(len(raw) <= MAX_MEMBER_BYTES, 'New file cap exceeded')
    path = Path(path)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(str(path.parent), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return identity(path)


def _tree_files(root, *, max_files, max_dirs):
    """Bound discovery itself, including empty directories and special files."""
    pending = [Path(root)]; result = []; directories = 0
    while pending:
        directory = pending.pop()
        require(not directory.is_symlink() and directory.resolve() == directory,
                'Unaliased package/return directory required')
        with os.scandir(directory) as entries:
            for entry in entries:
                require(not entry.is_symlink(), 'Package/return symlink refused')
                path = Path(entry.path)
                relative(path.relative_to(root).as_posix())
                if entry.is_dir(follow_symlinks=False):
                    directories += 1
                    require(directories <= max_dirs, 'Directory discovery cap exceeded')
                    pending.append(path)
                else:
                    require(entry.is_file(follow_symlinks=False), 'Special member refused')
                    result.append(path.relative_to(root).as_posix())
                    require(len(result) <= max_files, 'File discovery cap exceeded')
    return set(result)


def _ref(value):
    require(type(value) is dict and set(value) == {'path', 'bytes', 'sha256'}, 'Exact file reference required')
    require(type(value['bytes']) is int and value['bytes'] >= 0
            and isinstance(value['sha256'], str) and re.fullmatch('[0-9a-f]{64}', value['sha256']),
            'Invalid file reference')
    require(identity(value['path']) == value, 'Bound source changed')
    return value


def _arguments(arguments):
    require(type(arguments) in (list, tuple) and len(arguments) <= 64, 'Bounded explicit arguments required')
    result = []
    for arg in arguments:
        require(isinstance(arg, str) and len(arg) <= 2048 and '\x00' not in arg
                and '\n' not in arg and '\r' not in arg, 'Unsafe or oversized argument')
        stripped = arg.replace('{PACKAGE_ROOT}', '').replace('{OUTPUT_ROOT}', '')
        require('{' not in stripped and '}' not in stripped, 'Unknown portable placeholder')
        result.append(arg)
    require(sum(map(len, result)) <= 16384, 'Argument total exceeded')
    return result


def prepare_remote_package(source_refs, destination, *, batch_path=None,
                           fixture_refs=(), entrypoint, arguments=()):
    """Freeze only explicitly named public sources, batch and native fixtures.

    Returned manifest members are portable relative names. No directory walk,
    glob, source import, dependency resolver or credential lookup is performed.
    The fixed verification runner is included under its own source identity.
    """
    destination = Path(destination)
    require(destination.is_absolute() and destination.resolve() == destination
            and not destination.exists() and destination.parent.is_dir(), 'New unaliased package root required')
    require(type(source_refs) in (list, tuple) and 0 < len(source_refs) <= 48, 'Explicit bounded sources required')
    arguments = _arguments(arguments)
    pending = []
    names = set()
    sources = list(source_refs)
    runner = identity(Path(__file__).resolve())
    if not any(Path(x.get('path', '')).name == 'gefs_hummingbird.py' for x in sources):
        sources.append(runner)
    for value in sources:
        ref = _ref(value)
        name = Path(ref['path']).name
        require(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*\.py', name), 'Only explicit Python source names allowed')
        require(name not in names, 'Duplicate source basename')
        require(name != 'gefs_hummingbird.py' or ref == runner, 'Verification runner substitution refused')
        names.add(name)
        pending.append(('sources/'+name, ref, 'source'))
    require(isinstance(entrypoint, str) and entrypoint in names
            and entrypoint != 'gefs_hummingbird.py', 'Explicit packaged entry point required')
    require(type(fixture_refs) in (list, tuple) and len(fixture_refs) <= 64, 'Bounded fixture list required')
    for value in fixture_refs:
        ref = _ref(value)
        name = Path(ref['path']).name
        require(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.=-]{0,127}', name)
                and not name.startswith('.') and name not in names, 'Unsafe or duplicate fixture name')
        names.add(name)
        pending.append(('fixtures/'+name, ref, 'fixture'))
    if batch_path is not None:
        batch = read_json(batch_path)
        require(Path(batch_path).read_bytes() == canonical(batch), 'Canonical core batch required')
        pending.append(('batch.json', identity(batch_path), 'batch'))
    require(len(pending) <= MAX_MEMBERS and sum(x[1]['bytes'] for x in pending) <= MAX_PACKAGE_BYTES-MIB,
            'Package member/byte cap exceeded')
    # All input identities and admission checks precede the first mutation.
    destination.mkdir(mode=0o700)
    (destination/'sources').mkdir(mode=0o700)
    if fixture_refs:
        (destination/'fixtures').mkdir(mode=0o700)
    members = []
    for name, ref, role in pending:
        raw = Path(ref['path']).read_bytes()
        require(identity(ref['path']) == ref and hashlib.sha256(raw).hexdigest() == ref['sha256'],
                'Source changed before copy')
        actual = _new(destination/name, raw)
        members.append(dict(path=name, bytes=actual['bytes'], sha256=actual['sha256'], role=role))
    manifest = dict(kind='gefs_hummingbird_package_v1', entrypoint='sources/'+entrypoint,
                    arguments=arguments, members=members, package_bytes=sum(x['bytes'] for x in members),
                    **FLAGS)
    _new(destination/'package.json', canonical(manifest))
    verify_package(destination)
    return manifest


def verify_package(root, *, expected_manifest_sha256=None):
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir(), 'Unaliased package root required')
    manifest_ref = identity(root/'package.json', MIB)
    if expected_manifest_sha256 is not None:
        require(manifest_ref['sha256'] == expected_manifest_sha256, 'Package manifest changed')
    manifest = read_json(root/'package.json')
    require(manifest.get('kind') == 'gefs_hummingbird_package_v1'
            and all(manifest.get(k) is v for k, v in FLAGS.items()), 'Wrong package kind or authority')
    _arguments(manifest['arguments'])
    members = manifest['members']
    require(type(members) is list and 1 < len(members) <= MAX_MEMBERS, 'Package member cap exceeded')
    seen = set()
    total = 0
    for member in members:
        require(type(member) is dict and set(member) == {'path', 'bytes', 'sha256', 'role'}, 'Exact package member required')
        name = relative(member['path'])
        require(name not in seen and member['role'] in ('source', 'fixture', 'batch'), 'Duplicate or invalid package member')
        seen.add(name)
        actual = identity(root/name)
        require({k: actual[k] for k in ('bytes', 'sha256')} == {k: member[k] for k in ('bytes', 'sha256')},
                'Package member changed')
        total += actual['bytes']
    require(total == manifest['package_bytes'] and total <= MAX_PACKAGE_BYTES-MIB, 'Package byte reconciliation failed')
    require(manifest['entrypoint'] in seen and manifest['entrypoint'].startswith('sources/')
            and 'sources/gefs_hummingbird.py' in seen, 'Missing packaged entry point or runner')
    actual_names = _tree_files(root, max_files=MAX_MEMBERS+1, max_dirs=MAX_MEMBERS)
    require(actual_names == seen | {'package.json'}, 'Unlisted package files')
    return manifest


def render_sbatch(package, *, remote_root, python_executable, partition, account,
                  cpus=2, memory_mib=4096, wall_seconds=3600, job_name='gefs-public-pilot'):
    """Render one finite allocation; no assumed partition/account and no shell args."""
    root = remote_path(remote_root)
    python = remote_path(python_executable)
    token(partition, 'partition'); token(account, 'account'); token(job_name, 'job name')
    require(job_name.startswith('gefs-'), 'Owned GEFS job name required')
    require(type(cpus) is int and 1 <= cpus <= 8 and type(memory_mib) is int
            and 512 <= memory_mib <= 8192 and type(wall_seconds) is int
            and 60 <= wall_seconds <= 4*3600, 'Finite Slurm resource bounds required')
    require(type(package) is dict and package.get('kind') == 'gefs_hummingbird_package_v1', 'Verified package manifest required')
    manifest_hash = hashlib.sha256(canonical(package)).hexdigest()
    hours, rest = divmod(wall_seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    q = shlex.quote
    return '\n'.join([
        '#!/bin/bash', f'#SBATCH --job-name={job_name}', f'#SBATCH --partition={partition}',
        f'#SBATCH --account={account}', '#SBATCH --nodes=1', '#SBATCH --ntasks=1',
        f'#SBATCH --cpus-per-task={cpus}', f'#SBATCH --mem={memory_mib}M',
        f'#SBATCH --time={hours:02}:{minutes:02}:{seconds:02}', '#SBATCH --no-requeue',
        '#SBATCH --mail-type=NONE', f'#SBATCH --chdir={root}', f'#SBATCH --output={root}.slurm-%j.out',
        f'#SBATCH --error={root}.slurm-%j.err', 'set -euo pipefail', 'umask 077',
        'export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1',
        'export NUMEXPR_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1',
        'ulimit -f 32768', f'cd -- {q(root)}',
        f'exec {q(python)} -B {q(root+"/sources/gefs_hummingbird.py")} --run-package {q(root)} '
        f'--manifest-sha256 {manifest_hash} --memory-mib {memory_mib} --wall-seconds {wall_seconds}', ''])


def ssh_options(control_socket=None):
    """Pure options for a verified private multiplex socket; no connection."""
    options = ['-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=10']
    if control_socket is not None:
        require(isinstance(control_socket, str) and len(control_socket) <= 350
                and re.fullmatch(r'/home/[A-Za-z0-9_.-]+/\.ssh/[A-Za-z0-9_.-]+\.sock', control_socket),
                'Explicit private SSH control socket path required')
        require(PurePosixPath(control_socket).as_posix() == control_socket
                and '..' not in PurePosixPath(control_socket).parts, 'Control socket traversal refused')
        # ControlPath via -o has the same meaning for SSH and SFTP. SFTP's -S
        # instead names its SSH executable and must never receive a socket.
        options = ['-o', 'ControlPath='+control_socket, '-o', 'ControlMaster=no'] + options
    return options


def capability_command(host='hb.ucsc.edu', user='jaguir26', control_socket=None):
    require(host in HOSTS, 'Only named Hummingbird endpoints allowed')
    token(user, 'user')
    # Builtins/basic scheduler discovery only; no application execution on login.
    command = 'hostname; command -v sbatch; command -v sinfo; command -v sacct; command -v scancel'
    return ['timeout', '20', 'ssh', *ssh_options(control_socket), user+'@'+host, command]


def transfer_command(local_package, *, remote_root, host='hbfeeder.ucsc.edu', user='jaguir26'):
    require(host == 'hbfeeder.ucsc.edu', 'Transfers require the verified hbfeeder endpoint')
    token(user, 'user'); remote_path(remote_root)
    verify_package(local_package)
    # No --delete, no archives, no broad home copy, no argument forwarded through a shell.
    return ['rsync', '-rlt', '--checksum', '--safe-links', '--protect-args', '--max-size=16m',
            '-e', 'ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=10',
            '--', str(Path(local_package))+'/', user+'@'+host+':'+remote_root+'/']


def owned_job_record(job_id, *, user, job_name, remote_root, package_sha256):
    require(isinstance(job_id, str) and re.fullmatch(r'[1-9][0-9]{0,11}', job_id), 'Single literal Slurm job ID required')
    token(user, 'user'); token(job_name, 'job name'); remote_path(remote_root)
    require(job_name.startswith('gefs-') and isinstance(package_sha256, str)
            and re.fullmatch('[0-9a-f]{64}', package_sha256), 'Source-bound owned job required')
    return dict(job_id=job_id, user=user, job_name=job_name, remote_root=remote_root,
                package_sha256=package_sha256)


def owned_cancel_command(record, observation):
    expected = owned_job_record(**record)
    require(type(observation) is dict and all(observation.get(k) == expected[k]
            for k in ('job_id', 'user', 'job_name', 'remote_root')), 'Current owned Slurm identity required')
    require(observation.get('state') in ('PENDING', 'RUNNING', 'CONFIGURING', 'COMPLETING', 'SUSPENDED'),
            'Only a live owned job can be cancelled')
    return ['scancel', '--', expected['job_id']]


def submit_command(script_path):
    """Command vector only; caller first verifies the transferred script hash."""
    remote_path(script_path)
    require(script_path.endswith('.sbatch'), 'Explicit Slurm script required')
    return ['sbatch', '--parsable', '--', script_path]


def job_status_commands(record):
    record = owned_job_record(**record)
    job_id = record['job_id']
    return [['squeue', '--noheader', '--jobs='+job_id, '--format=%i|%u|%j|%T|%Z'],
            ['sacct', '--noheader', '--parsable2', '--jobs='+job_id,
             '--format=JobIDRaw,User,JobName,State,ExitCode,Start,End,WorkDir']]


def remote_scheduler_command(command, *, host='hb.ucsc.edu', user='jaguir26',
                             owned_record=None, observation=None, control_socket=None):
    """Wrap only helper-produced basic scheduler command vectors in strict SSH."""
    require(host == 'hb.ucsc.edu', 'Scheduler operations require the named login endpoint')
    token(user, 'user')
    require(type(command) is list and command and command[0] in ('sbatch', 'squeue', 'sacct', 'scancel')
            and len(command) <= 12 and all(isinstance(x, str) and len(x) <= 400
            and '\n' not in x and '\r' not in x and '\x00' not in x for x in command),
            'Bounded scheduler operation required')
    if command[0] == 'sbatch':
        require(len(command) == 4 and command == submit_command(command[-1]), 'Unsafe scheduler submission')
    else:
        require(owned_record is not None and user == owned_record.get('user'), 'Owned scheduler record required')
        if command[0] == 'scancel':
            require(command == owned_cancel_command(owned_record, observation), 'Unowned cancellation refused')
        else:
            require(command in job_status_commands(owned_record), 'Unbound job query refused')
    return ['timeout', '30', 'ssh', *ssh_options(control_socket), user+'@'+host, shlex.join(command)]


def _return_members(root, expected_field_ids):
    allowed = {'batch.json', 'batch.start.json', 'requests.jsonl', 'daily.json', 'batch.final.json'}
    allowed.update('native/'+field+'.grib2' for field in expected_field_ids)
    allowed.update('qualified/'+field+'.json' for field in expected_field_ids)
    actual_paths = _tree_files(root, max_files=2*10416+5, max_dirs=64)
    require(actual_paths == allowed, 'Return missing or unlisted files')
    result = []
    for name in sorted(allowed):
        actual = identity(root/name, 2*MIB if name.startswith('native/') else MAX_MEMBER_BYTES)
        result.append(dict(path=name, bytes=actual['bytes'], sha256=actual['sha256']))
    require(sum(x['bytes'] for x in result) <= 4*1024**3, 'Finite return retention ceiling exceeded')
    return result


def _field_ids(expected_field_ids):
    require(type(expected_field_ids) in (list, tuple) and 0 < len(expected_field_ids) <= 10416
            and len(set(expected_field_ids)) == len(expected_field_ids)
            and all(isinstance(x, str) and re.fullmatch('[0-9a-f]{64}', x) for x in expected_field_ids),
            'Exact nonduplicated expected field IDs required')
    return sorted(expected_field_ids)


def seal_return(root, *, expected_batch_sha256, expected_field_ids):
    """Seal core outputs only after their worker has physically closed."""
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir(), 'Unaliased return root required')
    fields = _field_ids(expected_field_ids)
    require(isinstance(expected_batch_sha256, str) and re.fullmatch('[0-9a-f]{64}', expected_batch_sha256),
            'Expected batch hash required')
    final = read_json(root/'batch.final.json')
    require(identity(root/'batch.json')['sha256'] == expected_batch_sha256
            and final.get('status') == 'PASS_TECHNICAL_NATIVE_BATCH'
            and final.get('site') == 'hummingbird' and final.get('batch_digest') == expected_batch_sha256
            and final.get('qualified_fields') == len(fields) and final.get('remaining_fields') == 0,
            'Successful complete core batch required')
    receipt = dict(kind='gefs_hummingbird_return_v1', site='hummingbird', closed=True,
                   batch_sha256=expected_batch_sha256, field_ids=fields,
                   members=_return_members(root, fields), independent_decode_required=True,
                   source_adopted=False, fitting_authorized=False)
    _new(Path(str(root)+'.return.json'), canonical(receipt))
    return validate_return(root, expected_batch_sha256=expected_batch_sha256, expected_field_ids=fields)


def validate_return(root, *, expected_batch_sha256, expected_field_ids):
    """Verify a closed return inventory before caller-controlled publication.

    A return is not scientific acceptance: the caller must independently replay
    HTTP/range ancestry and decode every returned native message locally.
    """
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir(), 'Unaliased return root required')
    receipt_path = Path(str(root)+'.return.json')
    receipt = read_json(receipt_path)
    require(receipt.get('kind') == 'gefs_hummingbird_return_v1' and receipt.get('site') == 'hummingbird'
            and receipt.get('closed') is True and receipt.get('batch_sha256') == expected_batch_sha256,
            'Closed source-bound Hummingbird return required')
    require(isinstance(expected_batch_sha256, str) and re.fullmatch('[0-9a-f]{64}', expected_batch_sha256),
            'Expected batch hash required')
    fields = _field_ids(expected_field_ids)
    require(receipt.get('field_ids') == fields, 'Return field membership differs')
    members = receipt.get('members')
    require(type(members) is list and len(members) == 2*len(fields)+5, 'Return member membership differs')
    seen = set()
    for member in members:
        require(type(member) is dict and set(member) == {'path', 'bytes', 'sha256'}, 'Exact returned member required')
        name = relative(member['path'])
        require(name not in seen, 'Duplicate returned member')
        seen.add(name)
    require(members == _return_members(root, fields), 'Returned members changed')
    final = read_json(root/'batch.final.json')
    require(identity(root/'batch.json')['sha256'] == expected_batch_sha256
            and final.get('status') == 'PASS_TECHNICAL_NATIVE_BATCH'
            and final.get('site') == 'hummingbird' and final.get('batch_digest') == expected_batch_sha256
            and final.get('qualified_fields') == len(fields) and final.get('remaining_fields') == 0,
            'Returned core receipt differs')
    return dict(fields=len(fields), retained_bytes=sum(x['bytes'] for x in members),
                return_manifest=identity(receipt_path), independent_decode_required=True,
                source_adopted=False, fitting_authorized=False)


def _fixture_return_members(root):
    members = []
    for name in sorted(_tree_files(root, max_files=2048, max_dirs=128)):
        ref = identity(root/name)
        members.append(dict(path=name, bytes=ref['bytes'], sha256=ref['sha256']))
    require(sum(x['bytes'] for x in members) <= 64*MIB, 'Fixture return byte cap exceeded')
    return sorted(members, key=lambda x: x['path'])


def seal_fixture_return(root, *, expected_package_sha256):
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir(), 'Unaliased fixture output required')
    require(isinstance(expected_package_sha256, str) and re.fullmatch('[0-9a-f]{64}', expected_package_sha256),
            'Expected package hash required')
    qualification = read_json(root/'qualification.final.json')
    require(qualification.get('status') == 'PASS_OFFLINE_FIXTURE'
            and type(qualification.get('actual_HTTP_requests')) is int
            and qualification['actual_HTTP_requests'] == 0, 'Offline fixture qualification did not pass')
    manifest = dict(kind='gefs_hummingbird_fixture_return_v1', site='hummingbird', closed=True,
                    package_sha256=expected_package_sha256, field_ids=[],
                    members=_fixture_return_members(root), source_adopted=False, fitting_authorized=False)
    _new(Path(str(root)+'.return.json'), canonical(manifest))
    return validate_fixture_return(root, expected_package_sha256=expected_package_sha256)


def validate_fixture_return(root, *, expected_package_sha256):
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir(), 'Unaliased fixture output required')
    receipt_path = Path(str(root)+'.return.json')
    receipt = read_json(receipt_path)
    require(receipt.get('kind') == 'gefs_hummingbird_fixture_return_v1'
            and receipt.get('site') == 'hummingbird' and receipt.get('closed') is True
            and receipt.get('package_sha256') == expected_package_sha256 and receipt.get('field_ids') == [],
            'Closed source-bound fixture return required')
    require(receipt.get('members') == _fixture_return_members(root), 'Returned fixture inventory changed')
    qualification = read_json(root/'qualification.final.json')
    require(qualification.get('status') == 'PASS_OFFLINE_FIXTURE'
            and type(qualification.get('actual_HTTP_requests')) is int
            and qualification['actual_HTTP_requests'] == 0, 'Returned fixture qualification did not pass')
    return dict(files=len(receipt['members']), bytes=sum(x['bytes'] for x in receipt['members']),
                return_manifest=identity(receipt_path), actual_HTTP_requests=0,
                source_adopted=False, fitting_authorized=False)


def _capacity_preflight(root, batch, manifest, environment, *, started, wall_seconds):
    """Run the offline allocation proof in its own process before archive access.

    The capacity CLI deliberately installs a permanent no-subprocess audit hook.
    Isolating it preserves that restriction while allowing the subsequent engine
    process only after a closed, source-bound proof has passed.
    """
    root = Path(root)
    source = root/'sources/gefs_hummingbird_capacity.py'
    source_ref = identity(source)
    members = [x for x in manifest['members'] if x['path'] == 'sources/gefs_hummingbird_capacity.py']
    require(len(members) == 1 and members[0]['role'] == 'source'
            and members[0]['sha256'] == source_ref['sha256'], 'Packaged capacity source required')
    fields = batch.get('fields')
    allocated = batch.get('caps', {}).get('allocated_bytes')
    require(type(fields) is list and 0 < len(fields) <= 128
            and type(allocated) is int and 0 < allocated <= 320*MIB,
            'Finite native capacity scope required')
    batch_sha = identity(root/'batch.json')['sha256']
    now = time.time()
    remaining_wall = wall_seconds-30-(time.monotonic()-started)
    remaining_batch = batch.get('deadline_epoch', 0)-now
    timeout = min(330, remaining_wall, remaining_batch)
    require(timeout > 1, 'No time remains for capacity proof')
    deadline = min(now+300, batch['deadline_epoch'], now+remaining_wall)
    probe_id = root.name+'.storage'
    receipt = root.parent/(probe_id+'.capacity.json')
    require(not receipt.exists() and not receipt.is_symlink(), 'Spent capacity receipt namespace')
    command = [sys.executable, '-B', str(source), '--parent', str(root.parent),
               '--probe-id', probe_id, '--requested-bytes', str(allocated),
               '--inode-count', str(2*len(fields)+9), '--batch-sha256', batch_sha,
               '--deadline-epoch', str(deadline)]
    completed = subprocess.run(command, check=False, timeout=timeout, env=environment)
    require(completed.returncode == 0, 'Capacity proof failed; archive worker refused')
    identity(receipt, 32*1024)
    proof = read_json(receipt)
    require(proof.get('kind') == 'gefs_hummingbird_batch_capacity_v1'
            and proof.get('status') == 'PASS_BATCH_WRITE_CAPACITY'
            and proof.get('batch_sha256') == batch_sha
            and proof.get('requested_bytes') == allocated
            and proof.get('demonstrated_bytes') == allocated
            and type(proof.get('demonstrated_inodes')) is int
            and proof['demonstrated_inodes'] >= 2*len(fields)+9
            and type(proof.get('requested_inodes')) is int
            and proof['requested_inodes'] >= 2*len(fields)+9
            and proof.get('work_removed') is True
            and proof.get('slurm_job_id') == os.environ['SLURM_JOB_ID']
            and type(proof.get('actual_HTTP_requests')) is int
            and proof['actual_HTTP_requests'] == 0
            and proof.get('source') == source_ref,
            'Capacity proof binding changed; archive worker refused')
    block_proof = (proof.get('block_accounting_available') is True
                   and proof.get('evidence_method') == 'posix_block_allocation'
                   and type(proof.get('allocated_blocks_bytes')) is int
                   and proof['allocated_blocks_bytes'] >= allocated)
    full_write_proof = (proof.get('block_accounting_available') is False
                        and proof.get('evidence_method') == 'full_write_fsync_readback'
                        and type(proof.get('actual_bytes_written')) is int
                        and proof['actual_bytes_written'] >= allocated
                        and type(proof.get('actual_bytes_read_verified')) is int
                        and proof['actual_bytes_read_verified'] == allocated
                        and proof.get('full_write_readback_verified') is True)
    require(block_proof or full_write_proof, 'Capacity allocation/write evidence incomplete')
    return identity(receipt)


def run_package(root, manifest_sha256, memory_mib, wall_seconds):
    require(bool(os.environ.get('SLURM_JOB_ID')) and not os.environ.get('SLURM_RESTART_COUNT', '0').strip('0'),
            'One unrequeued Slurm allocation required; application execution on login refused')
    require(type(memory_mib) is int and 512 <= memory_mib <= 8192
            and type(wall_seconds) is int and 60 <= wall_seconds <= 14400, 'Finite compute limits required')
    started = time.monotonic()
    manifest = verify_package(root, expected_manifest_sha256=manifest_sha256)
    output = Path(str(root)+'.output')
    require(not output.exists(), 'Spent output namespace cannot be resumed')
    resource.setrlimit(resource.RLIMIT_FSIZE, (32*MIB, 32*MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_CPU, (wall_seconds, wall_seconds))
    # Slurm memory/cgroup is authoritative. RLIMIT_AS adds a per-process ceiling.
    resource.setrlimit(resource.RLIMIT_AS, (memory_mib*MIB, memory_mib*MIB))
    arguments = [arg.replace('{PACKAGE_ROOT}', str(root)).replace('{OUTPUT_ROOT}', str(output))
                 for arg in manifest['arguments']]
    command = [sys.executable, '-B', str(Path(root)/manifest['entrypoint']), *arguments]
    environment = dict(os.environ)
    for key in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP'):
        environment.pop(key, None)
    environment['PYTHONNOUSERSITE'] = '1'
    batch = read_json(Path(root)/'batch.json') if (Path(root)/'batch.json').exists() else None
    if batch is not None:
        _capacity_preflight(root, batch, manifest, environment, started=started, wall_seconds=wall_seconds)
        verify_package(root, expected_manifest_sha256=manifest_sha256)
    remaining = wall_seconds-30-(time.monotonic()-started)
    require(remaining > 0, 'Compute wall deadline exhausted before archive worker')
    completed = subprocess.run(command, check=False, timeout=remaining, env=environment)
    require(completed.returncode == 0, 'Compute worker failed; return remains unsealed')
    verify_package(root, expected_manifest_sha256=manifest_sha256)
    if (Path(root)/'batch.json').exists():
        batch = read_json(Path(root)/'batch.json')
        fields = batch.get('fields', batch.get('rows'))
        require(type(fields) is list, 'Exact core batch fields required for sealing')
        seal_return(output, expected_batch_sha256=identity(Path(root)/'batch.json')['sha256'],
                    expected_field_ids=[row['field_id'] for row in fields])
    else:
        seal_fixture_return(output, expected_package_sha256=manifest_sha256)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--verify-package')
    modes.add_argument('--run-package')
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--memory-mib', type=int, default=4096)
    parser.add_argument('--wall-seconds', type=int, default=3600)
    args = parser.parse_args()
    if args.verify_package:
        verify_package(args.verify_package, expected_manifest_sha256=args.manifest_sha256)
    else:
        run_package(args.run_package, args.manifest_sha256, args.memory_mib, args.wall_seconds)


if __name__ == '__main__':
    main()
