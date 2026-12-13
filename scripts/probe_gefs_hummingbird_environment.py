#!/usr/bin/env python3
"""Small Slurm-only, network-free GEFS software/environment qualification.

Separate from the frozen acquisition controller. This checks the production
HTTP dependency even though retained-data fixture runs bypass actual HTTP.
It retrieves no weather data, installs nothing and records no credentials.
"""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import socket
import ssl
import stat
import sys

MIB = 1024**2


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def file_identity(path, maximum):
    path = Path(path).resolve()
    before = path.stat()
    require(stat.S_ISREG(before.st_mode) and before.st_size <= maximum, 'Bounded regular source required')
    digest = hashlib.sha256(); count = 0
    with path.open('rb') as stream:
        while True:
            block = stream.read(min(MIB, maximum-count+1))
            if not block:
                break
            count += len(block)
            require(count <= maximum, 'Source exceeded byte cap')
            digest.update(block)
        after = os.fstat(stream.fileno())
    stamp = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    require(stamp(before) == stamp(after) == stamp(path.stat()) and count == before.st_size,
            'Source changed during binding')
    return dict(path=str(path), bytes=count, sha256=digest.hexdigest())


def offline_guard(event, args):
    if event in ('socket.connect', 'socket.connect_ex', 'socket.getaddrinfo',
                 'socket.gethostbyname', 'socket.gethostbyname_ex', 'subprocess.Popen',
                 'os.system', 'os.exec', 'os.posix_spawn'):
        raise RuntimeError('SOFTWARE_PROBE_NETWORK_OR_PROCESS_REFUSED')


def inspect_environment(output, importer=importlib.import_module):
    job_id = os.environ.get('SLURM_JOB_ID', '')
    require(re.fullmatch('[1-9][0-9]{0,11}', job_id) is not None,
            'Application probe requires a Slurm allocation; login execution refused')
    output = Path(output)
    require(output.is_absolute() and output.resolve() == output and not output.exists()
            and output.parent.is_dir(), 'New unaliased software report required')
    dependencies = {}; errors = {}
    for name in ('requests', 'eccodes'):
        try:
            module = importer(name)
            value = dict(version=str(module.__version__),
                         module_path=str(Path(module.__file__).resolve()))
            if name == 'eccodes':
                value['native_api_version'] = str(module.codes_get_api_version())
            dependencies[name] = value
        except Exception as error:
            # Exception text can contain local configuration; category suffices.
            errors[name] = type(error).__name__
    if sys.version_info < (3, 9):
        errors['python'] = 'Python39OrNewerRequired'
    space = shutil.disk_usage(output.parent); filesystem = os.statvfs(output.parent)
    value = dict(kind='gefs_hummingbird_environment_v1',
        status='PASS_OFFLINE_SOFTWARE' if not errors else 'HOLD',
        job_id=job_id, host=socket.gethostname(), python_version=sys.version.split()[0],
        interpreter_invocation=sys.executable,
        interpreter=file_identity(sys.executable, 64*MIB), source=file_identity(__file__, MIB),
        dependencies=dependencies, dependency_error_categories=errors,
        ssl_version=ssl.OPENSSL_VERSION, libc=list(platform.libc_ver()),
        storage=dict(path=str(output.parent), device=output.parent.stat().st_dev,
                     filesystem_free_bytes=space.free, filesystem_total_bytes=space.total,
                     available_inodes=filesystem.f_favail, user_quota_checked=False),
        actual_HTTP_requests=0, installations=0, source_adopted=False,
        fitting_authorized=False, input_release_promoted=False)
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    require(len(raw) <= 32*1024, 'Software report cap exceeded')
    with output.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if sys.version_info < (3, 9):
        parser.error('Python 3.9 or newer is required; no dependency imports or network operation attempted')
    resource.setrlimit(resource.RLIMIT_AS, (2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (30,35))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MIB,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64,)*2)
    sys.addaudithook(offline_guard)
    result = inspect_environment(args.output)
    print(json.dumps({key: result[key] for key in ('status','job_id','actual_HTTP_requests')}, sort_keys=True))
    return 0 if result['status'] == 'PASS_OFFLINE_SOFTWARE' else 2


if __name__ == '__main__':
    sys.exit(main())
