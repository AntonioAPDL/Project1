#!/usr/bin/env python3
"""Memory-efficient recovery of an unspent, prospectively authorized metadata sample.

A new exact authority permits offline real-guard qualification, then at most one
parent HEAD/index pilot and eight further parents. Frozen transports, counters,
selectors and previous spent attempts are reused. There are no native GRIB GETs,
source adoption, history release, calibration or model fits.
"""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import gc
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlparse
from collections import Counter

import qualify_gefs_metadata_timing as diagnosis

BASE = diagnosis.BASE
ROOT = BASE/'gefs_service_retry_20261211_r01'
CONTROL = ROOT/'monitor/required_metadata_r03'
PREDECESSOR_CONTROL = ROOT/'monitor/required_metadata_r02'
PREDECESSOR_SOURCE = Path(__file__).resolve().with_name('continue_required_gefs_metadata.py')
PREDECESSOR_SHA = '0449dbe88677c578a489b541812427cafd159b89af45022c52b9c50c26efa813'
STDERR_RETAIN = 32768
STDERR_READ_CAP = 128*1024
META = BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
OLD_AUTH = META/'deferred_authorization.r03.json'
OLD_ROOT = BASE/'gefs_503_index_recovery_20261210_r01'
OLD_MONITOR_PLAN = OLD_ROOT/'control/monitor.plan.json'
OLD_ADAPTER = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/flexible_space_20261211/scripts/monitor_gefs_503_continuation.py')
OLD_ADAPTER_SHA = '2372e826d12f53bd1bd298797523a1df34e2971c32be73f2391f32c394e590c5'
SERVICE_RESOURCE_AUTHORITY = ROOT/'resource.authorization.json'
SCOPE_STATUS = 'PARTIAL_ACCOUNTING_CLOSED_RELEVANT_TASKS_UNAFFECTED'
REVIEW = datetime(2026, 12, 12, 0, tzinfo=timezone.utc)  # December11 16PST
EXPIRY = datetime(2026, 12, 12, 2, tzinfo=timezone.utc)  # December11 18PST
PHASES = dict(pilot=dict(parents=1, attempts=2, seconds=600, outer_seconds=900),
    inventory=dict(parents=8, attempts=16, seconds=1800, outer_seconds=2100))
MIB = 1024**2
RESERVE = 32768
FLAGS = dict(native_GRIB_GETs=0, source_adopted=False, input_release_promoted=False,
    fitting_authorized=False, model_fits_started=0, article_changed=False,
    reference_fits_modified=False, old_authorities_changed=False,
    old_allowances_reset=False, automatic_restarts=0)
_MODULES = {}
_TERMINATING = False
_OWNED_FAMILY = None


class MetadataOuterBoundary(RuntimeError):
    pass


class MetadataChildFailure(ValueError):
    def __init__(self, message, detail):
        super().__init__(message)
        self.child_failure_diagnostic = detail


def terminate_owned_child(signum, frame):
    global _TERMINATING
    _TERMINATING = True
    raise MetadataOuterBoundary('Owned metadata child reached outer termination boundary')
need, read = diagnosis.need, diagnosis.read


def now():
    return datetime.now(timezone.utc)


def identity(path):
    path = Path(path)
    need(path.is_absolute() and path == path.resolve() and path.is_file() and not path.is_symlink(),
        'Canonical regular evidence required')
    before = path.stat(); digest = hashlib.sha256()
    with path.open('rb') as stream:
        for raw in iter(lambda: stream.read(65536), b''): digest.update(raw)
    after = path.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
        (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'Evidence changed during hash')
    return dict(path=str(path), bytes=before.st_size, sha256=digest.hexdigest())


def checked(ref):
    need(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'}
        and identity(ref['path']) == ref, 'Exact evidence binding changed')
    return Path(ref['path'])


def load(ref, name):
    checked(ref); key = (ref['path'], ref['sha256'])
    if key not in _MODULES:
        sys.path.insert(0, str(Path(ref['path']).parent))
        spec = importlib.util.spec_from_file_location(name, ref['path'])
        module = importlib.util.module_from_spec(spec); sys.modules[name] = module
        spec.loader.exec_module(module); _MODULES[key] = module
    return _MODULES[key]


def predecessor_boundary(*, allow_own_outputs=False):
    """Keep the failed r02 qualification immutable and its request budget unspent."""
    names = {'authority.json','plan.json','started.json','receipt.json',
        'coordinator.intent.json','coordinator.launch.json','coordinator.acknowledged.json',
        'qualification.pilot.intent.json','qualification.pilot.launch.json'}
    need(PREDECESSOR_CONTROL.is_dir() and not PREDECESSOR_CONTROL.is_symlink()
        and {p.name for p in PREDECESSOR_CONTROL.iterdir()} == names,
        'Exact closed r02 control packet required; no additional execution permitted')
    refs = [identity(PREDECESSOR_CONTROL/name) for name in sorted(names)]
    source = identity(PREDECESSOR_SOURCE)
    need(source['sha256'] == PREDECESSOR_SHA, 'Frozen r02 source changed')
    a = read(PREDECESSOR_CONTROL/'authority.json'); p = read(checked(a['plan']))
    need(a['source'] == p['source'] == source
        and a['runtime'] == p['runtime'] == str(PREDECESSOR_CONTROL)
        and p['maximum_parents'] == 9 and p['maximum_attempts'] == 18
        and p['child_address_space_bytes'] == 512*MIB,
        'Failed r02 authority, source or shared limits changed')
    receipt = read(PREDECESSOR_CONTROL/'receipt.json')
    detail = receipt.get('detail', receipt)
    need(detail['kind'] == 'gefs_required_metadata_pipeline_receipt_v1'
        and detail['status'] == 'HOLD_INDEPENDENT_REVIEW'
        and detail['error_type'] == 'ValueError' and 'Metadata child failed' in detail['error'],
        'Exact failed qualification terminal evidence required')
    stopped = []
    for name in ('coordinator.launch.json','qualification.pilot.launch.json'):
        row = read(PREDECESSOR_CONTROL/name)
        need(row['source'] == source and row['authority'] == identity(PREDECESSOR_CONTROL/'authority.json'),
            'Failed r02 child or coordinator lineage changed')
        actual = process_identity(row['pid'])
        need(not (actual.get('alive') and actual.get('start_ticks') == row['start_ticks']),
            'Failed r02 process still active; no successor permitted')
        stopped.append(dict(pid=row['pid'],start_ticks=row['start_ticks'],stopped=True))
    retire = load(read(checked(p['retirement']))['source'], '_required_metadata_predecessor_retirement')
    need(not retire.process_matches(PREDECESSOR_SOURCE, PREDECESSOR_CONTROL/'authority.json'),
        'An r02 source and authority process remains active')
    expected = {phase:str(META/('run=required_weather_'+phase+'_r02')) for phase in PHASES}
    need(p['output_roots'] == expected, 'Failed qualification output paths changed')
    for phase, path in expected.items():
        output = Path(path)
        need(output == output.resolve() and not output.is_symlink(), 'Canonical unspent output required')
        if output.exists():
            need(allow_own_outputs and output.is_dir(), 'Production sample already spent before admission')
            launch = read(CONTROL/(phase+'.launch.json'))
            need(launch['source'] == identity(Path(__file__).resolve())
                and launch['authority'] == identity(CONTROL/'authority.json')
                and launch['qualification_only'] is False
                and launch['command'][-2:] == ['--phase',phase],
                'Only the newly authorized exact successor may create the unspent output')
    return dict(kind='gefs_failed_qualification_zero_request_boundary_v1',
        source=source, controls=refs, stopped_processes=stopped,
        historical_status='HOLD_INDEPENDENT_REVIEW', previous_failed_qualification_children=1,
        metadata_requests_spent=0, output_roots=expected,
        output_roots_absent_at_admission=True, old_authorities_changed=False,
        old_allowances_reset=False, no_old_execution_restarted=True)


def prepare(root_plan, resource_source, scope_source, certificate_ref, *, allow_own_outputs=False):
    predecessor = predecessor_boundary(allow_own_outputs=allow_own_outputs)
    base = read(OLD_AUTH); old = read(OLD_MONITOR_PLAN)
    need(identity(OLD_ADAPTER)['sha256'] == OLD_ADAPTER_SHA, 'Frozen adapter changed')
    need(identity(resource_source) == read(SERVICE_RESOURCE_AUTHORITY)['source'],
        'Exact already admitted service resource helper required')
    checked(certificate_ref)
    qualifier = load(identity(scope_source), '_required_metadata_scope_qualifier')
    certificate = qualifier.validate_certificate(certificate_ref)
    need(certificate['status'] == SCOPE_STATUS and certificate['retirement'] is not None
        and certificate['legacy']['global_individual_member_inventory_complete'] is False,
        'Closed relevant-task scope and explicit unlaunched predecessor retirement required')
    checked(certificate['retirement'])
    worker = load(base['controller'], '_required_metadata_frozen_worker')
    need(worker.LIMITS['execution_seconds'] == 7200 and worker.LIMITS['timeout_seconds'] == 30
        and worker.LIMITS['exact_attempts'] == 2 and base['limits'] == worker.LIMITS,
        'Frozen worker ceilings differ')
    return dict(kind='gefs_required_metadata_plan_v1', root_plan=identity(root_plan),
        runtime=str(CONTROL), metadata_inventory=str(META), old_authority=identity(OLD_AUTH),
        old_monitor_plan=identity(OLD_MONITOR_PLAN), source=identity(Path(__file__).resolve()),
        sources=dict(resources=identity(resource_source), scope_qualifier=identity(scope_source),
            bridge=identity(Path(__file__).resolve().with_name('gefs_metadata_owned_resources.py')),
            legacy_adapter=identity(OLD_ADAPTER), worker=base['controller'], selector=base['selector_source'],
            diagnosis=identity(Path(diagnosis.__file__).resolve()), observer=old['sources']['observer']),
        closed_partial_certificate=certificate_ref, retirement=certificate['retirement'],
        service_resource_authority=identity(SERVICE_RESOURCE_AUTHORITY),
        metadata_plan=base['plan'], resource_manifest=base['resource_manifest'],
        consumer_authorization=base['consumer_authorization'], phases=PHASES,
        limits=worker.LIMITS, maximum_parents=9, maximum_attempts=18,
        child_address_space_bytes=512*MIB, qualification_children=2, maximum_new_owned_children=4,
        predecessor=predecessor, previous_failed_qualification_children=1,
        cumulative_owned_children_ceiling=5, stderr_retained_bytes=STDERR_RETAIN,
        stderr_total_read_cap_bytes=STDERR_READ_CAP,
        review_utc=REVIEW.isoformat(), expires_utc=EXPIRY.isoformat(), poll_seconds=300,
        qualification_method='actual_owned_setup_and_real_resource_guards_with_private_local_HTTP_fixtures',
        ancestry_representation='Unchanged full frozen replay and prior-cost merge; exact phase query projection; unknown queries refused before frozen Budget.before',
        qualification_ancestry_release='Only after actual exact-request eligibility is recorded; full replay counts remain documented',
        output_roots={phase: str(META/('run=required_weather_'+phase+'_r02')) for phase in PHASES},
        global_individual_member_inventory_complete=False,
        dependency='Closed partial accounting, disjoint required task set, retained numerical51 proof and exclusive ownership',
        permission='New source-bound required metadata sample; all previous authorities remain immutable evidence',
        **FLAGS)


def make_authority(plan_path):
    return dict(kind='gefs_required_metadata_authority_v1', root_review_approved=True,
        source=identity(Path(__file__).resolve()), plan=identity(plan_path), runtime=str(CONTROL),
        purpose='qualify_then_conditional_required_metadata_sample',
        python_executable=sys.executable, review_utc=REVIEW.isoformat(), expires_utc=EXPIRY.isoformat(),
        **FLAGS)


def validate(authority_path, *, cleanup=False):
    a = read(authority_path)
    fixed = dict(kind='gefs_required_metadata_authority_v1', root_review_approved=True,
        source=identity(Path(__file__).resolve()), runtime=str(CONTROL),
        purpose='qualify_then_conditional_required_metadata_sample', python_executable=sys.executable,
        review_utc=REVIEW.isoformat(), expires_utc=EXPIRY.isoformat(), **FLAGS)
    need(all(type(a.get(k)) is type(v) and a.get(k) == v for k, v in fixed.items()),
        'Metadata authority source, scope or clock changed')
    need(Path(authority_path) == CONTROL/'authority.json', 'Exact new metadata authority path required')
    p = read(checked(a['plan'])); old = read(checked(p['old_authority']))
    expected = prepare(checked(p['root_plan']), checked(p['sources']['resources']),
        checked(p['sources']['scope_qualifier']), p['closed_partial_certificate'], allow_own_outputs=True)
    need(json.dumps(p, sort_keys=True, allow_nan=False) == json.dumps(expected, sort_keys=True, allow_nan=False),
        'Metadata plan or inherited limits changed')
    for ref in p['sources'].values(): checked(ref)
    need(old['limits'] == p['limits'], 'Old spent metadata limits cannot reset')
    if not cleanup: need(now() < REVIEW and now() < EXPIRY, 'Finite metadata review/expiry reached')
    return a, p


def resources(p):
    helper = load(p['sources']['resources'], '_metadata_service_new_resources')
    need(helper.ROOT == ROOT and helper.METADATA_EXECUTION_QUALIFIED is False
        and helper.EXPIRES == EXPIRY.isoformat(), 'Exact index-only service resource helper required')
    return helper


def save(p, path, value, *, cleanup=False):
    need(Path(path).parent == CONTROL, 'Compact metadata controls confined to their new namespace')
    helper = resources(p)
    raw = (json.dumps(value, sort_keys=True, allow_nan=False)+'\n').encode()
    need(len(raw) <= 128*1024, 'Compact metadata control exceeded128KiB')
    if cleanup:
        return helper.cleanup_save(path, value, packet='monitor')
    return helper.save(path, value, packet='monitor')


def terminal(p):
    """Accept settled accounting for the required scope, without inventory success."""
    checked(p['closed_partial_certificate'])
    qualifier = load(p['sources']['scope_qualifier'], '_required_metadata_scope_qualifier')
    certificate = qualifier.validate_certificate(p['closed_partial_certificate'])
    need(certificate['status'] == SCOPE_STATUS and certificate['retirement'] == p['retirement']
        and certificate['retirement'] is not None, 'Required-scope certificate or explicit retirement differs')
    checked(certificate['retirement']); checked(p['service_resource_authority'])
    need(certificate['legacy']['global_individual_member_inventory_complete'] is False,
        'Partial member inventory cannot be relabelled complete')
    return dict(closed_partial_certificate=p['closed_partial_certificate'],
        partial_snapshot=certificate['legacy'], ledger=certificate['ledger'],
        numerical=certificate['numerical'], required_scope=certificate['required_scope'])


def setup(p, ready, phase, prior=(), pilot_assessment=None):
    need(phase in PHASES, 'Named metadata phase required')
    worker = load(p['sources']['worker'], '_metadata_service_frozen_worker')
    base = read(checked(p['old_authority'])); tasks = read(checked(p['metadata_plan']))
    need(tasks['kind'] == 'rolling_gefs_metadata_inventory_plan' and len(tasks['tasks']) == 960,
        'Exact registered960-parent calendar required')
    checked(tasks['packet']); checked(tasks['selector_source'])
    manifest = read(checked(p['resource_manifest'])); consumer = read(checked(p['consumer_authorization']))
    for pair in manifest['sources']: checked(pair['original']); checked(pair['frozen'])
    keys = base['pilot_task_keys'] if phase == 'pilot' else [r['task']['source_key'] for r in tasks['tasks']
        if r['task']['source_key'] not in base['pilot_task_keys']][:8]
    need(len(keys) == PHASES[phase]['parents'] and len(keys) == len(set(keys)), 'Exact phase parent count differs')
    ancestry = []
    for row in base['historical_ledger_ancestry']:
        worker.checked(row['identity'], prefix=row['prefix'])
        replacement = next((ref for ref in (ready['ledger'], ready['numerical']['ledger'])
            if ref['path'] == row['identity']['path']), None)
        if replacement is not None:
            need(replacement['path'] == row['identity']['path'] and replacement['bytes'] >= row['identity']['bytes'],
                'Closed ancestry replacement cannot shorten or change the old prefix')
        ancestry.append(dict(identity=replacement, prefix=False) if replacement else row)
    worker.validate_ancestry_refs(ancestry)
    child = dict(plan=p['metadata_plan'], source=p['sources']['worker'], limits=p['limits'],
        inventory_root=str(META), output_root=p['output_roots'][phase], phase=phase,
        task_keys=keys, maximum_new_attempts=PHASES[phase]['attempts'], maximum_seconds=PHASES[phase]['seconds'],
        historical_ledger_ancestry=ancestry, prior_runs=list(prior), **worker.FLAGS)
    if phase == 'inventory':
        need(pilot_assessment is not None and len(prior) == 1, 'Exact successful pilot required')
        assessment = read(checked(pilot_assessment))
        need(assessment == worker.assess_pilot(assessment['receipt'], child)
            and prior[0]['receipt'] == assessment['receipt'], 'Pilot independent assessment differs')
        child['pilot_assessment'] = pilot_assessment
    else: need(not prior, 'Pilot cannot reset earlier sample spending')
    manifest_roots = sorted(set(base['additional_preparation_roots'] +
        [str(ROOT), str(OLD_ROOT), str(BASE/'terminal_reconciliation_20261210_r01')]))
    profile = dict(runtime=manifest['runtime'], output_root=child['output_root'],
        additional_retention_roots=manifest_roots, additional_ancillary_roots=manifest_roots,
        additional_summary_roots=[], maximum_output_bytes=24*MIB)
    return worker, tasks, manifest, consumer, profile, child


def resource_guard(p, profile, manifest, consumer, incoming=0):
    """Fresh old non-free constraints plus new prospective service admission."""
    need(type(incoming) is int and incoming >= 0 and now() < REVIEW and now() < EXPIRY,
        'Nonnegative exposure and live metadata clock required')
    helper = resources(p)
    need(helper._TRANSACTION is not None, 'Owned brief packet transaction required')
    if _OWNED_FAMILY is None:
        report = helper.guard(0, packet='monitor')
    else:
        bridge = load(p['sources']['bridge'], '_required_metadata_owned_resources')
        report = bridge.guard_owned(helper, manifest, _OWNED_FAMILY, incoming=0, packet='monitor')
    base = read(checked(p['old_authority']))
    expected = sorted(set(base['additional_preparation_roots'] +
        [str(ROOT), str(OLD_ROOT), str(BASE/'terminal_reconciliation_20261210_r01')]))
    need(profile['additional_retention_roots'] == profile['additional_ancillary_roots'] == expected
        and profile['additional_summary_roots'] == [] and profile['runtime'] == manifest['runtime']
        and profile['output_root'] in p['output_roots'].values()
        and profile['maximum_output_bytes'] == 24*MIB, 'Exact metadata roots and cap required')
    candidate_paths = [*manifest['retention_roots'], *expected]
    ancillary_paths = [*consumer['ancillary_roots'], *[r for r in expected if r not in (str(ROOT), str(OLD_ROOT))]]
    for row in consumer.get('ancillary_stages', []):
        path = Path(row['path'])
        if path.exists(): ancillary_paths.extend(str(x) for x in path.iterdir() if x.name not in row['excluded_children'])
    for root in consumer.get('converter_log_runtimes', []):
        ancillary_paths.extend(str(x) for x in Path(root).glob('origin=*/converter.log'))
    summary_paths = [*consumer['summary_roots']]
    need(all(not (Path(r) == excluded or excluded in Path(r).parents or Path(r) in excluded.parents)
        for r in ancillary_paths for excluded in (ROOT, OLD_ROOT)), 'Separately capped recovery hidden in legacy ancillary root')
    device = Path(profile['runtime']).stat().st_dev
    for root in [*helper.dedup_roots(candidate_paths), *helper.dedup_roots(ancillary_paths),
            *helper.dedup_roots(summary_paths), Path(profile['output_root'])]:
        while not root.exists(): root = root.parent
        need(root.stat().st_dev == device, 'Metadata allocation crosses device')
    candidate = helper.combined_usage(candidate_paths); ancillary = helper.combined_usage(ancillary_paths)
    summaries = helper.combined_usage(summary_paths)
    need(candidate['logical_bytes'] + incoming <= helper.CANDIDATE_LIMIT, 'Candidate4GiB cap exceeded')
    need(ancillary['logical_bytes'] + incoming <= 64*MIB, 'Legacy ancillary64MiB cap exceeded')
    need(summaries['logical_bytes'] <= 16*MIB, 'Compact summary16MiB cap exceeded')
    need(helper.measure(profile['output_root'])['logical_bytes'] + incoming <= 24*MIB,
        'Metadata output24MiB cap exceeded')
    need(helper.measure(META)['logical_bytes'] + incoming <= 24*MIB, 'Cumulative metadata24MiB cap exceeded')
    logs = [(x, MIB) for x in Path(profile['runtime']).glob('windows/*/monitor/worker.log')]
    logs += [(x, 65536) for x in Path(profile['runtime']).glob('origin=*/converter.log')]
    logs += [(x, MIB) for x in Path(profile['output_root']).glob('*.log')]
    need(all(x.stat().st_size <= maximum for x, maximum in logs), 'Metadata bounded log exceeded')
    exposure = 0 if incoming == 0 else ((incoming+4095)//4096)*4096 + helper.DIRECTORY_ALLOWANCE
    free = helper.shutil.disk_usage(BASE).free
    need(free >= report['free_required'] + exposure, 'Prospective metadata free-space reserve does not fit')
    need(now() < REVIEW and now() < EXPIRY, 'Metadata clock reached during resource scan')
    return dict(status='ALLOW', candidate=candidate, ancillary=ancillary, summaries=summaries,
        free_bytes=free, free_required=report['free_required']+exposure,
        source_bound_metadata_permission='New metadata authority only; index resource helper remains HOLD')


@contextmanager
def owned_family(worker, manifest):
    """Retain the same original locks and expose exact open-file witnesses."""
    global _OWNED_FAMILY
    need(_OWNED_FAMILY is None, 'Metadata family ownership cannot nest or be replaced')
    family = Path(manifest['family_claim']['path']).parent.parent
    paths = (family/'.owner.lock',Path(manifest['runtime'])/'.worker.lock',worker.OLD_CAMPAIGN/'.campaign.lock')
    streams = []
    try:
        for path in paths:
            need(path.is_absolute() and path == path.resolve() and path.is_file() and not path.is_symlink(),
                'Exact existing canonical family lock required')
            fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
            stream = os.fdopen(fd,'rb'); streams.append(stream)
            fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
            old = os.fstat(fd); current = path.stat()
            need(old.st_nlink == 1 and (old.st_dev,old.st_ino) == (current.st_dev,current.st_ino),
                'Retained family lock inode changed')
        actual = process_identity(os.getpid())
        need(actual['exists'] and actual['alive'], 'Current metadata owner identity unavailable')
        _OWNED_FAMILY = dict(pid=os.getpid(),start_ticks=actual['start_ticks'],
            source=identity(Path(__file__).resolve()),fds={str(path):stream.fileno() for path,stream in zip(paths,streams)})
        yield _OWNED_FAMILY
    finally:
        _OWNED_FAMILY = None
        for stream in reversed(streams): stream.close()


@contextmanager
def ownership(worker, manifest, guard):
    path = META/'.owner.lock'
    need(path == path.resolve() and not path.is_symlink(), 'Canonical metadata lock required')
    if not path.exists(): guard(4096)
    fd = os.open(path, os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'r+b') as owner:
        st = os.fstat(owner.fileno()); current = path.stat()
        need((st.st_dev, st.st_ino) == (current.st_dev, current.st_ino) and st.st_nlink == 1,
            'Metadata owner lock changed or aliased')
        fcntl.flock(owner, fcntl.LOCK_EX|fcntl.LOCK_NB)
        with owned_family(worker, manifest): yield


def collect_refs(value):
    """Retain all extra numerical51/supplement identities without role relabelling."""
    if isinstance(value, dict):
        if set(value) == {'path','bytes','sha256'}:
            return [value]
        return [ref for item in value.values() for ref in collect_refs(item)]
    if isinstance(value, list):
        return [ref for item in value for ref in collect_refs(item)]
    return []


def guard_factory(authority_path, p, ready, profile, manifest, consumer, *, phase_deadline=None):
    helper = resources(p)
    refs = [ready['closed_partial_certificate'], ready['ledger'],
        *ready['partial_snapshot']['closed_evidence_refs']]
    refs.extend(collect_refs(ready['numerical']))
    stamps = {}
    # The scope validator has checked each historical prefix with its proper
    # prefix semantics; stamp the actual closed file, not a fabricated full hash.
    for ref in refs:
        path = Path(ref['path']); st = path.stat()
        need(path.is_absolute() and path == path.resolve() and path.is_file() and not path.is_symlink(),
            'Canonical closed partial evidence required')
        stamps[str(path)] = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
    def guard(incoming=0):
        validate(authority_path)
        for path, stamp in stamps.items():
            st = Path(path).stat()
            need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) == stamp,
                'Settled terminal evidence changed under owner locks')
        with helper.packet_lock():
            result = resource_guard(p, profile, manifest, consumer, incoming)
        if phase_deadline is not None and phase_deadline[0] is not None:
            need(time.monotonic()+30 < phase_deadline[0], 'Metadata phase deadline reached during resource check')
        return result
    return guard


def phase_request_domain(tasks, child):
    """The only exact metadata queries that a bound phase can perform."""
    wanted = set(child['task_keys'])
    rows = [row for row in tasks['tasks'] if row['task']['source_key'] in wanted]
    need(len(rows) == len(wanted) == len(child['task_keys']), 'Registered phase rows differ')
    domain = set()
    for row in rows:
        url = row['task']['url']; parsed = urlparse(url)
        need(parsed.scheme == 'https' and parsed.netloc == 'noaa-gefs-pds.s3.amazonaws.com'
            and not parsed.query and not parsed.fragment and not parsed.path.endswith('.idx'),
            'Canonical registered metadata parent URL required')
        domain.update((('HEAD',url),('GET',url+'.idx')))
    need(len(domain) == 2*len(rows), 'Registered metadata query identities must be distinct')
    return frozenset(domain)


def project_ancestry(worker, historical, domain):
    """Preserve exact counts for a closed query domain after the full replay."""
    rows = [dict(method=method,url=url,lifetime_attempts=historical[worker.exact(method,url)])
        for method,url in sorted(domain)]
    result = Counter({worker.exact(row['method'],row['url']):row['lifetime_attempts'] for row in rows})
    proof = dict(full_replayed_exact_key_count=len(historical),projected_exact_key_count=len(result),
        projected_counts=rows,original_exact_key_function_unchanged=True,
        nonregistered_query_refused_before_frozen_before=True,global_metadata_spend_unchanged=True)
    historical.clear(); gc.collect()
    return result, proof


def registered_budget(worker, domain, *args):
    """Membership is checked before any frozen guard, request event or wire call."""
    class RegisteredBudget(worker.Budget):
        def before(self, method, url):
            need((method,url) in domain, 'Unregistered exact metadata query refused before guard or request')
            return super().before(method,url)
    return RegisteredBudget(*args)


def qualify_phase(authority_path, phase, ready=None):
    """One memory-bounded child: actual setup/guards and exclusively local transport."""
    a, p = validate(authority_path)
    need(phase in PHASES and not (CONTROL/('qualification.'+phase+'.json')).exists(), 'Named single-use qualification child required')
    ready = terminal(p) if ready is None else ready
    need(ready is not None, 'Independently qualified closed partial scope required before qualification')
    started = time.monotonic()
    worker, tasks, manifest, consumer, profile, child = setup(p, ready, 'pilot')
    # The qualification inventory uses the exact next8 rows but no invented
    # successful service pilot; it cannot satisfy production pilot eligibility.
    keys = child['task_keys'] if phase == 'pilot' else [r['task']['source_key'] for r in tasks['tasks']
        if r['task']['source_key'] not in child['task_keys']][:8]
    profile = dict(profile, output_root=p['output_roots'][phase])
    need(not Path(profile['output_root']).exists(), 'Future production sample already spent')
    with ownership(worker, manifest, guard_factory(authority_path, p, ready, profile, manifest, consumer)):
        historical = worker.ancestry_counts(child['historical_ledger_ancestry'])
        prior_counts, spend, previous = worker.load_prior(META, child)
        historical.update(prior_counts)
        full_ancestry_key_count = len(historical)
        need(spend['attempts'] == 0 and not previous, 'Qualification cannot reset metadata sample spending')
        eligibility = []
        for row in tasks['tasks']:
            if row['task']['source_key'] not in keys: continue
            item = row['task']
            for method, missing, url in (('HEAD', row['parent'] is None, item['url']),
                    ('GET', row['index_payload'] is None, item['url']+'.idx')):
                if not missing: continue
                exact = worker.exact(method, url)
                need(historical[exact] < 2 and exact not in spend['attempt_keys'],
                    'Offline qualification found an exhausted or previously spent exact request')
                eligibility.append(dict(method=method, url=url, lifetime_attempts=historical[exact],
                    lifetime_attempts_remaining=2-historical[exact]))
        del historical, prior_counts
        gc.collect()
        fixture_deadline = [None]
        guard = guard_factory(authority_path, p, ready, profile, manifest, consumer, phase_deadline=fixture_deadline)
        setup_seconds = time.monotonic()-started
        adapter = load(p['sources']['legacy_adapter'], '_metadata_service_old_adapter')
        selector = load(p['sources']['selector'], '_metadata_service_frozen_selector')
        rows = [r for r in tasks['tasks'] if r['task']['source_key'] in keys]
        with tempfile.TemporaryDirectory(prefix='gefs-real-guard-fixture-', dir='/tmp') as tmp:
            # Stricter than production: this clock also includes its first guard.
            fixture_deadline[0] = time.monotonic()+PHASES[phase]['seconds']
            trace = diagnosis.trace_phase(worker, adapter, selector, rows, Path(tmp)/phase,
                diagnosis.phase_guards(p['sources']['legacy_adapter']), guard_callback=guard,
                maximum_seconds=PHASES[phase]['seconds'])
        elapsed = time.monotonic()-started
        need(elapsed + 30 < PHASES[phase]['outer_seconds'], 'Actual guarded fixture child cannot fit its outer cleanup window')
        trace['complete_setup_and_fixture_seconds'] = elapsed
        trace['actual_request_eligibility'] = eligibility
        trace['actual_ancestry_and_prior_costs_checked'] = True
        trace['full_replayed_exact_ancestry_key_count'] = full_ancestry_key_count
        trace['unused_ancestry_counters_released_after_eligibility'] = True
        trace['real_resource_guard_callback_executed'] = True
        trace['same_after_guard_phase_deadline_check'] = True
        trace['qualification_phase_clock_includes_initial_guard'] = True
        trace['qualification_timing_basis'] = 'Real owned setup and resource guards; local transport; network latency unmeasured'

    need(resource.getrlimit(resource.RLIMIT_AS) == (512*MIB,512*MIB),
        'Qualification must use the same512MiB address-space cap as production')
    report = dict(kind='gefs_required_metadata_real_guard_phase_qualification_v1',
        status='PASS_REAL_GUARDS_OFFLINE_TRANSPORT_PHASE', phase=phase,
        authority=identity(authority_path), plan=a['plan'], source=a['source'], terminal=ready,
        trace=trace, setup_seconds=setup_seconds, network_requests=0,
        address_space_limit_bytes=512*MIB, process=process_identity(os.getpid()),
        private_fixture_artifacts_removed=True, production_guard_executed=True,
        real_network_latency_measured=False, scientific_parent_outputs_produced=0, **FLAGS)
    save(p, CONTROL/('qualification.'+phase+'.json'), report)
    return report


def qualify(authority_path, ready=None):
    a, p = validate(authority_path)
    need(not (CONTROL/'qualification.json').exists(), 'Qualification is single-use')
    ready = terminal(p) if ready is None else ready
    need(ready is not None, 'Independently qualified closed partial scope required before qualification')
    started = time.monotonic(); reports, traces, launches = {}, {}, {}
    for name in PHASES:
        launches[name] = invoke(authority_path, name, p, qualification_only=True)
        ref = identity(CONTROL/('qualification.'+name+'.json')); q = read(checked(ref))
        need(q['kind'] == 'gefs_required_metadata_real_guard_phase_qualification_v1'
            and q['status'] == 'PASS_REAL_GUARDS_OFFLINE_TRANSPORT_PHASE' and q['phase'] == name
            and q['source'] == a['source'] and q['plan'] == a['plan']
            and q['authority'] == identity(authority_path) and q['terminal'] == ready
            and q['network_requests'] == 0 and q['address_space_limit_bytes'] == 512*MIB
            and q['production_guard_executed'] is True
            and all(q['process'][key] == launches[name][key] for key in ('pid','start_ticks'))
            and q['process']['argv'] == launches[name]['command'],
            'Exact memory-bounded real-guard qualification child required')
        reports[name] = ref; traces[name] = q['trace']
    result = dict(kind='gefs_required_metadata_real_guard_qualification_v1',
        status='PASS_REAL_GUARDS_OFFLINE_TRANSPORT', authority=identity(authority_path), plan=a['plan'],
        source=a['source'], partial_snapshot=ready['partial_snapshot'], terminal=ready, traces=traces, phase_reports=reports, launches=launches,
        total_seconds=time.monotonic()-started, network_requests=0, private_fixture_artifacts_removed=True,
        production_guard_executed=True, production_address_space_limit_qualified_bytes=512*MIB,
        real_network_latency_measured=False, scientific_parent_outputs_produced=0, **FLAGS)
    save(p, CONTROL/'qualification.json', result)
    return result


def qualification(p, authority_path):
    ref = identity(CONTROL/'qualification.json'); q = read(checked(ref))
    need(q['kind'] == 'gefs_required_metadata_real_guard_qualification_v1'
        and q['status'] == 'PASS_REAL_GUARDS_OFFLINE_TRANSPORT' and q['plan'] == identity(read(authority_path)['plan']['path'])
        and q['authority'] == identity(authority_path) and q['source'] == p['source']
        and q['network_requests'] == 0 and q['production_guard_executed'] is True,
        'Exact real-guard local-transport qualification required')
    need(set(q['phase_reports']) == set(PHASES)
        and q['production_address_space_limit_qualified_bytes'] == 512*MIB, 'Both memory-bounded qualifications required')
    for phase_ref in q['phase_reports'].values(): checked(phase_ref)
    return ref


def phase_prior(p, phase):
    if phase == 'pilot': return [], None
    worker = load(p['sources']['worker'], '_metadata_service_frozen_worker')
    receipt = Path(p['output_roots']['pilot'])/'receipt.json'
    r = read(receipt); ref = identity(receipt)
    assessment = worker.assess_pilot(ref, dict(plan=p['metadata_plan'], source=p['sources']['worker']))
    aref = identity(receipt.parent/'pilot_assessment.json')
    need(read(checked(aref)) == assessment and len(r['parent_results']) == 1, 'Actual service pilot did not pass')
    return [dict(receipt=ref, ledger=r['ledger'])], aref


def phase(authority_path, name):
    a, p = validate(authority_path); qualification(p, authority_path)
    need(name in PHASES and now().timestamp()+PHASES[name]['outer_seconds']+30 < REVIEW.timestamp(),
        'Named child and cleanup must fit before review')
    ready = terminal(p); need(ready is not None, 'Relevant partial accounting not independently settled')
    prior, assessment = phase_prior(p, name)
    worker, tasks, manifest, consumer, profile, child = setup(p, ready, name, prior, assessment)
    output = Path(child['output_root'])
    with ownership(worker, manifest, guard_factory(authority_path, p, ready, profile, manifest, consumer)):
        need(not output.exists(), 'Metadata phase is single-use; existing attempts cannot reset')
        historical = worker.ancestry_counts(child['historical_ledger_ancestry'])
        counts, spend, previous = worker.load_prior(META, child); historical.update(counts)
        need(spend['attempts'] <= (0 if name == 'pilot' else 2)
            and len(previous) <= (0 if name == 'pilot' else 1), 'Unexpected earlier metadata sample spending')
        domain = phase_request_domain(tasks, child)
        historical, ancestry_projection = project_ancestry(worker,historical,domain)
        del counts
        gc.collect()
        phase_deadline = [None]
        guard = guard_factory(authority_path, p, ready, profile, manifest, consumer, phase_deadline=phase_deadline)
        guard(512*1024); output.mkdir(); (output/'parents').mkdir(); (output/'indexes').mkdir()
        (output/'requests.jsonl').touch(exist_ok=False)
        reserve = output/'cleanup.reserve'
        with reserve.open('xb') as stream:
            stream.write(bytes(RESERVE)); stream.flush(); os.fsync(stream.fileno())
        selector = load(p['sources']['selector'], '_metadata_service_frozen_selector')
        adapter = load(p['sources']['legacy_adapter'], '_metadata_service_old_adapter')
        budget = registered_budget(worker, domain, output, historical, spend, guard, child['maximum_new_attempts'],
            time.monotonic()+child['maximum_seconds'])
        phase_deadline[0] = budget.deadline
        complete, status, error = {}, 'phase_complete', None
        try:
            for row in tasks['tasks']:
                key = row['task']['source_key']
                if key not in child['task_keys']: continue
                need(key not in previous, 'Sample cannot repeat the service pilot')
                complete[key] = adapter.capture_parent(worker, selector, row, output, budget, worker.request_once, guard)
                worker.progress(output, budget, status='running', completed_this_wave=len(complete), source_key=key)
        except Exception as caught:
            status, error = 'HOLD', dict(type=type(caught).__name__, message=str(caught)[:1024])
        receipt = dict(kind='rolling_gefs_metadata_inventory_receipt', schema_version=1,
            status=status, error=error, finished_utc=worker.now(), source=p['sources']['worker'],
            adapter_source=a['source'], plan=p['metadata_plan'], authority=identity(authority_path),
            ledger=worker.identity(budget.ledger), new_attempts=budget.new,
            body_bytes=budget.body, header_bytes=budget.header,
            uncertain_body_bytes=budget.uncertain_body, uncertain_header_bytes=budget.uncertain_header,
            cumulative_metadata_attempts=spend['attempts']+budget.new,
            cumulative_metadata_body_bytes=spend['body_bytes']+budget.body,
            cumulative_metadata_header_bytes=spend['header_bytes']+budget.header,
            historical_ancestry_projection=ancestry_projection,
            parent_results=complete, previous_complete_parents=len(previous), registered_parents=960,
            native_download_authorized=False, **worker.FLAGS)
        try:
            if _TERMINATING: raise MetadataOuterBoundary('Publish reserved cleanup without further resource scans')
            guard(512*1024); pending = output/'receipt.pending.json'; worker.save(pending, receipt)
            guard(65536); pending.rename(output/'receipt.json')
        except Exception as caught:
            raw = (json.dumps(dict(receipt, status='HOLD_CLEANUP_RESOURCE', cleanup_error=str(caught)[:512]),
                sort_keys=True, allow_nan=False)+'\n').encode()
            need(len(raw) <= RESERVE and reserve.is_file(), 'Preallocated phase cleanup unavailable')
            with reserve.open('wb') as stream: stream.truncate(0)
            with (output/'receipt.json').open('xb') as stream:
                stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            raise
        ref = identity(output/'receipt.json')
        if status == 'phase_complete' and name == 'pilot':
            guard(4096); worker.save(output/'pilot_assessment.json', worker.assess_pilot(ref, child))
        return receipt



def audit_metadata_ledger(path):
    """Independent new-clock accounting; the frozen observer's noon clock stays unchanged."""
    pending, seen, responses = {}, [], {}
    totals = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
    with Path(path).open('rb') as stream:
        for line in stream:
            need(line.endswith(b'\n') and len(line) <= 256*1024, 'Truncated metadata ledger')
            e = json.loads(line); kind, key = e['event'], e['request_id']
            need(isinstance(key, str), 'String request identity required')
            if kind == 'metadata_request':
                stamp = datetime.fromisoformat(e['at_utc'])
                need(stamp.utcoffset() is not None and stamp.utcoffset().total_seconds() == 0
                    and stamp < REVIEW and stamp < EXPIRY, 'Metadata request outside prospective UTC clock')
                parsed = urlparse(e['url']); method = e['method']
                need(key not in pending and method in ('HEAD','GET') and parsed.scheme == 'https'
                    and parsed.netloc == 'noaa-gefs-pds.s3.amazonaws.com' and not parsed.query
                    and not parsed.fragment and parsed.path.endswith('.idx') == (method == 'GET'),
                    'Unqualified or duplicate metadata request')
                need(e['body_reservation'] == (128*1024 if method == 'GET' else 0)
                    and e['header_reservation'] == 16384, 'Metadata reservation widened')
                exact = (method, e['url']); need(exact not in seen, 'Repeated exact metadata request in sample')
                seen.append(exact); pending[key] = dict(body=0, header=0, body_cap=e['body_reservation'])
                totals['attempts'] += 1
            elif kind in ('metadata_header_charge','metadata_body_charge'):
                observed, uncertain = e['observed_bytes'], e['uncertain_bytes']
                need(key in pending and type(observed) is int and type(uncertain) is int
                    and min(observed, uncertain) >= 0 and observed+uncertain > 0, 'Unbound metadata charge')
                part = 'header' if kind == 'metadata_header_charge' else 'body'
                pending[key][part] += observed+uncertain
                need(pending[key][part] <= (16384 if part == 'header' else pending[key]['body_cap']),
                    'Metadata charge exceeds reservation')
                totals[part] += observed+uncertain; totals['uncertain_'+part] += uncertain
            elif kind == 'metadata_response':
                need(key in pending and key not in responses, 'Unbound metadata response')
                responses[key] = dict(status=e['status'], headers=e['headers'])
            else:
                need(kind == 'metadata_settled' and key in pending, 'Unknown/unbound metadata settlement')
                pending.pop(key)
    need(not pending, 'Metadata ledger has unsettled requests')
    return totals, seen, responses


def audit_phase(p, name):
    worker = load(p['sources']['worker'], '_metadata_service_frozen_worker')
    path = Path(p['output_roots'][name])/'receipt.json'; ref = identity(path); r = read(path)
    need(r['source'] == p['sources']['worker'] and r['adapter_source'] == p['source']
        and r['plan'] == p['metadata_plan'] and r['authority'] == identity(CONTROL/'authority.json')
        and r['ledger']['path'] == str(path.parent/'requests.jsonl')
        and all(type(r.get(k)) is type(v) and r.get(k) == v for k, v in worker.FLAGS.items()),
        'Metadata receipt source, flags or actual ledger path differs')
    totals, keys, responses = audit_metadata_ledger(checked(r['ledger']))
    need(totals == dict(attempts=r['new_attempts'], body=r['body_bytes'], header=r['header_bytes'],
        uncertain_body=r['uncertain_body_bytes'], uncertain_header=r['uncertain_header_bytes']),
        'Independent metadata ledger and receipt disagree')
    need(len(responses) == totals['attempts'] and all(row['status'] == 200 for row in responses.values()),
        'Successful sample must have one200response per attempt')
    need(r['status'] == 'phase_complete' and r['error'] is None
        and r['uncertain_body_bytes'] == r['uncertain_header_bytes'] == 0
        and len(r['parent_results']) == PHASES[name]['parents']
        and r['new_attempts'] <= PHASES[name]['attempts'], 'Incomplete or uncertain metadata sample')
    base = read(checked(p['old_authority'])); tasks = read(checked(p['metadata_plan']))['tasks']
    wanted = base['pilot_task_keys'] if name == 'pilot' else [row['task']['source_key'] for row in tasks
        if row['task']['source_key'] not in base['pilot_task_keys']][:8]
    need(set(r['parent_results']) == set(wanted), 'Sample parent identities differ from registered phase')
    registered = {row['task']['source_key']: row for row in tasks}
    required = []
    for key in wanted:
        original = registered[key]; url = original['task']['url']
        if original['parent'] is None: required.append(('HEAD', url))
        if original['index_payload'] is None: required.append(('GET', url+'.idx'))
    need(set(keys) == set(required) and len(keys) == len(required), 'Actual metadata request URLs/methods differ from registered sample')
    for key, value in r['parent_results'].items():
        result = read(checked(value)); checked(result['index_payload'])
        original = registered[key]
        need(result['source_key'] == key and result['task'] == original['task']
            and result['request_ledger_path'] == r['ledger']['path']
            and all(type(result.get(k)) is type(v) and result.get(k) == v for k, v in worker.FLAGS.items()),
            'Parent task or preparation flags differ')
        selector = load(p['sources']['selector'], '_metadata_service_frozen_selector')
        raw = Path(result['index_payload']['path']).read_bytes()
        need(worker.validate_ranges(selector, result['task'], raw, result['parent']) == result['ranges'],
            'Independent selected ranges differ')
        for field, method, descriptor in (('parent_retrieval','HEAD',result['parent']),
                ('index_retrieval','GET',dict(size=len(raw)))):
            retrieval = result[field]
            if retrieval['kind'].startswith('retained_bound_'):
                expected = original['parent'] if method == 'HEAD' else original['index_payload']
                need(expected is not None and (result['parent'] == expected if method == 'HEAD'
                    else result['index_payload'] == expected), 'Retained metadata/index identity differs')
            else:
                response = responses[retrieval['request_id']]
                headers = response['headers']
                need(headers == retrieval['response_headers'] and int(headers['Content-Length']) == descriptor['size'],
                    'Actual response headers and retained object size differ')
                if method == 'HEAD':
                    need(headers['ETag'] == descriptor['etag'] and headers['Last-Modified'] == descriptor['last_modified'],
                        'Parent object edition header differs')
    return dict(receipt=ref, ledger=r['ledger'], parents=len(r['parent_results']), attempts=r['new_attempts'], totals=totals)


def process_identity(pid):
    root = Path('/proc')/str(pid)
    try:
        row = (root/'stat').read_text().rsplit(')',1)[1].split()
        argv = [part.decode() for part in (root/'cmdline').read_bytes().rstrip(b'\0').split(b'\0') if part]
    except FileNotFoundError:
        return dict(pid=pid, exists=False, alive=False)
    return dict(pid=pid, exists=True, alive=row[0] not in ('Z','X'), start_ticks=int(row[19]), argv=argv)


def process_ticks(pid):
    return process_identity(pid)['start_ticks']


def stop_owned(proc, record):
    """Only the exact new Popen child may receive TERM/KILL; old jobs are untouched."""
    if proc.poll() is not None: return
    need(record is not None, 'New child identity unavailable; independent review required')
    for sig, wait in ((signal.SIGTERM,30),(signal.SIGKILL,10)):
        if proc.poll() is not None: return
        actual = process_identity(proc.pid)
        need(actual['exists'] and actual['start_ticks'] == record['start_ticks']
            and actual['argv'] == record['command'] and str(Path(__file__).resolve()) in actual['argv']
            and record['source'] == identity(Path(__file__).resolve()),
            'New child PID/start/argv/source identity changed; no signal permitted')
        if not actual['alive']:
            proc.wait(timeout=1); return
        proc.send_signal(sig)
        try:
            proc.wait(timeout=wait); return
        except subprocess.TimeoutExpired:
            continue
    raise ValueError('Owned metadata child did not settle after bounded termination')


def drain_child(proc, record, deadline):
    """Bound stderr independently of both the child's output and its wall clock."""
    need(proc.stderr is not None, 'Bounded child stderr pipe required')
    fd = proc.stderr.fileno(); os.set_blocking(fd, False)
    retained = bytearray(); total = 0; stop_reason = None; eof = False
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(fd, selectors.EVENT_READ)
            while True:
                if time.monotonic() >= deadline:
                    stop_reason = 'outer_deadline'; stop_owned(proc, record)
                if stop_reason is not None: break
                exited = proc.poll() is not None
                events = selector.select(0 if exited else min(.25, max(0,deadline-time.monotonic())))
                if events:
                    try: raw = os.read(fd, min(16384, STDERR_READ_CAP-total))
                    except BlockingIOError: raw = None
                    if raw == b'':
                        eof = True; selector.unregister(fd)
                    elif raw is not None:
                        total += len(raw)
                        retained.extend(raw[:max(0,STDERR_RETAIN-len(retained))])
                        if total == STDERR_READ_CAP:
                            stop_reason = 'stderr_read_ceiling'; stop_owned(proc, record); break
                if exited and (eof or not events): break
        code = proc.wait(timeout=1)
    except BaseException:
        stop_owned(proc, record)
        if getattr(proc, 'stderr', None) is not None: proc.stderr.close()
        raise
    finally:
        proc.stderr.close()
    return code, dict(kind='gefs_required_metadata_bounded_child_diagnostic_v1',
        source=record['source'], authority=record['authority'], child=record,
        finished_utc=now().isoformat(), exit_code=code, stop_reason=stop_reason,
        stderr_retained_limit_bytes=STDERR_RETAIN, stderr_total_read_cap_bytes=STDERR_READ_CAP,
        stderr_observed_bytes=total, stderr_retained_bytes=len(retained),
        stderr_truncated=total>len(retained), stderr_base64=base64.b64encode(retained).decode('ascii'),
        stderr_retained_sha256=hashlib.sha256(retained).hexdigest(),
        stderr_excerpt=bytes(retained).decode('utf-8','replace')[:4096],
        no_diagnostic_HTTP_requests=True)


def invoke(authority_path, name, p, *, qualification_only=False):
    need(now().timestamp()+PHASES[name]['outer_seconds']+30 < REVIEW.timestamp(), 'Child cannot fit before review')
    flag = '--qualification-phase' if qualification_only else '--phase'
    slot = ('qualification.' if qualification_only else '')+name
    command = [sys.executable, '-B', str(Path(__file__).resolve()), '--authority', str(authority_path), flag, name]
    save(p, CONTROL/(slot+'.intent.json'), dict(kind='gefs_required_metadata_child_intent_v1',
        phase=name, qualification_only=qualification_only, source=p['source'], command=command, authority=identity(authority_path),
        created_utc=now().isoformat()))
    need(now().timestamp()+PHASES[name]['outer_seconds']+30 < REVIEW.timestamp(),
        'Child review runway elapsed during intent admission; no child launched')
    child_deadline = time.monotonic()+PHASES[name]['outer_seconds']
    proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE, start_new_session=True)
    record = None
    try:
        actual = process_identity(proc.pid)
        need(actual['exists'] and actual['alive'] and actual['argv'] == command,
            'New child identity unavailable after spawn; independent review required')
        record = dict(kind='gefs_required_metadata_child_launch_v1', phase=name, pid=proc.pid,
            start_ticks=actual['start_ticks'], qualification_only=qualification_only, source=p['source'], command=command,
            authority=identity(authority_path), started_utc=now().isoformat())
        save(p, CONTROL/(slot+'.launch.json'), record)
    except BaseException:
        stop_owned(proc, record)
        if getattr(proc, 'stderr', None) is not None: proc.stderr.close()
        raise
    try:
        code, diagnostic = drain_child(proc, record, child_deadline)
    except subprocess.TimeoutExpired:
        stop_owned(proc, record)
        raise ValueError('Owned new metadata child exceeded finite outer window; no restart')
    failed = code != 0 or diagnostic['stop_reason'] is not None
    detail = dict(exit_code=code, stop_reason=diagnostic['stop_reason'],
        stderr_observed_bytes=diagnostic['stderr_observed_bytes'],
        stderr_retained_bytes=diagnostic['stderr_retained_bytes'],
        stderr_retained_sha256=diagnostic['stderr_retained_sha256'],
        stderr_prefix_base64=diagnostic['stderr_base64'][:4096],
        stderr_excerpt=diagnostic['stderr_excerpt'][:2048],
        launch=identity(CONTROL/(slot+'.launch.json')), diagnostic=None)
    if failed or diagnostic['stderr_observed_bytes']:
        try:
            target = CONTROL/(slot+'.diagnostic.json')
            save(p, target, diagnostic); detail['diagnostic'] = identity(target)
        except Exception as caught:
            detail['diagnostic_publication_error'] = dict(type=type(caught).__name__,message=str(caught)[:512])
            raise MetadataChildFailure('Metadata child diagnostic publication failed; original exit and stderr retained for reserved HOLD',detail) from caught
    if failed:
        raise MetadataChildFailure('Metadata child failed; preserve its immutable ledger, receipt and bounded stderr diagnostic',detail)
    return record


def run(authority_path, sleep=time.sleep):
    a, p = validate(authority_path)
    need(not (CONTROL/'started.json').exists() and not (CONTROL/'receipt.json').exists(), 'Metadata pipeline single-use')
    save(p, CONTROL/'started.json', dict(kind='gefs_required_metadata_pipeline_started_v1',
        authority=identity(authority_path), source=a['source'], started_utc=now().isoformat(),
        process=process_identity(os.getpid()), **FLAGS))
    try:
        ready = None
        while now() < REVIEW:
            validate(authority_path); ready = terminal(p)
            if ready is not None: break
            sleep(min(300, max(0, (REVIEW-now()).total_seconds())))
        need(ready is not None, 'Closed relevant-scope dependency did not qualify before review')
        need(now().timestamp()+2*sum(v['outer_seconds'] for v in PHASES.values())+120 < REVIEW.timestamp(),
            'Full qualification, finite children and control closeout need sufficient review runway')
        q = qualify(authority_path, ready)
        audits, launches = {}, {}
        for name in PHASES:
            launches[name] = invoke(authority_path, name, p)
            audits[name] = audit_phase(p, name)
        result = dict(kind='gefs_required_metadata_pipeline_receipt_v1', status='BOUNDED_METADATA_SAMPLE_FINISHED',
            finished_utc=now().isoformat(), qualification=identity(CONTROL/'qualification.json'),
            audits=audits, launches=launches, parents_completed=sum(v['parents'] for v in audits.values()),
            new_attempts=sum(v['attempts'] for v in audits.values()), registered_parents=960,
            full_historical_metadata_complete=False, global_individual_member_inventory_complete=False,
            partial_snapshot=p['closed_partial_certificate'], next_action='Price remaining metadata and native history; no adoption or fits', **FLAGS)
        need(result['parents_completed'] <= 9 and result['new_attempts'] <= 18, 'Shared sample ceiling exceeded')
        save(p, CONTROL/'receipt.json', result); return result
    except Exception as caught:
        result = dict(kind='gefs_required_metadata_pipeline_receipt_v1', status='HOLD_INDEPENDENT_REVIEW',
            error_type=type(caught).__name__, error=str(caught)[:1500], finished_utc=now().isoformat(),
            child_failure_diagnostic=getattr(caught,'child_failure_diagnostic',None),
            child_diagnostics=[identity(path) for path in sorted(CONTROL.glob('*.diagnostic.json'))], **FLAGS)
        save(p, CONTROL/'receipt.json', result, cleanup=True); return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authority', type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--phase', choices=PHASES)
    modes.add_argument('--qualification-phase', choices=PHASES)
    modes.add_argument('--qualify-only', action='store_true')
    args = parser.parse_args(argv)
    if args.phase or args.qualification_phase:
        signal.signal(signal.SIGTERM, terminate_owned_child)
        resource.setrlimit(resource.RLIMIT_AS, (512*MIB, 512*MIB))
        value = qualify_phase(args.authority,args.qualification_phase) if args.qualification_phase else phase(args.authority,args.phase)
    elif args.qualify_only: value = qualify(args.authority)
    else: value = run(args.authority)
    print(json.dumps(dict(status=value['status']), sort_keys=True))
    return 0 if value['status'] in ('phase_complete','PASS_REAL_GUARDS_OFFLINE_TRANSPORT','PASS_REAL_GUARDS_OFFLINE_TRANSPORT_PHASE','BOUNDED_METADATA_SAMPLE_FINISHED') else 2


if __name__ == '__main__': raise SystemExit(main())
