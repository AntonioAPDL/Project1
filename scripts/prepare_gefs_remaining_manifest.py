#!/usr/bin/env python3
"""Prepare a read-only, source-bound remaining GEFS metadata inventory.

No authority, output directory, ledger, lock or request is created. Admission
uses the existing complete independent sample audits. Subsequent validation
treats the old retirement as historical evidence; it never changes its scope
to admit a third ledger. A separate prospective controller must authorize and
account for the one explicitly named new output.
"""
from __future__ import annotations
import argparse
from collections import Counter
import gc
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
META = BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
CONTROL = BASE/'gefs_service_retry_20261211_r01/monitor/required_metadata_role_r01'
OUTPUT = META/'run=bounded_continuation_r01'
ROLE_REF = dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_role_recovery_20261211/scripts/continue_gefs_role_recovery.py',
    bytes=56335, sha256='ca8d1e031eb5dcc30f7bbdd6920c508adb6b3d186f1f70cdc3c52a81ce29ba51')
PLAN_REF = dict(path=str(META/'plan.r03.json'), bytes=602568,
    sha256='3c9237d60e871f696900dd4d3a1c1c607188f9490c484987bdedbe476c54bd03')
TERMINAL_REF = dict(path=str(CONTROL/'receipt.json'), bytes=5405,
    sha256='a1fe4890ea43e2e0cec0da192bff639de643e2d4d809ec9bd7249fd82ae330e9')
INVENTORY_REF = dict(path=str(META/'run=required_weather_inventory_r02/receipt.json'), bytes=8812,
    sha256='6f0777503199b8432d4c79484ec968c888813cc6c558e8c9ec2938a840542e3d')
EXPECTED_COSTS = dict(attempts=10, body_bytes=26033, header_bytes=3980,
    uncertain_body_bytes=0, uncertain_header_bytes=0)
FLAGS = dict(network_requests=0, native_GRIB_GETs=0, model_fits_started=0,
    source_adopted=False, fitting_authorized=False, input_release_promoted=False,
    article_changed=False, reference_fits_modified=False, execution_authorized=False,
    old_authorities_changed=False, old_allowances_reset=False, automatic_retries=0)
_MODULES = {}
_CACHE = {}


def need(ok, message):
    if not ok: raise ValueError(message)


def identity(path):
    p=Path(path)
    before=witness(p);h=hashlib.sha256()
    with p.open('rb') as stream:
        for raw in iter(lambda:stream.read(65536),b''):h.update(raw)
    after=witness(p)
    need(stamp(before)==stamp(after),'Evidence changed during read')
    return dict(path=str(p),bytes=before.st_size,sha256=h.hexdigest())


def stamp(value):
    return (value.st_dev,value.st_ino,value.st_size,value.st_mtime_ns,
        value.st_ctime_ns,value.st_nlink,value.st_mode)


def witness(path):
    p=Path(path)
    need(p.is_absolute() and p==p.resolve() and not p.is_symlink(),
        'Canonical nonsymlink evidence required')
    value=p.stat()
    need(stat.S_ISREG(value.st_mode) and value.st_nlink==1,'Unaliased regular evidence required')
    return value


def checked(ref):
    need(isinstance(ref,dict) and set(ref)=={'path','bytes','sha256'} and identity(ref['path'])==ref,
        'Immutable evidence identity changed')
    return Path(ref['path'])


def read(path):
    p=Path(path);before=witness(p);need(before.st_size<=8*1024**2,'Bounded JSON required')
    raw=p.read_bytes();need(len(raw)<=8*1024**2 and stamp(before)==stamp(witness(p)),
        'Bound JSON changed during read')
    def pairs(items):
        result={}
        for key,value in items:
            need(key not in result,'Duplicate JSON key');result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def load(ref,name):
    path=checked(ref);key=ref['path'],ref['sha256']
    if key not in _MODULES:
        sys.path.insert(0,str(path.parent))
        try:
            spec=importlib.util.spec_from_file_location(name,path)
            value=importlib.util.module_from_spec(spec);sys.modules[name]=value;spec.loader.exec_module(value)
            _MODULES[key]=value
        finally:sys.path.pop(0)
    return _MODULES[key]


def evidence_refs(value):
    if isinstance(value,dict):
        if set(value)=={'path','bytes','sha256'}:yield value
        else:
            for item in value.values():yield from evidence_refs(item)
    elif isinstance(value,list):
        for item in value:yield from evidence_refs(item)


def exact_registry(prior_runs,allow_prospective_output=False):
    expected={r['ledger']['path'] for r in prior_runs}
    allowed_roots={str(Path(r['ledger']['path']).parent) for r in prior_runs}
    if allow_prospective_output:allowed_roots.add(str(OUTPUT))
    actual=set()
    for directory in META.glob('run=*'):
        need(directory==directory.resolve() and not directory.is_symlink() and directory.is_dir()
            and str(directory) in allowed_roots,'Unknown or aliased shared metadata run')
        path=directory/'requests.jsonl'
        if path.exists() or path.is_symlink():witness(path);actual.add(str(path))
    permitted=expected|({str(OUTPUT/'requests.jsonl')} if allow_prospective_output else set())
    need(expected<=actual<=permitted,'Unknown or missing shared metadata ledger')
    need(not OUTPUT.is_symlink() and OUTPUT==OUTPUT.resolve(),'Canonical prospective output required')
    need(allow_prospective_output or not OUTPUT.exists(),'Prospective output must remain unspent at admission')
    if OUTPUT.exists():need(OUTPUT.is_dir(),'Regular prospective output directory required')


def measure_closed_metadata():
    """Measure immutable prior occupancy; exclude only the explicitly new run."""
    logical=allocated=files=entries=0;paths=[]
    for current,dirs,names in os.walk(META,followlinks=False):
        current=Path(current)
        dirs[:]=sorted(d for d in dirs if current/d!=OUTPUT)
        for p in [current,*[current/d for d in dirs],*[current/n for n in names]]:
            need(not p.is_symlink(),'Symlink in historical metadata occupancy')
        # A legitimate new child may grow META's directory-entry allocation.
        # That live root is measured by the resource controller, rather than
        # being mistaken for immutable old-file occupancy in this certificate.
        st=current.stat()
        if current!=META:allocated+=st.st_blocks*512
        entries+=1
        for name in sorted(names):
            p=current/name;st=p.stat();need(p.is_file() and st.st_nlink==1,'Aliased/special historical metadata file')
            logical+=st.st_size;allocated+=st.st_blocks*512;files+=1;entries+=1;paths.append(str(p))
        need(entries<=4096,'Finite historical metadata entry bound exceeded')
    return dict(logical_bytes=logical,allocated_bytes=allocated,files=files,entries=entries,
        root_directory_allocation_excluded_from_static_measurement=True,
        live_resource_guard_must_measure_root_directory=True),paths


def mode(row):
    return ('both_missing' if row['parent'] is None and row['index_payload'] is None else
        'HEAD_only_missing' if row['parent'] is None else
        'index_only_missing' if row['index_payload'] is None else 'fully_retained')


def remaining_scope(plan,completed,worker,historical):
    rows=plan['tasks'];keys=[r['task']['source_key'] for r in rows]
    need(len(rows)==len(set(keys))==960 and completed==set(keys[:9]),'Exact registered nine-parent completion required')
    remaining=[];queries=[];domain={};modes=Counter()
    for row in rows:
        if row['task']['source_key'] in completed:continue
        item=dict(row,mode=mode(row));modes[item['mode']]+=1;required=[]
        for method,missing in (('HEAD',row['parent'] is None),('GET',row['index_payload'] is None)):
            if not missing:continue
            url=row['task']['url']+('.idx' if method=='GET' else '')
            key=worker.exact(method,url);count=historical[key]
            need(type(count) is int and 0<=count<2,'Exhausted remaining exact request; no automatic retry')
            need(key not in domain,'Duplicate remaining exact query')
            domain[key]=count;required.append(key)
            queries.append(dict(method=method,url=url,range_start=None,range_end=None,exact_key=key,
                lifetime_attempts=count,body_reservation_bytes=131072 if method=='GET' else 0,
                header_reservation_bytes=16384))
        item['query_keys']=required;remaining.append(item)
    need(len(remaining)==951 and len(queries)==1886 and dict(modes)==
        dict(both_missing=939,HEAD_only_missing=8,fully_retained=4),'Exact remaining task/query/mode counts differ')
    need(sum(q['method']=='HEAD' for q in queries)==947 and sum(q['method']=='GET' for q in queries)==939,
        'Exact remaining HEAD/index query counts differ')
    return remaining,queries,domain,dict(modes)


def closed_sample(role,p,worker,selector,compatibility):
    """Independent immutable sample replay; no live old retirement admission."""
    terminal=read(checked(TERMINAL_REF));r=read(checked(INVENTORY_REF));cached=read(checked(terminal['cached_pilot']))
    need(terminal['status']=='CACHED_PILOT_AND_REMAINING_SAMPLE_FINISHED'
        and terminal['source']==p['source']==ROLE_REF and terminal['authority']==identity(CONTROL/'authority.json'),
        'Exact completed role packet required')
    role.audit_cached_pilot(p,CONTROL/'authority.json')
    original=read(checked(cached['original_failed_receipt']))
    need(original['status']=='HOLD' and original['error']==dict(type='Hold',message='Index ensemble role differs from exact parent'),
        'Original pilot HOLD must remain preserved')
    prior=[dict(directory=str(META/'run=required_weather_pilot_r02'),receipt=terminal['cached_pilot'],ledger=cached['ledger']),
        dict(directory=str(META/'run=required_weather_inventory_r02'),receipt=INVENTORY_REF,ledger=r['ledger'])]
    completed={};allqueries=set();totals=Counter();parent_refs=[]
    plan=read(checked(PLAN_REF));registered={v['task']['source_key']:v for v in plan['tasks']}
    base=read(checked(p['old_authority']));pilot=set(base['pilot_task_keys'])
    expected=[v['task']['source_key'] for v in plan['tasks'] if v['task']['source_key'] not in pilot][:8]
    need(set(r['parent_results'])==set(expected) and r['status']=='phase_complete' and r['error'] is None,
        'Exact completed next-eight inventory required')
    for receipt,run in ((cached,prior[0]),(r,prior[1])):
        need(receipt['source']==p['sources']['worker'] and receipt['adapter_source']==receipt['producing_source']==ROLE_REF
            and receipt['plan']==PLAN_REF and receipt['native_download_authorized'] is False
            and all(type(receipt.get(k)) is type(v) and receipt[k]==v for k,v in worker.FLAGS.items()),
            'Closed metadata producer or permission flags differ')
        need(all(type(receipt.get(k)) is int for k in ('new_attempts','body_bytes','header_bytes',
            'uncertain_body_bytes','uncertain_header_bytes','cumulative_metadata_attempts',
            'cumulative_metadata_body_bytes','cumulative_metadata_header_bytes')),
            'Integer closed sample counters required')
        cost,queries,responses=role.legacy().audit_metadata_ledger(checked(run['ledger']))
        request_ids=role.request_identities(checked(run['ledger']))
        need(not allqueries.intersection(queries),'A cached request was charged twice')
        allqueries.update(queries);totals.update(cost)
        need(cost==dict(attempts=receipt['new_attempts'],body=receipt['body_bytes'],header=receipt['header_bytes'],
            uncertain_body=receipt['uncertain_body_bytes'],uncertain_header=receipt['uncertain_header_bytes'])
            and len(responses)==cost['attempts'] and all(v['status']==200 for v in responses.values()),
            'Closed ledger, response or receipt costs differ')
        required=set()
        for key,ref in receipt['parent_results'].items():
            need(key not in completed and key in registered,'Duplicate or unregistered completed parent')
            value=read(checked(ref));parent_refs.append(ref);completed[key]=value;row=registered[key]
            raw=checked(value['index_payload']).read_bytes()
            need(value['task']==row['task'] and value['source_key']==key
                and value['request_ledger_path']==run['ledger']['path']
                and type(value.get('selected_native_bytes')) is int and type(value.get('native_cache_bytes')) is int
                and all(type(value.get(k)) is type(v) and value[k]==v for k,v in worker.FLAGS.items()),
                'Closed scientific parent or permission flags differ')
            ranges=compatibility.validate_ranges(worker,selector,value['task'],raw,value['parent'])
            need(ranges==value['ranges']==selector.selected_ranges(value['task'],raw,value['parent'])
                and value['selected_native_bytes']==sum(x['end']-x['start']+1 for x in ranges)
                and value['native_cache_bytes']==row['native_cache_bytes']<=value['selected_native_bytes'],
                'Closed original role/range/native-size evidence differs')
            for field,method,old in (('parent_retrieval','HEAD',row['parent']),('index_retrieval','GET',row['index_payload'])):
                retrieval=value[field];url=row['task']['url']+('.idx' if method=='GET' else '')
                if old is not None:
                    need(retrieval['kind'].startswith('retained_bound_') and
                        (value['parent'] if method=='HEAD' else value['index_payload'])==old,'Retained parent/index identity differs')
                else:
                    required.add((method,url));rid=retrieval['request_id'];headers=responses[rid]['headers']
                    need(request_ids[rid]==(method,url) and headers==retrieval['response_headers']
                        and int(headers['Content-Length'])==(value['parent']['size'] if method=='HEAD' else len(raw)),
                        'Actual retrieval method/URL/header identity differs')
                    if method=='HEAD':need(headers['ETag']==value['parent']['etag'] and
                        headers['Last-Modified']==value['parent']['last_modified'],'Parent edition evidence differs')
                    else:need(headers['ETag']=='"'+hashlib.md5(raw).hexdigest()+'"','Retained index differs from actual GET digest')
        need(set(queries)==required,'Unexpected or missing cached/completed request')
    need(dict(totals)==dict(attempts=10,body=26033,header=3980,uncertain_body=0,uncertain_header=0)
        and len(allqueries)==10 and len(completed)==9,'Exact inherited once-only sample costs differ')
    need(r['cumulative_metadata_attempts']==10 and r['cumulative_metadata_body_bytes']==26033
        and r['cumulative_metadata_header_bytes']==3980,'Actual cumulative sample costs differ')
    return prior,completed,parent_refs


def build(*,admission,allow_prospective_output=False):
    role=load(ROLE_REF,'_remaining_frozen_role_packet')
    a=read(CONTROL/'authority.json');p=read(checked(a['plan']))
    need(a['source']==p['source']==ROLE_REF and p['metadata_plan']==PLAN_REF,'Exact completed source/task plan required')
    if admission:
        role.validate(CONTROL/'authority.json',cleanup=True)
        role.audit_inventory(p,CONTROL/'authority.json')
    worker=load(p['sources']['worker'],'_remaining_frozen_worker')
    selector=load(p['sources']['selector'],'_remaining_frozen_selector')
    compatibility=load(p['sources']['role_compatibility'],'_remaining_frozen_role_compatibility')
    priors,completed,parent_refs=closed_sample(role,p,worker,selector,compatibility)
    exact_registry(priors,allow_prospective_output)
    # Use the frozen setup only at admission. Later validation reuses its exact,
    # bound ancestry list, independently verified below, without old admission.
    original=read(checked(p['preceding_plan']));base=read(checked(original['old_authority']))
    certificate=read(checked(p['closed_partial_certificate']))
    ancestry=[]
    for row in base['historical_ledger_ancestry']:
        replacement=next((v for v in (certificate['ledger'],certificate['numerical']['ledger'])
            if v['path']==row['identity']['path']),None)
        ancestry.append(dict(identity=replacement,prefix=False) if replacement else row)
    worker.validate_ancestry_refs(ancestry)
    historical=worker.ancestry_counts(ancestry)
    # The old two accepted receipts remain one entry per physical ledger. The
    # prospective output is never supplied as a prior run or silently credited.
    if not allow_prospective_output or not (OUTPUT/'requests.jsonl').exists():
        counts,spend,previous=worker.load_prior(META,dict(prior_runs=priors,plan=PLAN_REF))
    else:
        counts=Counter();spend=dict(attempts=10,body_bytes=26033,header_bytes=3980,attempt_keys=set());previous=completed
        for run in priors:
            raw=checked(run['ledger']).read_bytes();counts.update(worker.request_events(raw))
        spend['attempt_keys']=set(counts)
    need(spend['attempts']==10 and spend['body_bytes']==26033 and spend['header_bytes']==3980
        and len(previous)==9 and len(spend['attempt_keys'])==10,'Frozen prior spending must remain inherited exactly once')
    historical.update(counts);del counts
    h=hashlib.sha256()
    for key in sorted(historical):h.update(key.encode()+b'\0'+str(historical[key]).encode()+b'\0')
    full_count=len(historical);full_attempts=sum(historical.values())
    remaining,queries,domain,modes=remaining_scope(read(checked(PLAN_REF)),set(completed),worker,historical)
    historical.clear();del historical;gc.collect()
    # Bind cached indexes, including HEAD-only tasks. Missing parent evidence
    # stays missing; no object size or unobserved range is invented.
    for row in remaining:
        if row['index_payload'] is not None:
            raw=checked(row['index_payload']).read_bytes();compatibility.role_signature(row['task'],raw)
            if row['parent'] is not None:compatibility.validate_ranges(worker,selector,row['task'],raw,row['parent'])
    storage,paths=measure_closed_metadata()
    need(storage['logical_bytes']<=worker.LIMITS['retained_bytes'],'Historical metadata already exceeds retained cap')
    refs=list(evidence_refs([p,read(checked(TERMINAL_REF)),certificate,parent_refs,read(checked(PLAN_REF))]))
    refs.extend([ROLE_REF,PLAN_REF,TERMINAL_REF,INVENTORY_REF,identity(CONTROL/'authority.json'),a['plan']])
    refs.extend(identity(path) for path in paths)
    for run in priors:refs.extend([run['receipt'],run['ledger']])
    unique={}
    for ref in refs:
        # Historical ledger prefixes retain their explicit ancestry role; use
        # the complete current closed file identity as immutable evidence here.
        current=identity(ref['path'])
        if current!=ref:
            need(any(row['prefix'] and row['identity']==ref for row in ancestry),'Bound evidence identity changed')
            worker.checked(ref,prefix=True)
        unique[current['path']]=current
    return dict(kind='gefs_remaining_metadata_manifest_v1',source=identity(Path(__file__).resolve()),
        metadata_plan=PLAN_REF,original_plan=PLAN_REF,frozen_worker=p['sources']['worker'],frozen_selector=p['sources']['selector'],
        role_compatibility=p['sources']['role_compatibility'],output_root=str(OUTPUT),prior_runs=priors,
        sample=dict(terminal=TERMINAL_REF,authority=identity(CONTROL/'authority.json'),plan=a['plan'],
            cached_pilot=priors[0]['receipt'],inventory=INVENTORY_REF,closed_ledgers=[r['ledger'] for r in priors],
            completed_parent_refs=parent_refs,completed_keys=sorted(completed),counts=dict(parents=9,distinct_queries=10),
            costs=dict(EXPECTED_COSTS),prior_spend=dict(spend,attempt_keys=sorted(spend['attempt_keys'])),
            original_HOLD_preserved=True,fully_cached_controls=4),
        historical_retirement=certificate['retirement'],historical_retirement_source=certificate['retirement_source'],
        historical_retirement_is_not_new_namespace_permission=True,
        ancestry=dict(ledger_refs=ancestry,full_replayed_key_count=full_count,full_replayed_attempts=full_attempts,
            full_counts_sha256=h.hexdigest(),query_projection=domain,full_frozen_replay_performed=True),
        remaining_rows=remaining,remaining_queries=queries,query_domain=domain,modes=modes,
        counts=dict(remaining_parents=951,HEADs=947,index_GETs=939,queries=1886,modeled_single_phase_guard_callbacks=3779),
        limits=dict(worker.LIMITS),cost_bounds=dict(additional_body_reservation_bytes=123076608,
            additional_header_reservation_bytes=30900224,remaining_attempt_capacity=1886,
            all_first_pass_queries_leave_no_retry_capacity=True,retention_upper_bound_proven=False),
        storage=storage,closed_evidence=sorted(unique.values(),key=lambda r:r['path']),
        retained_numerical_evidence_bound_without_new_acceptance=True,**FLAGS)


def prepare():
    return build(admission=True)


def validate_manifest(ref,*,allow_prospective_output=False,force_deep=False):
    value=read(checked(ref))
    need(value['kind']=='gefs_remaining_metadata_manifest_v1' and value['source']==identity(Path(__file__).resolve()),
        'Exact remaining-manifest source required')
    for key,expected in FLAGS.items():
        need(type(value.get(key)) is type(expected) and value[key]==expected,'Manifest cannot grant execution permissions')
    exact_registry(value['prior_runs'],allow_prospective_output)
    # Closed producers must remain stopped even when immutable evidence caches.
    role=load(ROLE_REF,'_remaining_frozen_role_packet');role.prior_plan()
    for name in ('coordinator.launch.json','qualification.inventory.launch.json','inventory.launch.json'):
        launch=read(CONTROL/name);actual=role.process_identity(launch['pid'])
        need(not(actual.get('alive') and actual.get('start_ticks')==launch['start_ticks']),
            'Completed role-packet producer is active again')
    stamps=tuple((r['path'],*stamp(witness(r['path']))) for r in value['closed_evidence'])
    key=ref['path'],ref['sha256']
    if force_deep or _CACHE.get(key)!=stamps:
        actual=build(admission=False,allow_prospective_output=allow_prospective_output)
        need(actual==value,'Remaining manifest does not reproduce its exact closed evidence')
        _CACHE[key]=stamps
    return value


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--validate',type=Path)
    args=parser.parse_args()
    value=prepare() if args.validate is None else validate_manifest(identity(args.validate),force_deep=True)
    print(json.dumps(value,sort_keys=True,allow_nan=False));return 0


if __name__=='__main__':raise SystemExit(main())
