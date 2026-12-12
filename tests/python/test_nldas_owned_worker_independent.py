"""Independent adversarial checks of the owned-worker boundary.

Only private pytest fixtures and synthetic child programs are used. These tests
do not import Session, read real credentials, contact a provider or run models.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import nldas_owned_worker as worker


FAKE_USER = 'synthetic_owned_worker_reader'
FAKE_PASSWORD = 'not_a_real_password_owned_worker_canary'


def ref(path):
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def credentials(path, text=None):
    text = text or ('machine urs.earthdata.nasa.gov\n login ' + FAKE_USER
                    + '\n password ' + FAKE_PASSWORD + '\n')
    path.write_text(text)
    path.chmod(0o600)
    return path


def contract(tmp_path, body='pass', *, wall=.5):
    root = tmp_path / 'owned'
    root.mkdir(mode=0o700)
    cred = credentials(root / 'synthetic_credentials.txt')
    entry = root / 'synthetic_child.py'
    entry.write_text('import json,os,sys,time,signal,resource\n'
                     'from pathlib import Path\n'
                     'request=json.loads(Path(sys.argv[-1]).read_text())\n'
                     'payload=request["payload"]\n'
                     'root=Path(payload["output_root"])\n' + body + '\n')
    now = time.monotonic()
    value = dict(kind='nldas_owned_offline_worker_contract_v1',
                 artifact_root=str(root), interpreter=ref(sys.executable),
                 entry=ref(entry), sources=[ref(worker.__file__)],
                 selected_months=[0],
                 child_payload=dict(kind='nldas_owned_offline_child_fixture_v1',
                                    scenario='independent_fixture',
                                    credential_path=str(cred),
                                    selected_month_indices=[0], output_root=str(root)),
                 review_deadline=now+30, closeout_deadline=now+40,
                 limits=dict(address_space_bytes=512*1024**2, cpu_seconds=3,
                             file_size_bytes=256*1024, wall_seconds=wall,
                             term_seconds=.1, kill_seconds=1.0))
    return value, root


def run(value, **kwargs):
    return worker.run_owned(contract=value, qualification_gate=lambda *a: True,
                            resource_guard=lambda *a: True, **kwargs)


def safe_text(value):
    text = json.dumps(value, sort_keys=True, allow_nan=False)
    assert FAKE_USER not in text and FAKE_PASSWORD not in text
    return text


def state(pid):
    path = Path('/proc') / str(pid) / 'stat'
    if not path.exists():
        return None
    raw = path.read_text()
    return raw[raw.rfind(')')+2:].split()[0]


def start_ticks(pid):
    path = Path('/proc') / str(pid) / 'stat'
    if not path.exists():
        return None
    raw = path.read_text()
    return int(raw[raw.rfind(')')+2:].split()[19])


def test_explicit_fake_credentials_and_wrong_host(tmp_path):
    path = credentials(tmp_path/'private.txt')
    assert worker.load_credentials(path, environ={}) == (FAKE_USER, FAKE_PASSWORD)
    path.write_text('machine urs.earthdata.nasa.gov.attacker.invalid\n login '
                    + FAKE_USER + '\n password ' + FAKE_PASSWORD + '\n')
    with pytest.raises(ValueError) as exc:
        worker.load_credentials(path, environ={})
    assert FAKE_PASSWORD not in str(exc.value)


@pytest.mark.parametrize('mode', [0o644, 0o640, 0o660, 0o400, 0o700])
def test_credentials_require_exact_private_mode(tmp_path, mode):
    path = credentials(tmp_path/'private.txt')
    path.chmod(mode)
    with pytest.raises(ValueError):
        worker.load_credentials(path, environ={})


def test_credentials_reject_symlink_and_hardlink(tmp_path):
    original = credentials(tmp_path/'private.txt')
    linked = tmp_path/'linked.txt'
    linked.symlink_to(original)
    with pytest.raises(ValueError):
        worker.load_credentials(linked, environ={})
    linked.unlink()
    os.link(original, linked)
    for path in (original, linked):
        with pytest.raises(ValueError):
            worker.load_credentials(path, environ={})


@pytest.mark.parametrize('text', [
    'default login synthetic_owned_worker_reader password not_a_real_password_owned_worker_canary\n',
    'machine urs.earthdata.nasa.gov login one password one\n'
    'machine urs.earthdata.nasa.gov login two password two\n',
])
def test_ambiguous_credential_selectors_are_refused(tmp_path, text):
    path = credentials(tmp_path/'private.txt', text)
    with pytest.raises(ValueError):
        worker.load_credentials(path, environ={})


def test_held_qualification_creates_no_worker_artifacts(tmp_path):
    value, root = contract(tmp_path)
    before = sorted(p.name for p in root.iterdir())
    called = []
    result = worker.run_owned(contract=value,
        qualification_gate=lambda *a: False,
        resource_guard=lambda *a: called.append('resource') or True)
    assert sorted(p.name for p in root.iterdir()) == before
    safe_text(result)
    assert not (root/'child.request.json').exists()
    assert not (root/'supervisor.receipt.json').exists()


def test_resource_hold_creates_no_worker_artifacts(tmp_path):
    value, root = contract(tmp_path)
    before = sorted(p.name for p in root.iterdir())
    result = worker.run_owned(contract=value, qualification_gate=lambda *a: True,
                             resource_guard=lambda *a: False)
    assert sorted(p.name for p in root.iterdir()) == before
    safe_text(result)


def test_child_receives_os_limits_and_owns_its_group(tmp_path):
    value, root = contract(tmp_path, '''
data={"pid":os.getpid(),"pgid":os.getpgrp(),"sid":os.getsid(0),
      "as_limit":list(resource.getrlimit(resource.RLIMIT_AS)),
      "cpu_limit":list(resource.getrlimit(resource.RLIMIT_CPU)),
      "file_limit":list(resource.getrlimit(resource.RLIMIT_FSIZE))}
(root/"child_observations.json").write_text(json.dumps(data))
''', wall=3)
    result = run(value)
    safe_text(result)
    observed = json.loads((root/'child_observations.json').read_text())
    assert observed['pid'] == observed['pgid'] == observed['sid']
    assert observed['as_limit'] == [value['limits']['address_space_bytes']]*2
    assert observed['cpu_limit'] == [value['limits']['cpu_seconds']]*2
    assert observed['file_limit'] == [value['limits']['file_size_bytes']]*2
    assert state(observed['pid']) is None


def test_stdout_stderr_and_parent_secret_environment_are_not_public(tmp_path, monkeypatch):
    monkeypatch.setenv('EARTHDATA_PASSWORD', FAKE_PASSWORD)
    monkeypatch.setenv('AWS_SECRET_ACCESS_KEY', FAKE_PASSWORD)
    value, root = contract(tmp_path, '''
private=Path(payload["credential_path"]).read_text()
print(private,flush=True)
print(private,file=sys.stderr,flush=True)
(root/"environment_observation.json").write_text(json.dumps({
 "credential_env_present":any(k in os.environ for k in
 ["EARTHDATA_PASSWORD","AWS_SECRET_ACCESS_KEY"])}))
''', wall=3)
    result = run(value)
    safe_text(result)
    observed = json.loads((root/'environment_observation.json').read_text())
    assert observed['credential_env_present'] is False
    for name in ('child.request.json', 'supervisor.receipt.json'):
        raw = (root/name).read_text()
        assert FAKE_PASSWORD not in raw and FAKE_USER not in raw


def test_frozen_injected_clock_cannot_extend_child_real_wall(tmp_path):
    value, root = contract(tmp_path, '''
signal.signal(signal.SIGTERM,signal.SIG_IGN)
(root/"child_pid.txt").write_text(str(os.getpid()))
while True:time.sleep(.05)
''', wall=.3)
    start = time.monotonic()
    result = run(value, monotonic=lambda: 0.0)
    elapsed = time.monotonic()-start
    safe_text(result)
    assert elapsed < 3
    pid = int((root/'child_pid.txt').read_text())
    assert state(pid) is None


def test_expired_review_after_slow_gate_prevents_spawn(tmp_path):
    value, root = contract(tmp_path, '(root/"child_ran").write_text("unexpected")')
    value['review_deadline'] = time.monotonic()+.05
    value['closeout_deadline'] = time.monotonic()+2
    def gate(*args):
        time.sleep(.08)
        return True
    result = worker.run_owned(contract=value, qualification_gate=gate,
                             resource_guard=lambda *args: True)
    safe_text(result)
    assert not (root/'child_ran').exists()


def test_changed_bound_entry_never_executes(tmp_path):
    value, root = contract(tmp_path, '(root/"child_ran").write_text("unexpected")')
    Path(value['entry']['path']).write_text('raise RuntimeError("changed source")\n')
    try:
        result = run(value)
    except ValueError as exc:
        assert FAKE_PASSWORD not in str(exc)
    else:
        safe_text(result)
    assert not (root/'child_ran').exists()


def test_leader_exit_does_not_leave_live_group_descendant(tmp_path):
    value, root = contract(tmp_path, '''
pid=os.fork()
if pid==0:
 signal.signal(signal.SIGTERM,signal.SIG_IGN)
 raw=Path("/proc/self/stat").read_text()
 ticks=int(raw[raw.rfind(")")+2:].split()[19])
 (root/"descendant.json").write_text(json.dumps({"pid":os.getpid(),"start_ticks":ticks}))
 while True:time.sleep(.05)
for i in range(100):
 if (root/"descendant.json").exists():break
 time.sleep(.001)
os._exit(0)
''', wall=.5)
    result = None
    try:
        result = run(value)
        safe_text(result)
        witness = json.loads((root/'descendant.json').read_text())
        assert start_ticks(witness['pid']) != witness['start_ticks'] or state(witness['pid']) in (None, 'Z')
    finally:
        # Cleanup only this test's direct child if a failed implementation left
        # it running. Its PID file was created by our own bound fixture.
        path = root/'descendant.json'
        if path.exists():
            witness = json.loads(path.read_text())
            if start_ticks(witness['pid']) == witness['start_ticks'] and state(witness['pid']) not in (None, 'Z'):
                os.kill(witness['pid'], signal.SIGKILL)


@pytest.mark.parametrize('alias', [False, 0.0])
def test_payload_month_alias_cannot_bypass_typed_scope(tmp_path, alias):
    value, root = contract(tmp_path)
    value['child_payload']['selected_month_indices'] = [alias]
    with pytest.raises(ValueError):
        worker.validate(value)
    assert not (root/'child.request.json').exists()


@pytest.mark.parametrize('witness_failure', ['missing', 'raises'])
def test_initial_witness_failure_still_terminates_and_reaps_owned_child(tmp_path, monkeypatch, witness_failure):
    value, root = contract(tmp_path, 'while True:time.sleep(.05)', wall=.5)
    original_popen = worker.subprocess.Popen
    original_proc = worker._proc
    children = []
    calls = []
    def capture(*args, **kwargs):
        child = original_popen(*args, **kwargs)
        children.append(child)
        return child
    def proc(pid):
        calls.append(pid)
        if len(calls) == 1:
            if witness_failure == 'missing':
                return None
            raise OSError('synthetic_private_exception_canary')
        return original_proc(pid)
    monkeypatch.setattr(worker.subprocess, 'Popen', capture)
    monkeypatch.setattr(worker, '_proc', proc)
    try:
        result = run(value)
        safe_text(result)
        assert 'synthetic_private_exception_canary' not in json.dumps(result)
        assert len(children) == 1
        assert state(children[0].pid) is None
        assert result['status'] == 'HOLD'
    finally:
        for child in children:
            if child.poll() is None:
                # This is our unreaped direct child, created by the synthetic
                # Popen above. Its PID cannot yet have been recycled.
                if os.getpgid(child.pid) == child.pid:
                    os.killpg(child.pid, signal.SIGKILL)
                else:
                    child.kill()
                child.wait(timeout=2)


def test_failed_reservation_finalization_does_not_report_zero_retention(tmp_path, monkeypatch):
    value, root = contract(tmp_path)
    original = worker._new
    def publish(path, raw):
        result = original(path, raw)
        if path.name == 'supervisor.receipt.json':
            raise OSError('synthetic_private_exception_canary')
        return result
    monkeypatch.setattr(worker, '_new', publish)
    result = run(value)
    safe_text(result)
    assert result['status'] == 'HOLD' and result['spawned'] is False
    assert (root/'supervisor.receipt.json').stat().st_size == worker.RESERVE
    assert result['receipt_reserved_bytes'] == worker.RESERVE
    assert result['receipt_bytes'] is None
    assert result['receipt_identity'] is None


def test_refused_closeout_preserves_full_reserved_slot(tmp_path):
    value, root = contract(tmp_path, wall=3)
    result = worker.run_owned(contract=value,
        qualification_gate=lambda *args: True,
        resource_guard=lambda phase, context: phase != 'BEFORE_CLOSEOUT')
    safe_text(result)
    assert result['status'] == 'HOLD'
    assert result['cleanup_proven'] is True
    assert result['receipt_reserved_bytes'] == worker.RESERVE
    assert result['receipt_bytes'] is None and result['receipt_identity'] is None
    assert (root/'supervisor.receipt.json').stat().st_size == worker.RESERVE


def test_process_zero_exit_never_qualifies_a_forged_scientific_receipt(tmp_path):
    value, root = contract(tmp_path, '''
(root/"forged_science_receipt.json").write_text(json.dumps({
 "source_adopted":True,"fitting_authorized":True,"accepted_bundles":333}))
''', wall=3)
    result = run(value)
    safe_text(result)
    assert result['status'] == 'CHILD_COMPLETED'
    assert result['child_outcome_qualified'] is False
    assert result['source_adopted'] is False
    assert result['fitting_authorized'] is False


def test_kernel_file_limit_bounds_synthetic_child_output(tmp_path):
    value, root = contract(tmp_path, '(root/"too_large.bin").write_bytes(bytes(4096))', wall=3)
    value['limits']['file_size_bytes'] = 1024
    result = run(value)
    safe_text(result)
    assert result['status'] == 'HOLD'
    assert result['cleanup_proven'] is True
    assert (root/'too_large.bin').stat().st_size <= 1024
    assert result['child']['exit_code'] != 0


def test_kernel_cpu_limit_ends_busy_child_before_wall_deadline(tmp_path):
    value, root = contract(tmp_path, 'while True:pass', wall=4)
    value['limits']['cpu_seconds'] = 1
    result = run(value)
    safe_text(result)
    assert result['status'] == 'HOLD'
    assert result['cleanup_proven'] is True
    assert result['failure_category'] == 'CHILD_EXIT_REFUSED'
    assert result['child']['exit_code'] in (-signal.SIGKILL, -signal.SIGXCPU)


def test_repeated_parent_sigterm_closes_child_and_restores_handler(tmp_path):
    value, root = contract(tmp_path, '''
signal.signal(signal.SIGTERM,signal.SIG_IGN)
raw=Path("/proc/self/stat").read_text()
ticks=int(raw[raw.rfind(")")+2:].split()[19])
(root/"owned_child_ready.json").write_text(json.dumps({"pid":os.getpid(),"start_ticks":ticks}))
while True:time.sleep(.01)
''', wall=4)
    public_contract = tmp_path/'public_contract.json'
    public_contract.write_text(json.dumps(value))
    parent_entry = tmp_path/'synthetic_parent.py'
    parent_entry.write_text('''
import json,signal,sys
from pathlib import Path
sys.path.insert(0,sys.argv[2])
import nldas_owned_worker as worker
value=json.loads(Path(sys.argv[1]).read_text())
old=signal.getsignal(signal.SIGTERM)
result=worker.run_owned(contract=value,qualification_gate=lambda *a:True,resource_guard=lambda *a:True)
safe={"supervisor":result,"handler_restored":signal.getsignal(signal.SIGTERM)==old}
(Path(value["artifact_root"])/"parent_returned.json").write_text(json.dumps(safe))
''')
    parent = subprocess.Popen([str(Path(sys.executable).resolve()), '-I', '-B',
        str(parent_entry), str(public_contract), str(SCRIPTS)],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True,
        env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','PYTHONDONTWRITEBYTECODE':'1'})
    witness = None
    try:
        end = time.monotonic()+3
        marker = root/'owned_child_ready.json'
        while time.monotonic()<end:
            if marker.exists():
                try:
                    witness = json.loads(marker.read_text())
                except json.JSONDecodeError:
                    pass
                else:
                    break
            assert parent.poll() is None, 'Synthetic parent exited before child readiness'
            time.sleep(.01)
        assert witness is not None
        assert start_ticks(witness['pid']) == witness['start_ticks']
        os.kill(parent.pid, signal.SIGTERM)
        time.sleep(.02)
        if parent.poll() is None:
            os.kill(parent.pid, signal.SIGTERM)
        assert parent.wait(timeout=3) == 0
        result = json.loads((root/'parent_returned.json').read_text())
        safe_text(result)
        assert result['handler_restored'] is True
        report = result['supervisor']
        assert report['status'] == 'HOLD'
        assert report['failure_category'] == 'SUPERVISOR_TERMINATED'
        assert report['cleanup_proven'] is True
        assert report['child']['exit_code'] in (-signal.SIGTERM, -signal.SIGKILL)
        assert state(witness['pid']) is None
    finally:
        if parent.poll() is None:
            os.killpg(parent.pid, signal.SIGKILL)
            parent.wait(timeout=2)
        if witness is not None and start_ticks(witness['pid']) == witness['start_ticks']:
            if state(witness['pid']) not in (None,'Z'):
                os.kill(witness['pid'], signal.SIGKILL)
