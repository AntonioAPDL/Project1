#!/usr/bin/env python3
"""Explicit continuation of the closed, failed future mean/control campaign.

Offline preparation/recovery never obtains a fresh allowance. A single claimed
child inherits the exact closed ledger; probe and continuation share that ledger.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import csv
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import socket
import sys

import collect_gefs_mean_future as future
import gefs_mean_http503 as http503

BASE = future.preflight.BASE
PARENT = future.RUNTIME
RUNTIME = BASE/'weather_input_recovery_20261209_r01'/'future_mean'
FAMILY = future.STAGE/'future_accounting_family'
LIMITS = dict(future.LIMITS, retained_bytes=4*future.GIB)
PROBE = dict(maximum_new_requests=25, maximum_new_body_bytes=16*1024**2)
FLAGS = future.FLAGS
require, read, identity, checked, now = future.require, future.read, future.identity, future.checked, future.now


class ProbeBoundary(ValueError):
    """Clean window boundary, raised before reserving or opening a request."""


class Budget(future.original.Budget):
    def __init__(self, root, limits, storage, phase, *, probe=False, **kwargs):
        super().__init__(root, limits, storage, phase, **kwargs)
        self.window_start_bytes = self.bytes
        self.probe = probe

    def before_request(self, url, start=None, end=None):
        super().before_request(url, start, end)
        if self.probe:
            allowance = future.original.daily.INDEX_LIMIT if start is None else end-start+1
            if self.new_requests >= PROBE['maximum_new_requests']:
                raise ProbeBoundary('Bounded probe wire-attempt boundary reached')
            if self.bytes-self.window_start_bytes+allowance > PROBE['maximum_new_body_bytes']:
                raise ProbeBoundary('Bounded probe additional-body boundary reached')


def aggregate_usage():
    roots = [future.preflight.MEAN, future.STAGE, RUNTIME.parent]
    require(len({str(x.resolve()) for x in roots}) == len(roots), 'Candidate accounting roots overlap')
    rows = []
    for root in roots:
        files = [p for p in root.rglob('*') if p.is_file()] if root.exists() else []
        rows.append(dict(root=str(root), logical_bytes=sum(p.stat().st_size for p in files),
            allocated_bytes=sum(p.stat().st_blocks*512 for p in files)))
    return dict(roots=rows, logical_bytes=sum(x['logical_bytes'] for x in rows),
        allocated_bytes=sum(x['allocated_bytes'] for x in rows), limit_bytes=4*future.GIB)


def aggregate_guard(incoming=0):
    value = aggregate_usage()
    require(value['logical_bytes']+incoming+65536 <= value['limit_bytes'], 'Aggregate candidate4GiB retention exceeded')
    require(shutil.disk_usage(RUNTIME).free >= 74*future.GIB+320*1024**2+incoming,
        'Joint original40GiB, candidate/scratch/shared and30GiB reserve do not fit')
    return value


class Storage(future.original.Storage):
    def __init__(self, root, limits):
        super().__init__(root, limits)
        # External files consume the shared allowance, but are not rescanned on
        # every small JSON/ledger write. Reconcile at settled phase boundaries.
        self.external_bytes = aggregate_usage()['logical_bytes']-self.bytes+64*1024**2
        # Reserve bounded supervisor/log/compact-consumer growth outside this
        # Storage instance until the next aggregate reconciliation.

    def guard(self, incoming=0):
        require(self.external_bytes+self.bytes+incoming+65536 <= 4*future.GIB,
            'Aggregate candidate4GiB retention exceeded')
        require(shutil.disk_usage(self.root).free >= 74*future.GIB+320*1024**2+incoming,
            'Joint original40GiB, candidate/scratch/shared and30GiB reserve do not fit')
        super().guard(incoming)


@contextmanager
def bound_runtime():
    previous = future.RUNTIME
    future.RUNTIME = RUNTIME
    try:
        yield
    finally:
        future.RUNTIME = previous


def source_modules():
    return sorted(set(future.source_modules()+[Path(__file__).resolve(), Path(http503.__file__).resolve()]))


def failed_ancestor():
    receipt_ref = identity(PARENT/'receipt.json'); receipt = read(checked(receipt_ref))
    require(receipt['kind'] == 'gefs_future_mean_campaign_receipt' and receipt['status'] == 'failed',
        'Closed failed future ancestor required')
    with (PARENT/'.worker.lock').open('r') as old_lock:
        fcntl.flock(old_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    ledger = checked(receipt['ledger']); counts = future.preflight.ledger_counts(ledger.read_bytes())
    require(not counts['pending_requests'] and counts['charged_bytes'] == receipt['counters']['bytes']
        and counts['attempts'] == receipt['counters']['request_attempts'], 'Failed ancestor accounting differs')
    parent_budget=future.original.Budget(PARENT,LIMITS,future.original.Storage(PARENT,LIMITS),'native',settle_abandoned=False)
    require(future.counters(parent_budget)==receipt['counters'],'Closed ancestor counters differ from durable replay')
    require(not (PARENT/'service_stop.json').exists(), 'Ancestor service stop requires separate decision')
    manifest_ref = identity(PARENT/'manifest.json'); manifest = read(checked(manifest_ref))
    require(manifest['tasks'] == future.tasks() and manifest['waves'] == future.waves(), 'Ancestor finite targets changed')
    for binding in manifest['sources']:
        checked(binding['original']); checked(binding['frozen'])
    require(manifest['qualified_source_chain'] == future.qualified_source_chain(), 'Qualified ancestor helper chain changed')
    return dict(receipt=receipt_ref, ledger=receipt['ledger'], manifest=manifest_ref,
        counters=receipt['counters'], closed_ledger_counts=counts)


def claim_path(manifest):
    return FAMILY/'claims'/(manifest['ancestor']['ledger']['sha256']+'.json')


def claim_child(manifest):
    FAMILY.mkdir(exist_ok=True); (FAMILY/'claims').mkdir(exist_ok=True)
    path = claim_path(manifest)
    value = dict(kind='gefs_future_mean_unique_child', parent_ledger=manifest['ancestor']['ledger'],
        child_runtime=str(RUNTIME.resolve()), child_manifest=identity(RUNTIME/'manifest.json'))
    try:
        with path.open('x') as stream:
            stream.write(json.dumps(value, indent=2, sort_keys=True)+'\n'); stream.flush(); os.fsync(stream.fileno())
    except FileExistsError:
        require(read(path) == value, 'Another child already owns this closed parent allowance')
    return identity(path)


@contextmanager
def family_lock(manifest):
    require(read(manifest['family_claim']['path'])['child_manifest'] == identity(RUNTIME/'manifest.json'),
        'Continuation family owner differs')
    with (FAMILY/'.owner.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with (RUNTIME/'.worker.lock').open('a') as local:
            fcntl.flock(local, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield


def prepare():
    ancestor = failed_ancestor()
    require(not RUNTIME.exists(), 'Continuation runtime already exists; verify/recover, never reset')
    RUNTIME.mkdir(parents=True); (RUNTIME/'sources').mkdir()
    shutil.copyfile(checked(ancestor['ledger']), RUNTIME/'requests.jsonl')
    paths = source_modules()
    for path in paths: shutil.copyfile(path, RUNTIME/'sources'/path.name)
    manifest = dict(kind='gefs_future_mean_continuation_campaign', created_utc=now(),
        ancestor=ancestor, ancestor_manifest=ancestor['manifest'], ancestor_receipt=ancestor['receipt'],
        inherited_ledger=ancestor['ledger'], limits=LIMITS, probe_limits=PROBE, tasks=future.tasks(), waves=future.waves(),
        catalogue=read(checked(ancestor['manifest']))['catalogue'],
        sources=[dict(original=identity(p), frozen=identity(RUNTIME/'sources'/p.name)) for p in paths],
        executed_dependencies={name: identity(module.__file__) for name, module in future.execution_dependencies().items()},
        qualified_source_chain=future.qualified_source_chain(), decoder_environment=future.original.daily.environment_evidence(),
        cache_roots=[dict(name='failed_future', root=str(PARENT/'cache'), layout='url_sha256'),
            *read(checked(ancestor['manifest']))['cache_roots']],
        http503_policy=http503.POLICY, family_claim_pending=True, historical_requests=0, exact_future_origin_count=51,
        first_publication_proven=False, **FLAGS)
    # Claim must bind the final immutable manifest without a self-referential
    # hash: store claim pathname in manifest, and claim its finished identity.
    manifest.pop('family_claim_pending')
    manifest['family_claim'] = {'path': str(claim_path(manifest))}
    future.original.old.immutable_json(RUNTIME/'manifest.json', manifest)
    claim = claim_child(manifest)
    store = Storage(RUNTIME, LIMITS); store.guard(); aggregate_guard()
    restored=Budget(RUNTIME,LIMITS,store,'native',settle_abandoned=False)
    require(future.counters(restored)==ancestor['counters'],'Copied failed ancestor counters differ')
    return dict(status='prepared', network_requests=0, manifest=identity(RUNTIME/'manifest.json'), family_claim=claim)


def verify(*, executed=False):
    manifest = read(RUNTIME/'manifest.json')
    require(manifest['kind'] == 'gefs_future_mean_continuation_campaign' and manifest['limits'] == LIMITS
        and manifest['probe_limits'] == PROBE and manifest['tasks'] == future.tasks()
        and manifest['waves'] == future.waves() and all(manifest[k] == v for k, v in FLAGS.items()),
        'Finite continuation specification changed')
    require(failed_ancestor() == manifest['ancestor'], 'Closed failed ancestry changed')
    require(manifest['ancestor_manifest']==manifest['ancestor']['manifest']
        and manifest['ancestor_receipt']==manifest['ancestor']['receipt']
        and manifest['inherited_ledger']==manifest['ancestor']['ledger']
        and manifest['http503_policy']==http503.POLICY,'Continuation aliases or HTTP503 policy changed')
    inherited = manifest['ancestor']['ledger']
    prefix = identity(RUNTIME/'requests.jsonl', inherited['bytes'])
    require((prefix['bytes'], prefix['sha256']) == (inherited['bytes'], inherited['sha256']), 'Lifetime ledger prefix changed')
    for binding in manifest['sources']:
        checked(binding['original']); checked(binding['frozen'])
    require(future.qualified_source_chain() == manifest['qualified_source_chain'], 'Qualified source chain changed')
    bindings = {Path(x['frozen']['path']).name: x for x in manifest['sources']}
    for name, module in future.execution_dependencies().items():
        ref = identity(module.__file__); expected = manifest['executed_dependencies'][name]
        require((ref['bytes'], ref['sha256']) == (expected['bytes'], expected['sha256']), 'Actual helper changed: '+name)
        if executed: require(ref == bindings[Path(ref['path']).name]['frozen'], 'Helper outside frozen source closure: '+name)
    require(future.original.daily.environment_evidence() == manifest['decoder_environment'], 'Decoder environment changed')
    claim = read(manifest['family_claim']['path'])
    require(claim['child_runtime'] == str(RUNTIME.resolve())
        and claim['child_manifest'] == identity(RUNTIME/'manifest.json')
        and claim['parent_ledger'] == inherited, 'Unique child claim changed')
    if executed:
        require(Path(__file__).resolve() == RUNTIME/'sources'/Path(__file__).name, 'Execute frozen continuation source')
        allowed = {x['frozen']['path'] for x in manifest['sources']}
        require(all(str(p) in allowed for p in source_modules()), 'Executed source outside frozen closure')
    return manifest


def authorize(manifest, phase):
    path = RUNTIME/(phase+'_authorization.json'); auth = read(path)
    require(auth['root_review_approved'] is True and auth['phase'] == phase
        and auth['manifest'] == identity(RUNTIME/'manifest.json') and auth['source'] == identity(Path(__file__))
        and auth['limits'] == LIMITS and auth['ledger_before'] == identity(RUNTIME/'requests.jsonl'),
        'Exact continuation authorization required')
    recovery = read(checked(auth['offline_recovery']))
    require(recovery['status'] == 'passed' and recovery['ancestor'] == manifest['ancestor']
        and recovery['parents_redecoded'] >= 545, 'Complete retained-parent revalidation required')
    for ref in [*recovery['retained_parent_records'],*recovery['completed_origins']]:checked(ref)
    if phase == 'continue':
        probe = read(checked(auth['probe_receipt']))
        require(probe['status'] == 'checkpoint' and probe['error'] is None and probe['new_wire_attempts'] <= 25
            and probe['additional_body_bytes'] <= 16*1024**2
            and probe['ledger'] == identity(RUNTIME/'requests.jsonl'), 'Closed bounded recovery probe required')
        for ref in [*probe['parent_records'],*probe['completed_origins'],*probe['single_field_records']]:checked(ref)
    return auth


def cache_roots(manifest):
    return [dict(name='this_continuation', root=str(RUNTIME/'cache'), layout='url_sha256'), *manifest['cache_roots']]


def existing(task, manifest):
    for root in [RUNTIME, PARENT]:
        path = root/'cache'/hashlib.sha256(task['url'].encode()).hexdigest()/'parent_completion.json'
        if path.exists(): return path
    return None


def verify_record(task, record, inv, *, decode=True):
    require(record['task'] == task, 'Retained parent task changed')
    index = record['index']; evidence = index['evidence']
    checked(evidence['receipt'])
    if 'linked_receipt' in evidence: checked(evidence['linked_receipt'])
    cached_index = future.preflight.cached_payload(Path(evidence['receipt']['path']).parent.parent,
        task['url']+'.idx', inv[task['origin']]['objects'][task['key']+'.idx'])
    require(cached_index is not None, 'Retained index response missing')
    raw = checked(evidence['payload']).read_bytes()
    require(raw == cached_index[0], 'Retained index payload differs')
    require(future.index_record(task, raw, evidence, inv[task['origin']]) == index, 'Retained exact index changed')
    require([f['range'] for f in record['fields']] == index['ranges'], 'Retained field/range order changed')
    require(len(record['fields']) == 2, 'Parent requires exactly two fields')
    for field in record['fields']:
        refs = field['evidence']; checked(refs['receipt'])
        if 'linked_receipt' in refs: checked(refs['linked_receipt'])
        directory = Path(refs['receipt']['path']).parent.parent
        cached = future.preflight.cached_payload(directory, task['url'], inv[task['origin']]['objects'][task['key']],
            start=field['range']['start'], end=field['range']['end'])
        require(cached is not None and cached[0] == checked(refs['payload']).read_bytes(), 'Retained native response differs')
        if decode:
            decoded = future.arithmetic.decode_grib_field(cached[0],
                role='provider_perturbed_mean' if task['role'] == 'provider_mean' else 'control',
                variable=field['variable'], issue_date=task['issue'], lead_hours=task['lead'],
                surface_decoder=future.original.prior.decode_surface_evidence)
            require(decoded == field['decoded'], 'Retained native typed decoding differs')
    return record


def immutable_table(path, rows, store):
    buffer = io.StringIO(newline=''); writer = csv.DictWriter(buffer, fieldnames=sorted(rows[0]))
    writer.writeheader(); writer.writerows(rows); raw = buffer.getvalue().encode()
    if path.exists(): require(path.read_bytes() == raw, 'Immutable daily export changed')
    else:
        store.guard(len(raw))
        with path.open('xb') as stream: stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        store.added(len(raw))


def complete_origin(origin, records, store, manifest):
    rows = future.daily_rows(origin, records)
    root = RUNTIME/('origin='+origin); root.mkdir(exist_ok=True)
    immutable_table(root/'daily_means.csv', rows, store)
    store.json(root/'native_provenance.json', dict(origin=origin, records=records,
        discrepancy_bounds='conditional_unobserved_decoded31_envelopes;not_forecast_uncertainty', **FLAGS))
    receipt = dict(kind='gefs_future_mean_origin_candidate', status='complete', origin=origin,
        mean_control_parents=224, native_fields=448, daily_rows=28,
        manifest=identity(RUNTIME/'manifest.json'), producer_source=identity(Path(__file__)),
        recovery_ancestor=manifest['ancestor_receipt'],
        closed_ancestor=manifest['ancestor']['receipt'], inherited_ledger=manifest['ancestor']['ledger'],
        daily_means=identity(root/'daily_means.csv'), native_provenance=identity(root/'native_provenance.json'),
        source_eligibility='UNRESOLVED', first_publication_proven=False, **FLAGS)
    store.json(root/'completion.json', receipt)
    return identity(root/'completion.json')



def cached_evidence(task, expected, manifest, *, start=None, end=None):
    for root in cache_roots(manifest):
        location = future.preflight.cache_directory(root, dict(url=task['url'], weather_issue_date=task['issue']))
        cached = future.preflight.cached_payload(location, task['url']+('.idx' if start is None else ''),
            expected, start=start, end=end)
        if cached is not None: return cached
    return None


def inventory_cache(manifest, inv, parent_urls):
    rows=[]; index_count=0; fields=0; partial=[]
    for task in manifest['tasks']:
        index=cached_evidence(task, inv[task['origin']]['objects'][task['key']+'.idx'], manifest)
        if index is None:
            rows.append(dict(task=task, index_cached=False, native_fields_cached=0));continue
        index_count+=1; plan=future.index_record(task,index[0],index[1],inv[task['origin']]); present=[]
        for field in plan['ranges']:
            cached=cached_evidence(task,inv[task['origin']]['objects'][task['key']],manifest,
                start=field['start'],end=field['end'])
            if cached is None:continue
            if task['url'] not in parent_urls:
                future.arithmetic.decode_grib_field(cached[0],
                    role='provider_perturbed_mean' if task['role']=='provider_mean' else 'control',
                    variable=field['short_name'],issue_date=task['issue'],lead_hours=task['lead'],
                    surface_decoder=future.original.prior.decode_surface_evidence)
            present.append(dict(variable=field['short_name'],range=field,evidence=cached[1]));fields+=1
        if len(present)==1:partial.append(task)
        rows.append(dict(task=task,index_cached=True,index_evidence=index[1],native_fields_cached=len(present),fields=present))
    return dict(tasks=rows,verified_index_tasks=index_count,verified_native_fields=fields,
        partial_parent_tasks=partial,missing_index_requests=len(manifest['tasks'])-index_count,
        missing_native_fields=2*len(manifest['tasks'])-fields,
        missing_native_cost_known_only_for_cached_indexes=True,network_requests=0)


def recover():
    manifest = verify(executed=True)
    with family_lock(manifest), bound_runtime():
        store = Storage(RUNTIME, LIMITS); inv = future.inventories(read(checked(manifest['catalogue'])))
        records = []; refs = []; origin_records = {}
        before = identity(RUNTIME/'requests.jsonl')
        for task in manifest['tasks']:
            path = existing(task, manifest)
            if path is None: continue
            record = verify_record(task, read(path), inv); records.append(identity(path))
            origin_records.setdefault(task['origin'], []).append(record)
        cache_inventory=inventory_cache(manifest,inv,{read(ref['path'])['task']['url'] for ref in records})
        store.json(RUNTIME/'offline_cache_inventory.json',cache_inventory)
        for origin, subset in origin_records.items():
            if len(subset) == 224: refs.append(complete_origin(origin, subset, store, manifest))
        require(identity(RUNTIME/'requests.jsonl') == before, 'Offline recovery mutated acquisition ledger')
        report = dict(status='passed', finished_utc=now(), ancestor=manifest['ancestor'],
            parents_redecoded=len(records), native_fields_redecoded=2*len(records),
            retained_parent_records=records, completed_origins=refs, ledger=before, network_requests=0,
            cache_inventory=identity(RUNTIME/'offline_cache_inventory.json'),
            verified_cached_indexes=cache_inventory['verified_index_tasks'],
            verified_cached_native_fields=cache_inventory['verified_native_fields'],
            remaining_parents=len(manifest['tasks'])-len(records), **FLAGS)
        store.json(RUNTIME/'offline_recovery.json', report)
        aggregate_guard()
        return report


def process_parent(plan, inv, manifest, store, budget, payload):
    task = plan['task']; fields = []
    for field in plan['ranges']:
        if stop_requested(): raise ProbeBoundary('Requested settled-request checkpoint')
        raw, evidence = future.reuse_or_fetch(task, inv[task['origin']]['objects'][task['key']], budget,
            payload, manifest['cache_roots'], start=field['start'], end=field['end'])
        decoded = future.arithmetic.decode_grib_field(raw,
            role='provider_perturbed_mean' if task['role'] == 'provider_mean' else 'control',
            variable=field['short_name'], issue_date=task['issue'], lead_hours=task['lead'],
            surface_decoder=future.original.prior.decode_surface_evidence)
        result=dict(variable=field['short_name'], range=field, evidence=evidence, decoded=decoded)
        field_path=future.directory(task,create=True)/('field='+field['short_name']+'_completion.json')
        if field_path.exists():
            prior=read(field_path); saved=prior['field']
            require(prior['task']==task and saved['variable']==result['variable']
                and saved['range']==field and saved['decoded']==decoded
                and checked(saved['evidence']['payload']).read_bytes()==raw,
                'Previously completed single field changed')
            checked(saved['evidence']['receipt'])
            if 'linked_receipt' in saved['evidence']: checked(saved['evidence']['linked_receipt'])
            result=saved
        fields.append(result)
        store.json(field_path,dict(task=task,field=result))
    record = dict(task=task, index=plan, fields=fields)
    store.json(future.directory(task, create=True)/'parent_completion.json', record)
    return record


def stop_requested():
    return (RUNTIME/'STOP_AFTER_SETTLED_REQUEST').exists()


def retained_field_count(known):
    keys={(url,field['variable']) for url,record in known.items() for field in record['fields']}
    for path in (RUNTIME/'cache').glob('*/field=*_completion.json'):
        value=read(path);keys.add((value['task']['url'],value['field']['variable']))
    return len(keys)


def progress(store, budget, phase, origin, parents, complete, *, status='running', error=None, native_fields=None):
    value = dict(kind='gefs_future_mean_continuation_progress', status=status, phase=phase,
        current_origin=origin, retained_parents=parents, retained_native_fields=2*parents if native_fields is None else native_fields,
        completed_origins=len(complete), total_origins=51, total_parents=11424,
        counters=future.counters(budget), new_wire_attempts=budget.new_requests,
        additional_body_bytes=budget.bytes-budget.window_start_bytes, pending_requests=len(budget.pending),
        active_reservations=len(budget.reservations), free_bytes=shutil.disk_usage(RUNTIME).free,
        updated_utc=now(), error=error, **FLAGS)
    store.json(RUNTIME/'progress.json', value, immutable=False)


def run(phase):
    manifest = verify(executed=True); auth = authorize(manifest, phase)
    with family_lock(manifest), bound_runtime():
        marker = RUNTIME/(phase+'_started.json')
        with marker.open('x') as stream:
            stream.write(json.dumps(dict(started_utc=now(), authorization=identity(RUNTIME/(phase+'_authorization.json'))))+'\n')
            stream.flush(); os.fsync(stream.fileno())
        store = Storage(RUNTIME, LIMITS); store.guard(); aggregate_guard()
        budget = Budget(RUNTIME, LIMITS, store, 'native', probe=phase == 'probe', settle_abandoned=False)
        inv = future.inventories(read(checked(manifest['catalogue'])))
        known = {}; complete = []; status='complete'; error=None; deferred=None
        for task in manifest['tasks']:
            path = existing(task, manifest)
            if path is not None: known[task['url']] = verify_record(task,read(path),inv,decode=False)
        by_origin = {o: [t for t in manifest['tasks'] if t['origin']==o]
            for w in manifest['waves'] for o in w['origins']}
        closed = set()
        def close_ready(origins):
            for origin in origins:
                if origin in closed: continue
                subset = [known[t['url']] for t in by_origin[origin] if t['url'] in known]
                if len(subset) == 224:
                    complete.append(complete_origin(origin, subset, store, manifest)); closed.add(origin)
        close_ready(by_origin)
        try:
            # The precise failed range is the first eligible new wire request;
            # its parent index is retained, as is any earlier field.
            failed = next(t for t in manifest['tasks'] if t['origin']=='2022-12-25' and t['role']=='provider_mean' and t['lead']==636)
            ordered = [[failed]] + [[t for o in w['origins'] for t in manifest['tasks']
                if t['origin']==o and t['url'] != failed['url']] for w in manifest['waves']]
            for batch in ordered:
                selected = [t for t in batch if t['url'] not in known]
                if not selected: continue
                verify(executed=True); aggregate_guard(); budget.phase='indices'
                gate = future.index_gate(selected, inv, manifest['cache_roots'], budget)
                plans=[]
                with http503.transport(future.original, future.core, selected, inv) as payload:
                    for task in selected:
                        if stop_requested(): raise ProbeBoundary('Requested settled-request checkpoint')
                        raw, evidence = future.reuse_or_fetch(task, inv[task['origin']]['objects'][task['key']+'.idx'],
                            budget, payload, manifest['cache_roots'], required_cache=gate['cached_index_evidence'].get(task['url']))
                        plans.append(future.index_record(task, raw, evidence, inv[task['origin']]))
                        progress(store,budget,'indices',task['origin'],len(known),complete)
                    future.native_gate(plans, budget); budget.phase='native'
                    for plan in plans:
                        if stop_requested(): raise ProbeBoundary('Requested settled-request checkpoint')
                        record = process_parent(plan, inv, manifest, store, budget, payload)
                        known[plan['task']['url']] = record; close_ready([plan['task']['origin']])
                        progress(store,budget,'native',plan['task']['origin'],len(known),complete)
                aggregate_guard()
            require(len(complete)==51, 'Incomplete target origin set')
        except ProbeBoundary:
            status='checkpoint'
        except http503.Deferred503 as caught:
            status='deferred'; deferred=dict(retry_at_utc=caught.retry_at_utc, message=str(caught))
        except BaseException as caught:
            status='failed'; error=dict(type=type(caught).__name__, message=str(caught))
        require(not budget.pending and not budget.reservations, 'Continuation accounting not settled')
        report=dict(kind='gefs_future_mean_continuation_receipt_v1', phase=phase, status=status,
            finished_utc=now(), error=error, deferred=deferred, manifest=identity(RUNTIME/'manifest.json'),
            authorization=identity(RUNTIME/(phase+'_authorization.json')), ledger=identity(RUNTIME/'requests.jsonl'),
            counters=future.counters(budget), new_wire_attempts=budget.new_requests,
            additional_body_bytes=budget.bytes-budget.window_start_bytes,
            retained_parents=len(known), retained_native_fields=retained_field_count(known), completed_origins=complete,
            parent_records=[identity(existing(t,manifest)) for t in manifest['tasks'] if t['url'] in known],
            single_field_records=[identity(p) for p in sorted((RUNTIME/'cache').glob('*/field=*_completion.json'))],
            pending_requests=0, active_reservations=0, historical_requests=0, complete_source_release=False, **FLAGS)
        store.json(RUNTIME/(phase+'_receipt.json'),report)
        progress(store,budget,'finished',None,len(known),complete,status=status,error=error,
            native_fields=report['retained_native_fields'])
        aggregate_guard()
        return report


def replay():
    manifest=verify(executed=True)
    def refused(*args,**kwargs): raise RuntimeError('Continuation replay is offline')
    saved=[(socket,'create_connection',socket.create_connection),(socket,'getaddrinfo',socket.getaddrinfo),
        (socket.socket,'connect',socket.socket.connect),(socket.socket,'connect_ex',socket.socket.connect_ex)]
    before=identity(RUNTIME/'requests.jsonl'); count=0; origins=[]
    try:
        for owner,name,_ in saved: setattr(owner,name,refused)
        with family_lock(manifest),bound_runtime():
            inv=future.inventories(read(checked(manifest['catalogue']))); records={}
            for task in manifest['tasks']:
                path=existing(task,manifest)
                if path is None: continue
                records[task['url']]=verify_record(task,read(path),inv); count+=2
            for partial_path in (RUNTIME/'cache').glob('*/field=*_completion.json'):
                partial=read(partial_path);task=partial['task']
                if task['url'] in records: continue
                require(task in manifest['tasks'], 'Partial field outside finite tasks')
                index=cached_evidence(task,inv[task['origin']]['objects'][task['key']+'.idx'],manifest)
                require(index is not None, 'Partial field index missing')
                plan=future.index_record(task,index[0],index[1],inv[task['origin']]);field=partial['field']
                require(field['range'] in plan['ranges'] and field['variable']==field['range']['short_name'],
                    'Partial field outside exact selected range')
                evidence=field['evidence'];checked(evidence['receipt'])
                if 'linked_receipt' in evidence:checked(evidence['linked_receipt'])
                cached=future.preflight.cached_payload(Path(evidence['receipt']['path']).parent.parent,
                    task['url'],inv[task['origin']]['objects'][task['key']],
                    start=field['range']['start'],end=field['range']['end'])
                require(cached is not None and cached[0]==checked(evidence['payload']).read_bytes(),
                    'Partial native response differs')
                decoded=future.arithmetic.decode_grib_field(cached[0],
                    role='provider_perturbed_mean' if task['role']=='provider_mean' else 'control',
                    variable=field['variable'],issue_date=task['issue'],lead_hours=task['lead'],
                    surface_decoder=future.original.prior.decode_surface_evidence)
                require(decoded==field['decoded'],'Partial typed decoding differs');count+=1
            for path in sorted(RUNTIME.glob('origin=*/completion.json')):
                receipt=read(path); origin=receipt['origin']
                require(receipt['producer_source']==identity(Path(__file__)) and receipt['manifest']==identity(RUNTIME/'manifest.json')
                    and receipt['closed_ancestor']==manifest['ancestor']['receipt'], 'Origin continuation producer lineage differs')
                subset=[records[t['url']] for t in manifest['tasks'] if t['origin']==origin]
                require(read(checked(receipt['native_provenance']))['records']==subset,'Origin provenance differs')
                buffer=io.StringIO(newline=''); rows=future.daily_rows(origin,subset)
                writer=csv.DictWriter(buffer,fieldnames=sorted(rows[0]));writer.writeheader();writer.writerows(rows)
                require(checked(receipt['daily_means']).read_bytes()==buffer.getvalue().encode(),'Origin daily replay differs')
                origins.append(origin)
        require(identity(RUNTIME/'requests.jsonl')==before,'Replay mutated ledger')
        return dict(status='passed',checked_native_fields=count,completed_origins=origins,network_requests=0,ledger=before,**FLAGS)
    finally:
        for owner,name,value in saved:setattr(owner,name,value)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('plan','prepare','verify','recover','probe','continue','replay','status'),nargs='?',default='plan')
    phase=parser.parse_args().phase
    if phase=='plan': result=dict(status='planned',limits=LIMITS,probe=PROBE,network_requests=0,**FLAGS)
    elif phase=='prepare':result=prepare()
    elif phase=='verify':verify(executed=True);result=dict(status='verified',network_requests=0)
    elif phase=='recover':result=recover()
    elif phase in ('probe','continue'):result=run(phase)
    elif phase=='replay':result=replay()
    else:result=read(RUNTIME/'progress.json')
    print(json.dumps(result,sort_keys=True,indent=2))
    return 2 if result.get('status') in ('failed','deferred') else 0


if __name__=='__main__':raise SystemExit(main())
