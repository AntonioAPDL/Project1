#!/usr/bin/env python3
"""Versioned, finite GEFS continuation with exact ancestry and service holds.

Only orchestration changes. Qualified transport, native decoding and numerical
operators remain frozen dependencies; preparation and replay are offline.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import signal
import subprocess
import sys
import time

import collect_gefs_mean_future as future
import gefs_mean_deferred_transport as deferred_transport

BASE=future.preflight.BASE
STAGE=BASE/'gefs_service_recovery_20261209_r01'
RUNTIME=STAGE/'future_mean'
DEFAULT_PARENT=BASE/'weather_input_recovery_20261209_r01/future_mean/continue_receipt.json'
FAMILY=future.STAGE/'future_accounting_family'
LIMITS=dict(future.LIMITS,retained_bytes=4*future.GIB)
FLAGS=future.FLAGS
WINDOWS={'index_probe':dict(attempts=224,body_bytes=32*1024**2),
    'native_probe':dict(attempts=25,body_bytes=16*1024**2),
    'pilot':dict(attempts=896,body_bytes=128*1024**2),
    'collect':dict(attempts=68634,body_bytes=8*future.GIB)}
SERVICE=dict(absent_retry_after_seconds=900,recovery_backoffs_seconds=[900,1800,3600],
    maximum_failed_recovery_checks=3,execution_seconds=24*3600,automatic_process_restarts=0)
PILOT='2021-02-07'
require,read,identity,checked,now=future.require,future.read,future.identity,future.checked,future.now
REFERENCE=Path(__file__).resolve().parent/'reference/legacy_continuation.py'
if not REFERENCE.exists():REFERENCE=BASE/'weather_input_recovery_20261209_r01/future_mean/sources/continue_gefs_mean_future.py'
_spec=importlib.util.spec_from_file_location('gefs_continuation_v1_reference',REFERENCE)
legacy=importlib.util.module_from_spec(_spec);sys.modules[_spec.name]=legacy;_spec.loader.exec_module(legacy)


class WindowBoundary(ValueError):pass
class ExecutionBoundary(ValueError):pass


def prefix_checked(ref):
    actual=identity(ref['path'],ref['bytes'])
    require(actual==ref,'Bound ledger prefix changed');return Path(ref['path'])


def utc(value=None):
    if value is None:return datetime.now(timezone.utc)
    require(isinstance(value,str),'Timestamp must be an explicit string')
    parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
    require(parsed.tzinfo is not None and parsed.utcoffset() is not None,'Naive timestamp is forbidden')
    return parsed.astimezone(timezone.utc)


class Context:
    def __init__(self,runtime=RUNTIME):
        self.runtime=Path(runtime).resolve();self.stage=self.runtime.parent
    def directory(self,task,create=False):
        path=self.runtime/'cache'/hashlib.sha256(task['url'].encode()).hexdigest()
        if create:
            for name in ('indexes','native_messages','responses'):(path/name).mkdir(parents=True,exist_ok=True)
        return path
    def manifest(self):return read(self.runtime/'manifest.json')
    def roots(self,manifest):
        return [dict(name='current',root=str(self.runtime/'cache'),layout='url_sha256'),*manifest['cache_roots']]


def source_modules():
    local=Path(__file__).resolve().parent
    return sorted({Path(__file__).resolve(),*(Path(m.__file__).resolve() for m in sys.modules.values()
        if getattr(m,'__file__',None) and Path(m.__file__).suffix=='.py' and Path(m.__file__).resolve().parent==local)})


def ancestry(receipt_path):
    nodes=[];seen=set();path=Path(receipt_path)
    while True:
        ref=identity(path);require(ref['sha256'] not in seen,'Ancestry cycle or duplicate receipt');seen.add(ref['sha256'])
        receipt=read(path);require(receipt.get('status') in ('failed','complete','finished_with_holds','deferred_service'),
            'Parent must have a closed terminal receipt')
        manifest_ref=receipt['manifest'];manifest=read(checked(manifest_ref));kind=manifest['kind']
        ledger_ref=receipt.get('ledger',receipt.get('ledger_prefix'));checked(ledger_ref)
        ledger_raw=Path(ledger_ref['path']).read_bytes()
        counts=future.preflight.ledger_counts(ledger_raw)
        if receipt['status']=='failed':
            events=[json.loads(line) for line in ledger_raw.splitlines()]
            last=max(i for i,event in enumerate(events) if event['event']=='request')
            tail=events[last:];headers=[event for event in tail if event['event']=='response_headers']
            require(headers and headers[-1]['status']==503 and not any(event['event'] in ('body_charge','uncertain_body_bound_charge') for event in tail)
                and receipt.get('error',{}).get('type') in ('HTTP503','ValueError')
                and receipt['error']['message'] in ('Qualified exact GET returned HTTP 503; response body unread','Unexpected candidate HTTP status; response body left unread'),
                'Failed parent is not a qualified settled body-unread HTTP503')
        store=future.original.Storage(Path(ledger_ref['path']).parent,LIMITS)
        budget=future.original.Budget(Path(ledger_ref['path']).parent,LIMITS,store,'native',settle_abandoned=False)
        require(future.counters(budget)==receipt['counters'],'Parent counters differ from durable ledger')
        require(not budget.pending and not budget.reservations,'Parent accounting unsettled')
        lock_path=Path(ledger_ref['path']).parent/'.worker.lock'
        if lock_path.exists():
            with lock_path.open('r') as lock:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        require(not (Path(ledger_ref['path']).parent/'service_stop.json').exists(),'Parent service stop requires a separate decision')
        for binding in manifest['sources']:
            checked(binding['frozen']);checked(binding['original'])
        node=dict(manifest=manifest_ref,receipt=ref,ledger=ledger_ref,counters=receipt['counters'],schema_version=manifest.get('schema_version',1))
        nodes.append(node)
        if kind=='gefs_future_mean_candidate_campaign':
            require(receipt['kind']=='gefs_future_mean_campaign_receipt','Root receipt kind changed');break
        require(kind=='gefs_future_mean_continuation_campaign','Unknown parent manifest kind')
        version=manifest.get('schema_version',1)
        if version==1:
            require(receipt['kind']=='gefs_future_mean_continuation_receipt_v1','Unsupported v1 parent receipt')
            path=checked(manifest['ancestor_receipt'])
        else:
            require(version==2 and receipt['kind']=='gefs_future_mean_generation_receipt' and receipt['closed'] is True,
                'Unsupported or still-open continuation generation')
            path=checked(manifest['parent_receipt'])
    nodes.reverse();root=read(checked(nodes[0]['manifest']))
    for previous,node in zip(nodes,nodes[1:]):
        prior=checked(previous['ledger']).read_bytes();raw=checked(node['ledger']).read_bytes()
        require(raw.startswith(prior),'Ancestry ledger is not an exact cumulative prefix')
    for node in nodes:
        manifest=read(checked(node['manifest']))
        require(manifest['tasks']==root['tasks'] and manifest['catalogue']==root['catalogue'], 'Root calendar/catalogue changed')
        for key in ('source_body_bytes','index_body_bytes','workers','maximum_attempts_per_request','maximum_total_attempts'):
            require(manifest['limits'][key]==LIMITS[key],'Ancestry lifetime policy changed')
        require(all(manifest.get(k)==v for k,v in FLAGS.items()),'Ancestry source/fitting flags changed')
    return nodes


def inherited_origins(nodes):
    result={}
    for node in reversed(nodes):
        receipt=read(checked(node['receipt']))
        for ref in receipt.get('completed_origins',[]):
            completion=read(checked(ref));origin=completion['origin']
            if origin not in result:
                checked(completion['manifest']);checked(completion['producer_source'])
                checked(completion['daily_means']);checked(completion['native_provenance']);result[origin]=ref
    return result


def root_family_id(root_manifest):return root_manifest['sha256']


def claim_token(manifest):
    raw=json.dumps([manifest['root_manifest'],manifest['parent_manifest'],manifest['parent_receipt']],sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()


def claim_child(ctx,manifest):
    FAMILY.mkdir(exist_ok=True);(FAMILY/'claims_v2').mkdir(exist_ok=True)
    with (FAMILY/'.owner.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        tip=FAMILY/'tip_v2.json';claim=FAMILY/'claims_v2'/(claim_token(manifest)+'.json')
        value=dict(kind='gefs_future_mean_family_child_v2',root_manifest=manifest['root_manifest'],
            parent_manifest=manifest['parent_manifest'],parent_receipt=manifest['parent_receipt'],
            parent_ledger=manifest['parent_ledger'],child_manifest=identity(ctx.runtime/'manifest.json'),child_runtime=str(ctx.runtime))
        if tip.exists():
            current=read(tip)
            require(current['child_manifest'] in (manifest['parent_manifest'],value['child_manifest']), 'Stale parent or competing family tip')
        else:
            # The v1 claim remains immutable; require the selected parent to be
            # its actual child rather than starting a sibling of that child.
            for old_claim in (FAMILY/'claims').glob('*.json'):
                old=read(old_claim)
                require(old['child_manifest'] in [n['manifest'] for n in manifest['ancestry']], 'Unreconciled existing family child')
        if claim.exists():require(read(claim)==value,'Another child owns this immediate parent')
        else:
            with claim.open('x') as stream:json.dump(value,stream,sort_keys=True);stream.write('\n');stream.flush();os.fsync(stream.fileno())
        future.original.legacy.atomic_json(tip,value)
    return identity(claim)


def aggregate_usage(ctx,manifest):
    roots=[Path(x) for x in manifest['retention_roots']]
    rows=[]
    for root in roots:
        files=[p for p in root.rglob('*') if p.is_file()] if root.exists() else []
        rows.append(dict(root=str(root),logical_bytes=sum(p.stat().st_size for p in files),
            allocated_bytes=sum(p.stat().st_blocks*512 for p in files)))
    return dict(roots=rows,logical_bytes=sum(x['logical_bytes'] for x in rows),allocated_bytes=sum(x['allocated_bytes'] for x in rows))


class Storage(future.original.Storage):
    def __init__(self,ctx,manifest):
        self.ctx,self.manifest=ctx,manifest;super().__init__(ctx.runtime,LIMITS)
        self.external_bytes=aggregate_usage(ctx,manifest)['logical_bytes']-self.bytes+64*1024**2
    def guard(self,incoming=0):
        require(self.external_bytes+self.bytes+incoming+65536<=4*future.GIB,'Aggregate candidate4GiB retention exceeded')
        require(shutil.disk_usage(self.root).free>=74*future.GIB+320*1024**2+incoming,'Joint reserve reached')
        super().guard(incoming)
    def reconcile(self):
        usage=aggregate_usage(self.ctx,self.manifest)
        require(usage['logical_bytes']+65536<=4*future.GIB,'Aggregate retention exceeded at boundary');self.guard();return usage


@contextmanager
def family_lock(ctx,manifest,*,acquisition=False):
    claim=read(manifest['family_claim']['path'])
    require(claim['child_manifest']==identity(ctx.runtime/'manifest.json'),'Family child claim changed')
    with (FAMILY/'.owner.lock').open('a') as owner:
        fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if acquisition:require(read(FAMILY/'tip_v2.json')['child_manifest']==identity(ctx.runtime/'manifest.json'),'Stale generation cannot acquire')
        with (ctx.runtime/'.worker.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);yield



def qualified_profile(value,source,root_manifest):
    require(value['kind']=='gefs_weather_producer_qualification' and value['schema_version']==1
        and value['root_review_approved'] is True and value['status']=='qualified'
        and value['root_manifest']==root_manifest
        and value['numerical_engine_sha256']=='60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb',
        'Root-approved numerical producer qualification required')
    matches=[ref for ref in value['producer_sources'] if (ref['bytes'],ref['sha256'])==(source['bytes'],source['sha256'])]
    require(matches,'Actual producer code bits absent from qualification')
    for ref in matches:checked(ref)
    require(any(profile==dict(manifest_kind='gefs_future_mean_continuation_campaign',manifest_schema_version=2,
        completion_kind='gefs_future_mean_origin_candidate',completion_schema_version=2,producer_sha256=source['sha256'])
        for profile in value['supported_schemas']), 'Producer lacks an explicit v2 schema qualification')
    return matches


def prepare(ctx,parent_receipt,qualification,pilot_origin=PILOT):
    nodes=ancestry(parent_receipt);parent=nodes[-1];root=nodes[0]
    require(not ctx.runtime.exists(),'Runtime already exists; never reset')
    root_manifest=read(checked(root['manifest']));require(root_manifest['tasks']==future.tasks(),'Root future target set changed')
    qualified=read(checked(identity(qualification)));qualified_profile(qualified,identity(Path(__file__)),root['manifest'])
    require(pilot_origin in {task['origin'] for task in root_manifest['tasks']},'Pilot outside registered scope')
    ctx.runtime.mkdir(parents=True);(ctx.runtime/'sources').mkdir();(ctx.runtime/'sources/reference').mkdir()
    paths=source_modules();bindings=[]
    for source in paths:
        target=ctx.runtime/'sources'/source.name;shutil.copyfile(source,target);bindings.append(dict(original=identity(source),frozen=identity(target)))
    target=ctx.runtime/'sources/reference/legacy_continuation.py';shutil.copyfile(REFERENCE,target)
    bindings.append(dict(original=identity(REFERENCE),frozen=identity(target)))
    shutil.copyfile(checked(parent['ledger']),ctx.runtime/'requests.jsonl')
    caches=[];retention=[future.preflight.MEAN,future.STAGE]
    for node in reversed(nodes):
        value=read(checked(node['manifest']));runtime=Path(node['manifest']['path']).parent
        caches.append(dict(name=node['manifest']['sha256'],root=str(runtime/'cache'),layout='url_sha256'))
        caches.extend(value['cache_roots']);retention.append(runtime.parent)
    caches=list({(x['root'],x['layout']):x for x in caches}.values())
    roots=[]
    for path in [*retention,ctx.stage]:
        path=Path(path).resolve()
        if any(path==p or p in path.parents for p in roots):continue
        roots=[p for p in roots if path not in p.parents];roots.append(path)
    manifest=dict(kind='gefs_future_mean_continuation_campaign',schema_version=2,created_utc=now(),runtime=str(ctx.runtime),
        root_manifest=root['manifest'],parent_manifest=parent['manifest'],parent_receipt=parent['receipt'],parent_ledger=parent['ledger'],
        ancestry=nodes,tasks=root_manifest['tasks'],catalogue=root_manifest['catalogue'],limits=LIMITS,window_limits=WINDOWS,
        service_policy=SERVICE,pilot_origin=pilot_origin,sources=bindings,producer_qualification=identity(qualification),
        qualified_source_chain=future.qualified_source_chain(),decoder_environment=future.original.daily.environment_evidence(),
        executed_dependencies={name:identity(module.__file__) for name,module in future.execution_dependencies().items()},
        cache_roots=caches,retention_roots=[str(p) for p in roots],origin_inheritance=inherited_origins(nodes),
        historical_requests=0,exact_future_origin_count=51,first_publication_proven=False,**FLAGS)
    manifest['family_claim']={'path':str(FAMILY/'claims_v2'/(claim_token(manifest)+'.json'))}
    future.original.old.immutable_json(ctx.runtime/'manifest.json',manifest);claim_child(ctx,manifest)
    store=Storage(ctx,manifest);store.reconcile()
    budget=future.original.Budget(ctx.runtime,LIMITS,store,'native',settle_abandoned=False)
    require(future.counters(budget)==parent['counters'],'Copied immediate-parent counters differ')
    return dict(status='prepared',network_requests=0,manifest=identity(ctx.runtime/'manifest.json'))


def verify(ctx,*,executed=False):
    manifest=ctx.manifest()
    require(manifest['kind']=='gefs_future_mean_continuation_campaign' and manifest['schema_version']==2 and manifest['runtime']==str(ctx.runtime),
        'Unsupported continuation schema or runtime')
    require(manifest['limits']==LIMITS and manifest['window_limits']==WINDOWS and manifest['service_policy']==SERVICE
        and manifest['tasks']==future.tasks() and manifest['first_publication_proven'] is False and all(manifest.get(k)==v for k,v in FLAGS.items()),'Finite policy changed')
    require(ancestry(manifest['parent_receipt']['path'])==manifest['ancestry'],'Ancestry changed')
    prefix=identity(ctx.runtime/'requests.jsonl',manifest['parent_ledger']['bytes'])
    require((prefix['bytes'],prefix['sha256'])==(manifest['parent_ledger']['bytes'],manifest['parent_ledger']['sha256']),'Inherited ledger prefix changed')
    qualified_profile(read(checked(manifest['producer_qualification'])),identity(Path(__file__)),manifest['root_manifest']);checked(manifest['catalogue'])
    for binding in manifest['sources']:checked(binding['original']);checked(binding['frozen'])
    require(future.qualified_source_chain()==manifest['qualified_source_chain'],'Qualified numerical chain changed')
    require(future.original.daily.environment_evidence()==manifest['decoder_environment'],'Decoder environment changed')
    frozen={Path(x['frozen']['path']).name:x['frozen'] for x in manifest['sources']}
    for name,module in future.execution_dependencies().items():
        actual=identity(module.__file__);saved=manifest['executed_dependencies'][name]
        require((actual['bytes'],actual['sha256'])==(saved['bytes'],saved['sha256']),'Executed helper changed: '+name)
        if executed:require(actual==frozen[Path(actual['path']).name],'Helper outside source closure: '+name)
    if executed:
        require(Path(__file__).resolve()==ctx.runtime/'sources'/Path(__file__).name,'Execute frozen canonical source')
        require(identity(REFERENCE)==frozen['legacy_continuation.py'],'Actual v1 reference outside source closure')
        allowed={x['frozen']['path'] for x in manifest['sources']}
        require(all(str(x) in allowed for x in source_modules()),'Executed source outside frozen closure')
    claim=read(manifest['family_claim']['path']);require(claim['child_manifest']==identity(ctx.runtime/'manifest.json'),'Child claim changed')
    return manifest


def cache_find(ctx,manifest,task,expected,*,start=None,end=None):
    for root in ctx.roots(manifest):
        directory=future.preflight.cache_directory(root,dict(url=task['url'],weather_issue_date=task['issue']))
        hit=future.preflight.cached_payload(directory,task['url']+('.idx' if start is None else ''),expected,start=start,end=end)
        if hit is not None:return hit
    return None


def reuse_or_fetch(ctx,manifest,task,expected,budget,payload,*,start=None,end=None):
    hit=cache_find(ctx,manifest,task,expected,start=start,end=end);own=ctx.directory(task,True)
    if hit is not None:
        raw,evidence=hit;target=future.core.response_receipt(own,task['url']+('.idx' if start is None else ''),start,end)
        budget.storage.json(target,read(checked(evidence['receipt'])))
        return raw,dict(receipt=identity(target),payload=evidence['payload'])
    require(payload is not None,'Offline recovery requires retained evidence')
    raw,_=payload(task['url']+('.idx' if start is None else ''),budget,own,expected,start=start,end=end)
    result=future.preflight.cached_payload(own,task['url']+('.idx' if start is None else ''),expected,start=start,end=end)
    require(result is not None and result[0]==raw,'Acquired exact response not retained');return result


def known_records(ctx,manifest,inv,*,decode=False):
    candidates=[]
    for node in manifest['ancestry']:
        receipt=read(checked(node['receipt']));candidates.extend(receipt.get('parent_records',[]))
    for node in manifest['ancestry']:
        root=Path(node['manifest']['path']).parent/'cache'
        candidates.extend(identity(path) for path in root.glob('*/parent_completion.json'))
    candidates.extend(identity(path) for path in (ctx.runtime/'cache').glob('*/parent_completion.json'))
    tasks={task['url']:task for task in manifest['tasks']};result={};refs={};validated={};signatures={}
    for ref in candidates:
        path=checked(ref);record=read(path);task=record['task'];url=task['url']
        require(task==tasks.get(url),'Parent outside finite targets or conflicting task identity')
        if ref['sha256'] not in validated:validated[ref['sha256']]=legacy.verify_record(task,record,inv,decode=decode)
        value=validated[ref['sha256']]
        signature=[(f['variable'],f['range'],f['decoded'],f['evidence']['payload']['bytes'],f['evidence']['payload']['sha256']) for f in value['fields']]
        require(url not in signatures or signatures[url]==signature,'Conflicting same-object native evidence cannot be shadowed')
        signatures[url]=signature;result[url]=value;refs[url]=ref
    return result,refs


def decode_field(task,field,raw,evidence):
    decoded=future.arithmetic.decode_grib_field(raw,role='provider_perturbed_mean' if task['role']=='provider_mean' else 'control',
        variable=field['short_name'],issue_date=task['issue'],lead_hours=task['lead'],surface_decoder=future.original.prior.decode_surface_evidence)
    return dict(variable=field['short_name'],range=field,evidence=evidence,decoded=decoded)


def field_from_cache(ctx,manifest,task,field,inv):
    cached=cache_find(ctx,manifest,task,inv[task['origin']]['objects'][task['key']],start=field['start'],end=field['end'])
    return None if cached is None else decode_field(task,field,*cached)


def recover(ctx):
    manifest=verify(ctx,executed=True)
    with family_lock(ctx,manifest):
        store=Storage(ctx,manifest);inv=future.inventories(read(checked(manifest['catalogue'])))
        known,refs=known_records(ctx,manifest,inv,decode=True);before=identity(ctx.runtime/'requests.jsonl');salvaged=[];indexes=0;fields=0;coverage=[]
        for task in manifest['tasks']:
            index=cache_find(ctx,manifest,task,inv[task['origin']]['objects'][task['key']+'.idx'])
            if index is None:coverage.append(dict(task=task,index_cached=False,native_fields_cached=0));continue
            indexes+=1;plan=future.index_record(task,*index,inv[task['origin']]);present=[]
            if task['url'] in known:present=known[task['url']]['fields']
            else:
                for field in plan['ranges']:
                    result=field_from_cache(ctx,manifest,task,field,inv)
                    if result is not None:present.append(result)
                if len(present)==2:
                    record=dict(task=task,index=plan,fields=present);path=ctx.directory(task,True)/'parent_completion.json'
                    store.json(path,record);known[task['url']]=record;refs[task['url']]=identity(path);salvaged.append(task)
            fields+=len(present);coverage.append(dict(task=task,index_cached=True,native_fields_cached=len(present),fields=present))
        store.json(ctx.runtime/'cache_inventory.json',dict(tasks=coverage,verified_cached_indexes=indexes,verified_cached_native_fields=fields,network_requests=0))
        blocked=[]
        budget=future.original.Budget(ctx.runtime,LIMITS,store,'native',settle_abandoned=False)
        events=[json.loads(line) for line in (ctx.runtime/'requests.jsonl').read_text().splitlines()]
        event_keys={};latest_status={};fatal_keys=set()
        for event in events:
            if event['event']=='request':event_keys[event['request_id']]=budget.key(event['url'],event.get('byte_start'),event.get('byte_end'))
            elif event['event']=='response_headers':latest_status[event_keys[event['request_id']]]=event['status']
            elif event['event']=='gefs_mean_deferred503_policy_fatal':fatal_keys.add(event['key'])
        require(not fatal_keys,'Unresolved fatal503 policy evidence cannot become a service hold')
        for row in coverage:
            if not row['index_cached']:
                task=row['task'];key=budget.key(task['url']+'.idx')
                if budget.attempts[key]>=2:
                    require(latest_status.get(key)==503,'Exhausted non503 index requires explicit resolution')
                    blocked.append(dict(task=task,range=None,request_key=key,reason='exhausted_index503',attempts=budget.attempts[key]))
                continue
            task=row['task'];index=cache_find(ctx,manifest,task,inv[task['origin']]['objects'][task['key']+'.idx']);plan=future.index_record(task,*index,inv[task['origin']])
            present={f['variable'] for f in row.get('fields',[])}
            for field in plan['ranges']:
                key=budget.key(task['url'],field['start'],field['end'])
                if field['short_name'] not in present and budget.attempts[key]>=2:
                    require(latest_status.get(key)==503,'Exhausted non503 native key requires explicit resolution')
                    blocked.append(dict(task=task,range=field,request_key=key,reason='exhausted_lifetime_request',attempts=budget.attempts[key]))
        state=dict(kind='gefs_future_mean_service_state_v2',request_holds=blocked,origin_holds={x['task']['origin']:'exhausted_lifetime_request' for x in blocked},
            deferred_requests={},family_not_before_utc=None,recovery_checks_failed=0,recovery_check_pending=False,recovery_request_class=None,recovery_classes={},last_failure=None)
        parent_receipt=read(checked(manifest['parent_receipt']))
        if 'service_state' in parent_receipt:
            inherited=read(checked(parent_receipt['service_state']))
            state.update(inherited)
            for item in blocked:
                if not any(old['request_key']==item['request_key'] for old in state['request_holds']):state['request_holds'].append(item)
                state['origin_holds'][item['task']['origin']]='exhausted_lifetime_request'
        store.json(ctx.runtime/'service_state.json',state)
        report=dict(status='passed',finished_utc=now(),manifest=identity(ctx.runtime/'manifest.json'),ledger_prefix=before,
            retained_parents=len(known),retained_native_fields=2*len(known),parent_records=list(refs.values()),salvaged_parents=salvaged,
            inherited_origins=manifest['origin_inheritance'],cache_inventory=identity(ctx.runtime/'cache_inventory.json'),
            network_requests=0,**FLAGS)
        require(identity(ctx.runtime/'requests.jsonl')==before,'Recovery changed accounting');store.json(ctx.runtime/'offline_recovery.json',report);store.reconcile();return report


def verify_qualification(manifest,auth):
    ref=manifest['producer_qualification'];require(auth['producer_qualification']==ref,'Window producer qualification differs')
    actual=identity(Path(__file__));matches=qualified_profile(read(checked(ref)),actual,manifest['root_manifest'])
    require(any(binding['frozen']==actual and binding['original'] in matches for binding in manifest['sources']),
        'Actual frozen producer is not bound to qualified original code')


def authorize(ctx,manifest,phase,window):
    root=ctx.runtime/'windows'/window;auth=read(root/'authorization.json')
    require(auth['root_review_approved'] is True and auth['phase']==phase and auth['window_id']==window
        and auth['manifest']==identity(ctx.runtime/'manifest.json') and auth['source']==identity(Path(__file__))
        and auth['limits']==LIMITS and auth['window_limits']==WINDOWS[phase],'Exact finite window authorization required')
    require(auth['ledger_before']==identity(ctx.runtime/'requests.jsonl'),'Window must bind latest entire ledger before append')
    recovery=read(checked(auth['offline_recovery']));require(recovery['status']=='passed' and recovery['retained_parents']>=635,'Retained recovery proof required')
    for ref in recovery['parent_records']:checked(ref)
    prefix_checked(recovery['ledger_prefix']);verify_qualification(manifest,auth)
    if phase in ('native_probe','pilot','collect'):
        previous=read(checked(auth['previous_gate']));require(previous['status'] in ('phase_complete','checkpoint') and previous['error'] is None,'Previous finite gate must pass')
        prefix_checked(previous['ledger_prefix'])
        required={'native_probe':'index_probe','pilot':'native_probe','collect':'pilot'}[phase]
        require(previous['phase']==required,'Wrong preceding gate')
        require(previous['manifest']==identity(ctx.runtime/'manifest.json') and previous['pilot_origin']==manifest['pilot_origin'],'Previous gate belongs to another generation or pilot')
        if phase=='native_probe':
            require(previous['status']=='phase_complete' and previous['indexed_parents']==224,'Complete224-index gate required')
            plan=read(checked(previous['index_plan']));require([item['task'] for item in plan['tasks']]==[task for task in manifest['tasks'] if task['origin']==manifest['pilot_origin']], 'Complete exact pilot index proof required')
        if phase=='pilot':
            proof=read(checked(previous['window_replay']))
            require(previous['phase_native_successes']>0 and proof['status']=='passed'
                and proof['checked_new_native_fields']==previous['phase_native_successes'] and proof['ledger_prefix']==previous['ledger_prefix'],'Actual native probe/replay required')
        if phase=='collect':require(manifest['pilot_origin'] in previous['completed_origins'] and previous['conversions'],'Complete converted pilot required before collection')
    return auth


class Budget(future.original.Budget):
    def __init__(self,ctx,manifest,store,phase,baseline):
        super().__init__(ctx.runtime,LIMITS,store,'indices' if phase=='index_probe' else 'native',settle_abandoned=False)
        self.ctx,self.manifest,self.execution_phase,self.baseline=ctx,manifest,phase,baseline;self.start_counters=future.counters(self);self.on_wire_success=None;self.actual_native_successes=0
    def event(self,record):
        super().event(record)
        if record['event']=='request_complete' and hasattr(self,'actual_native_successes') and not getattr(self.local,'next_is_index',False):self.actual_native_successes+=1
        if record['event']=='request_complete' and callable(getattr(self,'on_wire_success',None)):
            self.on_wire_success('index' if getattr(self.local,'next_is_index',False) else 'native')
    def before_request(self,url,start=None,end=None):
        super().before_request(url,start,end)
        allowance=future.original.daily.INDEX_LIMIT if start is None else end-start+1;limits=WINDOWS[self.execution_phase]
        if self.request_attempts-self.baseline['request_attempts']>=limits['attempts']:
            raise WindowBoundary('Cumulative finite phase attempt boundary reached')
        if self.bytes-self.baseline['bytes']+allowance>limits['body_bytes']:
            raise WindowBoundary('Cumulative finite phase body boundary reached')
        if self.execution_phase=='index_probe':require(start is None,'Index gate cannot request native bytes')
        if self.execution_phase in ('native_probe','pilot'):require(start is not None,'Native gate cannot request indexes')


def execution_clock(ctx,store):
    path=ctx.runtime/'execution_clock.json'
    if not path.exists():
        inherited=None
        if (ctx.runtime/'manifest.json').exists():
            manifest=ctx.manifest()
            if 'parent_receipt' in manifest:inherited=read(checked(manifest['parent_receipt'])).get('deadline')
        if inherited is not None:
            require(0<(utc(inherited['deadline_utc'])-utc(inherited['started_utc'])).total_seconds()<=SERVICE['execution_seconds'],
                'Inherited execution clock is invalid')
            store.json(path,inherited)
        else:store.json(path,dict(started_utc=now(),deadline_utc=(utc()+timedelta(seconds=SERVICE['execution_seconds'])).isoformat()))
    value=read(path);utc(value['started_utc']);utc(value['deadline_utc']);return value


def phase_baseline(ctx,store,phase,budget):
    name='native' if phase in ('native_probe','pilot') else phase;path=ctx.runtime/(name+'_baseline.json')
    if not path.exists():store.json(path,dict(**future.counters(budget),ledger_prefix=identity(ctx.runtime/'requests.jsonl')))
    prefix_checked(read(path)['ledger_prefix'])
    return read(path)


def field_paths(ctx,manifest=None,*,include_inherited=True):
    roots=[ctx.runtime/'cache']
    if include_inherited and manifest:
        roots.extend(Path(row['root']) for row in manifest['cache_roots'] if row['layout']=='url_sha256')
    paths=[]
    for root in dict.fromkeys(roots):paths.extend(root.glob('*/field=*_completion.json'))
    return sorted(set(paths))


def retained_field_count(ctx,known,manifest=None):
    keys={(url,field['variable']) for url,record in known.items() for field in record['fields']}
    for path in field_paths(ctx,manifest):
        value=read(path);keys.add((value['task']['url'],value['field']['variable']))
    return len(keys)


def native_success_keys(ledger,offset):
    requests={};successes=set()
    with Path(ledger).open() as stream:
        stream.seek(offset)
        for line in stream:
            event=json.loads(line)
            if event['event']=='request':requests[event['request_id']]=event
            elif event['event']=='request_complete':
                request=requests.get(event['request_id'])
                if request and not request['url'].endswith('.idx'):
                    successes.add(future.original.Budget.key(request['url'],request.get('byte_start'),request.get('byte_end')))
    return successes


def publish_progress(ctx,store,budget,phase,window,known,complete,state,status='running',error=None):
    value=dict(kind='gefs_future_mean_service_progress_v2',status=status,phase=phase,window_id=window,updated_utc=now(),
        retained_parents=len(known),retained_native_fields=len(budget.validated_field_keys),completed_origins=len(complete),complete_origin_dates=sorted(complete),
        held_origins=state['origin_holds'],total_origins=51,counters=future.counters(budget),pending_requests=len(budget.pending),
        active_reservations=len(budget.reservations),not_before_utc=state['family_not_before_utc'],
        recovery_checks_failed=state['recovery_checks_failed'],error=error,free_bytes=shutil.disk_usage(ctx.runtime).free,**FLAGS)
    store.json(ctx.runtime/'progress.json',value,immutable=False)


def before_get(ctx,clock):
    require(not (ctx.runtime/'GENERATION_CLOSED.json').exists(),'Closed generation cannot acquire')
    if (ctx.runtime/'STOP_AFTER_SETTLED_REQUEST').exists():raise WindowBoundary('Requested settled-request checkpoint')
    if utc()>=utc(clock['deadline_utc']):raise ExecutionBoundary('Persisted24-hour execution deadline reached')


def _service_classes(state):
    if 'recovery_classes' not in state:
        state['recovery_classes']={}
        if state.get('recovery_check_pending'):
            state['recovery_classes'][state.get('recovery_request_class') or 'native']=dict(pending=True,failed_checks=state.get('recovery_checks_failed',0))
    return state['recovery_classes']


def _service_summary(state):
    values=list(_service_classes(state).values());state['recovery_check_pending']=any(x['pending'] for x in values)
    state['recovery_checks_failed']=max([x['failed_checks'] for x in values if x['pending']] or [0])


def service_failure(state,error):
    request_class='index' if error.url.endswith('.idx') else 'native';classes=_service_classes(state)
    item=classes.setdefault(request_class,dict(pending=False,failed_checks=0))
    if item['pending']:item['failed_checks']+=1
    item['pending']=True;state['recovery_request_class']=request_class;_service_summary(state)
    delay=SERVICE['recovery_backoffs_seconds'][min(item['failed_checks'],2)]
    deadline=max(utc(error.service_not_before_utc),utc()+timedelta(seconds=delay))
    state['family_not_before_utc']=deadline.isoformat();state['last_failure']=dict(key=error.key,not_before_utc=error.service_not_before_utc,exhausted=error.exhausted)
    state['deferred_requests'][error.key]=dict(not_before_utc=error.not_before_utc)


def service_success(state,request_class):
    classes=_service_classes(state)
    if request_class in classes and classes[request_class]['pending']:
        classes[request_class]=dict(pending=False,failed_checks=0);_service_summary(state)
        if not state['recovery_check_pending']:state['family_not_before_utc']=None


def index_plan(ctx,manifest,task,inv,budget,payload):
    raw,evidence=reuse_or_fetch(ctx,manifest,task,inv[task['origin']]['objects'][task['key']+'.idx'],budget,payload)
    return future.index_record(task,raw,evidence,inv[task['origin']])


def process_parent(ctx,manifest,plan,inv,store,budget,payload):
    task=plan['task'];fields=[]
    for field in plan['ranges']:
        before_get(ctx,read(ctx.runtime/'execution_clock.json'))
        raw,evidence=reuse_or_fetch(ctx,manifest,task,inv[task['origin']]['objects'][task['key']],budget,payload,start=field['start'],end=field['end'])
        result=decode_field(task,field,raw,evidence);path=ctx.directory(task,True)/('field='+field['short_name']+'_completion.json')
        if path.exists():
            old=read(path);require(old['task']==task and old['field']['decoded']==result['decoded']
                and checked(old['field']['evidence']['payload']).read_bytes()==raw,'Completed partial field changed');result=old['field']
        store.json(path,dict(task=task,field=result));fields.append(result)
        if hasattr(budget,'validated_field_keys'):budget.validated_field_keys.add((task['url'],field['short_name']))
    record=dict(task=task,index=plan,fields=fields);store.json(ctx.directory(task,True)/'parent_completion.json',record);return record


def new_origin(ctx,manifest,origin,records,store):
    root=ctx.runtime/('origin='+origin);root.mkdir(exist_ok=True);rows=future.daily_rows(origin,records)
    legacy.immutable_table(root/'daily_means.csv',rows,store)
    store.json(root/'native_provenance.json',dict(origin=origin,records=records,discrepancy_bounds='conditional_unobserved_decoded31_envelopes;not_forecast_uncertainty',**FLAGS))
    receipt=dict(kind='gefs_future_mean_origin_candidate',schema_version=2,status='complete',origin=origin,mean_control_parents=224,native_fields=448,daily_rows=28,
        manifest=identity(ctx.runtime/'manifest.json'),producer_source=identity(Path(__file__)),producer_qualification=manifest['producer_qualification'],
        root_manifest=manifest['root_manifest'],parent_receipt=manifest['parent_receipt'],
        daily_means=identity(root/'daily_means.csv'),native_provenance=identity(root/'native_provenance.json'),source_eligibility='UNRESOLVED',first_publication_proven=False,**FLAGS)
    store.json(root/'completion.json',receipt);return identity(root/'completion.json')


@contextmanager
def offline_network():
    def refused(*args,**kwargs):raise RuntimeError('Offline replay refuses network entry points')
    saved=[(socket,'create_connection',socket.create_connection),(socket,'getaddrinfo',socket.getaddrinfo),
        (socket.socket,'connect',socket.socket.connect),(socket.socket,'connect_ex',socket.socket.connect_ex)]
    try:
        for owner,name,_ in saved:setattr(owner,name,refused)
        yield
    finally:
        for owner,name,value in saved:setattr(owner,name,value)


def validate_origin(completion_ref,records,inv,*,decode=True):
    completion=read(checked(completion_ref));origin=completion['origin']
    checked(completion['manifest']);checked(completion['producer_source'])
    for record in records:legacy.verify_record(record['task'],record,inv,decode=decode)
    require(read(checked(completion['native_provenance']))['records']==records,'Origin provenance differs')
    rows=future.daily_rows(origin,records);buffer=__import__('io').StringIO(newline='');writer=__import__('csv').DictWriter(buffer,fieldnames=sorted(rows[0]));writer.writeheader();writer.writerows(rows)
    require(checked(completion['daily_means']).read_bytes()==buffer.getvalue().encode(),'Origin daily replay differs')
    return 448


def validate_single_fields(ctx,manifest,inv,*,include_inherited=True):
    tasks={task['url']:task for task in manifest['tasks']};results={}
    for path in field_paths(ctx,manifest,include_inherited=include_inherited):
        value=read(path);task=value['task'];field=value['field']
        require(task==tasks.get(task['url']),'Single field outside finite calendar')
        index=cache_find(ctx,manifest,task,inv[task['origin']]['objects'][task['key']+'.idx'])
        require(index is not None,'Single field index missing');plan=future.index_record(task,*index,inv[task['origin']])
        require(field['range'] in plan['ranges'] and field['variable']==field['range']['short_name'],'Single field range/variable changed')
        checked(field['evidence']['receipt']);checked(field['evidence']['payload'])
        if 'linked_receipt' in field['evidence']:checked(field['evidence']['linked_receipt'])
        cached=future.preflight.cached_payload(Path(field['evidence']['receipt']['path']).parent.parent,
            task['url'],inv[task['origin']]['objects'][task['key']],start=field['range']['start'],end=field['range']['end'])
        require(cached is not None and cached[0]==checked(field['evidence']['payload']).read_bytes(),'Single field payload differs')
        decoded=decode_field(task,field['range'],cached[0],field['evidence'])
        require(decoded['decoded']==field['decoded'],'Single field typed decoding differs')
        key=(task['url'],field['variable'])
        if key in results:
            prior=read(checked(results[key]))['field']
            require(prior['decoded']==field['decoded'] and prior['evidence']['payload']['sha256']==field['evidence']['payload']['sha256'],
                'Conflicting inherited single fields cannot be shadowed')
        results[key]=identity(path)
    return results


def window_replay_proof(ctx,manifest,known):
    before=identity(ctx.runtime/'requests.jsonl');counts=future.preflight.ledger_counts(Path(before['path']).read_bytes())
    require(counts['pending_requests']==0,'Replay boundary is unsettled')
    with offline_network():
        inv=future.inventories(read(checked(manifest['catalogue'])));fields=validate_single_fields(ctx,manifest,inv,include_inherited=False)
    require(identity(ctx.runtime/'requests.jsonl')==before,'Window replay changed ledger')
    baseline=read(ctx.runtime/'native_baseline.json');prefix_checked(baseline['ledger_prefix'])
    successful=native_success_keys(ctx.runtime/'requests.jsonl',baseline['ledger_prefix']['bytes'])
    replayed=set()
    for ref in fields.values():
        value=read(checked(ref));field=value['field']
        replayed.add(future.original.Budget.key(value['task']['url'],field['range']['start'],field['range']['end']))
    require(successful<=replayed,'New native responses lack replayed field records')
    return dict(status='passed',checked_new_native_fields=len(successful),checked_retained_native_fields=len(fields),field_records=list(fields.values()),
        successful_native_keys=sorted(successful),ledger_prefix=before,network_requests=0,pending_requests=0,active_reservations=0,**FLAGS)


def replay_origin(ctx,manifest,completion_ref,records,store):
    completion=read(checked(completion_ref));origin=completion['origin'];before=identity(ctx.runtime/'requests.jsonl')
    require(future.preflight.ledger_counts(Path(before['path']).read_bytes())['pending_requests']==0,'Origin replay boundary unsettled')
    with offline_network():
        inv=future.inventories(read(checked(manifest['catalogue'])));validate_origin(completion_ref,records,inv)
    require(identity(ctx.runtime/'requests.jsonl')==before,'Origin replay changed accounting')
    proof=dict(status='passed',origin=origin,checked_native_fields=448,network_requests=0,completion=completion_ref,
        manifest=completion['manifest'],producer_source=completion['producer_source'],ledger_prefix=before,pending_requests=0,active_reservations=0,**FLAGS)
    path=ctx.runtime/('origin='+origin)/'replay.json'
    if path.exists():
        prior=read(path);prefix_checked(prior['ledger_prefix']);require(prior['completion']==completion_ref and prior['status']=='passed','Retained replay differs');return identity(path)
    store.json(path,proof);return identity(path)


def origin_hook(ctx,auth,completion,proof):
    hook=auth.get('origin_hook');require(hook is not None,'Qualified offline origin hook required before new closure')
    for ref in hook['sources']:checked(ref)
    checked(hook['qualification'])
    command=[*hook['command'],'--completion',completion['path'],'--manifest',read(checked(completion))['manifest']['path'],'--replay-proof',proof['path']]
    child=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
    try:
        output_text,error_text=child.communicate(timeout=300)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid,signal.SIGTERM)
        try:child.communicate(timeout=35)
        except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.communicate(timeout=10)
        raise ValueError('Offline origin hook exceeded its bounded finalization time')
    require(len(output_text)<=65536 and len(error_text)<=65536,'Offline hook output exceeded bound')
    require(child.returncode==0,'Offline origin conversion hook failed: '+error_text[-1000:])
    output=Path(completion['path']).parent/'conversion.json';value=read(output)
    require(value['status']=='prepared_unqualified' and value['completion']==completion and value['replay']==proof
        and value['network_requests']==0 and value['model_fits_started']==0 and value['source_adopted'] is False,'Origin hook proof differs')
    checked(value['validation_receipt']);checked(value['weather_summary']);return identity(output)


def origin_refs(ctx,manifest):
    result=dict(manifest['origin_inheritance'])
    for path in ctx.runtime.glob('origin=*/completion.json'):result[read(path)['origin']]=identity(path)
    return result


def run(ctx,phase,window):
    manifest=verify(ctx,executed=True);auth=authorize(ctx,manifest,phase,window);window_root=ctx.runtime/'windows'/window
    with family_lock(ctx,manifest,acquisition=True):
        require(not (ctx.runtime/'GENERATION_CLOSED.json').exists(),'Generation already closed')
        with (window_root/'started.json').open('x') as stream:json.dump(dict(started_utc=now(),authorization=identity(window_root/'authorization.json')),stream);stream.flush();os.fsync(stream.fileno())
        store=Storage(ctx,manifest);store.reconcile();clock=execution_clock(ctx,store)
        initial=future.original.Budget(ctx.runtime,LIMITS,store,'native',settle_abandoned=False)
        baseline=phase_baseline(ctx,store,phase,initial);budget=Budget(ctx,manifest,store,phase,baseline)
        inv=future.inventories(read(checked(manifest['catalogue'])));known,refs=known_records(ctx,manifest,inv,decode=True)
        with offline_network():singles=validate_single_fields(ctx,manifest,inv)
        budget.validated_field_keys={(url,f['variable']) for url,row in known.items() for f in row['fields']}|set(singles)
        complete=origin_refs(ctx,manifest);state=read(ctx.runtime/'service_state.json');budget.on_wire_success=lambda request_class:service_success(state,request_class);status='phase_complete';error=None;conversions=[]
        try:
            while True:
                before_get(ctx,clock)
                if state['recovery_checks_failed']>=SERVICE['maximum_failed_recovery_checks']:raise ExecutionBoundary('Three consecutive unsuccessful service-recovery checks')
                not_before=state['family_not_before_utc']
                if not_before and utc()<utc(not_before):
                    publish_progress(ctx,store,budget,phase,window,known,complete,state,'waiting_service')
                    time.sleep(min(15,max(0,(utc(not_before)-utc()).total_seconds())));continue
                origins=[manifest['pilot_origin']] if phase!='collect' else sorted({t['origin'] for t in manifest['tasks']} - set(complete)-set(state['origin_holds']))
                if phase=='collect' and not origins:
                    status='complete' if len(complete)==51 else 'finished_with_holds';break
                origin=origins[0];selected=[t for t in manifest['tasks'] if t['origin']==origin]
                if origin in state['origin_holds']:status='finished_with_holds';break
                if phase in ('native_probe','pilot') and origin in complete:break
                plans=[];budget.phase='indices'
                with deferred_transport.transport(future.original,future.core,selected,inv,
                        cancel_before_get=lambda:before_get(ctx,clock),deadline_utc=clock['deadline_utc']) as payload:
                    try:
                        for task in selected:
                            plans.append(index_plan(ctx,manifest,task,inv,budget,payload))
                            publish_progress(ctx,store,budget,phase,window,known,complete,state)
                        plan_root=window_root/('origin='+origin);plan_root.mkdir(exist_ok=True)
                        if (plan_root/'index_plan.json').exists():
                            saved_plan=read(plan_root/'index_plan.json');prefix_checked(saved_plan['ledger_prefix'])
                            require(saved_plan['tasks']==plans,'Closed origin index plan changed')
                        else:store.json(plan_root/'index_plan.json',dict(tasks=plans,ledger_prefix=identity(ctx.runtime/'requests.jsonl'),network_requests=0))
                        if phase=='index_probe':break
                        cost=sum(p['selected_native_bytes'] for p in plans if p['task']['url'] not in known)
                        require(budget.bytes+2*cost<=LIMITS['source_body_bytes'],'Native origin exceeds cumulative body cap')
                        store.guard(cost+len(plans)*32768+1024**2)
                        gate_path=plan_root/'native_gate.json'
                        if not gate_path.exists():store.json(gate_path,dict(index_plan=identity(plan_root/'index_plan.json'),selected_uncached_native_bytes=cost,
                            two_attempt_body_bound=2*cost,counters_before=future.counters(budget),ledger_prefix=identity(ctx.runtime/'requests.jsonl')))
                        budget.phase='native'
                        for plan in plans:
                            if plan['task']['url'] in known:continue
                            record=process_parent(ctx,manifest,plan,inv,store,budget,payload)
                            known[plan['task']['url']]=record;refs[plan['task']['url']]=identity(ctx.directory(plan['task'])/'parent_completion.json')
                            publish_progress(ctx,store,budget,phase,window,known,complete,state)
                        subset=[known[t['url']] for t in selected];ref=new_origin(ctx,manifest,origin,subset,store)
                        proof=replay_origin(ctx,manifest,ref,subset,store);conversions.append(origin_hook(ctx,auth,ref,proof));complete[origin]=ref
                        if phase!='collect':break
                    except deferred_transport.Deferred503 as caught:
                        service_failure(state,caught)
                        if caught.exhausted:
                            state['origin_holds'][origin]='exhausted_typed503_request';state['request_holds'].append(dict(task=next(t for t in selected if t['url']==caught.url),
                                request_key=caught.key,start=caught.start,end=caught.end,reason='exhausted_typed503_request'))
                        store.json(ctx.runtime/'service_state.json',state,immutable=False)
                        publish_progress(ctx,store,budget,phase,window,known,complete,state,'waiting_service');continue
                store.reconcile()
        except WindowBoundary:status='checkpoint'
        except ExecutionBoundary as caught:status='deferred_service';error=None;state['execution_stop_reason']=str(caught)
        except BaseException as caught:status='fatal';error=dict(type=type(caught).__name__,message=str(caught))
        require(not budget.pending and not budget.reservations,'Window accounting unsettled')
        store.json(ctx.runtime/'service_state.json',state,immutable=False)
        store.json(window_root/'service_state.json',state)
        window_replay=None
        if phase in ('native_probe','pilot') and status!='fatal':
            proof=window_replay_proof(ctx,manifest,known)
            store.json(window_root/'replay.json',proof);window_replay=identity(window_root/'replay.json')
        phase_native_count=len(native_success_keys(ctx.runtime/'requests.jsonl',baseline['ledger_prefix']['bytes']))
        report=dict(kind='gefs_future_mean_execution_receipt',schema_version=2,status=status,phase=phase,window_id=window,error=error,finished_utc=now(),
            manifest=identity(ctx.runtime/'manifest.json'),authorization=identity(window_root/'authorization.json'),ledger_prefix=identity(ctx.runtime/'requests.jsonl'),
            pilot_origin=manifest['pilot_origin'],actual_native_successes=budget.actual_native_successes,phase_native_successes=phase_native_count,window_replay=window_replay,
            indexed_parents=len(plans) if phase=='index_probe' and status=='phase_complete' else 0,
            index_plan=identity(window_root/('origin='+manifest['pilot_origin'])/'index_plan.json') if phase=='index_probe' and status=='phase_complete' else None,
            counters=future.counters(budget),start_counters=budget.start_counters,phase_baseline=baseline,
            new_wire_attempts=budget.new_requests,additional_body_bytes=budget.bytes-budget.start_counters['bytes'],
            retained_parents=len(known),retained_native_fields=len(budget.validated_field_keys),completed_origins=complete,held_origins=state['origin_holds'],
            conversions=conversions,deadline=clock,service_state=identity(window_root/'service_state.json'),historical_requests=0,
            pending_requests=0,active_reservations=0,registered_scope_complete=len(complete)==51,**FLAGS)
        store.json(window_root/'receipt.json',report)
        publish_progress(ctx,store,budget,phase,window,known,complete,state,status,error);store.reconcile()
        if phase=='collect' and status!='checkpoint':
            terminal=dict(report,kind='gefs_future_mean_generation_receipt',closed=True,ledger=report['ledger_prefix'],
                completed_origins=list(complete.values()),parent_records=list(refs.values()))
            store.json(ctx.runtime/'campaign_receipt.json',terminal);store.json(ctx.runtime/'GENERATION_CLOSED.json',dict(receipt=identity(ctx.runtime/'campaign_receipt.json')))
        return report


def replay(ctx,origins=None):
    manifest=verify(ctx,executed=True);before=identity(ctx.runtime/'requests.jsonl')
    with offline_network(),family_lock(ctx,manifest):
        inv=future.inventories(read(checked(manifest['catalogue'])));known,refs=known_records(ctx,manifest,inv,decode=True)
        singles=validate_single_fields(ctx,manifest,inv)
        complete=origin_refs(ctx,manifest);selected=sorted(complete) if origins is None else origins
        require(set(selected)<=set(complete),'Partial origin cannot replay as complete')
        for origin in selected:
            records=[known[t['url']] for t in manifest['tasks'] if t['origin']==origin]
            validate_origin(complete[origin],records,inv,decode=False)
        require(identity(ctx.runtime/'requests.jsonl')==before,'Replay changed accounting')
        keys={(url,f['variable']) for url,record in known.items() for f in record['fields']}|set(singles)
        return dict(status='passed',checked_native_fields=len(keys),completed_origins=selected,ledger_prefix=before,
            network_requests=0,pending_requests=0,active_reservations=0,**FLAGS)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('phase',choices=('plan','prepare','verify','recover','index_probe','native_probe','pilot','collect','replay','status'),nargs='?',default='plan')
    parser.add_argument('--runtime',type=Path,default=RUNTIME);parser.add_argument('--parent-receipt',type=Path,default=DEFAULT_PARENT)
    parser.add_argument('--producer-qualification',type=Path);parser.add_argument('--window-id');parser.add_argument('--pilot-origin',default=PILOT);args=parser.parse_args();ctx=Context(args.runtime)
    if args.phase=='plan':result=dict(status='planned',schema_version=2,limits=LIMITS,windows=WINDOWS,network_requests=0,**FLAGS)
    elif args.phase=='prepare':require(args.producer_qualification is not None,'Producer qualification required');result=prepare(ctx,args.parent_receipt,args.producer_qualification,args.pilot_origin)
    elif args.phase=='verify':verify(ctx,executed=True);result=dict(status='verified',network_requests=0)
    elif args.phase=='recover':result=recover(ctx)
    elif args.phase=='replay':result=replay(ctx)
    elif args.phase=='status':result=read(ctx.runtime/'progress.json')
    else:result=run(ctx,args.phase,args.window_id or args.phase)
    # Immutable artifacts contain full evidence; stdout stays bounded.
    summary={k:v for k,v in result.items() if k not in ('parent_records','ancestry','tasks','completed_origins','inherited_origins','salvaged_parents')}
    if 'completed_origins' in result:summary['complete_origin_count']=len(result['completed_origins'])
    print(json.dumps(summary,indent=2,sort_keys=True));return 2 if result.get('status')=='fatal' else 0


if __name__=='__main__':raise SystemExit(main())
