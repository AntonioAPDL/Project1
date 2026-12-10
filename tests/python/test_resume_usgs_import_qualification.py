"""Zero-egress import repair tests; no native gauge acquisition."""
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2] / 'scripts/resume_usgs_import_qualification.py'
spec = importlib.util.spec_from_file_location('usgs_import_repair_test', SOURCE)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value)); return m.identity(path)


@pytest.fixture
def f(tmp_path, monkeypatch):
    root = tmp_path / 'new'; root.mkdir()
    old = tmp_path / 'old'; old.mkdir()
    monkeypatch.setattr(m, 'ROOT', root); monkeypatch.setattr(m, 'OLD', old)
    helpers = old / 'sources'; helpers.mkdir()
    refs = []
    for name in m.NAMES:
        path = helpers / (name+'.py'); path.write_text('QUALIFIED_FIXTURE = True\n')
        refs.append(m.identity(path)); monkeypatch.delitem(sys.modules, name, raising=False)
    task = dict(source=refs[0], plan=dict(path='plan', bytes=1, sha256='p'),
                authorization=dict(path='auth', bytes=1, sha256='a'), retained_cap=512*1024, seconds=205)
    log = root / 'usgs.child.log'
    log.write_text('Traceback (most recent call last):\n  File "'+refs[0]['path']+'", line28\n'
                   '    import qualify_usgs_modern_overlap as modern\n'
                   "ModuleNotFoundError: No module named 'qualify_usgs_modern_overlap'\n")
    outcome = dict(kind='terminal_reconciliation_packet_outcome_v1', task='usgs', returncode=1,
                   status='HOLD_PACKET_RESULT', execution_closed=False, receipt=None, packet_status=None,
                   source_adopted=False, model_fits_started=0)
    write(root/'usgs.outcome.json', outcome)
    write(root/'usgs.started.json', dict(task='usgs', plan=task['plan'], authorization=task['authorization']))
    return SimpleNamespace(root=root, old=old, refs=refs, task=task, outcome=outcome)


def test_qualified_imports_restores_path_and_modules(f):
    before = list(sys.path)
    with m.qualified_imports(f.refs):
        assert sys.path[0] == str(f.old/'sources')
        for name in m.NAMES[1:]:
            assert Path(sys.modules[name].__file__).parent == f.old/'sources'
    assert sys.path == before and all(name not in sys.modules for name in m.NAMES)


def test_shadow_module_refused_before_import(f, monkeypatch):
    monkeypatch.setitem(sys.modules, 'qualify_usgs_modern_overlap', SimpleNamespace(__file__='/tmp/wrong.py'))
    before = list(sys.path)
    with pytest.raises(ValueError, match='shadow'):
        with m.qualified_imports(f.refs):
            pytest.fail('Do not enter a shadowed source context')
    assert before == sys.path


def test_changed_source_refuses_before_import(f):
    Path(f.refs[1]['path']).write_text('changed')
    with pytest.raises(ValueError, match='evidence changed'):
        with m.qualified_imports(f.refs):
            pass


def test_import_failure_restores_path_and_new_modules(f):
    bad = Path(f.refs[1]['path']); bad.write_text('raise RuntimeError("fixture import failure")')
    f.refs[1] = m.identity(bad); before = list(sys.path)
    with pytest.raises(RuntimeError, match='fixture import failure'):
        with m.qualified_imports(f.refs):
            pass
    assert sys.path == before and all(n not in sys.modules for n in m.NAMES)


def test_exact_zero_attempt_failure_proven(f):
    m.zero_attempt_failure(m.failed_bindings(), f.task)


@pytest.mark.parametrize('path', ['usgs_month.used.json', 'usgs_month_r01'])
def test_any_native_marker_or_output_refuses_reset(f, path):
    (f.old/path).touch()
    with pytest.raises(ValueError, match='never reset'):
        m.zero_attempt_failure(m.failed_bindings(), f.task)


def test_non_import_failure_not_repairable(f):
    (f.root/'usgs.child.log').write_text('HTTP timeout after an attempt')
    with pytest.raises(ValueError, match='pre-execute import failure'):
        m.zero_attempt_failure(m.failed_bindings(), f.task)


def test_changed_original_launch_cannot_reuse_allowance(f):
    started = m.read(f.root/'usgs.started.json'); started['plan'] = {}
    write(f.root/'usgs.started.json', started)
    with pytest.raises(ValueError, match='launch scope differs'):
        m.zero_attempt_failure(m.failed_bindings(), f.task)


def test_already_observed_receipt_not_zero_attempt_failure(f):
    f.outcome['receipt'] = {}; write(f.root/'usgs.outcome.json', f.outcome)
    with pytest.raises(ValueError, match='no gauge receipt'):
        m.zero_attempt_failure(m.failed_bindings(), f.task)


def test_private_task_context_changes_only_auth_without_mutating_original(f):
    packets = dict(tasks=dict(usgs=f.task, other=dict(value=9)))
    before = json.dumps(packets, sort_keys=True)
    new = dict(path='new auth', bytes=1, sha256='n')
    actual = m.task_context(packets, new)
    assert json.dumps(packets, sort_keys=True) == before
    expected = json.loads(before); expected['tasks']['usgs']['authorization'] = new
    assert actual == expected


def test_expired_original_deadline_refused(f, monkeypatch):
    class Clock:
        @staticmethod
        def now(_): return datetime(2026,12,12,tzinfo=timezone.utc)
        @staticmethod
        def fromisoformat(v): return datetime.fromisoformat(v)
    monkeypatch.setattr(m, 'datetime', Clock)
    with pytest.raises(ValueError, match='Original finite'):
        m.open_deadline()


def test_parent_single_use_and_shared_guard_before_child(f, monkeypatch):
    authpath=f.root/'repair.auth.json'; write(authpath,{})
    dummy=write(f.root/'dummy.py',{})
    childauth=dict(path='derived', bytes=1, sha256='d')
    a=dict(runner=dummy, packets_authorization=dummy, invoke_source=dummy, qualified_sources=f.refs,
           failed_evidence=m.failed_bindings(), original_task=f.task, retained_cap=512*1024, expires_utc=m.FINAL,
           source=m.identity(SOURCE), seconds=205, child_authorization=childauth)
    calls=[]
    runner=SimpleNamespace(validate=lambda _: {},guard=lambda _,incoming: calls.append(('guard',incoming)))
    def invoke(*args, **kwargs):
        calls.append(('child',kwargs['seconds']))
        write(f.old/'usgs_month_r01/receipt.json',dict(status='DIAGNOSTIC_MONTH_CAPTURED',
              authorization=childauth,plan=f.task['plan'],request_attempts=1,source_adopted=False,model_fits_started=0))
        return dict(returncode=0)
    helper=SimpleNamespace(invoke=invoke)
    monkeypatch.setattr(m,'validate',lambda _:a)
    monkeypatch.setattr(m,'load',lambda _,name:runner if 'parent_runner' in name else helper)
    result=m.run(authpath)
    assert m.read(result['path'])['status']=='COMPLETED_SCOPED_PREPARATION'
    assert calls[0][0]=='guard' and [x for x in calls if x[0]=='child']==[('child',205)]
    with pytest.raises(ValueError,match='only once'):
        m.run(authpath)


def test_actual_frozen_five_file_import_without_execute_or_network():
    actual = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/terminal_reconciliation_20261210_r01/usgs.authorization.r02.json')
    if not actual.is_file():
        pytest.skip('The retained server-only source closure is unavailable')
    code = '''
import importlib.util,json,socket,sys
def refuse(*a,**k):raise AssertionError("Offline import fixture forbids network")
socket.create_connection=refuse
spec=importlib.util.spec_from_file_location("actual_import_repair",sys.argv[1])
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
refs=m.read(sys.argv[2])["source_bindings"]
with m.qualified_imports(refs):
    gauge=m.load(m.checked(refs[0]),"actual_qualified_gauge_no_execute")
    assert gauge.sources()==refs
assert all(n not in sys.modules for n in m.NAMES)
print(json.dumps({"status":"OFFLINE_FIVE_SOURCE_IMPORT_PASS","source_count":len(refs),"worker_execute_calls":0}))
'''
    result = subprocess.run([sys.executable,'-B','-c',code,str(SOURCE),str(actual)],
                            check=True,capture_output=True,text=True,timeout=10)
    assert json.loads(result.stdout) == dict(status='OFFLINE_FIVE_SOURCE_IMPORT_PASS', source_count=5, worker_execute_calls=0)

