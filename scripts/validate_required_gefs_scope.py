#!/usr/bin/env python3
"""Memory-bounded validation of the frozen required-input scope certificate.

The original producer remains frozen. Deep checks still reproduce its complete
certificate, including native/record hashes and closed accounting. Cached calls
stat every same dependency from a compressed path stream and compare a streamed
fingerprint instead of keeping 80,944 path/stamp tuples and a second snapshot. No HTTP or output
writing is available here.
"""
from __future__ import annotations
import argparse
import gc
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import zlib

PRODUCER_REF = dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/required_weather_20261211/scripts/qualify_gefs_required_scope.py',
    bytes=23014, sha256='7d389e03e87f5d71ddd439810213244d16c6c9663829cf2eb46f95a89f056394')
_PRODUCER = None
_CACHE = {}
_RETIREMENTS = {}


def need(ok,message):
    if not ok:raise ValueError(message)


def _identity(path):
    p=Path(path)
    need(p.is_absolute() and p==p.resolve() and p.is_file() and not p.is_symlink(),
        'Canonical frozen producer required')
    a=p.stat();h=hashlib.sha256()
    with p.open('rb') as stream:
        for raw in iter(lambda:stream.read(65536),b''):h.update(raw)
    z=p.stat();need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns),
        'Frozen producer changed during read')
    return dict(path=str(p),bytes=a.st_size,sha256=h.hexdigest())


def producer():
    global _PRODUCER
    need(_identity(PRODUCER_REF['path'])==PRODUCER_REF,'Exact frozen required-scope producer changed')
    if _PRODUCER is None:
        spec=importlib.util.spec_from_file_location('_streamed_required_scope_producer',PRODUCER_REF['path'])
        module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
        spec.loader.exec_module(module);_PRODUCER=module
    return _PRODUCER


def stat_fingerprint(paths,stat=None,*,presorted=False):
    """Stream exactly the old (path,dev,ino,size,mtime_ns) observations."""
    stat=os.stat if stat is None else stat
    h=hashlib.sha256()
    for path in paths if presorted else sorted(paths):
        row=stat(path)
        h.update(path.encode('utf-8','surrogateescape'));h.update(b'\0')
        for value in (row.st_dev,row.st_ino,row.st_size,row.st_mtime_ns):
            h.update(str(value).encode('ascii'));h.update(b'\0')
    return h.hexdigest()


def dependency_paths(original,value):
    return original._READBACK_PATHS | {ref['path'] for ref in original.evidence_refs(value)}


def compress_paths(paths):
    """Keep only a compressed canonical stream, without retaining long strings."""
    compressor=zlib.compressobj();chunks=[]
    for path in sorted(paths):
        raw=path.encode('utf-8','surrogateescape')
        need(b'\0' not in raw and len(raw)<=4096,'Canonical bounded file path required')
        chunk=compressor.compress(raw+b'\0')
        if chunk:chunks.append(chunk)
    chunks.append(compressor.flush())
    return b''.join(chunks)


def decompressed_paths(blob):
    """Yield one path at a time with bounded decompression and line carry."""
    decoder=zlib.decompressobj();carry=b''
    for position in range(0,len(blob),65536):
        compressed=blob[position:position+65536]
        while compressed:
            raw=decoder.decompress(compressed,65536);compressed=decoder.unconsumed_tail
            pieces=(carry+raw).split(b'\0');carry=pieces.pop()
            need(len(carry)<=4096,'Compressed dependency path exceeded bound')
            for piece in pieces:
                need(bool(piece),'Empty dependency path')
                yield piece.decode('utf-8','surrogateescape')
    need(decoder.eof and not carry and not decoder.unused_data,'Incomplete/extended dependency path stream')


def replay_producer():
    """A disposable exact original producer, separate from the live-check helper."""
    need(_identity(PRODUCER_REF['path'])==PRODUCER_REF,'Frozen replay producer changed')
    spec=importlib.util.spec_from_file_location('_streamed_required_scope_disposable',PRODUCER_REF['path'])
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module


def discard_replay(original):
    name=getattr(original,'__name__',None)
    if name=='_streamed_required_scope_disposable' and sys.modules.get(name) is original:
        del sys.modules[name]


def _live_checks(original,value):
    for process in value['legacy']['stopped_processes']:
        original.stopped(process['pid'],process['start_ticks'])
    if value['retirement'] is not None:
        ref=value['retirement_source'];original.checked(ref)
        key=(ref['path'],ref['sha256'])
        if key not in _RETIREMENTS:
            _RETIREMENTS[key]=original.load(ref,'_streamed_required_scope_retirement')
        _RETIREMENTS[key].validate_receipt(value['retirement'])


def validate_certificate(ref,force_deep=False):
    original=producer()
    value=original.read(original.checked(ref))
    need(value['kind']=='gefs_required_mean_control_scope_certificate_v1'
        and value['status']==original.STATUS and value['source']==PRODUCER_REF,
        'Exact frozen required-scope certificate/source required')
    for key,expected in original.FLAGS.items():
        need(type(value.get(key)) is type(expected) and value[key]==expected,
            'Required-scope certificate permission changed')
    _live_checks(original,value)
    key=(ref['path'],ref['sha256'])
    cached=_CACHE.get(key)
    unchanged=(cached is not None and stat_fingerprint(decompressed_paths(cached['paths']),presorted=True)==cached['digest'])
    if force_deep or not unchanged:
        # Never call original.validate_certificate(): its tuple snapshots caused
        # the combined guard failure. Deep replay lives in a disposable module.
        replay=replay_producer()
        try:
            actual=replay.prepare(None if value['root_plan'] is None else replay.checked(value['root_plan']),
                value['retirement'])
            need(actual==value,'Frozen required-scope certificate no longer reproduces')
            compressed=compress_paths(dependency_paths(replay,value))
            fingerprint=stat_fingerprint(decompressed_paths(compressed),presorted=True)
        finally:
            discard_replay(replay)
            replay=None
            gc.collect()
        _CACHE[key]=dict(digest=fingerprint,paths=compressed)
    return value


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('certificate',type=Path)
    args=parser.parse_args();original=producer()
    value=validate_certificate(original.identity(args.certificate),force_deep=True)
    print(json.dumps(dict(status=value['status'],validator_source=_identity(Path(__file__).resolve()),
        producer=PRODUCER_REF,network_requests=0,model_fits_started=0),sort_keys=True))
    return 0


if __name__=='__main__':raise SystemExit(main())
