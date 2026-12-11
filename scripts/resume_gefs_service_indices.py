#!/usr/bin/env python3
"""Prospective index-only service continuation; frozen scientific producers stay unchanged."""
from __future__ import annotations
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
CAMPAIGN = BASE / 'gefs_remaining_origins_20261208_r01'
ANCESTOR = BASE / 'gefs_partial_index_inventory_20261209_r01'
TRANSPORT = BASE / 'gefs_recovery_20261208_r01'
PREVIOUS = BASE / 'gefs_503_index_recovery_20261210_r01'
RUNTIME = BASE / 'gefs_service_retry_20261211_r01'
CONTROL, INDICES = RUNTIME / 'control', RUNTIME / 'indices'
AUTHORITY = CONTROL / 'authority.json'
PREFIX = dict(path=str(CAMPAIGN / 'requests.jsonl'), bytes=182462268,
              sha256='54bdd0f18de0cead3d436b999883c315a16cda0c1d2830bad2c89832fd99015b')
FAILED_URL = ('https://noaa-gefs-pds.s3.amazonaws.com/gefs.20221213/00/atmos/pgrb2ap5/'
              'gep28.t00z.pgrb2a.0p50.f672.idx')
FAILED_TASK = dict(study_origin='2022-12-14', weather_issue_date='2022-12-13',
                   member=28, lead_hours=672, object_url=FAILED_URL[:-4])
EXPIRY = '2026-12-12T02:00:00+00:00'
LATEST = '2026-12-11T22:00:00+00:00'
REVIEW = '2026-12-12T00:00:00+00:00'
EXPECTED_LIMITS = dict(index_body_bytes=1100000000, maximum_attempts_per_request=2,
    maximum_total_attempts=1041600, minimum_free_bytes=32212254720,
    retained_bytes=42949672960, source_body_bytes=40000000000, workers=1)
FINAL_COUNTS = dict(visited_tasks=173600, qualified_tasks=173599,
                    quarantined_tasks=1, complete_origins=49, campaign_origins=50)
FLAGS = dict(native_authorized=False, complete_index_release_authorized=False,
    source_recipe_adopted=False, fitting_authorized=False, model_fits_started=0)
_PRODUCTION = None
_LAST_RESOURCE_CHECK = None


def require(ok, message):
    if not ok:
        raise ValueError(message)


def stamp():
    return datetime.now(timezone.utc)


def read(path):
    p=Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size<=8*1024**2,
        'Bounded regular JSON required')
    def pairs(items):
        value={}
        for key,item in items:
            require(key not in value,'Duplicate JSON key');value[key]=item
        return value
    return json.loads(p.read_bytes(),object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def identity(path, length=None):
    p = Path(path)
    require(p.is_absolute() and p == p.resolve() and p.is_file() and not p.is_symlink(), 'Canonical file required')
    before = p.stat(); goal = before.st_size if length is None else length
    require(type(goal) is int and 0 <= goal <= before.st_size, 'Invalid identity length')
    h = hashlib.sha256(); count = 0
    with p.open('rb') as f:
        while count < goal:
            b = f.read(min(1024**2, goal-count)); require(b, 'Truncated evidence'); h.update(b); count += len(b)
    after = p.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'Evidence changed during read')
    return dict(path=str(p), bytes=count, sha256=h.hexdigest())


def checked(ref, prefix=False):
    require(identity(ref['path'], ref['bytes'] if prefix else None) == ref, 'Bound evidence changed')
    return Path(ref['path'])


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod


def tasks(origin):
    issue = (date.fromisoformat(origin)-timedelta(days=1)).isoformat(); d = issue.replace('-', '')
    return [dict(study_origin=origin, weather_issue_date=issue, member=m, lead_hours=h,
        object_url=f'https://noaa-gefs-pds.s3.amazonaws.com/gefs.{d}/00/atmos/pgrb2ap5/'
                   f'{"gec00" if m == 0 else "gep"+str(m).zfill(2)}.t00z.pgrb2a.0p50.f{h:03d}')
        for m in range(31) for h in range(54, 721, 6)]


def response_path(task):
    key = hashlib.sha256(json.dumps([task['object_url']+'.idx', None, None]).encode()).hexdigest()
    return CAMPAIGN / ('origin='+task['study_origin']) / 'responses' / (key+'.json')


def build_plan():
    """Exact stopped snapshot; old receipts and deadlines remain historical."""
    failure = read(PREVIOUS/'control/continuation.receipt.json')
    terminal = read(PREVIOUS/'control/controller_final_receipt.json')
    require(failure['status'] == terminal['status'] == 'TERMINAL_FAILURE'
        and failure['ledger_after'] == terminal['ledger_after'] == PREFIX,
        'Exact second stopped invocation required')
    checked(PREFIX)
    require(not process_is_live(terminal['controller_pid'],terminal['controller_start_ticks']),
        'Previous collector still alive')
    old_monitor = read(PREVIOUS/'monitor/started.json')['process']
    require(not process_is_live(old_monitor['pid'],old_monitor['start_ticks']), 'Previous monitor still alive')
    require(read(PREVIOUS/'monitor/receipt.json')['status']=='HOLD_INDEPENDENT_REVIEW', 'Closed monitor required')
    cfgpath=CAMPAIGN/'sources/gefs_remaining_origins_20261208.json';cfg=read(cfgpath)
    require(cfg['resource_limits']==EXPECTED_LIMITS and len(cfg['origins'])==50,'Original limits/origins differ')
    complete=[identity(CAMPAIGN/('origin='+x['study_origin'])/'index_plan.json')
        for x in cfg['origins'] if (CAMPAIGN/('origin='+x['study_origin'])/'index_plan.json').exists()]
    complete.append(identity(PREVIOUS/'indices/origin=2022-11-29.index_plan.json'))
    require(len(complete)==47 and len({read(checked(x))['study_origin'] for x in complete})==47,
        'Exactly47 complete plans required')
    partial=identity(ANCESTOR/'origin=2021-10-05.index_plan.partial.json')
    missing=[];sizes=0;cached=0;cache_digest=hashlib.sha256();invrefs=[]
    for origin in ('2022-12-14','2022-12-25'):
        ref=next(x['inventory'] for x in cfg['origins'] if x['study_origin']==origin)
        inv=read(checked(ref));invrefs.append(ref)
        for task in tasks(origin):
            path=response_path(task)
            if path.exists():
                ref=identity(path);cache_digest.update(json.dumps(ref,sort_keys=True).encode()+b'\n');cached+=1
            else:
                missing.append(task);sizes+=inv['objects'][task['object_url'].split('.com/',1)[1]+'.idx']['size']
    require(len(missing)==3705 and missing[0]==FAILED_TASK and cached==3239,'Stopped cache frontier differs')
    ancestors=[identity(ANCESTOR/name) for name in ('source_binding.json','controller_indices.receipt.json',
        'controller_final_receipt.json','controller_authorization.json')]
    previous=[identity(PREVIOUS/name) for name in ('control/source_binding.json','control/authority.json',
        'control/plan.json','control/continuation.receipt.json','control/controller_final_receipt.json',
        'monitor/receipt.json','resource.authorization.json')]
    return dict(kind='gefs_service_index_plan_v1',runtime=str(RUNTIME),campaign=str(CAMPAIGN),
        failed_task=FAILED_TASK,failed_url=FAILED_URL,stopped_ledger_prefix=PREFIX,ancestor_refs=ancestors,
        previous_closed_evidence=previous,previous_clocks_unchanged=True,
        original_configuration=identity(cfgpath),retained_complete_plans=complete,retained_partial_plan=partial,
        remaining_inventory_refs=invrefs,partial_cached_descriptors=cached,
        partial_cache_identity_sha256=cache_digest.hexdigest(),missing_descriptors=3705,
        expected_successful_index_bytes=sizes,expected_bytes_are_not_completion_bound=True,
        diagnostic_totals=dict(attempts=5,charged=10076160,observed=10076160,uncertain=0),
        limits=EXPECTED_LIMITS,retry_attempts=1,qualification_attempts=63,combined_initial_attempts=64,
        maximum_new_attempts=7409,expires_utc=EXPIRY,last_start_utc=LATEST,review_utc=REVIEW,
        historical_retry_after='Unretained; unknown. New one-shot authorized after more than7hours offline.',
        accounting_scope='INHERITED_APPLICATION_READ_BODY_CONTRACT',raw_header_bytes=None,
        unread_error_body_transmission_bytes=None,**FLAGS)


def make_authority(plan_path, resource_helper, root_plan):
    return dict(kind='gefs_service_index_authority_v1', root_review_approved=True,
        plan=identity(plan_path), root_plan=identity(root_plan), source=identity(Path(__file__).resolve()),
        resource_helper=identity(resource_helper), expires_utc=EXPIRY, runtime=str(RUNTIME),
        retry_attempts=1, qualification_attempts=63,
        transport_adapter=identity(Path(__file__).resolve().parent/'gefs_index_http503.py'),
        adapter_dependencies=[identity(Path(__file__).resolve().parent/name) for name in
            ('gefs_mean_http503.py','gefs_mean_control_transport.py')],
        complete_index_release_authorized=False,
        native_authorized=False, fitting_authorized=False)


def validate_authority(a, plan, at=None):
    at = stamp() if at is None else at
    require(at.tzinfo is not None and at < datetime.fromisoformat(EXPIRY), 'Recovery authority expired')
    require(a['kind'] == 'gefs_service_index_authority_v1' and a['root_review_approved'] is True
        and a['expires_utc'] == plan['expires_utc'] == EXPIRY and a['runtime'] == plan['runtime'] == str(RUNTIME)
        and a['retry_attempts'] == plan['retry_attempts'] == 1
        and a['qualification_attempts'] == plan['qualification_attempts'] == 63
        and all(a[k] is False for k in ('complete_index_release_authorized','native_authorized','fitting_authorized'))
        and plan['limits'] == EXPECTED_LIMITS and plan['failed_task'] == FAILED_TASK
        and plan['failed_url'] == FAILED_URL and plan['stopped_ledger_prefix'] == PREFIX,
        'Recovery scope/limits differ')
    require(type(a['retry_attempts']) is type(plan['retry_attempts']) is int and
        type(a['qualification_attempts']) is type(plan['qualification_attempts']) is int and
        all(plan.get(k)==v and type(plan.get(k)) is type(v) for k,v in FLAGS.items()) and
        plan['diagnostic_totals']==dict(attempts=5,charged=10076160,observed=10076160,uncertain=0)
        and plan['missing_descriptors']==3705 and type(plan['expected_successful_index_bytes']) is int
        and 0<plan['expected_successful_index_bytes']<20000000
        and plan['maximum_new_attempts']==7409 and plan['last_start_utc']==LATEST and plan['review_utc']==REVIEW,
        'Typed scope or inherited diagnostics differ')
    require(all(type(v) is int for v in plan['diagnostic_totals'].values()) and
        type(plan['missing_descriptors']) is int and type(plan['expected_successful_index_bytes']) is int,
        'Integer campaign counts required')
    for key in ('plan','root_plan','source','resource_helper'): checked(a[key])
    require(a['transport_adapter']==identity(Path(__file__).resolve().parent/'gefs_index_http503.py'),
        'Exact reviewed HTTP503 adapter required')
    require(a['adapter_dependencies']==[identity(Path(__file__).resolve().parent/name) for name in
        ('gefs_mean_http503.py','gefs_mean_control_transport.py')], 'Exact adapter dependency closure required')
    for ref in a['adapter_dependencies']:checked(ref)
    require(a['source'] == identity(Path(__file__).resolve()), 'Execute the source-bound continuation')


def require_acquisition_window(at=None):
    at = stamp() if at is None else at
    # Each declared index is below 6 KiB: opening plus its bounded read uses
    # the frozen 30-second socket timeout, with additional closeout runway.
    require(at.tzinfo is not None and at+timedelta(seconds=90) < datetime.fromisoformat(REVIEW),
            'Insufficient prospective time for request and closeout')


def load_adapter(ref, dependencies):
    path=checked(ref);sys.path.insert(0,str(path.parent))
    try:
        result=load_module('_service_index_http503',path)
        for bound in dependencies:
            name=Path(bound['path']).stem
            require(name in sys.modules and identity(Path(sys.modules[name].__file__).resolve())==bound,
                'Loaded adapter dependency differs from bound source')
        return result
    finally:sys.path.pop(0)


def production():
    global _PRODUCTION
    if _PRODUCTION is None:
        a = read(AUTHORITY); plan = read(checked(a['plan'])); validate_authority(a, plan)
        helper = load_module('_gefs_503_resource', checked(a['resource_helper']))
        require(read(helper.AUTHORITY)['plan']==a['root_plan'], 'Resource and execution root plans differ')
        old_binding=read(checked(plan['ancestor_refs'][0])); old_source=checked(old_binding['source'])
        old = load_module('_gefs_partial_ancestor', old_source)
        old.install_runner(); old.verify_binding(ANCESTOR, executed=False)
        module, core = old.r.load_collector(TRANSPORT)
        cfg = module.load_config(CAMPAIGN/'sources/gefs_remaining_origins_20261208.json')
        require(cfg['resource_limits'] == EXPECTED_LIMITS, 'Frozen resource limits differ')
        _PRODUCTION = a, plan, helper, old, module, core, cfg
    return _PRODUCTION


def guard(incoming=0, packet='control'):
    global _LAST_RESOURCE_CHECK
    a, plan, helper, old, module, core, cfg = production()
    validate_authority(a, plan)
    with helper.packet_lock():
        value=helper.guard(incoming, packet=packet)
    _LAST_RESOURCE_CHECK=time.monotonic(); return value


def save(path, value, immutable=True, packet='control'):
    global _LAST_RESOURCE_CHECK
    p = Path(path); parent = CONTROL if packet == 'control' else INDICES
    require(p.is_absolute() and p == p.resolve() and parent in p.parents, 'Output escaped admitted namespace')
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    a,plan,helper,old,*_=production(); validate_authority(a,plan)
    with helper.packet_lock():
        helper.guard(len(raw),packet=packet); p.parent.mkdir(parents=True, exist_ok=True)
        old.r.atomic(p, value, immutable=immutable)
    _LAST_RESOURCE_CHECK=time.monotonic()
    return identity(p)


def prepare(plan_path=CONTROL/'plan.json', authority_path=AUTHORITY):
    require(Path(authority_path)==AUTHORITY, 'Exact authority path required')
    a,plan,helper,old,*_=production()
    require(a['plan']==identity(plan_path), 'Plan path differs')
    require(stamp()<datetime.fromisoformat(LATEST),'Latest launch boundary reached')
    value=dict(kind='gefs_service_index_binding_v1',authority=identity(AUTHORITY),
        plan=a['plan'],source=a['source'],ancestor_refs=plan['ancestor_refs'],
        stopped_ledger_prefix=PREFIX,diagnostic_seed=plan['diagnostic_totals'],**FLAGS)
    return save(CONTROL/'source_binding.json',value)


def require_retry_state(budget, cache_exists):
    require(not cache_exists and budget.attempts[budget.key(FAILED_URL, None, None)] == 1,
            'Exact failed GET must have one prior attempt and no cache')
    require(not budget.pending and not budget.reservations, 'Accounting-closed failure required')


def retry_exact_index(module, cfg, budget, payload):
    """The explicit retry must populate the failed task's actual origin cache."""
    require_retry_state(budget, response_path(FAILED_TASK).exists())
    origin=FAILED_TASK['study_origin'];inv=cfg['_inventories'][origin]
    key=FAILED_URL.split('.com/',1)[1]
    raw,_=payload(FAILED_URL,budget,module.directories(CAMPAIGN,origin),inv['objects'][key])
    module.index_record(FAILED_TASK,raw,inv)
    require(budget.new_requests==1 and response_path(FAILED_TASK).is_file(),
        'Explicit retry must make one GET and publish its own origin cache')


def guarded_budget_class(module):
    class GuardedBudget(module.Budget):
        def __init__(self, *args, **kwargs):
            self.successful_keys = set(); self.request_keys = {}; super().__init__(*args, **kwargs)

        def _restore(self, record, live=False):
            event, request_id = record['event'], record.get('request_id')
            if event == 'request':
                self.request_keys[request_id] = self.key(record['url'], record.get('byte_start'), record.get('byte_end'))
            elif event == 'request_complete':
                require(request_id in self.request_keys, 'Completed request lacks request ancestry')
                self.successful_keys.add(self.request_keys.pop(request_id))
            elif event in ('request_error','interrupted_request_bound_charge','interrupted_request_settled'):
                self.request_keys.pop(request_id, None)
            return super()._restore(record, live=live)

        def before_request(self, url, start=None, end=None):
            require(self.key(url, start, end) not in self.successful_keys,
                    'Successful request has lost its valid cache; recovery cannot repeat it')
            require(url.endswith('.idx') and start is None and end is None, 'Only declared full index GETs allowed')
            require_acquisition_window()
            if _LAST_RESOURCE_CHECK is None or time.monotonic()-_LAST_RESOURCE_CHECK >= 240:
                guard(128*1024+4096, 'indices')
            return super().before_request(url, start, end)
    return GuardedBudget


@contextmanager
def opener_scope(module, fresh):
    previous = module.metadata.open_metadata
    try:
        module.metadata.open_metadata = fresh
        yield
    finally:
        module.metadata.open_metadata = previous; fresh.close()


def process_identity():
    pid = os.getpid(); ticks = int(Path(f'/proc/{pid}/stat').read_text().split(') ', 1)[1].split()[19])
    return dict(controller_pid=pid, controller_start_ticks=ticks, child_pid=None, child_start_ticks=None)


def process_is_live(pid, ticks, proc_root=Path('/proc')):
    require(type(pid) is int and pid>0 and type(ticks) is int and ticks>0, 'Exact process identity required')
    try: fields=(Path(proc_root)/str(pid)/'stat').read_text().split(') ',1)[1].split()
    except FileNotFoundError: return False
    require(len(fields)>19, 'Malformed process identity')
    return int(fields[19])==ticks and fields[0]!='Z'


def check_terminal_counts(counts):
    require(counts == FINAL_COUNTS and all(type(v) is int for v in counts.values()),
            'Terminal coverage differs from exact partial-inventory scope')


def _inventory(module, cfg, old, plan, budget, payload, maximum):
    retained = {read(checked(ref))['study_origin']:ref for ref in plan['retained_complete_plans']}
    partial = read(checked(plan['retained_partial_plan'])); results = []
    counts = dict(visited_tasks=0, qualified_tasks=0, quarantined_tasks=0, complete_origins=0, campaign_origins=50)
    progress_attempts=budget.new_requests
    for item in cfg['origins']:
        origin = item['study_origin']; expected = tasks(origin)
        if origin in retained:
            ref = retained[origin]; value = read(checked(ref))
            require(value['kind'] == 'gefs_origin_frozen_index_plan' and value['inventory'] == item['inventory']
                and [x['task'] for x in value['tasks']] == expected, 'Retained completed plan scope differs')
            results.append(dict(study_origin=origin, plan=ref, complete=True))
            counts['visited_tasks'] += 3472; counts['qualified_tasks'] += 3472; counts['complete_origins'] += 1
            continue
        if origin == old.QUARANTINE['study_origin']:
            require(partial['inventory'] == item['inventory'] and partial['complete'] is False
                and [x['task'] for x in partial['tasks']] == [t for t in expected if t != old.QUARANTINE]
                and len(partial['quarantined_tasks']) == 1 and
                partial['quarantined_tasks'][0]['task'] == old.QUARANTINE, 'Original sole quarantine differs')
            results.append(dict(study_origin=origin, plan=plan['retained_partial_plan'], complete=False))
            counts['visited_tasks'] += 3472; counts['qualified_tasks'] += 3471; counts['quarantined_tasks'] += 1
            continue
        require(origin in ('2022-12-14','2022-12-25'), 'Unregistered unfinished origin')
        output = INDICES / ('origin='+origin+'.index_plan.json')
        was_existing=output.exists()
        if was_existing:
            value = read(output)
            require(value['kind'] == 'gefs_origin_frozen_index_plan' and value['inventory'] == item['inventory']
                and [x['task'] for x in value['tasks']] == expected, 'New retained completed plan differs')
            rows = value['tasks']
            counts['visited_tasks'] += 3472; counts['qualified_tasks'] += 3472
        else:
            inv = cfg['_inventories'][origin]; directory = module.directories(CAMPAIGN, origin); rows=[]
            for task in expected:
                key = task['object_url'].split('.com/', 1)[1]
                raw, _ = payload(task['object_url']+'.idx', budget, directory, inv['objects'][key+'.idx'])
                rows.append(module.index_record(task, raw, inv)); counts['visited_tasks'] += 1; counts['qualified_tasks'] += 1
                if counts['visited_tasks'] % 128 == 0 and budget.new_requests>progress_attempts:
                    save(CONTROL/'progress.json', dict(kind='gefs_503_index_continuation_progress_v1',
                        status='running', current_origin=origin, **counts, counters=old.r.counters(budget),
                        updated_at_utc=stamp().isoformat(), **FLAGS), immutable=False)
                    progress_attempts=budget.new_requests
            value = dict(kind='gefs_origin_frozen_index_plan', study_origin=origin, inventory=item['inventory'],
                         tasks=rows, selected_native_bytes=sum(x['selected_native_bytes'] for x in rows))
            save(output, value, packet='indices')
        results.append(dict(study_origin=origin, plan=identity(output), complete=True))
        counts['complete_origins'] += 1
    check_terminal_counts(counts)
    return dict(kind='gefs_503_index_inventory_with_quarantine_v1', status='inventory_complete_with_quarantine',
                **counts, origins=results, **FLAGS)


def _execute_stage(stage):
    require(stage in ('retry','qualification','continuation'), 'Unknown continuation stage')
    a, plan, helper, old, module, core, cfg = production(); guard(65536)
    binding=read(CONTROL/'source_binding.json')
    require(binding['authority']==identity(AUTHORITY) and binding['plan']==a['plan'] and binding['source']==a['source'],
            'Prepared source binding required')
    checked(PREFIX, prefix=True)
    for ref in plan['ancestor_refs']: checked(ref)
    for ref in plan['previous_closed_evidence']:checked(ref)
    previous=read(PREVIOUS/'control/controller_final_receipt.json')
    require(not process_is_live(previous['controller_pid'],previous['controller_start_ticks']),'Previous controller alive')
    require(not old.r.alive(read(ANCESTOR/'controller_final_receipt.json')['controller_pid']) and
            not old.r.alive(read(ANCESTOR/'controller_final_receipt.json')['child_pid']), 'Ancestor remains active')
    if stage != 'retry':
        require(read(CONTROL/'retry.receipt.json')['status'] == 'STAGE_COMPLETED', 'Successful explicit retry required')
    if stage == 'continuation':
        q = read(CONTROL/'qualification.receipt.json')
        require(q['status'] in ('QUALIFICATION_WINDOW_COMPLETED','STAGE_COMPLETED') and
                q['new_network_attempts'] <= 63, 'Qualification required')
    initial_attempts=0 if stage!='continuation' else sum(read(CONTROL/(s+'.receipt.json'))['new_network_attempts']
        for s in ('retry','qualification'))
    maximum = {'retry':1, 'qualification':63, 'continuation':plan['maximum_new_attempts']-initial_attempts}[stage]
    receipt_path = CONTROL/(stage+'.receipt.json')
    require(not receipt_path.exists() and not (CONTROL/(stage+'.started.json')).exists(), 'Consumed single-use stage')
    with old.r.exclusive(CAMPAIGN/'.campaign.lock'):
        checked(PREFIX,prefix=True)
        save(CONTROL/(stage+'.started.json'), dict(stage=stage, started_utc=stamp().isoformat(),
            authority=identity(AUTHORITY),**process_identity()))
        before = old.r.ledger_identity(); storage = module.Storage(CAMPAIGN, EXPECTED_LIMITS)
        storage.bytes += old.DIAGNOSTIC_RETAINED + old.RUNTIME_RETAINED + 64*1024**2; storage.guard()
        budget = guarded_budget_class(module)(CAMPAIGN, EXPECTED_LIMITS, storage, 'indices', maximum, settle_abandoned=False)
        old.seed_external(budget, plan['diagnostic_totals']); before_counts=old.r.counters(budget)
        adapter=load_adapter(a['transport_adapter'],a['adapter_dependencies'])
        error = None; result = None
        try:
            with adapter.transport(module,core) as payload:
                if stage == 'retry':
                    retry_exact_index(module,cfg,budget,payload)
                else:
                    result=_inventory(module,cfg,old,plan,budget,payload,maximum)
        except BaseException as caught:
            error=caught
        delta=old.r.delta_summary(old.r.ledger_delta(before))
        require(not budget.pending and not budget.reservations and delta['new_attempts']==budget.new_requests,
                'Continuation request accounting unsettled')
        window=stage=='qualification' and type(error) is ValueError and str(error)==old.r.CAP_ERROR and budget.new_requests==63 and not delta['unresolved_request_ids']
        status='STAGE_COMPLETED' if error is None else 'QUALIFICATION_WINDOW_COMPLETED' if window else 'TERMINAL_FAILURE'
        inventory_ref=None if result is None else save(INDICES/'partial_index_inventory.json',result,packet='indices')
        receipt=dict(kind='gefs_service_index_stage_v1',stage=stage,status=status,
            finished_utc=stamp().isoformat(),authority=identity(AUTHORITY),plan=a['plan'],ancestor_failure=plan['ancestor_refs'][1],
            ledger_before=before,ledger_after=old.r.ledger_identity(),ledger_attempt_summary=delta,
            lifetime_counters_before=before_counts,lifetime_counters_after=old.r.counters(budget),
            new_network_attempts=budget.new_requests,maximum_new_requests=maximum,
            diagnostic_totals_added_once=plan['diagnostic_totals'],error_type=None if error is None else type(error).__name__,
            error=None if error is None else str(error),result=result,inventory_ref=inventory_ref,accounting_scope=plan['accounting_scope'],
            raw_header_bytes=None,unread_error_body_transmission_bytes=None,**FLAGS)
        save(receipt_path,receipt)
        checked(PREFIX,prefix=True)
        return receipt


def cleanup_failure(stage, error):
    """Only pre-reserved local bookkeeping; this cannot admit a request."""
    a=read(AUTHORITY); helper=load_module('_gefs_503_cleanup_resources',checked(a['resource_helper']))
    require(a['source']==identity(Path(__file__).resolve()), 'Cleanup source changed')
    detail=dict(kind='gefs_service_index_failure_v1',stage=stage,status='TERMINAL_FAILURE',
        failed_utc=stamp().isoformat(),error_type=type(error).__name__,error=str(error)[:2048],
        authority=identity(AUTHORITY),source_binding=identity(CONTROL/'source_binding.json')
        if (CONTROL/'source_binding.json').exists() else None,**process_identity(),**FLAGS)
    with helper.packet_lock():
        output=helper.cleanup_save(CONTROL/(stage+'.failure.closeout.json'),detail,packet='control')
    return dict(status='TERMINAL_FAILURE',cleanup_ref=output,detail=detail)


def execute_stage(stage):
    require(stage in ('retry','qualification','continuation'),'Unknown continuation stage')
    with (CONTROL/('.'+stage+'.owner.lock')).open('a') as owner:
        try:fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return dict(status='DUPLICATE_REJECTED',stage=stage,**FLAGS)
        if any((CONTROL/(stage+suffix)).exists() for suffix in ('.started.json','.receipt.json')):
            return dict(status='DUPLICATE_REJECTED',stage=stage,**FLAGS)
        try:return _execute_stage(stage)
        except Exception as error:return cleanup_failure(stage,error)


def _run_controller():
    require(stamp()<datetime.fromisoformat(LATEST),'Latest controller launch boundary reached')
    guard(); require(not (CONTROL/'controller_final_receipt.json').exists(), 'Controller already ended')
    require(not (CONTROL/'controller.started.json').exists() and not (CONTROL/'continuation.started.json').exists(),
            'Controller launch already consumed')
    pid=process_identity()
    save(CONTROL/'controller.started.json',dict(started_utc=stamp().isoformat(),authority=identity(AUTHORITY),**pid))
    save(CONTROL/'controller_status.json',dict(kind='gefs_service_index_controller_v1',status='running',
        started_utc=stamp().isoformat(),**pid,**FLAGS),immutable=False)
    result=execute_stage('continuation')
    require('cleanup_ref' not in result, 'Continuation failed; see continuation.failure.closeout.json')
    value=dict(kind='gefs_service_index_terminal_v1',status='INVENTORY_COMPLETE_WITH_QUARANTINE'
        if result['status']=='STAGE_COMPLETED' else 'TERMINAL_FAILURE',finished_utc=stamp().isoformat(),
        stage_receipt=identity(CONTROL/'continuation.receipt.json'),authority=identity(AUTHORITY),
        source_binding=identity(CONTROL/'source_binding.json'),inventory_ref=result['inventory_ref'],
        ancestor_failure=production()[1]['ancestor_refs'][1],ledger_after=result['ledger_after'],
        cumulative_costs=result['lifetime_counters_after'],diagnostic_seed=result['diagnostic_totals_added_once'],
        accounting_scope=result['accounting_scope'],raw_header_bytes=None,unread_error_body_transmission_bytes=None,
        counts=None if result['result'] is None else {k:result['result'][k] for k in FINAL_COUNTS},**pid,**FLAGS)
    save(CONTROL/'controller_final_receipt.json',value)
    save(CONTROL/'controller_status.json',value,immutable=False)
    return value


def run_controller():
    with (CONTROL/'.controller.owner.lock').open('a') as owner:
        try:fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return dict(status='DUPLICATE_REJECTED',**FLAGS)
        if any((CONTROL/name).exists() for name in ('controller.started.json','controller_final_receipt.json')):
            return dict(status='DUPLICATE_REJECTED',**FLAGS)
        try:return _run_controller()
        except Exception as error:return cleanup_failure('controller',error)


def terminal_handoff(root=RUNTIME):
    """Read-only terminal proof for the separate monitor; does not restart anything."""
    require(Path(root)==RUNTIME, 'Wrong continuation namespace')
    failed=CONTROL/'controller.failure.closeout.json'
    if failed.exists():
        report=read(failed);detail=report['detail']
        require(report['kind']=='preallocated_gefs_service_retry_cleanup_v1' and report['status']=='HOLD' and
            detail['kind']=='gefs_service_index_failure_v1' and
            detail['stage']=='controller' and all(detail[k]==v for k,v in FLAGS.items()), 'Malformed failure closeout')
        if process_is_live(detail['controller_pid'],detail['controller_start_ticks']):return None
        checked(detail['authority'])
        if detail['source_binding'] is not None:checked(detail['source_binding'])
        return dict(kind='gefs_service_index_terminal_v1',status='TERMINAL_FAILURE',
            cleanup_ref=identity(failed),**FLAGS)
    if not (CONTROL/'controller_final_receipt.json').exists(): return None
    value=read(CONTROL/'controller_final_receipt.json')
    require(value['kind']=='gefs_service_index_terminal_v1' and all(value[k]==v for k,v in FLAGS.items()),
            'Unexpected terminal scope')
    if process_is_live(value['controller_pid'],value['controller_start_ticks']): return None
    checked(value['authority']); receipt=read(checked(value['stage_receipt'])); checked(value['ledger_after'])
    checked(value['source_binding']); checked(value['ancestor_failure']); checked(PREFIX,prefix=True)
    require(receipt['ledger_after']==value['ledger_after'] and receipt['authority']==value['authority'],
            'Terminal ledger/authority differs')
    if value['status']=='INVENTORY_COMPLETE_WITH_QUARANTINE':
        check_terminal_counts(value['counts']); require(receipt['status']=='STAGE_COMPLETED', 'Failed stage cannot release handoff')
        inventory=read(checked(value['inventory_ref']));check_terminal_counts({k:inventory[k] for k in FINAL_COUNTS})
        require(value['cumulative_costs']==receipt['lifetime_counters_after'] and
                value['diagnostic_seed']==dict(attempts=5,charged=10076160,observed=10076160,uncertain=0),
                'Terminal cumulative accounting differs')
    else: require(value['status']=='TERMINAL_FAILURE', 'Unknown terminal status')
    return value


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('mode',choices=('plan','prepare','retry','qualification','controller','handoff'))
    args=p.parse_args()
    result=build_plan() if args.mode=='plan' else prepare() if args.mode=='prepare' else terminal_handoff() if args.mode=='handoff' else run_controller() if args.mode=='controller' else execute_stage(args.mode)
    print(json.dumps(result,sort_keys=True)); return 2 if result is not None and result.get('status') in ('TERMINAL_FAILURE','DUPLICATE_REJECTED') else 0


if __name__=='__main__':
    raise SystemExit(main())
