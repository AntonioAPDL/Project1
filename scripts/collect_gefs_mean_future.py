#!/usr/bin/env python3
"""Finite, future-only mean/control numerical preparation; offline by default.

The closed January ledger is inherited once. Index-first waves, exact typed
decoding and conditional envelopes do not adopt a source or authorize fitting.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

import prepare_weather_mean_campaign as preflight
import prepare_gefs_remaining_origins as original
import gefs_transport_recovery as core
import gefs_mean_control_transport as candidate_transport
import gefs_mean_control_math as arithmetic

STAGE = preflight.BASE/'weather_inputs_completion_20261209_r01'
RUNTIME = STAGE/'future_mean'
JAN = STAGE/'jan28'
CATALOGUE = preflight.MEAN/'storage/reference_and_storage.r01.json'
GIB = 1024**3
LIMITS = dict(source_body_bytes=8*GIB, index_body_bytes=2*GIB,
    retained_bytes=4*GIB-192*1024**2, workers=1, maximum_attempts_per_request=2,
    maximum_total_attempts=90+6*11424, minimum_free_bytes=30*GIB)
FLAGS = dict(source_adopted=False, fitting_authorized=False, model_fits_started=0,
    original_contract_changed=False, actual_historical_algorithm_proven=False,
    actual_all30_participation_proven=False, member_level_paths_reconstructed=False)


def require(ok, reason):
    if not ok: raise ValueError(reason)


def now(): return datetime.now(timezone.utc).isoformat()


def read(path): return json.loads(Path(path).read_bytes())


identity, checked = preflight.identity, preflight.checked


def tasks():
    result = []
    for origin in preflight.storage.handoff.gate.ORIGINS:
        issue = date.fromisoformat(origin)-timedelta(days=1)
        for role in ('provider_mean', 'control'):
            for lead in range(54, 721, 6):
                source = preflight.source_task(issue.isoformat(), role, lead)
                result.append(dict(origin=origin, issue=source['weather_issue_date'], role=role,
                    lead=lead, key=source['source_key'], url=source['url'],
                    target_day=(issue+timedelta(days=(lead-1)//24)).isoformat()))
    require(len(result) == len({x['url'] for x in result}) == 11424, 'Exact51-future calendar required')
    return result


def waves():
    values = preflight.tasks_and_waves()['waves']
    return [x for x in values if x['consumer'] == 'future']


def relative_bytes(root):
    return sum(p.stat().st_size for p in root.rglob('*') if p.is_file()) if root.exists() else 0


def aggregate_guard():
    """Boundary scan only; the request path uses incremental Storage."""
    require(relative_bytes(preflight.MEAN)+relative_bytes(JAN) <= 128*1024**2,
            'Closed parent/January128MiB reservation exceeded')
    extras = sum(relative_bytes(p) if p.is_dir() else p.stat().st_size
        for p in STAGE.iterdir() if p not in (RUNTIME, JAN))
    require(extras <= 64*1024**2, 'Stage ancillary64MiB reservation exceeded')
    require(relative_bytes(preflight.MEAN)+relative_bytes(STAGE) <= 4*GIB,
            'Aggregate candidate4GiB retention exceeded')


class Storage(original.Storage):
    def guard(self, incoming=0):
        require(shutil.disk_usage(self.root).free >= 40*GIB+30*GIB+4*GIB+320*1024**2+incoming,
                'Joint original40GiB, candidate/scratch/shared and30GiB reserve do not fit')
        super().guard(incoming)


def directory(task, *, create=False):
    root = RUNTIME/'cache'/hashlib.sha256(task['url'].encode()).hexdigest()
    if create:
        for name in ('indexes', 'native_messages', 'responses'): (root/name).mkdir(parents=True, exist_ok=True)
    return root


def inventories(catalogue):
    require(catalogue['kind'] == 'gefs_mean_control_offline_reference_and_storage', 'Wrong retained catalogue')
    result = {}
    for row in catalogue['catalogue']:
        checked(row['inventory'])
        for ref in row['raw_xml_pages']: checked(ref)
        require(not row['missing_keys'] and not row['after_cutoff_keys'], 'Candidate source metadata incomplete/late')
        result[row['origin']] = {'objects': row['objects']}
    require(sorted(result) == list(preflight.storage.handoff.gate.ORIGINS), 'Exact51 metadata origins required')
    for task in tasks():
        for suffix in ('', '.idx'):
            record = result[task['origin']]['objects'][task['key']+suffix]
            require(type(record['size']) is int and record['size'] > 0, 'Source metadata size missing')
    return result


def source_modules():
    local = Path(__file__).resolve().parent
    return sorted({Path(__file__).resolve(), *(Path(x.__file__).resolve() for x in sys.modules.values()
        if getattr(x, '__file__', None) and Path(x.__file__).suffix == '.py'
        and Path(x.__file__).resolve().parent == local)})


def execution_dependencies():
    return dict(collector=original, prior_release=original.old, prior_cycle=original.prior,
        legacy=original.legacy, daily=original.daily, metadata=original.metadata,
        pooled=original.pooled, recovery=core, transport=candidate_transport, arithmetic=arithmetic,
        preflight=preflight, storage_auditor=preflight.storage, handoff=preflight.storage.handoff,
        calendar=preflight.storage.handoff.gate)


def qualified_source_chain():
    """Check the earlier qualified transport chain and actual imported helpers."""
    jan = read(JAN/'manifest.json'); mean_ref = jan['parent_manifest']
    mean = read(checked(mean_ref)); recovery_ref = mean['original_transport_binding']
    recovery = read(checked(recovery_ref)); freeze_ref = recovery['original_collector']['freeze']
    freeze = read(checked(freeze_ref)); expected = {}
    for item in [*freeze['sources'], *mean['sources'], *recovery['wrapper_sources']]:
        for key in ('original', 'frozen'): checked(item[key])
        ref = item['frozen']; name = Path(ref['path']).name
        require(name not in expected or expected[name] == (ref['bytes'], ref['sha256']),
                'Qualified source chain contains conflicting helper versions')
        expected[name] = (ref['bytes'], ref['sha256'])
    for name in ('collector', 'prior_release', 'prior_cycle', 'legacy', 'daily', 'metadata',
            'pooled', 'recovery', 'transport', 'arithmetic'):
        ref = identity(execution_dependencies()[name].__file__)
        require(expected[Path(ref['path']).name] == (ref['bytes'], ref['sha256']),
                'Actual imported helper differs from qualified transport chain: '+name)
    return dict(january_manifest=identity(JAN/'manifest.json'), mean_manifest=mean_ref,
        recovery_binding=recovery_ref, original_source_freeze=freeze_ref)


def prepare():
    require(read(JAN/'analysis.json')['status'] == 'strict_conditional_pass', 'Complete January analysis required')
    ancestor = read(JAN/'native_receipt.json')
    require(ancestor['status'] == 'complete' and ancestor['phase'] == 'native'
        and ancestor['ledger'] == identity(JAN/'requests.jsonl'), 'Closed January ledger required')
    require(ancestor['counters']['request_attempts'] <= 618, 'Unexpected January ancestry')
    catalogue = read(CATALOGUE); inventories(catalogue); qualified_chain = qualified_source_chain()
    RUNTIME.mkdir(exist_ok=False); (RUNTIME/'sources').mkdir()
    shutil.copyfile(JAN/'requests.jsonl', RUNTIME/'requests.jsonl')
    for source in source_modules(): shutil.copyfile(source, RUNTIME/'sources'/source.name)
    bindings = [dict(original=identity(source), frozen=identity(RUNTIME/'sources'/source.name))
        for source in source_modules()]
    store = Storage(RUNTIME, LIMITS); store.guard(); aggregate_guard()
    manifest = dict(kind='gefs_future_mean_candidate_campaign', created_utc=now(),
        limits=LIMITS, tasks=tasks(), waves=waves(), catalogue=identity(CATALOGUE),
        inherited_ledger=identity(JAN/'requests.jsonl'), ancestor_receipt=identity(JAN/'native_receipt.json'),
        ancestor_analysis=identity(JAN/'analysis.json'), sources=bindings,
        qualified_source_chain=qualified_chain,
        executed_dependencies={name: identity(module.__file__) for name, module in execution_dependencies().items()},
        decoder_environment=original.daily.environment_evidence(), cache_roots=preflight.defaults(),
        historical_requests=0, exact_future_origin_count=51,
        first_publication_proven=False, **FLAGS)
    store.json(RUNTIME/'manifest.json', manifest)
    return dict(status='prepared', network_requests=0, manifest=identity(RUNTIME/'manifest.json'))


def verify(*, executed=False):
    value = read(RUNTIME/'manifest.json')
    require(value['kind'] == 'gefs_future_mean_candidate_campaign' and value['limits'] == LIMITS
        and value['tasks'] == tasks() and value['waves'] == waves()
        and value['historical_requests'] == 0 and value['exact_future_origin_count'] == 51
        and all(value[k] == v for k, v in FLAGS.items()), 'Finite future-only campaign changed')
    for key in ('catalogue', 'inherited_ledger', 'ancestor_receipt', 'ancestor_analysis'): checked(value[key])
    require(RUNTIME.joinpath('requests.jsonl').is_file(), 'Lifetime ledger missing; no fresh allowance')
    prefix = identity(RUNTIME/'requests.jsonl', value['inherited_ledger']['bytes'])
    require(all(prefix[k] == value['inherited_ledger'][k] for k in ('bytes', 'sha256')), 'Closed ancestry prefix changed')
    for binding in value['sources']: checked(binding['original']); checked(binding['frozen'])
    require(qualified_source_chain() == value['qualified_source_chain'], 'Qualified source chain changed')
    bindings = {Path(x['frozen']['path']).name: x for x in value['sources']}
    for name, module in execution_dependencies().items():
        actual = identity(module.__file__); saved = value['executed_dependencies'][name]
        require((actual['bytes'], actual['sha256']) == (saved['bytes'], saved['sha256']),
                'Executed helper source changed: '+name)
        if executed:
            require(actual == bindings[Path(actual['path']).name]['frozen'],
                    'Executed helper is outside the frozen source closure: '+name)
    require(original.daily.environment_evidence() == value['decoder_environment'], 'Decoder environment changed')
    if executed:
        require(Path(__file__).resolve() == RUNTIME/'sources'/Path(__file__).name, 'Execute frozen future collector')
        names = {x['frozen']['path'] for x in value['sources']}
        for source in source_modules(): require(str(source) in names, 'Executed local dependency outside frozen closure')
    return value


def authorize(manifest):
    auth = read(RUNTIME/'execution_authorization.json')
    require(auth['root_review_approved'] is True and auth['phase'] == 'future_candidates'
        and auth['manifest'] == identity(RUNTIME/'manifest.json')
        and auth['source'] == identity(Path(__file__)) and auth['limits'] == LIMITS
        and auth['ledger_before'] == identity(RUNTIME/'requests.jsonl'), 'Exact finite execution authorization required')
    decision = read(checked(auth['representation_decision'])); proof = read(checked(decision['feature_proof']))
    require(decision['status'] == 'accepted_for_bounded_preparation'
        and decision['permitted_representation'] == 'mean_plus_control'
        and decision['scope'] == 'future_candidate_only'
        and decision['source_adopted'] is False and decision['fitting_authorized'] is False,
        'Future-only representation decision required')
    require(proof['status'] == 'passed' and proof['scope'] == 'complete_jan28_diagnostic_only'
        and proof['practical_equivalence'] == 'UNDECIDED' and proof['source_qualified'] is False
        and proof['upstream_analysis'] == manifest['ancestor_analysis'], 'Complete conditional feature proof required')
    feature = read(checked(proof['report']))
    require(feature['status'] == 'assessed_predictors_conditionally_compatible'
        and feature['complete_candidate_calendar'] is True
        and feature['real_complete_production_design_assessed'] is True
        and feature['model_fits_started'] == 0, 'Actual complete feature result required')
    return auth


def reuse_or_fetch(task, expected, budget, payload, roots, *, start=None, end=None, replay=False, required_cache=None):
    """Validate every reused receipt; a damaged cache never triggers HTTP fallback."""
    url = task['url']+('.idx' if start is None else '')
    if required_cache is not None:
        checked(required_cache['receipt']); checked(required_cache['payload'])
    own = directory(task, create=not replay)
    locations = [dict(name='this_campaign', root=str(own), layout='flat'), *roots]
    for source in locations:
        location = preflight.cache_directory(source, dict(url=task['url'], weather_issue_date=task['issue']))
        hit = preflight.cached_payload(location, url, expected, start=start, end=end)
        if hit is None: continue
        raw, evidence = hit
        if required_cache is not None:
            require(evidence == required_cache, 'Pre-wave cached index evidence changed; no HTTP fallback')
        if source['name'] != 'this_campaign' and not replay:
            # Copy only the small, already validated receipt. Its bound payload
            # remains in the preserved external cache; no body is duplicated.
            target = core.response_receipt(own, url, start, end)
            budget.storage.json(target, read(evidence['receipt']['path']))
            evidence = dict(evidence, linked_receipt=identity(target))
        return raw, evidence
    require(required_cache is None, 'Pre-wave cached index missing; HTTP fallback forbidden')
    require(not replay, 'Replay requires every retained response; HTTP forbidden')
    raw, _ = payload(url, budget, own, expected, start=start, end=end)
    verified = preflight.cached_payload(own, url, expected, start=start, end=end)
    require(verified is not None and verified[0] == raw, 'Acquired response was not retained exactly')
    return verified


def index_record(task, raw, evidence, inv):
    source = dict(weather_issue_date=task['issue'], lead_hours=task['lead'])
    ranges = preflight.selected_ranges(source, raw, inv['objects'][task['key']])
    return dict(task=task, index_sha256=hashlib.sha256(raw).hexdigest(), ranges=ranges,
        selected_native_bytes=sum(x['end']-x['start']+1 for x in ranges), evidence=evidence)


def index_gate(selected_tasks, inv, roots, budget):
    """Verify only small index caches, reserving two attempts per actual miss."""
    cached = {}; missing = []; retained_index_bytes = 0
    for task in selected_tasks:
        expected = inv[task['origin']]['objects'][task['key']+'.idx']
        locations = [dict(name='this_campaign', root=str(directory(task)), layout='flat'), *roots]
        found = None
        for source in locations:
            location = preflight.cache_directory(source, dict(url=task['url'], weather_issue_date=task['issue']))
            found = preflight.cached_payload(location, task['url']+'.idx', expected)
            if found is not None:
                index_record(task, found[0], found[1], inv[task['origin']])
                cached[task['url']] = found[1]; break
        if found is None:
            missing.append(task['url']); retained_index_bytes += expected['size']
    bound = 2*len(missing)*original.daily.INDEX_LIMIT
    require(budget.bytes+bound <= LIMITS['source_body_bytes'], 'Index wave exceeds remaining cumulative body cap')
    require(budget.index_bytes+bound <= LIMITS['index_body_bytes'], 'Index wave exceeds remaining cumulative index cap')
    budget.storage.guard(retained_index_bytes+len(selected_tasks)*8192+65536)
    return dict(missing_index_requests=len(missing), verified_cached_index_tasks=len(cached),
        two_attempt_index_body_bound=bound, bytes_before=budget.bytes, index_bytes_before=budget.index_bytes,
        cached_index_evidence=cached, missing_index_urls=missing,
        native_bodies_inspected=False, actual_cache_reverified_before_reuse=True)


def conditional_envelope(mean):
    """Conditional discrepancy from unobserved decoded-member mean, not parity."""
    alpha = arithmetic.float32_alpha(); value = arithmetic.rational(mean['value'])
    encoding = Fraction(mean['encoding_bound']['absolute_bound_exact'])
    require(0 <= alpha < 1 and value >= 0 and encoding >= 0, 'Conditional bound assumptions failed')
    bound = Fraction(30, 31)*(encoding+alpha*value)/(1-alpha)
    return dict(absolute_bound=arithmetic.upper_float(bound), absolute_bound_exact=str(bound),
        kind='conditional_unobserved_decoded31_discrepancy_envelope',
        observed_member_comparison=False, historical_producer_algorithm_proven=False,
        assumptions='provider_averages_same30_decoded_nonnegative_members;normal_range_float32_scenario;one_bin_mean_quantization',
        forecast_uncertainty=False)


def counters(budget):
    return {k: getattr(budget, k) for k in ('bytes', 'observed_bytes', 'uncertain_bytes',
        'request_attempts', 'index_bytes')}


def progress(store, budget, phase, wave, completed, status='running', error=None):
    value = dict(kind='gefs_future_mean_progress', status=status, phase=phase, wave=wave,
        completed_parents=completed, counters=counters(budget), retained_conservative_bytes=store.bytes,
        updated_utc=now(), historical_requests=0, error=error, **FLAGS)
    store.json(RUNTIME/'progress.json', value, immutable=False)


def native_gate(plans, budget):
    selected = sum(x['selected_native_bytes'] for x in plans)
    require(budget.bytes+2*selected <= LIMITS['source_body_bytes'], 'Exact native wave exceeds remaining cumulative body cap')
    # Includes all selected bodies even if some will be external cache hits;
    # checkpoint/receipt/decoded metadata headroom remains separately bounded.
    budget.storage.guard(selected+len(plans)*32768+1024**2)
    return selected


def daily_rows(origin, records):
    expected = [x for x in tasks() if x['origin'] == origin]
    require([x['task'] for x in records] == expected and len(records) == 224, 'Complete origin224 parents required')
    lookup = {(x['task']['lead'], x['task']['role'], field['variable']): field
        for x in records for field in x['fields']}
    require(len(lookup) == 448, 'Complete448 typed native fields required')
    daily = []
    for day in range(28):
        start = 48+24*day; row = {'date': (date.fromisoformat(origin)+timedelta(days=day+1)).isoformat()}
        for variable, column, bound_column in (('APCP', 'ppt_mm', 'ppt_conditional_bound_mm'),
                ('SOILW', 'soil_m3_m3', 'soil_conditional_bound_m3_m3')):
            endpoints = []; bounds = []
            for lead in range(start+6, start+25, 6):
                mean = lookup[(lead, 'provider_mean', variable)]['decoded']
                control = lookup[(lead, 'control', variable)]['decoded']
                endpoints.append(arithmetic.combine_mean_control(mean, control))
                bounds.append(Fraction(conditional_envelope(mean)['absolute_bound_exact']))
            aggregate = arithmetic.aggregate_daily(endpoints, variable=variable, start_lead=start)
            bound = sum(bounds, Fraction())/(4 if variable == 'SOILW' else 1)
            row[column] = aggregate['value']; row[bound_column] = arithmetic.upper_float(bound)
        row.update(nominal_ensemble_count=31, actual_all30_participation_proven=False,
            observed_member_comparison=False, source_adopted=False)
        daily.append(row)
    return daily


def complete_origin(origin, records, store):
    daily = daily_rows(origin, records)
    root = RUNTIME/('origin='+origin); root.mkdir(exist_ok=True)
    original.write_table(root/'daily_means.csv', daily, store)
    store.json(root/'native_provenance.json', dict(origin=origin, records=records,
        discrepancy_bounds='conditional_unobserved_decoded31_envelopes;not_forecast_uncertainty', **FLAGS))
    receipt = dict(kind='gefs_future_mean_origin_candidate', status='complete', origin=origin,
        mean_control_parents=224, native_fields=448, daily_rows=28,
        manifest=identity(RUNTIME/'manifest.json'), producer_source=identity(Path(__file__)),
        daily_means=identity(root/'daily_means.csv'), native_provenance=identity(root/'native_provenance.json'),
        source_eligibility='UNRESOLVED', first_publication_proven=False, **FLAGS)
    store.json(root/'completion.json', receipt)
    return identity(root/'completion.json')


def run():
    manifest = verify(executed=True); auth = authorize(manifest)
    with (RUNTIME/'worker_started.json').open('xb') as stream:
        stream.write((json.dumps(dict(started_utc=now(), authorization=identity(RUNTIME/'execution_authorization.json')))+'\n').encode())
        stream.flush(); os.fsync(stream.fileno())
    with (RUNTIME/'.worker.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        store = Storage(RUNTIME, LIMITS); store.guard(); aggregate_guard()
        budget = original.Budget(RUNTIME, LIMITS, store, 'indices')
        require(counters(budget) == {k: read(checked(manifest['ancestor_receipt']))['counters'][k]
            for k in counters(budget)}, 'Copied closed ancestor counters differ')
        inv = inventories(read(checked(manifest['catalogue']))); completed = []; error = None
        try:
            for wave in manifest['waves']:
                verify(executed=True); aggregate_guard()
                selected_tasks = [x for origin in wave['origins'] for x in manifest['tasks'] if x['origin'] == origin]
                wave_root = RUNTIME/wave['name']; wave_root.mkdir(); plans = []; budget.phase = 'indices'
                index_preflight = index_gate(selected_tasks, inv, manifest['cache_roots'], budget)
                store.json(wave_root/'index_gate.json', index_preflight)
                with candidate_transport.transport(original, core, selected_tasks, inv) as payload:
                    for task in selected_tasks:
                        raw, evidence = reuse_or_fetch(task, inv[task['origin']]['objects'][task['key']+'.idx'],
                            budget, payload, manifest['cache_roots'],
                            required_cache=index_preflight['cached_index_evidence'].get(task['url']))
                        plans.append(index_record(task, raw, evidence, inv[task['origin']]))
                        progress(store, budget, 'indices', wave['name'], len(plans))
                    store.json(wave_root/'index_plan.json', dict(kind='gefs_future_mean_wave_indices', tasks=plans,
                        selected_native_bytes=sum(x['selected_native_bytes'] for x in plans), counters=counters(budget),
                        ledger=identity(RUNTIME/'requests.jsonl'), **FLAGS))
                    # Re-hash and recompute every retained index after the phase
                    # closes. No edited numeric plan can expand a native range.
                    for plan in plans:
                        task = plan['task']; raw = checked(plan['evidence']['payload']).read_bytes()
                        require(index_record(task, raw, plan['evidence'], inv[task['origin']]) == plan, 'Closed index plan changed')
                    cost = native_gate(plans, budget)
                    store.json(wave_root/'native_gate.json', dict(index_plan=identity(wave_root/'index_plan.json'),
                        selected_native_bytes=cost, two_attempt_native_body_bound=2*cost,
                        cumulative_source_body_before=budget.bytes, limits=LIMITS, **FLAGS))
                    budget.phase = 'native'; records = []
                    for plan in plans:
                        task = plan['task']; fields = []
                        for field in plan['ranges']:
                            raw, evidence = reuse_or_fetch(task, inv[task['origin']]['objects'][task['key']],
                                budget, payload, manifest['cache_roots'], start=field['start'], end=field['end'])
                            decoded = arithmetic.decode_grib_field(raw, role='provider_perturbed_mean' if task['role'] == 'provider_mean' else 'control',
                                variable=field['short_name'], issue_date=task['issue'], lead_hours=task['lead'],
                                surface_decoder=original.prior.decode_surface_evidence)
                            fields.append(dict(variable=field['short_name'], range=field, evidence=evidence, decoded=decoded))
                        record = dict(task=task, index=plan, fields=fields); records.append(record)
                        store.json(directory(task)/'parent_completion.json', record)
                        progress(store, budget, 'native', wave['name'], len(records))
                    for origin in wave['origins']:
                        completed.append(complete_origin(origin, [x for x in records if x['task']['origin'] == origin], store))
                        aggregate_guard()
                store.json(wave_root/'completion.json', dict(status='complete', origins=wave['origins'],
                    index_plan=identity(wave_root/'index_plan.json'), native_gate=identity(wave_root/'native_gate.json'),
                    ledger=identity(RUNTIME/'requests.jsonl'), counters=counters(budget), **FLAGS))
            require(len(completed) == 51, 'All51 origin candidates required')
        except BaseException as caught:
            error = dict(type=type(caught).__name__, message=str(caught))
        require(not budget.pending and not budget.reservations, 'Unsettled future accounting')
        result = dict(kind='gefs_future_mean_campaign_receipt', status='failed' if error else 'complete',
            error=error, finished_utc=now(), manifest=identity(RUNTIME/'manifest.json'), authorization=identity(RUNTIME/'execution_authorization.json'),
            ledger=identity(RUNTIME/'requests.jsonl'), counters=counters(budget), completed_origins=completed,
            historical_requests=0, complete_source_release=False, **FLAGS)
        store.json(RUNTIME/'receipt.json', result)
        progress(store, budget, 'finished', None, len(completed)*224, result['status'], error)
        return result


def controller():
    manifest = verify(executed=True); authorize(manifest)
    status_root = STAGE/'future_controller'; status_root.mkdir(exist_ok=True)
    with (status_root/'started.json').open('xb') as stream:
        stream.write((json.dumps(dict(started_utc=now()))+'\n').encode()); stream.flush(); os.fsync(stream.fileno())
    with (status_root/'.controller.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        store = original.Storage(status_root, {**LIMITS, 'retained_bytes': 64*1024**2})
        log = status_root/'worker.log'
        with log.open('xb') as output:
            child = subprocess.Popen([sys.executable, '-B', str(Path(__file__).resolve()), 'worker'], stdout=output, stderr=subprocess.STDOUT)
            try:
                while True:
                    code = child.poll()
                    current = read(RUNTIME/'progress.json') if (RUNTIME/'progress.json').exists() else None
                    store.json(status_root/'status.json', dict(kind='gefs_future_mean_controller',
                        status='running' if code is None else ('complete' if code == 0 else 'failed'),
                        heartbeat_utc=now(), controller_pid=os.getpid(), child_pid=child.pid,
                        child_exit_code=code, automatic_restarts=0, progress=current, **FLAGS), immutable=False)
                    if code is not None: return dict(status='complete' if code == 0 else 'failed', child_exit_code=code)
                    time.sleep(15)
            finally:
                if child.poll() is None:
                    child.terminate()
                    try: child.wait(timeout=35)
                    except subprocess.TimeoutExpired: child.kill(); child.wait(timeout=10)


def replay():
    def refused(*args, **kwargs): raise RuntimeError('Replay is offline')
    saved = [(socket, 'create_connection', socket.create_connection), (socket, 'getaddrinfo', socket.getaddrinfo),
        (socket.socket, 'connect', socket.socket.connect), (socket.socket, 'connect_ex', socket.socket.connect_ex)]
    try:
        for owner, name, _ in saved: setattr(owner, name, refused)
        manifest = verify(executed=True); receipt = read(RUNTIME/'receipt.json')
        require(receipt['status'] == 'complete' and receipt['ledger'] == identity(RUNTIME/'requests.jsonl'), 'Closed complete campaign required')
        inv = inventories(read(checked(manifest['catalogue']))); checked_fields = 0; records = []
        require([read(checked(x))['origin'] for x in receipt['completed_origins']] ==
            [origin for wave in manifest['waves'] for origin in wave['origins']], 'Replay origin receipts differ')
        for task in manifest['tasks']:
            record = read(directory(task)/'parent_completion.json')
            require(record['task'] == task, 'Replay task changed')
            index_evidence = record['index']['evidence']
            checked(index_evidence['receipt'])
            if 'linked_receipt' in index_evidence: checked(index_evidence['linked_receipt'])
            cached_index = preflight.cached_payload(directory(task), task['url']+'.idx', inv[task['origin']]['objects'][task['key']+'.idx'])
            require(cached_index is not None and index_record(task, cached_index[0], index_evidence,
                inv[task['origin']]) == record['index'], 'Replay exact index/receipt changed')
            require([x['range'] for x in record['fields']] == record['index']['ranges'], 'Replay field ranges changed')
            for field in record['fields']:
                checked(field['evidence']['receipt'])
                if 'linked_receipt' in field['evidence']: checked(field['evidence']['linked_receipt'])
                cached = preflight.cached_payload(directory(task), task['url'], inv[task['origin']]['objects'][task['key']],
                    start=field['range']['start'], end=field['range']['end'])
                require(cached is not None, 'Replay exact native response missing'); raw = cached[0]
                require(raw == checked(field['evidence']['payload']).read_bytes(), 'Replay native evidence differs')
                decoded = arithmetic.decode_grib_field(raw, role='provider_perturbed_mean' if task['role'] == 'provider_mean' else 'control',
                    variable=field['variable'], issue_date=task['issue'], lead_hours=task['lead'],
                    surface_decoder=original.prior.decode_surface_evidence)
                require(decoded == field['decoded'], 'Replay native decoding differs'); checked_fields += 1
            records.append(record)
        # Reconstruct completed daily exports and full provenance without writes.
        import csv
        import io
        for ref in receipt['completed_origins']:
            completion = read(checked(ref)); origin = completion['origin']
            require(completion['manifest'] == identity(RUNTIME/'manifest.json')
                and completion['producer_source'] == identity(Path(__file__)), 'Replay origin producer chain differs')
            subset = [x for x in records if x['task']['origin'] == origin]
            provenance = read(checked(completion['native_provenance']))
            require(provenance['records'] == subset and all(provenance[k] == v for k, v in FLAGS.items()),
                'Replay origin provenance changed')
            rows = daily_rows(origin, subset); buffer = io.StringIO(newline='')
            writer = csv.DictWriter(buffer, fieldnames=sorted(rows[0])); writer.writeheader(); writer.writerows(rows)
            require(checked(completion['daily_means']).read_bytes() == buffer.getvalue().encode(), 'Replay daily export differs')
        return dict(status='passed', checked_native_fields=checked_fields, network_requests=0, **FLAGS)
    finally:
        for owner, name, value in saved: setattr(owner, name, value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('plan', 'prepare', 'verify', 'worker', 'controller', 'replay', 'status'), nargs='?', default='plan')
    phase = parser.parse_args().phase
    if phase == 'plan': result = dict(origins=51, parents=11424, fields=22848, historical_requests=0,
        limits=LIMITS, native_costs_known=False, ready_to_launch=False, network_requests=0, **FLAGS)
    elif phase == 'prepare': result = prepare()
    elif phase == 'verify': verify(executed=True); result = dict(status='verified', network_requests=0)
    elif phase == 'worker': result = run()
    elif phase == 'controller': result = controller()
    elif phase == 'replay': result = replay()
    else: result = read(STAGE/'future_controller/status.json')
    print(json.dumps(result, indent=2, sort_keys=True))
    return 2 if result.get('status') == 'failed' else 0


if __name__ == '__main__': raise SystemExit(main())
