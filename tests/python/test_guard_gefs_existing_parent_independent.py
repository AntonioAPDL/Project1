"""Independent guardian policy tests; every process and signal is fictional.

The original collector, its controls, requests and data are never opened. All
evidence below is constructed inside an owned pytest temporary directory.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import guard_gefs_existing_parent as guardian

REVIEW = datetime(2026, 12, 12, 20, tzinfo=timezone.utc)
DEADLINE = REVIEW + timedelta(minutes=5)
PARENT = 1234001
OUTER = 1234002
CHILD = 1234003


def write(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True)+'\n').encode()
    path.write_bytes(raw)
    path.chmod(0o600)
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def fixture(tmp_path, monkeypatch, *, before=120):
    root = tmp_path/'guardian'
    legacy = tmp_path/'legacy_control'
    root.mkdir(mode=0o700)
    legacy.mkdir(mode=0o700)
    copy = root/'guard.source.py'
    source = write(copy, Path(guardian.__file__).read_bytes())
    monkeypatch.setattr(guardian, '__file__', str(copy))
    controller = write(legacy/'controller.py', b'# Synthetic collector; never executed.\n')
    outer_source = write(legacy/'outer.py', b'# Synthetic former supervisor; never executed.\n')
    old_authority_path = legacy/'production.authority.json'
    parent_argv = ['/usr/bin/python3', '-B', controller['path'], '--run', '--authority', str(old_authority_path)]
    outer_argv = ['/usr/bin/python3', '-B', outer_source['path'], '--authority', str(old_authority_path)]
    parent = dict(pid=PARENT, start_ticks=100001, argv=parent_argv, source=controller)
    outer = dict(pid=OUTER, start_ticks=100000, argv=outer_argv, source=outer_source)
    old_authority = write(old_authority_path, dict(kind='gefs_successor_execution_authority_v1',
        mode='production', source=controller, review_utc=REVIEW.isoformat(), runtime=str(legacy)))
    outer_intent = write(legacy/'production.outer.intent.json', dict(
        kind='gefs_successor_outer_intent_v1', process={k:outer[k] for k in ('pid','start_ticks','argv')},
        supervisor_source=outer_source, source=controller, authority=old_authority,
        mode='production', cleanup_after_review_seconds=300))
    parent_launch = write(legacy/'production.outer.launch.json', dict(
        kind='gefs_successor_outer_parent_launch_v1', pid=PARENT, start_ticks=parent['start_ticks'],
        command=parent_argv, source=controller, supervisor_source=outer_source, authority=old_authority))
    authority = dict(kind='gefs_existing_parent_guard_authority_v1', root_review_approved=True,
        source=source, output_root=str(root), original_review_utc=REVIEW.isoformat(),
        deadline_utc=DEADLINE.isoformat(), poll_seconds=60, cleanup_seconds=30, kill_wait_seconds=10,
        parent=parent, old_outer=outer, original_outer_intent=outer_intent,
        original_parent_launch=parent_launch, original_authority=old_authority,
        bindings=[controller, outer_source, old_authority, outer_intent, parent_launch],
        control_root=str(legacy), child_launch_paths=[str(legacy/f'batch{i:02}.launch.json') for i in range(1,8)],
        parent_receipt_path=str(legacy/'production.parent.receipt.json'))
    path = root/'authority.json'
    write(path, authority)
    world = World(DEADLINE-timedelta(seconds=before), authority, path)
    return path, authority, world


class World:
    def __init__(self, now, authority, path):
        self.now = now
        self.elapsed = 0.0
        self.authority = authority
        self.path = path
        self.events = []
        self.sleeps = []
        self.after_sleep = None
        self.after_process = None
        self.after_send = None
        self.process_calls = []
        self.states = {PARENT: self.live(authority['parent']), OUTER: self.absent(OUTER)}

    @staticmethod
    def absent(pid):
        return dict(pid=pid, exists=False, alive=False)

    @staticmethod
    def live(record):
        return dict(pid=record['pid'], exists=True, alive=True,
                    start_ticks=record['start_ticks'], argv=list(record['argv']))

    def clock(self):
        return self.now

    def sleep(self, seconds):
        assert 0 <= seconds <= 60
        self.sleeps.append(seconds)
        self.elapsed += seconds
        self.now += timedelta(seconds=seconds)
        if self.after_sleep:
            self.after_sleep(self)

    def process(self, pid):
        self.process_calls.append(pid)
        if pid == os.getpid():
            value = dict(pid=pid, exists=True, alive=True, start_ticks=100010,
                argv=['/usr/bin/python3','-B',self.authority['source']['path'],'--authority',str(self.path)])
        else:
            value = dict(self.states.get(pid, self.absent(pid)))
            if 'argv' in value:
                value['argv'] = list(value['argv'])
        if self.after_process:
            self.after_process(self, pid, value)
        return value

    def send(self, pid, sig):
        self.events.append((self.now, pid, sig))
        if self.after_send:
            self.after_send(self, pid, sig)

    def child(self, number=4, pid=CHILD, ticks=100020):
        a = self.authority
        for prior in range(1,number):
            command = ['/usr/bin/python3','-B',a['parent']['source']['path'],
                '--authority',a['original_authority']['path'],'--batch-child',str(prior)]
            launch = dict(kind='gefs_successor_child_launch_v1', pid=2000000+prior,
                start_ticks=90000+prior, command=command, source=a['parent']['source'],
                authority=a['original_authority'], qualification_only=False, batch_number=prior)
            write(Path(a['child_launch_paths'][prior-1]), launch)
        command = ['/usr/bin/python3','-B',a['parent']['source']['path'],
            '--authority',a['original_authority']['path'],'--batch-child',str(number)]
        launch = dict(kind='gefs_successor_child_launch_v1', pid=pid, start_ticks=ticks,
            command=command, source=a['parent']['source'], authority=a['original_authority'],
            qualification_only=False, batch_number=number)
        write(Path(a['child_launch_paths'][number-1]), launch)
        self.states[pid] = dict(pid=pid, exists=True, alive=True, start_ticks=ticks,
                               argv=command, ppid=PARENT)
        return launch

    def run(self):
        return guardian.run(self.path, clock=self.clock, sleep=self.sleep,
                            process=self.process, send=self.send,
                            monotonic=lambda:10000.0+self.elapsed)


def assert_no_promotion(result):
    assert result['status'] in {'COMPLETE_PARENT_CLOSED','HOLD','DEADLINE_STOPPED'}
    for key in ('source_adopted','fitting_authorized','input_release_promoted','acquisition_authorized'):
        if key in result:
            assert result[key] is False
    if 'model_fits_started' in result:
        assert result['model_fits_started'] == 0


def test_natural_parent_closure_never_signals_or_means_960_accepted(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch)
    seen = []
    def close_after_adoption(w, pid, value):
        if pid == PARENT:
            seen.append(pid)
            if len(seen) == 2:
                w.states[PARENT] = w.absent(PARENT)
                value.clear()
                value.update(w.absent(PARENT))
    world.after_process = close_after_adoption
    result = world.run()
    assert result['status'] == 'COMPLETE_PARENT_CLOSED'
    assert world.events == []
    assert_no_promotion(result)
    assert 'ALL_960_METADATA_COMPLETE' not in json.dumps(result)


def test_observation_before_deadline_leaves_collector_untouched(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch)
    def close_after_first_sleep(w):
        assert w.now < DEADLINE
        w.states[PARENT] = w.absent(PARENT)
    world.after_sleep = close_after_first_sleep
    result = world.run()
    assert result['status'] == 'COMPLETE_PARENT_CLOSED'
    assert world.events == []
    assert world.sleeps and sum(world.sleeps) <= 60
    assert_no_promotion(result)


def test_deadline_signal_waits_for_original_boundary(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch, before=1)
    def stop_parent(w, pid, sig):
        assert w.now >= DEADLINE
        assert pid == PARENT and sig == signal.SIGTERM
        w.states[PARENT] = w.absent(PARENT)
    world.after_send = stop_parent
    result = world.run()
    assert world.events == [(DEADLINE, PARENT, signal.SIGTERM)]
    assert_no_promotion(result)


@pytest.mark.parametrize('field,value', [('start_ticks',100099),('argv',['unrelated-program'])])
def test_changed_parent_identity_never_receives_a_signal(tmp_path, monkeypatch, field, value):
    path, authority, world = fixture(tmp_path, monkeypatch, before=0)
    world.states[PARENT][field] = value
    result = world.run()
    assert world.events == []
    assert_no_promotion(result)


def test_live_original_outer_refuses_duplicate_supervision(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch)
    world.states[OUTER] = world.live(authority['old_outer'])
    before = sorted(p.name for p in path.parent.iterdir())
    try:
        result = world.run()
    except ValueError:
        pass
    else:
        assert result['status'] == 'HOLD'
    assert world.events == []
    assert sorted(p.name for p in path.parent.iterdir()) == before


@pytest.mark.parametrize('key,value', [('deadline_utc',(DEADLINE+timedelta(seconds=1)).isoformat()),
                                     ('poll_seconds',30),('root_review_approved',1)])
def test_original_deadline_and_explicit_guard_policy_cannot_be_changed(tmp_path, monkeypatch, key, value):
    path, authority, world = fixture(tmp_path, monkeypatch)
    authority[key] = value
    write(path, authority)
    try:
        result = world.run()
    except ValueError:
        pass
    else:
        assert result['status'] == 'HOLD'
    assert world.events == []


def test_source_change_before_deadline_signal_refuses_action(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch, before=1)
    def changed(w):
        Path(authority['parent']['source']['path']).write_text('# changed synthetic source\n')
    world.after_sleep = changed
    result = world.run()
    assert result['status'] == 'HOLD'
    assert world.events == []


def test_guardian_term_before_deadline_stops_only_observer(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch)
    old = signal.getsignal(signal.SIGTERM)
    def terminated(w):
        handler = signal.getsignal(signal.SIGTERM)
        assert callable(handler) and handler != old
        handler(signal.SIGTERM, None)
    world.after_sleep = terminated
    result = world.run()
    assert result['status'] == 'HOLD'
    assert signal.getsignal(signal.SIGTERM) == old
    assert world.events == []
    assert_no_promotion(result)


def test_parent_and_active_child_are_stopped_only_after_grace(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch, before=0)
    world.child()
    def applied(w, pid, sig):
        if sig == signal.SIGKILL:
            w.states[pid] = w.absent(pid)
    world.after_send = applied
    result = world.run()
    assert result['status'] == 'DEADLINE_STOPPED'
    assert world.events[0] == (DEADLINE,PARENT,signal.SIGTERM)
    assert {pid for _,pid,_ in world.events} == {PARENT,CHILD}
    for when,pid,sig in world.events[1:]:
        assert when >= DEADLINE+timedelta(seconds=30)
        assert sig == signal.SIGKILL
    assert_no_promotion(result)


def test_replaced_latest_child_is_not_signalled_from_a_stale_proof(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch, before=0)
    launch = world.child()
    replaced = []
    def replace_between_check_and_signal(w, pid, value):
        if pid == CHILD and w.now >= DEADLINE+timedelta(seconds=30) and not replaced:
            replaced.append(True)
            updated = dict(launch,pid=CHILD+99,start_ticks=100099)
            write(Path(authority['child_launch_paths'][3]),updated)
            w.states[CHILD+99] = dict(pid=CHILD+99,exists=True,alive=True,
                start_ticks=100099,argv=updated['command'],ppid=PARENT)
    world.after_process = replace_between_check_and_signal
    result = world.run()
    assert replaced
    assert all(pid not in (CHILD,CHILD+99) for _,pid,_ in world.events)
    assert result['status'] == 'HOLD'


def test_effect_then_raise_signal_callback_preserves_intent_and_privacy(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch, before=0)
    def ambiguous_send(w, pid, sig):
        raise OSError('synthetic_nonpublic_diagnostic_canary')
    world.after_send = ambiguous_send
    result = world.run()
    assert result['status'] == 'HOLD'
    assert world.events == [(DEADLINE,PARENT,signal.SIGTERM)]
    assert any(event['pid']==PARENT and event['signal']==int(signal.SIGTERM)
               for event in result['signal_events'])
    assert 'synthetic_nonpublic_diagnostic_canary' not in json.dumps(result)


def test_partial_slot_publication_preserves_full_reserved_control_exposure(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch)
    original = guardian._new
    def partial(path, raw):
        result = original(path,raw)
        if path.name == 'heartbeat.json':
            raise OSError('synthetic_nonpublic_diagnostic_canary')
        return result
    monkeypatch.setattr(guardian,'_new',partial)
    result = world.run()
    assert result['status'] == 'HOLD' and world.events == []
    assert result['control_reservation_bytes'] >= 24*1024
    assert result['retained_control_bytes'] is None
    assert (path.parent/'heartbeat.json').stat().st_size == 4096


def test_failed_finalizer_keeps_reserved_exposure_without_false_identity(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch)
    world.after_sleep = lambda w:w.states.update({PARENT:w.absent(PARENT)})
    original = guardian._fill
    def written_then_failed(path,*args):
        result = original(path,*args)
        if path.name == 'final.json':
            raise OSError('synthetic_nonpublic_diagnostic_canary')
        return result
    monkeypatch.setattr(guardian,'_fill',written_then_failed)
    result = world.run()
    assert result['status'] == 'HOLD' and world.events == []
    assert result['final_identity'] is None and result['retained_control_bytes'] is None
    assert result['control_reservation_bytes'] >= 24*1024


def test_forward_jump_beyond_hard_expiry_refuses_action(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch)
    changed = []
    def jump(w):
        if not changed:
            changed.append(True)
            w.now += timedelta(days=1)
    world.after_sleep = jump
    result = world.run()
    assert result['status'] == 'HOLD'
    assert world.events == []
    assert world.elapsed <= 120


def test_backward_clock_cannot_extend_fixed_monotonic_deadline(tmp_path, monkeypatch):
    path, authority, world = fixture(tmp_path, monkeypatch)
    changed = []
    def jump(w):
        if not changed:
            changed.append(True)
            w.now -= timedelta(days=1)
    def applied(w,pid,sig):
        assert w.elapsed >= 120
        w.states[pid] = w.absent(pid)
    world.after_sleep = jump
    world.after_send = applied
    result = world.run()
    assert result['status'] == 'DEADLINE_STOPPED'
    assert world.events and world.events[0][1:] == (PARENT,signal.SIGTERM)
    assert result['signal_events'][0]['boundary'] == 'MONOTONIC'
    assert world.elapsed == 120


@pytest.mark.parametrize('mode', ['unavailable','replaced_after_open'])
def test_default_signal_requires_stable_pidfd_and_never_falls_back_to_os_kill(tmp_path, monkeypatch, mode):
    path, authority, world = fixture(tmp_path, monkeypatch, before=0)
    handles = {}
    opened = []
    closed = []
    delivered = []
    original_close = guardian.os.close
    def open_handle(pid):
        if pid == PARENT and mode == 'unavailable':
            raise OSError('synthetic_process_handle_unavailable')
        fd = 987654321+len(opened)
        handles[fd] = dict(world.process(pid))
        opened.append(fd)
        if pid == PARENT:
            world.states[PARENT]['start_ticks'] += 1
        return fd
    def close(fd):
        if fd in handles:
            closed.append(fd)
        else:
            original_close(fd)
    def delivered_signal(fd,number,*args):
        if number != 0:
            delivered.append((fd,number))
    def never_kill(*args):
        pytest.fail('Unsafe os.kill fallback attempted')
    monkeypatch.setattr(guardian,'_open_process_handle',open_handle)
    monkeypatch.setattr(guardian,'_from_handle',lambda fd,pid:dict(handles[fd]))
    monkeypatch.setattr(guardian.signal,'pidfd_send_signal',delivered_signal)
    monkeypatch.setattr(guardian.os,'close',close)
    monkeypatch.setattr(guardian.os,'kill',never_kill)
    result = guardian.run(path,clock=world.clock,sleep=world.sleep,process=world.process,
                          monotonic=lambda:10000.0+world.elapsed)
    assert result['status'] == 'HOLD'
    assert delivered == []
    assert closed == opened


def test_proc_directory_descriptor_supports_only_owned_synthetic_process(tmp_path):
    command = [str(Path(sys.executable).resolve()),'-I','-B','-c','import time;time.sleep(30)']
    child = subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,start_new_session=True,
        env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','PYTHONDONTWRITEBYTECODE':'1'})
    handle = None
    try:
        raw = (Path('/proc')/str(child.pid)/'stat').read_text()
        ticks = int(raw[raw.rfind(')')+2:].split()[19])
        record = dict(pid=child.pid,start_ticks=ticks,argv=command)
        handle = guardian._open_process_handle(child.pid)
        pinned = guardian._from_handle(handle,child.pid)
        assert pinned['start_ticks'] == ticks and pinned['argv'] == command
        signal.pidfd_send_signal(handle,0,None,0)
        checked = []
        guardian._send_pinned(record,0,lambda:checked.append('zero'))
        with pytest.raises(ValueError):
            guardian._send_pinned(dict(record,start_ticks=ticks+1),signal.SIGTERM,
                                  lambda:pytest.fail('Mismatched process passed pin check'))
        assert child.poll() is None
        guardian._send_pinned(record,signal.SIGTERM,lambda:checked.append('term'))
        assert child.wait(timeout=2) == -signal.SIGTERM
        assert checked == ['zero','term']
        with pytest.raises(ProcessLookupError):
            signal.pidfd_send_signal(handle,0,None,0)
    finally:
        if handle is not None:
            os.close(handle)
        if child.poll() is None:
            child.kill()
            child.wait(timeout=2)
