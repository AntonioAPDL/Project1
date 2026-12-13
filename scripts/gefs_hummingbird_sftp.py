#!/usr/bin/env python3
"""Pure, finite direct-Hummingbird SFTP transfer descriptions.

These helpers return batch text or an argument vector. They never connect,
execute, upload, download, delete, discover directories or start model fits.
Only explicit source-bound package members and explicit return pairs are
supported. Each destination is new; transfers never use resume or recursion.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import stat

import gefs_hummingbird as packaging

MAX_TRANSFERS = 261
MAX_BATCH_BYTES = 1024**2
HOST = 'hb.ucsc.edu'


def require(ok, category):
    if not ok:
        raise ValueError(category)


def _remote(value):
    require(isinstance(value, str) and 0 < len(value) <= 512
            and re.fullmatch(r'/(?:hb|home|scratch|data|mnt/beegfs)/[A-Za-z0-9_./=-]+', value),
            'UNSAFE_REMOTE_SFTP_PATH')
    path = PurePosixPath(value)
    require(path.as_posix() == value and '..' not in path.parts
            and '.' not in path.parts, 'REMOTE_SFTP_PATH_TRAVERSAL')
    return value


def _local(value, *, existing=False):
    path = Path(value)
    require(path.is_absolute() and path.as_posix() == str(value)
            and re.fullmatch(r'/[A-Za-z0-9_./=-]+', str(path))
            and '..' not in path.parts, 'UNSAFE_LOCAL_SFTP_PATH')
    require(path.parent.resolve() == path.parent and path.parent.is_dir(),
            'UNSAFE_LOCAL_SFTP_PARENT')
    if existing:
        packaging.identity(path)
    else:
        require(not path.exists() and not path.is_symlink(), 'SPENT_SFTP_DESTINATION')
    return str(path)


def _quote(value):
    # Lexical validation is performed before quoting. No control characters,
    # substitutions, globs, backslashes or quote escapes can enter SFTP text.
    require(isinstance(value, str) and re.fullmatch(r'/[A-Za-z0-9_./=-]+', value),
            'UNSAFE_LITERAL_SFTP_TOKEN')
    return '"' + value + '"'


def _batch(lines):
    require(len(lines) <= MAX_TRANSFERS + 128, 'SFTP_COMMAND_COUNT_EXCEEDED')
    text = '\n'.join('@' + line for line in lines) + '\n'
    require(len(text.encode()) <= MAX_BATCH_BYTES, 'SFTP_BATCH_SIZE_EXCEEDED')
    return text


def render_upload(package_root, remote_root, script_path, *, expected_package_sha256=None):
    """Describe a new package upload, binding exact member and script bytes.

    ``expected_package_sha256`` can pin the caller's retained package identity.
    If omitted, the current package.json identity is bound before verification.
    Caller must independently verify the staged hashes before submitting a job.
    The already qualified remote parent directory must exist; only the package
    root and its explicitly required child directories are created here.
    """
    root = Path(package_root).absolute()
    require(root.resolve() == root and root.is_dir(), 'UNSAFE_PACKAGE_ROOT')
    manifest_ref = packaging.identity(root/'package.json')
    if expected_package_sha256 is None:
        expected_package_sha256 = manifest_ref['sha256']
    require(isinstance(expected_package_sha256, str)
            and re.fullmatch('[0-9a-f]{64}', expected_package_sha256), 'PACKAGE_HASH_REQUIRED')
    manifest = packaging.verify_package(root, expected_manifest_sha256=expected_package_sha256)
    remote_root = _remote(remote_root)
    script = Path(_local(Path(script_path).absolute(), existing=True))
    script_ref = packaging.identity(script)
    directories = set()
    for member in manifest['members']:
        relative = packaging.relative(member['path'])
        parent = PurePosixPath(relative).parent
        while parent != PurePosixPath('.'):
            directories.add(parent.as_posix())
            parent = parent.parent
    lines = ['mkdir ' + _quote(remote_root)]
    lines.extend('mkdir ' + _quote(_remote(remote_root+'/'+name))
                 for name in sorted(directories, key=lambda x:(len(PurePosixPath(x).parts), x)))
    for name in ['package.json'] + [member['path'] for member in manifest['members']]:
        local = _local(root/name, existing=True)
        lines.append('put ' + _quote(local) + ' ' + _quote(_remote(remote_root+'/'+name)))
    lines.append('put ' + _quote(str(script)) + ' ' + _quote(_remote(remote_root+'.sbatch')))
    require(packaging.identity(root/'package.json') == manifest_ref
            and packaging.identity(script) == script_ref, 'SFTP_SOURCE_CHANGED_DURING_RENDER')
    packaging.verify_package(root, expected_manifest_sha256=expected_package_sha256)
    return _batch(lines)


def render_download(pairs):
    """Describe only enumerated return files; caller creates private parents.

    Supply a single sidecar pair first. After checking its allowed inventory,
    call again with its exact expected member pairs. This function does not
    infer trust from a receipt or add files beyond the supplied finite list.
    """
    require(type(pairs) in (list, tuple) and 0 < len(pairs) <= MAX_TRANSFERS,
            'FINITE_EXPLICIT_DOWNLOAD_PAIRS_REQUIRED')
    seen_remote, seen_local, lines = set(), set(), []
    for pair in pairs:
        require(type(pair) in (list, tuple) and len(pair) == 2, 'EXPLICIT_DOWNLOAD_PAIR_REQUIRED')
        remote = _remote(pair[0]); local = _local(pair[1])
        require(remote not in seen_remote and local not in seen_local, 'DUPLICATE_SFTP_TRANSFER')
        seen_remote.add(remote); seen_local.add(local)
        lines.append('get ' + _quote(remote) + ' ' + _quote(local))
    return _batch(lines)


def socket_identity(path):
    """Bind an existing private SSH control socket without reading credentials."""
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path, 'UNSAFE_CONTROL_SOCKET_PATH')
    before = path.lstat(); parent_before = path.parent.lstat()
    require(stat.S_ISSOCK(before.st_mode) and before.st_uid == os.getuid()
            and stat.S_IMODE(before.st_mode) == 0o600, 'PRIVATE_OWNED_CONTROL_SOCKET_REQUIRED')
    require(stat.S_ISDIR(parent_before.st_mode) and parent_before.st_uid == os.getuid()
            and stat.S_IMODE(parent_before.st_mode) == 0o700, 'PRIVATE_OWNED_SOCKET_PARENT_REQUIRED')
    after = path.lstat(); parent_after = path.parent.lstat()
    def key(value):
        return (value.st_dev, value.st_ino, value.st_mode, value.st_uid,
                )
    require(key(before) == key(after) and key(parent_before) == key(parent_after),
            'CONTROL_SOCKET_CHANGED')
    return dict(path=str(path), device=after.st_dev, inode=after.st_ino,
                uid=after.st_uid, mode=stat.S_IMODE(after.st_mode))


def checked_socket(reference):
    require(type(reference) is dict and socket_identity(reference['path']) == reference,
            'BOUND_CONTROL_SOCKET_CHANGED')
    return reference['path']


def control_socket_identity(path):
    return socket_identity(path)


def validate_control_socket(reference):
    return checked_socket(reference)


def sftp_command(batchpath, user, control_path=None, *, timeout_seconds=300):
    """Return a bounded noninteractive command for the current direct HB host."""
    require(isinstance(user, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', user),
            'UNSAFE_SFTP_USER')
    require(type(timeout_seconds) is int and 30 <= timeout_seconds <= 600,
            'FINITE_SFTP_TIMEOUT_REQUIRED')
    batchpath = Path(_local(Path(batchpath).absolute(), existing=True))
    batch_reference = packaging.identity(batchpath)
    raw = batchpath.read_bytes()
    require(len(raw) <= MAX_BATCH_BYTES and raw.endswith(b'\n') and b'\x00' not in raw,
            'BOUNDED_SFTP_BATCH_REQUIRED')
    lines = raw.decode('ascii').splitlines()
    require(0 < len(lines) <= MAX_TRANSFERS + 128, 'FINITE_SFTP_BATCH_REQUIRED')
    # Generated batch commands use @ to suppress command echo. OpenSSH sftp(1)
    # documents this independently of the '-' prefix, which would ignore errors
    # and is deliberately refused. Shell escapes and arbitrary commands fail.
    for line in lines:
        require(re.fullmatch(r'@(?:mkdir "/[A-Za-z0-9_./=-]+"|(?:put|get) '
                             r'"/[A-Za-z0-9_./=-]+" "/[A-Za-z0-9_./=-]+")', line),
                'SFTP_BATCH_COMMAND_REFUSED')
    require(packaging.identity(batchpath) == batch_reference, 'SFTP_BATCH_CHANGED')
    arguments = ['timeout', '--signal=TERM', '--kill-after=5', str(timeout_seconds),
                 'sftp', '-q', '-b', str(batchpath), '-oBatchMode=yes',
                 '-oStrictHostKeyChecking=yes', '-oConnectTimeout=10',
                 '-oServerAliveInterval=10', '-oServerAliveCountMax=2',
                 '-oNumberOfPasswordPrompts=0', '-oControlMaster=no']
    if control_path is not None:
        reference = socket_identity(control_path)
        arguments.append('-oControlPath='+checked_socket(reference))
    arguments.append(user+'@'+HOST)
    return arguments
