import base64
import ast
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2]/'scripts/supervise_gefs_successor_parent.py'
spec = importlib.util.spec_from_file_location('successor_outer_tests', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def exact_limits():
    return dict(address_space_bytes=(2048*m.MIB, 2048*m.MIB),
                cpu_seconds=(3600, 43200), file_size_bytes=(64*m.MIB, 64*m.MIB))


def fixture(monkeypatch, tmp_path, mode='qualification', stderr=b'', exit_code=0):
    control = tmp_path/'control'; control.mkdir()
    source = tmp_path/'controller.py'; source.write_text('# source\n')
    authority = control/(mode+'.authority.json'); authority.write_text('{}\n')
    monkeypatch.setattr(m, 'CONTROL', control)
    monkeypatch.setattr(m, 'CONTROLLER', source)
    monkeypatch.setattr(m, 'limits', exact_limits)
    state = SimpleNamespace(command=None, alive=True, saves=[], stopped=[], guards=[], calls=0,
                            fail_exit=False, changed_inode=False)
    class Helper:
        @contextmanager
        def packet_lock(self):
            yield
        def guard(self, incoming, *, packet):
            state.guards.append((incoming, packet))
    helper = Helper()
    c = SimpleNamespace(REVIEW=datetime.now(timezone.utc)+timedelta(hours=19))
    p = dict(source=m.identity(source))
    c.validate = lambda path: (dict(mode=mode), p)
    c.resources = lambda plan: helper
    def identity(path):
        path = Path(path)
        raw = path.read_bytes()
        return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    c.identity = identity
    def save(plan, path, value, *, cleanup=False):
        if state.fail_exit and path.name.endswith('.exit.json'):
            raise ValueError('simulated resource refusal')
        with path.open('x') as stream:
            json.dump(value, stream)
        state.saves.append((path.name, cleanup, value))
        return identity(path)
    c.save = save
    def process(pid):
        return dict(pid=pid, exists=True, alive=state.alive if pid == 777 else True,
                    start_ticks=pid+10, argv=state.command if pid == 777 else [])
    c.process_identity = process
    def stop(proc, record):
        state.stopped.append(record)
        state.alive = False
    c.stop_owned = stop
    def drain(proc, record, deadline):
        state.deadline = deadline
        state.alive = False
        if state.changed_inode:
            reserve = control/(mode+'.outer.stderr.bin')
            replacement = control/'replacement.bin'
            replacement.write_bytes(bytes(32768)); replacement.replace(reserve)
        return exit_code, dict(stop_reason=None, stderr_base64=base64.b64encode(stderr).decode(),
            stderr_retained_bytes=len(stderr), stderr_retained_sha256=hashlib.sha256(stderr).hexdigest(),
            stderr_excerpt=stderr.decode(errors='replace'))
    c.drain_child = drain
    def popen(command, **kwargs):
        state.command = command; state.kwargs = kwargs; state.calls += 1
        return SimpleNamespace(pid=777, poll=lambda: None if state.alive else exit_code)
    return c, authority, state, popen


@pytest.mark.parametrize('mode', ['qualification', 'production'])
def test_exact_mode_counted_supervision(monkeypatch, tmp_path, mode):
    c, authority, state, popen = fixture(monkeypatch, tmp_path, mode)
    result = m.run(authority, controller=c, popen=popen)
    assert result['status'] == 'PARENT_EXITED'
    assert state.calls == 1 and state.command[2] == str(m.CONTROLLER)
    assert state.kwargs['stdout'] == m.subprocess.DEVNULL
    assert state.kwargs['stderr'] == m.subprocess.PIPE
    assert state.kwargs['start_new_session'] is True
    assert state.guards == [(32768, 'monitor')]
    assert (m.CONTROL/(mode+'.outer.stderr.bin')).read_bytes() == b''
    assert [x[0] for x in state.saves] == [mode+'.outer.intent.json', mode+'.outer.launch.json', mode+'.outer.exit.json']
    assert not state.stopped


def test_duplicate_outer_refuses_before_spawn(monkeypatch, tmp_path):
    c, authority, state, popen = fixture(monkeypatch, tmp_path)
    (m.CONTROL/'qualification.outer.intent.json').write_text('{}')
    with pytest.raises(ValueError, match='Single-use'):
        m.run(authority, controller=c, popen=popen)
    assert state.calls == 0


def test_changed_limits_refuse_before_any_write(monkeypatch, tmp_path):
    c, authority, state, popen = fixture(monkeypatch, tmp_path)
    monkeypatch.setattr(m, 'limits', lambda: {})
    with pytest.raises(ValueError, match='kernel limits'):
        m.run(authority, controller=c, popen=popen)
    assert not state.saves and state.calls == 0


def test_insufficient_runway_refuses(monkeypatch, tmp_path):
    c, authority, state, popen = fixture(monkeypatch, tmp_path)
    c.REVIEW = datetime.now(timezone.utc)+timedelta(seconds=2000)
    with pytest.raises(ValueError, match='runway'):
        m.run(authority, controller=c, popen=popen)
    assert state.calls == 0


def test_failure_stderr_fits_preallocation(monkeypatch, tmp_path):
    data = b'x'*32768
    c, authority, state, popen = fixture(monkeypatch, tmp_path, stderr=data, exit_code=2)
    result = m.run(authority, controller=c, popen=popen)
    assert result['status'] == 'HOLD_PARENT_FAILURE'
    assert (m.CONTROL/'qualification.outer.stderr.bin').read_bytes() == data
    assert state.saves[-1][2]['retained_stderr']['bytes'] == 32768


def test_publication_refusal_keeps_raw_stderr_and_compact_cleanup(monkeypatch, tmp_path):
    data = b'x'*32768
    c, authority, state, popen = fixture(monkeypatch, tmp_path, stderr=data, exit_code=2)
    state.fail_exit = True
    result = m.run(authority, controller=c, popen=popen)
    assert result['status'] == 'HOLD_EXIT_PUBLICATION'
    assert state.saves[-1][1] is True
    assert len(json.dumps(state.saves[-1][2]).encode()) < 32768
    assert (m.CONTROL/'qualification.outer.stderr.bin').read_bytes() == data


def test_replaced_preallocation_refuses(monkeypatch, tmp_path):
    c, authority, state, popen = fixture(monkeypatch, tmp_path)
    state.changed_inode = True
    with pytest.raises(ValueError, match='inode changed'):
        m.run(authority, controller=c, popen=popen)
    assert not any(row[0].endswith('.exit.json') for row in state.saves)


def test_aliased_source_refuses(tmp_path):
    p = tmp_path/'source.py'; p.write_text('x')
    link = tmp_path/'link.py'; link.symlink_to(p)
    with pytest.raises(ValueError, match='Canonical'):
        m.identity(link)


def test_changed_plan_source_refuses_import(monkeypatch, tmp_path):
    control = tmp_path/'control'; control.mkdir()
    source = tmp_path/'controller.py'; source.write_text('raise RuntimeError("must not import")\n')
    (control/'plan.json').write_text(json.dumps(dict(source=dict(path=str(source), bytes=0, sha256='0'*64))))
    monkeypatch.setattr(m, 'CONTROL', control); monkeypatch.setattr(m, 'CONTROLLER', source)
    with pytest.raises(ValueError, match='differs from counted plan'):
        m.load_controller()


def test_corrupt_retained_stderr_refuses(monkeypatch, tmp_path):
    control = tmp_path/'control'; control.mkdir(); p = control/'reserve.bin'; p.write_bytes(bytes(32768))
    monkeypatch.setattr(m, 'CONTROL', control)
    s = p.stat()
    with pytest.raises(ValueError, match='differs'):
        m.retain_stderr(SimpleNamespace(), p, (s.st_dev, s.st_ino), dict(
            stderr_base64='eA==', stderr_retained_bytes=1, stderr_retained_sha256='0'*64))
    assert p.stat().st_size == 32768


def test_runway_consumed_by_guards_refuses_before_spawn(monkeypatch, tmp_path):
    c, authority, state, popen = fixture(monkeypatch, tmp_path)
    original = c.validate
    count = [0]
    def validate(path):
        count[0] += 1
        if count[0] == 2:
            c.REVIEW = datetime.now(timezone.utc)+timedelta(seconds=2000)
        return original(path)
    c.validate = validate
    with pytest.raises(ValueError, match='runway consumed'):
        m.run(authority, controller=c, popen=popen)
    assert state.calls == 0


def test_controller_changed_by_guard_refuses_before_spawn(monkeypatch, tmp_path):
    c, authority, state, popen = fixture(monkeypatch, tmp_path)
    original = c.validate
    count = [0]
    def validate(path):
        count[0] += 1
        if count[0] == 2:
            m.CONTROLLER.write_text('# changed\n')
        return original(path)
    c.validate = validate
    with pytest.raises(ValueError, match='changed during slow launch guards'):
        m.run(authority, controller=c, popen=popen)
    assert state.calls == 0


def test_sigterm_raises_for_owned_parent_cleanup():
    with pytest.raises(RuntimeError, match='termination'):
        m.terminate_owned_parent(15, None)


def test_capacity_only_changes_true_namespace_and_controller():
    old = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_successor_repair_20261211/scripts/supervise_gefs_successor_parent.py')
    raw = old.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == '01c65d049dac3ccd257a610d372330ea1f96c25a6f67d0ebe14175356b1c21f7'
    def normalize(source):
        tree = ast.parse(source)
        tree.body = [row for row in tree.body if not (isinstance(row, ast.Assign)
            and len(row.targets) == 1 and isinstance(row.targets[0], ast.Name)
            and row.targets[0].id in ('CONTROL', 'CONTROLLER'))]
        return ast.dump(tree, include_attributes=False)
    assert normalize(raw) == normalize(SOURCE.read_bytes())
    assert m.CONTROL.name == 'metadata_capacity_r01'
    assert m.CONTROLLER.parent.parent.name == 'gefs_metadata_capacity_controller_20261211'
