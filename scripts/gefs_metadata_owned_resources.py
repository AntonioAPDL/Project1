#!/usr/bin/env python3
"""Fresh resource admission while this metadata child owns the weather locks.

The frozen observer expects free locks. Here the very same original closure
verifier receives an auditor proxy whose lock observation proves this child's
retained kernel FLOCK ownership instead. All other auditor operations, source
checks, accounting, measurements and admission decisions remain unchanged.
No frozen module functions, constants, clocks or authorities are replaced.
"""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import stat

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
CAMPAIGN = BASE/'gefs_remaining_origins_20261208_r01'
METADATA_SOURCE = Path(__file__).with_name('continue_required_gefs_metadata_recovery.py').resolve()
OLD_BRIDGE_REF = dict(
    path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/physical_input_readiness_20261210/scripts/bridge_gefs_terminal_acceptance.py',
    bytes=23684, sha256='e0c4ce4e7402fc1bd60a6ef875290bb658ca92f9fe2f4a2ae93f15145d9a664a')
_ADAPTERS = {}


def need(ok, message):
    if not ok: raise ValueError(message)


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
            OwnerAuditorProxy(corrected, manifest, owned, helper.identity))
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
    helper._FROZEN.validate_snapshot(snapshot)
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
    old_remaining = 64*helper.MIB-min(helper.integer(r['ancillary']['logical_bytes']),
        helper.integer(r['ancillary']['allocated_bytes']))
    remaining = old_remaining+sum(a['total']-helper.credit(a['usage']) for a in ancestors)
    supplemental = sum(a['total'] for a in ancestors)
    need(supplemental == 136*helper.MIB, 'Exact historical supplemental allocation required')
    projected = r['candidate']['logical_bytes']+(64*helper.MIB-r['ancillary']['logical_bytes'])+supplemental
    return dict(status='HISTORICAL_NON_FREE_CONDITIONS_VERIFIED', aggregate_ancillary_limit=200*helper.MIB,
        projected_candidate_upper_bound=projected, unchanged_candidate_limit=helper.CANDIDATE_LIMIT,
        remaining_ancillary_bytes=remaining, candidate=candidate, campaign_occupancy_measured=False,
        campaign_credit_bytes=0, full_campaign_reservation_preserved=True,
        unchanged_campaign_limit=helper.CAMPAIGN_LIMIT, free_bytes=helper.shutil.disk_usage(helper.BASE).free,
        ancestral_packets=ancestors,
        immutable_bindings=[ref for a in ancestors for ref in a['immutable_bindings']]
            +snapshot['source_evidence']+[helper.identity(helper.CAMPAIGN_CONFIG)],
        original_free_hold_superseded=set(snapshot['hard_cap_reasons']) == {'HOLD_FREE_SPACE_RESERVE'},
        old_expiry_values_retained_as_history=True, old_authorities_renewed=False)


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
