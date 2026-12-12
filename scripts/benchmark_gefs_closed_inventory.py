#!/usr/bin/env python3
"""Read-only, postclosure comparison of two exactly matched inventory scans.

This measures inventory construction, not complete resource admission or a
production callback. It grants no acquisition, model fitting or source adoption.
The actual invocation belongs to the counted-closeout controller, after its
fixed handoff has been published. No lock is acquired and no file is written.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import stat
import statistics
import sys
import time
from types import SimpleNamespace

MIB = 1024**2
WORKTREES = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees')
BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
PYTHON = '/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python'
PRODUCTION = WORKTREES/'gefs_bounded_reader_recovery_20261211/scripts'
CONTROL = BASE/'gefs_service_retry_20261211_r01/monitor/bounded_metadata_r02'
HANDOFF_PATH = CONTROL/'closed_metadata_handoff.json'
HANDOFF_REF = dict(path=str(WORKTREES/'gefs_continuation_readiness_20261211/scripts/prepare_gefs_metadata_handoff.py'),
    bytes=29743, sha256='4be428361f26e945cac18f5e4f1c65b556f52ac59e684a348f819f879a69d280')
BOUNDED_REF = dict(path=str(PRODUCTION/'gefs_bounded_resources.py'), bytes=40639,
    sha256='5eda49f539a5db28d94070dbfd887d1d97c83747d6976a9b7c7501a6fe83669c')
PROTOTYPE_REF = dict(path=str(Path(__file__).with_name('gefs_inventory_mask_prototype.py').resolve()),
    bytes=14214, sha256='0acc3aacc943ef071e19d872c361675a001ce190573ab4f669a2616d43e64ba0')
ACCEPTANCE_AUTHORITY = str(PRODUCTION.parent/'docs/model_audit/gefs_metadata_clock_acceptance_authority_20261211.json')
OWNERS = (
    (2026029,1936286093,[PYTHON,'-B',str(PRODUCTION/'continue_gefs_bounded_metadata.py'),'--authority',str(CONTROL/'authority.json')]),
    (2026337,1936292036,[PYTHON,'-B',str(PRODUCTION/'continue_gefs_bounded_metadata.py'),'--authority',str(CONTROL/'authority.json'),'--phase','inventory']),
    (2025615,1936279958,[PYTHON,'-B','-']),
    (2037242,1936441944,[PYTHON,'-B',str(PRODUCTION/'accept_gefs_bounded_metadata_clock.py'),'--authority',ACCEPTANCE_AUTHORITY,'--wait']),
    (2053674,1936638879,[PYTHON,'-B',HANDOFF_REF['path'],'--watch-until','2026-12-12T01:25:00+00:00','--poll-seconds','30','--maximum-seconds','7200']),
)
REQUIRED_CLOSED_FILES = (CONTROL/'production.parent.exit.json',
    CONTROL/'bounded_metadata_clock.acceptance.json',HANDOFF_PATH)
LIMITS = dict(address_space_bytes=512*MIB, file_size_bytes=64*MIB,
    cpu_seconds=300, wall_seconds=900, stdout_bytes=128*1024, measured_rounds=3,
    warmups_per_variant=1, maximum_entries=1000000)


def need(ok, message):
    if not ok: raise ValueError(message)


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def stamp(row):
    return (row.st_dev,row.st_ino,row.st_size,row.st_mtime_ns,row.st_ctime_ns,row.st_mode,row.st_nlink)


def read_closed(path, maximum):
    path=Path(path)
    need(path.is_absolute() and path==path.resolve() and not path.is_symlink(),'Canonical evidence path required')
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=maximum,
        'Bounded unaliased regular evidence required')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as stream:
        need(stamp(os.fstat(stream.fileno()))==stamp(before),'Evidence replaced before read')
        raw=stream.read(maximum+1);after=os.fstat(stream.fileno())
    need(stamp(before)==stamp(after)==stamp(path.lstat()) and len(raw)==before.st_size,
        'Evidence changed during bounded read')
    return raw


def identity(path, maximum=256*MIB):
    # The original closure includes a 182 MB ledger. Hash it in bounded chunks;
    # retain no full payload alongside the inventory or historical replay.
    path=Path(path)
    need(path.is_absolute() and path==path.resolve() and not path.is_symlink(),'Canonical evidence path required')
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=maximum,
        'Bounded unaliased regular evidence required')
    digest=hashlib.sha256();total=0;fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as stream:
        need(stamp(os.fstat(stream.fileno()))==stamp(before),'Evidence replaced before hash')
        while True:
            raw=stream.read(min(MIB,maximum-total+1))
            if not raw: break
            total+=len(raw);need(total<=maximum,'Evidence exceeds hash bound');digest.update(raw)
        after=os.fstat(stream.fileno())
    need(stamp(before)==stamp(after)==stamp(path.lstat()) and total==before.st_size,
        'Evidence changed during streaming hash')
    return dict(path=str(path),bytes=total,sha256=digest.hexdigest())


def checked(ref, maximum=256*MIB):
    need(type(ref) is dict and set(ref)=={'path','bytes','sha256'} and type(ref['bytes']) is int,
        'Exact source or evidence reference required')
    need(identity(ref['path'],maximum)==ref,'Bound source or evidence changed')
    return Path(ref['path'])


def load_pinned(ref,name):
    # Verify the expected length before hashing/importing a source. No bytecode.
    need(Path(ref['path']).stat().st_size==ref['bytes'],'Pinned source size changed')
    path=checked(ref)
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    checked(ref)
    return module


def process_state(pid):
    root=Path('/proc')/str(pid)
    try: raw=(root/'stat').read_text()
    except FileNotFoundError: return None
    fields=raw.rsplit(')',1)[1].split()
    need(len(fields)>=20,'Bounded kernel process identity required')
    ticks=int(fields[19]);state=fields[0]
    if state in ('Z','X'): return dict(start_ticks=ticks,state=state,argv=None)
    try: command=(root/'cmdline').read_bytes()
    except FileNotFoundError: return None
    need(0<len(command)<=65536 and command.endswith(b'\0'),'Bounded live process command required')
    argv=[part.decode('utf-8','strict') for part in command[:-1].split(b'\0')]
    after=(root/'stat').read_text().rsplit(')',1)[1].split()
    need(int(after[19])==ticks and after[0]==state,'Process changed during identity read')
    return dict(start_ticks=ticks,state=state,argv=argv)


def closed_gate(*,owners=OWNERS,required=REQUIRED_CLOSED_FILES,reader=process_state):
    observations=[]
    for pid,ticks,argv in owners:
        current=reader(pid)
        matching=current is not None and current['start_ticks']==ticks
        if matching and current['state'] not in ('Z','X'):
            need(current['argv']==argv,'Original live process command changed')
            raise ValueError('Original producer, acceptance or handoff owner is still active')
        observations.append(dict(pid=pid,start_ticks=ticks,closed=True,
            observation='absent_or_reused' if not matching else current['state']))
    for path in required:
        # Existence alone is only the early gate; complete cryptographic and
        # scientific validation follows through the pinned handoff procedure.
        read_closed(path,128*1024 if Path(path)==HANDOFF_PATH else 2*MIB)
    return observations


def immutable_witnesses(helper,bounded,manifest,consumer):
    """Exact production immutable-binding recipe, without a lock/owner probe."""
    module=helper._FROZEN;path=helper.OLD_AUTH;ancestors=[]
    for level in ('recovery','source','qualified','shared','physical'):
        ancestors.append(helper.validate_ancestor(module,path,level))
        if level!='physical':
            path=module.OLD_AUTH;module=helper._FROZEN.load(module.FROZEN,'_benchmark_ancestor_'+level)
    _,_,_,m,_,_=bounded.adapter_modules(helper,module)
    auth,auth_ref=m.read_json_status(m.AUTH)
    need(auth_ref['sha256']==m.AUTH_SHA and m.verified_json(auth['manifest'])==manifest
        and m.verified_json(auth['consumer_authorization'])==consumer,'Original measurement inputs differ')
    refs=[ref for ancestor in ancestors for ref in ancestor['immutable_bindings']]
    refs.extend([m.identity(m.AUDITOR),m.identity(m.HELPER),auth_ref,helper.identity(helper.CAMPAIGN_CONFIG)])
    return [ref['path'] for ref in refs]+[str(bounded.METADATA_SOURCE),str(Path(bounded.__file__).resolve())]


def production_inputs(ctx,bounded):
    """The pure input/profile portion of the unchanged producer's setup()."""
    c,p=ctx.c,ctx.producer
    need(p['sources']['bounded_resources']==BOUNDED_REF,'Actual frozen inventory reference required')
    helper=c.resources(p);manifest=c.read_resource_manifest(p['resource_manifest'])
    consumer=c.read(c.checked(p['consumer_authorization']));base=c.read(c.checked(p['old_authority']))
    additions=sorted(set(base['additional_preparation_roots']+[str(c.ROOT),
        str(c.BASE/'gefs_503_index_recovery_20261210_r01'),str(c.BASE/'terminal_reconciliation_20261210_r01')]))
    profile=dict(runtime=manifest['runtime'],output_root=str(c.OUTPUT),additional_retention_roots=additions,
        additional_ancillary_roots=additions,additional_summary_roots=[],maximum_output_bytes=24*c.MIB)
    witnesses=immutable_witnesses(helper,bounded,manifest,consumer)
    return SimpleNamespace(helper=helper,manifest=manifest,consumer=consumer,profile=profile,
        witnesses=witnesses,dynamic=(Path(p['runtime']),Path(p['output_root'])))


def memory():
    values={}
    for line in Path('/proc/self/status').read_text().splitlines():
        key,_,value=line.partition(':')
        if key in ('VmSize','VmRSS','VmPeak','VmHWM'): values[key+'_KiB']=int(value.split()[0])
    values['process_cumulative_ru_maxrss_KiB']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return values


def result_inventory(index):
    return dict(values=index.values,fingerprint=index.fingerprint,entries=index.entries,
        immutable_entries=index.immutable_entries,roots=index.roots,dynamic=list(index.dynamic))


def timed_scan(factory):
    before=memory();cpu=time.process_time();wall=time.perf_counter()
    index=factory()
    elapsed=time.perf_counter()-wall;cpu_elapsed=time.process_time()-cpu
    return index,dict(wall_seconds=elapsed,cpu_seconds=cpu_elapsed,memory_before=before,memory_after=memory())


def compare_scans(reference_factory,candidate_factory,*,gate,validate,rounds=3,closed_tree_factory=None):
    need(type(rounds) is int and rounds==LIMITS['measured_rounds'],'Exactly three matched rounds required')
    samples=[];warmups=[];expected=None;mask_count=None;full_expected=None;full_scans=[]
    # Warmup ordering is declared; timed rounds reverse AB/BA/AB. Validation,
    # process checks, equality and GC are outside the constructor measurements.
    sequence=[('warmup',0,('reference','candidate'))]+[
        ('measured',number,('reference','candidate') if number%2 else ('candidate','reference'))
        for number in range(1,rounds+1)]
    factories=dict(reference=reference_factory,candidate=candidate_factory)
    for kind,number,order in sequence:
        for variant in order:
            gate();validate();gc.collect()
            index,timing=timed_scan(factories[variant])
            value=result_inventory(index)
            if expected is None: expected=value
            else: need(value==expected,'Matched inventory totals, membership or fingerprint changed')
            if variant=='candidate':
                count=index.accounting_masks
                need(type(count) is int and 0<count<=len({root for roots in index.roots.values() for root in roots}),
                    'Actual accounting mask cardinality exceeds root activation bound')
                if mask_count is None: mask_count=count
                else: need(mask_count==count,'Accounting mask cardinality changed')
            del index;gate();validate()
            row=dict(variant=variant,round=number,**timing)
            (warmups if kind=='warmup' else samples).append(row)
            if kind=='warmup' and variant=='reference' and closed_tree_factory is not None:
                # Group construction has now finished. Freeze the *entire*
                # same tree, including both production-dynamic namespaces,
                # before the candidate warmup and all measured rounds.
                frozen,full_timing=timed_scan(closed_tree_factory)
                full_expected=result_inventory(frozen);del frozen
                full_scans.append(dict(stage='before_candidate_warmup_and_measured_rounds',**full_timing))
                gate();validate();gc.collect()
    if closed_tree_factory is not None:
        gate();validate();gc.collect();frozen,full_timing=timed_scan(closed_tree_factory)
        need(result_inventory(frozen)==full_expected,'Entire closed inventory tree changed, including dynamic namespaces')
        del frozen;full_scans.append(dict(stage='after_all_matched_rounds',**full_timing));gate();validate()
    summary={}
    for variant in factories:
        selected=[row for row in samples if row['variant']==variant]
        summary[variant]={key:statistics.median(row[key] for row in selected) for key in ('wall_seconds','cpu_seconds')}
    change={key:100*(1-summary['candidate'][key]/summary['reference'][key])
        for key in ('wall_seconds','cpu_seconds')}
    paired=[next(row['wall_seconds'] for row in samples if row['round']==number and row['variant']=='reference')
        -next(row['wall_seconds'] for row in samples if row['round']==number and row['variant']=='candidate')
        for number in range(1,rounds+1)]
    return dict(warmups=warmups,samples=samples,medians=summary,percent_lower=change,
        inventory=expected,accounting_masks=mask_count,
        root_activation_bound=len({root for roots in expected['roots'].values() for root in roots}),
        untimed_entire_tree_stability=dict(verified=closed_tree_factory is not None,
            scans=full_scans,fingerprint=None if full_expected is None else full_expected['fingerprint'],
            excluded_from_variant_timing=True),
        advancement=dict(paired_wall_seconds_saved=paired,median_paired_wall_seconds_saved=statistics.median(paired),
            preregistered_minimum_median_seconds=0.5,all_three_pairs_positive=all(value>0 for value in paired),
            eligible_for_separate_full_callback_qualification=all(value>0 for value in paired) and statistics.median(paired)>=0.5,
            deployment_authorized=False))


def verify_refs(refs):
    for ref in refs: checked(ref)


def full_ancestry_refs(manifest):
    """Use current closed identities, retaining prefix roles in frozen replay.

    A historical prefix identity is not a current whole-file identity. The
    pinned handoff replays its prefix; the benchmark rechecks the corresponding
    complete closed descendant from the frozen manifest's evidence closure.
    """
    closed={ref['path']:ref for ref in manifest['closed_evidence']}
    result=[]
    for row in manifest['ancestry']['ledger_refs']:
        ref=row['identity'];current=closed.get(ref['path'])
        if row.get('prefix') is False:
            need(current is None or current==ref,'Whole-file ancestry and closed identities differ')
            result.append(ref);continue
        need(row.get('prefix') is True,'Explicit ancestry reference role required')
        need(current is not None and current['bytes']>=ref['bytes'],
            'Historical ledger requires its full closed evidence identity')
        if current['bytes']==ref['bytes']:
            need(current==ref,'Equal-length ancestry and closed identities differ')
        result.append(current)
    return result


def run(handoff_ref=None):
    started=time.monotonic();own_ref=identity(Path(__file__).resolve())
    closed=closed_gate()  # Must precede context and any scan.
    handoff=load_pinned(HANDOFF_REF,'_closed_inventory_handoff')
    saved_ref=identity(HANDOFF_PATH,128*1024)
    if handoff_ref is not None: need(handoff_ref==saved_ref,'Exact counted handoff reference differs')
    saved=handoff.parse(read_closed(HANDOFF_PATH,128*1024))
    ctx=handoff.context();fresh=handoff.prepare(ctx)
    need(canonical(saved)==canonical(fresh),'Counted saved handoff does not reproduce')
    prepare_seconds=time.monotonic()-started;del fresh;gc.collect();closed_gate()
    cert=handoff.parse(handoff.bound(saved['acceptance']))
    original=cert['original_status']
    refs=ctx.a.evidence_refs(original['phase_receipt'],original['parent_receipt'],original['outer_exit'],cert['original_ledger'])
    refs.extend([HANDOFF_REF,saved_ref,saved['acceptance'],handoff.AUTHORITY,handoff.ACCEPTANCE,
        ctx.auth['plan'],ctx.plan['production_authority'],ctx.plan['production_plan'],
        ctx.producer['remaining_manifest'],ctx.producer['metadata_plan'],*ctx.producer['sources'].values()])
    refs.extend(ctx.manifest['closed_evidence'])
    refs.extend(ref for run in saved['prior_runs'] for ref in (run['receipt'],run['ledger']))
    refs.extend(full_ancestry_refs(ctx.manifest))
    unique={}
    for ref in refs:
        need(unique.setdefault(ref['path'],ref)==ref,'Conflicting closed evidence reference')
    refs=list(unique.values())
    bounded=load_pinned(BOUNDED_REF,'_closed_inventory_exact_reference')
    prototype=load_pinned(PROTOTYPE_REF,'_closed_inventory_candidate')
    adjacent_ref=identity(prototype.REFERENCE_PATH)
    need(adjacent_ref['bytes']==BOUNDED_REF['bytes'] and adjacent_ref['sha256']==BOUNDED_REF['sha256'],
        'Candidate adjacent reference must equal the frozen production source')
    refs.extend([own_ref,PROTOTYPE_REF,BOUNDED_REF,adjacent_ref,ctx.producer['source'],ctx.a.CONTROLLER_REF])
    inputs_started=time.monotonic();inputs=production_inputs(ctx,bounded)
    input_seconds=time.monotonic()-inputs_started;gc.collect()
    # Resources._inventory performs the first reference warmup using the exact
    # production group factory. Later scans use the groups it exposes unchanged.
    first=[True]
    def reference_factory():
        if first[0]:
            first[0]=False
            return bounded.Resources._inventory(inputs)
        return bounded.Inventory(inputs.helper,inputs._groups,inputs.dynamic)
    def candidate_factory():
        return prototype.CandidateInventory(inputs.helper,inputs._groups,inputs.dynamic)
    validation_seconds=[0.0]
    def validate():
        at=time.monotonic();verify_refs(refs);validation_seconds[0]+=time.monotonic()-at
    comparisons=compare_scans(reference_factory,candidate_factory,gate=closed_gate,validate=validate,
        closed_tree_factory=lambda:bounded.Inventory(inputs.helper,inputs._groups,()))
    closed_gate();validate()
    return dict(kind='gefs_postclosure_inventory_benchmark_v1',status='MEASURED_NOT_ADOPTED',
        source=own_ref,sources=dict(handoff=HANDOFF_REF,reference=BOUNDED_REF,
            prototype=PROTOTYPE_REF,prototype_adjacent_reference=adjacent_ref),
        counted_handoff=saved_ref,acceptance=saved['acceptance'],closed_owners=closed,
        producer_profile=inputs.profile,production_witnesses=inputs.witnesses,
        dynamic_roots=[str(path) for path in inputs.dynamic],limits=LIMITS,
        stages=dict(handoff_and_full_historical_validation_seconds=prepare_seconds,
            input_and_group_binding_seconds=input_seconds,repeated_evidence_validation_seconds=validation_seconds[0],
            complete_elapsed_seconds=time.monotonic()-started),comparison=comparisons,
        memory_reporting='Per-scan endpoint Vm values; ru_maxrss/VmPeak/VmHWM are cumulative process peaks including setup, not variant-isolated peaks.',
        measured_scope='Inventory construction only; validation, GC and closed-process checks excluded from timed scans.',
        complete_resource_guard_qualified=False,production_callback_speedup_established=False,
        resource_admission_performed=False,authority_extended=False,http_requests=0,
        locks_acquired=False,runtime_files_written=False,source_adopted=False,models_fitted=False)


def readonly_audit(event,args):
    if event=='open':
        _,mode,flags=args
        write=any(character in (mode or '') for character in ('w','a','x','+'))
        write=write or bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
        if write: raise PermissionError('Benchmark forbids filesystem writes')
    if (event.startswith('socket.') or event.startswith('subprocess.')
        or event in ('os.system','os.fork','os.forkpty','os.posix_spawn','fcntl.flock','fcntl.lockf')
        or event in ('os.remove','os.rmdir','os.rename','os.mkdir','os.chmod','os.chown','os.utime',
            'os.link','os.symlink','os.truncate','shutil.copyfile','shutil.copymode','shutil.copystat')):
        raise PermissionError('Benchmark forbids network, locks, subprocesses and filesystem mutation')


def enforce_limits():
    for kind,amount in ((resource.RLIMIT_AS,LIMITS['address_space_bytes']),
        (resource.RLIMIT_FSIZE,LIMITS['file_size_bytes']),(resource.RLIMIT_CPU,LIMITS['cpu_seconds'])):
        _,hard=resource.getrlimit(kind)
        need(hard==resource.RLIM_INFINITY or hard>=amount,'Outer process limit is below declared benchmark limit')
        resource.setrlimit(kind,(amount,amount))
    def expired(signum,frame): raise TimeoutError('Finite benchmark wall limit reached')
    signal.signal(signal.SIGALRM,expired);signal.setitimer(signal.ITIMER_REAL,LIMITS['wall_seconds'])


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--handoff-ref',help='Optional exact JSON path/bytes/sha256 reference to the counted fixed handoff.')
    args=parser.parse_args(argv)
    sys.dont_write_bytecode=True;enforce_limits();sys.addaudithook(readonly_audit)
    ref=None if args.handoff_ref is None else json.loads(args.handoff_ref)
    if ref is not None: need(ref.get('path')==str(HANDOFF_PATH),'Only the fixed counted handoff is permitted')
    result=run(ref);raw=canonical(result)
    need(len(raw)+1<=LIMITS['stdout_bytes'],'Bounded benchmark stdout exceeded')
    sys.stdout.buffer.write(raw+b'\n');sys.stdout.buffer.flush()


if __name__=='__main__': main()
