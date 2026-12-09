"""Continuation boundaries; actual transport/accounting retains its own suite."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import socket
import subprocess
import sys
import pytest

REPO=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('mean_path',REPO/'scripts/qualify_gefs_mean_path.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def test_exact_complete_calendar():
    tasks=m.all_tasks()
    assert len(tasks)==112 and len({x['url'] for x in tasks})==112
    assert [x['lead'] for x in tasks]==list(range(54,721,6))
    assert len(m.days())==28 and m.days()[0]=='2021-01-24' and m.days()[-1]=='2021-02-20'
    assert all(sum(x['target_day']==d for x in tasks)==4 for d in m.days())
    assert all(x['issue']=='2021-01-22' and x['role']=='provider_mean' for x in tasks)

def test_exact_missing_without_controls():
    pm=m.parent().read(m.PARENT/'manifest.json');tasks=m.missing_tasks(pm)
    assert len(tasks)==88 and all(x['role']=='provider_mean' for x in tasks)
    assert not any(x in pm['tasks'] for x in tasks)
    assert sum(pm['inventories']['2021-01-23']['objects'][x['key']+'.idx']['size'] for x in tasks)==466235

def test_bad_parent_sample_rejected():
    with pytest.raises(ValueError,match='Exact parent'):m.missing_tasks({'tasks':[]})

def test_inherited_prefix_is_content_bound_not_path_bound(tmp_path):
    a=tmp_path/'old';a.write_bytes(b'original\n');b=tmp_path/'new';b.write_bytes(a.read_bytes()+b'appended\n')
    m.same_prefix(b,m.identity(a))
    b.write_bytes(b'changed!\n')
    with pytest.raises(ValueError,match='prefix changed'):m.same_prefix(b,m.identity(a))

def test_truncated_prefix_refused(tmp_path):
    a=tmp_path/'old';a.write_bytes(b'original\n');b=tmp_path/'new';b.write_bytes(b'o')
    with pytest.raises(ValueError,match='Truncated'):m.same_prefix(b,m.identity(a))

def test_exclusive_phase_refuses_restart(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'RUNTIME',tmp_path);m.start_phase('indices')
    with pytest.raises(FileExistsError):m.start_phase('indices')
    with pytest.raises(ValueError):m.start_phase('all')

def test_aggregate_retention_includes_parent(tmp_path,monkeypatch):
    p=tmp_path/'parent';p.mkdir();r=tmp_path/'new';r.mkdir();(p/'old').write_bytes(b'a'*8);(r/'new').write_bytes(b'b'*4)
    monkeypatch.setattr(m,'PARENT',p);monkeypatch.setattr(m,'RUNTIME',r);monkeypatch.setattr(m,'STAGE',tmp_path)
    monkeypatch.setattr(m,'LIMITS',{**m.LIMITS,'retained_bytes':15})
    monkeypatch.setattr(m.shutil,'disk_usage',lambda _:SimpleNamespace(free=100*1024**3))
    m.guard(3)
    with pytest.raises(ValueError,match='Aggregate'):m.guard(4)

def test_joint_free_reservation(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'RUNTIME',tmp_path);monkeypatch.setattr(m,'PARENT',tmp_path/'absent')
    monkeypatch.setattr(m,'STAGE',tmp_path);monkeypatch.setattr(m.shutil,'disk_usage',lambda _:SimpleNamespace(free=70*1024**3))
    with pytest.raises(ValueError,match='Joint'):m.guard()

def test_socket_policy_restored_after_analysis_error(monkeypatch):
    original=socket.socket.connect
    def failing(**kwargs):
        with pytest.raises(RuntimeError,match='offline'):socket.create_connection(('example.com',443))
        raise ValueError('fixture')
    monkeypatch.setattr(m,'_analyze',failing)
    with pytest.raises(ValueError,match='fixture'):m.analyze()
    assert socket.socket.connect is original

def test_limits_include_old_lifetime_and_two_new_attempts():
    assert m.LIMITS['maximum_total_attempts']==90+2*(88+176)
    assert m.LIMITS['maximum_attempts_per_request']==2 and m.LIMITS['workers']==1
    assert m.LIMITS['source_body_bytes']==64*1024**2

def test_real_budget_restores_closed_ancestor(tmp_path):
    # The qualified loader intentionally refuses foreign modules, including
    # those imported by other pytest modules during collection. Test the real
    # clean-process boundary rather than weakening that guard.
    code='''import importlib.util,sys
from pathlib import Path
spec=importlib.util.spec_from_file_location("fresh_mean_path",sys.argv[1])
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
module,_=m.parent().load_original();root=Path(sys.argv[2])
(root/"requests.jsonl").write_bytes((m.PARENT/"requests.jsonl").read_bytes())
storage=module.Storage(root,m.LIMITS);budget=module.Budget(root,m.LIMITS,storage,"indices",176)
old=m.read(m.PARENT/"native_receipt.json")["counters"]
assert all(getattr(budget,k)==old[k] for k in ("bytes","observed_bytes","uncertain_bytes","request_attempts","index_bytes"))
assert budget.bytes==5978908 and budget.request_attempts==90 and not budget.pending
'''
    subprocess.run([sys.executable,'-B','-c',code,str(REPO/'scripts/qualify_gefs_mean_path.py'),str(tmp_path)],check=True)

def test_immutable_identity_refuses_symlink(tmp_path):
    a=tmp_path/'a';a.write_bytes(b'a');b=tmp_path/'b';b.symlink_to(a)
    with pytest.raises(ValueError,match='regular'):m.identity(b)
