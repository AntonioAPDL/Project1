#!/usr/bin/env python3
"""Isolated accounting experiment; no runtime admission or acquisition path.

The candidate keeps the hash-bound inventory traversal and fingerprint exactly.
Only accounting changes: accumulate once per active group mask, then expand the
small mask table. Directory roots are removed from each group's entry count.
This module is not imported by the production resource checker.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import statistics
import stat
import sys
import tempfile
import time
import tracemalloc
from types import SimpleNamespace

REFERENCE_PATH=Path(__file__).with_name('gefs_bounded_resources.py').resolve()
REFERENCE_BYTES=40639
REFERENCE_SHA256='5eda49f539a5db28d94070dbfd887d1d97c83747d6976a9b7c7501a6fe83669c'
FIELDS=('logical_bytes','allocated_bytes','file_allocated_bytes','files','entries')


def load_reference():
    before=REFERENCE_PATH.stat()
    if (not stat.S_ISREG(before.st_mode) or REFERENCE_PATH.is_symlink()
        or REFERENCE_PATH!=REFERENCE_PATH.resolve() or before.st_size!=REFERENCE_BYTES):
        raise ValueError('Exact unchanged inventory reference required')
    with REFERENCE_PATH.open('rb') as stream:raw=stream.read(REFERENCE_BYTES+1)
    after=REFERENCE_PATH.stat()
    if (len(raw)!=REFERENCE_BYTES
        or hashlib.sha256(raw).hexdigest()!=REFERENCE_SHA256
        or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=
           (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)):
        raise ValueError('Exact unchanged inventory reference required')
    spec=importlib.util.spec_from_file_location('_mask_prototype_reference',REFERENCE_PATH)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


reference=load_reference()
need=reference.need
_under=reference._under


class ReferenceAccounting:
    """The current per-entry, per-group accounting, separated for CPU timing."""
    def __init__(self,names):
        self.names=tuple(names);self.values={name:dict.fromkeys(FIELDS,0) for name in self.names}

    def add(self,mask,own,regular,size,allocated):
        remaining=mask
        while remaining:
            bit=remaining&-remaining;position=bit.bit_length()-1;value=self.values[self.names[position]]
            value['allocated_bytes']+=allocated
            if regular:
                value['logical_bytes']+=size;value['file_allocated_bytes']+=allocated
                value['files']+=1;value['entries']+=1
            elif not own&bit:value['entries']+=1
            remaining-=bit

    def finish(self):return {name:dict(value) for name,value in self.values.items()}


class MaskAccounting:
    """Exact integer totals by mask, with separate directory-root corrections.

    Every node contributes one entry to its active mask. A directory which is a
    measurement root contributes allocation but not an entry for the groups
    activated at that root. Group roots can overlap or contain other groups.
    No per-node paths, stamps or metrics are retained.
    """
    def __init__(self,names):
        self.names=tuple(names);self.buckets={};self.directory_roots={}

    def add(self,mask,own,regular,size,allocated):
        value=self.buckets.get(mask)
        if value is None:value=self.buckets[mask]=[0,0,0,0,0]
        value[1]+=allocated;value[4]+=1
        if regular:value[0]+=size;value[2]+=allocated;value[3]+=1
        elif own:self.directory_roots[own]=self.directory_roots.get(own,0)+1

    def finish(self):
        values=[[0,0,0,0,0] for _ in self.names]
        for mask,total in self.buckets.items():
            remaining=mask
            while remaining:
                bit=remaining&-remaining;value=values[bit.bit_length()-1]
                for index,amount in enumerate(total):value[index]+=amount
                remaining-=bit
        for own,count in self.directory_roots.items():
            remaining=own
            while remaining:
                bit=remaining&-remaining;values[bit.bit_length()-1][4]-=count;remaining-=bit
        return {name:dict(zip(FIELDS,value)) for name,value in zip(self.names,values)}


class CandidateInventory(reference.Inventory):
    """Experimental inventory with unchanged traversal and fingerprint bytes."""
    def __init__(self,helper,groups,dynamic_roots=(),*,maximum_entries=1000000):
        # The frozen constructor assigns names before it calls this override.
        self._accounting=None
        super().__init__(helper,groups,dynamic_roots,maximum_entries=maximum_entries)
        if self._accounting is not None:self.values=self._accounting.finish()
        self.accounting_masks=0 if self._accounting is None else len(self._accounting.buckets)
        del self._accounting

    def _walk(self,path,inherited,maximum):
        row=os.stat(path,follow_symlinks=False)
        need(row.st_dev==self._device,'Inventory allocation crosses filesystem')
        directory=stat.S_ISDIR(row.st_mode);regular=stat.S_ISREG(row.st_mode)
        need(directory or regular,'Symlink or special entry in counted inventory')
        need(not regular or row.st_nlink==1,'Aliased allocation file')
        if directory:
            marker=(row.st_dev,row.st_ino)
            need(marker not in self._directories,'Directory alias in counted inventory')
            self._directories.add(marker)
        self.entries+=1;need(self.entries<=maximum,'Resource inventory entry bound exceeded')
        own=self._bits.get(path,0);mask=inherited|own
        if self._accounting is None:self._accounting=MaskAccounting(self.names)
        self._accounting.add(mask,own,regular,row.st_size,row.st_blocks*512)
        dynamic=any(_under(path,root) for root in self.dynamic)
        ancestor=directory and any(_under(root,path) for root in self.dynamic)
        if not dynamic:
            # Allowed children may update an ancestor's timestamps, nlink and
            # allocated blocks. Its identity and every old sibling stay pinned.
            fields=(row.st_dev,row.st_ino,row.st_mode) if ancestor else (
                row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,
                row.st_mtime_ns,row.st_ctime_ns,row.st_blocks)
            self._hash.update(path.encode('utf-8','surrogateescape')+b'\0')
            for field in fields:self._hash.update(str(field).encode()+b'\0')
            self.immutable_entries+=1
        if directory:
            with os.scandir(path) as iterator:names=sorted(entry.name for entry in iterator)
            for name in names:self._walk(path+'/'+name,mask,maximum)
            after=os.stat(path,follow_symlinks=False)
            need((after.st_dev,after.st_ino,after.st_mode,after.st_nlink,after.st_size,
                after.st_mtime_ns,after.st_ctime_ns,after.st_blocks)==
                (row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,
                row.st_mtime_ns,row.st_ctime_ns,row.st_blocks),'Directory changed during resource scan')
        else:
            after=os.stat(path,follow_symlinks=False)
            need((after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns,
                after.st_blocks,after.st_nlink,after.st_mode)==
                (row.st_dev,row.st_ino,row.st_size,row.st_mtime_ns,row.st_ctime_ns,
                row.st_blocks,row.st_nlink,row.st_mode),'Resource file changed during inventory scan')


def fixture_helper(root):
    """Only pure canonical-root operations required by the isolated inventory."""
    def dedup_roots(paths):
        result=[]
        for path in sorted({Path(path) for path in paths},key=lambda path:len(path.parts)):
            need(path.is_absolute() and path==path.resolve() and not path.is_symlink(),'Canonical storage root required')
            if not any(path==old or old in path.parents for old in result):result.append(path)
        return result
    return SimpleNamespace(BASE=Path(root),dedup_roots=dedup_roots,MIB=1024**2,
        ALLOCATIONS=dict(control=4*1024**2,indices=24*1024**2,monitor=4*1024**2))


def synthetic_rows(count,groups,pattern):
    """Deterministic small records; none describe the production filesystem."""
    need(1<=count<=16384 and 1<=groups<=16,'Small synthetic experiment required')
    rows=[]
    for index in range(count):
        if pattern=='single_group':mask=1<<(index%groups)
        elif pattern=='overlap_five':mask=sum(1<<((index+offset)%groups) for offset in range(min(5,groups)))
        elif pattern=='all_groups':mask=(1<<groups)-1
        else:raise ValueError('Named synthetic overlap pattern required')
        regular=index%7!=0;own=0 if index%11 else mask
        rows.append((mask,own,regular,(index*7919)%65537,((index%5)+1)*4096))
    return rows


def _account_once(kind,names,rows,loops):
    result=None
    for _ in range(loops):
        accounting=kind(names)
        for row in rows:accounting.add(*row)
        result=accounting.finish()
    return result


def _timed_pair(functions,rounds):
    """Alternate A/B and B/A; report per-round process CPU and wall seconds."""
    samples={name:[] for name in functions}
    for turn in range(rounds):
        names=list(functions)
        if turn%2:names.reverse()
        for name in names:
            cpu=time.process_time();wall=time.perf_counter();functions[name]()
            samples[name].append(dict(cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall))
    return samples


def _python_peak(function):
    tracemalloc.start()
    try:function();return tracemalloc.get_traced_memory()[1]
    finally:tracemalloc.stop()


def _summary(samples):
    return {name:dict(median_cpu_seconds=statistics.median(row['cpu_seconds'] for row in values),
        median_wall_seconds=statistics.median(row['wall_seconds'] for row in values),samples=values)
        for name,values in samples.items()}


def benchmark(*,records=4096,groups=16,loops=4,rounds=7,tree_files=128):
    """Bounded generated-row and private-tree experiments, never real data."""
    need(1<=loops<=8 and 3<=rounds<=9 and 1<=tree_files<=256,'Small bounded experiment required')
    names=tuple('group_%02d'%index for index in range(groups));results={}
    for pattern in ('single_group','overlap_five','all_groups'):
        rows=synthetic_rows(records,groups,pattern)
        old=lambda:_account_once(ReferenceAccounting,names,rows,loops)
        new=lambda:_account_once(MaskAccounting,names,rows,loops)
        need(old()==new(),'Generated accounting parity failed')
        old();new()  # Same warm-up before the interleaved measured rounds.
        samples=_summary(_timed_pair(dict(reference=old,candidate=new),rounds))
        for name,function in (('reference',old),('candidate',new)):samples[name]['python_peak_bytes']=_python_peak(function)
        results[pattern]=dict(records=records,groups=groups,loops=loops,integer_metrics_equal=True,
            candidate_cpu_change_percent=100*(samples['candidate']['median_cpu_seconds']/samples['reference']['median_cpu_seconds']-1),**samples)
    with tempfile.TemporaryDirectory(prefix='gefs-mask-prototype-',dir='/tmp') as tmp:
        root=Path(tmp);tree=root/'fixture';tree.mkdir()
        for index in range(tree_files):
            folder=tree/('branch_%02d'%(index%8));folder.mkdir(exist_ok=True)
            (folder/('file_%04d'%index)).write_bytes(bytes(index%127))
        helper=fixture_helper(root)
        private_trees={}
        for pattern in ('all_groups','heterogeneous'):
            sets={'group_%02d'%index:[str(tree)] for index in range(groups)}
            if pattern=='heterogeneous':
                for index in range(3,groups):
                    sets['group_%02d'%index]=[str(tree/('branch_%02d'%(index%min(8,tree_files))))]
            old=lambda:reference.Inventory(helper,sets)
            new=lambda:CandidateInventory(helper,sets)
            before,after=old(),new()
            need(before.values==after.values and before.fingerprint==after.fingerprint
                and before.entries==after.entries,'Whole private inventory parity failed')
            old();new()
            samples=_summary(_timed_pair(dict(reference=old,candidate=new),rounds))
            for name,function in (('reference',old),('candidate',new)):samples[name]['python_peak_bytes']=_python_peak(function)
            private_trees[pattern]=dict(files=tree_files,entries=before.entries,groups=groups,
                group_memberships_per_entry=sum(value['entries']+len(before.roots[name]) for name,value in before.values.items())/before.entries,
                metrics_and_fingerprint_equal=True,
                candidate_cpu_change_percent=100*(samples['candidate']['median_cpu_seconds']/samples['reference']['median_cpu_seconds']-1),**samples)
    return dict(kind='isolated_gefs_mask_accounting_experiment_v1',reference=dict(path=str(REFERENCE_PATH),
        bytes=REFERENCE_BYTES,sha256=REFERENCE_SHA256),python=sys.version.split()[0],rounds=rounds,
        ordering='A/B then B/A alternating after one warm-up per candidate',synthetic=results,private_trees=private_trees,
        memory_measurement='tracemalloc Python allocation peak; generated inputs built before tracing',
        measurements_are_live_resource_or_network_benchmarks=False,production_admission=False,
        network_requests=0,real_data_files_read=0,private_tree_removed=True)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--benchmark',action='store_true',required=True)
    args=parser.parse_args(argv)
    def forbid(event,arguments):
        if event in ('socket.connect','socket.getaddrinfo','socket.gethostbyname','socket.gethostbyaddr'):
            raise RuntimeError('Isolated accounting experiment forbids network')
    sys.addaudithook(forbid)
    resource.setrlimit(resource.RLIMIT_AS,(128*1024**2,128*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(30,30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,1024**2))
    print(json.dumps(benchmark(),sort_keys=True,allow_nan=False))
    return 0


if __name__=='__main__':raise SystemExit(main())
