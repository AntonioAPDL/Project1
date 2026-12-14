#!/usr/bin/env python3
"""One finite, source-gated historical batch; never adopt inputs or fit models.

The provider factory has no URL/CA override. The distinct loopback TLS mode is
only for explicitly fictional qualification. Neither mode supplies historical
publication evidence. Old producers remain unchanged at their pinned paths.
"""
from __future__ import annotations

import ast
import hashlib
import http.client
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import ssl
import subprocess
import sys
import threading
import time

import nldas_owned_worker as owned
import prepared_history_batches as batches

MIB, GIB = 1024**2, 1024**3
FLAGS = dict(source_adopted=False, training_use_permitted=False,
             fitting_authorized=False, model_fits_started=0, article_changed=False)
PROFILES = dict(nldas=('nldas_fora_rainf_prefix', 'nldas_noah_soil0_10_prefix'),
                gauge=('gauge_utc_history',))
PROFILE_FACTS = {
    'nldas_fora_rainf_prefix': dict(provider_dataset_id='NLDAS_FORA0125_H.2.0',
        native_field_id='Rainf', physical_units='mm', role='historical_weather_prefix',
        fixed_native_point=dict(latitude=37.0625, longitude=-122.0625)),
    'nldas_noah_soil0_10_prefix': dict(provider_dataset_id='NLDAS_NOAH0125_H.2.0',
        native_field_id='SoilM_0_10cm', physical_units='m3 m-3', role='historical_weather_prefix',
        fixed_native_point=dict(latitude=37.0625, longitude=-122.0625)),
    'gauge_utc_history': dict(provider_dataset_id='USGS:11160500', native_field_id='00060',
        physical_units='m3 s-1', role='historical_gauge'),
}
HOSTS = frozenset(('urs.earthdata.nasa.gov', 'api.giovanni.earthdata.nasa.gov',
                   'api.waterdata.usgs.gov'))
canonical, need = owned.canonical, batches.need


def document(ref, maximum=4*MIB):
    need(owned.identity(ref['path'], maximum=maximum) == ref, 'Changed public input')
    raw = Path(ref['path']).read_bytes()
    need(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'],
         'Changed public input snapshot')
    return json.loads(raw)


def sources():
    """Pin the local Python import closure, including function-local imports."""
    directory = Path(__file__).resolve().parent
    pending, found = [Path(__file__).resolve()], set()
    while pending:
        p = pending.pop()
        if p in found:
            continue
        found.add(p)
        for node in ast.walk(ast.parse(p.read_bytes())):
            names = ([a.name.split('.')[0] for a in node.names] if isinstance(node, ast.Import)
                     else [node.module.split('.')[0]] if isinstance(node, ast.ImportFrom)
                     and node.module else [])
            for name in names:
                candidate = directory / (name + '.py')
                if candidate.is_file() and candidate not in found:
                    pending.append(candidate)
    return [owned.identity(p) for p in sorted(found)]


def source_review(view, component, *, fixture=False):
    need(component in PROFILES and view['kind'] == 'scoped_source_evidence_view_v1',
         'Unknown source scope')
    # A test view is never a provider release, even with four positive statuses.
    need(type(view.get('fixture_only', False)) is bool and
         view.get('fixture_only', False) == fixture, 'Fixture/provider scope differs')
    held = []
    for name in PROFILES[component]:
        p = view['profiles'][name]
        need(all(p.get(k)==v for k,v in PROFILE_FACTS[name].items()),
             'Scientific profile does not cover the fixed query')
        missing = [k for k in ('physical_status', 'attribution_status',
                   'numerical_edition_status', 'publication_status') if p.get(k) != 'QUALIFIED']
        refs = p.get('evidence', [])
        need(type(refs) is list and refs, 'Nonempty reviewed source evidence required')
        if missing:
            held.append(dict(profile=name, unresolved=missing))
        else:
            for ref in refs:
                need(owned.identity(ref['path']) == ref, 'Changed scientific evidence')
    return held


def validate(spec):
    required = {'kind', 'component', 'selection', 'preparation', 'source_view',
                'analysis_context', 'credential_path', 'artifact_root', 'mode',
                'tls_fixture', 'review_deadline', 'closeout_deadline', 'limits'}
    need(type(spec) is dict and set(spec) in (required, required|{'collection_policy'}) and
         spec['kind'] == 'finite_history_batch_runtime_v1', 'Exact runtime contract required')
    c = json.loads(canonical(spec))
    need(c['mode'] in ('provider', 'loopback_tls'), 'Explicit connection mode required')
    root = Path(c['artifact_root'])
    need(root.is_absolute() and '..' not in root.parts and root.parent.resolve() == root.parent,
         'Canonical explicit output required')
    p = document(c['preparation'])
    plan = batches.batch_plan(p, c['component'], c['selection'])
    need(c['credential_path'] is None if c['component'] == 'gauge' else
         type(c['credential_path']) is str and Path(c['credential_path']).is_absolute(),
         'Explicit component-specific credential path required')
    need(c['analysis_context'] is None if c['component'] == 'nldas' else
         type(c['analysis_context']) is dict, 'Explicit gauge analysis context required')
    limits = c['limits']
    need(set(limits) == {'retained_bytes', 'free_floor_bytes', 'address_space_bytes',
          'cpu_seconds', 'file_size_bytes', 'wall_seconds', 'term_seconds', 'kill_seconds'},
         'Exact resource limits required')
    for k, lo, hi in [('retained_bytes', MIB, 16*MIB), ('free_floor_bytes', 30*GIB, 100*GIB),
         ('address_space_bytes', 128*MIB, 512*MIB), ('cpu_seconds', 1, 120),
         ('file_size_bytes', 4*MIB+65536, 5*MIB), ('wall_seconds', 1, 900)]:
        need(type(limits[k]) is int and lo <= limits[k] <= hi, 'Invalid typed resource limit')
    for k in ('term_seconds', 'kill_seconds'):
        need(type(limits[k]) in (int, float) and 0 < limits[k] <= 2, 'Invalid cleanup bound')
    need(all(type(c[k]) in (int, float) and time.monotonic() < c[k] < float('inf')
         for k in ('review_deadline', 'closeout_deadline')) and
         c['review_deadline'] < c['closeout_deadline'], 'Finite distinct current deadlines required')
    if c['mode'] == 'provider':
        need(c['tls_fixture'] is None, 'Provider transport cannot override TLS or routing')
    else:
        f = c['tls_fixture']
        need(type(f) is dict and set(f) == {'port', 'ca'} and type(f['port']) is int
             and 1024 <= f['port'] <= 65535, 'Exact loopback fixture required')
        need(owned.identity(f['ca']['path']) == f['ca'], 'Changed explicit fixture CA')
    return c, p, plan


def collection_review(spec, preparation):
    held=source_review(document(spec['source_view']),spec['component'],
                       fixture=spec['mode']=='loopback_tls')
    if 'collection_policy' in spec:
        import provisional_history_policy as policy
        policy.permit(spec,preparation)
        return held,True
    return held,not held


def usage(root):
    root = Path(root)
    if not root.exists():
        return 0
    total = count = 0
    for p in root.rglob('*'):
        need(not p.is_symlink(), 'Output alias refused')
        if p.is_file():
            count += 1
            need(count <= 2048, 'File count exceeded')
            total += p.stat().st_size
    return total


def resource_guard(spec, phase, context):
    root = Path(spec['artifact_root'])
    incoming = sum(context.get(k, 0) for k in ('maximum_native_bytes', 'maximum_header_bytes',
                   'maximum_metadata_bytes', 'maximum_derived_bytes', 'incoming_bytes',
                   'maximum_request_bytes', 'maximum_supervisor_receipt_bytes'))
    # Preserve 128 KiB for the outer result/ownership closeout, independent of
    # nested Session closeout. The future whole-history obligations remain
    # unspent; the 30 GiB floor alone is not sufficient physical admission.
    need(usage(root) + incoming + 128*1024 <= spec['limits']['retained_bytes'],
         'Retained allocation exhausted')
    future = 2*GIB + 320*MIB + 128*MIB
    need(shutil.disk_usage(root.parent).free >= spec['limits']['free_floor_bytes'] + future,
         'Fresh filesystem capacity refused')
    return True


def factory(spec, host, **kwargs):
    need(host in HOSTS and set(kwargs) == {'timeout', 'context'}, 'Unexpected provider transport')
    if spec['mode'] == 'provider':
        # Ignore the caller context and construct ordinary verified TLS here.
        # No redirects, proxies, custom CA, retries or host overrides.
        return http.client.HTTPSConnection(host, timeout=kwargs['timeout'],
                                            context=ssl.create_default_context())
    return http.client.HTTPSConnection('127.0.0.1', spec['tls_fixture']['port'],
        timeout=kwargs['timeout'], context=ssl.create_default_context(cafile=spec['tls_fixture']['ca']['path']))


def execute(spec):
    """Child only: use existing residual adapters, with lazy private loading."""
    c, prep, plan = validate(spec)
    deadline, closeout = c['review_deadline'], c['closeout_deadline']
    def qualified(*args):
        return collection_review(c,prep)[1]
    def guard(phase, context):
        return resource_guard(c, phase, context)
    def owner(*args):
        return os.getpgrp() == os.getpid() and os.getsid(0) == os.getpid()
    def network_gate(phase, context):
        need(time.monotonic() < deadline and qualified(), 'Source/deadline refused before network')
        guard(phase, context)
        need(time.monotonic() < deadline and qualified(), 'Source/deadline changed during admission')
    def connection(host, **kwargs):
        network_gate('BEFORE_FACTORY', {})
        inner = factory(c, host, **kwargs)
        try:
            network_gate('AFTER_FACTORY', {})
            # Reuse the Session's connect/request proxy for the gauge path too.
            # Construction has no network side effect; actual connect/send are
            # gated again, including lazy HTTPConnection.send reconnections.
            from types import SimpleNamespace
            return batches.session._Connection(inner, SimpleNamespace(_admit=network_gate), {})
        except BaseException:
            inner.close()
            raise
    if c['component'] == 'nldas':
        def publish(event, category):
            if category == 'metadata':
                index = event['index']
                path = Path(c['artifact_root'])/'batch'/'session'/('month=' +
                    batches.campaign.calendar()[index//3][0])/event['expected']['task_id']/'intent.json'
                cap = 1024
            elif category == 'derived':
                path = Path(c['artifact_root'])/'batch'/'session'/('month=' + event['calendar'][0])/'manifest.json'
                cap = 65536
            else:
                path, cap = Path(c['artifact_root'])/'batch'/'session'/'session.receipt.json', 32768
            raw = canonical(event)
            guard('BEFORE_DURABLE_PUBLICATION', dict(incoming_bytes=len(raw)))
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            return dict(identity=batches.session.native.save_new(path, raw, cap), durable=True)
        options = dict(publisher=publish, credential_loader=lambda: owned.load_credentials(
            c['credential_path'], environ=os.environ), connection_factory=connection,
            fixed_control_bytes=0, review_deadline=deadline, closeout_deadline=closeout)
        result = batches.run_nldas(prep, plan, Path(c['artifact_root'])/'batch',
            qualification_gate=qualified, resource_guard=guard, owned_gate=owner, session_options=options)
    else:
        import prepare_verification_gauge as gauge
        result = batches.run_gauge(prep, plan, Path(c['artifact_root'])/'batch',
            qualification_gate=qualified, resource_guard=guard, owned_gate=owner,
            analysis_context=document(c['analysis_context']), deadline=deadline,
            closeout_deadline=closeout, transport=lambda task, b:
                gauge.request_once(task, b, connection_factory=connection))
    guard('BEFORE_CHILD_CLOSEOUT', dict(incoming_bytes=65536))
    raw = canonical(dict(kind='finite_history_batch_child_result_v1', result=result,
        connection_mode=c['mode'], provider_service_qualified=False,
        provisional_collection='collection_policy' in c,
        historical_availability_established=False, **FLAGS))
    need(len(raw) <= 65536, 'Child summary exceeded bound')
    owned._new(Path(c['artifact_root'])/'child.result.json', raw)
    return result


# No provider data or credentials pass through the supervisor. Verify the source
# closure before importing the child entry, then set kernel limits in the child.
BOOTSTRAP = r'''
import hashlib,json,os,resource,runpy,sys,time
p,wanted=sys.argv[1:]
with open(p,'rb') as f: raw=f.read(65537)
assert len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==wanted
r=json.loads(raw)
assert time.monotonic()<r['spec']['review_deadline']
for ref in [r['interpreter']]+r['sources']:
 assert os.path.realpath(ref['path'])==ref['path']
 with open(ref['path'],'rb') as f: b=f.read(ref['bytes']+1)
 assert len(b)==ref['bytes'] and hashlib.sha256(b).hexdigest()==ref['sha256']
limits=r['spec']['limits']
for k,n in [('address_space_bytes',resource.RLIMIT_AS),('cpu_seconds',resource.RLIMIT_CPU),('file_size_bytes',resource.RLIMIT_FSIZE)]:
 resource.setrlimit(n,(limits[k],)*2)
assert os.path.realpath(sys.executable)==r['interpreter']['path']
sys.path.insert(0,os.path.dirname(r['entry']))
sys.argv=[r['entry'],'--child',p,wanted]
runpy.run_path(r['entry'],run_name='__main__')
'''


def supervise(spec):
    """No launch until scoped science, exact plan, source hashes and space pass.

    At most one owned process group. TERM/KILL use the existing identity-aware
    cleanup; an unreaped leader prevents PID reuse before group signalling.
    """
    c, prep, plan = validate(spec)
    held,collection_allowed = collection_review(c,prep)
    result = dict(kind='finite_history_batch_supervisor_v1', status='HOLD',
        component=c['component'], selection=c['selection'], spawned=False, cleanup_proven=False,
        held_profiles=held, request_slots=plan['request_count'], child=None,
        provisional_collection='collection_policy' in c,historical_availability_established=False,
        child_scientific_output_qualified=False, provider_requests_observed=None,
        preserved_prior_spending=plan['preserved_prior_spending'], **FLAGS)
    if not collection_allowed:
        result['failure_category'] = 'HOLD_SOURCE_QUALIFICATION'
        return result
    need(threading.current_thread() is threading.main_thread(), 'Main-thread ownership required')
    root = Path(c['artifact_root'])
    resource_guard(c, 'BEFORE_ROOT', dict(maximum_request_bytes=65536,
                                        maximum_supervisor_receipt_bytes=16384))
    need(not root.exists(), 'Fresh exclusive output required')
    request = dict(spec=c, plan_sha256=hashlib.sha256(canonical(plan)).hexdigest(),
        interpreter=owned.identity(Path(sys.executable).resolve(), maximum=32*MIB),
        entry=str(Path(__file__).resolve()), sources=sources())
    raw = canonical(request)
    need(len(raw) <= 65536, 'Request exceeded bound')
    proc = witness = None
    created_root = False
    state = dict(seen=False, spawning=False, cleanup=False)
    previous = signal.getsignal(signal.SIGTERM)
    def terminate(signum, frame):
        first = not state['seen']; state['seen'] = True
        if first and not state['spawning'] and not state['cleanup']:
            raise owned._ParentTerminated()
    signal.signal(signal.SIGTERM, terminate)
    try:
        root.mkdir(mode=0o700)
        created_root = True
        owned._new(root/'worker.request.json', raw)
        (root/'batch').mkdir(mode=0o700)
        need(collection_review(c,prep)[1], 'Collection permission changed before spawn')
        resource_guard(c, 'BEFORE_SPAWN', {})
        need(time.monotonic() < c['review_deadline'], 'Review deadline reached')
        state['spawning'] = True
        try:
            proc = subprocess.Popen([request['interpreter']['path'], '-I', '-B', '-c', BOOTSTRAP,
                str(root/'worker.request.json'), hashlib.sha256(raw).hexdigest()],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True, env={'PATH':'/usr/bin:/bin', 'LANG':'C.UTF-8',
                                           'PYTHONDONTWRITEBYTECODE':'1'})
            result['spawned'] = True
            witness = owned._proc(proc.pid)
            need(witness and witness['ppid']==os.getpid() and witness['pgid']==proc.pid,
                 'Missing process ownership witness')
            result['child'] = {k:witness[k] for k in ('pid','start_ticks','pgid')}
        finally:
            state['spawning'] = False
        if state['seen']:
            raise owned._ParentTerminated()
        end = min(c['review_deadline'], time.monotonic()+c['limits']['wall_seconds'])
        while owned._same(proc.pid, witness)['state'] not in ('Z','X'):
            if time.monotonic() >= end:
                result['failure_category'] = 'CHILD_WALL_DEADLINE_REACHED'
                break
            time.sleep(min(.02, max(0, end-time.monotonic())))
    except owned._ParentTerminated:
        result['failure_category'] = 'SUPERVISOR_TERMINATED'
    except BaseException:
        result['failure_category'] = 'ADMISSION_OR_EXECUTION_REFUSED'
    finally:
        state['cleanup'] = True
        if proc is not None:
            try:
                end = min(c['closeout_deadline'], time.monotonic()+c['limits']['term_seconds']+
                          c['limits']['kill_seconds'])
                if witness is None:
                    method, code = owned._unverified_cleanup(proc, c['limits'], end)
                    clean = False
                else:
                    clean, method, code = owned._cleanup(proc, witness, c['limits'], end)
                result['cleanup_proven'] = clean
                if result['child'] is not None:
                    result['child'].update(exit_code=code, termination=method)
                if not clean:
                    result['failure_category'] = 'OWNED_CLEANUP_UNPROVEN'
                elif code != 0 and 'failure_category' not in result:
                    result['failure_category'] = 'CHILD_EXIT_REFUSED'
                elif 'failure_category' not in result:
                    result['status'] = 'CHILD_COMPLETED_REQUIRES_INDEPENDENT_REPLAY'
            except BaseException:
                result['failure_category'] = 'OWNED_CLEANUP_UNPROVEN'
        result['termination_signal_observed'] = state['seen']
        try:
            if created_root:
                need(time.monotonic() < c['closeout_deadline'], 'Closeout expired')
                raw = canonical(result)
                need(len(raw) <= 16384, 'Supervisor receipt exceeded bound')
                owned._new(root/'supervisor.result.json', raw)
        except BaseException:
            result['status'] = 'HOLD'
            result['failure_category'] = 'SUPERVISOR_CLOSEOUT_REFUSED'
        finally:
            signal.signal(signal.SIGTERM, previous)
    return result


def main():
    try:
        if len(sys.argv)==4 and sys.argv[1]=='--child':
            raw = Path(sys.argv[2]).read_bytes()
            need(len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==sys.argv[3], 'Changed worker request')
            request = json.loads(raw)
            execute(request['spec'])
        elif len(sys.argv)==3 and sys.argv[1]=='run':
            raw = Path(sys.argv[2]).read_bytes()
            need(len(raw)<=65536, 'Oversized public configuration')
            print(canonical(supervise(json.loads(raw))).decode(), end='')
        else:
            raise ValueError('Use run PUBLIC_CONFIG; no implicit acquisition scope')
    except BaseException:
        # Never print an arbitrary transport, parsing or private exception.
        print('HISTORY_BATCH_RUNTIME_REFUSED', file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
