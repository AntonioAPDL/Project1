"""Finite capacity queue checks; injected clock/worker, no live HTTP or child."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import socket
import sys

import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import queue_glofas_coherent_packet as q


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Live network'))
    monkeypatch.setattr(q.subprocess, 'Popen', lambda *a, **k: pytest.fail('Live native launch'))


class Clock:
    def __init__(self):
        self.value = datetime(2026, 12, 10, 8, tzinfo=timezone.utc)
        self.sleeps = []
    def now(self):
        return self.value
    def sleep(self, seconds):
        self.sleeps.append(seconds); self.value += timedelta(seconds=seconds)


class Helper:
    def __init__(self, failures=0, error='Shared ancillary64MiB retention exceeded'):
        self.failures, self.error, self.calls, self.full_calls = failures, error, [], 0
    def resource_guard(self, incoming, *, report_only=False):
        self.calls.append((incoming, report_only))
        if report_only:
            assert 0 <= incoming <= 16384
        else:
            self.full_calls += 1
            if self.full_calls <= self.failures:
                raise ValueError(self.error)
        return dict(terminal_output_reservation_bytes=16777216 if self.full_calls <= self.failures else 0)


def setup(tmp_path, clock, *, seconds=1200):
    root = tmp_path/'package'; root.mkdir()
    worker, helper, native_auth = [root/name for name in ('native_worker.py', 'helper.py', 'native_auth.json')]
    worker.write_text('# Frozen inert fixture worker\n')
    helper.write_text('# Frozen inert fixture helper\n')
    native_auth.write_text('{}\n')
    value = dict(kind=q.KIND, root_review_approved=True, queue_source=q.identity(q.__file__),
        native_worker=q.identity(worker), native_authorization=q.identity(native_auth),
        helper=q.identity(helper), package_root=str(root),
        until_utc=(clock.now()+timedelta(seconds=seconds)).isoformat(), poll_seconds=60,
        maximum_retained_bytes=131072, external_timeout_seconds=300, external_cleanup_seconds=15)
    auth = root/'queue_auth.json'; auth.write_text(json.dumps(value))
    return root, auth, value


def launcher(calls, exit_code=0):
    def launch(worker, log):
        assert not calls
        calls.append(str(worker))
        assert (log.parent/'queue.native.used.json').exists()
        assert (log.parent/'queue.output.reserve').stat().st_size == 8192
        q.release_output_reserve(log.parent)
        log.write_bytes(b'fixture native completion\n')
        return dict(exit_code=exit_code, reason=None, output_bytes=26, log=q.identity(log))
    return launch


def test_changed_authority_rejected_before_marker_or_native(tmp_path):
    clock = Clock(); root, auth, value = setup(tmp_path, clock)
    value['external_timeout_seconds'] = 301; auth.write_text(json.dumps(value))
    with pytest.raises(ValueError, match='authority'):
        q.execute(auth, helper=Helper(), clock=clock.now, sleep=clock.sleep,
                  launch=lambda *a: pytest.fail('Unapproved native'))
    assert not (root/'queue.used.json').exists()


def test_two_capacity_holds_then_one_native_launch_and_atomic_bounded_status(tmp_path):
    clock = Clock(); root, auth, _ = setup(tmp_path, clock)
    helper = Helper(failures=2); calls = []
    result = q.execute(auth, helper=helper, clock=clock.now, sleep=clock.sleep, launch=launcher(calls))
    assert result['status'] == 'NATIVE_FINISHED' and result['polls'] == 2
    assert len(calls) == 1 and clock.sleeps == [60, 60]
    assert helper.full_calls == 3 and all(n > 0 for n, report in helper.calls if not report)
    assert (root/'queue.status.json').stat().st_size <= 4096
    assert not (root/'queue.status.pending.json').exists()
    assert (root/'native_worker.log').stat().st_size <= 4096
    assert (root/'queue.output.reserve').stat().st_size == 0
    assert result['queue_network_requests'] == 0 and q.retained(root) <= q.CAP


def test_capacity_never_available_stops_before_deadline_without_native(tmp_path):
    clock = Clock(); root, auth, _ = setup(tmp_path, clock, seconds=500)
    result = q.execute(auth, helper=Helper(failures=99), clock=clock.now, sleep=clock.sleep,
                       launch=lambda *a: pytest.fail('Capacity guard bypassed'))
    assert result['status'] == 'HOLD_DEADLINE' and not result['native_started']
    assert not (root/'queue.native.used.json').exists()
    assert clock.now() < datetime.fromisoformat(result['until_utc'])
    assert (root/'queue.output.reserve').stat().st_size == 0


def test_nonresource_helper_failure_is_fatal_instead_of_waiting(tmp_path):
    clock = Clock(); root, auth, _ = setup(tmp_path, clock)
    result = q.execute(auth, helper=Helper(failures=99, error='Frozen resource helper changed'),
        clock=clock.now, sleep=clock.sleep, launch=lambda *a: pytest.fail('Unqualified helper launch'))
    assert result['status'] == 'HOLD' and clock.sleeps == []
    assert not (root/'queue.native.used.json').exists()


def test_worker_identity_change_while_waiting_stops_without_launch(tmp_path):
    clock = Clock(); root, auth, _ = setup(tmp_path, clock)
    def changed(seconds):
        clock.sleep(seconds); (root/'native_worker.py').write_text('# changed\n')
    result = q.execute(auth, helper=Helper(failures=1), clock=clock.now, sleep=changed,
                       launch=lambda *a: pytest.fail('Changed worker launch'))
    assert result['status'] == 'HOLD' and 'changed' in result['reason']
    assert not (root/'queue.native.used.json').exists()


def test_single_use_prevents_restart_even_after_failed_child(tmp_path):
    clock = Clock(); root, auth, _ = setup(tmp_path, clock)
    calls = []
    result = q.execute(auth, helper=Helper(), clock=clock.now, sleep=clock.sleep,
                       launch=launcher(calls, exit_code=124))
    assert result['status'] == 'HOLD_NATIVE' and len(calls) == 1
    with pytest.raises(FileExistsError):
        q.execute(auth, helper=Helper(), clock=clock.now, sleep=clock.sleep,
                  launch=lambda *a: pytest.fail('Native restarted'))


def test_reserved_closure_fits_log_and_pending_status_even_if_native_reaches_own_cap(tmp_path):
    clock = Clock(); root, auth, _ = setup(tmp_path, clock)
    def fill_and_finish(worker, log):
        assert (root/'queue.output.reserve').stat().st_size == 8192
        (root/'native_payload.fixture').write_bytes(b'x'*(q.CAP-q.retained(root)))
        assert q.retained(root) == q.CAP
        q.release_output_reserve(root)
        log.write_bytes(b'x'*4096)
        return dict(exit_code=0, reason=None, output_bytes=4096, log=q.identity(log))
    result = q.execute(auth, helper=Helper(), clock=clock.now, sleep=clock.sleep, launch=fill_and_finish)
    assert result['status'] == 'NATIVE_FINISHED' and q.retained(root) <= q.CAP


def test_queue_cannot_widen_fixed_latest_deadline(tmp_path):
    clock = Clock(); root, auth, value = setup(tmp_path, clock)
    value['until_utc'] = '2026-12-11T20:00:01Z'; auth.write_text(json.dumps(value))
    with pytest.raises(ValueError, match='deadline'):
        q.execute(auth, helper=Helper(), clock=clock.now, sleep=clock.sleep,
                  launch=lambda *a: pytest.fail('Widened deadline native'))
    assert not (root/'queue.used.json').exists()
