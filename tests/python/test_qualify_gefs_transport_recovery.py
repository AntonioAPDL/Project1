"""Offline recovery control tests; no network and no original campaign writes."""
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / 'scripts' / 'qualify_gefs_transport_recovery.py'
SPEC = importlib.util.spec_from_file_location('gefs_recovery_qualification_test', SCRIPT)
m = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(m)


@pytest.fixture
def world(tmp_path, monkeypatch):
    campaign = tmp_path / 'gefs_remaining_origins_20261208_r01'
    control = tmp_path / 'previous_controller'; runtime = tmp_path / 'gefs_recovery'
    for folder in (campaign / 'sources', control, runtime):
        folder.mkdir(parents=True)
    (runtime / 'source_binding.json').write_text('{}')
    monkeypatch.setattr(m, 'CAMPAIGN', campaign); monkeypatch.setattr(m, 'PREVIOUS_CONTROL', control)
    monkeypatch.setattr(m, 'RUNTIME', runtime)
    def denied(*args, **kwargs):
        pytest.fail('Recovery runner test attempted network')
    monkeypatch.setattr(socket.socket, 'connect', denied)
    monkeypatch.setattr(socket, 'create_connection', denied)
    return campaign, control, runtime


def test_default_offline_plan_has_no_mutation_or_subprocess(world, monkeypatch, capsys):
    campaign, control, runtime = world
    before = sorted(str(path) for path in runtime.rglob('*'))
    monkeypatch.setattr(m.subprocess, 'Popen', lambda *a, **k: pytest.fail('Offline plan launched child'))
    assert m.main([]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value['network_requests'] == value['model_fits_started'] == 0
    assert value['stages'] == {
        'stage20': {'maximum_new_requests': 20, 'retry_enabled': False},
        'stage200': {'maximum_new_requests': 200, 'retry_enabled': True},
        'stage1000': {'maximum_new_requests': 1000, 'retry_enabled': True}}
    assert before == sorted(str(path) for path in runtime.rglob('*'))


def test_lifetime_prefix_mutation_is_detected_instead_of_reset(world):
    campaign, _, _ = world
    p = campaign / 'requests.jsonl'; p.write_text('{"event":"request_complete","request_id":"a"}\n')
    previous = m.identity(p)
    with p.open('a') as stream:
        stream.write('{"event":"request_error","request_id":"b"}\n')
    assert len(m.ledger_delta(previous)) == 1
    p.write_text('x' * previous['bytes'])
    with pytest.raises(ValueError, match='prefix changed'):
        m.ledger_delta(previous)


def test_only_complete_last_attempt_can_turn_diagnostic_cap_into_planned_stop():
    events = [{'event': 'request', 'request_id': 'a'}, {'event': 'request_error', 'request_id': 'a'},
              {'event': 'request', 'request_id': 'a'}, {'event': 'request_complete', 'request_id': 'a'}]
    delta = m.delta_summary(events)
    assert delta['failed_attempts'] == 1 and delta['successful_exact_requests'] == 1
    assert m.classify_completion(ValueError(m.CAP_ERROR), 2, 2, delta) == 'PLANNED_QUALIFICATION_WINDOW_COMPLETED'
    terminal = m.delta_summary(events[:2])
    assert m.classify_completion(ValueError(m.CAP_ERROR), 1, 1, terminal) == 'TERMINAL_FAILURE'


@pytest.mark.parametrize('error,maximum,new', [(RuntimeError(m.CAP_ERROR), 20, 20),
    (ValueError(m.CAP_ERROR), 20, 19), (OSError('connection lost'), 20, 20),
    (ValueError('HTTP429 service stop remains in force'), 20, 20)])
def test_other_errors_never_qualify_as_planned_caps(error, maximum, new):
    assert m.classify_completion(error, maximum, new, {'unresolved_request_ids': []}) == 'TERMINAL_FAILURE'


def test_preceding_qualification_is_bound_to_same_wrapper_sources(world):
    _, _, runtime = world
    with pytest.raises(FileNotFoundError):
        m.qualification_prerequisites(runtime, 'stage200')
    m.atomic(runtime / 'stage20.receipt.json', {'stage': 'stage20', 'qualified': True,
        'source_binding': m.identity(runtime / 'source_binding.json')})
    m.qualification_prerequisites(runtime, 'stage200')
    (runtime / 'source_binding.json').write_text('{"changed":true}')
    with pytest.raises(ValueError, match='other sources'):
        m.qualification_prerequisites(runtime, 'stage200')


def test_previous_live_controller_or_child_blocks_recovery(world, monkeypatch):
    _, control, _ = world
    (control / 'status.json').write_text('{"controller_pid":123,"child_pid":456}')
    monkeypatch.setattr(m, 'alive', lambda pid: pid == 456)
    with pytest.raises(ValueError, match='still active'):
        m.previous_inactive()


def test_exclusive_lock_prevents_duplicate_campaign_owner(world):
    campaign, _, _ = world
    lock = campaign / '.campaign.lock'
    with m.exclusive(lock):
        with lock.open('a') as another:
            with pytest.raises(BlockingIOError):
                fcntl.flock(another, fcntl.LOCK_EX | fcntl.LOCK_NB)


class FakeStorage:
    def __init__(self, root, limits):
        pass
    def guard(self):
        pass


class FakeBudget:
    def __init__(self, root, limits, storage, phase, maximum, settle_abandoned):
        self.maximum = maximum
        self.new_requests = self.bytes = self.observed_bytes = self.uncertain_bytes = 0
        self.index_bytes = self.request_attempts = 0
        self.pending = {}; self.reservations = {}


class FakeFresh:
    def __init__(self, **kwargs):
        self.requests_opened = self.open_failures = self.responses_closed = 0
        self.closed = False
    def close(self):
        self.closed = True


class FakeRecovery:
    def __init__(self, **kwargs):
        self.retry_decisions = self.retries_started = self.retries_succeeded = 0
        self.kwargs = kwargs


def fake_execution(world, monkeypatch, *, terminal=False):
    campaign, _, runtime = world
    (campaign / 'requests.jsonl').write_text('')
    payload = object(); opener = object()
    metadata = SimpleNamespace(open_metadata=opener)
    def indices(cfg, root, budget):
        limit = budget.maximum
        directory = root / 'origin=2021-01-01' / 'responses'; directory.mkdir(parents=True)
        for number in range(limit):
            with (root / 'requests.jsonl').open('a') as stream:
                stream.write(json.dumps({'event': 'request', 'request_id': str(number)}) + '\n')
                stream.write(json.dumps({'event': 'request_error' if terminal and number == limit - 1
                    else 'request_complete', 'request_id': str(number)}) + '\n')
            budget.new_requests += 1; budget.request_attempts += 1
            if not terminal or number != limit - 1:
                (directory / (str(number) + '.json')).write_text('{}')
        raise ValueError(m.CAP_ERROR)
    module = SimpleNamespace(Storage=FakeStorage, Budget=FakeBudget, indices=indices,
        pooled=SimpleNamespace(PooledOpener=object), metadata=metadata, payload=payload,
        load_config=lambda path: {'output_root': str(campaign), 'resource_limits': {}})
    core = SimpleNamespace(FreshOpener=FakeFresh, RecoveryPayload=FakeRecovery)
    monkeypatch.setattr(m, 'verify_binding', lambda *a, **k: {'original_collector': {'fixture': True}})
    monkeypatch.setattr(m, 'load_collector', lambda *a: (module, core))
    return module, payload, opener


def test_smoke_window_uses_original_producer_and_settled_lifetime_receipt(world, monkeypatch):
    _, control, runtime = world
    (control / 'status.json').write_text('{"status":"failed"}'); prior = (control / 'status.json').read_bytes()
    module, payload, opener = fake_execution(world, monkeypatch)
    assert m.execute_phase(runtime, stage='stage20') == 0
    receipt = m.read(runtime / 'stage20.receipt.json')
    assert receipt['qualified'] and receipt['maximum_new_requests'] == receipt['new_network_attempts'] == 20
    assert receipt['successful_new_cache_receipts'] == 20
    assert receipt['retry_enabled'] is False
    assert module.payload is payload and module.metadata.open_metadata is opener
    assert (control / 'status.json').read_bytes() == prior


def test_last_connection_failure_at_cap_is_terminal_even_with_twenty_attempts(world, monkeypatch):
    _, _, runtime = world
    fake_execution(world, monkeypatch, terminal=True)
    assert m.execute_phase(runtime, stage='stage20') == 2
    receipt = m.read(runtime / 'stage20.receipt.json')
    assert not receipt['qualified'] and receipt['status'] == 'TERMINAL_FAILURE'
    assert receipt['successful_new_cache_receipts'] == 19
    with pytest.raises(ValueError, match='already exists'):
        m.execute_phase(runtime, stage='stage20')


class Child:
    def __init__(self, pid, outcomes):
        self.pid = pid; self.outcomes = list(outcomes); self.returncode = None
    def wait(self, timeout):
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        self.returncode = outcome
        return outcome
    def poll(self):
        return self.returncode


def controller_world(world, monkeypatch):
    _, _, runtime = world
    monkeypatch.setattr(m, 'verify_binding', lambda *a, **k: {})
    monkeypatch.setattr(m, 'qualification_prerequisites', lambda *a: None)
    return runtime


def test_durable_controller_holds_original_lock_and_runs_three_phases_once(world, monkeypatch):
    campaign, control, runtime = world
    controller_world(world, monkeypatch)
    calls = []
    def popen(command, **kwargs):
        with (control / '.controller.lock').open('a') as competing:
            with pytest.raises(BlockingIOError):
                fcntl.flock(competing, fcntl.LOCK_EX | fcntl.LOCK_NB)
        calls.append((command, kwargs))
        return Child(1000 + len(calls), [subprocess.TimeoutExpired('fixture', 30), 0])
    assert m.run_controller(runtime, popen=popen) == 0
    assert [command[-1] for command, _ in calls] == list(m.PHASES)
    assert all(kwargs['start_new_session'] is True for _, kwargs in calls)
    final = m.read(runtime / 'controller_final_receipt.json')
    assert final['status'] == 'complete' and final['completed_phases'] == list(m.PHASES)
    assert final['automatic_process_restarts'] == 0
    assert not (control / 'status.json').exists()


@pytest.mark.parametrize('failure_at', [0, 1, 2])
def test_controller_stops_without_restart_or_later_phase_on_child_failure(world, monkeypatch, failure_at):
    runtime = controller_world(world, monkeypatch); calls = []
    def popen(command, **kwargs):
        index = len(calls); calls.append(command)
        return Child(1000 + index, [2 if index == failure_at else 0])
    assert m.run_controller(runtime, popen=popen) == 2
    assert len(calls) == failure_at + 1
    assert m.read(runtime / 'controller_final_receipt.json')['status'] == 'failed'
    with pytest.raises(ValueError, match='already terminated'):
        m.run_controller(runtime, popen=popen)


def test_unbounded_direct_phase_requires_durable_controller(world):
    with pytest.raises(ValueError, match='requires the qualified durable controller'):
        m.execute_phase(world[2], phase='native')


def test_qualification_cannot_invoke_native_or_replay(world):
    with pytest.raises(ValueError, match='index-only'):
        m.execute_phase(world[2], stage='stage20', phase='native')
