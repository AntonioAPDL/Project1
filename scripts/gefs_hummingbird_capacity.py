#!/usr/bin/env python3
"""Finite Slurm-side batch write-capacity proof without quota assumptions.

This probe allocates and fsyncs only a new private scratch namespace, then
removes its exact owned scratch files after identity checks. It performs no
archive requests or subprocesses. A passing receipt demonstrates bounded write
capacity at that instant; it neither reserves a campaign nor establishes an
administrative quota or future capacity.
"""
from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import stat
import sys
import time
from datetime import datetime, timezone

MIB = 1024**2
GIB = 1024**3
MAX_BYTES = 320 * MIB
MAX_INODES = 1024
CHUNK_BYTES = 16 * MIB
RECEIPT_RESERVE = 16 * 1024
FREE_FLOOR = 10 * GIB


def require(ok, category):
    if not ok:
        raise ValueError(category)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def _sync(directory):
    fd = os.open(str(directory), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _key(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink, value.st_uid)


def _file_ref(path):
    path = Path(path)
    before = path.lstat()
    require(path.absolute() == path.resolve() and stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1 and before.st_size <= 1024**2, 'UNSAFE_CAPACITY_SOURCE')
    raw = path.read_bytes(); after = path.lstat()
    require(_key(before) == _key(after) and before.st_size == after.st_size == len(raw)
            and before.st_mtime_ns == after.st_mtime_ns
            and before.st_ctime_ns == after.st_ctime_ns, 'CAPACITY_SOURCE_CHANGED')
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def _offline(event, args):
    if event in ('socket.connect', 'socket.connect_ex', 'socket.getaddrinfo',
                 'socket.gethostbyname', 'socket.gethostbyname_ex',
                 'subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn'):
        raise RuntimeError('CAPACITY_NETWORK_OR_SUBPROCESS_REFUSED')


def _write_readback(fd, length, deadline, *, counters=None):
    """Write every byte, fsync and read every byte back through the filesystem.

    This is a bounded file-write acceptance check. It does not claim physical
    block allocation when the filesystem omits that accounting information.
    """
    if counters is None:
        counters = dict(written=0, verified=0)
    os.lseek(fd, 0, os.SEEK_SET)
    remaining = length; block = b'\x00' * min(MIB, length); written = 0
    while remaining:
        require(time.time() < deadline, 'CAPACITY_PROBE_DEADLINE')
        wrote = os.write(fd, block[:min(remaining, len(block))])
        require(type(wrote) is int and 0 < wrote <= min(remaining, len(block)),
                'CAPACITY_ZERO_WRITE_FAILED')
        remaining -= wrote; written += wrote; counters['written'] += wrote
    os.ftruncate(fd, length); os.fsync(fd)
    require(os.fstat(fd).st_size == length, 'CAPACITY_FILE_SIZE_CHANGED')
    os.lseek(fd, 0, os.SEEK_SET); verified = 0
    while verified < length:
        require(time.time() < deadline, 'CAPACITY_PROBE_DEADLINE')
        raw = os.read(fd, min(MIB, length-verified))
        require(isinstance(raw, bytes) and 0 < len(raw) <= length-verified
                and raw == b'\x00' * len(raw), 'CAPACITY_READBACK_FAILED')
        verified += len(raw); counters['verified'] += len(raw)
    require(os.read(fd, 1) == b'', 'CAPACITY_READBACK_LENGTH_CHANGED')
    return written, verified


def _allocate(fd, length, deadline, *, force_readback=False, counters=None):
    require(time.time() < deadline, 'CAPACITY_PROBE_DEADLINE')
    try:
        os.posix_fallocate(fd, 0, length)
        method = 'posix_fallocate'
    except (AttributeError, NotImplementedError):
        method = 'bounded_zero_writes'
    except OSError as error:
        if error.errno not in (errno.ENOSYS, errno.EOPNOTSUPP, errno.EINVAL):
            raise
        method = 'bounded_zero_writes'
    os.fsync(fd)
    info = os.fstat(fd)
    block_available = info.st_size == length and info.st_blocks * 512 >= length
    written = verified = 0
    # A successful fallocate with st_blocks=0 is not allocation evidence.
    # BeeGFS can omit that accounting; complete writes/readback then replace
    # the unavailable block evidence, without inventing a quota observation.
    if force_readback or not block_available or method == 'bounded_zero_writes':
        written, verified = _write_readback(fd, length, deadline, counters=counters)
        if not block_available:
            method = 'bounded_zero_writes_fsync_readback'
        info = os.fstat(fd)
        block_available = info.st_size == length and info.st_blocks * 512 >= length
    require(info.st_size == length, 'CAPACITY_FILE_SIZE_CHANGED')
    evidence = dict(block_accounting_available=block_available,
                    actual_bytes_written=written, actual_bytes_read_verified=verified)
    require(block_available or written == verified == length,
            'CAPACITY_WRITE_EVIDENCE_NOT_DEMONSTRATED')
    return method, info, evidence


def _limits():
    return {name:list(resource.getrlimit(getattr(resource, 'RLIMIT_'+name)))
            for name in ('AS', 'CPU', 'FSIZE', 'NOFILE')}


def probe_capacity(parent, probe_id, requested_bytes, inode_count, *, batch_sha256=None,
                   deadline_epoch=None):
    """Return an immutable PASS/HOLD receipt reference; never repeats a probe.

    The caller checks status and batch hash before archive access. At most 320
    MiB plus a reserved 16 KiB receipt and 1,024 empty inodes are tested. The
    complete requested bytes and inode padding remain in the filesystem free
    guard throughout the probe. Capacity is tested afresh for each batch.
    """
    parent = Path(parent).absolute()
    require(parent.resolve() == parent and parent.is_dir(), 'UNSAFE_CAPACITY_PARENT')
    parent_info = parent.lstat()
    require(parent_info.st_uid == os.getuid() and parent_info.st_mode & 0o022 == 0,
            'OWNED_NONWRITABLE_CAPACITY_PARENT_REQUIRED')
    require(isinstance(probe_id, str)
            and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}', probe_id), 'CAPACITY_PROBE_ID_INVALID')
    require(type(requested_bytes) is int and 0 < requested_bytes <= MAX_BYTES
            and type(inode_count) is int and 0 < inode_count <= MAX_INODES, 'CAPACITY_SCOPE_INVALID')
    require(batch_sha256 is None or isinstance(batch_sha256, str)
            and re.fullmatch('[0-9a-f]{64}', batch_sha256), 'CAPACITY_BATCH_HASH_INVALID')
    started = time.time()
    deadline = started + 300 if deadline_epoch is None else deadline_epoch
    require(type(deadline) in (int, float) and started < deadline <= started + 300,
            'FINITE_CAPACITY_DEADLINE_REQUIRED')
    job = os.environ.get('SLURM_JOB_ID', '')
    require(re.fullmatch('[0-9]+', job) and os.environ.get('SLURM_RESTART_COUNT', '0') == '0',
            'UNREQUEUED_SLURM_ALLOCATION_REQUIRED')
    sys.addaudithook(_offline)
    source = _file_ref(Path(__file__).absolute())
    work = parent/(probe_id+'.capacity.work')
    receipt = parent/(probe_id+'.capacity.json')
    pending = parent/(probe_id+'.capacity.pending')
    require(all(not path.exists() and not path.is_symlink() for path in (work, receipt, pending)),
            'SPENT_CAPACITY_NAMESPACE')
    padding = (inode_count + (requested_bytes+CHUNK_BYTES-1)//CHUNK_BYTES + 8) * 4096
    required_free = FREE_FLOOR + requested_bytes + padding + RECEIPT_RESERVE
    observations = []
    def guard():
        require(time.time() < deadline, 'CAPACITY_PROBE_DEADLINE')
        require(parent.lstat().st_dev == parent_info.st_dev
                and parent.resolve() == parent, 'CAPACITY_VOLUME_CHANGED')
        free = shutil.disk_usage(parent).free
        require(free >= required_free, 'CAPACITY_FREE_RESERVE_FAILED')
        observations.append(free)
    guard()
    work.mkdir(mode=0o700); work_identity = _key(work.lstat()); _sync(parent)
    files = []; methods = []; chunk_evidence = []; allocated = demonstrated = completed_inodes = 0
    block_accounting = True; scratch_io = dict(written=0, verified=0)
    control_fd = None; status = 'HOLD'; category = 'CAPACITY_PROBE_INCOMPLETE'; removed = False
    try:
        control_fd = os.open(str(pending), os.O_CREAT|os.O_EXCL|os.O_RDWR|os.O_NOFOLLOW, 0o600)
        _, _, control_evidence = _allocate(control_fd, RECEIPT_RESERVE, deadline)
        block_accounting = control_evidence['block_accounting_available']
        _sync(parent)
        remaining = requested_bytes; number = 0
        while remaining:
            guard(); number += 1; length = min(CHUNK_BYTES, remaining)
            path = work/('blocks-%04d'%number)
            fd = os.open(str(path), os.O_CREAT|os.O_EXCL|os.O_RDWR|os.O_NOFOLLOW, 0o600)
            witness = _key(os.fstat(fd)); files.append((path, witness))
            try:
                method, info, evidence = _allocate(fd, length, deadline,
                                                   force_readback=not block_accounting, counters=scratch_io)
                require(_key(info) == witness, 'CAPACITY_FILE_IDENTITY_CHANGED')
                methods.append(method); demonstrated += info.st_size; allocated += info.st_blocks*512
                chunk_evidence.append(dict(path=path, witness=witness, length=length, evidence=evidence))
                block_accounting = block_accounting and evidence['block_accounting_available']
            finally:
                os.close(fd)
            remaining -= length
        for number in range(inode_count):
            guard(); path = work/('inode-%04d'%number)
            fd = os.open(str(path), os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW, 0o600)
            try:
                witness = _key(os.fstat(fd)); files.append((path, witness)); os.fsync(fd)
                completed_inodes += 1
            finally:
                os.close(fd)
        # If a later chunk first exposes missing block accounting, upgrade
        # every earlier chunk to the same complete write/readback evidence.
        if not block_accounting:
            for chunk in chunk_evidence:
                if chunk['evidence']['actual_bytes_read_verified'] == chunk['length']:
                    continue
                guard()
                require(_key(chunk['path'].lstat()) == chunk['witness'],
                        'CAPACITY_OWNED_FILE_CHANGED')
                fd = os.open(str(chunk['path']), os.O_RDWR|os.O_NOFOLLOW)
                try:
                    require(_key(os.fstat(fd)) == chunk['witness'], 'CAPACITY_FILE_IDENTITY_CHANGED')
                    _write_readback(fd, chunk['length'], deadline, counters=scratch_io)
                finally:
                    os.close(fd)
        _sync(work); guard()
        require(demonstrated == requested_bytes and completed_inodes == inode_count
                and ((block_accounting and allocated >= requested_bytes)
                     or (not block_accounting and scratch_io['written'] >= requested_bytes
                         and scratch_io['verified'] == requested_bytes)), 'CAPACITY_SCOPE_NOT_DEMONSTRATED')
        require(_file_ref(Path(__file__).absolute()) == source, 'CAPACITY_SOURCE_CHANGED')
        require(_key(work.lstat()) == work_identity, 'CAPACITY_WORK_DIRECTORY_CHANGED')
        # Complete membership and identity checks precede the first unlink.
        require({entry.name for entry in work.iterdir()} == {path.name for path,_ in files},
                'CAPACITY_WORK_MEMBERSHIP_CHANGED')
        for path, witness in files:
            require(_key(path.lstat()) == witness and stat.S_ISREG(path.lstat().st_mode),
                    'CAPACITY_OWNED_FILE_CHANGED')
        for path, witness in files:
            require(_key(path.lstat()) == witness, 'CAPACITY_OWNED_FILE_CHANGED')
            path.unlink()
        _sync(work)
        require(_key(work.lstat()) == work_identity, 'CAPACITY_WORK_DIRECTORY_CHANGED')
        work.rmdir(); _sync(parent); removed = True
        guard(); status = 'PASS_BATCH_WRITE_CAPACITY'; category = 'EXACT_OWNED_SCRATCH_REMOVED'
    except BaseException as error:
        category = str(error) if isinstance(error, ValueError) else 'CAPACITY_ALLOCATION_OR_IO_FAILURE'
    usage = resource.getrusage(resource.RUSAGE_SELF)
    value = dict(kind='gefs_hummingbird_batch_capacity_v1', status=status, category=category,
        probe_id=probe_id, batch_sha256=batch_sha256, requested_bytes=requested_bytes,
        demonstrated_bytes=demonstrated, allocated_blocks_bytes=allocated,
        block_accounting_available=block_accounting,
        evidence_method='posix_block_allocation' if block_accounting else 'full_write_fsync_readback',
        actual_bytes_written=scratch_io['written'], actual_bytes_read_verified=scratch_io['verified'],
        byte_counters_scope='observed_requested_chunk_IO_excluding_control_receipt',
        full_write_readback_verified=scratch_io['verified'] == requested_bytes,
        requested_inodes=inode_count, demonstrated_inodes=completed_inodes,
        additional_chunk_files=len(methods), methods=sorted(set(methods)),
        work=str(work), work_removed=removed, partials_preserved=status=='HOLD' and work.exists(),
        quota_query_available=False, quota_limit_established=False,
        future_capacity_reserved=False, campaign_capacity_established=False,
        free_floor_bytes=FREE_FLOOR, prospective_required_free_bytes=required_free,
        minimum_observed_free_bytes=min(observations), source=source,
        slurm_job_id=job, slurm_restart_count=0, host=os.uname().nodename, uid=os.getuid(),
        filesystem_device=parent_info.st_dev, actual_rlimits=_limits(),
        started_utc=datetime.fromtimestamp(started, timezone.utc).isoformat(),
        finished_utc=datetime.now(timezone.utc).isoformat(), elapsed_seconds=time.time()-started,
        process_usage=dict(cpu_user=usage.ru_utime, cpu_system=usage.ru_stime,
                           peak_resident_kib=usage.ru_maxrss),
        actual_HTTP_requests=0, subprocesses_started=0, source_adopted=False,
        input_release_promoted=False, fitting_authorized=False, model_fits_started=0)
    raw = canonical(value)
    require(len(raw) <= RECEIPT_RESERVE, 'CAPACITY_RECEIPT_CAP_EXCEEDED')
    if control_fd is None:
        control_fd = os.open(str(pending), os.O_CREAT|os.O_EXCL|os.O_RDWR|os.O_NOFOLLOW, 0o600)
    try:
        os.lseek(control_fd, 0, os.SEEK_SET)
        remaining = memoryview(raw)
        while remaining:
            wrote = os.write(control_fd, remaining); require(wrote > 0, 'CAPACITY_RECEIPT_WRITE_FAILED')
            remaining = remaining[wrote:]
        os.ftruncate(control_fd, len(raw)); os.fsync(control_fd)
    finally:
        os.close(control_fd)
    os.link(str(pending), str(receipt), follow_symlinks=False)
    pending.unlink(); _sync(parent)
    return _file_ref(receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent', required=True, type=Path)
    parser.add_argument('--probe-id', required=True)
    parser.add_argument('--requested-bytes', required=True, type=int)
    parser.add_argument('--inode-count', required=True, type=int)
    parser.add_argument('--batch-sha256')
    parser.add_argument('--deadline-epoch', type=float)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_AS, (512*MIB,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (300,330))
    resource.setrlimit(resource.RLIMIT_FSIZE, (CHUNK_BYTES,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (128,)*2)
    ref = probe_capacity(args.parent,args.probe_id,args.requested_bytes,args.inode_count,
        batch_sha256=args.batch_sha256,deadline_epoch=args.deadline_epoch)
    print(json.dumps(ref,sort_keys=True))
    value = json.loads(Path(ref['path']).read_bytes())
    return 0 if value['status']=='PASS_BATCH_WRITE_CAPACITY' else 2


if __name__=='__main__':
    raise SystemExit(main())
