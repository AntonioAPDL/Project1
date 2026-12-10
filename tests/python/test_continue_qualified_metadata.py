"""Local continuation fixtures; no network or actual metadata subprocesses."""
from datetime import timedelta
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2] / 'scripts/continue_qualified_metadata.py'
spec = importlib.util.spec_from_file_location('metadata_continuation_test', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
REAL_PREPARE = m.prepare


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))
    return m.identity(path)


@pytest.fixture
def f(tmp_path, monkeypatch):
    root = tmp_path / 'new'; root.mkdir()
    inventory = tmp_path / 'inventory'; inventory.mkdir()
    monkeypatch.setattr(m, 'ROOT', root)
    monkeypatch.setattr(m, 'OLD_META', inventory)
    clock = [m.REVIEW - timedelta(hours=1)]
    monkeypatch.setattr(m, 'now', lambda: clock[0])
    resources = SimpleNamespace(resource_snapshot=lambda *a, **k: {},
        admit_report=lambda *a: dict(allowed=True),
        admit_follow_on=lambda *a: dict(allowed=True))
    a = dict(source=m.identity(SOURCE), bridge_certificate={}, metadata_maximum_parents=9,
             metadata_maximum_new_attempts=18)
    path = root / 'authorization.json'; write(path, a)
    base = dict(inventory_root=str(inventory), partial_index_support=dict(runtime=str(tmp_path / 'oldindex')))
    p = dict(base=base, resources=resources)
    monkeypatch.setattr(m, 'validate', lambda _: a)
    monkeypatch.setattr(m, 'prepare', lambda _: p)
    return SimpleNamespace(root=root, inventory=inventory, clock=clock, resources=resources,
                           a=a, path=path, p=p, base=base)


def test_unsettled_waiter_does_no_acquisition_and_closes_at_review(f, monkeypatch):
    called = []
    monkeypatch.setattr(m, 'settlement', lambda _: None)
    monkeypatch.setattr(m, 'run_sample', lambda *_: called.append('forbidden'))
    sleeps = []
    def sleep(seconds):
        sleeps.append(seconds)
        f.clock[0] = m.REVIEW
    result = m.execute(f.path, sleeper=sleep)
    assert result['status'] == 'HOLD_SUPERVISORY_REVIEW_BOUND'
    assert sleeps == [300] and called == []
    report = m.read(result['receipt']['path'])
    assert report['registered_historical_metadata_parents'] == 960
    assert report['older_index_tasks_are_a_separate_inventory'] is True
    assert report['native_GRIB_GETs'] == report['model_fits_started'] == 0


def test_settled_sample_runs_once_under_shared_packet_lock(f, monkeypatch):
    ready = object(); monkeypatch.setattr(m, 'settlement', lambda _: ready)
    calls = []
    def sample(a, p, r):
        assert r is ready
        with pytest.raises(BlockingIOError):
            with m.packet_owner(f.root / '.packet.owner.lock'):
                pass
        calls.append('one unchanged sample')
        return write(f.root / 'sample.json', dict(status='BOUNDED_METADATA_SAMPLE_FINISHED'))
    # packet_owner's default is deliberately replaced to avoid any real runtime.
    original = m.packet_owner
    monkeypatch.setattr(m, 'packet_owner', lambda: original(f.root / '.packet.owner.lock'))
    # The nested test above supplies an explicit path, so adapt that signature too.
    monkeypatch.setattr(m, 'packet_owner', lambda path=None: original(path or f.root / '.packet.owner.lock'))
    monkeypatch.setattr(m, 'run_sample', sample)
    result = m.execute(f.path)
    assert result['status'] == 'BOUNDED_METADATA_SAMPLE_FINISHED' and len(calls) == 1
    with pytest.raises(ValueError, match='single use'):
        m.execute(f.path)
    assert len(calls) == 1


def test_busy_shared_packet_waits_without_sample(f, monkeypatch):
    monkeypatch.setattr(m, 'settlement', lambda _: object())
    calls = []; monkeypatch.setattr(m, 'run_sample', lambda *_: calls.append(1))
    def busy():
        raise BlockingIOError('other approved packet')
    monkeypatch.setattr(m, 'packet_owner', busy)
    def sleep(_):
        f.clock[0] = m.REVIEW
    result = m.execute(f.path, sleeper=sleep)
    assert result['status'] == 'HOLD_SUPERVISORY_REVIEW_BOUND' and not calls
    assert m.read(f.root / 'metadata_continuation_r01/status.json')['status'] == 'WAITING_SHARED_PACKET_OWNER'


def test_prior_metadata_run_or_ledger_refuses_zero_acquisition(f):
    (f.inventory / 'run=earlier').mkdir()
    with pytest.raises(ValueError, match='Prior metadata acquisition'):
        m.unused_inventory(f.base)
    (f.inventory / 'run=earlier').rmdir()
    (f.inventory / 'requests.jsonl').touch()
    with pytest.raises(ValueError, match='Prior metadata acquisition'):
        m.unused_inventory(f.base)


def test_shared_report_guard_refuses_before_marker(f):
    f.resources.admit_report = lambda *_: dict(allowed=False)
    with pytest.raises(ValueError, match='Shared report resource'):
        m.execute(f.path)
    assert not (f.root / 'metadata_continuation.used.json').exists()


def test_malformed_settlement_stops_without_launch(f, monkeypatch):
    def bad(_):
        raise ValueError('False PASS or unclosed ledger')
    monkeypatch.setattr(m, 'settlement', bad)
    monkeypatch.setattr(m, 'run_sample', lambda *_: pytest.fail('No child after false settlement'))
    result = m.execute(f.path)
    assert result['status'] == 'HOLD'
    assert 'False PASS' in m.read(result['receipt']['path'])['reason']['message']


def test_control_document_and_pending_replacement_caps(f):
    local = f.root / 'metadata_continuation_r01'; local.mkdir()
    m.save(local / 'status.json', dict(status='WAITING'), f.resources, replace=True, maximum=4096)
    with pytest.raises(ValueError, match='bounded document'):
        m.save(local / 'status.json', dict(data='x'*4096), f.resources, replace=True, maximum=4096)
    assert not (local / 'status.json.pending').exists()


def test_zero_handoff_does_not_accept_changed_old_status(f):
    expected = dict(kind='overnight_supervisor_zero_acquisition_handoff_v1', root_review_approved=True,
                    launch={}, authorization={}, status=dict(sha256='original'))
    f.a['old_supervisor_handoff'] = write(f.root / 'handoff.json', expected)
    current = dict(expected, status=dict(sha256='changed'), stopped_process=dict(alive=False), owner_lock_free=True)
    bridge = SimpleNamespace(validate_supervisor_handoff=lambda _: current)
    with pytest.raises(ValueError, match='status changed'):
        m.zero_handoffs(f.a, bridge)


def test_false_terminal_certificate_refuses_before_worker_load(f, monkeypatch):
    refs = {k: write(f.root / (k+'.json'), {}) for k in ('bridge', 'worker')}
    f.a['sources'] = refs
    def refuse(*_, **__):
        raise ValueError('Actual r02 native replay PASS required')
    monkeypatch.setattr(m, 'load', lambda *_: SimpleNamespace(validate_certificate=refuse))
    with pytest.raises(ValueError, match='native replay PASS'):
        REAL_PREPARE(f.a)


def test_run_sample_rechecks_review_before_any_child(f, monkeypatch):
    calls = []
    def original_run(a, r, resources):
        # Simulate a slow local guard/report crossing the review instant.
        f.clock[0] = m.REVIEW
        return private.invoke(['no-real-child'], f.root / 'forbidden.log', seconds=145)
    private = SimpleNamespace(invoke=lambda *_a, **_k: calls.append('forbidden'), run_metadata=original_run)
    bridge = SimpleNamespace(validate_certificate=lambda *_: {})
    p = dict(supervisor=private, resources=f.resources, bridge=bridge, base=f.base)
    monkeypatch.setattr(m, 'zero_handoffs', lambda *_: {})
    monkeypatch.setattr(m, 'unused_inventory', lambda *_: None)
    with pytest.raises(ValueError, match='before metadata child'):
        m.run_sample(f.a, p, {})
    assert calls == []


def test_derived_worker_authority_counts_all_four_roots_without_old_mutation(f):
    base = dict(additional_preparation_roots=[str(m.COMMON), str(m.COMMON.parent / 'common_input_qualification_20261209_r01')])
    original = list(base['additional_preparation_roots'])
    derived = m.derive_preparation_roots(base)
    assert base['additional_preparation_roots'] == original
    assert set(derived['additional_preparation_roots']) == set(original) | {str(m.OLDROOT), str(m.ROOT)}


def test_validated_initial_handoff_permits_new_approved_oldroot_outputs(f):
    expected = dict(kind='overnight_supervisor_zero_acquisition_handoff_v1', root_review_approved=True,
                    launch={}, authorization={}, status={}, stopped_process=dict(alive=False), owner_lock_free=True)
    ref = write(f.root / 'handoff.json', expected)
    f.a.update(old_supervisor_handoff=ref, old_metadata_authorization={}, old_metadata_launch={})
    calls = []
    bridge = SimpleNamespace(validate_supervisor_handoff=lambda actual: calls.append(actual) or expected,
        zero_metadata_waiter_handoff=lambda *_: dict(kind='closed_metadata_waiter'))
    # No re-run of the old supervisor's original empty-output gate is exposed.
    assert m.zero_handoffs(f.a, bridge)['kind'] == 'closed_metadata_waiter'
    assert calls == [ref]
