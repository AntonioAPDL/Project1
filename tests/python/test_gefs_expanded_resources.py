"""Sequential metadata reserves and immutable chunk boundaries; no provider I/O."""
from copy import deepcopy
import fcntl
import hashlib
import os
from pathlib import Path
from types import SimpleNamespace
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_expanded_resources as q
import gefs_native_resources as native
import gefs_successor_inventory as inventory


@pytest.fixture(autouse=True)
def pure_native(monkeypatch):
    # Pure tests use the maintained implementation, without requiring any of
    # the machine-specific, closed provider-acquisition artifacts.
    monkeypatch.setattr(q, '_native', lambda: native)


def use(logical=0, allocated=None, files=0, directories=0):
    if allocated is None:
        allocated = logical
    return dict(logical_bytes=logical, allocated_bytes=allocated,
        file_allocated_bytes=allocated, files=files, entries=files+directories)


def args():
    active = use(q.MIB, files=10, directories=3)
    return dict(free_bytes=100*q.GIB, candidate=use(3*q.GIB, files=2000),
        expanded=use(2*q.MIB, files=20, directories=6), metadata=active,
        controls=use(q.MIB, files=10, directories=3), closed_metadata=use(),
        current_chunk='2021-02', chunk_usage=active, incoming=0)


def test_exact_obligations_and_resource_only_flags():
    result = q.decision(**args())
    assert result['free_required'] == 71*q.GIB+320*q.MIB+q.CONTROL_PADDING+q.chunk_limits('2021-02')['allocation_padding_bytes']
    assert result['components']['untouched_free_reserve_bytes'] == 30*q.GIB
    assert result['components']['full_uncredited_campaign_reservation_bytes'] == 40*q.GIB
    assert result['components']['scratch_reservation_bytes'] == 320*q.MIB
    assert result['campaign_credit_bytes'] == result['actual_closed_bytes_removed'] == 0
    assert result['old_allowances_reset'] is False
    assert result['network_authorized'] is result['fitting_authorized'] is result['source_adopted'] is False


def test_reserve_counts_new_payload_growth_inside_union_once():
    before = q.decision(**args())
    values = args(); growth = 10*q.MIB
    for key in ('candidate', 'expanded', 'controls'):
        values[key]['logical_bytes'] += growth
        values[key]['allocated_bytes'] += growth
        values[key]['file_allocated_bytes'] += growth
    after = q.decision(**values)
    assert before['free_required']-after['free_required'] == growth


def test_union_credits_only_minimum_measured_logical_and_allocated():
    values = args(); values['candidate']['allocated_bytes'] -= 4096
    values['candidate']['file_allocated_bytes'] -= 4096
    assert q.decision(**values)['free_required']-q.decision(**args())['free_required'] == 4096


def test_pending_exposure_and_exact_free_boundary():
    values = args(); values['incoming'] = 4097
    result = q.decision(**values)
    assert result['free_required']-q.decision(**args())['free_required'] == 8192+65536
    values['free_bytes'] = result['free_required']
    assert q.decision(**values)['headroom_bytes'] == 0
    values['free_bytes'] -= 1
    with pytest.raises(ValueError, match='free-space'):
        q.decision(**values)


@pytest.mark.parametrize('failure', ['candidate', 'logical', 'physical', 'metadata', 'controls',
    'files', 'directories', 'control_files', 'control_directories', 'chunk_files',
    'chunk_directories', 'pending', 'negative', 'boolean', 'float', 'metadata_gap',
    'missing_chunk', 'chunk_undeclared', 'bad_month'])
def test_each_actual_cap_and_domain_is_binding(failure):
    v = args()
    if failure == 'candidate': v['candidate'] = use(4*q.GIB+1)
    elif failure == 'logical': v['expanded'] = use(q.LOGICAL_CAP+1)
    elif failure == 'physical': v['expanded'] = use(q.MIB, q.PHYSICAL_CAP+1)
    elif failure == 'metadata': v['metadata']['logical_bytes'] = q.METADATA_CAP+1
    elif failure == 'controls': v['controls']['logical_bytes'] = q.CONTROL_CAP+1
    elif failure == 'files': v['expanded']['files'] = q.FILE_CAP+1
    elif failure == 'directories': v['expanded']['entries'] = v['expanded']['files']+q.DIRECTORY_CAP+1
    elif failure == 'control_files': v['controls'] = use(files=q.CONTROL_FILE_CAP+1)
    elif failure == 'control_directories': v['controls'] = use(directories=q.CONTROL_DIRECTORY_CAP+1)
    elif failure == 'chunk_files': v['chunk_usage'] = v['metadata'] = use(files=513)
    elif failure == 'chunk_directories': v['chunk_usage'] = v['metadata'] = use(directories=9)
    elif failure == 'pending': v['incoming'] = q.PENDING_CAP+1
    elif failure == 'negative': v['incoming'] = -1
    elif failure == 'boolean': v['free_bytes'] = True
    elif failure == 'float': v['candidate']['files'] = 1.0
    elif failure == 'metadata_gap': v['metadata'] = use(2*q.MIB)
    elif failure == 'missing_chunk': v['chunk_usage'] = None
    elif failure == 'chunk_undeclared': v['current_chunk'] = None
    elif failure == 'bad_month': v['current_chunk'] = '2021-13'
    with pytest.raises(ValueError): q.decision(**v)


@pytest.mark.parametrize('name,count', [('pilot',33), ('2021-01',249), ('2021-00',1),
    ('2021-13',1), ('../2021-01',1), ('2021-01',True), ('2021-01',0)])
def test_chunk_names_and_parent_bounds(name, count):
    with pytest.raises(ValueError): q.chunk_limits(name, count)


def test_closed_chunk_releases_only_its_future_padding():
    before = q.decision(**args())
    values = args(); values['closed_metadata'] = values['metadata']
    values['current_chunk'] = values['chunk_usage'] = None
    after = q.decision(**values)
    assert before['free_required']-after['free_required'] == q.chunk_limits('2021-02')['allocation_padding_bytes']
    assert after['candidate'] == before['candidate']
    assert after['metadata'] == before['metadata']
    assert after['actual_closed_bytes_removed'] == 0


def test_only_next_chunk_padding_and_not_full_history_padding_is_reserved():
    values = args(); values['closed_metadata'] = use(50*q.MIB, files=4000, directories=40)
    values['metadata'] = q._sum(values['metadata'], values['closed_metadata'])
    result = q.decision(**values)
    assert result['components']['active_chunk_future_allocation_padding_bytes'] == 512*4096+8*65536
    assert result['components']['control_future_allocation_padding_bytes'] == 4*q.MIB


def test_empty_metadata_is_valid_without_active_chunk():
    values = args(); values['metadata'] = use(); values['chunk_usage'] = None
    values['current_chunk'] = None
    assert q.decision(**values)['status'] == 'ALLOW'


def simple_helper(tmp_path):
    def dedup(values):
        roots = sorted(set(Path(value) for value in values), key=lambda p: (len(p.parts), str(p)))
        return [value for value in roots if not any(parent in value.parents for parent in roots)]
    return SimpleNamespace(BASE=tmp_path, dedup_roots=dedup)


def test_chunk_root_directory_is_counted_once_and_empty_metadata_is_control(tmp_path):
    helper = simple_helper(tmp_path); root = tmp_path/'run'; root.mkdir()
    metadata = root/'metadata'; metadata.mkdir()
    idx = inventory.Inventory(helper, {'expanded':[str(root)], 'expanded_metadata':[str(metadata)]}, [str(root)])
    measured = q._metadata_usage(idx, root)
    assert measured == use()
    chunk = metadata/'chunk=2021-01'; chunk.mkdir()
    (chunk/'indexes').mkdir(); (chunk/'indexes'/'one.idx').write_bytes(b'abc')
    idx = inventory.Inventory(helper, {'expanded':[str(root)], 'expanded_metadata':[str(metadata)]}, [str(root)])
    chunk_idx = q._chunk_inventory(inventory, helper, root, '2021-01')
    assert q._metadata_usage(idx, root) == q._chunk_usage(chunk_idx, root, '2021-01')
    assert q._chunk_usage(chunk_idx, root, '2021-01')['entries'] == 3


def test_metadata_subtree_accepts_only_declared_exact_chunks(tmp_path):
    root = tmp_path/'run'; root.mkdir(); (root/'metadata').mkdir()
    (root/'metadata'/'chunk=pilot').mkdir()
    q._metadata_chunks(root, {'pilot'})
    with pytest.raises(ValueError, match='Undeclared'):
        q._metadata_chunks(root, {'2021-01'})
    (root/'metadata'/'other').write_bytes(b'no')
    with pytest.raises(ValueError, match='Undeclared'):
        q._metadata_chunks(root, {'pilot'})


def test_metadata_subtree_rejects_symlinks(tmp_path):
    root = tmp_path/'run'; root.mkdir(); target = tmp_path/'target'; target.mkdir()
    (root/'metadata').symlink_to(target)
    with pytest.raises(ValueError): q._metadata_chunks(root, set())


def test_immutable_chunk_fingerprint_detects_same_size_content_rewrite(tmp_path):
    helper = simple_helper(tmp_path); root = tmp_path/'run'
    chunk = root/'metadata'/'chunk=2021-01'; chunk.mkdir(parents=True)
    source = chunk/'one'; source.write_bytes(b'abc')
    before = q._chunk_inventory(inventory, helper, root, '2021-01')
    source.write_bytes(b'xyz')
    after = q._chunk_inventory(inventory, helper, root, '2021-01')
    assert before.full('chunk') == after.full('chunk')
    assert before.fingerprint != after.fingerprint


def test_hot_guard_requires_actual_three_original_flocks(tmp_path):
    streams = [(tmp_path/str(i)).open('wb') for i in range(3)]
    paths = [str(Path(stream.name)) for stream in streams]
    try:
        with pytest.raises(ValueError, match='actual three original FLOCKs'):
            native._hot_locks(paths)
        for stream in streams:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert set(native._hot_locks(paths)) == set(paths)
        fcntl.flock(streams[-1].fileno(), fcntl.LOCK_UN)
        with pytest.raises(ValueError): native._hot_locks(paths)
    finally:
        for stream in streams: stream.close()


def test_profile_caps_or_adoption_flags_cannot_change(tmp_path, monkeypatch):
    monkeypatch.setattr(q, 'identity', lambda path: {'path':str(path)})
    profile = dict(kind='gefs_expanded_closed_resource_profile_v1',new_root=str(q.NEW_ROOT),
        resource_source={'path':str(Path(q.__file__).resolve())}, closed_chunks={},
        caps=dict(logical_bytes=q.LOGICAL_CAP, allocated_bytes=q.PHYSICAL_CAP,
            metadata_bytes=q.METADATA_CAP, control_bytes=q.CONTROL_CAP, files=q.FILE_CAP,
            directories=q.DIRECTORY_CAP, pending_bytes=q.PENDING_CAP, maximum_chunks=q.MAX_CHUNKS), **q.FLAGS)
    assert q._profile(profile) is profile
    for key, change in [('fitting_authorized',True), ('source_adopted',True), ('network_authorized',True)]:
        invalid = deepcopy(profile); invalid[key] = change
        with pytest.raises(ValueError): q._profile(invalid)
    invalid = deepcopy(profile); invalid['caps']['logical_bytes'] += 1
    with pytest.raises(ValueError): q._profile(invalid)


def test_resource_source_has_no_http_credentials_process_launch_or_signal_interface():
    source = Path(q.__file__).read_text()
    assert 'import requests' not in source and 'import urllib' not in source
    assert 'import subprocess' not in source and 'os.kill(' not in source
    assert 'credential' not in source.lower()


def guard_fixture(tmp_path, monkeypatch):
    helper = simple_helper(tmp_path)
    root = tmp_path/'run'; root.mkdir()
    old = tmp_path/'closed'; old.mkdir(); (old/'preserved').write_bytes(b'old')
    groups = {'aggregate_candidate':[str(old),str(root)], 'expanded':[str(root)],
        'expanded_metadata':[str(root/'metadata')]}
    initial = inventory.Inventory(helper, groups, [str(root)])
    context = (None, inventory, helper, None, None, None, None)
    adapter = SimpleNamespace(FIELDS=native.FIELDS, usage=native.usage, _sum=native._sum,
        _context=lambda _: (None,context), _hot_locks=native._hot_locks,
        _closed_process=native._closed_process)
    monkeypatch.setattr(q, '_native', lambda:adapter)
    monkeypatch.setattr(q, '_profile', lambda value:value)
    monkeypatch.setattr(q, 'checked', lambda ref, maximum=16*q.MIB:Path(ref['path']))
    monkeypatch.setattr(q, '_old_logical', lambda *a: {'all_old_logical_and_ancestral_checks_reexecuted':True})
    monkeypatch.setattr(q.shutil, 'disk_usage', lambda _:SimpleNamespace(free=100*q.GIB))
    profile = dict(new_root=str(root), scope_plan={'path':str(root/'plan')},
        closed_native=dict(refs={}, processes=[], native_profile=dict(old_authority={'path':str(old/'authority')},
            old_closed_packet=dict(refs={}, processes=[]))), groups=groups,
        old_closed_fingerprint=initial.fingerprint,
        closed_candidate=native._sum(initial.full('aggregate_candidate'),initial.full('expanded'),-1),
        closed_chunks={}, lock_paths=[str(tmp_path/('owner%d'%i)) for i in range(3)])
    return profile, root, old


def test_full_guard_verifies_closed_tree_before_retiring_any_future_padding(tmp_path, monkeypatch):
    profile, root, old = guard_fixture(tmp_path, monkeypatch)
    result = q.guard(profile, full=True)
    assert result['full_closed_tree_revalidated'] is True
    assert result['all_old_logical_and_ancestral_checks_reexecuted'] is True
    (old/'preserved').write_bytes(b'new')
    with pytest.raises(ValueError, match='Closed old resource tree changed'):
        q.guard(profile, full=True)


def test_hot_guard_fails_without_actual_locks_and_passes_with_them(tmp_path, monkeypatch):
    profile, root, old = guard_fixture(tmp_path, monkeypatch)
    streams = [Path(path).open('wb') for path in profile['lock_paths']]
    try:
        with pytest.raises(ValueError, match='actual three original FLOCKs'):
            q.guard(profile, full=False, current_chunk='pilot')
        for stream in streams:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = q.guard(profile, full=False, current_chunk='pilot')
        assert result['full_closed_tree_revalidated'] is False
        assert result['actual_three_original_FLOCKs_required_for_hot_check'] is True
        assert result['fresh_free_space_observed'] is True
    finally:
        for stream in streams: stream.close()


def test_full_guard_requires_observed_physical_process_closure(tmp_path, monkeypatch):
    profile, root, old = guard_fixture(tmp_path, monkeypatch)
    profile['closed_native']['processes'] = [dict(pid=os.getpid(),
        start_ticks=int(Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19]))]
    with pytest.raises(ValueError, match='old native process remains live'):
        q.guard(profile, full=True)


def test_independent_chunk_acceptance_freezes_bytes_and_cannot_reopen(tmp_path, monkeypatch):
    import json
    profile, root, old = guard_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(q, 'read', native.read)
    chunk = root/'metadata'/'chunk=pilot'; chunk.mkdir(parents=True)
    receipt = chunk/'receipt.json'; receipt.write_text('{}\n')
    source = root/'entry.py'; source.write_text('pass\n')
    accepted = chunk/'accepted.json'
    value = dict(kind='gefs_expanded_metadata_chunk_acceptance_v1', status='PASS',
        chunk='pilot', parents=32, plan=profile['scope_plan'],
        receipt=native.identity(receipt), source=native.identity(source),
        source_adopted=False, input_release_promoted=False, fitting_authorized=False)
    accepted.write_text(json.dumps(value)+'\n')
    new = q.close_chunk(profile, 'pilot', native.identity(accepted), 32)
    assert not profile['closed_chunks']
    assert new['closed_chunks']['pilot']['parents'] == 32
    q.guard(new, full=True)
    with pytest.raises(ValueError, match='Immutable chunk cannot reopen'):
        q.guard(new, full=True, current_chunk='pilot')
    receipt.write_text('{"changed":true}\n')
    with pytest.raises(ValueError, match='Closed metadata chunk changed'):
        q.guard(new, full=True)


@pytest.mark.parametrize('bad', ['parents', 'plan', 'status', 'source_adopted', 'fitting_authorized'])
def test_chunk_acceptance_rejects_mismatch_or_scientific_promotion(tmp_path, monkeypatch, bad):
    import json
    profile, root, old = guard_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(q, 'read', native.read)
    chunk = root/'metadata'/'chunk=pilot'; chunk.mkdir(parents=True)
    value = dict(kind='gefs_expanded_metadata_chunk_acceptance_v1', status='PASS', chunk='pilot',
        parents=32, plan=profile['scope_plan'], source_adopted=False,
        input_release_promoted=False, fitting_authorized=False)
    value[bad] = {'parents':31, 'plan':{}, 'status':'HOLD', 'source_adopted':True,
                  'fitting_authorized':True}[bad]
    accepted = chunk/'accepted.json'; accepted.write_text(json.dumps(value)+'\n')
    with pytest.raises(ValueError): q.close_chunk(profile, 'pilot', native.identity(accepted), 32)
