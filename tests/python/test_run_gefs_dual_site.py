"""Offline campaign coordination, admission, waiting and owned-child checks."""
from copy import deepcopy
from datetime import date, timedelta
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import pytest

REAL_POPEN = subprocess.Popen

SCRIPTS = Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location('dual_site_campaign_tests', SCRIPTS/'run_gefs_dual_site.py')
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def refused(*_, **__):
        raise AssertionError('Campaign tests must not open network or launch production processes')
    monkeypatch.setattr(socket, 'create_connection', refused)
    monkeypatch.setattr(m.subprocess, 'Popen', refused)
    monkeypatch.setattr(m.signal, 'signal', lambda *_:None)
    monkeypatch.setattr(m, 'STOP', False)
    monkeypatch.setattr(m, 'COMMAND_ROOT', None)


def fields(n=1):
    rows = []
    for i in range(n):
        target = (date(2021, 1, 25)+timedelta(days=i)).isoformat()
        issue = (date.fromisoformat(target)-timedelta(days=2)).isoformat()
        for role in ('control', 'provider_mean'):
            for lead in (54, 60, 66, 72):
                stem = 'geavg' if role == 'provider_mean' else 'gec00'
                key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{lead:03d}'
                task = dict(source_key=key, url=m.planning.BASE_URL+key, role=role,
                    cycle_hour_utc=0, weather_issue_date=issue, lead_hours=lead,
                    variables=['SOILW', 'APCP'], historical_targets=[target], future_origins=[])
                for variable, start in [('SOILW', 100), ('APCP', 300)]:
                    level = 'surface' if variable == 'APCP' else '0-0.1 m below ground'
                    description = f'{lead-6}-{lead} hour acc fcst' if variable == 'APCP' else f'{lead} hour fcst'
                    selected = dict(start=start, offset=start, end=start+99, short_name=variable,
                                    level=level, description=description)
                    rows.append(dict(field_id=m.planning.field_id(task['url'], selected),
                        url=task['url'], task=task, range=selected, target_date=target,
                        parent=dict(size=10000, etag='"'+'0'*32+'"',
                                    last_modified='Thu, 10 Feb 2022 04:10:35 GMT'),
                        ancestral_exact_GET_attempts=0))
    return rows


def write(path, value):
    path.write_bytes(m.engine.canonical(value))
    return m.identity(path)


def environment(tmp_path):
    root = tmp_path/'controls'
    store = tmp_path/'native'
    metadata = tmp_path/'metadata'
    for path in (root, store, metadata):
        path.mkdir()
    source = root/'sources'
    source.mkdir()
    for name in m.SOURCES:
        (source/name).write_bytes((SCRIPTS/name).read_bytes())
    write(root/'campaign.authority.json', dict(fixture_only=True))
    a = dict(root=str(root), store=str(store), expires_epoch=time.time()+900,
        remote_configuration=None, remote_disposition='UNAVAILABLE_AUTHENTICATION_OR_CONFIGURATION',
        home_free_floor_bytes=30*m.GIB, data_free_floor_bytes=70*m.GIB,
        scratch_reservation_bytes=320*m.MIB, control_allocated_cap_bytes=64*m.MIB,
        data_device=111, home_device=222,
        joint_logical_cap_bytes=5*m.GIB, prospective_joint_cap_reason=m.POLICY_REASON,
        maximum_body_bytes=2*m.GIB, maximum_requests=10416,
        maximum_header_bytes=10416*m.engine.HEADER_RESERVE)
    return a, root, store, metadata


def pilot(workers, elapsed, *, site='local', status='PASS_TECHNICAL_NATIVE_BATCH', count=64):
    return dict(site=site, fields=count, elapsed_seconds=elapsed, status=status, workers=workers)


def test_choose_smallest_concurrency_within_ten_percent_of_best_clean_throughput():
    candidates = [pilot(1, 4), pilot(2, 2.1), pilot(4, 2), pilot(8, 1.95)]
    assert m.choose_workers(candidates) == 2
    assert m.choose_workers(list(reversed(candidates))) == 2


def test_failed_zero_duration_and_other_site_do_not_influence_worker_selection():
    candidates = [pilot(1, 4), pilot(8, .01, status='HOLD'), pilot(4, 0),
                  pilot(2, .01, site='hummingbird')]
    assert m.choose_workers(candidates) == 1
    assert m.choose_workers(candidates, 'hummingbird') == 2


def test_no_clean_pilot_cannot_grant_production_workers():
    with pytest.raises(ValueError, match='NO_CLEAN_PILOT'):
        m.choose_workers([pilot(8, 1, status='HOLD')])


def test_batch_has_exact_fields_source_hashes_attempts_bytes_and_worker_caps(tmp_path):
    a, root, _, _ = environment(tmp_path)
    rows = fields(4)
    deadline = time.time()+120
    batch = m.batch_for(a, rows, 'L4-local', 'local', 4, deadline)
    assert batch['fields'] == rows and len(batch['fields']) == 64
    assert batch['caps']['requests'] == 64
    assert batch['caps']['body_bytes'] == 6400
    assert batch['caps']['header_bytes'] == 64*m.engine.HEADER_RESERVE
    assert batch['caps']['maximum_workers'] == 4
    assert 1 <= batch['caps']['wall_seconds'] <= 120
    assert batch['caps']['logical_bytes'] == m.engine.minimum_storage(batch)['logical_bytes']
    assert len(batch['source_refs']) == len(m.SOURCES)
    assert batch['campaign_authority_sha256'] == m.identity(root/'campaign.authority.json')['sha256']
    assert batch['model_fits_started'] == 0 and batch['source_adopted'] is False


@pytest.mark.parametrize('workers', [0, 9, True])
def test_invalid_worker_caps_cannot_form_batch(tmp_path, workers):
    a, _, _, _ = environment(tmp_path)
    with pytest.raises(ValueError):
        m.batch_for(a, fields(), 'invalid-workers', 'local', workers, time.time()+120)


def test_incomplete_day_not_issued_as_batch(tmp_path):
    a, _, _, _ = environment(tmp_path)
    with pytest.raises(ValueError, match='COMPLETE_UTC_DAYS'):
        m.batch_for(a, fields()[:-1], 'missing-field', 'local', 1, time.time()+120)


def test_expired_batch_fails_before_any_child_or_network(tmp_path):
    a, _, _, _ = environment(tmp_path)
    with pytest.raises(ValueError, match='EXPIRED'):
        m.batch_for(a, fields(), 'expired', 'local', 1, time.time()-1)


def admission_fixture(tmp_path, monkeypatch):
    a, root, store, _ = environment(tmp_path)
    control = dict(logical_bytes=10*m.MIB, allocated_bytes=12*m.MIB)
    native = dict(logical_bytes=200*m.MIB, allocated_bytes=220*m.MIB)
    old = dict(logical_bytes=3*m.GIB, allocated_bytes=3*m.GIB+100*m.MIB)
    remaining_allocated = 1500*m.MIB
    remaining_logical = 1400*m.MIB
    required_data = 70*m.GIB+320*m.MIB+52*m.MIB
    required_home = 30*m.GIB+320*m.MIB+remaining_allocated
    monkeypatch.setattr(m, 'usage', lambda path:control if Path(path) == root else native)
    real_stat = Path.stat
    def device_stat(path, *args, **kwargs):
        if path == root:
            return SimpleNamespace(st_dev=a['data_device'])
        if path == store:
            return SimpleNamespace(st_dev=a['home_device'])
        return real_stat(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'stat', device_stat)
    free = {root:required_data, store:required_home}
    monkeypatch.setattr(m.shutil, 'disk_usage', lambda path:SimpleNamespace(free=free[Path(path)]))
    return a, root, store, old, remaining_allocated, remaining_logical, free


def test_two_volume_admission_counts_remaining_control_and_native_separately(tmp_path, monkeypatch):
    a, root, store, old, remaining_a, remaining_l, _ = admission_fixture(tmp_path, monkeypatch)
    result = m.admit(a, root, store, old, remaining_a, remaining_l)
    assert result['data_required_bytes'] == 70*m.GIB+320*m.MIB+52*m.MIB
    assert result['home_required_bytes'] == 30*m.GIB+320*m.MIB+1500*m.MIB
    assert result['old_closed_logical_cap_bytes'] == 4*m.GIB
    assert result['prospective_joint_logical_cap_bytes'] == 5*m.GIB
    assert result['old_allowances_reset'] is False


@pytest.mark.parametrize('volume', ['data', 'home'])
def test_either_volume_one_byte_below_reserve_stops(tmp_path, monkeypatch, volume):
    a, root, store, old, remaining_a, remaining_l, free = admission_fixture(tmp_path, monkeypatch)
    free[root if volume == 'data' else store] -= 1
    with pytest.raises(ValueError, match='VOLUME_RESERVE'):
        m.admit(a, root, store, old, remaining_a, remaining_l)


def test_five_gib_joint_scope_cannot_ignore_old_candidate_bytes(tmp_path, monkeypatch):
    a, root, store, old, remaining_a, remaining_l, _ = admission_fixture(tmp_path, monkeypatch)
    old['logical_bytes'] = 4*m.GIB
    with pytest.raises(ValueError, match='JOINT_LOGICAL_CAP'):
        m.admit(a, root, store, old, remaining_a, remaining_l)


def stub_worker_environment(tmp_path, monkeypatch):
    a, root, store, metadata = environment(tmp_path)
    monkeypatch.setattr(m, 'METADATA', metadata)
    write(root/'campaign.watch.ready.json', dict(watcher=dict(fixture_only=True)))
    monkeypatch.setattr(m, 'authority', lambda _: (a, root, store))
    monkeypatch.setattr(m, 'monitor_guard', lambda _:None)
    monkeypatch.setattr(m, 'run_local', lambda *_:pytest.fail('No local acquisition allowed'))
    monkeypatch.setattr(m, 'run_remote', lambda *_:pytest.fail('No remote acquisition allowed'))
    monkeypatch.setattr(m.planning, 'build_manifest', lambda *_:pytest.fail('Manifest gate has not passed'))
    def stop_after_sleep(_):
        m.STOP = True
    monkeypatch.setattr(m.time, 'sleep', stop_after_sleep)
    return a, root, store, metadata


def test_waiting_metadata_does_not_plan_download_or_reset_counter(tmp_path, monkeypatch):
    _, root, _, _ = stub_worker_environment(tmp_path, monkeypatch)
    result = m.worker(root/'campaign.authority.json')
    assert result['status'] == 'HOLD' and result['phase'] == 'WAITING_METADATA'
    assert result['accepted_fields'] == 0
    heartbeat = m.read(root/'campaign.heartbeat.json')
    assert heartbeat['metadata_requests_started_by_campaign'] == 0
    assert heartbeat['accepted_fields'] == 0
    assert not (root/'native.manifest.json').exists()


def test_metadata_hold_blocks_entire_campaign_before_native_planning(tmp_path, monkeypatch):
    _, root, _, metadata = stub_worker_environment(tmp_path, monkeypatch)
    write(metadata/'recovery.final.json', dict(status='HOLD'))
    result = m.worker(root/'campaign.authority.json')
    assert result['status'] == 'HOLD' and result['category'] == 'METADATA_HOLD'
    assert result['accepted_fields'] == 0


def test_acceptance_without_closed_watcher_remains_waiting(tmp_path, monkeypatch):
    _, root, _, metadata = stub_worker_environment(tmp_path, monkeypatch)
    write(metadata/'recovery.accepted.json', dict(status='PASS'))
    write(metadata/'recovery.final.json', dict(status='PASS'))
    result = m.worker(root/'campaign.authority.json')
    assert result['status'] == 'HOLD' and result['phase'] == 'WAITING_METADATA'
    assert not (root/'native.manifest.json').exists()


def metadata_markers(metadata):
    for name in ('recovery.accepted.json', 'recovery.watch.final.json'):
        write(metadata/name, dict(status='PASS'))
    for name, key in [('recovery.launch.json', 'worker'), ('recovery.watch.launch.json', 'watcher')]:
        write(metadata/name, {key:dict(pid=99999999, start_ticks=1, argv=['fixture'])})


def test_live_metadata_producer_prevents_native_manifest(tmp_path, monkeypatch):
    _, root, _, metadata = stub_worker_environment(tmp_path, monkeypatch)
    metadata_markers(metadata)
    monkeypatch.setattr(m, 'alive', lambda _:True)
    result = m.worker(root/'campaign.authority.json')
    assert result['status'] == 'HOLD'
    assert result['category'] == 'METADATA_CLOSURE_DEADLINE'
    assert not (root/'native.manifest.json').exists()


def test_missing_manifest_evidence_stops_before_native_batch(tmp_path, monkeypatch):
    _, root, _, metadata = stub_worker_environment(tmp_path, monkeypatch)
    metadata_markers(metadata)
    monkeypatch.setattr(m, 'alive', lambda _:False)
    def missing(_):
        raise FileNotFoundError('Missing bound native quote')
    monkeypatch.setattr(m.planning, 'build_manifest', missing)
    result = m.worker(root/'campaign.authority.json')
    assert result['status'] == 'HOLD' and result['phase'] == 'PREPARING_EXACT_NATIVE_DOMAIN'
    assert result['accepted_fields'] == 0 and not (root/'batches').exists()


def test_remote_fallback_requires_explicit_zero_issuance_proof_for_384_fields(tmp_path, monkeypatch):
    _, root, _, metadata = stub_worker_environment(tmp_path, monkeypatch)
    metadata_markers(metadata)
    monkeypatch.setattr(m, 'alive', lambda _:False)
    rows = fields(651)
    manifest = dict(kind='gefs_dual_site_manifest_v1', fields=rows, summary=m.planning.validate_fields(rows))
    monkeypatch.setattr(m.planning, 'build_manifest', lambda _:manifest)
    monkeypatch.setattr(m, 'load_closed_resources', lambda _: (SimpleNamespace(), {}, [],
        dict(candidate=dict(logical_bytes=3*m.GIB, allocated_bytes=3*m.GIB))))
    monkeypatch.setattr(m, 'admit', lambda *_:dict(status='ALLOW_OFFLINE_FIXTURE'))
    seen = []
    def first_batch(_, batch, *__):
        seen.append(batch)
        assert (root/'remote.unissued.json').is_file()
        raise ValueError('STOP_OFFLINE_AFTER_FIRST_BATCH')
    monkeypatch.setattr(m, 'run_local', first_batch)
    result = m.worker(root/'campaign.authority.json')
    assert result['status'] == 'HOLD' and len(seen) == 1
    proof = m.read(root/'remote.unissued.json')
    partition = m.read(root/'partition.json')
    assert len(proof['field_ids']) == len(set(proof['field_ids'])) == 384
    assert set(proof['field_ids']) == set(partition['unassigned_field_ids'])
    assert proof['native_requests'] == 0
    assert proof['reassigned_after_proof_of_zero_issuance'] is True
    assert proof['status'] == 'NO_REMOTE_GRANT_OR_JOB_CREATED'
    assert not list(root.glob('*.slurm.json'))


class FakeChild:
    def __init__(self, pid):
        self.pid = pid
        self.returncode = None
        self.waited = False
    def poll(self):
        return self.returncode
    def wait(self, timeout=None):
        self.waited = True
        self.returncode = -15
        return self.returncode


def test_launch_failure_after_first_spawn_closes_only_owned_child(tmp_path, monkeypatch):
    a, root, store, _ = environment(tmp_path)
    a['qualification'] = write(root/'fixture-qualification.json', dict(status='PASS_OFFLINE_FIXTURE'))
    monkeypatch.setattr(m, 'authority', lambda _: (a, root, store))
    spawned = FakeChild(9999999)
    calls = []
    def popen(*args, **kwargs):
        calls.append((args, kwargs))
        if len(calls) == 2:
            raise OSError('Simulated watcher spawn failure')
        return spawned
    monkeypatch.setattr(m.subprocess, 'Popen', popen)
    monkeypatch.setattr(m, 'process', lambda pid:dict(pid=pid, start_ticks=1, argv=['fixture']))
    monkeypatch.setattr(m, 'alive', lambda _:True)
    signals = []
    monkeypatch.setattr(m.os, 'killpg', lambda pid, number:signals.append((pid, number)))
    with pytest.raises(OSError, match='watcher spawn'):
        m.launch(root/'campaign.authority.json')
    assert spawned.waited and signals == [(spawned.pid, m.signal.SIGTERM)]
    assert len(calls) == 2
    assert (root/'campaign.launch.json').is_file()
    assert not (root/'campaign.watch.launch.json').exists()


def test_already_spent_campaign_cannot_be_launched_again(tmp_path, monkeypatch):
    a, root, store, _ = environment(tmp_path)
    monkeypatch.setattr(m, 'authority', lambda _: (a, root, store))
    write(root/'campaign.launch.json', dict(worker='already spent'))
    with pytest.raises(ValueError, match='SPENT_OR_EXPIRED'):
        m.launch(root/'campaign.authority.json')


def qualification_document():
    names = ['qualify_gefs_dual_site.py', 'gefs_parallel_native.py', 'run_gefs_native_packet.py',
             'qualify_gefs_native_daily.py', 'gefs_mean_control_math.py']
    return dict(status='PASS_OFFLINE_FIXTURE', actual_HTTP_requests=0, daily_equal=True, fields=32,
        accepted_original_daily_equal=True, network_and_subprocess_audit_block=True,
        source_identity_pre_post_equal=True, source_refs=[m.identity(SCRIPTS/name) for name in names])


def test_qualification_cannot_be_reused_after_engine_source_changes(tmp_path):
    q = qualification_document()
    q['source_refs'][1]['sha256'] = '0'*64
    path = tmp_path/'qualification.json'
    write(path, q)
    with pytest.raises(ValueError, match='SOURCE_DIFFERS_FROM_QUALIFICATION'):
        m.prepare(tmp_path/'new-control', tmp_path/'new-native', path)
    assert not (tmp_path/'new-control').exists()


@pytest.mark.parametrize('name', ['accepted_original_daily_equal', 'network_and_subprocess_audit_block',
                                  'source_identity_pre_post_equal'])
def test_saved_pass_label_alone_does_not_establish_qualification(tmp_path, name):
    q = qualification_document()
    q[name] = False
    path = tmp_path/'qualification.json'
    write(path, q)
    with pytest.raises(ValueError, match='OFFLINE_QUALIFICATION'):
        m.prepare(tmp_path/'new-control', tmp_path/'new-native', path)


def test_same_physical_volume_cannot_claim_independent_free_reserves(tmp_path):
    path = tmp_path/'qualification.json'
    write(path, qualification_document())
    with pytest.raises(ValueError, match='TWO_DISTINCT_FILESYSTEMS'):
        m.prepare(tmp_path/'new-control', tmp_path/'new-native', path)


def test_missing_qualification_source_reference_cannot_bypass_registry(tmp_path):
    q = qualification_document()
    q['source_refs'].pop()
    path = tmp_path/'qualification.json'
    write(path, q)
    with pytest.raises(ValueError, match='QUALIFIED_SOURCE_SET'):
        m.prepare(tmp_path/'new-control', tmp_path/'new-native', path)


def test_watch_closes_pinned_child_after_coordinator_is_already_dead(tmp_path, monkeypatch):
    """The batch has its own session and survives a SIGKILL of its coordinator."""
    a, root, store, _ = environment(tmp_path)
    monkeypatch.setattr(m, 'authority', lambda _: (a, root, store))
    parent = dict(pid=99000001, start_ticks=11, argv=['coordinator'])
    child = dict(pid=99000002, start_ticks=12, argv=['owned-batch'])
    write(root/'campaign.launch.json', dict(worker=parent))
    write(root/'L1-local.launch.json', dict(worker=child, deadline_epoch=time.time()+120))
    living = {child['pid']}
    monkeypatch.setattr(m, 'alive', lambda witness:witness['pid'] in living)
    signals = []
    def stop(pid, number):
        signals.append((pid, number))
        living.discard(pid)
    monkeypatch.setattr(m.os, 'killpg', stop)
    monkeypatch.setattr(m.time, 'sleep', lambda _:None)
    m.watch(root/'campaign.authority.json')
    assert not living, 'Independent watcher must close separately sessioned owned batch'
    assert signals == [(child['pid'], m.signal.SIGTERM)]
    result = m.read(root/'campaign.watch.final.json')
    assert result['status'] == 'HOLD' and result['worker_physically_closed'] is True


def test_thread_dispatched_child_needs_no_preexec_callback(tmp_path, monkeypatch):
    _, root, _, _ = environment(tmp_path)
    child = FakeChild(99999998)
    child.returncode = 0
    calls = []
    def popen(*args, **kwargs):
        calls.append(kwargs)
        return child
    witness = dict(pid=child.pid, start_ticks=1, argv=['fixture-child'])
    monkeypatch.setattr(m.subprocess, 'Popen', popen)
    monkeypatch.setattr(m, 'process', lambda _:witness)
    returned = m.owned_child(['fixture-child'], root, 'offline-child', time.time()+60)
    assert returned == witness
    assert 'preexec_fn' not in calls[0]
    assert calls[0]['start_new_session'] is True
    assert calls[0]['env']['OPENBLAS_NUM_THREADS'] == '1'


def test_child_launch_record_failure_closes_child_before_propagating(tmp_path, monkeypatch):
    _, root, _, _ = environment(tmp_path)
    child = FakeChild(99999998)
    monkeypatch.setattr(m.subprocess, 'Popen', lambda *args, **kwargs:child)
    monkeypatch.setattr(m, 'process', lambda pid:dict(pid=pid, start_ticks=1, argv=['fixture-child']))
    monkeypatch.setattr(m, 'alive', lambda _:True)
    monkeypatch.setattr(m, 'new', lambda *_:(_ for _ in ()).throw(OSError('No durable launch receipt')))
    signals = []
    monkeypatch.setattr(m.os, 'killpg', lambda pid, number:signals.append((pid, number)))
    with pytest.raises(OSError, match='durable launch receipt'):
        m.owned_child(['fixture-child'], root, 'offline-child', time.time()+60)
    assert child.waited and signals == [(child.pid, m.signal.SIGTERM)]


def authority_document(a, root, metadata):
    q = root/'qualification.bound.json'
    write(q, qualification_document())
    meta = metadata/'recovery.authority.json'
    write(meta, dict(fixture_only=True))
    return dict(**a, kind='gefs_dual_site_campaign_v1', metadata_root=str(m.METADATA),
        metadata_authority=m.identity(meta), qualification=m.identity(q),
        sources=[m.identity(root/'sources'/name) for name in m.SOURCES],
        maximum_combined_workers=8, old_allowances_reset=False)


def test_authority_cannot_erase_frozen_source_registry(tmp_path):
    a, root, _, metadata = environment(tmp_path)
    document = authority_document(a, root, metadata)
    document['sources'] = []
    path = root/'authority.registry-test.json'
    write(path, document)
    with pytest.raises(ValueError, match='FROZEN_SOURCE_REGISTRY'):
        m.authority(path)


def test_authority_source_cannot_point_outside_frozen_package(tmp_path):
    a, root, _, metadata = environment(tmp_path)
    document = authority_document(a, root, metadata)
    outside = root/m.SOURCES[0]
    outside.write_bytes((root/'sources'/m.SOURCES[0]).read_bytes())
    document['sources'][0] = m.identity(outside)
    path = root/'authority.registry-test.json'
    write(path, document)
    with pytest.raises(ValueError, match='OUTSIDE_FROZEN_PACKAGE'):
        m.authority(path)


def test_authority_detects_changed_metadata_authority_before_native_work(tmp_path):
    a, root, _, metadata = environment(tmp_path)
    document = authority_document(a, root, metadata)
    path = root/'authority.registry-test.json'
    write(path, document)
    Path(document['metadata_authority']['path']).write_text('{"changed":true}')
    with pytest.raises(ValueError, match='BOUND_FILE_CHANGED'):
        m.authority(path)


def test_dual_dispatch_runs_sites_concurrently_within_combined_cap(tmp_path, monkeypatch):
    _, root, store, _ = environment(tmp_path)
    barrier = threading.Barrier(2)
    observed = []
    def run(_, batch, *__):
        observed.append((batch['site'], threading.get_ident()))
        barrier.wait(timeout=3)
        return dict(site=batch['site'], status='PASS_TECHNICAL_NATIVE_BATCH')
    monkeypatch.setattr(m, 'run_local', run)
    monkeypatch.setattr(m, 'run_remote', run)
    jobs = [dict(site=site, caps=dict(maximum_workers=4)) for site in ('local', 'hummingbird')]
    result = m.dispatch_group({}, jobs, root, store)
    assert {x['site'] for x in result} == {'local', 'hummingbird'}
    assert len({ident for _, ident in observed}) == 2


@pytest.mark.parametrize('jobs', [
    [dict(site='local', caps=dict(maximum_workers=5)), dict(site='hummingbird', caps=dict(maximum_workers=4))],
    [dict(site='local', caps=dict(maximum_workers=1)), dict(site='local', caps=dict(maximum_workers=1))],
    [],
])
def test_dual_dispatch_rejects_unbounded_or_duplicate_site_assignments(tmp_path, monkeypatch, jobs):
    _, root, store, _ = environment(tmp_path)
    monkeypatch.setattr(m, 'run_local', lambda *_:pytest.fail('No grant expected'))
    monkeypatch.setattr(m, 'run_remote', lambda *_:pytest.fail('No grant expected'))
    with pytest.raises(ValueError, match='COMBINED_WORKER_CAP'):
        m.dispatch_group({}, jobs, root, store)


def test_dual_dispatch_failure_stops_and_waits_for_peer(tmp_path, monkeypatch):
    _, root, store, _ = environment(tmp_path)
    started = threading.Event()
    stopped = threading.Event()
    def local(*_):
        assert started.wait(timeout=3)
        raise ValueError('OFFLINE_PEER_FAILURE')
    def remote(*_):
        started.set()
        deadline = time.monotonic()+3
        while not m.STOP and time.monotonic() < deadline:
            time.sleep(.001)
        assert m.STOP
        stopped.set()
        return dict(site='hummingbird')
    monkeypatch.setattr(m, 'run_local', local)
    monkeypatch.setattr(m, 'run_remote', remote)
    jobs = [dict(site=site, caps=dict(maximum_workers=4)) for site in ('local', 'hummingbird')]
    with pytest.raises(ValueError, match='PEER_FAILURE'):
        m.dispatch_group({}, jobs, root, store)
    assert stopped.is_set()


def test_remote_single_winner_uses_remote_worker_setting_for_production():
    rows = fields(8)
    byid = {f['field_id']:f for f in rows}
    item = dict(name='P001', field_ids=list(byid))
    allocation = dict(production_site='hummingbird', local_workers=2, remote_workers=4,
                      mixed_production_enabled=False)
    jobs = m.split_production(item, byid, allocation)
    assert len(jobs) == 1 and jobs[0]['site'] == 'hummingbird' and jobs[0]['workers'] == 4
    assert jobs[0]['ids'] == item['field_ids']


def test_mixed_production_split_is_disjoint_and_preserves_complete_days():
    rows = fields(8)
    byid = {f['field_id']:f for f in rows}
    item = dict(name='P001', field_ids=list(byid))
    allocation = dict(production_site='mixed', local_workers=4, remote_workers=4,
                      mixed_production_enabled=True)
    jobs = m.split_production(item, byid, allocation)
    assert {j['site'] for j in jobs} == {'local', 'hummingbird'}
    assert sum(j['workers'] for j in jobs) == 8
    ids = [fid for j in jobs for fid in j['ids']]
    assert len(ids) == len(set(ids)) == 128
    site_days = [{byid[fid]['target_date'] for fid in j['ids']} for j in jobs]
    assert not site_days[0] & site_days[1]
    assert all(len(days) == 4 for days in site_days)


def test_mixed_not_used_when_end_to_end_saving_below_threshold():
    records = [pilot(1, 8), pilot(2, 4), pilot(4, 4.1),
               pilot(1, 4, site='hummingbird'), pilot(2, 2, site='hummingbird')]
    trials = [dict(name='M4', fields=64, elapsed_seconds=1, combined_workers=4)]
    allocation = m.select_allocation(records, trials, 10416)
    assert allocation['production_site'] == 'hummingbird'
    assert allocation['mixed_production_enabled'] is False
    assert allocation['prospective_minimum_benefit_seconds'] == 900


def test_measured_mixed_saving_can_select_eight_combined_workers():
    records = [pilot(1, 64), pilot(2, 32), pilot(4, 31),
               pilot(1, 80, site='hummingbird'), pilot(2, 36, site='hummingbird'),
               pilot(4, 34, site='hummingbird')]
    trials = [dict(name='M4', fields=64, elapsed_seconds=20, combined_workers=4),
              dict(name='M8', fields=64, elapsed_seconds=16, combined_workers=8)]
    allocation = m.select_allocation(records, trials, 10416)
    assert allocation['production_site'] == 'mixed' and allocation['mixed_production_enabled'] is True
    assert allocation['local_workers'] == allocation['remote_workers'] == 4
    assert allocation['predicted_single_seconds']-allocation['predicted_mixed_seconds'] >= 900


@pytest.mark.skipif(sys.platform != 'linux', reason='Linux owned command and resource-limit contract')
def test_actual_cleanup_command_runs_under_inherited_watcher_cpu_hard_limit(tmp_path):
    """Lower limits only in a short child, then run the real command wrapper."""
    code = '''
import json,resource,sys
from pathlib import Path
def offline(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.gethostbyname'):
        raise RuntimeError('No network in watcher cleanup fixture')
sys.addaudithook(offline)
sys.path.insert(0,sys.argv[1])
import run_gefs_dual_site as runner
runner.COMMAND_ROOT=Path(sys.argv[2])
runner.limits(False)
watcher=resource.getrlimit(resource.RLIMIT_CPU)
assert watcher==(1200,1260)
command=[sys.executable,'-B','-c',
    'import json,resource; print(json.dumps(resource.getrlimit(resource.RLIMIT_CPU)))']
status,output=runner.bounded_run(command,timeout=5)
assert status==0, (status,output)
print(json.dumps(dict(watcher=watcher,command=json.loads(output))))
'''
    child = REAL_POPEN([sys.executable, '-B', '-c', code, str(SCRIPTS), str(tmp_path)],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        start_new_session=True)
    try:
        output, error = child.communicate(timeout=10)
        assert child.returncode == 0, error.decode(errors='replace')
        assert json.loads(output) == dict(watcher=[1200, 1260], command=[1260, 1260])
        receipts = list(tmp_path.glob('command-*.launch.json'))
        assert len(receipts) == 1
        witness = m.read(receipts[0])['worker']
        assert not m.alive(witness), 'Cleanup command must have physically closed'
    finally:
        if child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait(timeout=3)


@pytest.mark.skipif(sys.platform != 'linux', reason='Linux prctl parent-death contract')
def test_actual_batch_entry_closes_on_parent_sigkill_before_receipt(tmp_path):
    """Two tiny owned test processes; the batch transport is replaced by sleep."""
    ready = tmp_path/'fixture-ready'
    child_pid = tmp_path/'fixture-child.pid'
    child_code = '''
import os,sys,time
from pathlib import Path
def offline(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.gethostbyname'):
        raise RuntimeError('No network in parent-death fixture')
sys.addaudithook(offline)
sys.path.insert(0,sys.argv[1])
import run_gefs_dual_site as runner
runner.read=lambda _: {}
def synthetic(*args,**kwargs):
    Path(sys.argv[2]).write_text('parent-death installed; no transport executed')
    while True: time.sleep(.05)
runner.engine.run_batch=synthetic
runner.batch_worker(Path('unused-fixture.json'),Path('unused-output'),1)
'''
    parent_code = '''
import os,sys,subprocess,time
from pathlib import Path
stat=Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()
env=dict(os.environ,GEFS_DUAL_SITE_OWNER_PID=str(os.getpid()),
         GEFS_DUAL_SITE_OWNER_START=stat[19],PYTHONDONTWRITEBYTECODE='1')
child=subprocess.Popen([sys.executable,'-B','-c',sys.argv[1],sys.argv[2],sys.argv[3]],
                       env=env,start_new_session=True)
Path(sys.argv[4]).write_text(str(child.pid))
while True: time.sleep(.05)
'''
    parent = REAL_POPEN([sys.executable, '-B', '-c', parent_code, child_code,
        str(SCRIPTS), str(ready), str(child_pid)], stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    witness = None
    try:
        until = time.monotonic()+8
        while not ready.exists() and time.monotonic() < until and parent.poll() is None:
            time.sleep(.01)
        assert ready.exists(), 'Synthetic child must install the actual parent-death contract'
        witness = m.process(int(child_pid.read_text()))
        assert not witness.get('absent') and m.alive(witness)
        os.kill(parent.pid, signal.SIGKILL)
        parent.wait(timeout=3)
        until = time.monotonic()+3
        while m.alive(witness) and time.monotonic() < until:
            time.sleep(.01)
        assert not m.alive(witness), 'Owned child must close even without a durable launch receipt'
    finally:
        if parent.poll() is None:
            os.killpg(parent.pid, signal.SIGKILL)
            parent.wait(timeout=3)
        if witness is None and child_pid.exists():
            witness = m.process(int(child_pid.read_text()))
        if witness is not None and not witness.get('absent') and m.alive(witness):
            os.killpg(witness['pid'], signal.SIGKILL)


def test_monitor_guard_refuses_closed_or_reused_watcher(tmp_path, monkeypatch):
    write(tmp_path/'campaign.watch.ready.json', dict(watcher=dict(pid=99999999, start_ticks=1, argv=['fixture'])))
    monkeypatch.setattr(m, 'alive', lambda _:False)
    with pytest.raises(ValueError, match='INDEPENDENT_CAMPAIGN_WATCHER_ABSENT'):
        m.monitor_guard(tmp_path)


def test_monitor_guard_accepts_matching_live_watcher_witness(tmp_path, monkeypatch):
    witness = dict(pid=99999999, start_ticks=1, argv=['fixture'])
    write(tmp_path/'campaign.watch.ready.json', dict(watcher=witness))
    seen = []
    monkeypatch.setattr(m, 'alive', lambda value:seen.append(value) or value == witness)
    m.monitor_guard(tmp_path)
    assert seen == [witness]


def test_metadata_watcher_hold_does_not_wait_until_deadline(tmp_path, monkeypatch):
    _, root, _, metadata = stub_worker_environment(tmp_path, monkeypatch)
    write(metadata/'recovery.watch.final.json', dict(status='HOLD'))
    result = m.worker(root/'campaign.authority.json')
    assert result['status'] == 'HOLD' and result['category'] == 'METADATA_WATCHER_HOLD'
    assert result['accepted_fields'] == 0
    assert not (root/'native.manifest.json').exists()


def test_worker_and_watcher_command_receipts_have_disjoint_process_namespaces(tmp_path, monkeypatch):
    class Done:
        pid = 99999991
        returncode = 0
        stdout = SimpleNamespace(close=lambda:None)
        def poll(self):
            return 0
        def wait(self, timeout=None):
            return 0
    owner = [88000001]
    monkeypatch.setattr(m, 'COMMAND_ROOT', tmp_path)
    monkeypatch.setattr(m.os, 'getpid', lambda:owner[0])
    monkeypatch.setattr(m, 'process', lambda pid:dict(pid=pid, start_ticks=1, argv=['offline-command']))
    monkeypatch.setattr(m.subprocess, 'Popen', lambda *_args, **_kwargs:Done())
    monkeypatch.setattr(m.select, 'select', lambda *_:([], [], []))
    monkeypatch.setattr(m, 'COMMAND_NUMBER', itertools.count(1))
    assert m.bounded_run(['offline-command']) == (0, '')
    owner[0] = 88000002
    monkeypatch.setattr(m, 'COMMAND_NUMBER', itertools.count(1))
    assert m.bounded_run(['offline-command']) == (0, '')
    records = sorted(tmp_path.glob('command-*.launch.json'))
    assert len(records) == 2
    assert records[0].name != records[1].name


def test_prepare_freezes_portable_hummingbird_fixture_without_network(tmp_path, monkeypatch):
    """Real public package builder with synthetic bounded retained-message files."""
    data_parent = tmp_path/'data-volume'
    home_parent = tmp_path/'home-volume'
    fixture_parent = tmp_path/'retained-fixture'
    metadata = tmp_path/'metadata'
    for path in (data_parent, home_parent, fixture_parent, metadata):
        path.mkdir()
    root = data_parent/'campaign'
    store = home_parent/'native'
    fixture_rows = []
    for field in fields(2):
        native_path = fixture_parent/(field['field_id']+'.grib2')
        native_path.write_bytes(b'GRIB-bounded-offline-package-fixture-7777')
        ref = m.identity(native_path)
        fixture_rows.append(dict(field=field, native={**ref, 'path':native_path.name}))
    fixture_ref = write(fixture_parent/'fixture.json', dict(kind='gefs_dual_site_fixture_v1',
        fixture_only=True, actual_HTTP_requests=0, rows=fixture_rows))
    q = qualification_document()
    q['fixture'] = fixture_ref
    q_path = tmp_path/'qualification.complete.json'
    write(q_path, q)
    write(metadata/'recovery.authority.json', dict(fixture_only=True))
    monkeypatch.setattr(m, 'METADATA', metadata)
    monkeypatch.setattr(m.shutil, 'disk_usage', lambda _:SimpleNamespace(free=100*m.GIB))
    original_stat = Path.stat
    class VolumeStat:
        def __init__(self, actual, device):
            self.actual = actual
            self.st_dev = device
        def __getattr__(self, name):
            return getattr(self.actual, name)
    def volume_stat(path, *args, **kwargs):
        actual = original_stat(path, *args, **kwargs)
        if path in (data_parent, root):
            return VolumeStat(actual, 111)
        if path in (home_parent, store):
            return VolumeStat(actual, 222)
        return actual
    monkeypatch.setattr(Path, 'stat', volume_stat)
    ref = m.prepare(root, store, q_path)
    authority = m.read(ref['path'])
    package_ref = authority['remote_fixture_package']
    package = m.read(m.checked(package_ref))
    assert package['entrypoint'] == 'sources/qualify_gefs_dual_site.py'
    names = {x['path'] for x in package['members']}
    assert len(names) == len(m.SOURCES)+33
    assert names == {'sources/'+name for name in m.SOURCES} | {'fixtures/fixture.json'} | {
        'fixtures/'+row['native']['path'] for row in fixture_rows}
    assert package['archive_requests_made'] is False and package['slurm_jobs_submitted'] is False
    assert authority['remote_configuration'] is None and authority['remote_preparation_implemented'] is True


@pytest.mark.parametrize('change', ['oversized_body', 'wrong_field_count'])
def test_exact_native_domain_and_body_cap_checked_before_partition_or_http(tmp_path, monkeypatch, change):
    a, root, _, metadata = stub_worker_environment(tmp_path, monkeypatch)
    metadata_markers(metadata)
    monkeypatch.setattr(m, 'alive', lambda _:False)
    manifest = dict(fields=[None]*10416, summary=dict(selected_native_body_bytes=a['maximum_body_bytes']))
    if change == 'oversized_body':
        manifest['summary']['selected_native_body_bytes'] += 1
    else:
        manifest['fields'].pop()
    monkeypatch.setattr(m.planning, 'build_manifest', lambda _:manifest)
    monkeypatch.setattr(m.planning, 'partition_manifest', lambda *_:pytest.fail('No partition before finite domain admission'))
    monkeypatch.setattr(m, 'load_closed_resources', lambda *_:pytest.fail('No resource acquisition after refused domain'))
    result = m.worker(root/'campaign.authority.json')
    assert result['status'] == 'HOLD'
    assert result['category'] == 'EXACT_NATIVE_DOMAIN_OR_BODY_RESERVATION_EXCEEDS_AUTHORITY'
    assert result['accepted_fields'] == 0
    assert not (root/'partition.json').exists()


def test_remote_extension_requires_closed_zero_issuance_receipt_before_preparation(tmp_path):
    with pytest.raises(ValueError, match='CLOSED_ZERO_ISSUANCE_PREDECESSOR_REQUIRED_FOR_REMOTE_EXTENSION'):
        m.prepare(tmp_path/'new-control', tmp_path/'new-native', tmp_path/'not-read-qualification',
                  remote_config=tmp_path/'not-read-remote')
    assert not (tmp_path/'new-control').exists() and not (tmp_path/'new-native').exists()


def test_predecessor_is_reverified_and_its_usage_returned_without_zero_credit(tmp_path, monkeypatch):
    import prepare_gefs_dual_site_handoff as handoff
    ref = write(tmp_path/'handoff.json', dict(fixture_only=True))
    measured = dict(logical_bytes=64*m.MIB, allocated_bytes=80*m.MIB, files=42, directories=5)
    seen = []
    monkeypatch.setattr(handoff, 'verify_handoff', lambda value:seen.append(value) or dict(aggregate=measured))
    assert m.predecessor_usage(dict(zero_issuance_handoff=ref)) == measured
    assert seen == [ref]
    Path(ref['path']).write_text('{"changed":true}')
    with pytest.raises(ValueError, match='BOUND_FILE_CHANGED'):
        m.predecessor_usage(dict(zero_issuance_handoff=ref))
    assert seen == [ref], 'Changed receipt must be refused before consuming its usage'


def test_closed_predecessor_logical_debit_is_once_and_allocated_bytes_already_in_free_space(tmp_path, monkeypatch):
    a, root, store, old, remaining_a, remaining_l, _ = admission_fixture(tmp_path, monkeypatch)
    preserved = dict(logical_bytes=64*m.MIB, allocated_bytes=80*m.MIB)
    monkeypatch.setattr(m, 'predecessor_usage', lambda _:preserved)
    old['logical_bytes'] = a['joint_logical_cap_bytes']-10*m.MIB-200*m.MIB-remaining_l-preserved['logical_bytes']
    result = m.admit(a, root, store, old, remaining_a, remaining_l)
    assert result['preserved_zero_issuance_predecessor'] == preserved
    assert result['data_free_bytes'] == result['data_required_bytes']
    assert result['home_free_bytes'] == result['home_required_bytes']
    preserved['allocated_bytes'] = 100*m.GIB
    # Fresh observed free space already includes retained files. Recharging old
    # physical allocation as *future* growth would double count this obligation.
    assert m.admit(a, root, store, old, remaining_a, remaining_l)['home_required_bytes'] == result['home_required_bytes']
    preserved['logical_bytes'] += 1
    with pytest.raises(ValueError, match='PROSPECTIVE_JOINT_LOGICAL_CAP_FAILED'):
        m.admit(a, root, store, old, remaining_a, remaining_l)


def test_more_than_eight_days_is_refused_before_batch_or_authentication(tmp_path, monkeypatch):
    a, _, _, _ = environment(tmp_path)
    monkeypatch.setattr(m, 'remote_connection', lambda *_:pytest.fail('No auth before batch-size admission'))
    with pytest.raises(ValueError, match='FINITE_EIGHT_DAY_BATCH_REQUIRED'):
        m.batch_for(a, fields(9), 'oversized-batch', 'hummingbird', 4, time.time()+120)


def test_unused_remote_socket_does_not_block_local_batch_after_pilot_selection(tmp_path, monkeypatch):
    a, _, _, _ = environment(tmp_path)
    a['remote_configuration'] = dict(path='/unused-expired-private-socket-reference')
    calls = []
    def unavailable(_):
        calls.append(True)
        raise ValueError('EXPIRED_REMOTE_FIXTURE_SOCKET')
    monkeypatch.setattr(m, 'remote_connection', unavailable)
    batch = m.batch_for(a, fields(), 'local-with-expired-unused-mux', 'local', 4, time.time()+120)
    assert batch['site'] == 'local' and calls == []
    with pytest.raises(ValueError, match='EXPIRED_REMOTE_FIXTURE_SOCKET'):
        m.batch_for(a, fields(), 'remote-needs-live-mux', 'hummingbird', 4, time.time()+120)
    assert calls == [True]


def test_worst_case_eight_day_payload_and_block_padding_fit_finite_incoming_reserve():
    rows = fields(8)
    for row in rows:
        row['range']['end'] = row['range']['start']+2*m.MIB-1
    minimum = m.engine.minimum_storage(dict(fields=rows))
    independent_logical = 128*2*m.MIB+128*48*1024+256*1024
    independent_allocated = independent_logical+(3*128+16)*4096
    assert minimum == dict(logical_bytes=independent_logical, allocated_bytes=independent_allocated)
    assert independent_allocated < 320*m.MIB


def test_mixed_component_timing_cannot_masquerade_as_single_site_benchmark():
    records = [dict(pilot(4, 64), trial='L4'),
               dict(pilot(4, 80, site='hummingbird'), trial='H4'),
               dict(pilot(4, 1, count=32), trial='M8'),
               dict(pilot(4, 32, site='hummingbird', count=32), trial='M8')]
    trials = [dict(name='L4', fields=64, elapsed_seconds=64, combined_workers=4),
              dict(name='H4', fields=64, elapsed_seconds=80, combined_workers=4),
              dict(name='M8', fields=64, elapsed_seconds=32, combined_workers=8)]
    result = m.select_allocation(records, trials, 10000)
    assert result['predicted_single_seconds'] == 10000
    assert result['predicted_mixed_seconds'] == 5000
    assert result['production_site'] == 'mixed' and result['mixed_production_enabled'] is True


def test_single_site_selection_uses_full_durable_trial_elapsed_time():
    records = [dict(pilot(1, 1), trial='L1'), dict(pilot(2, 2), trial='L2'),
               dict(pilot(1, 3, site='hummingbird'), trial='H1')]
    trials = [dict(name='L1', fields=64, elapsed_seconds=128, combined_workers=1),
              dict(name='L2', fields=64, elapsed_seconds=64, combined_workers=2),
              dict(name='H1', fields=64, elapsed_seconds=256, combined_workers=1)]
    result = m.select_allocation(records, trials, 10000)
    assert result['local_workers'] == 2 and result['production_site'] == 'local'
    assert result['predicted_single_seconds'] == 10000


def test_fully_priced_dual_continuation_needs_six_gib_but_still_preserves_physical_floor(tmp_path, monkeypatch):
    a, root, store, old, _, _, free = admission_fixture(tmp_path, monkeypatch)
    a['remote_configuration'] = dict(fixture_only=True)
    a['control_allocated_cap_bytes'] = 128*m.MIB
    old['logical_bytes'] = 3_000_000_000
    preserved = dict(logical_bytes=4*m.MIB, allocated_bytes=6*m.MIB)
    monkeypatch.setattr(m, 'predecessor_usage', lambda _:preserved)
    monkeypatch.setattr(m, 'usage', lambda path:
        dict(logical_bytes=10*m.MIB, allocated_bytes=12*m.MIB) if Path(path) == root
        else dict(logical_bytes=0, allocated_bytes=0))
    remaining_logical = 2*m.GIB+512*m.MIB+128*m.MIB+320*m.MIB
    remaining_allocated = remaining_logical+128*m.MIB
    free[root] = 70*m.GIB+320*m.MIB+(128-12)*m.MIB
    free[store] = 30*m.GIB+320*m.MIB+remaining_allocated
    with pytest.raises(ValueError, match='PROSPECTIVE_JOINT_LOGICAL_CAP_FAILED'):
        m.admit(a, root, store, old, remaining_allocated, remaining_logical)
    a['joint_logical_cap_bytes'] = 6*m.GIB
    result = m.admit(a, root, store, old, remaining_allocated, remaining_logical)
    assert result['old_closed_logical_cap_bytes'] == 4*m.GIB
    assert result['prospective_joint_logical_cap_bytes'] == 6*m.GIB
    assert result['preserved_zero_issuance_predecessor'] == preserved
    free[store] -= 1
    with pytest.raises(ValueError, match='JOINT_VOLUME_RESERVE_FAILED'):
        m.admit(a, root, store, old, remaining_allocated, remaining_logical)
