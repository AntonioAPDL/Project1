"""Fake-process tests: the controller itself never contacts a provider."""
import fcntl
import importlib.util
import json
from pathlib import Path
import signal
import socket
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('gefs_campaign_controller',ROOT/'scripts/run_gefs_preparation_campaign.py')
m = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(m)


@pytest.fixture
def world(tmp_path,monkeypatch):
    campaign = tmp_path/'campaign_runtime'/'gefs_remaining_origins_20261208_r01'
    control = tmp_path/'evidence_runtime'/'controller'
    (campaign/'sources').mkdir(parents=True); control.mkdir(parents=True)
    monkeypatch.setattr(m,'CAMPAIGN',campaign); monkeypatch.setattr(m,'CONTROL',control)
    monkeypatch.setattr(socket,'socket',lambda *a,**k: pytest.fail('Controller attempted a network connection'))
    (control/'source_binding.json').write_text('{}')
    return campaign,control


class Child:
    def __init__(self,pid,outcomes): self.pid,self.outcomes,self.returncode = pid,list(outcomes),None
    def wait(self,timeout):
        value = self.outcomes.pop(0)
        if isinstance(value,BaseException): raise value
        self.returncode = value
        return value
    def poll(self): return self.returncode


def process_factory(outcomes,calls):
    def create(command,**kwargs):
        calls.append((command,kwargs))
        return Child(1000+len(calls),outcomes[len(calls)-1])
    return create


def test_default_plan_spawns_nothing_and_creates_nothing(world,monkeypatch,capsys):
    _,control = world
    before = sorted(str(p) for p in control.rglob('*'))
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**k: pytest.fail('Offline plan spawned a process'))
    monkeypatch.setattr(m.os,'execv',lambda *a,**k: pytest.fail('Offline plan replaced the process'))
    assert m.main([]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan['network_requests'] == plan['subprocesses_started'] == 0
    assert [command[3] for command in plan['commands']] == ['indices','native','replay']
    assert sorted(str(p) for p in control.rglob('*')) == before


def test_arbitrary_config_cannot_expand_the_fixed_campaign(world):
    with pytest.raises(ValueError,match='registered frozen configuration'):
        m.main(['--configuration','/tmp/other-config.json'])


def test_successful_chain_runs_only_the_fixed_stages_and_existing_freeze(world,monkeypatch):
    campaign,control = world; calls=[]
    monkeypatch.setattr(m,'verify_binding',lambda binding: None)
    before = signal.getsignal(signal.SIGTERM)
    assert m.run_chain({},popen=process_factory([[0],[0],[0]],calls)) == 0
    assert [command[3] for command,_ in calls] == list(m.PHASES)
    assert all(kwargs == {'cwd':str(campaign),'start_new_session':True} for _,kwargs in calls)
    assert all('--resume' in command and '--frozen' in command for command,_ in calls)
    assert all('--execute' in calls[i][0] for i in (0,1)) and '--execute' not in calls[2][0]
    status = m.read(control/'status.json')
    assert status['status'] == 'complete' and status['completed_stages'] == list(m.PHASES)
    assert status['model_fits_started'] == 0 and not status['source_recipe_adopted']
    assert signal.getsignal(signal.SIGTERM) == before


@pytest.mark.parametrize('failed_phase',[0,1,2])
def test_nonzero_child_never_retries_or_advances(world,monkeypatch,failed_phase):
    _,control=world;calls=[]
    monkeypatch.setattr(m,'verify_binding',lambda binding: None)
    outcomes=[[0]]*failed_phase+[[2]]
    assert m.run_chain({},popen=process_factory(outcomes,calls)) == 2
    assert len(calls) == failed_phase+1
    status=m.read(control/'status.json')
    assert status['status']=='failed' and status['phase']==m.PHASES[failed_phase]
    assert status['completed_stages']==list(m.PHASES[:failed_phase])


def test_heartbeat_records_live_child_without_spawning_another(world,monkeypatch):
    campaign,control=world;calls=[]
    monkeypatch.setattr(m,'verify_binding',lambda binding: None)
    (campaign/'progress.json').write_text('{"completed_tasks":20}')
    writes=[]; actual=m.atomic_json
    monkeypatch.setattr(m,'atomic_json',lambda path,value:(writes.append(dict(value)),actual(path,value))[1])
    timeout=subprocess.TimeoutExpired('fixture',30)
    assert m.run_chain({},popen=process_factory([[timeout,0],[0],[0]],calls))==0
    assert len(calls)==3
    running=[row for row in writes if row['status']=='running' and row['child_pid']==1001]
    assert len(running)>=4  # start and heartbeat, each in per-run and latest status files
    assert all(row['collector_progress']['completed_tasks']==20 for row in running)


@pytest.mark.parametrize('start_at,expected',[('native',['native','replay']),('replay',['replay'])])
def test_manual_start_option_is_only_a_suffix(world,monkeypatch,start_at,expected):
    calls=[];monkeypatch.setattr(m,'verify_binding',lambda binding: None)
    assert m.run_chain({},start_at=start_at,popen=process_factory([[0]]*len(expected),calls))==0
    assert [command[3] for command,_ in calls]==expected


def test_controller_termination_kills_only_its_child_process_group(world,monkeypatch):
    _,control=world;calls=[];killed=[]
    monkeypatch.setattr(m,'verify_binding',lambda binding: None)
    monkeypatch.setattr(m.os,'killpg',lambda pid,sig:killed.append((pid,sig)))
    stopped=m.ControllerStop(signal.SIGTERM)
    assert m.run_chain({},popen=process_factory([[stopped,-signal.SIGTERM]],calls))==143
    assert len(calls)==1 and killed==[(1001,signal.SIGTERM)]
    assert m.read(control/'status.json')['status']=='terminated'


def test_second_controller_is_refused_before_any_child(world,monkeypatch):
    _,control=world;calls=[]
    with (control/'.controller.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):m.run_chain({},popen=process_factory([[0]],calls))
    assert calls==[]


def test_child_ignoring_termination_gets_finite_group_kill(world,monkeypatch):
    killed=[];monkeypatch.setattr(m.os,'killpg',lambda pid,sig:killed.append((pid,sig)))
    child=Child(55,[subprocess.TimeoutExpired('fixture',10),-9])
    m.terminate(child)
    assert killed==[(55,signal.SIGTERM),(55,signal.SIGKILL)]


def seed_collector(world):
    campaign,control=world
    cfg={'kind':'gefs_remaining_origins_preparation','output_root':str(campaign),
         'permissions':{'model_fitting':False,'source_adoption':False,'reference_replacement':False,'article_changes':False}}
    records=[]
    for name,raw in [(m.ENTRY,b'# fixture runner\n'),(m.CONFIGURATION,json.dumps(cfg).encode())]:
        original=campaign/name;original.write_bytes(raw)
        frozen=campaign/'sources'/name;frozen.write_bytes(raw)
        records.append({'original':m.identity(original),'frozen':m.identity(frozen)})
    (campaign/'source_freeze.json').write_text(json.dumps({'kind':'gefs_remaining_origins_source_freeze','sources':records}))
    (control/'source_binding.json').unlink()
    return cfg


def test_snapshot_binds_actual_controller_config_runner_and_prior_freeze(world):
    campaign,control=world;seed_collector(world)
    binding=m.snapshot();m.verify_binding(binding)
    assert Path(binding['controller_frozen']['path']).read_bytes()==Path(m.__file__).read_bytes()
    assert Path(binding['configuration_copy']['path']).read_bytes()==(campaign/'sources'/m.CONFIGURATION).read_bytes()
    (campaign/'sources'/m.ENTRY).write_bytes(b'changed runner')
    with pytest.raises(ValueError,match='identity'):m.verify_binding(binding)


def test_missing_existing_freeze_or_fitting_permission_cannot_start(world):
    with pytest.raises(FileNotFoundError):m.collector_binding()
    campaign,_=world;cfg=seed_collector(world)
    cfg['permissions']['model_fitting']=True
    for path in (campaign/m.CONFIGURATION,campaign/'sources'/m.CONFIGURATION):path.write_text(json.dumps(cfg))
    freeze=m.read(campaign/'source_freeze.json')
    for row in freeze['sources']:
        if Path(row['original']['path']).name==m.CONFIGURATION:
            for role in ('original','frozen'):row[role]=m.identity(row[role]['path'])
    (campaign/'source_freeze.json').write_text(json.dumps(freeze))
    with pytest.raises(ValueError,match='cannot authorize'):m.collector_binding()
