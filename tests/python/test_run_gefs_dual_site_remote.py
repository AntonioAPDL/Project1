"""Independent remote custody/lifecycle checks; every SSH/Slurm call is mocked."""
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import shlex
import socket
import sys
import threading

import pytest

SCRIPTS = Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location('dual_site_remote_review', SCRIPTS/'run_gefs_dual_site.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
import gefs_hummingbird as hb
import gefs_hummingbird_sftp as sftp


def setup(tmp_path, monkeypatch):
    root = tmp_path/'control'; store = tmp_path/'store'
    root.mkdir(); store.mkdir(); (root/'batches').mkdir()
    config = dict(status='PASS_REMOTE_FIXTURE', user='jaguir26',
                  remote_root='/hb/home/jaguir26/gefs', python_executable='/usr/bin/python3',
                  partition='actual-partition', account='actual-account', cpus=2)
    socket_parent = root/'mux'
    socket_parent.mkdir(mode=0o700)
    socket_path = socket_parent/'s'
    channel = socket.socket(socket.AF_UNIX)
    channel.bind(str(socket_path)); channel.close(); socket_path.chmod(0o600)
    config.update(transfer_host='hb.ucsc.edu', control_socket=str(socket_path),
                  control_socket_binding=sftp.socket_identity(socket_path))
    software = root/'software.json'
    m.new(software, dict(status='PASS_OFFLINE_SOFTWARE', actual_HTTP_requests=0,
        interpreter=dict(path=config['python_executable']), dependencies=dict(requests='fixture', eccodes='fixture')))
    storage = root/'storage.json'
    m.new(storage, dict(status='PASS_REMOTE_RESOURCE_ADMISSION', user_quota_checked=True,
        native_retention_reserved_bytes=4*m.GIB, native_inode_reservation=30000,
        free_bytes_after_reservation=10*m.GIB, root=config['remote_root']))
    config.update(software_report=m.identity(software), qualified_storage=m.identity(storage))
    config_path = root/'remote.configuration.json'; m.new(config_path, config)
    # Socket ownership is verified by the real SFTP helper. SSH's production
    # path grammar is independently tested; permit only this private test path.
    options = hb.ssh_options
    monkeypatch.setattr(hb, 'ssh_options', lambda value=None:
        ['-o', 'ControlPath='+value, '-o', 'ControlMaster=no']+options()
        if value == str(socket_path) else options(value))
    authority = dict(remote_configuration=m.identity(config_path), sources=[m.identity(SCRIPTS/name) for name in m.SOURCES])
    batch = dict(batch_id='remote-case', site='hummingbird', fields=[{'field_id': 'a'*64}],
                 deadline_epoch=m.time.time()+3600,
                 caps=dict(maximum_workers=2, wall_seconds=300, allocated_bytes=m.MIB))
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
        self.remote_directories = {'/hb/home/jaguir26/gefs'}
        self.sftp_batches = []

    def __call__(self, argv, timeout=30):
        self.calls.append(list(argv))
        command = argv[-1] if argv else ''
        joined = ' '.join(argv)
        if command.startswith('mkdir '):
            self.remote_directories.add(shlex.split(command)[-1])
            return 0, ''
        if 'sftp' in argv:
            text = Path(argv[argv.index('-b')+1]).read_text()
            self.sftp_batches.append(text)
            for line in text.splitlines():
                cells = shlex.split(line)
                cells[0] = cells[0].lstrip('@')
                if cells[0] == 'mkdir':
                    if cells[1] in self.remote_directories:
                        return 1, 'Refuse existing remote directory'
                    self.remote_directories.add(cells[1])
                elif cells[0] == 'get':
                    if '.output/' in cells[1] and self.scenario == 'return_failed':
                        return 1, 'Simulated return interruption'
                    local = Path(cells[2])
                    if cells[1].endswith('.storage.capacity.json'):
                        size = self.batch['caps']['allocated_bytes']
                        source = m.identity(SCRIPTS/'gefs_hummingbird_capacity.py')
                        source['path'] = '/hb/home/jaguir26/gefs/sources/gefs_hummingbird_capacity.py'
                        proof = dict(status='PASS_BATCH_WRITE_CAPACITY', source=source,
                            batch_sha256=m.engine.digest(self.batch), slurm_job_id='1234',
                            requested_bytes=size, demonstrated_bytes=size, allocated_blocks_bytes=size,
                            block_accounting_available=True, evidence_method='posix_block_allocation',
                            requested_inodes=2*len(self.batch['fields'])+9,
                            demonstrated_inodes=2*len(self.batch['fields'])+9,
                            work_removed=True, actual_HTTP_requests=0, quota_query_available=False)
                        if self.scenario == 'capacity_batch':proof['batch_sha256'] = '0'*64
                        if self.scenario == 'capacity_blocks':proof['allocated_blocks_bytes'] = size-1
                        if self.scenario == 'capacity_source':proof['source']['sha256'] = '0'*64
                        if self.scenario in ('capacity_beegfs', 'capacity_beegfs_short_read'):
                            proof.update(allocated_blocks_bytes=0, block_accounting_available=False,
                                evidence_method='full_write_fsync_readback', actual_bytes_written=size,
                                actual_bytes_read_verified=size, full_write_readback_verified=True)
                        if self.scenario == 'capacity_beegfs_short_read':proof['actual_bytes_read_verified'] = size-1
                        local.write_bytes(m.engine.canonical(proof))
                    elif cells[1].endswith('.output.return.json'):
                        local.write_text('{}\n')
                    else:
                        local.write_text('{}\n')
                        final = self.store/self.batch['batch_id']/'batch.final.json'
                        if not final.exists():
                            m.new(final, dict(status='PASS_TECHNICAL_NATIVE_BATCH'))
            return 0, ''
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
            if (self.scenario in ('completed', 'return_failed') or self.scenario.startswith('capacity_')) and self.queue_queries >= 2:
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
    assert not any('rsync' in call or 'scp' in call for call in remote.calls)
    uploads = [text for text in remote.sftp_batches if '@put ' in text]
    assert len(uploads) == 1
    package = m.read(root/'packages'/'remote-case'/'package.json')
    assert sum(line.startswith('@put ') for line in uploads[0].splitlines()) == len(package['members'])+2
    assert sum(line == '@mkdir "/hb/home/jaguir26/gefs/remote-case"' for line in uploads[0].splitlines()) == 1
    assert not any(call[-1].startswith('mkdir ') for call in remote.calls), 'SFTP owns the new staging namespace'
    downloads = [text for text in remote.sftp_batches if '@get ' in text]
    assert len(downloads) == 2 and '.output.return.json' in downloads[0] and '.output/batch.json' in downloads[1]
    assert '.storage.capacity.json' in downloads[0]
    assert m.read(root/'remote-case.capacity.json')['quota_query_available'] is False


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


def replace_config(a, root, config):
    path = root/'remote.configuration.json'
    path.write_bytes(m.engine.canonical(config))
    a['remote_configuration'] = m.identity(path)


def test_replaced_private_mux_socket_blocks_before_upload_or_job(tmp_path, monkeypatch):
    a, batch, root, store, config, _ = setup(tmp_path, monkeypatch)
    path = Path(config['control_socket'])
    path.rename(path.with_name('old-socket'))
    channel = socket.socket(socket.AF_UNIX)
    channel.bind(str(path)); channel.close(); path.chmod(0o600)
    remote = Remote(root, store, batch)
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError, match='BOUND_CONTROL_SOCKET_CHANGED'):
        m.run_remote(a, batch, root, store)
    assert remote.calls == [] and not (root/'remote-case.slurm.json').exists()


@pytest.mark.parametrize('proof,change', [
    ('software_report', dict(status='HOLD')),
    ('software_report', dict(actual_HTTP_requests=1)),
    ('software_report', dict(interpreter=dict(path='/different/python'))),
    ('software_report', dict(dependencies=dict(requests='fixture'))),
    ('qualified_storage', dict(status='HOLD')),
    ('qualified_storage', dict(user_quota_checked=False)),
    ('qualified_storage', dict(native_retention_reserved_bytes=4*m.GIB-1)),
    ('qualified_storage', dict(native_inode_reservation=29999)),
    ('qualified_storage', dict(free_bytes_after_reservation=10*m.GIB-1)),
    ('qualified_storage', dict(root='/different/remote/root')),
])
def test_wrong_remote_software_or_quota_evidence_refuses_before_transfer(tmp_path, monkeypatch, proof, change):
    a, batch, root, store, config, _ = setup(tmp_path, monkeypatch)
    path = Path(config[proof]['path'])
    value = m.read(path); value.update(change)
    path.write_bytes(m.engine.canonical(value)); config[proof] = m.identity(path)
    replace_config(a, root, config)
    remote = Remote(root, store, batch)
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError):
        m.run_remote(a, batch, root, store)
    assert remote.calls == []


def test_missing_remote_proof_cannot_be_replaced_by_pass_label(tmp_path, monkeypatch):
    a, batch, root, store, config, _ = setup(tmp_path, monkeypatch)
    del config['qualified_storage']
    replace_config(a, root, config)
    remote = Remote(root, store, batch)
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError, match='SOFTWARE_AND_STORAGE_EVIDENCE_REQUIRED'):
        m.run_remote(a, batch, root, store)
    assert remote.calls == []


def test_old_feeder_route_does_not_silently_replace_qualified_direct_host(tmp_path, monkeypatch):
    a, batch, root, store, config, _ = setup(tmp_path, monkeypatch)
    config['transfer_host'] = 'hbfeeder.ucsc.edu'
    replace_config(a, root, config)
    remote = Remote(root, store, batch)
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError, match='QUALIFIED_DIRECT_SFTP_ENDPOINT_REQUIRED'):
        m.run_remote(a, batch, root, store)
    assert remote.calls == []


@pytest.mark.parametrize('invocation_matches', [True, False])
def test_qualified_venv_invocation_is_distinct_from_resolved_base_binary(tmp_path, monkeypatch, invocation_matches):
    a, _, root, _, config, _ = setup(tmp_path, monkeypatch)
    path = Path(config['software_report']['path'])
    report = m.read(path)
    report['interpreter']['path'] = '/resolved/base/python3'
    report['interpreter_invocation'] = config['python_executable'] if invocation_matches else '/different/venv/python'
    path.write_bytes(m.engine.canonical(report))
    config['software_report'] = m.identity(path)
    replace_config(a, root, config)
    if invocation_matches:
        assert m.remote_connection(a)['python_executable'] == config['python_executable']
    else:
        with pytest.raises(ValueError, match='QUALIFIED_PRODUCTION_INTERPRETER_REQUIRED'):
            m.remote_connection(a)


@pytest.mark.parametrize('scenario', ['capacity_batch', 'capacity_blocks', 'capacity_source', 'capacity_beegfs_short_read'])
def test_tampered_pre_request_capacity_receipt_blocks_payload_return(tmp_path, monkeypatch, scenario):
    a, batch, root, store, _, _ = setup(tmp_path, monkeypatch)
    remote = Remote(root, store, batch, scenario)
    monkeypatch.setattr(m, 'bounded_run', remote)
    with pytest.raises(ValueError, match='REMOTE_PRE_REQUEST_CAPACITY_PROOF_FAILED'):
        m.run_remote(a, batch, root, store)
    downloads = [text for text in remote.sftp_batches if '@get ' in text]
    assert len(downloads) == 1
    assert not (store/'remote-case').exists()
    assert not remote.cancelled, 'Completed remote payloads remain held for proof review'


def capacity_protocol_config(a, root, config):
    source = m.identity(SCRIPTS/'gefs_hummingbird_capacity.py')
    source['path'] = '/hb/home/jaguir26/gefs/sources/gefs_hummingbird_capacity.py'
    proof_path = root/'capacity.qualification.json'
    m.new(proof_path, dict(status='PASS_BATCH_WRITE_CAPACITY', requested_bytes=32*m.MIB,
        demonstrated_bytes=32*m.MIB, allocated_blocks_bytes=32*m.MIB,
        block_accounting_available=True, evidence_method='posix_block_allocation',
        requested_inodes=265, demonstrated_inodes=265, work_removed=True, actual_HTTP_requests=0,
        quota_query_available=False, source=source))
    storage_path = Path(config['qualified_storage']['path'])
    storage = dict(status='PASS_BOUNDED_CAPACITY_PROTOCOL', quota_query_available=False,
        user_quota_checked=False, per_batch_capacity_probe_required=True,
        capacity_qualification=m.identity(proof_path), native_retention_cap_bytes=4*m.GIB,
        native_inode_reservation=30000, free_bytes_after_reservation=10*m.GIB,
        root=config['remote_root'])
    storage_path.write_bytes(m.engine.canonical(storage))
    config['qualified_storage'] = m.identity(storage_path)
    replace_config(a, root, config)
    return proof_path, storage_path


def test_actual_bounded_capacity_protocol_qualifies_without_claiming_admin_quota(tmp_path, monkeypatch):
    a, _, root, _, config, _ = setup(tmp_path, monkeypatch)
    _, path = capacity_protocol_config(a, root, config)
    result = m.remote_connection(a)
    proof = m.read(result['qualified_storage']['path'])
    assert proof['status'] == 'PASS_BOUNDED_CAPACITY_PROTOCOL'
    assert proof['user_quota_checked'] is False and proof['quota_query_available'] is False
    assert proof['per_batch_capacity_probe_required'] is True
    assert result['qualified_storage'] == m.identity(path)


@pytest.mark.parametrize('change', [dict(requested_bytes=32*m.MIB-1), dict(requested_inodes=264),
    dict(work_removed=False), dict(source=dict(path='/remote/source.py', bytes=1, sha256='0'*64))])
def test_insufficient_or_different_capacity_qualification_cannot_enable_protocol(tmp_path, monkeypatch, change):
    a, _, root, _, config, _ = setup(tmp_path, monkeypatch)
    proof_path, storage_path = capacity_protocol_config(a, root, config)
    value = m.read(proof_path); value.update(change)
    proof_path.write_bytes(m.engine.canonical(value))
    storage = m.read(storage_path); storage['capacity_qualification'] = m.identity(proof_path)
    storage_path.write_bytes(m.engine.canonical(storage))
    config['qualified_storage'] = m.identity(storage_path)
    replace_config(a, root, config)
    with pytest.raises(ValueError):m.remote_connection(a)


def complete_io_evidence(size):
    return dict(allocated_blocks_bytes=0, block_accounting_available=False,
        evidence_method='full_write_fsync_readback', actual_bytes_written=size,
        actual_bytes_read_verified=size, full_write_readback_verified=True)


def test_beegfs_complete_io_proof_retains_unavailable_block_and_quota_accounting(tmp_path, monkeypatch):
    a, _, root, _, config, _ = setup(tmp_path, monkeypatch)
    path, storage_path = capacity_protocol_config(a, root, config)
    proof = m.read(path); proof.update(complete_io_evidence(proof['requested_bytes']))
    path.write_bytes(m.engine.canonical(proof))
    storage = m.read(storage_path); storage['capacity_qualification'] = m.identity(path)
    storage_path.write_bytes(m.engine.canonical(storage))
    config['qualified_storage'] = m.identity(storage_path)
    replace_config(a, root, config)
    assert m.remote_connection(a)['qualified_storage'] == m.identity(storage_path)
    assert m.read(path)['allocated_blocks_bytes'] == 0
    assert m.read(path)['quota_query_available'] is False
    assert m.read(storage_path)['user_quota_checked'] is False


def test_beegfs_complete_io_batch_receipt_allows_payload_return(tmp_path, monkeypatch):
    a, batch, root, store, _, _ = setup(tmp_path, monkeypatch)
    remote = Remote(root, store, batch, 'capacity_beegfs')
    monkeypatch.setattr(m, 'bounded_run', remote)
    result = m.run_remote(a, batch, root, store)
    assert result['site'] == 'hummingbird' and result['remote_retained'] is True
    proof = m.read(root/'remote-case.capacity.json')
    assert proof['allocated_blocks_bytes'] == 0
    assert proof['actual_bytes_read_verified'] == batch['caps']['allocated_bytes']
    assert len([text for text in remote.sftp_batches if '@get ' in text]) == 2


@pytest.mark.parametrize('change', [dict(full_write_readback_verified=False),
    dict(full_write_readback_verified=None), dict(actual_bytes_written=1023),
    dict(actual_bytes_read_verified=1023), dict(actual_bytes_read_verified=1025),
    dict(evidence_method='posix_block_allocation'), dict(block_accounting_available=True)])
def test_zero_reported_blocks_need_complete_verified_io_evidence(change):
    proof = complete_io_evidence(1024); proof.update(change)
    assert not m.capacity_evidence(proof, 1024)


def test_literal_block_evidence_cannot_be_inferred_from_a_success_label():
    assert not m.capacity_evidence(dict(status='PASS_BATCH_WRITE_CAPACITY',
        allocated_blocks_bytes=1024), 1024)
    assert m.capacity_evidence(dict(block_accounting_available=True,
        evidence_method='posix_block_allocation', allocated_blocks_bytes=1024), 1024)
