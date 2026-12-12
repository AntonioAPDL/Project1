"""Native finite reserve invariants; no provider traffic or actual mutation."""
import hashlib
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_native_resources as q


def usage(logical=0, allocated=None, files=0, directories=0):
    allocated = logical if allocated is None else allocated
    return dict(logical_bytes=logical, allocated_bytes=allocated,
        file_allocated_bytes=allocated, files=files, entries=files+directories)


def values():
    return dict(free_bytes=100*q.GIB, candidate=usage(2*q.GIB, files=1000),
        native=usage(10*q.MIB, files=64, directories=4), incoming=0, control_bytes=q.MIB,
        inherited_components=dict(untouched_free_reserve_bytes=30*q.GIB,
            full_uncredited_campaign_reservation_bytes=40*q.GIB,
            unused_candidate_union_bytes=2*q.GIB, scratch_reservation_bytes=320*q.MIB,
            metadata_allocation_padding_bytes=800*4096+12*65536,
            new_control_full_physical_allocation_bytes=4*q.MIB,
            incoming_physical_exposure_bytes=0))


def test_all_prior_obligations_and_exact_new_allocation_preserved():
    result = q.native_decision(**values())
    assert result['free_required'] == sum(values()['inherited_components'].values())+18*q.MIB
    assert result['components']['untouched_free_reserve_bytes'] == 30*q.GIB
    assert result['components']['full_uncredited_campaign_reservation_bytes'] == 40*q.GIB
    assert result['components']['scratch_reservation_bytes'] == 320*q.MIB
    assert result['old_logical_caps_preserved'] is True
    assert result['old_grants_renewed'] is False
    assert result['fitting_authorized'] is False


def test_native_growth_uses_already_reserved_union_capacity_once():
    before = q.native_decision(**values())
    args = values(); args['native'] = usage(110*q.MIB, files=1000)
    args['candidate'] = usage(2*q.GIB+100*q.MIB, files=2000)
    after = q.native_decision(**args)
    assert before['free_required']-after['free_required'] == 100*q.MIB


def test_candidate_credit_uses_minimum_actual_logical_and_allocated():
    args = values(); args['candidate']['allocated_bytes'] -= q.MIB
    args['candidate']['file_allocated_bytes'] -= q.MIB
    assert q.native_decision(**args)['free_required']-q.native_decision(**values())['free_required'] == q.MIB


def test_exact_fresh_free_boundary_and_pending_allocation():
    args = values(); args['incoming'] = 4097
    result = q.native_decision(**args)
    assert result['free_required']-q.native_decision(**values())['free_required'] == 8192+65536
    args['free_bytes'] = result['free_required']
    assert q.native_decision(**args)['headroom_bytes'] == 0
    args['free_bytes'] -= 1
    with pytest.raises(ValueError, match='free-space'):
        q.native_decision(**args)


@pytest.mark.parametrize('failure', ['candidate', 'logical', 'physical', 'controls', 'files',
    'directories', 'padding', 'pending', 'old_floor', 'old_campaign', 'old_scratch', 'old_padding',
    'old_control', 'old_incoming', 'free_boolean', 'file_float'])
def test_each_logical_and_physical_bound_is_binding(failure):
    args = values()
    if failure == 'candidate': args['candidate'] = usage(4*q.GIB+1)
    elif failure == 'logical': args['native'] = usage(q.NATIVE_LOGICAL_CAP+1)
    elif failure == 'physical': args['native'] = usage(q.MIB, q.NATIVE_PHYSICAL_CAP+1)
    elif failure == 'controls': args['control_bytes'] = q.CONTROL_CAP+1
    elif failure == 'files': args['native'] = usage(q.MIB, files=q.FILE_CAP+1)
    elif failure == 'directories': args['native'] = usage(q.MIB, directories=q.DIRECTORY_CAP+1)
    elif failure == 'padding': args['native'] = usage(q.MIB, q.MIB+q.ALLOCATION_PADDING+1)
    elif failure == 'pending': args['incoming'] = q.PENDING_CAP+1
    elif failure == 'old_floor': args['inherited_components']['untouched_free_reserve_bytes'] -= 1
    elif failure == 'old_campaign': args['inherited_components']['full_uncredited_campaign_reservation_bytes'] -= 1
    elif failure == 'old_scratch': args['inherited_components']['scratch_reservation_bytes'] -= 1
    elif failure == 'old_padding': args['inherited_components']['metadata_allocation_padding_bytes'] -= 1
    elif failure == 'old_control': args['inherited_components']['new_control_full_physical_allocation_bytes'] -= 1
    elif failure == 'old_incoming': args['inherited_components']['incoming_physical_exposure_bytes'] = 1
    elif failure == 'free_boolean': args['free_bytes'] = True
    elif failure == 'file_float': args['native']['files'] = 3.0
    with pytest.raises(ValueError): q.native_decision(**args)


def test_identity_rejects_symlink_hardlink_and_changed_content(tmp_path):
    source = tmp_path/'source'; source.write_bytes(b'bounded')
    ref = q.identity(source)
    assert ref['sha256'] == hashlib.sha256(b'bounded').hexdigest()
    alias = tmp_path/'alias'; alias.symlink_to(source)
    with pytest.raises(ValueError): q.identity(alias)
    source.write_bytes(b'changed')
    with pytest.raises(ValueError): q.checked(ref)
    alias.unlink(); os.link(source, alias)
    with pytest.raises(ValueError): q.identity(source)


@pytest.mark.parametrize('raw', [b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}'])
def test_read_rejects_duplicate_or_nonfinite_json(tmp_path, raw):
    path = tmp_path/'value'; path.write_bytes(raw)
    with pytest.raises(ValueError): q.read(path)


def test_padded_closed_evidence_read_is_explicit(tmp_path):
    path = tmp_path/'padded'; path.write_bytes(b'{"closed":true}\n\0\0')
    assert q.read(path, padded=True) == {'closed': True}
    with pytest.raises(ValueError): q.read(path)


def test_closed_pid_reuse_does_not_signal_or_adopt_process():
    assert q._closed_process({'pid': 2147483647, 'start_ticks': 1}) is True
    own = Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()
    import os
    assert q._closed_process({'pid': os.getpid(), 'start_ticks': int(own[19])}) is False
    assert q._closed_process({'pid': os.getpid(), 'start_ticks': int(own[19])+1}) is True


def test_read_only_module_has_no_http_or_process_launch_interface():
    source = Path(q.__file__).read_text()
    assert 'import urllib' not in source and 'import requests' not in source
    assert 'import subprocess' not in source and 'os.kill(' not in source


def test_only_exact_content_addressed_native_directories_receive_credit(tmp_path):
    exact = tmp_path/'pilot'/'native'; exact.mkdir(parents=True)
    payload = exact/('a'*64+'.grib2'); payload.write_bytes(b'x'*100)
    elsewhere = tmp_path/('b'*64+'.grib2'); elsewhere.write_bytes(b'y'*50)
    assert q._control_bytes(tmp_path, usage(150)) == 50
    payload.rename(exact/'wrong.grib2')
    with pytest.raises(ValueError, match='Undeclared entry'):
        q._control_bytes(tmp_path, usage(150))


def test_raw_classification_rejects_alias_or_overlarge_field(tmp_path):
    exact = tmp_path/'remaining'/'native'; exact.mkdir(parents=True)
    payload = exact/('a'*64+'.grib2'); payload.write_bytes(b'x'*20)
    alias = tmp_path/'alias'; os.link(payload, alias)
    with pytest.raises(ValueError, match='bounded unaliased'):
        q._control_bytes(tmp_path, usage(40))
    alias.unlink()
    with payload.open('wb') as stream: stream.truncate(q.PENDING_CAP+1)
    with pytest.raises(ValueError, match='bounded unaliased'):
        q._control_bytes(tmp_path, usage(q.PENDING_CAP+1))


def test_hot_checks_require_actual_current_process_exclusive_locks(tmp_path):
    import fcntl
    paths = [tmp_path/('owner%d.lock' % i) for i in range(3)]
    streams = [path.open('wb') for path in paths]
    try:
        with pytest.raises(ValueError, match='actual three original FLOCKs'):
            q._hot_locks([str(path) for path in paths])
        for stream in streams:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = q._hot_locks([str(path) for path in paths])
        assert set(result) == {str(path) for path in paths}
        assert set(result.values()) == {stream.fileno() for stream in streams}
        fcntl.flock(streams[-1].fileno(), fcntl.LOCK_UN)
        with pytest.raises(ValueError, match='actual three original FLOCKs'):
            q._hot_locks([str(path) for path in paths])
    finally:
        for stream in streams: stream.close()
