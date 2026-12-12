"""Independent resource-policy and late-admission seams; no runtime inventory."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import gefs_partial_resources as q
from test_gefs_partial_resources import values, usage


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError('No live provider or resource scan in independent fixtures')
    monkeypatch.setattr(socket, 'socket', denied)
    monkeypatch.setattr(socket, 'create_connection', denied)
    monkeypatch.setattr(socket, 'getaddrinfo', denied)


def test_pure_union_retains_inputs_and_grants_no_provider_or_scientific_permission():
    args = values()
    before = deepcopy(args)
    result = q.union_decision(**args)
    assert args == before
    assert result['components']['untouched_free_reserve_bytes'] == 30 * q.GIB
    assert result['components']['full_uncredited_campaign_reservation_bytes'] == 40 * q.GIB
    assert result['components']['scratch_reservation_bytes'] == 320 * q.MIB
    assert result['campaign_occupancy_measured'] is False and result['campaign_credit_bytes'] == 0
    assert result['metadata_HTTP_authorized_by_resource_authority'] is False
    assert result['old_allowances_reset'] is result['old_authorities_mutated'] is False


def test_distinct_pending_exposures_share_one_exact_cap_not_two_caps():
    args = values()
    result = q.union_decision(**args, incoming=q.MIB // 2, packet_incoming=q.MIB // 2)
    assert result['components']['incoming_physical_exposure_bytes'] == q.MIB + 65536
    with pytest.raises(ValueError):
        q.union_decision(**args, incoming=q.MIB // 2, packet_incoming=q.MIB // 2 + 1)


@pytest.mark.parametrize('change', ['files_shrank', 'directories_shrank', 'entries_less_than_files'])
def test_missing_old_metadata_cannot_supply_growth_credit(change):
    args = values()
    if change == 'files_shrank': args['metadata']['files'] = args['baseline_metadata']['files'] - 1
    elif change == 'directories_shrank':
        args['metadata']['entries'] = args['metadata']['files'] + 9
    else: args['metadata']['entries'] = args['metadata']['files'] - 1
    with pytest.raises(ValueError): q.union_decision(**args)


@pytest.mark.parametrize('raw', [b'{"x":1,"x":1}', b'{"x":NaN}', b'{"unused":1e999}'])
def test_resource_json_refuses_ambiguous_or_nonfinite_values_before_use(tmp_path, raw):
    path = tmp_path / 'synthetic.json'
    path.write_bytes(raw)
    with pytest.raises(ValueError): q.read(path, 1024)


def test_json_read_after_identity_is_still_bounded(tmp_path, monkeypatch):
    path = tmp_path / 'synthetic.json'
    path.write_bytes(b'{}')
    reference = q.identity(path)
    calls = []
    class Stream(io.BytesIO):
        def read(self, count=-1):
            calls.append(count)
            assert count == 65
            return super().read(count)
    original_open = Path.open
    monkeypatch.setattr(q, 'identity', lambda *args, **kwargs: reference)
    def opened(p, *args, **kwargs):
        if p == path: return Stream(b'{}' + b'X' * 1024)
        return original_open(p, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', opened)
    with pytest.raises(ValueError): q.read(path, 64)
    assert calls == [65]


def test_failed_cold_diagnosis_creates_no_new_namespace(tmp_path, monkeypatch):
    root = tmp_path / 'new_controls'
    monkeypatch.setattr(q, 'NEW_ROOT', root)
    monkeypatch.setattr(q, 'diagnose', lambda *args: (_ for _ in ()).throw(ValueError('COLD_HOLD')))
    with pytest.raises(ValueError, match='COLD_HOLD'): q.admit(tmp_path / 'spec.json')
    assert not root.exists()


def context_fixture(monkeypatch, old_error=None, outer_error=None):
    calls = []
    def capacity(*args):
        calls.append('OLD_CAPACITY')
        if old_error: raise ValueError(old_error)
        return dict(status='ALLOW')
    def outer(*args):
        calls.append('OUTER_LOGICAL')
        if outer_error: raise ValueError(outer_error)
        return dict(status='ALLOW')
    resources = SimpleNamespace(capacity_decide=capacity)
    engine = SimpleNamespace(_outer_decide=outer)
    helper = SimpleNamespace(ALLOCATIONS={'monitor': 32 * q.MIB})
    prior = dict(projected_candidate_upper_bound=0)
    baseline = dict(producer_profile={'output_root': '/fictional/old'})
    spec = dict(output_roots=['/fictional/new'], control_cap_bytes=4*q.MIB,
        metadata_file_growth_cap=800, metadata_directory_growth_cap=12,
        pending_write_cap_bytes=q.MIB)
    measured = values()
    groups = {'aggregate_candidate': measured['candidate'], 'metadata': measured['metadata'],
              'new_control': measured['new_control'], 'superseded_setup': usage()}
    index = SimpleNamespace(packet_usage=lambda: {}, full=lambda name: groups[name])
    monkeypatch.setattr(q, '_fresh_prior', lambda *args: prior)
    monkeypatch.setattr(q.shutil, 'disk_usage', lambda *args: SimpleNamespace(free=100*q.GIB))
    return (resources, engine, helper, baseline, {}, {}, {}), spec, prior, index, measured['baseline_metadata'], calls


def test_only_exact_old_physical_hold_can_be_superseded(monkeypatch):
    ctx, spec, prior, index, baseline, calls = context_fixture(monkeypatch,
        old_error='Dynamic unused-capacity free-space reserve does not fit')
    result = q._logical_and_union(ctx, spec, prior, index, baseline, 0, 0)
    assert calls == ['OLD_CAPACITY', 'OUTER_LOGICAL']
    assert result['old_additive_physical_verdict'] == 'HOLD_ADDITIVE_RESERVE'
    assert result['all_old_logical_and_ancestral_packet_checks_reexecuted'] is True


@pytest.mark.parametrize('which', ['old_ancestral_cap', 'outer_logical_cap'])
def test_logical_or_ancestral_failure_never_reaches_new_physical_verdict(monkeypatch, which):
    ctx, spec, prior, index, baseline, calls = context_fixture(monkeypatch,
        old_error='ANCESTRAL_PACKET_CAP_EXCEEDED' if which == 'old_ancestral_cap' else None,
        outer_error='OUTER_LOGICAL_CAP_EXCEEDED' if which == 'outer_logical_cap' else None)
    monkeypatch.setattr(q, 'union_decision', lambda **kwargs: pytest.fail('Logical failure cannot become a physical ALLOW'))
    with pytest.raises(ValueError): q._logical_and_union(ctx, spec, prior, index, baseline, 0, 0)
    assert calls == (['OLD_CAPACITY'] if which == 'old_ancestral_cap' else ['OLD_CAPACITY', 'OUTER_LOGICAL'])


def test_parent_admission_rechecks_authority_after_expensive_inventory(tmp_path, monkeypatch):
    diagnosis = dict(groups={}, dynamic_roots=[], immutable_fingerprint='UNCHANGED', cold_prior={},
                     values={'metadata': usage()})
    authority = dict(cold_diagnosis=diagnosis)
    calls = []
    def checked(*args):
        calls.append('AUTHORITY')
        if len(calls) > 1: raise ValueError('CHANGED_DURING_SCAN')
        return authority, {}
    engine = SimpleNamespace(Inventory=lambda *args: SimpleNamespace(fingerprint='UNCHANGED', entries=2))
    monkeypatch.setattr(q, '_authority', checked)
    monkeypatch.setattr(q, '_context', lambda: (None, engine, None))
    monkeypatch.setattr(q, '_logical_and_union', lambda *args: dict(status='ALLOW'))
    with pytest.raises(ValueError, match='CHANGED_DURING_SCAN'):
        q.check_admission(tmp_path / 'authority.json')
    assert calls == ['AUTHORITY', 'AUTHORITY']


def test_session_rejects_owner_before_scanning_resource_tree(tmp_path, monkeypatch):
    engine = SimpleNamespace(Inventory=lambda *args: pytest.fail('No inventory after missing owner'))
    monkeypatch.setattr(q, '_authority', lambda *args: ({'cold_diagnosis': {}}, {}))
    monkeypatch.setattr(q, '_context', lambda: (None, engine, None))
    monkeypatch.setattr(q.Session, '_check', lambda self: (_ for _ in ()).throw(ValueError('OWNER_NOT_HELD')))
    with pytest.raises(ValueError, match='OWNER_NOT_HELD'):
        q.Session(tmp_path / 'authority.json', {}, q.OUTPUT_ROOTS[0])


def test_session_lost_lock_after_inventory_cannot_return_allow(tmp_path, monkeypatch):
    session = object.__new__(q.Session)
    session.authority = dict(cold_diagnosis=dict(groups={}, cold_prior={}, values={'metadata': usage()}))
    session.spec = {}; session.dynamic = (); session.fingerprint = 'UNCHANGED'; session.guard_seconds = []
    engine = SimpleNamespace(Inventory=lambda *args: SimpleNamespace(fingerprint='UNCHANGED', entries=2))
    session.context = (None, engine, None)
    calls = []
    def owner():
        calls.append(True)
        return dict(pid=123, locks='ORIGINAL' if len(calls) == 1 else 'CHANGED')
    monkeypatch.setattr(session, '_check', owner)
    monkeypatch.setattr(q, '_logical_and_union', lambda *args: dict(status='ALLOW'))
    with pytest.raises(ValueError, match='Owned source or original locks changed'):
        session.guard(1)
    assert len(calls) == 2 and session.guard_seconds == []
