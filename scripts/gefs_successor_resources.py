#!/usr/bin/env python3
"""Finite prospective authority with a dedicated24MiB ancillary supplement.

All predecessor data and obligations remain counted. The old64MiB verdict is
preserved; only permitted metadata growth may use the new88MiB ancillary pool.
Other quotas, the30GiB untouched reserve and full40GiB campaign reservation
remain binding. No frozen module or old authority is changed.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime,timezone
import fcntl
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import time

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT=BASE/'gefs_service_retry_20261211_r01'
CONTROL=ROOT/'monitor/metadata_capacity_r01'
AUTHORITY=CONTROL/'resource.authorization.json'
REVIEW='2026-12-12T20:00:00+00:00'
EXPIRES='2026-12-12T21:00:00+00:00'
OLD_EXPIRES='2026-12-12T02:00:00+00:00'
MIB=1024**2
OLD_SOURCE=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_service_retry_20261211/scripts/gefs_service_retry_resources.py',
    bytes=19315,sha256='b28067aec0d6c395bf6aba4c359ed8a940650820ff44f6dcf319beb153bee060')
DEFAULT_REFERENCE=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_bounded_reader_recovery_20261211/scripts/gefs_bounded_resources.py',
    bytes=40639,sha256='5eda49f539a5db28d94070dbfd887d1d97c83747d6976a9b7c7501a6fe83669c')
HANDOFF_SOURCE=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_continuation_readiness_20261211/scripts/prepare_gefs_metadata_handoff.py',
    bytes=29743,sha256='4be428361f26e945cac18f5e4f1c65b556f52ac59e684a348f819f879a69d280')
ACCEPTANCE_SOURCE=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_bounded_reader_recovery_20261211/scripts/accept_gefs_bounded_metadata_clock.py',
    bytes=28762,sha256='e82e411fdf95a16b634696cd9c6cf150889e242633ab7a0c58cfc647dd65f417')
R01_ROOT_PLAN_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_postclosure_review_20261211/docs/model_audit/gefs_successor_execution_plan_20261211.md',
    bytes=8250,sha256='6a867eeaa0e6ffb0ed49255f7f884bea1ddb3be356d58741d363bc0ce535a6dc')
ROOT_PLAN_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_metadata_capacity_20261211/docs/model_audit/gefs_metadata_capacity_plan_20261211.md',
    bytes=9701,sha256='fe9d473afebcbe7686c2d1aab1a005fd90477b0d673237713df95d2643dc7fbb')
CAPACITY_BASELINE_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_retry_20261211_r01/monitor/bounded_metadata_r02/closed_inventory_benchmark.json',
    bytes=71652,sha256='db8cc2b0d8b99797393e0bfa506d70553fe0064291ceaf1cf4a58f48b78dd51d')
R01_CONTROL=ROOT/'monitor/metadata_successor_r01'
R01_CONTROL_ROWS=(('plan.json', 15879, '2a31f29051cce2e022ee9e835f6481264d8729de7d3ad3aa8b2497fbca51b4cf'), ('qualification.authority.json', 1712, '906c744e1d9bce69fc3518687b0b170c310d186656819fd9016d11b8eba2c325'), ('qualification.child.diagnostic.json', 5837, '78d6ffc0bed848a2c746da7d43c5fd35d42d1185bfeaa50dabe636e690e6ef26'), ('qualification.child.exit.json', 2029, 'a5a4077e52c92ad69f4d5f83150e89ce430a6323e47d13ea047aac336c7dab60'), ('qualification.child.intent.json', 1175, 'e9a06ff97b2936644d8d29dae67a3f5acce24a22a5a330308c6ca7be1a7ac94e'), ('qualification.child.launch.json', 1222, 'db481d9e418cbecd1c99069fd62b72e248653fb234414f6f8aa1d24392e679a7'), ('qualification.outer.exit.json', 6056, 'c26b4d9f3f88ced47c57a8f36e921244f0336e0515d8b56a8bfa37a509d85a15'), ('qualification.outer.intent.json', 1925, '8ba75d948f8298c351f59bd858e0ad7024bded4a8d9cc6d489926f74fb150353'), ('qualification.outer.launch.json', 1656, 'ece2a1755ccaf4f7e254316da88cff2b139339f4b555f32f8b36291f2f204984'), ('qualification.outer.stderr.bin', 0, 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'), ('qualification.parent.receipt.json', 8029, '82b9639aa9dfcfc36f4af83380c02c9e41131d3c779b40ed7d47aeba86453465'), ('qualification.parent.started.json', 1567, 'f90f36f6bff9077ae1a74e87f91143feeadf5f5c2f61429b0f09396dc7b4730c'), ('resource.authorization.json', 5058, '67e3da5dfdaf98c5ac9202efc8624d2f7814e988a272c5941c7c0b751bd5481e'))
R01_SOURCES=({'path': '/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_successor_controller_20261211/scripts/continue_gefs_successor_metadata.py', 'bytes': 76861, 'sha256': 'f7df7577e1345834743b01f8ec658bb792c9ed2dfb15123bbe3740bc554177ec'}, {'path': '/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_successor_resources_20261211/scripts/gefs_successor_resources.py', 'bytes': 21287, 'sha256': '8943e305872bac085aaebc2160e52f97cd87b14d4bca325c3211716bf48da15e'}, {'path': '/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_successor_resources_20261211/scripts/gefs_successor_inventory.py', 'bytes': 40706, 'sha256': '67625483e51ba3fb8cc2a91d5231714b7bddd3bafeead3d3d1856233afbca711'}, {'path': '/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_postclosure_review_20261211/scripts/supervise_gefs_successor_parent.py', 'bytes': 10175, 'sha256': '734732c905318d4411fa86ccb65c9d4dfa080064b066e5c5a0672b588711f488'})
R01_PROCESSES=((2087393,1937061710),(2087719,1937067299),(2088182,1937072792))
INVENTORY=Path(__file__).with_name('gefs_successor_inventory.py').resolve()
CONTROLLER=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_metadata_capacity_controller_20261211/scripts/continue_gefs_successor_metadata.py')
HANDOFF=ROOT/'monitor/bounded_metadata_r02/closed_metadata_handoff.json'
ACCEPTANCE=ROOT/'monitor/bounded_metadata_r02/bounded_metadata_clock.acceptance.json'
OLD_AUTHORITY=ROOT/'resource.authorization.json'
KIND='gefs_separate_successor_resource_authority_v1'
FLAGS=dict(full_history_acquisition_authorized=False,fitting_authorized=False,
    source_adoption_inferred=False,native_GRIB_GETs=0,model_fits_started=0,
    old_authorities_mutated=False,original_campaign_allowances_renewed=False,
    metadata_HTTP_authorized_by_resource_authority=False)
_OLD=None
_CONTROLLERS={}


def need(ok,message):
    if not ok:raise ValueError(message)


def now():return datetime.now(timezone.utc)


def canonical(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def _stamp(row):
    return row.st_dev,row.st_ino,row.st_size,row.st_mode,row.st_nlink,row.st_mtime_ns,row.st_ctime_ns


def identity(path,maximum=256*MIB):
    """Hash bounded evidence in 1 MiB chunks, including the large old ledger."""
    path=Path(path)
    need(path.is_absolute() and path==path.resolve() and not path.is_symlink(),'Canonical evidence required')
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=maximum,
        'Bounded unaliased regular evidence required')
    total=0;digest=hashlib.sha256();fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as stream:
        need(_stamp(os.fstat(stream.fileno()))==_stamp(before),'Evidence replaced before read')
        while True:
            raw=stream.read(min(MIB,maximum-total+1))
            if not raw:break
            total+=len(raw);need(total<=maximum,'Evidence exceeds bound');digest.update(raw)
        after=os.fstat(stream.fileno())
    need(_stamp(before)==_stamp(after)==_stamp(path.lstat()) and total==before.st_size,'Evidence changed during hash')
    return dict(path=str(path),bytes=total,sha256=digest.hexdigest())


def checked(ref):
    need(type(ref) is dict and set(ref)=={'path','bytes','sha256'} and type(ref['bytes']) is int,
        'Exact evidence reference required')
    need(identity(ref['path'])==ref,'Bound evidence changed')
    return Path(ref['path'])


def _json(path,maximum=2*MIB):
    path=Path(path);ref=identity(path,maximum)
    with path.open('rb') as stream:raw=stream.read(maximum+1)
    need(len(raw)<=maximum and len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256']
        and identity(path,maximum)==ref,'JSON changed during bounded read')
    def pairs(rows):
        result={}
        for key,value in rows:
            need(key not in result,'Duplicate JSON key');result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:need(False,'Finite JSON required'))


def frozen():
    global _OLD
    checked(OLD_SOURCE)
    if _OLD is None:
        spec=importlib.util.spec_from_file_location('_successor_frozen_pure_resources',OLD_SOURCE['path'])
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        need(module.ROOT==ROOT and module.AUTHORITY==OLD_AUTHORITY and module.EXPIRES==OLD_EXPIRES,
            'Exact unchanged predecessor root and expiry required')
        need(module.ALLOCATIONS==dict(control=4*MIB,indices=24*MIB,monitor=4*MIB)
            and module.CANDIDATE_LIMIT==4*1024**3 and module.CAMPAIGN_LIMIT==40*1024**3
            and module.MINIMUM_FREE==30*1024**3,'Unchanged original caps required')
        _OLD=module
    checked(OLD_SOURCE)
    return _OLD


def _source_refs():
    return dict(resources=identity(Path(__file__).resolve()),inventory=identity(INVENTORY),controller=identity(CONTROLLER))


def controller_module():
    ref=identity(CONTROLLER);key=(ref['path'],ref['sha256'])
    if key not in _CONTROLLERS:
        spec=importlib.util.spec_from_file_location('_capacity_controller_history',CONTROLLER)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);_CONTROLLERS[key]=module
    return _CONTROLLERS[key]


def _closed_pid(pid,ticks):
    try:fields=(Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()
    except FileNotFoundError:return True
    return int(fields[19])!=ticks or fields[0] in ('Z','X')


def failed_r01_qualification():
    """Exact closed failure history; no namespace or clock is reused as a grant.

    Only the retired r01 namespace/output names are inspected. This remains
    valid after a separately permitted r02 ledger appears. The fixed complete
    stderr and source identity prove failure in the default constructor before
    the offline fixture or any production path could run.
    """
    refs=[dict(path=str(R01_CONTROL/name),bytes=size,sha256=sha)
        for name,size,sha in R01_CONTROL_ROWS]
    need(R01_CONTROL==R01_CONTROL.resolve() and not R01_CONTROL.is_symlink()
        and {path.name for path in R01_CONTROL.iterdir()}=={name for name,_,_ in R01_CONTROL_ROWS},
        'Retired r01 namespace changed or was relaunched')
    for ref in [*refs,*R01_SOURCES,R01_ROOT_PLAN_REF]:checked(ref)
    values={Path(ref['path']).name:_json(ref['path'],128*1024) for ref in refs if ref['path'].endswith('.json')}
    plan=values['plan.json'];authority=values['qualification.authority.json']
    launch=values['qualification.child.launch.json'];exit_value=values['qualification.child.exit.json']
    diagnostic=values['qualification.child.diagnostic.json'];outer=values['qualification.outer.exit.json']
    parent=values['qualification.parent.receipt.json'];parent=parent.get('detail',parent)
    need(plan['source']==R01_SOURCES[0] and plan['sources']['resources']==R01_SOURCES[1]
        and plan['sources']['inventory']==R01_SOURCES[2] and authority['mode']=='qualification'
        and authority['qualification'] is None,'Frozen r01 source or qualification scope changed')
    need(exit_value['child']==launch and exit_value['exit_code']==1 and type(exit_value['exit_code']) is int
        and exit_value['stop_reason'] is None and exit_value['qualification_only'] is True
        and diagnostic['child']==launch and diagnostic['exit_code']==1,'Exact failed r01 child exit required')
    raw=base64.b64decode(diagnostic['stderr_base64'],validate=True)
    need(diagnostic['stderr_truncated'] is False and type(diagnostic['stderr_observed_bytes']) is int
        and diagnostic['stderr_observed_bytes']==diagnostic['stderr_retained_bytes']==len(raw)==1480
        and hashlib.sha256(raw).hexdigest()==diagnostic['stderr_retained_sha256']
        and raw.endswith(b"AttributeError: 'Helper' object has no attribute 'usage'\n")
        and b'line 548, in __init__' in raw,'Complete original missing-usage stderr must be preserved')
    need(parent['status']=='HOLD_INDEPENDENT_REVIEW' and parent['completed_batch_numbers']==[]
        and parent['child_failure_diagnostic']['diagnostic']==next(ref for ref in refs
            if ref['path'].endswith('/qualification.child.diagnostic.json'))
        and outer['status']=='HOLD_PARENT_FAILURE' and outer['exit_code']==2
        and outer['parent']==values['qualification.outer.launch.json'],
        'Original parent/outer HOLD and failure linkage must remain intact')
    observed=(values['qualification.outer.intent.json']['process'],
        values['qualification.parent.started.json']['process'],launch)
    need(tuple((row['pid'],row['start_ticks']) for row in observed)==R01_PROCESSES
        and all(_closed_pid(pid,ticks) for pid,ticks in R01_PROCESSES),'All retired r01 process identities must be closed')
    meta=BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
    need(not any((meta/('run=successor_metadata_r01_batch%02d'%number)).exists() for number in range(1,8)),
        'Failed r01 qualification must have no production output or ledger')
    # Recheck every fixed byte after parsed claims and live process observations.
    for ref in [*refs,*R01_SOURCES,R01_ROOT_PLAN_REF]:checked(ref)
    return dict(kind='gefs_preserved_r01_pre_fixture_qualification_failure_v1',controls=refs,
        sources=list(R01_SOURCES),root_plan=R01_ROOT_PLAN_REF,closed_processes=[dict(pid=pid,start_ticks=ticks,closed=True)
            for pid,ticks in R01_PROCESSES],status='HOLD_PRESERVED_NOT_RETRIED',
        failed_qualification_children=1,HTTP_requests=0,fixture_started=False,production_started=False,
        original_stderr_complete=True,old_allowances_reset=False)


def _historical(old):
    authority=_json(OLD_AUTHORITY,16384)
    need(all(type(authority.get(key)) is type(value) and authority.get(key)==value
        for key,value in old.expected_fields().items()),'Historical resource contract changed')
    checked(authority['plan'])
    return identity(OLD_AUTHORITY)


def _scope_fields(plan,plan_ref):
    """Fresh bindings for either a proposed or already persisted compact plan."""
    old=frozen();sources=_source_refs()
    failed=failed_r01_qualification()
    need(plan['prior_failed_qualification']==failed,'Exact preserved failed r01 qualification required')
    closed_r02=controller_module().closed_r02_qualification()
    need(plan['prior_closed_r02_qualification']==closed_r02,'Exact preserved closed r02 qualification required')
    for ref in (DEFAULT_REFERENCE,HANDOFF_SOURCE,ACCEPTANCE_SOURCE,ROOT_PLAN_REF,CAPACITY_BASELINE_REF):checked(ref)
    need(plan['root_plan']==ROOT_PLAN_REF,'Exact prospective root plan required')
    need(all(plan['sources'][key]==ref for key,ref in sources.items()),'New physical controller/resource sources differ')
    need(plan['handoff']==identity(HANDOFF,128*1024),'Fixed accepted handoff differs')
    handoff=_json(HANDOFF,128*1024)
    need(handoff['kind']=='gefs_closed_metadata_handoff_v1' and handoff['source']==HANDOFF_SOURCE
        and handoff['status']=='PREPARED_NOT_AUTHORIZED'
        and handoff['total_verified_parents']==137 and type(handoff['total_verified_parents']) is int
        and handoff['remaining']['remaining_parents']==823
        and handoff['remaining']['remaining_queries']==1642,'Exact accepted remainder required')
    need(handoff['acceptance']==identity(ACCEPTANCE,2*MIB),'Fixed acceptance differs')
    cert=_json(ACCEPTANCE)
    need(cert['status']=='ACCEPTED_UNDER_ORIGINAL_PRODUCTION_GRANT' and cert['source']==ACCEPTANCE_SOURCE
        and cert['cumulative_metadata_queries']==254 and type(cert['cumulative_metadata_queries']) is int
        and cert['remaining_missing_queries']==1642,'Complete historical spending must be preserved')
    need(handoff['inherited_costs']['attempts']==254
        and handoff['attempts_after_all_first_pass_queries']==1896
        and type(handoff['discretionary_retry_capacity']) is int and handoff['discretionary_retry_capacity']==0,
        'Exact lifetime request capacity required')
    costs=handoff['inherited_costs']
    need(all(type(costs.get(key)) is int and costs[key]>=0
        for key in ('attempts','body','header','uncertain_body','uncertain_header'))
        and costs['uncertain_body']==costs['uncertain_header']==0
        and costs['body']<=128*MIB and costs['header']<=32*MIB,'Complete settled byte obligations required')
    return dict(kind=KIND,runtime=str(ROOT),control=str(CONTROL),source=sources['resources'],
        inventory=sources['inventory'],controller=sources['controller'],plan=plan_ref,root_plan=ROOT_PLAN_REF,
        closed_capacity_baseline=CAPACITY_BASELINE_REF,
        predecessor_source=OLD_SOURCE,predecessor_authority=_historical(old),
        predecessor_expiry_utc=OLD_EXPIRES,default_inventory_reference=DEFAULT_REFERENCE,
        accepted_handoff=plan['handoff'],acceptance=handoff['acceptance'],prior_failed_qualification_sha256=hashlib.sha256(canonical(failed)).hexdigest(),
        prior_closed_r02_qualification_sha256=hashlib.sha256(canonical(closed_r02)).hexdigest(),
        allocations=old.ALLOCATIONS,total_retained_bytes=sum(old.ALLOCATIONS.values()),
        aggregate_ancillary_limit=256*MIB,prior_ancillary_limit=64*MIB,prospective_ancillary_limit=88*MIB,
        additional_ancillary_allocation=24*MIB,review_utc=REVIEW,expires_utc=EXPIRES,
        minimum_free_bytes=old.MINIMUM_FREE,unchanged_campaign_limit=old.CAMPAIGN_LIMIT,
        unchanged_candidate_limit=old.CANDIDATE_LIMIT,scratch_reservation_bytes=old.SCRATCH,
        packet_lock_path=str(old.LOCK_PATH),packet_lock_wait_seconds=old.LOCK_TIMEOUT,
        quota_scope='Explicit24MiB ancillary supplement for metadata only; every predecessor byte remains counted; no counter reset',
        evidence_cache_scope='One owned packet-lock transaction; no cross-transaction evidence cache',
        previous_metadata_attempts=254,remaining_first_pass_queries=1642,
        previous_metadata_body_bytes=costs['body'],previous_metadata_header_bytes=costs['header'],
        cumulative_metadata_body_limit=128*MIB,cumulative_metadata_header_limit=32*MIB,
        cumulative_metadata_attempt_limit=1896,discretionary_retry_capacity=0,
        cumulative_metadata_retained_limit=24*MIB,
        maximum_successor_qualification_children=1,maximum_successor_production_children=7,
        maximum_successor_children=8,prior_successor_qualification_children=2,total_successor_lineage_ceiling=10,
        inherited_bounded_children=3,lineage_child_ceiling=13,
        old_clocks_retained_as_history=True,old_live_admission_called_by_successor=False,**FLAGS)


def expected_fields(plan_ref):
    """Fresh bindings and caps only; does not execute predecessor admission."""
    need(Path(plan_ref['path'])==CONTROL/'plan.json','Only the fixed successor plan is permitted')
    return _scope_fields(_json(checked(plan_ref)),plan_ref)


def bootstrap_plan(plan):
    """Publish only the first compact plan, under the original live contract."""
    path=CONTROL/'plan.json'
    need(not path.exists() and not AUTHORITY.exists(),'Fresh successor plan must precede its authority')
    raw=canonical(plan);need(len(raw)<=128*1024,'Compact first successor plan required')
    ref=dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    binding=_scope_fields(plan,ref)
    def protocol():
        need(plan['kind']=='gefs_certificate_aware_successor_plan_v1'
            and plan['source']==plan['sources']['controller'] and plan['runtime']==str(CONTROL)
            and plan['review_utc']==REVIEW and plan['expires_utc']==EXPIRES,
            'Exact prospective controller plan and clocks required')
        for key,limit in dict(maximum_production_children=7,maximum_qualification_children=1,maximum_total_children=8).items():
            need(type(plan.get(key)) is int and plan[key]==limit,'Exact prospective child ceilings required')
        need(plan['caps']==dict(attempts=1896,body=128*MIB,header=32*MIB,retained=24*MIB,monitor=4*MIB,
            ancillary=88*MIB,aggregate_ancillary=256*MIB,supplement=24*MIB)
            and plan['retries_authorized'] is False and plan['qualification_grants_production'] is False,
            'Original lifetime caps and separate qualification grant required')
        need(now()<datetime.fromisoformat(OLD_EXPIRES),'Original bootstrap publication authority expired')
    protocol();old=frozen()
    with old.packet_lock():
        target=old.target(path,'monitor');old.guard(len(raw),packet='monitor')
        protocol()
        need(canonical(plan)==raw and _scope_fields(plan,ref)==binding,
            'First-plan source, root plan, handoff or content changed during guard')
        target.parent.mkdir(parents=True,exist_ok=True)
        need(now()<datetime.fromisoformat(OLD_EXPIRES),'Original expiry passed before first-plan publication')
        with target.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        need(identity(target)==ref,'Published first plan differs from counted bytes')
    return ref


def prepare_authority(plan_ref):
    value=expected_fields(plan_ref);created=now()
    need(created<datetime.fromisoformat(OLD_EXPIRES),'Counted bootstrap must precede predecessor expiry')
    need(created<datetime.fromisoformat(REVIEW),'Prospective review already passed')
    return dict(value,created_utc=created.isoformat(),
        bootstrap='Published once under the original still-live resource guard; new finite authority thereafter')


def admit(plan_ref):
    """The sole bootstrap path; no circular new-authority admission is used."""
    need(not AUTHORITY.exists(),'Fresh successor resource authority required')
    value=prepare_authority(plan_ref)
    raw=canonical(value);need(len(raw)<=16384,'Compact successor authority required')
    # Use the actual predecessor transaction and unchanged reservation math,
    # then freshly verify the publication clock/lineage after its slow scan.
    # Calling its original context manager is not a patch of its global state.
    old=frozen()
    with old.packet_lock():
        target=old.target(AUTHORITY,'monitor');old.guard(len(raw),packet='monitor')
        expected=expected_fields(plan_ref)
        need(all(type(value.get(key)) is type(item) and value.get(key)==item
            for key,item in expected.items()),'Bootstrap source, authority or plan changed during guard')
        need(now()<datetime.fromisoformat(OLD_EXPIRES),'Predecessor expiry passed during bootstrap guard')
        target.parent.mkdir(parents=True,exist_ok=True)
        need(now()<datetime.fromisoformat(OLD_EXPIRES),'Predecessor expiry passed before bootstrap publication')
        with target.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        result=identity(target)
    make_helper().validate_authority(_json(AUTHORITY,16384),now())
    return result


def capacity_decide(helper,prior,current,incoming=0,packet='control'):
    helper.integer(incoming)
    need(packet in helper.ALLOCATIONS and set(current['packets'])==set(helper.ALLOCATIONS),'Exact packet required')
    need(prior['status']=='HISTORICAL_SCOPES_AND_NEW_ALLOCATION_VERIFIED'
        and prior['aggregate_ancillary_limit']==224*helper.MIB and prior['unchanged_candidate_limit']==helper.CANDIDATE_LIMIT,
        'Exact historical allocation required')
    need(all(helper.integer(v)<=helper.ALLOCATIONS[k] for k,v in current['packets'].items())
        and current['charged_bytes']==sum(current['packets'].values()),'Existing packet cap exceeded')
    exposure=0 if incoming==0 else ((incoming+4095)//4096)*4096+helper.DIRECTORY_ALLOWANCE
    need(current['packets'][packet]+exposure<=helper.ALLOCATIONS[packet],'Incoming packet cap exceeded')
    need(prior['campaign_occupancy_measured'] is False and prior['campaign_credit_bytes']==0
        and prior['full_campaign_reservation_preserved'] is True
        and prior['unchanged_campaign_limit']==helper.CAMPAIGN_LIMIT,'Full unmeasured campaign reservation required')
    extra=sum(helper.ALLOCATIONS.values());projected=helper.integer(prior['projected_candidate_upper_bound'])+extra
    need(projected<=helper.CANDIDATE_LIMIT,'Combined candidate projection exceeds cap')
    candidate=prior['candidate'];need(helper.integer(candidate['logical_bytes'])<=helper.CANDIDATE_LIMIT,'Logical candidate cap exceeded')
    physical=helper.integer(current['allocated_bytes'])
    need(physical<=current['charged_bytes'],'Physical allocation exceeds quota charge')
    components=dict(untouched_free_reserve_bytes=helper.MINIMUM_FREE,unused_campaign_capacity_bytes=helper.CAMPAIGN_LIMIT,
        unused_candidate_capacity_bytes=helper.CANDIDATE_LIMIT-helper.credit(candidate),scratch_bytes=helper.SCRATCH,
        remaining_ancillary_bytes=helper.integer(prior['remaining_ancillary_bytes'])+extra-min(physical,extra),
        incoming_physical_reservation_bytes=exposure)
    required=sum(components.values())
    need(helper.integer(prior['free_bytes'])>=required,'Dynamic unused-capacity free-space reserve does not fit')
    return dict(status='ALLOW',packet=packet,incoming=incoming,usage=current,aggregate_ancillary_limit=256*helper.MIB,
        additional_limit=extra,projected_candidate_upper_bound=projected,unchanged_candidate_limit=helper.CANDIDATE_LIMIT,
        free_required=required,free_bytes=prior['free_bytes'],dynamic_physical_reservation=components,
        policy_kind='explicit_metadata_ancillary_supplement_v1',campaign_occupancy_measured=False,campaign_credit_bytes=0,
        full_campaign_reservation_preserved=True,HTTP_and_other_logical_limits_preserved=True,old_ancillary_limit=64*helper.MIB,new_ancillary_limit=88*helper.MIB,additional_ancillary_allocation=24*helper.MIB,
        old_clocks_changed=False,old_authorities_renewed=False,snapshot_policy_decisions=prior['capacity_policy'],**FLAGS)



class Helper:
    """Own prospective authority/transaction; forward only named pure operations."""
    _PURE=('integer','read_bound','checked','measure','credit','dedup_roots','combined_usage',
        'packet_usage','validate_ancestor')
    _CONSTANTS=('BASE','ROOT','MIB','GIB','ALLOCATIONS','MINIMUM_FREE','CAMPAIGN_LIMIT',
        'CANDIDATE_LIMIT','SCRATCH','DIRECTORY_ALLOWANCE','LOCK_TIMEOUT','LOCK_PATH',
        'CAMPAIGN','CAMPAIGN_CONFIG','FROZEN','FROZEN_SHA','OLD_AUTH','OLD_AUTH_SHA','_FROZEN')

    def __init__(self,old=None):
        self._old=frozen() if old is None else old
        for name in self._PURE+self._CONSTANTS:setattr(self,name,getattr(self._old,name))
        self.ALLOCATIONS=dict(self._old.ALLOCATIONS)
        self.identity=identity;self.shutil=shutil
        self.AUTHORITY=AUTHORITY;self.CONTROL=CONTROL;self.EXPIRES=EXPIRES;self.REVIEW=REVIEW
        self.METADATA_EXECUTION_QUALIFIED=False
        self._TRANSACTION=None

    def validate_authority(self,authority,at):
        expected=expected_fields(authority['plan'])
        need(all(type(authority.get(key)) is type(value) and authority.get(key)==value
            for key,value in expected.items()),'Successor resource source, lineage, limits or scope changed')
        created=datetime.fromisoformat(authority['created_utc'])
        need(created.tzinfo is not None and created.utcoffset().total_seconds()==0
            and created<datetime.fromisoformat(OLD_EXPIRES) and created<=at,
            'Actual, non-predated bootstrap publication time required')
        need(at.tzinfo is not None and at.utcoffset().total_seconds()==0
            and at<datetime.fromisoformat(self.EXPIRES),'New prospective resource authority expired')

    @contextmanager
    def packet_lock(self):
        need(self._TRANSACTION is None,'Successor packet lock is not reentrant')
        path=self.LOCK_PATH
        need(path.is_absolute() and path==path.resolve() and not path.is_symlink()
            and path.is_file() and path.stat().st_nlink==1,'Canonical existing packet lock required')
        with path.open('r+b') as stream:
            deadline=time.monotonic()+self.LOCK_TIMEOUT
            while True:
                try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB);break
                except BlockingIOError:
                    remaining=deadline-time.monotonic();need(remaining>0,'Finite successor packet-lock wait reached')
                    time.sleep(min(0.05,remaining))
            try:
                current=os.fstat(stream.fileno());observed=path.stat()
                need((current.st_dev,current.st_ino)==(observed.st_dev,observed.st_ino),'Packet lock replaced')
                self._TRANSACTION=dict(pid=os.getpid(),fd=stream.fileno(),
                    lock_identity=(current.st_dev,current.st_ino),evidence=None)
                yield
            finally:self._TRANSACTION=None;fcntl.flock(stream,fcntl.LOCK_UN)

    def _capacity_inventory(self):
        ref=identity(INVENTORY)
        expected=_json(self.AUTHORITY,16384)['inventory']
        need(ref==expected,'Prospective inventory policy changed')
        key=(ref['path'],ref['sha256'])
        if not hasattr(self,'_inventory_modules'):self._inventory_modules={}
        if key not in self._inventory_modules:
            spec=importlib.util.spec_from_file_location('_capacity_explicit_inventory',INVENTORY)
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
            self._inventory_modules[key]=module
        return self._inventory_modules[key]

    def decide(self,prior,current,incoming=0,packet='control'):
        report=capacity_decide(self,prior,current,incoming,packet)
        self._last_capacity_report=report
        return report

    def capacity_summary(self):
        report=getattr(self,'_last_capacity_report',None)
        need(report is not None,'Actual capacity admission must precede its summary')
        return dict(old_ancillary_limit=64*MIB,new_ancillary_limit=88*MIB,supplement=24*MIB,
            aggregate_ancillary_limit=256*MIB,free_required=report['free_required'],free_bytes=report['free_bytes'],
            physical_reservation_components=report['dynamic_physical_reservation'],
            old_and_new_snapshot_verdicts=report['snapshot_policy_decisions'],all_old_bytes_remain_counted=True)

    def usage(self):
        return self.packet_usage(self.ROOT,self.ALLOCATIONS)

    def preflight(self,incoming=0,*,packet='control'):
        need(self._TRANSACTION is not None and self._TRANSACTION['pid']==os.getpid(),'Owned new packet transaction required')
        row=os.fstat(self._TRANSACTION['fd']);current=self.LOCK_PATH.stat()
        need((row.st_dev,row.st_ino)==self._TRANSACTION['lock_identity']==(current.st_dev,current.st_ino),'Packet transaction changed')
        if self._TRANSACTION['evidence'] is None:self._TRANSACTION['evidence']=self._capacity_inventory().unowned_evidence(self)
        prior=self._TRANSACTION['evidence']
        for ref in prior.get('immutable_bindings',[]):checked(ref)
        return self.decide(dict(prior,free_bytes=shutil.disk_usage(self.BASE).free),
            self.packet_usage(self.ROOT,self.ALLOCATIONS),incoming,packet)

    def guard(self,incoming=0,*,packet='control'):
        self.validate_authority(_json(self.AUTHORITY,16384),now())
        if self._TRANSACTION is None:
            with self.packet_lock():return self.guard(incoming,packet=packet)
        report=self.preflight(incoming,packet=packet)
        self.validate_authority(_json(self.AUTHORITY,16384),now())
        return report

    def target(self,path,packet):
        path=Path(path)
        need(packet=='monitor' and path.is_absolute() and path==path.resolve() and not path.is_symlink()
            and CONTROL in path.parents and len(path.relative_to(CONTROL).parts)<=8,
            'Successor compact outputs confined to its counted monitor namespace')
        return path

    def save(self,path,value,*,packet='monitor',immutable=True):
        if self._TRANSACTION is None:
            with self.packet_lock():return self.save(path,value,packet=packet,immutable=immutable)
        path=self.target(path,packet);raw=canonical(value)
        need(len(raw)<=128*1024,'Compact successor control required');self.guard(len(raw),packet=packet)
        # The historical proof and physical scans may be slow. The publication
        # must still have its own unchanged authority and unexpired clock now.
        self.validate_authority(_json(self.AUTHORITY,16384),now())
        path.parent.mkdir(parents=True,exist_ok=True)
        if immutable:
            with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        else:
            fd,name=tempfile.mkstemp(prefix='.'+path.name+'.',dir=path.parent)
            try:
                with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
                os.replace(name,path)
            finally:
                if os.path.exists(name):os.unlink(name)
        return identity(path)

    def cleanup_save(self,path,value,*,packet='monitor'):
        if self._TRANSACTION is None:
            with self.packet_lock():return self.cleanup_save(path,value,packet=packet)
        path=self.target(path,packet);authority=_json(self.AUTHORITY,16384)
        expected=expected_fields(authority['plan'])
        need(all(type(authority.get(k)) is type(v) and authority.get(k)==v for k,v in expected.items()),
            'Cleanup source or ancestry changed')
        report=dict(kind='gefs_preallocated_successor_cleanup_v1',status='HOLD',
            new_work_authorized=False,scientific_HTTP_requests=0,detail=value,**FLAGS)
        raw=canonical(report);need(path.parent.is_dir(),'Preallocated cleanup parent required')
        current=self.packet_usage(self.ROOT,self.ALLOCATIONS)
        need(len(raw)<=32768 and current['packets'][packet]+((len(raw)+4095)//4096)*4096<=self.ALLOCATIONS[packet],
            'Preallocated cleanup allowance exceeded')
        with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        return identity(path)


def make_helper():return Helper()


def storage_envelope(legacy_ancillary,outer_ancillary,metadata,monitor,candidate):
    """Price the entire remaining logical quota; measurements need not recur."""
    need(all(type(value) is int and value>=0 for value in
        (legacy_ancillary,outer_ancillary,metadata,monitor,candidate)),'Typed full-scope storage measurements required')
    need(metadata<=24*MIB and monitor<=4*MIB and metadata<=min(legacy_ancillary,outer_ancillary),
        'Original metadata/monitor caps and nested membership remain binding')
    pending=655360
    return dict(pending_logical_bytes=pending,
        nonmetadata_legacy_bytes=legacy_ancillary-metadata,nonmetadata_outer_bytes=outer_ancillary-metadata,
        worst_case_inner_ancillary_bytes=legacy_ancillary-metadata+24*MIB+pending,
        worst_case_outer_ancillary_bytes=outer_ancillary-metadata+24*MIB+pending,
        worst_case_candidate_bytes=candidate+(24*MIB-metadata)+(4*MIB-monitor)+pending,
        metadata_remaining_bytes=24*MIB-metadata,monitor_remaining_bytes=4*MIB-monitor)


def prepare_storage_assessment(plan_ref,qualification_ref):
    """One fresh complete-scope assessment after the new offline child closes."""
    plan=_json(checked(plan_ref));controller=controller_module()
    controller.qualification_proof(plan,qualification_ref,require_parent_closed=True)
    helper=make_helper();report=helper.guard(0,packet='monitor');engine=helper._capacity_inventory()
    manifest=helper.checked(plan['resource_manifest']);consumer=helper.checked(plan['consumer_authorization'])
    base=helper.checked(plan['old_authority'])
    additions=sorted(set(base['additional_preparation_roots']+[str(ROOT),str(BASE/'gefs_503_index_recovery_20261210_r01'),
        str(BASE/'terminal_reconciliation_20261210_r01')]))
    profile=dict(runtime=manifest['runtime'],output_root=str(controller.output_path(1)),
        additional_retention_roots=additions,additional_ancillary_roots=additions,
        additional_summary_roots=[],maximum_output_bytes=24*MIB)
    outer,usage=engine._outer_decide(helper,profile,manifest,consumer,report,0)
    policy=report['snapshot_policy_decisions'];monitor=helper.usage()['details']['monitor']['logical_bytes']
    measured=dict(legacy_ancillary=policy['measured_ancillary_logical_bytes'],
        outer_ancillary=usage['outer_ancillary']['logical_bytes'],metadata=usage['metadata']['logical_bytes'],
        monitor=monitor,candidate=usage['outer_candidate']['logical_bytes'])
    envelope=storage_envelope(**measured)
    need(envelope['worst_case_inner_ancillary_bytes']<=88*MIB
        and envelope['worst_case_outer_ancillary_bytes']<=88*MIB
        and envelope['worst_case_candidate_bytes']<=helper.CANDIDATE_LIMIT,
        'Complete remaining storage scope does not fit prospective limits')
    value=dict(kind='gefs_complete_remaining_storage_assessment_v1',status='PASS_TOTAL_REMAINING_STORAGE_RESERVED',
        source=identity(Path(__file__).resolve()),plan=plan_ref,qualification=qualification_ref,
        root_plan=ROOT_PLAN_REF,resource_authority=identity(AUTHORITY),created_utc=now().isoformat(),
        measured=measured,envelope=envelope,closed_baseline=engine.CLOSED_BASELINE_REF,
        capacity_policy=helper.capacity_summary(),new_free_bytes=outer['free_bytes'],
        new_free_required=outer['free_required'],physical_policy='Full unused88MiB+136MiB+32MiB=256MiB reservation; no campaign credit',
        metadata_limit=24*MIB,monitor_limit=4*MIB,ancillary_limit=88*MIB,candidate_limit=4*1024**3,
        campaign_reservation=40*1024**3,untouched_free_reserve=30*1024**3,
        supplement=24*MIB,previous_metadata_attempts=254,remaining_queries=1642,attempt_limit=1896,
        runtime_writes=0,HTTP_requests=0,grants_provider_access=False)
    need(len(canonical(value))<=128*1024,'Compact whole-scope assessment required')
    return value


def validate_storage_assessment(ref,plan_ref,qualification_ref):
    """Cheap immutable certificate checks; live scans remain in each guard."""
    need(ref['path']==str(CONTROL/'storage.assessment.json'),'Exact counted storage assessment required')
    value=_json(checked(ref),128*1024);plan=_json(checked(plan_ref));qualified=_json(checked(qualification_ref))
    need(value['kind']=='gefs_complete_remaining_storage_assessment_v1'
        and value['status']=='PASS_TOTAL_REMAINING_STORAGE_RESERVED'
        and value['source']==plan['sources']['resources']==identity(Path(__file__).resolve())
        and value['plan']==plan_ref and value['qualification']==qualification_ref
        and value['root_plan']==ROOT_PLAN_REF and value['resource_authority']==identity(AUTHORITY),
        'Source-bound whole-scope assessment differs')
    expected=storage_envelope(**value['measured'])
    initial=qualified['resource_checks']['initial_capacity_usage'];measured=value['measured']
    initial_logical={key:initial[key]['logical_bytes'] for key in
        ('legacy_ancillary','outer_ancillary','metadata','monitor','candidate')}
    need(all(type(amount) is int and amount>=0 for amount in initial_logical.values()),
        'Typed actual qualified initial storage required')
    need(measured['legacy_ancillary']-measured['metadata']==initial_logical['legacy_ancillary']-initial_logical['metadata']
        and measured['outer_ancillary']-measured['metadata']==initial_logical['outer_ancillary']-initial_logical['metadata']
        and measured['candidate']-measured['metadata']-measured['monitor']==
            initial_logical['candidate']-initial_logical['metadata']-initial_logical['monitor'],
        'Whole-scope measurements differ from qualified closed nonmetadata/nonmonitor invariants')
    need(canonical(value['envelope'])==canonical(expected) and expected['worst_case_inner_ancillary_bytes']<=88*MIB
        and expected['worst_case_outer_ancillary_bytes']<=88*MIB
        and expected['worst_case_candidate_bytes']<=4*1024**3,'Whole-scope storage arithmetic differs')
    for key,limit in dict(metadata_limit=24*MIB,monitor_limit=4*MIB,ancillary_limit=88*MIB,
        candidate_limit=4*1024**3,campaign_reservation=40*1024**3,untouched_free_reserve=30*1024**3,
        supplement=24*MIB,previous_metadata_attempts=254,remaining_queries=1642,attempt_limit=1896,
        runtime_writes=0,HTTP_requests=0).items():
        need(type(value.get(key)) is int and value[key]==limit,'Original or prospective storage limits changed')
    policy=value['capacity_policy'];components=policy['physical_reservation_components']
    for key,limit in dict(old_ancillary_limit=64*MIB,new_ancillary_limit=88*MIB,supplement=24*MIB,
        aggregate_ancillary_limit=256*MIB).items():
        need(type(policy.get(key)) is int and policy[key]==limit,'Capacity-policy amount changed')
    need(set(components)=={'untouched_free_reserve_bytes','unused_campaign_capacity_bytes',
        'unused_candidate_capacity_bytes','scratch_bytes','remaining_ancillary_bytes','incoming_physical_reservation_bytes'}
        and all(type(amount) is int and amount>=0 for amount in components.values()),'Exact physical reservation components required')
    need(components['untouched_free_reserve_bytes']==30*1024**3
        and components['unused_campaign_capacity_bytes']==40*1024**3 and components['scratch_bytes']==320*MIB
        and components['incoming_physical_reservation_bytes']==0
        and components['unused_candidate_capacity_bytes']<=4*1024**3
        and components['remaining_ancillary_bytes']<=256*MIB,'Original full physical obligations changed')
    need(type(value['new_free_required']) is int and type(value['new_free_bytes']) is int
        and value['new_free_required']==sum(components.values())==policy['free_required']
        and type(policy['free_bytes']) is int and policy['free_bytes']>=policy['free_required']
        and value['new_free_bytes']>=value['new_free_required'] and value['grants_provider_access'] is False,
        'Original full physical-free obligations must have passed')
    need(policy['all_old_bytes_remain_counted'] is True
        and policy['old_and_new_snapshot_verdicts']['old_measurements_or_limits_rewritten'] is False
        and policy['old_and_new_snapshot_verdicts']['closed_baseline']==value['closed_baseline']==CAPACITY_BASELINE_REF,
        'Old measurements and source-bound closed baseline must remain intact')
    checked(value['closed_baseline']);checked(ROOT_PLAN_REF)
    need(now()<datetime.fromisoformat(EXPIRES),'Prospective storage certificate expired')
    return value
