#!/usr/bin/env python3
"""Record zero-request retirement of the unused metadata r01 preparation.

Preparation and receipt validation are read-only. Publication writes one new,
immutable receipt through the existing source-bound monitor allocation. No old
file, authority, request allowance, clock or scientific result is changed.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE/'gefs_service_retry_20261211_r01'
OLD_CONTROL = ROOT/'monitor/metadata_service_r01'
OLD_AUTHORITY = OLD_CONTROL/'authority.json'
OLD_PLAN = OLD_CONTROL/'plan.json'
META = BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
OLD_SOURCE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_service_retry_20261211/scripts/continue_gefs_service_metadata.py')
OLD_SOURCE_SHA = 'e03208292702e1c4b08089444067fc4a9354a44c465d5cbb8034a54bdb696a52'
OLD_AUTHORITY_SHA = '279a7afecd80a7da29a8f53f711f360e5be282ff1d741e26b3ebc21a72f59f95'
OLD_PLAN_SHA = 'a4fb7da1701b7516ce99b041f2e4aef6d7b6c35647b89604f33b66bd1ac4f9f0'
RESOURCE_SOURCE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_service_retry_20261211/scripts/gefs_service_retry_resources.py')
RESOURCE_SHA = 'b28067aec0d6c395bf6aba4c359ed8a940650820ff44f6dcf319beb153bee060'
OUTPUT = ROOT/'monitor/required_scope_r01/prior_metadata_zero_request_retirement.json'
SUCCESSOR_CONTROL = ROOT/'monitor/required_metadata_r02'
SUCCESSOR_SOURCE = Path(__file__).resolve().with_name('continue_required_gefs_metadata.py')
SUCCESSOR_OUTPUTS = {name:str(META/('run=required_weather_'+name+'_r02')) for name in ('pilot','inventory')}
PROC = Path('/proc')
MIB = 1024**2
FLAGS = dict(network_requests=0,native_GRIB_GETs=0,model_fits_started=0,
    old_authorities_changed=False,old_allowances_reset=False,old_clocks_changed=False,
    source_adopted=False,fitting_authorized=False,input_release_promoted=False,
    article_changed=False,reference_fits_modified=False,existing_processes_signalled=0,
    new_execution_authorized=False)


def need(ok,message):
    if not ok:raise ValueError(message)


def identity(path,maximum=2*MIB):
    p=Path(path)
    need(p.is_absolute() and p==p.resolve() and p.is_file() and not p.is_symlink(),
        'Canonical bounded regular evidence required')
    before=p.stat()
    need(before.st_nlink==1 and before.st_size<=maximum,'Aliased or oversized evidence')
    raw=p.read_bytes();after=p.stat()
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==
        (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns) and len(raw)<=maximum,
        'Evidence changed during read')
    return dict(path=str(p),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def checked(ref):
    need(type(ref) is dict and set(ref)=={'path','bytes','sha256'}
        and type(ref['bytes']) is int and ref['bytes']>=0 and identity(ref['path'])==ref,
        'Bound evidence changed')
    return Path(ref['path'])


def read(path):
    before=identity(path)
    def pairs(items):
        result={}
        for key,value in items:
            need(key not in result,'Duplicate JSON key');result[key]=value
        return result
    value=json.loads(Path(path).read_bytes(),object_pairs_hook=pairs,
        parse_constant=lambda _value:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))
    need(identity(path)==before,'JSON evidence changed during read')
    return value


def canonical_directory(path):
    p=Path(path)
    need(p.is_absolute() and p==p.resolve() and p.is_dir() and not p.is_symlink(),
        'Canonical existing preparation directory required')
    return p


def process_matches(source=OLD_SOURCE,authority=OLD_AUTHORITY,*,proc_root=None):
    """Inspect only this user's processes; exact source/authority identifies r01.

    No PID is signalled. Relative script/authority arguments resolve against the
    process's own working directory. PID disappearance is benign; an unreadable
    same-user process or an identity change requires review.
    """
    root=PROC if proc_root is None else Path(proc_root);matches=[]
    for entry in root.iterdir():
        if not entry.name.isdigit():continue
        try:
            if entry.stat().st_uid!=os.getuid():continue
            first=(entry/'stat').read_text().rsplit(')',1)[1].split()
            argv=[os.fsdecode(part) for part in (entry/'cmdline').read_bytes().split(b'\0') if part]
            second=(entry/'stat').read_text().rsplit(')',1)[1].split()
            need(len(first)>19 and len(second)>19 and first[19]==second[19],
                'Process identity changed during retirement check')
            if second[0] in ('Z','X') or not argv:continue
            options=[]
            for index,arg in enumerate(argv):
                if arg=='--authority':
                    need(index+1<len(argv),'Incomplete metadata authority argument')
                    options.append(argv[index+1])
                elif arg.startswith('--authority='):options.append(arg.split('=',1)[1])
            if not options:continue
            relevant=[arg for arg in argv if Path(arg).name==Path(source).name]
            module_mode=any(argv[index:index+2]==['-m',Path(source).stem] for index in range(len(argv)))
            if not relevant and not module_mode:continue
            def resolve_argument(argument):
                candidate=Path(argument)
                return candidate.resolve() if candidate.is_absolute() else ((entry/'cwd').resolve()/candidate).resolve()
            if not any(resolve_argument(arg)==Path(authority) for arg in options):continue
            if not module_mode and not any(resolve_argument(arg)==Path(source) for arg in relevant):continue
            matches.append(dict(pid=int(entry.name),start_ticks=int(second[19]),argv=argv))
        except FileNotFoundError:
            continue
    return sorted(matches,key=lambda row:row['pid'])


def successor_binding(retirement_ref,old_plan):
    """Validate later r02 permission without hashing its source into retirement."""
    a=read(SUCCESSOR_CONTROL/'authority.json');p=read(checked(a['plan']))
    need(a['kind']=='gefs_required_metadata_authority_v1' and a['root_review_approved'] is True
        and p['kind']=='gefs_required_metadata_plan_v1' and a['source']==p['source']
        and checked(a['source'])==SUCCESSOR_SOURCE
        and a['runtime']==p['runtime']==str(SUCCESSOR_CONTROL) and p['retirement']==retirement_ref
        and p['output_roots']==SUCCESSOR_OUTPUTS and p['maximum_parents']==9
        and type(p['maximum_parents']) is int and p['maximum_attempts']==18
        and type(p['maximum_attempts']) is int and p['limits']==old_plan['limits'],
        'Exact new r02 source, retirement, shared caps and output authority required')
    for key in ('source_adopted','fitting_authorized','old_authorities_changed','old_allowances_reset',
            'article_changed','reference_fits_modified','input_release_promoted'):
        need(a[key] is False and p[key] is False,'Successor preparation permission changed')


def prepare(root_plan=None,*,allow_successor=False,retirement_ref=None):
    """Read-only exact proof; creates no authority, lock, request or file."""
    old=canonical_directory(OLD_CONTROL);canonical_directory(META)
    need(sorted(path.name for path in old.iterdir())==['authority.json','plan.json'],
        'Prior metadata preparation is not exactly unlaunched plan and authority')
    authority_ref,plan_ref,source_ref=identity(OLD_AUTHORITY),identity(OLD_PLAN),identity(OLD_SOURCE)
    need(authority_ref['sha256']==OLD_AUTHORITY_SHA and plan_ref['sha256']==OLD_PLAN_SHA
        and source_ref['sha256']==OLD_SOURCE_SHA and source_ref['bytes']==45037,
        'Frozen prior metadata authority, plan or source changed')
    a,p=read(OLD_AUTHORITY),read(OLD_PLAN)
    need(a['kind']=='gefs_service_metadata_authority_v1' and a['root_review_approved'] is True
        and p['kind']=='gefs_service_metadata_plan_v1' and a['plan']==plan_ref
        and a['source']==p['source']==source_ref and a['runtime']==p['runtime']==str(OLD_CONTROL),
        'Exact prior metadata source and namespace closure required')
    need(p['maximum_parents']==9 and type(p['maximum_parents']) is int
        and p['maximum_attempts']==18 and type(p['maximum_attempts']) is int,
        'Prior shared sample limits changed')
    for key in ('source_adopted','fitting_authorized','old_authorities_changed','old_allowances_reset',
            'article_changed','reference_fits_modified','input_release_promoted'):
        need(a[key] is False and p[key] is False,'Prior preparation permissions changed')
    for ref in p['sources'].values():checked(ref)
    checked(p['root_plan'])
    expected={name:str(META/('run=service_retry_'+name+'_r01')) for name in ('pilot','inventory')}
    need(p['output_roots']==expected,'Exact prior output roots required')
    for path in expected.values():
        candidate=Path(path)
        need(candidate==candidate.resolve() and not candidate.exists() and not candidate.is_symlink(),
            'Prior metadata production output exists or is aliased')
    ledgers=[]
    for run in META.glob('run=*'):
        canonical_directory(run)
        path=run/'requests.jsonl'
        if path.exists() or path.is_symlink():ledgers.append(str(path))
    if ledgers:
        need(allow_successor and retirement_ref is not None
            and set(ledgers)<={str(Path(path)/'requests.jsonl') for path in SUCCESSOR_OUTPUTS.values()},
            'Existing shared metadata requests cannot receive zero-request retirement')
        successor_binding(retirement_ref,p)
    matches=process_matches(OLD_SOURCE,OLD_AUTHORITY)
    need(not matches,'Prior metadata source and authority still have an active process')
    return dict(kind='gefs_unlaunched_metadata_retirement_v1',
        status='UNLAUNCHED_ZERO_REQUESTS_CONFIRMED',retired_from_current_preparation=True,
        retirement_basis='Unlaunched full-inventory dependency is superseded by separately reviewed required-source preparation',
        runtime=str(OUTPUT.parent),source=identity(Path(__file__).resolve()),
        prospective_plan=None if root_plan is None else identity(Path(root_plan).resolve()),
        retired_authority=authority_ref,retired_plan=plan_ref,retired_source=source_ref,
        prior_directory_entries=['authority.json','plan.json'],prior_output_roots=expected,
        prior_output_roots_absent=True,all_shared_metadata_run_ledgers_absent_at_retirement=True,
        later_validation_permits_only_successor_outputs=SUCCESSOR_OUTPUTS,
        active_prior_source_authority_processes=matches,process_scope='Same-user exact source and authority; PID/start/argv checked; no signals',
        prior_request_allowance_spent=0,prior_owned_children_started=0,
        shared_metadata_maximum_parents=9,shared_metadata_maximum_new_attempts=18,
        old_authority_rewritten=False,**FLAGS)


def validate_receipt(ref):
    need(checked(ref)==OUTPUT,'Exact new retirement receipt path required')
    value=read(OUTPUT)
    plan=value.get('prospective_plan')
    if plan is not None:checked(plan)
    expected=prepare(None if plan is None else plan['path'],allow_successor=True,retirement_ref=ref)
    need(json.dumps(value,sort_keys=True,allow_nan=False)==json.dumps(expected,sort_keys=True,allow_nan=False),
        'Retirement receipt or current unspent state changed')
    return value


def publish(output=None,root_plan=None):
    output=OUTPUT if output is None else Path(output)
    need(Path(output)==OUTPUT,'Retirement output must use the exact new monitor namespace')
    value=prepare(root_plan)
    need(identity(RESOURCE_SOURCE)['sha256']==RESOURCE_SHA,'Frozen resource helper changed')
    spec=importlib.util.spec_from_file_location('_retire_unlaunched_resource',RESOURCE_SOURCE)
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    need(helper.ROOT==ROOT and helper.ALLOCATIONS['monitor']==4*MIB
        and helper.METADATA_EXECUTION_QUALIFIED is False,'Exact existing monitor allocation required')
    with helper.packet_lock():
        helper.guard(65536,packet='monitor')
        # Re-read unspent state after potentially slow admission, before writing.
        need(value==prepare(root_plan),'Retirement state changed during admission')
        ref=helper.save(OUTPUT,value,packet='monitor')
    validate_receipt(ref)
    return ref


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--plan',type=Path)
    args=parser.parse_args(argv)
    result=prepare(args.plan) if args.output is None else publish(args.output,args.plan)
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    return 0


if __name__=='__main__':raise SystemExit(main())
