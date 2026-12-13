"""Independent remote custody/lifecycle checks; every SSH/Slurm call is mocked."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shlex
import sys
import threading

import pytest

SCRIPTS = Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location('dual_site_remote_review', SCRIPTS/'run_gefs_dual_site.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
import gefs_hummingbird as hb


def setup(tmp_path, monkeypatch):
    root = tmp_path/'control'; store = tmp_path/'store'
    root.mkdir(); store.mkdir(); (root/'batches').mkdir()
    config = dict(status='PASS_REMOTE_FIXTURE', user='jaguir26',
                  remote_root='/hb/home/jaguir26/gefs', python_executable='/usr/bin/python3',
                  partition='actual-partition', account='actual-account', cpus=2)
    config_path = root/'remote.json'; m.new(config_path, config)
    authority = dict(remote_configuration=m.identity(config_path), sources=[m.identity(SCRIPTS/name) for name in m.SOURCES])
    batch = dict(batch_id='remote-case', site='hummingbird', fields=[{'field_id': 'a'*64}],
                 deadline_epoch=m.time.time()+3600,
                 caps=dict(maximum_workers=2, wall_seconds=300))
    seen = []
    monkeypatch.setattr(hb, 'validate_return', lambda *args, **kwargs: seen.append(('return', args, kwargs)))
    monkeypatch.setattr(m, 'verify_return_inventory', lambda sidecar, batch: ['batch.json'], raising=False)
    monkeypatch.setattr(m.engine, 'audit_batch', lambda b, path: dict(status='PASS_TECHNICAL_NATIVE_BATCH',
                      batch_digest=m.engine.digest(b), site='hummingbird', qualified_fields=1, remaining_fields=0))
    monkeypatch.setattr(m, 'STOP', False)
    monkeypatch.setattr(m.time, 'sleep', lambda _: None)
    return authority, batch, root, store, config, seen


class Remote:
    def __init__(self, root, store, batch, scenario='completed'):
        self.root = root; self.store = store; self.batch = batch; self.scenario = scenario
        self.calls = []; self.cancelled = False; self.status_queries = 0
        self.queue_queries = 0

    def __call__(self, argv, timeout=30):
        self.calls.append(list(argv))
        command = argv[-1] if argv else ''
        joined = ' '.join(argv)
        if 'sha256sum' in command:
            if self.scenario == 'bad_hash': return 1, 'changed'
            lines = []
            remote_base = '/hb/home/jaguir26/gefs/'+self.batch['batch_id']
            for remote_name in shlex.split(command)[2:]:
                if remote_name == remote_base+'.sbatch':
                    local = self.root/(self.batch['batch_id']+'.sbatch')
                else:
                    local = self.root/'packages'/self.batch['batch_id']/remote_name[len(remote_base)+1:]
                lines.append(m.identity(local)['sha256']+'  '+remote_name)
            if self.scenario == 'wrong_hash': lines[0] = '0'*64+lines[0][64:]
            if self.scenario == 'missing_hash': lines.pop()
            if self.scenario == 'duplicate_hash': lines.append(lines[0])
            return 0, '\n'.join(lines)+'\n'
        if 'sbatch --parsable' in command:
            if self.scenario == 'submission_unknown': return 1, ''
            if self.scenario == 'cluster_submission': return 0, '1234;unexpected-cluster\n'
            return 0, '1234\n'
        if command.startswith('squeue '):
            self.queue_queries += 1
            if self.scenario == 'status_unavailable' and self.queue_queries == 1:
                return 1, ''
            if self.scenario == 'deadline' and self.queue_queries == 1:
                self.batch['deadline_epoch'] = 0
            if self.scenario == 'stop' and self.queue_queries == 1:
                m.STOP = True
            if self.scenario in ('completed', 'return_failed') and self.queue_queries >= 2:
                return 0, ''
            owner = 'other' if self.scenario == 'changed_owner' else 'jaguir26'
            state = 'RUNNING' if not self.cancelled else 'CANCELLED'
            return 0, f'1234|{owner}|gefs-remote-case|{state}|/hb/home/jaguir26/gefs/remote-case\n'
        if command.startswith('scancel '):
            self.cancelled = True
            return 0, ''
        if command.startswith('sacct '):
            self.status_queries += 1
            if self.cancelled:
                return 0, '1234|jaguir26|gefs-remote-case|CANCELLED|0:15|start|end|/hb/home/jaguir26/gefs/remote-case\n'
            if self.scenario in ('status_unavailable', 'changed_owner'):
                return 1, ''
            if self.scenario == 'deadline':
                self.batch['deadline_epoch'] = 0
                return 0, '1234|jaguir26|gefs-remote-case|RUNNING|0:0|start|end|/hb/home/jaguir26/gefs/remote-case\n'
            if self.scenario == 'stop':
                m.STOP = True
                return 0, '1234|jaguir26|gefs-remote-case|RUNNING|0:0|start|end|/hb/home/jaguir26/gefs/remote-case\n'
            if self.scenario == 'running':
                return 0, '1234|jaguir26|gefs-remote-case|RUNNING|0:0|start|end|/hb/home/jaguir26/gefs/remote-case\n'
            return 0, '1234|jaguir26|gefs-remote-case|COMPLETED|0:0|start|end|/hb/home/jaguir26/gefs/remote-case\n'
        if 'rsync' in argv and any('.output/' in arg for arg in argv):
            if self.scenario == 'return_failed': return 1, ''
            output = self.store/self.batch['batch_id']
            output.mkdir(exist_ok=False)
            m.new(output/'batch.final.json', dict(status='PASS_TECHNICAL_NATIVE_BATCH'))
        if 'rsync' in argv and any(arg.endswith('.output.return.json') for arg in argv):
            Path(str(self.store/self.batch['batch_id'])+'.return.json').write_text('{}\n')
        return 0, ''


def test_remote_submission_requires_package_and_script_hash_check_first(tmp_path, monkeypatch):
    a, batch, root, store, _, seen = setup(tmp_path, monkeypatch)
    remote = Remote(root, store, batch)
    monkeypatch.setattr(m, 'bounded_run', remote)
    result = m.run_remote(a, batch, root, store)
    assert result['site'] == 'hummingbird' and result['remote_retained'] is True
    hashes = [i for i, call in enumerate(remote.calls) if 'sha256sum' in call[-1]]
    submits = [i for i, call in enumerate(remote.calls) if 'sbatch --parsable' in call[-1]]
    assert hashes and submits and max(hashes) < min(submits), 'Remote sources/script must be verified before submit'
    check_text = '\n'.join(remote.calls[i][-1] for i in hashes)
    assert 'package.json' in check_text and '.sbatch' in check_text and 'sources/' in check_text
    assert seen and seen[0][2]['expected_batch_sha256'] == m.engine.digest(batch)
    assert not remote.cancelled
    assert remote.queue_queries == 2 and remote.status_queries == 1
    queue_calls = [i for i, call in enumerate(remote.calls) if call[-1].startswith('squeue ')]
    accounting_calls = [i for i, call in enumerate(remote.calls) if call[-1].startswith('sacct ')]
    assert max(queue_calls) < min(accounting_calls), 'Accounting is terminal reconciliation after queue exit'


@pytest.mark.parametrize('scenario', ['bad_hash', 'wrong_hash', 'missing_hash', 'duplicate_hash'])
def test_failed_remote_hash_check_never_submits(tmp_path, monkeypatch, scenario):
    a, batch, root, store, _, _ = setup(tmp_path, monkeypatch)
    remote = Remote(root, store, batch, scenario)
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError): m.run_remote(a, batch, root, store)
    assert any('sha256sum' in call[-1] for call in remote.calls)
    assert not any('sbatch --parsable' in call[-1] for call in remote.calls)
    assert not remote.cancelled


def test_unknown_submission_is_held_without_guessing_job_id(tmp_path, monkeypatch):
    a, batch, root, store, _, _ = setup(tmp_path, monkeypatch)
    remote = Remote(root, store, batch, 'submission_unknown')
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError, match='SUBMISSION'): m.run_remote(a, batch, root, store)
    assert not remote.cancelled
    assert not any('scancel ' in call[-1] for call in remote.calls)
    # Remote namespace stays spent; it is not removed on uncertain submission.
    assert (root/'packages'/'remote-case'/'package.json').exists()


def test_unexpected_cluster_still_records_and_reconciles_known_job_id(tmp_path, monkeypatch):
    a, batch, root, store, _, _ = setup(tmp_path, monkeypatch)
    remote = Remote(root, store, batch, 'cluster_submission')
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError, match='SUBMISSION'): m.run_remote(a, batch, root, store)
    record = json.loads((root/'remote-case.slurm.json').read_text())
    assert record['job_id'] == '1234'
    assert any(call[-1].startswith('squeue ') for call in remote.calls)


def test_status_failure_cancels_only_after_fresh_owned_identity_and_closes(tmp_path, monkeypatch):
    a, batch, root, store, _, _ = setup(tmp_path, monkeypatch)
    remote = Remote(root, store, batch, 'status_unavailable')
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError): m.run_remote(a, batch, root, store)
    assert remote.cancelled, 'Known remote job must not be abandoned after local polling error'
    queries = [i for i, call in enumerate(remote.calls) if call[-1].startswith('squeue ')]
    cancellations = [i for i, call in enumerate(remote.calls) if call[-1].startswith('scancel ')]
    assert queries and cancellations and max(queries) < min(cancellations)
    assert remote.queue_queries >= 2 and remote.status_queries >= 1, \
        'Cancellation must follow fresh queue ownership and receive terminal accounting'
    assert (root/'remote-case.slurm.json').exists()
    cleanup = [path for path in root.glob('*') if 'cleanup' in path.name or 'closure' in path.name]
    assert cleanup, 'Remote cleanup must have a durable record'


def test_changed_remote_owner_is_held_without_cancelling_other_job(tmp_path, monkeypatch):
    a, batch, root, store, _, _ = setup(tmp_path, monkeypatch)
    remote = Remote(root, store, batch, 'changed_owner')
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError): m.run_remote(a, batch, root, store)
    assert not remote.cancelled
    assert any(call[-1].startswith('squeue ') for call in remote.calls)


@pytest.mark.parametrize('scenario', ['deadline', 'stop'])
def test_deadline_or_peer_stop_does_not_abandon_known_remote_job(tmp_path, monkeypatch, scenario):
    a, batch, root, store, _, _ = setup(tmp_path, monkeypatch)
    remote = Remote(root, store, batch, scenario)
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError): m.run_remote(a, batch, root, store)
    assert remote.cancelled
    assert remote.queue_queries >= 2 and remote.status_queries >= 1
    assert any(call[-1].startswith('squeue ') for call in remote.calls)


def test_expired_batch_is_not_submitted_after_staging(tmp_path, monkeypatch):
    a, batch, root, store, _, _ = setup(tmp_path, monkeypatch)
    batch['deadline_epoch'] = 0
    remote = Remote(root, store, batch)
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError): m.run_remote(a, batch, root, store)
    assert not any('sbatch --parsable' in call[-1] for call in remote.calls)


def test_remote_return_failure_keeps_completed_job_and_payloads_for_review(tmp_path, monkeypatch):
    a, batch, root, store, _, _ = setup(tmp_path, monkeypatch)
    remote = Remote(root, store, batch, 'return_failed')
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError, match='RETURN'): m.run_remote(a, batch, root, store)
    assert (root/'remote-case.slurm.json').exists()
    assert not any('--delete' in call for call in remote.calls)
    assert not remote.cancelled, 'A completed job must not be cancelled after transfer failure'


def test_slurm_workdir_matches_recorded_ownership_not_only_shell_cd(tmp_path):
    worker = tmp_path/'worker.py'; worker.write_text('pass\n')
    package = hb.prepare_remote_package([hb.identity(worker)], tmp_path/'package', entrypoint='worker.py')
    text = hb.render_sbatch(package, remote_root='/hb/home/jaguir26/gefs/owned',
        python_executable='/usr/bin/python3', partition='actual', account='actual')
    assert '#SBATCH --chdir=/hb/home/jaguir26/gefs/owned' in text


def test_remote_command_output_is_bounded_during_read_and_child_reaped(tmp_path):
    pidfile = tmp_path/'pid'
    code = ('import os,pathlib,sys,time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); '
            'os.write(1,b"x"*(129*1024)); time.sleep(30)')
    with pytest.raises(ValueError, match='COMMAND_OUTPUT_CAP'):
        m.bounded_run([sys.executable, '-c', code, str(pidfile)], timeout=5)
    pid = int(pidfile.read_text())
    assert m.process(pid).get('absent'), 'Output overflow must not leave the command running'


def test_remote_command_timeout_reaps_only_owned_child(tmp_path):
    pidfile = tmp_path/'pid'
    code = ('import os,pathlib,sys,time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); '
            'time.sleep(30)')
    with pytest.raises((ValueError, TimeoutError)):
        m.bounded_run([sys.executable, '-c', code, str(pidfile)], timeout=.5)
    pid = int(pidfile.read_text())
    assert m.process(pid).get('absent'), 'A timed-out remote command must be reaped'


@pytest.mark.parametrize('sites,workers', [(('local','hummingbird'), (5,4)),
                                         (('local','local'), (2,2)),
                                         (('local','hummingbird','other'), (1,1,1))])
def test_combined_limit_refuses_before_any_site_dispatch(tmp_path, monkeypatch, sites, workers):
    called = []
    monkeypatch.setattr(m, 'run_local', lambda *a: called.append('local'))
    monkeypatch.setattr(m, 'run_remote', lambda *a: called.append('remote'))
    jobs = [dict(site=site, caps=dict(maximum_workers=n)) for site,n in zip(sites, workers)]
    with pytest.raises(ValueError, match='COMBINED_WORKER_CAP'):
        m.dispatch_group({}, jobs, tmp_path, tmp_path)
    assert not called


def test_disjoint_local_and_remote_batches_actually_overlap_with_eight_total_workers(tmp_path, monkeypatch):
    barrier = threading.Barrier(2)
    observed = []
    monkeypatch.setattr(m, 'STOP', False)
    def site(authority, batch, root, store):
        observed.append(batch['site'])
        barrier.wait(timeout=2)
        return {'site': batch['site']}
    monkeypatch.setattr(m, 'run_local', site); monkeypatch.setattr(m, 'run_remote', site)
    jobs = [dict(site=site, caps=dict(maximum_workers=4)) for site in ('local','hummingbird')]
    result = m.dispatch_group({}, jobs, tmp_path, tmp_path)
    assert sorted(x['site'] for x in result) == ['hummingbird','local']
    assert sorted(observed) == ['hummingbird','local']


def test_local_peer_failure_waits_for_remote_cleanup_before_returning(tmp_path, monkeypatch):
    started = threading.Event(); closed = threading.Event()
    monkeypatch.setattr(m, 'STOP', False)
    def remote(authority, batch, root, store):
        started.set()
        try:
            for _ in range(1000):
                if m.STOP: raise ValueError('REMOTE_STOP_REQUESTED')
                closed.wait(.001)
            raise AssertionError('Peer stop never delivered')
        finally:
            closed.set()
    def local(*args):
        assert started.wait(2)
        raise ValueError('LOCAL_BATCH_FAILED')
    monkeypatch.setattr(m, 'run_local', local); monkeypatch.setattr(m, 'run_remote', remote)
    jobs = [dict(site=site, caps=dict(maximum_workers=4)) for site in ('local','hummingbird')]
    with pytest.raises(ValueError): m.dispatch_group({}, jobs, tmp_path, tmp_path)
    assert m.STOP is True and closed.is_set(), 'Mixed failure must close the remote peer before release'


def return_inventory(tmp_path):
    field = 'a'*64
    batch = dict(fields=[dict(field_id=field, range=dict(start=0, end=99))], caps=dict(logical_bytes=5000))
    paths = ['batch.json','batch.start.json','requests.jsonl','daily.json','batch.final.json',
             'native/'+field+'.grib2','qualified/'+field+'.json']
    receipt = dict(kind='gefs_hummingbird_return_v1', site='hummingbird', closed=True,
                   batch_sha256=m.engine.digest(batch), field_ids=[field],
                   members=[dict(path=path, bytes=100 if path.startswith('native/') else 64,
                                 sha256='b'*64) for path in paths])
    path = tmp_path/'inventory.json'; m.new(path, receipt)
    return path, batch, receipt


def test_return_inventory_exact_membership_is_checked_before_transfer(tmp_path):
    path, batch, receipt = return_inventory(tmp_path)
    assert m.verify_return_inventory(path, batch) == [row['path'] for row in receipt['members']]


@pytest.mark.parametrize('mutation', ['site','hash','duplicate','traversal','batch','closed','native_size','total'])
def test_return_inventory_refuses_invalid_or_unpriced_transfer_before_payload(tmp_path, mutation):
    path, batch, receipt = return_inventory(tmp_path)
    if mutation == 'site': receipt['site'] = 'other'
    elif mutation == 'hash': receipt['members'][0]['sha256'] = 'z'*64
    elif mutation == 'duplicate': receipt['members'][1] = receipt['members'][0]
    elif mutation == 'traversal': receipt['members'][0]['path'] = '../outside'
    elif mutation == 'batch': receipt['batch_sha256'] = 'c'*64
    elif mutation == 'closed': receipt['closed'] = False
    elif mutation == 'native_size': receipt['members'][-2]['bytes'] = 99
    elif mutation == 'total': batch['caps']['logical_bytes'] = 1; receipt['batch_sha256'] = m.engine.digest(batch)
    path.write_bytes(m.engine.canonical(receipt))
    with pytest.raises(ValueError): m.verify_return_inventory(path, batch)
