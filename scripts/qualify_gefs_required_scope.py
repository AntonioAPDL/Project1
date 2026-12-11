#!/usr/bin/env python3
"""Read-only certificate separating required mean/control inputs from unused members.

The legacy inventory remains failed and incomplete. Its immutable ledger supplies
closed accounting and lifetime request ancestry, never a successful inventory.
No file-writing, locks, network requests, source adoption or fits are available.
"""
from __future__ import annotations
from collections import Counter
from datetime import date, timedelta
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
LEGACY = BASE/'gefs_service_retry_20261211_r01'
ANCESTOR = BASE/'gefs_partial_index_inventory_20261209_r01'
OLD = BASE/'gefs_503_index_recovery_20261210_r01'
META = BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
VERIFICATION51 = BASE/'physical_input_readiness_20261210_r01/control/gefs_forecast51.verification.json'
EXPECTED_LEDGER = dict(path=str(BASE/'gefs_remaining_origins_20261208_r01/requests.jsonl'),
    bytes=182632534, sha256='eef87c187279dfb6883c3b63d64d45ba154f659e0e7d3cb9ef820bf85dbf283c')
EXPECTED_UNRESOLVED = ('https://noaa-gefs-pds.s3.amazonaws.com/gefs.20221213/00/atmos/pgrb2ap5/'
                       'gep30.t00z.pgrb2a.0p50.f246.idx')
STATUS = 'PARTIAL_ACCOUNTING_CLOSED_RELEVANT_TASKS_UNAFFECTED'
FLAGS = dict(network_requests=0, native_GRIB_GETs=0, model_fits_started=0,
    source_adopted=False, fitting_authorized=False, input_release_promoted=False,
    global_legacy_inventory_complete=False, complete_index_release_authorized=False,
    old_failure_reclassified_as_success=False, legacy_retry_authorized=False,
    article_changed=False, reference_fits_modified=False)
_CACHE = {}
_READBACK_PATHS = set()


def need(ok, message):
    if not ok: raise ValueError(message)


def identity(path, length=None):
    p=Path(path)
    need(p.is_absolute() and p==p.resolve() and p.is_file() and not p.is_symlink(), 'Canonical evidence required')
    a=p.stat();n=a.st_size if length is None else length
    need(type(n) is int and 0<=n<=a.st_size,'Invalid evidence prefix')
    h=hashlib.sha256();remaining=n
    with p.open('rb') as f:
        while remaining:
            raw=f.read(min(1024**2,remaining));need(raw,'Truncated evidence');h.update(raw);remaining-=len(raw)
    z=p.stat()
    need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns),
        'Evidence changed during read')
    return dict(path=str(p),bytes=n,sha256=h.hexdigest())


def checked(ref, prefix=False):
    need(isinstance(ref,dict) and set(ref)=={'path','bytes','sha256'} and
        identity(ref['path'],ref['bytes'] if prefix else None)==ref,'Bound evidence changed')
    return Path(ref['path'])


def read(path):
    p=Path(path);need(p.is_file() and not p.is_symlink() and p.stat().st_size<=8*1024**2,'Bounded regular JSON required')
    def pairs(rows):
        out={}
        for key,value in rows:
            need(key not in out,'Duplicate JSON key');out[key]=value
        return out
    return json.loads(p.read_bytes(),object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def load(ref,name):
    p=checked(ref);sys.path.insert(0,str(p.parent))
    try:
        spec=importlib.util.spec_from_file_location(name,p);mod=importlib.util.module_from_spec(spec)
        sys.modules[name]=mod;spec.loader.exec_module(mod);return mod
    finally:sys.path.pop(0)


def stopped(pid,ticks,proc_root=Path('/proc')):
    need(type(pid) is int and pid>0 and type(ticks) is int and ticks>0,'Exact process identity required')
    p=Path(proc_root)/str(pid)/'stat'
    try:fields=p.read_text().rsplit(')',1)[1].split()
    except FileNotFoundError:return dict(pid=pid,start_ticks=ticks,stopped=True)
    need(len(fields)>19,'Malformed process identity')
    need(int(fields[19])!=ticks or fields[0] in ('Z','X'),'Original acquisition process still alive')
    return dict(pid=pid,start_ticks=ticks,stopped=True)


def replay_ledger(ref):
    """Hash and replay one exactly closed ledger; preserve every failed attempt."""
    checked(ref);pending={};attempts=Counter();last={};totals=Counter()
    informational={'response_headers','transport_recovery_decision','http503_response_evidence','http503_retry_decision'}
    with Path(ref['path']).open('rb') as f:
        for raw in f:
            need(raw.endswith(b'\n') and len(raw)<=256*1024,'Incomplete/oversized ledger line')
            e=json.loads(raw);kind=e['event'];rid=e.get('request_id')
            if kind=='request':
                url=e['url'];need(rid not in pending and type(e['reserved_bytes']) is int and e['reserved_bytes']>0,
                    'Invalid durable request')
                need(url.startswith('https://noaa-gefs-pds.s3.amazonaws.com/gefs.') and url.endswith('.idx')
                    and e.get('byte_start') is None and e.get('byte_end') is None,'Legacy inventory must remain index-only')
                pending[rid]=dict(url=url,reserved=e['reserved_bytes'],charged=0)
                attempts[url]+=1;totals['request_attempts']+=1
            elif kind in ('body_charge','uncertain_body_bound_charge','interrupted_request_bound_charge'):
                n=e['read_bytes'] if kind=='body_charge' else e['charged_bytes']
                need(rid in pending and type(n) is int and n>0,'Unbound ledger charge')
                pending[rid]['charged']+=n;need(pending[rid]['charged']<=pending[rid]['reserved'],'Overcharged reservation')
                totals['bytes']+=n;totals['index_bytes']+=n
                totals['observed_bytes' if kind=='body_charge' else 'uncertain_bytes']+=n
                if kind=='interrupted_request_bound_charge':
                    last[pending[rid]['url']]='interrupted';pending.pop(rid)
            elif kind in ('request_complete','request_error','response','interrupted_request_settled'):
                need(rid in pending,'Unbound ledger termination');row=pending.pop(rid)
                if kind=='request_complete':need(e['response_body_bytes']==row['charged'] and row['charged']>0,'Successful charge mismatch')
                last[row['url']]=kind
            else:need(kind in informational,'Unknown ledger event')
    need(not pending,'Pending durable requests remain')
    need(all(type(n) is int and 0<n<=2 for n in attempts.values()),'Exact-request lifetime cap exceeded')
    need(totals['uncertain_bytes']==0,'Uncertain legacy accounting requires separate review')
    checked(ref)
    return dict(counters={k:totals[k] for k in ('bytes','index_bytes','observed_bytes','uncertain_bytes','request_attempts')},
        unresolved=[dict(url=u,attempts=attempts[u],last_event=last[u]) for u in sorted(last) if last[u]!='request_complete'],
        distinct_exact_requests=len(attempts),maximum_exact_attempts=max(attempts.values(),default=0),pending_requests=0)


def mean_urls(issue,leads):
    return {f'https://noaa-gefs-pds.s3.amazonaws.com/gefs.{issue:%Y%m%d}/00/atmos/pgrb2ap5/'
        f'{stem}.t00z.pgrb2a.0p50.f{lead:03d}.idx' for stem in ('geavg','gec00') for lead in leads}


def digest(values):
    return hashlib.sha256((json.dumps(sorted(values),separators=(',',':'))+'\n').encode()).hexdigest()


def required_scope(origins,metadata):
    need(len(origins)==51 and origins==sorted(set(origins)),'Registered51-origin calendar required')
    future=set().union(*(mean_urls(date.fromisoformat(o)-timedelta(days=1),range(54,721,6)) for o in origins))
    first,last=date(2020,9,26),date(2022,12,25);days=(last-first).days+1
    history=set().union(*(mean_urls(first+timedelta(days=n-2),(54,60,66,72)) for n in range(days)))
    expected=set().union(*(mean_urls(first+timedelta(days=n-2),(54,60,66,72)) for n in range(120)))
    need(metadata['kind']=='rolling_gefs_metadata_inventory_plan','Actual rolling metadata schema required')
    rows=metadata['tasks'];actual={r['task']['url']+'.idx' for r in rows}
    need(len(rows)==960 and len(actual)==960 and actual==expected,'Actual960-parent metadata calendar differs')
    for r in rows:
        t=r['task'];need(t['role'] in ('provider_mean','control') and t['url'].endswith('/'+t['source_key'].rsplit('/',1)[1])
            and t['url']=='https://noaa-gefs-pds.s3.amazonaws.com/'+t['source_key'],'Metadata task URL differs')
        stem='geavg' if t['role']=='provider_mean' else 'gec00'
        need(t['source_key']==f'gefs.{t["weather_issue_date"].replace("-","")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{t["lead_hours"]:03d}',
            'Metadata role/issue/lead differs')
    need((len(future),len(history),len(future&history),len(future|history))==(11424,6568,400,17592),'Required scope counts differ')
    return dict(metadata_parents=960,metadata_days=120,history_days=821,history_parents=6568,future_origins=51,
        future_parents=11424,overlapping_parents=400,union_parents=17592,
        metadata_urls_sha256=digest(actual),history_urls_sha256=digest(history),future_urls_sha256=digest(future),
        union_urls_sha256=digest(future|history),required_roles=['provider_mean','control']),future|history



def closure_refs(value, trail=()):
    """Retain the schema role; only a literal ledger_prefix field is appendable."""
    if isinstance(value,dict):
        if set(value)=={'path','bytes','sha256'}:yield value,trail
        else:
            for key,item in value.items():yield from closure_refs(item,trail+(key,))
    elif isinstance(value,list):
        for index,item in enumerate(value):yield from closure_refs(item,trail+(index,))


def verify_readback_closure(containers, closed_ledgers, seen):
    prefixes=[]
    for container in containers:
        for evidence,trail in closure_refs(container):
            prefix_role=bool(trail and trail[-1]=='ledger_prefix')
            marker=(evidence['path'],evidence['bytes'],evidence['sha256'])+(('prefix',) if prefix_role else ())
            if marker in seen:continue
            if prefix_role:
                closed=closed_ledgers.get(evidence['path'])
                need(closed is not None and evidence['bytes']<=closed['bytes'],
                    'Historical ledger_prefix lacks its exact independently closed descendant')
                checked(closed);checked(evidence,prefix=True)
                prefixes.append(dict(field_path=list(trail),file=evidence['path'],
                    prefix_bytes=evidence['bytes'],sha256=evidence['sha256'],closed_descendant=closed))
            else:checked(evidence)
            seen.add(marker)
    return prefixes

def numerical_boundary():
    oldplan=read(OLD/'control/monitor.plan.json');adapter=identity(Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/flexible_space_20261211/scripts/monitor_gefs_503_continuation.py'))
    need(adapter['sha256']=='2372e826d12f53bd1bd298797523a1df34e2971c32be73f2391f32c394e590c5','Frozen numerical adapter changed')
    legacy=load(adapter,'_required_scope_old_adapter');old=legacy.numerical_boundary(oldplan)
    report=read(VERIFICATION51);source=report['source']
    need(source['sha256']=='3308c466cc3d8f21a1a00c1cce27c9cdc4299ac9ac390627f29735553a0436da',
        'Qualified composite51 verifier changed')
    verifier=load(source,'_required_scope_verifier51')
    bridge=read(checked(oldplan['bridge_certificate']))
    generation=read(checked(bridge['native_generation']))
    manifest=read(checked(generation['manifest']))
    supplement=read(checked(report['supplemental_completion']))
    tasks={t['url']:t for t in manifest['tasks']}
    expected={(t['origin'],t['url'],v) for t in tasks.values() for v in ('APCP','SOILW')}
    seen=set();old_fields={};last_fields={}
    for refs,fields in ((generation['parent_records'],old_fields),(supplement['parent_records'],last_fields)):
        for ref in refs:
            record=read(checked(ref));seen.add((ref['path'],ref['bytes'],ref['sha256']))
            for evidence in evidence_refs(record):
                marker=(evidence['path'],evidence['bytes'],evidence['sha256'])
                if marker not in seen:checked(evidence);seen.add(marker)
            verifier.insert_fields(fields,record,tasks)
    scope=verifier.union_scope(old_fields,last_fields,expected)
    need(scope==report['scope'] and len({t['origin'] for t in tasks.values()})==51
        and len(tasks)==11424,'Qualified field fingerprints or registered51-origin scope changed')
    old_count=verifier.ledger_totals(checked(report['old_ledger']))
    new_count=verifier.ledger_totals(checked(report['supplemental_ledger']))
    need(old_count['attempts']+new_count['attempts']==report['composite_attempts']
        and old_count['charged_body_bytes']+new_count['charged_body_bytes']==report['composite_charged_body_bytes']
        and old_count['uncertain_bytes']==new_count['uncertain_bytes']==0,
        'Qualified composite ledger accounting changed')
    need(supplement['status']=='complete' and supplement['origin']=='2022-12-25'
        and supplement['native_fields']==448 and supplement['source_adopted'] is False
        and supplement['old_ledger']==old['ledger']
        and supplement['supplemental_ledger']==report['supplemental_ledger'],
        'Qualified supplemental field closure changed')
    historical_prefixes=verify_readback_closure((bridge,generation,manifest,report,supplement),
        {r['path']:r for r in (report['old_ledger'],report['supplemental_ledger'],EXPECTED_LEDGER)},seen)
    checked(supplement['daily_means'])
    seen.add((supplement['daily_means']['path'],supplement['daily_means']['bytes'],supplement['daily_means']['sha256']))
    _READBACK_PATHS.clear();_READBACK_PATHS.update(item[0] for item in seen)
    need(report['kind']=='gefs_forecast51_composite_independent_verification_v1' and report['status']=='PASS'
        and report['origin_count']==51 and report['complete_registered_origin_calendar'] is True
        and report['scope']['union_fields']==22848 and report['scope']['inherited_fields']==22776
        and report['scope']['additional_fields']==72 and report['composite_uncertain_bytes']==0
        and report['network_requests']==report['model_fits_started']==0 and report['source_adopted'] is False
        and report['old_ledger']==old['ledger'] and report['original_terminal_completion']==old['completion'],
        'Actual51-origin numerical proof differs')
    return dict(completion=old['completion'],ledger=old['ledger'],verification51=identity(VERIFICATION51),
        verifier_source=source,assessment50=report['original_terminal_assessment'],
        supplemental_completion=report['supplemental_completion'],supplemental_ledger=report['supplemental_ledger'],
        old_bridge_certificate=oldplan['bridge_certificate'],old_monitor_plan=identity(OLD/'control/monitor.plan.json'),
        generation=bridge['native_generation'],manifest=generation['manifest'],historical_ledger_prefixes=historical_prefixes,
        original_replayed_origins=50,complete_composite_origins=51,scope=report['scope'],
        old_scope_not_relabelled_complete=True,numerical_inherited_replay_not_redecoded_here=True,
        current_readback='Unchanged qualified attestation, all field-record/payload hashes, field union and durable ledgers',
        inherited_field_records_checked=len(generation['parent_records']),supplemental_field_records_checked=len(supplement['parent_records']))


def prepare(root_plan=None,retirement_ref=None):
    terminal_ref=identity(LEGACY/'control/controller_final_receipt.json');terminal=read(checked(terminal_ref))
    need(terminal['kind']=='gefs_service_index_terminal_v1' and terminal['status']=='TERMINAL_FAILURE'
        and terminal['ledger_after']==EXPECTED_LEDGER,'Exact failed legacy terminal required')
    stage=read(checked(terminal['stage_receipt']));binding=read(checked(terminal['source_binding']));authority=read(checked(terminal['authority']))
    plan=read(checked(binding['plan']));need(stage['status']=='TERMINAL_FAILURE' and stage['ledger_after']==EXPECTED_LEDGER
        and stage['authority']==binding['authority']==terminal['authority']
        and binding['source']==authority['source'] and binding['plan']==authority['plan'], 'Failed producer closure differs')
    for obj in (terminal,stage,binding):
        need(obj['native_authorized'] is False and obj['complete_index_release_authorized'] is False
            and obj['source_recipe_adopted'] is False and obj['fitting_authorized'] is False
            and obj['model_fits_started']==0,'Legacy scientific permissions changed')
    refs=[terminal_ref,terminal['stage_receipt'],terminal['source_binding'],terminal['authority'],binding['plan'],
        authority['source'],authority['resource_helper'],authority['root_plan'],authority['transport_adapter'],*authority['adapter_dependencies'],
        *plan['ancestor_refs'],*plan['previous_closed_evidence']]
    for ref in refs:checked(ref)
    checked(plan['stopped_ledger_prefix'],prefix=True)
    for name in ('retry','qualification'):
        r=identity(LEGACY/'control'/f'{name}.receipt.json');v=read(checked(r));refs.append(r)
        for k in ('ledger_before','ledger_after'):checked(v[k],prefix=True)
    monitor_ref=identity(LEGACY/'monitor/receipt.json');monitor=read(checked(monitor_ref))
    need(monitor['kind']=='preallocated_gefs_service_retry_cleanup_v1' and monitor['status']=='HOLD'
        and monitor['new_work_authorized'] is False and monitor['detail']['kind']=='gefs_service_monitor_receipt_v1'
        and monitor['detail']['status']=='HOLD_INDEPENDENT_REVIEW'
        and monitor['detail']['error']=='Collector stopped without successful inventory','Actual wrapped failed monitor closure required')
    mstart_ref=identity(LEGACY/'monitor/started.json');mstart=read(checked(mstart_ref));ma=identity(LEGACY/'control/monitor.authority.json')
    need(mstart['authority']==ma,'Monitor source closure differs');m_auth=read(checked(ma));checked(m_auth['source'])
    processes=[stopped(terminal['controller_pid'],terminal['controller_start_ticks']),stopped(mstart['pid'],mstart['start_ticks'])]
    refs.extend([monitor_ref,mstart_ref,ma,m_auth['source']])
    proof=replay_ledger(EXPECTED_LEDGER);seed=terminal['diagnostic_seed']
    need(seed==dict(attempts=5,charged=10076160,observed=10076160,uncertain=0),'Diagnostic seed differs')
    totals=dict(proof['counters']);totals['bytes']+=seed['charged'];totals['observed_bytes']+=seed['observed'];totals['request_attempts']+=seed['attempts']
    need(dict(totals,new_requests=stage['new_network_attempts'])==terminal['cumulative_costs']==stage['lifetime_counters_after'],
        'Closed lifetime counters differ')
    need(proof['unresolved']==[dict(url=EXPECTED_UNRESOLVED,attempts=2,last_event='request_error')], 'Unexpected unresolved legacy scope')
    cfgref=plan['original_configuration'];cfg=read(checked(cfgref));originref=cfg['canonical_origins'];origins=[r['date'] for r in read(checked(originref))['origins']]
    metaref=identity(META/'plan.r03.json');metadata=read(checked(metaref));scope,required=required_scope(origins,metadata)
    need(all(r['url'] not in required for r in proof['unresolved']),'Unresolved legacy request affects required inputs')
    scope.update(metadata_plan=metaref,registered_origins=originref,legacy_configuration=cfgref,
        all_unresolved_requests_outside_required_scope=True)
    qref=plan['retained_partial_plan'];quarantine=read(checked(qref))['quarantined_tasks']
    need(len(quarantine)==1 and quarantine[0]['status']=='quarantined'
        and quarantine[0]['selected_field_values_produced'] is False,'Original quarantine must remain explicit')
    checked(quarantine[0]['native_audit']);refs.extend([qref,quarantine[0]['native_audit']])
    if root_plan is not None:root_plan=identity(root_plan)
    retirement_source=identity(Path(__file__).resolve().with_name('retire_unlaunched_gefs_metadata.py'))
    if retirement_ref is not None:
        checked(retirement_ref)
        retire=load(retirement_source,'_required_scope_retirement')
        retire.validate_receipt(retirement_ref)
    numerical=numerical_boundary()
    return dict(kind='gefs_required_mean_control_scope_certificate_v1',status=STATUS,source=identity(Path(__file__).resolve()),
        root_plan=root_plan,retirement=retirement_ref,retirement_source=retirement_source,ledger=EXPECTED_LEDGER,
        legacy=dict(terminal=terminal_ref,stage=terminal['stage_receipt'],source_binding=terminal['source_binding'],
            authority=terminal['authority'],monitor_receipt=monitor_ref,monitor_started=mstart_ref,
            actual_status='TERMINAL_FAILURE',global_individual_member_inventory_complete=False,accounting=proof,cumulative_costs=terminal['cumulative_costs'],
            stopped_processes=processes,quarantine=quarantine,closed_evidence_refs=refs),
        required_scope=scope,numerical=numerical,**FLAGS)


def evidence_refs(value):
    out=[]
    if isinstance(value,dict):
        if set(value)=={'path','bytes','sha256'}:out.append(value)
        else:
            for v in value.values():out.extend(evidence_refs(v))
    elif isinstance(value,list):
        for v in value:out.extend(evidence_refs(v))
    return out


def validate_certificate(ref,force_deep=False):
    value=read(checked(ref));need(value['kind']=='gefs_required_mean_control_scope_certificate_v1'
        and value['status']==STATUS and value['source']==identity(Path(__file__).resolve()),'Required-scope certificate/source differs')
    for key,v in FLAGS.items():need(type(value.get(key)) is type(v) and value[key]==v,'Certificate permission changed')
    def stamps_now():
        paths={r['path'] for r in evidence_refs(value)}|_READBACK_PATHS
        stamps=[]
        for path in sorted(paths):
            p=Path(path);s=p.stat();stamps.append((str(p),s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns))
        return stamps
    stamps=stamps_now()
    for p in value['legacy']['stopped_processes']:stopped(p['pid'],p['start_ticks'])
    if value['retirement'] is not None:
        retire=load(value['retirement_source'],'_required_scope_live_retirement')
        retire.validate_receipt(value['retirement'])
    key=(ref['path'],ref['sha256'])
    if force_deep or _CACHE.get(key)!=stamps:
        actual=prepare(None if value['root_plan'] is None else checked(value['root_plan']),value['retirement'])
        need(actual==value,'Required-scope certificate does not reproduce');_CACHE[key]=stamps_now()
    return value


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root-plan',type=Path);p.add_argument('--retirement',type=Path)
    p.add_argument('--validate',type=Path);args=p.parse_args()
    result=validate_certificate(identity(args.validate),force_deep=True) if args.validate else prepare(args.root_plan,
        None if args.retirement is None else identity(args.retirement))
    print(json.dumps(result,sort_keys=True,indent=2));return 0


if __name__=='__main__':raise SystemExit(main())
