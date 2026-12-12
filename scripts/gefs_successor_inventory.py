#!/usr/bin/env python3
"""Explicit metadata ancillary capacity policy with the unchanged default inventory.

The original64MiB snapshot and verdict are preserved. A separately authorized
24MiB supplement permits only metadata growth within a new88MiB ancillary pool.
All unrelated closure checks and quotas remain binding; the Inventory class,
traversal, allocation measurements and immutable fingerprint are unchanged.
"""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import stat
import hashlib
import time

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
CAMPAIGN = BASE/'gefs_remaining_origins_20261208_r01'
METADATA_SOURCE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_metadata_capacity_controller_20261211/scripts/continue_gefs_successor_metadata.py')
OLD_BRIDGE_REF = dict(
    path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/physical_input_readiness_20261210/scripts/bridge_gefs_terminal_acceptance.py',
    bytes=23684, sha256='e0c4ce4e7402fc1bd60a6ef875290bb658ca92f9fe2f4a2ae93f15145d9a664a')
_ADAPTERS = {}
CLOSED_BASELINE_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_retry_20261211_r01/monitor/bounded_metadata_r02/closed_inventory_benchmark.json',
    bytes=71652,sha256='db8cc2b0d8b99797393e0bfa506d70553fe0064291ceaf1cf4a58f48b78dd51d')


def need(ok, message):
    if not ok: raise ValueError(message)


def closed_capacity_baseline(helper):
    need(helper.identity(CLOSED_BASELINE_REF['path'])==CLOSED_BASELINE_REF,'Closed capacity baseline changed')
    value=helper.read_bound(CLOSED_BASELINE_REF['path'],128*1024)
    return value['comparison']['inventory']['values']


def nonmetadata_usage(helper,ancillary,metadata,*,file_only=False,group='legacy_ancillary'):
    baseline=closed_capacity_baseline(helper);left=baseline[group];right=baseline['metadata']
    if file_only:
        measured=dict(logical_bytes=ancillary['logical_bytes']-metadata['logical_bytes'],
            allocated_bytes=ancillary['allocated_bytes']-metadata['file_allocated_bytes'],
            files=ancillary['files']-metadata['files'])
        bound=dict(logical_bytes=left['logical_bytes']-right['logical_bytes'],
            allocated_bytes=left['file_allocated_bytes']-right['file_allocated_bytes'],files=left['files']-right['files'])
    else:
        measured={key:ancillary[key]-metadata[key] for key in left}
        bound={key:left[key]-right[key] for key in left}
    need(all(type(value) is int and 0<=value<=bound[key] for key,value in measured.items()),
        'Unrelated ancillary growth cannot borrow the metadata supplement')
    return dict(measured=measured,closed_maximum=bound,group=group)


def validate_snapshot_capacity(helper,snapshot,metadata=None,raw_ancillary=None):
    """Preserve the old verdict and explicitly qualify only the new24MiB pool.

    The original measurements and original64MiB limit are never rewritten.
    Only its ancillary-cap failure and superseded physical-free reason may be
    present; every other original closure, source, cap and error remains fatal.
    """
    try:
        helper._FROZEN.validate_snapshot(snapshot);old=dict(status='PASS',error=None)
    except ValueError as error:
        old=dict(status='HOLD',error=str(error))
    r=snapshot['resources'];limits=snapshot['limits'];future=snapshot['future_state'];growth=snapshot['growth']
    need(snapshot['errors']==[] and set(snapshot['hard_cap_reasons'])<=
        {'HOLD_FREE_SPACE_RESERVE','HOLD_HARD_ANCILLARY'},'Unrelated historical resource HOLD remains fatal')
    need(limits['ancillary']==64*helper.MIB and limits['candidate']==helper.CANDIDATE_LIMIT
        and limits['summaries']==16*helper.MIB,'Exact original limits must remain recorded')
    need(all(type(r[key]['logical_bytes']) is int and r[key]['logical_bytes']>=0
        for key in ('candidate','ancillary','summaries')),'Typed measured logical storage required')
    need(r['candidate']['logical_bytes']<=helper.CANDIDATE_LIMIT and r['summaries']['logical_bytes']<=16*helper.MIB,
        'Original candidate/summary cap remains binding')
    need(r['ancillary']['logical_bytes']<=88*helper.MIB,'Prospective ancillary88MiB cap exceeded')
    ancillary_held=r['ancillary']['logical_bytes']>64*helper.MIB
    need(('HOLD_HARD_ANCILLARY' in snapshot['hard_cap_reasons'])==ancillary_held,
        'Original ancillary-cap reason must match the actual unchanged measurement')
    need((old['status']=='HOLD')==ancillary_held,'Unrelated original validator failure cannot be superseded')
    need(future['closed_and_settled'] is True and future['processes_stopped_verified'] is True
        and growth['candidate_native_growth_bound_known'] is True
        and type(growth['candidate_native_growth_upper_bound_bytes']) is int
        and growth['candidate_native_growth_upper_bound_bytes']==0,'Original future writer must be closed and settled')
    need(snapshot['glofas']['closed_and_stopped_verified'] is True
        and type(snapshot['glofas']['reservation_bytes']) is int and snapshot['glofas']['reservation_bytes']==0
        and type(snapshot['terminal_reservation_bytes']) is int and snapshot['terminal_reservation_bytes']==0,
        'Original GloFAS/terminal obligations remain binding')
    metadata=helper.combined_usage([META]) if metadata is None else metadata
    need(metadata['logical_bytes']<=24*helper.MIB,'Cumulative metadata24MiB cap remains binding')
    unrelated=nonmetadata_usage(helper,r['ancillary'],metadata,file_only=True)
    if raw_ancillary is not None:nonmetadata_usage(helper,raw_ancillary,metadata)
    return dict(kind='explicit_metadata_ancillary_supplement_v1',old_verdict=old,
        old_hard_cap_reasons=list(snapshot['hard_cap_reasons']),old_ancillary_limit=64*helper.MIB,
        additional_ancillary_allocation=24*helper.MIB,new_ancillary_limit=88*helper.MIB,
        new_verdict='PASS_ANCILLARY_POOL_ONLY_DYNAMIC_FREE_CHECK_STILL_REQUIRED',
        measured_ancillary_logical_bytes=r['ancillary']['logical_bytes'],old_measurements_or_limits_rewritten=False,
        unchanged_nonmetadata_ancillary=unrelated,closed_baseline=CLOSED_BASELINE_REF)


def unowned_evidence(helper):
    """Fresh bookkeeping admission with the original free-owner observation."""
    module=helper._FROZEN
    for level in ('recovery','source','qualified','shared'):
        module=helper._FROZEN.load(module.FROZEN,'_capacity_unowned_'+level)
    _,_,_,m,_,_=adapter_modules(helper,module)
    auth,ref=m.read_json_status(m.AUTH)
    need(ref['sha256']==m.AUTH_SHA,'Original terminal authority changed')
    return inherited_evidence(helper,m.verified_json(auth['manifest']),None)


def process_ticks():
    row = Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()
    need(row[0] not in ('Z', 'X'), 'Owned metadata process is not live')
    return int(row[19])


def expected_locks(manifest):
    family = Path(manifest['family_claim']['path']).parent.parent
    return {str(family/'.owner.lock'), str(Path(manifest['runtime'])/'.worker.lock'),
        str(CAMPAIGN/'.campaign.lock')}


def verify_owned(manifest, owned, identity):
    """Read live retained descriptors; never acquire, release or repair a lock."""
    need(type(owned.get('pid')) is int and owned['pid'] == os.getpid()
        and type(owned.get('start_ticks')) is int and owned['start_ticks'] == process_ticks(),
        'Exact current metadata PID and start ticks required')
    need(owned.get('source') == identity(METADATA_SOURCE), 'Owned metadata source changed')
    fds = owned.get('fds')
    need(isinstance(fds, dict) and set(fds) == expected_locks(manifest),
        'Exactly three original weather owner descriptors required')
    need(all(type(fd) is int and fd >= 0 for fd in fds.values())
        and len(set(fds.values())) == 3, 'Distinct retained owner descriptors required')
    rows = []
    for text, fd in sorted(fds.items()):
        path = Path(text)
        need(path.is_absolute() and path == path.resolve() and not path.is_symlink(),
            'Canonical retained owner path required')
        before = path.stat(); current = os.fstat(fd)
        need(stat.S_ISREG(current.st_mode) and before.st_nlink == current.st_nlink == 1
            and (before.st_dev, before.st_ino) == (current.st_dev, current.st_ino),
            'Retained owner descriptor or inode changed')
        info = Path('/proc/self/fdinfo')/str(fd)
        with info.open('r') as stream: raw = stream.read(65537)
        need(len(raw) <= 65536, 'Bounded kernel owner descriptor evidence required')
        expression = (r'^lock:\s+\d+:\s+FLOCK\s+ADVISORY\s+WRITE\s+'
            + str(os.getpid()) + r'\s+([0-9a-fA-F]+):([0-9a-fA-F]+):(\d+)\s+0\s+EOF\s*$')
        matches = [re.fullmatch(expression, line) for line in raw.splitlines() if line.startswith('lock:')]
        matches = [match for match in matches if match is not None]
        need(len(matches) == 1, 'Exact retained exclusive kernel FLOCK ownership required')
        match = matches[0]
        need((int(match[1],16), int(match[2],16), int(match[3])) ==
            (os.major(current.st_dev), os.minor(current.st_dev), current.st_ino),
            'Kernel FLOCK does not identify retained owner inode')
        after = path.stat()
        need((after.st_dev, after.st_ino) == (current.st_dev, current.st_ino),
            'Owner path replaced during kernel verification')
        rows.append(dict(path=text, fd=fd, device=current.st_dev, inode=current.st_ino))
    return dict(kind='retained_metadata_kernel_flock_witness_v1', pid=owned['pid'],
        start_ticks=owned['start_ticks'], source=owned['source'], locks=rows,
        lock_observation='current_child_retains_exclusive_original_owner_locks')


class OwnerAuditorProxy:
    """Forward the exact corrected auditor, changing only its lock observation."""
    def __init__(self, auditor, manifest, owned, identity):
        self._auditor, self._manifest, self._owned, self._identity = auditor, manifest, owned, identity

    def __getattr__(self, name): return getattr(self._auditor, name)

    def probe_owner(self, auth, manifest):
        need(manifest == self._manifest and auth['runtime'] == manifest['runtime'],
            'Original closure must concern the owned weather manifest')
        return verify_owned(manifest, self._owned, self._identity)


def adapter_modules(helper, physical):
    """Construct the ordinary order-only bridge; none of its globals is edited."""
    path = Path(physical.__file__).with_name('bridge_gefs_terminal_acceptance.py')
    ref = bound_bridge_ref(helper, path); key = (ref['path'], ref['sha256'])
    if key not in _ADAPTERS:
        bridge = helper._FROZEN.load(path, '_metadata_owned_order_bridge')
        certificate = bridge.identity(physical.OLD/'acceptance_bridge.r01.json')
        proof = bridge.validate_certificate(certificate)
        measured = bridge.resource_adapter(certificate)
        original = bridge.module(bridge.OLD_RESOURCE, '_metadata_owned_original_snapshot')
        corrected = bridge.module(bridge.checked(proof['new_auditor']), '_metadata_owned_corrected_auditor')
        _ADAPTERS[key] = (bridge, certificate, measured, original, corrected)
    bridge, certificate, measured, original, corrected = _ADAPTERS[key]
    proof = bridge.validate_certificate(certificate)
    need(bridge.identity(bridge.OLD_RESOURCE)['sha256'] == bridge.OLD_RESOURCE_SHA,
        'Original resource observer source changed')
    bridge.checked(proof['new_auditor'])
    return bridge, certificate, proof, measured, original, corrected


def bound_bridge_ref(helper, path):
    ref = helper.identity(path)
    need(ref == OLD_BRIDGE_REF, 'Exact inherited order-only bridge source changed')
    return ref


def owned_snapshot(helper, physical, manifest, owned):
    """Frozen snapshot assembly with original verification and an owner proxy.

    This mirrors audit_overnight_source_resources.resource_snapshot and the
    order-only bridge's additional roots/evidence. The only different argument
    is the lock-aware corrected auditor passed to original.verified_future_state.
    """
    bridge, certificate, proof, m, original, corrected = adapter_modules(helper, physical)
    _, terminal_helper = m.frozen_modules()
    auth, auth_ref = m.read_json_status(m.AUTH)
    need(auth_ref['sha256'] == m.AUTH_SHA, 'Frozen terminal authority changed')
    original_manifest = m.verified_json(auth['manifest'])
    need(original_manifest == manifest, 'Owned and original resource manifest differ')
    consumer = m.verified_json(auth['consumer_authorization'])
    m.checked(auth['collector']); m.checked(auth['frozen_monitor'])
    profile = m.resource_profile(auth, physical.OLD)
    errors = []
    try:
        state = original.verified_future_state(auth, manifest,
            (corrected if owned is None else OwnerAuditorProxy(corrected, manifest, owned, helper.identity)))
    except (OSError, ValueError, KeyError, TypeError) as error:
        state = dict(processes=[], processes_stopped_verified=False, closed_and_settled=False,
            reason=str(error)[:240]); errors.append('HOLD_FUTURE_STATE_EVIDENCE')
    try:
        progress, progress_ref = m.read_json_status(Path(auth['runtime'])/'progress.json')
        sizes = [p.stat().st_size for p in (Path(auth['runtime'])/'windows').glob('*/origin=*/index_plan.json')]
        growth = m.forecast_existing_growth(progress, state, max(sizes, default=0))
    except (OSError, ValueError, KeyError, TypeError) as error:
        progress_ref = None
        growth = dict(reservation_bytes=51*m.MIB, summary_reservation_bytes=51*65536,
            future_writer_closed_and_settled=False, candidate_native_growth_bound_known=False,
            error=str(error)[:240]); errors.append('HOLD_FUTURE_GROWTH_EVIDENCE')
    try: terminal = terminal_helper.remaining_terminal_reservation()
    except (OSError, ValueError, KeyError, TypeError):
        terminal = 16*m.MIB; errors.append('HOLD_TERMINAL_RESERVATION_EVIDENCE')
    glofas = m.glofas_execution_state()
    # Preserve the original ordering: closure first, then fresh measurements.
    resources = m.measured_resources(profile, manifest, consumer)
    return dict(kind='overnight_source_resource_snapshot_v1', observed_utc=datetime.now(timezone.utc).isoformat(),
        resources=resources, limits=m.CAPS, errors=errors, hard_cap_reasons=m.hard_cap_reasons(resources),
        physical_free_reserve_components=m.FREE_COMPONENTS,
        older_fullmember_scope='Separate original40GiB retention; its entire40GiB obligation remains reserved in physical free space, never released from index progress',
        terminal_reservation_bytes=terminal, future_state=state, growth=growth, glofas=glofas,
        progress_evidence=progress_ref, source_evidence=[m.identity(m.AUDITOR), m.identity(m.HELPER), auth_ref],
        extra_roots=sorted({str(m.COMMON), str(m.COMMON.parent/'common_input_qualification_20261209_r01'),
            str(physical.OLD), str(bridge.COMMON), str(bridge.OLDROOT), str(bridge.ROOT)}),
        storage_classification='All extra runtime bytes counted as both candidate and ancillary; no exclusions',
        scientific_source_acceptance=False, order_only_bridge=certificate,
        original_frozen_resource_source=bridge.identity(bridge.OLD_RESOURCE),
        corrected_auditor=proof['new_auditor'], numerical_acceptance=proof['new_completion'],
        original_failed_audit_preserved=proof['old_completion'], **m.FLAGS)


def inherited_evidence(helper, manifest, owned):
    """Same historical assembly and fresh accounting as the frozen helper."""
    need(helper.identity(helper.FROZEN)['sha256'] == helper.FROZEN_SHA,
        'Frozen resource source changed')
    need(helper.identity(helper.OLD_AUTH)['sha256'] == helper.OLD_AUTH_SHA,
        'Historical recovery authority changed')
    module, path, ancestors = helper._FROZEN, helper.OLD_AUTH, []
    for level in ('recovery', 'source', 'qualified', 'shared', 'physical'):
        ancestors.append(helper.validate_ancestor(module, path, level))
        if level != 'physical':
            path = module.OLD_AUTH; module = helper._FROZEN.load(module.FROZEN, '_owned_retry_'+level)
    snapshot = owned_snapshot(helper, module, manifest, owned)
    policy=validate_snapshot_capacity(helper,snapshot)
    r = snapshot['resources']; terminal = helper.checked(snapshot['source_evidence'][2])
    original_manifest = helper.checked(terminal['manifest'])
    need(original_manifest == manifest, 'Historical accounting manifest differs from owned manifest')
    roots = [*manifest['retention_roots'], *terminal['additional_retention_roots'], *snapshot['extra_roots'],
        *[a['root'] for a in ancestors], str(helper.ROOT)]
    need(not any(helper.CAMPAIGN == p or helper.CAMPAIGN in p.parents or p in helper.CAMPAIGN.parents
        for p in helper.dedup_roots(roots)), 'Campaign and candidate allocations overlap')
    candidate = helper.combined_usage(roots)
    need(candidate['logical_bytes'] <= helper.CANDIDATE_LIMIT, 'Logical candidate cap exceeded')
    config = helper.read_bound(helper.CAMPAIGN_CONFIG)
    need(config['resource_limits'] == dict(index_body_bytes=1100000000, maximum_attempts_per_request=2,
        maximum_total_attempts=1041600, minimum_free_bytes=helper.MINIMUM_FREE,
        retained_bytes=helper.CAMPAIGN_LIMIT, source_body_bytes=40000000000, workers=1),
        'Original campaign resource contract changed')
    device = helper.BASE.stat().st_dev
    for path in [*helper.dedup_roots(roots), helper.CAMPAIGN]:
        while not path.exists(): path = path.parent
        need(path.stat().st_dev == device, 'Participating resource roots must share filesystem')
    old_remaining = 88*helper.MIB-min(helper.integer(r['ancillary']['logical_bytes']),
        helper.integer(r['ancillary']['allocated_bytes']))
    remaining = old_remaining+sum(a['total']-helper.credit(a['usage']) for a in ancestors)
    supplemental = sum(a['total'] for a in ancestors)
    need(supplemental == 136*helper.MIB, 'Exact historical supplemental allocation required')
    projected = r['candidate']['logical_bytes']+(88*helper.MIB-r['ancillary']['logical_bytes'])+supplemental
    return dict(status='HISTORICAL_SCOPES_AND_NEW_ALLOCATION_VERIFIED', aggregate_ancillary_limit=224*helper.MIB,
        projected_candidate_upper_bound=projected, unchanged_candidate_limit=helper.CANDIDATE_LIMIT,
        remaining_ancillary_bytes=remaining, candidate=candidate, campaign_occupancy_measured=False,
        campaign_credit_bytes=0, full_campaign_reservation_preserved=True,
        unchanged_campaign_limit=helper.CAMPAIGN_LIMIT, free_bytes=helper.shutil.disk_usage(helper.BASE).free,
        ancestral_packets=ancestors,
        immutable_bindings=[ref for a in ancestors for ref in a['immutable_bindings']]
            +snapshot['source_evidence']+[helper.identity(helper.CAMPAIGN_CONFIG)],
        original_free_hold_superseded=set(snapshot['hard_cap_reasons']) == {'HOLD_FREE_SPACE_RESERVE'},
        old_expiry_values_retained_as_history=True, old_authorities_renewed=False,capacity_policy=policy)


def guard_owned(helper, manifest, owned, incoming=0, packet='monitor'):
    """Admit actual fresh measurements under a live packet and family owner."""
    witness = verify_owned(manifest, owned, helper.identity)
    need(helper._TRANSACTION is not None and helper._TRANSACTION['pid'] == os.getpid(),
        'Owned brief resource packet transaction required')
    current = os.fstat(helper._TRANSACTION['fd']); path = helper.LOCK_PATH.stat()
    need((current.st_dev, current.st_ino) == helper._TRANSACTION['lock_identity']
        == (path.st_dev, path.st_ino), 'Resource transaction owner lock changed')
    helper.validate_authority(helper.read_bound(helper.AUTHORITY, 16384), datetime.now(timezone.utc))
    prior = inherited_evidence(helper, manifest, owned)
    # Check continuous owner identity again after the complete resource scan.
    need(verify_owned(manifest, owned, helper.identity) == witness,
        'Weather owner changed during resource admission')
    result = helper.decide(dict(prior, free_bytes=helper.shutil.disk_usage(helper.BASE).free),
        helper.usage(), incoming, packet)
    result['owned_lock_observation'] = witness
    return result


# Explicit measured assembly; frozen/reference functions above stay unchanged.
def _snapshot_measured(helper, physical, manifest, owned, inventory=None):
    """Frozen snapshot assembly with original verification and an owner proxy.

    This mirrors audit_overnight_source_resources.resource_snapshot and the
    order-only bridge's additional roots/evidence. The only different argument
    is the lock-aware corrected auditor passed to original.verified_future_state.
    """
    bridge, certificate, proof, m, original, corrected = adapter_modules(helper, physical)
    _, terminal_helper = m.frozen_modules()
    auth, auth_ref = m.read_json_status(m.AUTH)
    need(auth_ref['sha256'] == m.AUTH_SHA, 'Frozen terminal authority changed')
    original_manifest = m.verified_json(auth['manifest'])
    need(original_manifest == manifest, 'Owned and original resource manifest differ')
    consumer = m.verified_json(auth['consumer_authorization'])
    m.checked(auth['collector']); m.checked(auth['frozen_monitor'])
    profile = m.resource_profile(auth, physical.OLD)
    errors = []
    try:
        state = original.verified_future_state(auth, manifest,
            (corrected if owned is None else OwnerAuditorProxy(corrected, manifest, owned, helper.identity)))
    except (OSError, ValueError, KeyError, TypeError) as error:
        state = dict(processes=[], processes_stopped_verified=False, closed_and_settled=False,
            reason=str(error)[:240]); errors.append('HOLD_FUTURE_STATE_EVIDENCE')
    try:
        progress, progress_ref = m.read_json_status(Path(auth['runtime'])/'progress.json')
        sizes = [p.stat().st_size for p in (Path(auth['runtime'])/'windows').glob('*/origin=*/index_plan.json')]
        growth = m.forecast_existing_growth(progress, state, max(sizes, default=0))
    except (OSError, ValueError, KeyError, TypeError) as error:
        progress_ref = None
        growth = dict(reservation_bytes=51*m.MIB, summary_reservation_bytes=51*65536,
            future_writer_closed_and_settled=False, candidate_native_growth_bound_known=False,
            error=str(error)[:240]); errors.append('HOLD_FUTURE_GROWTH_EVIDENCE')
    try: terminal = terminal_helper.remaining_terminal_reservation()
    except (OSError, ValueError, KeyError, TypeError):
        terminal = 16*m.MIB; errors.append('HOLD_TERMINAL_RESERVATION_EVIDENCE')
    glofas = m.glofas_execution_state()
    # Preserve the original ordering: closure first, then fresh measurements.
    resources = (m.measured_resources(profile, manifest, consumer) if inventory is None
        else inventory.legacy_resources(profile, manifest, consumer))
    return dict(kind='overnight_source_resource_snapshot_v1', observed_utc=datetime.now(timezone.utc).isoformat(),
        resources=resources, limits=m.CAPS, errors=errors, hard_cap_reasons=m.hard_cap_reasons(resources),
        physical_free_reserve_components=m.FREE_COMPONENTS,
        older_fullmember_scope='Separate original40GiB retention; its entire40GiB obligation remains reserved in physical free space, never released from index progress',
        terminal_reservation_bytes=terminal, future_state=state, growth=growth, glofas=glofas,
        progress_evidence=progress_ref, source_evidence=[m.identity(m.AUDITOR), m.identity(m.HELPER), auth_ref],
        extra_roots=sorted({str(m.COMMON), str(m.COMMON.parent/'common_input_qualification_20261209_r01'),
            str(physical.OLD), str(bridge.COMMON), str(bridge.OLDROOT), str(bridge.ROOT)}),
        storage_classification='All extra runtime bytes counted as both candidate and ancillary; no exclusions',
        scientific_source_acceptance=False, order_only_bridge=certificate,
        original_frozen_resource_source=bridge.identity(bridge.OLD_RESOURCE),
        corrected_auditor=proof['new_auditor'], numerical_acceptance=proof['new_completion'],
        original_failed_audit_preserved=proof['old_completion'], **m.FLAGS)

def _inherited_measured(helper, manifest, owned, inventory=None, capture=None):
    """Same historical assembly and fresh accounting as the frozen helper."""
    need(helper.identity(helper.FROZEN)['sha256'] == helper.FROZEN_SHA,
        'Frozen resource source changed')
    need(helper.identity(helper.OLD_AUTH)['sha256'] == helper.OLD_AUTH_SHA,
        'Historical recovery authority changed')
    module, path, ancestors = helper._FROZEN, helper.OLD_AUTH, []
    for level in ('recovery', 'source', 'qualified', 'shared', 'physical'):
        ancestors.append(helper.validate_ancestor(module, path, level))
        if level != 'physical':
            path = module.OLD_AUTH; module = helper._FROZEN.load(module.FROZEN, '_owned_retry_'+level)
    snapshot = _snapshot_measured(helper, module, manifest, owned, inventory)
    if capture is not None: capture["snapshot"] = snapshot
    policy=validate_snapshot_capacity(helper,snapshot,metadata=None if inventory is None else inventory.full('metadata'),
        raw_ancillary=None if inventory is None else inventory.full('legacy_ancillary'))
    r = snapshot['resources']; terminal = helper.checked(snapshot['source_evidence'][2])
    original_manifest = helper.checked(terminal['manifest'])
    need(original_manifest == manifest, 'Historical accounting manifest differs from owned manifest')
    roots = [*manifest['retention_roots'], *terminal['additional_retention_roots'], *snapshot['extra_roots'],
        *[a['root'] for a in ancestors], str(helper.ROOT)]
    need(not any(helper.CAMPAIGN == p or helper.CAMPAIGN in p.parents or p in helper.CAMPAIGN.parents
        for p in helper.dedup_roots(roots)), 'Campaign and candidate allocations overlap')
    candidate = (helper.combined_usage(roots) if inventory is None
        else inventory.full_for(roots))
    need(candidate['logical_bytes'] <= helper.CANDIDATE_LIMIT, 'Logical candidate cap exceeded')
    config = helper.read_bound(helper.CAMPAIGN_CONFIG)
    need(config['resource_limits'] == dict(index_body_bytes=1100000000, maximum_attempts_per_request=2,
        maximum_total_attempts=1041600, minimum_free_bytes=helper.MINIMUM_FREE,
        retained_bytes=helper.CAMPAIGN_LIMIT, source_body_bytes=40000000000, workers=1),
        'Original campaign resource contract changed')
    device = helper.BASE.stat().st_dev
    for path in [*helper.dedup_roots(roots), helper.CAMPAIGN]:
        while not path.exists(): path = path.parent
        need(path.stat().st_dev == device, 'Participating resource roots must share filesystem')
    old_remaining = 88*helper.MIB-min(helper.integer(r['ancillary']['logical_bytes']),
        helper.integer(r['ancillary']['allocated_bytes']))
    remaining = old_remaining+sum(a['total']-helper.credit(a['usage']) for a in ancestors)
    supplemental = sum(a['total'] for a in ancestors)
    need(supplemental == 136*helper.MIB, 'Exact historical supplemental allocation required')
    projected = r['candidate']['logical_bytes']+(88*helper.MIB-r['ancillary']['logical_bytes'])+supplemental
    return dict(status='HISTORICAL_SCOPES_AND_NEW_ALLOCATION_VERIFIED', aggregate_ancillary_limit=224*helper.MIB,
        projected_candidate_upper_bound=projected, unchanged_candidate_limit=helper.CANDIDATE_LIMIT,
        remaining_ancillary_bytes=remaining, candidate=candidate, campaign_occupancy_measured=False,
        campaign_credit_bytes=0, full_campaign_reservation_preserved=True,
        unchanged_campaign_limit=helper.CAMPAIGN_LIMIT, free_bytes=helper.shutil.disk_usage(helper.BASE).free,
        ancestral_packets=ancestors,
        immutable_bindings=[ref for a in ancestors for ref in a['immutable_bindings']]
            +snapshot['source_evidence']+[helper.identity(helper.CAMPAIGN_CONFIG)],
        original_free_hold_superseded=set(snapshot['hard_cap_reasons']) == {'HOLD_FREE_SPACE_RESERVE'},
        old_expiry_values_retained_as_history=True, old_authorities_renewed=False,capacity_policy=policy)


META = BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
OLD_ROOT = BASE/'gefs_503_index_recovery_20261210_r01'
OLD_METADATA_AUTHORITY = META/'deferred_authorization.r03.json'
_FIELDS = ('logical_bytes','allocated_bytes','file_allocated_bytes','files','entries')


def _empty_usage(): return dict.fromkeys(_FIELDS,0)


def _under(path,root): return path==root or path.startswith(root+'/')


class Inventory:
    """One fresh lstat traversal; retain group totals and one immutable digest.

    Only entry names for the current directory are sorted. No full-path/stamp
    list, native payload, or retained usage estimate is cached between guards.
    """
    def __init__(self,helper,groups,dynamic_roots=(),*,maximum_entries=1000000):
        self.helper=helper
        self.roots={name:tuple(sorted(str(p) for p in helper.dedup_roots(roots))) for name,roots in groups.items()}
        self.dynamic=tuple(sorted(str(Path(p)) for p in dynamic_roots))
        self.values={name:_empty_usage() for name in self.roots}
        self._lookup={roots:name for name,roots in self.roots.items()}
        self.names=list(self.roots);bits={}
        for position,name in enumerate(self.names):
            for root in self.roots[name]:bits[root]=bits.get(root,0)|(1<<position)
        self._bits=bits;self._hash=hashlib.sha256();self.entries=0;self.immutable_entries=0
        self._device=helper.BASE.stat().st_dev;self._directories=set()
        for root in sorted(helper.dedup_roots(bits),key=str):
            while not root.exists():
                need(not root.is_symlink(),'Symlinked missing inventory root')
                root=root.parent
            need(root.stat().st_dev==self._device,'Participating resource roots must share filesystem')
        for root in sorted(helper.dedup_roots(bits),key=str):
            if root.exists():self._walk(str(root),0,maximum_entries)
            else:
                need(not root.is_symlink(),'Symlinked missing inventory root')
                if not any(_under(str(root),value) for value in self.dynamic):
                    self._hash.update(('missing\0'+str(root)+'\0').encode())
        self.fingerprint=self._hash.hexdigest()
        del self._hash,self._directories,self._bits

    def _walk(self,path,inherited,maximum):
        row=os.stat(path,follow_symlinks=False)
        need(row.st_dev==self._device,'Inventory allocation crosses filesystem')
        directory=stat.S_ISDIR(row.st_mode);regular=stat.S_ISREG(row.st_mode)
        need(directory or regular,'Symlink or special entry in counted inventory')
        need(not regular or row.st_nlink==1,'Aliased allocation file')
        if directory:
            marker=(row.st_dev,row.st_ino)
            need(marker not in self._directories,'Directory alias in counted inventory')
            self._directories.add(marker)
        self.entries+=1;need(self.entries<=maximum,'Resource inventory entry bound exceeded')
        own=self._bits.get(path,0);mask=inherited|own
        remaining=mask
        while remaining:
            bit=remaining&-remaining;position=bit.bit_length()-1;value=self.values[self.names[position]]
            value['allocated_bytes']+=row.st_blocks*512
            if regular:
                value['logical_bytes']+=row.st_size;value['file_allocated_bytes']+=row.st_blocks*512
                value['files']+=1;value['entries']+=1
            elif not own&bit:value['entries']+=1
            remaining-=bit
        dynamic=any(_under(path,root) for root in self.dynamic)
        ancestor=directory and any(_under(root,path) for root in self.dynamic)
        if not dynamic:
            # Allowed children may update an ancestor's timestamps, nlink and
            # allocated blocks. Its identity and every old sibling stay pinned.
            fields=(row.st_dev,row.st_ino,row.st_mode) if ancestor else (
                row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,
                row.st_mtime_ns,row.st_ctime_ns,row.st_blocks)
            self._hash.update(path.encode('utf-8','surrogateescape')+b'\0')
            for field in fields:self._hash.update(str(field).encode()+b'\0')
            self.immutable_entries+=1
        if directory:
            with os.scandir(path) as iterator:names=sorted(entry.name for entry in iterator)
            for name in names:self._walk(path+'/'+name,mask,maximum)
            after=os.stat(path,follow_symlinks=False)
            need((after.st_dev,after.st_ino,after.st_mode,after.st_nlink,after.st_size,
                after.st_mtime_ns,after.st_ctime_ns,after.st_blocks)==
                (row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,
                row.st_mtime_ns,row.st_ctime_ns,row.st_blocks),'Directory changed during resource scan')
        else:
            after=os.stat(path,follow_symlinks=False)
            need((after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns,
                after.st_blocks,after.st_nlink,after.st_mode)==
                (row.st_dev,row.st_ino,row.st_size,row.st_mtime_ns,row.st_ctime_ns,
                row.st_blocks,row.st_nlink,row.st_mode),'Resource file changed during inventory scan')

    def full(self,name): return dict(self.values[name])

    def full_for(self,roots):
        key=tuple(sorted(str(p) for p in self.helper.dedup_roots(roots)))
        need(key in self._lookup,'Unregistered resource measurement roots')
        return self.full(self._lookup[key])

    def legacy_resources(self,profile,manifest,consumer):
        expected=_legacy_groups(profile,manifest,consumer)
        need(all(tuple(sorted(str(p) for p in self.helper.dedup_roots(roots)))==self.roots['legacy_'+name]
            for name,roots in expected.items()),'Legacy measurement membership changed during scan')
        result={}
        for name in expected:
            value=self.values['legacy_'+name]
            result[name]=dict(logical_bytes=value['logical_bytes'],
                allocated_bytes=value['file_allocated_bytes'],files=value['files'])
        result['free_bytes']=self.helper.shutil.disk_usage(self.helper.BASE).free
        return result

    def packet_usage(self):
        h=self.helper;total=self.full('packet_total')
        need(total['entries']<=4096,'Existing resource packet entry cap exceeded')
        groups={name:self.full('packet_'+name) for name in ('indices','monitor')}
        groups['control']={field:total[field]-sum(value[field] for value in groups.values()) for field in total}
        need(all(value>=0 for group in groups.values() for value in group.values()),'Inconsistent packet usage')
        charged={name:max(value['logical_bytes'],value['allocated_bytes']) for name,value in groups.items()}
        need(all(value<=h.ALLOCATIONS[name] for name,value in charged.items()),'Existing packet cap exceeded')
        return dict(packets=charged,charged_bytes=sum(charged.values()),
            allocated_bytes=sum(value['allocated_bytes'] for value in groups.values()),details=groups,total=total)


def _ancillary(profile,consumer):
    result=[*consumer['ancillary_roots'],*profile['additional_ancillary_roots']]
    for row in consumer.get('ancillary_stages',[]):
        root=Path(row['path'])
        if root.exists():result.extend(str(p) for p in root.iterdir() if p.name not in row['excluded_children'])
    for root in consumer.get('converter_log_runtimes',[]):
        result.extend(str(p) for p in Path(root).glob('origin=*/converter.log'))
    return result


def _legacy_groups(profile,manifest,consumer):
    return dict(candidate=[*manifest['retention_roots'],*profile['additional_retention_roots']],
        ancillary=_ancillary(profile,consumer),summaries=[*consumer['summary_roots'],*profile['additional_summary_roots']])


def _outer_groups(helper,profile,manifest,consumer):
    expected=sorted(set(helper.read_bound(OLD_METADATA_AUTHORITY)['additional_preparation_roots']+
        [str(helper.ROOT),str(OLD_ROOT),str(BASE/'terminal_reconciliation_20261210_r01')]))
    need(profile['additional_retention_roots']==profile['additional_ancillary_roots']==expected
        and profile['additional_summary_roots']==[] and profile['runtime']==manifest['runtime']
        and profile['maximum_output_bytes']==24*helper.MIB,'Exact metadata roots and cap required')
    outer=dict(profile,additional_ancillary_roots=[r for r in expected if r not in (str(helper.ROOT),str(OLD_ROOT))])
    ancillary=_ancillary(outer,consumer)
    need(all(not(Path(root)==excluded or excluded in Path(root).parents or Path(root) in excluded.parents)
        for root in ancillary for excluded in (helper.ROOT,OLD_ROOT)),
        'Separately capped recovery hidden in legacy ancillary root')
    return dict(outer_candidate=[*manifest['retention_roots'],*expected],outer_ancillary=ancillary,
        outer_summaries=[*consumer['summary_roots']],metadata=[str(META)],output=[profile['output_root']])


def _outer_decide(helper,profile,manifest,consumer,report,incoming,inventory=None):
    need(type(incoming) is int and incoming>=0,'Nonnegative metadata exposure required')
    groups=_outer_groups(helper,profile,manifest,consumer)
    values={name:(helper.combined_usage(roots) if inventory is None else inventory.full_for(roots))
        for name,roots in groups.items()}
    candidate,ancillary,summaries=[values[name] for name in ('outer_candidate','outer_ancillary','outer_summaries')]
    nonmetadata_usage(helper,ancillary,values['metadata'],group='outer_ancillary')
    need(candidate['logical_bytes']+incoming<=helper.CANDIDATE_LIMIT,'Candidate4GiB cap exceeded')
    need(ancillary['logical_bytes']+incoming<=88*helper.MIB,'Prospective ancillary88MiB cap exceeded')
    need(summaries['logical_bytes']<=16*helper.MIB,'Compact summary16MiB cap exceeded')
    need(values['output']['logical_bytes']+incoming<=24*helper.MIB,'Metadata output24MiB cap exceeded')
    need(values['metadata']['logical_bytes']+incoming<=24*helper.MIB,'Cumulative metadata24MiB cap exceeded')
    logs=[(p,helper.MIB) for p in Path(profile['runtime']).glob('windows/*/monitor/worker.log')]
    logs += [(p,65536) for p in Path(profile['runtime']).glob('origin=*/converter.log')]
    logs += [(p,helper.MIB) for p in Path(profile['output_root']).glob('*.log')]
    need(all(p.stat().st_size<=maximum for p,maximum in logs),'Metadata bounded log exceeded')
    exposure=0 if incoming==0 else ((incoming+4095)//4096)*4096+helper.DIRECTORY_ALLOWANCE
    free=helper.shutil.disk_usage(helper.BASE).free
    need(free>=report['free_required']+exposure,'Prospective metadata free-space reserve does not fit')
    return dict(status='ALLOW',candidate=candidate,ancillary=ancillary,summaries=summaries,
        free_bytes=free,free_required=report['free_required']+exposure,
        source_bound_metadata_permission='New metadata authority only; index resource helper remains HOLD'),values


def _packet(helper):
    need(helper._TRANSACTION is not None and helper._TRANSACTION['pid']==os.getpid(),
        'Owned brief resource packet transaction required')
    row=os.fstat(helper._TRANSACTION['fd']);current=helper.LOCK_PATH.stat()
    need((row.st_dev,row.st_ino)==helper._TRANSACTION['lock_identity']==(current.st_dev,current.st_ino),
        'Resource transaction owner lock changed')
    helper.validate_authority(helper.read_bound(helper.AUTHORITY,16384),datetime.now(timezone.utc))


class Resources:
    """Prospective inventory optimization; the old helper cache is untouched."""
    def __init__(self,helper,manifest,consumer,profile,owned,*,dynamic_roots,review_utc):
        self.helper,self.manifest,self.consumer,self.profile,self.owned=helper,manifest,consumer,profile,owned
        need(review_utc.tzinfo is not None and review_utc.utcoffset().total_seconds()==0
            and review_utc<=datetime.fromisoformat(helper.EXPIRES),'Aware review within resource expiry required')
        self.review=review_utc;self.dynamic=tuple(Path(p) for p in dynamic_roots)
        output=Path(profile['output_root'])
        need(len(self.dynamic)==2 and output in self.dynamic and output.parent==META
            and output.name.startswith('run=') and len(output.name)<=84,
            'Exact current metadata output must be one of two dynamic roots')
        control=next(p for p in self.dynamic if p!=output)
        need(control.parent==helper.ROOT/'monitor' and all(p.is_absolute() and p==p.resolve()
            and not p.is_symlink() for p in self.dynamic),'Exact separately counted control namespace required')
        self._check();started=time.monotonic();capture={}
        prior=_inherited_measured(helper,manifest,owned,capture=capture)
        inherited_finished=time.monotonic()
        reference=helper.decide(dict(prior,free_bytes=helper.shutil.disk_usage(helper.BASE).free),helper.usage(),0,'monitor')
        packet_finished=time.monotonic()
        _,outer=_outer_decide(helper,profile,manifest,consumer,reference,0)
        reference_finished=time.monotonic()
        self.reference_seconds=reference_finished-started
        self.reference_segments=dict(inherited_proof_and_original_scans=inherited_finished-started,
            original_packet_scan_and_decision=packet_finished-inherited_finished,
            original_outer_scans_and_decisions=reference_finished-packet_finished)
        self.witnesses=[ref['path'] for ref in prior['immutable_bindings']]+[str(METADATA_SOURCE),str(Path(__file__).resolve())]
        index=self._inventory();snapshot=capture['snapshot']
        self.initial_capacity_usage=dict(legacy_ancillary=index.full('legacy_ancillary'),outer_ancillary=index.full('outer_ancillary'),
            metadata=index.full('metadata'),monitor=index.full('packet_monitor'),candidate=index.full('outer_candidate'))
        for name in ('candidate','ancillary','summaries'):
            need(index.legacy_resources(self._legacy_profile,manifest,consumer)[name]==snapshot['resources'][name],
                'One-pass baseline differs from original file-only measurement')
        need(index.full('aggregate_candidate')==prior['candidate'],'One-pass candidate baseline differs')
        need(index.packet_usage()==reference['usage'],'One-pass packet baseline differs')
        need(all(index.full_for(self._groups[name])==value for name,value in outer.items()),
            'One-pass outer metadata baseline differs')
        self.fingerprint=index.fingerprint;self.initial_entries=index.entries
        self.initial_immutable_entries=index.immutable_entries;self.guard_seconds=[];self.guard_segments=[]
        self._check()

    def _check(self):
        need(datetime.now(timezone.utc)<self.review,'Prospective metadata review reached')
        _packet(self.helper)
        return verify_owned(self.manifest,self.owned,self.helper.identity)

    def _inventory(self):
        h=self.helper;module=h._FROZEN;ancestors=[]
        for level in ('recovery','source','qualified','shared'):
            ancestors.append(str(module.ROOT));module=h._FROZEN.load(module.FROZEN,'_bounded_inventory_'+level)
        ancestors.append(str(module.ROOT))
        bridge,certificate,proof,m,original,corrected=adapter_modules(h,module)
        auth,_=m.read_json_status(m.AUTH)
        need(m.verified_json(auth['manifest'])==self.manifest
            and m.verified_json(auth['consumer_authorization'])==self.consumer,'Original inventory membership changed')
        self._legacy_profile=m.resource_profile(auth,module.OLD)
        extra={str(m.COMMON),str(m.COMMON.parent/'common_input_qualification_20261209_r01'),
            str(module.OLD),str(bridge.COMMON),str(bridge.OLDROOT),str(bridge.ROOT)}
        groups={'legacy_'+name:roots for name,roots in _legacy_groups(self._legacy_profile,self.manifest,self.consumer).items()}
        groups.update(_outer_groups(h,self.profile,self.manifest,self.consumer))
        groups.update(aggregate_candidate=[*self.manifest['retention_roots'],*auth['additional_retention_roots'],
            *extra,*ancestors,str(h.ROOT)],packet_total=[str(h.ROOT)],packet_indices=[str(h.ROOT/'indices')],
            packet_monitor=[str(h.ROOT/'monitor')],proof_witnesses=self.witnesses)
        self._groups=groups
        return Inventory(h,groups,self.dynamic)

    def guard(self,incoming=0,*,packet_incoming=0):
        started=time.monotonic();witness=self._check();owner_checked=time.monotonic();index=self._inventory()
        inventory_finished=time.monotonic()
        need(index.fingerprint==self.fingerprint,'Closed resource tree, source, evidence or writer changed')
        prior=_inherited_measured(self.helper,self.manifest,self.owned,inventory=index)
        inherited_finished=time.monotonic()
        result=self.helper.decide(dict(prior,free_bytes=self.helper.shutil.disk_usage(self.helper.BASE).free),
            index.packet_usage(),packet_incoming,'monitor')
        report,_=_outer_decide(self.helper,self.profile,self.manifest,self.consumer,result,incoming,index)
        decisions_finished=time.monotonic()
        need(self._check()==witness,'Resource owner changed during one-pass admission')
        finished=time.monotonic();elapsed=finished-started;self.guard_seconds.append(elapsed)
        segments=dict(initial_live_owner_and_authority=owner_checked-started,
            fresh_union_inventory=inventory_finished-owner_checked,
            original_closure_reexecution=inherited_finished-inventory_finished,
            packet_and_outer_decisions=decisions_finished-inherited_finished,
            final_live_owner_and_authority=finished-decisions_finished)
        self.guard_segments.append(segments)
        report['resource_engine']=dict(kind='fresh_union_inventory_v1',elapsed_seconds=elapsed,
            segment_seconds=segments,
            entries=index.entries,immutable_entries=index.immutable_entries,closed_tree_witness_verified=True,
            original_closure_functions_reexecuted=True,old_helper_cache_modified=False)
        return report

    def qualification_summary(self):
        return dict(kind='fresh_union_resource_qualification_v1',capacity_policy=self.helper.capacity_summary(),
            initial_capacity_usage=self.initial_capacity_usage,reference_seconds=self.reference_seconds,
            reference_segment_seconds=self.reference_segments,guard_seconds=list(self.guard_seconds),
            guard_segment_seconds=list(self.guard_segments),initial_entries=self.initial_entries,
            initial_immutable_entries=self.initial_immutable_entries,
            baseline_original_file_and_directory_measurements_equal=True,
            fresh_usage_each_guard=True,source_and_ctime_tree_witness_each_guard=True,
            live_owner_and_original_closure_checks_each_guard=True,old_helper_cache_modified=False)
