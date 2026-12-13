"""Offline package/Slurm/custody checks. No remote jobs or archive requests."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess

import pytest

SOURCE = Path(__file__).resolve().parents[2]/'scripts/gefs_hummingbird.py'
spec = importlib.util.spec_from_file_location('hb_tests', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def write(path, value):
    path.write_bytes(m.canonical(value))
    return path


def fixture_package(tmp_path, *, batch=True):
    source = tmp_path/'worker.py'
    source.write_text('print("fixture only")\n')
    fixture = tmp_path/'fixture.grib2'
    fixture.write_bytes(b'GRIB-retained-fixture-7777')
    batch_path = write(tmp_path/'input.json', {'fields': [{'field_id': 'a'*64}]}) if batch else None
    root = tmp_path/'package'
    manifest = m.prepare_remote_package([m.identity(source)], root, batch_path=batch_path,
                                        fixture_refs=[m.identity(fixture)], entrypoint='worker.py',
                                        arguments=['--batch', '{PACKAGE_ROOT}/batch.json', '--output', '{OUTPUT_ROOT}',
                                                   '--workers', '2'])
    return root, manifest


def fixture_return(tmp_path):
    root = tmp_path/'returned'
    root.mkdir(); (root/'native').mkdir(); (root/'qualified').mkdir()
    field = 'a'*64
    (root/'native'/f'{field}.grib2').write_bytes(b'GRIB-fixture-7777')
    write(root/'qualified'/f'{field}.json', {'fixture': True})
    write(root/'batch.json', {'fields': [{'field_id': field}]})
    write(root/'batch.start.json', {'fixture': True})
    (root/'requests.jsonl').write_text('{"fixture":true}\n')
    write(root/'daily.json', {'fixture': True})
    write(root/'batch.final.json', {'status': 'PASS_TECHNICAL_NATIVE_BATCH', 'site': 'hummingbird',
                                   'batch_digest': m.identity(root/'batch.json')['sha256'],
                                   'qualified_fields': 1, 'remaining_fields': 0})
    return root, field


def test_package_only_explicit_sources_fixtures_batch(tmp_path):
    (tmp_path/'.netrc').write_text('private fixture excluded')
    root, manifest = fixture_package(tmp_path)
    assert len(manifest['members']) == 4
    assert not (root/'.netrc').exists()
    assert m.verify_package(root) == manifest
    assert manifest['archive_requests_made'] is False
    assert manifest['slurm_jobs_submitted'] is False
    assert manifest['fitting_authorized'] is False
    assert all(not x['path'].startswith('/') for x in manifest['members'])


def test_package_identity_tampering_refused(tmp_path):
    root, manifest = fixture_package(tmp_path)
    expected = m.identity(root/'package.json')['sha256']
    (root/'sources'/'worker.py').write_text('changed')
    with pytest.raises(ValueError, match='changed'):
        m.verify_package(root, expected_manifest_sha256=expected)


def test_manifest_tampering_refused(tmp_path):
    root, manifest = fixture_package(tmp_path)
    expected = m.identity(root/'package.json')['sha256']
    manifest['arguments'] = []
    write(root/'package.json', manifest)
    with pytest.raises(ValueError, match='manifest changed'):
        m.verify_package(root, expected_manifest_sha256=expected)


@pytest.mark.parametrize('name', ['.netrc', 'worker.py;pwd', 'key.pem', 'worker.sh'])
def test_secret_or_non_source_names_refused(tmp_path, name):
    path = tmp_path/name; path.write_text('fixture')
    with pytest.raises(ValueError):
        m.prepare_remote_package([m.identity(path)], tmp_path/'package', entrypoint=name)
    assert not (tmp_path/'package').exists()


def test_duplicate_source_basename_refused(tmp_path):
    (tmp_path/'a').mkdir(); (tmp_path/'b').mkdir()
    first = tmp_path/'a'/'worker.py'; second = tmp_path/'b'/'worker.py'
    first.write_text('a=1'); second.write_text('a=2')
    with pytest.raises(ValueError, match='Duplicate source'):
        m.prepare_remote_package([m.identity(first), m.identity(second)], tmp_path/'package', entrypoint='worker.py')


def test_changed_reference_refused_before_destination_created(tmp_path):
    source = tmp_path/'worker.py'; source.write_text('a=1')
    ref = m.identity(source); source.write_text('a=2')
    with pytest.raises(ValueError, match='changed'):
        m.prepare_remote_package([ref], tmp_path/'package', entrypoint='worker.py')
    assert not (tmp_path/'package').exists()


def test_source_symlink_hardlink_refused(tmp_path):
    source = tmp_path/'worker.py'; source.write_text('a=1')
    link = tmp_path/'link.py'; link.symlink_to(source)
    with pytest.raises(ValueError): m.identity(link)
    link.unlink(); os.link(source, link)
    with pytest.raises(ValueError): m.identity(source)


def test_unlisted_package_and_directory_symlink_refused(tmp_path):
    root, _ = fixture_package(tmp_path)
    (root/'extra.txt').write_text('extra')
    with pytest.raises(ValueError, match='Unlisted'): m.verify_package(root)
    (root/'extra.txt').unlink()
    (root/'link').symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match='symlink'): m.verify_package(root)


@pytest.mark.parametrize('value', ['../escape', '/absolute', 'x//y', 'x/./y', 'x/../../y', 'x;pwd', 'x\ny', ''])
def test_relative_traversal_shell_and_normalization_refused(value):
    with pytest.raises(ValueError): m.relative(value)


@pytest.mark.parametrize('value', ['/hb/home/u/../x', '/hb/home/u;pwd', '/hb/home/u\nx', 'relative', '/etc/passwd', '/hb//x'])
def test_remote_path_refused(value):
    with pytest.raises(ValueError): m.remote_path(value)


@pytest.mark.parametrize('argument', ['\n--extra', 'x\x00y', '{TOKEN}', '{OTHER_ROOT}', 'x'*2049])
def test_argument_bounds_and_placeholders_refused(argument):
    with pytest.raises(ValueError): m._arguments([argument])


def test_slurm_render_finite_no_email_no_requeue_shell_safe(tmp_path):
    _, package = fixture_package(tmp_path)
    script = m.render_sbatch(package, remote_root='/hb/home/jaguir26/gefs/pilot',
                             python_executable='/usr/bin/python3', partition='actual-partition',
                             account='actual-account', cpus=2, memory_mib=4096, wall_seconds=3600)
    assert '#SBATCH --no-requeue' in script
    assert '#SBATCH --mail-type=NONE' in script
    assert '#SBATCH --time=01:00:00' in script
    assert '#SBATCH --chdir=/hb/home/jaguir26/gefs/pilot' in script
    assert 'OMP_NUM_THREADS=1' in script
    assert '--run-package' in script
    assert hashlib.sha256(m.canonical(package)).hexdigest() in script
    assert 'ulimit -f 32768' in script
    assert subprocess.run(['bash', '-n'], input=script, text=True, capture_output=True).returncode == 0


@pytest.mark.parametrize('key,value', [('partition', 'normal\n#SBATCH --wrap=bad'), ('account', '--all'),
                                      ('job_name', 'other-job'), ('cpus', 9), ('cpus', True),
                                      ('memory_mib', 8193), ('wall_seconds', 14401)])
def test_slurm_unsafe_or_unbounded_parameters_refused(tmp_path, key, value):
    _, package = fixture_package(tmp_path)
    kwargs = dict(remote_root='/hb/home/u/package', python_executable='/usr/bin/python3',
                  partition='actual', account='actual')
    kwargs[key] = value
    with pytest.raises(ValueError): m.render_sbatch(package, **kwargs)


def test_named_strict_capability_probe_only():
    args = m.capability_command()
    assert args[:2] == ['timeout', '20'] and 'BatchMode=yes' in args and 'StrictHostKeyChecking=yes' in args
    assert 'python' not in args[-1]
    assert args[-2] == 'jaguir26@hb.ucsc.edu'
    with pytest.raises(ValueError): m.capability_command(host='other.example')
    with pytest.raises(ValueError): m.capability_command(user='u;pwd')


def test_actual_beegfs_path_and_private_mux_option_supported():
    assert m.remote_path('/mnt/beegfs/home/jaguir26/gefs/qualification')
    socket = '/home/jaguir26/.ssh/hb-codex-20261212-r01.sock'
    options = m.ssh_options(socket)
    assert 'ControlPath='+socket in options and 'ControlMaster=no' in options
    assert '-S' not in options, 'Portable SSH/SFTP options must avoid SFTP -S program semantics'
    assert 'BatchMode=yes' in options and 'StrictHostKeyChecking=yes' in options
    args = m.capability_command(control_socket=socket)
    assert 'ControlPath='+socket in args
    args = m.remote_scheduler_command(m.submit_command('/mnt/beegfs/home/u/q.sbatch'), control_socket=socket)
    assert 'ControlPath='+socket in args


@pytest.mark.parametrize('path', ['/tmp/socket.sock','/home/u/.ssh/../other.sock',
                                '/home/u/.ssh/sock;pwd.sock','/home/u/.ssh/socket',
                                '/home/u/.ssh/a\nb.sock'])
def test_control_socket_must_be_explicit_safe_private_path(path):
    with pytest.raises(ValueError): m.ssh_options(path)


def test_transfer_is_exact_package_not_home_or_delete(tmp_path):
    root, _ = fixture_package(tmp_path)
    args = m.transfer_command(root, remote_root='/hb/home/u/gefs/pilot')
    assert args[-2] == str(root)+'/'
    assert args[-1] == 'jaguir26@hbfeeder.ucsc.edu:/hb/home/u/gefs/pilot/'
    assert '--delete' not in args and '--checksum' in args and '--protect-args' in args
    with pytest.raises(ValueError): m.transfer_command(root, remote_root='/hb/home/u/gefs', host='hb.ucsc.edu')


def job():
    return m.owned_job_record('1234', user='jaguir26', job_name='gefs-pilot', remote_root='/hb/home/u/pilot',
                              package_sha256='a'*64)


def test_only_exact_live_owned_job_cancellation():
    record = job(); observation = dict(record, state='RUNNING')
    assert m.owned_cancel_command(record, observation) == ['scancel', '--', '1234']
    args = m.remote_scheduler_command(['scancel', '--', '1234'], owned_record=record, observation=observation)
    assert args[-1] == 'scancel -- 1234'
    for key, value in [('job_id', '1235'), ('user', 'other'), ('job_name', 'other'),
                       ('remote_root', '/hb/home/u/other'), ('state', 'COMPLETED')]:
        bad = dict(observation); bad[key] = value
        with pytest.raises(ValueError): m.owned_cancel_command(record, bad)


@pytest.mark.parametrize('value', ['123_4', '0', '--user=all', '12;pwd', '1\n2'])
def test_job_arrays_or_unbounded_job_ids_refused(value):
    kwargs = job(); kwargs['job_id'] = value
    with pytest.raises(ValueError): m.owned_job_record(**kwargs)


def test_submission_only_fixed_script_and_status_only_bound_job():
    assert m.submit_command('/hb/home/u/pilot.sbatch') == ['sbatch', '--parsable', '--', '/hb/home/u/pilot.sbatch']
    assert len(m.job_status_commands(job())) == 2
    for command in m.job_status_commands(job()):
        assert m.remote_scheduler_command(command, owned_record=job())[-1].startswith(command[0])
    with pytest.raises(ValueError): m.remote_scheduler_command(['sbatch', '--wrap=python bad'])
    with pytest.raises(ValueError): m.remote_scheduler_command(['scancel', '--user=all'])
    with pytest.raises(ValueError): m.remote_scheduler_command(['squeue', '--noheader'])


def test_return_exact_closed_inventory_hashes_and_no_adoption(tmp_path):
    root, field = fixture_return(tmp_path)
    batch_hash = m.identity(root/'batch.json')['sha256']
    result = m.seal_return(root, expected_batch_sha256=batch_hash, expected_field_ids=[field])
    assert result['fields'] == 1 and result['independent_decode_required'] is True
    assert result['source_adopted'] is False
    assert m.validate_return(root, expected_batch_sha256=batch_hash, expected_field_ids=[field]) == result
    assert not (root/'return.json').exists()


def test_duplicate_import_seal_cannot_overwrite(tmp_path):
    root, field = fixture_return(tmp_path)
    batch_hash = m.identity(root/'batch.json')['sha256']
    m.seal_return(root, expected_batch_sha256=batch_hash, expected_field_ids=[field])
    with pytest.raises(FileExistsError): m.seal_return(root, expected_batch_sha256=batch_hash, expected_field_ids=[field])


@pytest.mark.parametrize('mutation', ['body', 'unexpected', 'missing', 'duplicate', 'traversal', 'batch', 'field', 'open'])
def test_return_custody_refuses_changed_missing_duplicate_or_unbound(tmp_path, mutation):
    root, field = fixture_return(tmp_path)
    batch_hash = m.identity(root/'batch.json')['sha256']
    m.seal_return(root, expected_batch_sha256=batch_hash, expected_field_ids=[field])
    receipt = Path(str(root)+'.return.json')
    value = json.loads(receipt.read_text())
    if mutation == 'body': (root/'native'/f'{field}.grib2').write_bytes(b'changed')
    elif mutation == 'unexpected': (root/'extra').write_text('extra')
    elif mutation == 'missing': (root/'daily.json').unlink()
    elif mutation == 'duplicate': value['members'][1] = value['members'][0]
    elif mutation == 'traversal': value['members'][0]['path'] = '../outside'
    elif mutation == 'batch': value['batch_sha256'] = 'c'*64
    elif mutation == 'field': value['field_ids'] = ['c'*64]
    elif mutation == 'open': value['closed'] = False
    if mutation not in ('body', 'unexpected', 'missing'): write(receipt, value)
    with pytest.raises((ValueError, FileNotFoundError)):
        m.validate_return(root, expected_batch_sha256=batch_hash, expected_field_ids=[field])


def test_return_links_refused(tmp_path):
    root, field = fixture_return(tmp_path)
    path = root/'native'/f'{field}.grib2'
    other = tmp_path/'outside'; path.rename(other); path.symlink_to(other)
    with pytest.raises(ValueError):
        m.seal_return(root, expected_batch_sha256=m.identity(root/'batch.json')['sha256'], expected_field_ids=[field])


def test_application_refuses_login_execution(tmp_path, monkeypatch):
    root, _ = fixture_package(tmp_path)
    monkeypatch.delenv('SLURM_JOB_ID', raising=False)
    with pytest.raises(ValueError, match='Slurm'):
        m.run_package(root, m.identity(root/'package.json')['sha256'], 4096, 3600)
    assert not Path(str(root)+'.output').exists()


def test_requeued_job_refused(tmp_path, monkeypatch):
    root, _ = fixture_package(tmp_path)
    monkeypatch.setenv('SLURM_JOB_ID', '1234'); monkeypatch.setenv('SLURM_RESTART_COUNT', '1')
    with pytest.raises(ValueError, match='unrequeued'):
        m.run_package(root, m.identity(root/'package.json')['sha256'], 4096, 3600)


def test_fixture_return_is_generic_closed_bounded_inventory(tmp_path):
    output = tmp_path/'fixture-output'; output.mkdir()
    write(output/'qualification.final.json', dict(status='PASS_OFFLINE_FIXTURE', actual_HTTP_requests=0))
    (output/'retained-native.grib2').write_bytes(b'GRIB-offline-fixture-7777')
    result = m.seal_fixture_return(output, expected_package_sha256='a'*64)
    assert result['files'] == 2 and result['actual_HTTP_requests'] == 0
    assert not (output/'return.json').exists()
    assert Path(str(output)+'.return.json').exists()
    assert m.validate_fixture_return(output, expected_package_sha256='a'*64) == result
    (output/'retained-native.grib2').write_bytes(b'changed')
    with pytest.raises(ValueError): m.validate_fixture_return(output, expected_package_sha256='a'*64)


@pytest.mark.parametrize('status,requests', [('HOLD', 0), ('PASS_OFFLINE_FIXTURE', 1), ('PASS_OFFLINE_FIXTURE', False)])
def test_fixture_qualification_must_really_be_offline_pass(tmp_path, status, requests):
    output = tmp_path/'fixture-output'; output.mkdir()
    write(output/'qualification.final.json', dict(status=status, actual_HTTP_requests=requests))
    with pytest.raises(ValueError): m.seal_fixture_return(output, expected_package_sha256='a'*64)


def test_bounded_tree_rejects_empty_directory_flood_and_special_file(tmp_path):
    root = tmp_path/'tree'; root.mkdir()
    for index in range(3): (root/str(index)).mkdir()
    with pytest.raises(ValueError, match='Directory discovery cap'):
        m._tree_files(root, max_files=10, max_dirs=2)
    fifo = root/'fifo'; os.mkfifo(fifo)
    with pytest.raises(ValueError, match='Special member'):
        m._tree_files(root, max_files=10, max_dirs=5)


def test_real_child_fixture_runner_uses_new_output_and_seals_on_closure(tmp_path):
    worker = tmp_path/'fixture_worker.py'
    worker.write_text('''import json, os, pathlib, sys
root = pathlib.Path(sys.argv[1])
assert not root.exists()
root.mkdir()
value = dict(status='PASS_OFFLINE_FIXTURE', actual_HTTP_requests=0,
             pythonpath_removed='PYTHONPATH' not in os.environ)
(root/'qualification.final.json').write_text(json.dumps(value))
''')
    package_root = tmp_path/'package'
    m.prepare_remote_package([m.identity(worker)], package_root, entrypoint=worker.name,
                              arguments=['{OUTPUT_ROOT}'])
    expected = m.identity(package_root/'package.json')['sha256']
    env = dict(os.environ, SLURM_JOB_ID='1234', SLURM_RESTART_COUNT='0', PYTHONPATH='/nonexistent-fixture-only')
    result = subprocess.run([os.sys.executable, '-B', str(package_root/'sources'/'gefs_hummingbird.py'),
                             '--run-package', str(package_root), '--manifest-sha256', expected,
                             '--memory-mib', '1024', '--wall-seconds', '60'],
                            env=env, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    output = Path(str(package_root)+'.output')
    assert json.loads((output/'qualification.final.json').read_text())['pythonpath_removed'] is True
    assert m.validate_fixture_return(output, expected_package_sha256=expected)['actual_HTTP_requests'] == 0


def capacity_package(tmp_path):
    source = tmp_path/'worker.py'; source.write_text('raise AssertionError("must be isolated")\n')
    helper = SOURCE.parent/'gefs_hummingbird_capacity.py'
    batch = write(tmp_path/'batch.input.json', dict(fields=[dict(field_id='a'*64)],
        caps=dict(allocated_bytes=32*m.MIB), deadline_epoch=m.time.time()+1000))
    root = tmp_path/'native-package'
    manifest = m.prepare_remote_package([m.identity(source),m.identity(helper)],root,
        batch_path=batch,entrypoint=source.name,arguments=['{OUTPUT_ROOT}'])
    return root,manifest,m.read_json(root/'batch.json')


def capacity_proof(root,batch,**changes):
    result=dict(kind='gefs_hummingbird_batch_capacity_v1',status='PASS_BATCH_WRITE_CAPACITY',
        batch_sha256=m.identity(root/'batch.json')['sha256'],requested_bytes=batch['caps']['allocated_bytes'],
        requested_inodes=2*len(batch['fields'])+9,demonstrated_inodes=2*len(batch['fields'])+9,
        demonstrated_bytes=batch['caps']['allocated_bytes'],work_removed=True,slurm_job_id='1234',actual_HTTP_requests=0,
        source=m.identity(root/'sources/gefs_hummingbird_capacity.py'),
        block_accounting_available=True,evidence_method='posix_block_allocation',
        allocated_blocks_bytes=batch['caps']['allocated_bytes'])
    result.update(changes);return result


def test_native_capacity_is_isolated_and_source_bound_before_worker(tmp_path,monkeypatch):
    root,manifest,batch=capacity_package(tmp_path);calls=[]
    monkeypatch.setenv('SLURM_JOB_ID','1234')
    def run(args,**kwargs):
        calls.append((args,kwargs))
        assert args[2]==str(root/'sources/gefs_hummingbird_capacity.py')
        assert '--requested-bytes' in args and '--deadline-epoch' in args
        assert kwargs['timeout']<=330
        write(Path(str(root)+'.storage.capacity.json'),capacity_proof(root,batch))
        return subprocess.CompletedProcess(args,0)
    monkeypatch.setattr(m.subprocess,'run',run)
    result=m._capacity_preflight(root,batch,manifest,{'PYTHONNOUSERSITE':'1'},
        started=m.time.monotonic(),wall_seconds=900)
    assert result['path']==str(root)+'.storage.capacity.json' and len(calls)==1
    assert calls[0][1]['env']=={'PYTHONNOUSERSITE':'1'}


@pytest.mark.parametrize('changes',[dict(status='HOLD'),dict(batch_sha256='b'*64),
    dict(requested_bytes=1),dict(requested_inodes=1),dict(demonstrated_bytes=1),
    dict(demonstrated_inodes=1),dict(work_removed=False),
    dict(slurm_job_id='1235'),dict(actual_HTTP_requests=1),dict(actual_HTTP_requests=False),
    dict(source=dict(path='/tmp/other',bytes=1,sha256='c'*64))])
def test_native_capacity_changed_proof_refuses_archive_worker(tmp_path,monkeypatch,changes):
    root,manifest,batch=capacity_package(tmp_path);monkeypatch.setenv('SLURM_JOB_ID','1234')
    def run(args,**kwargs):
        write(Path(str(root)+'.storage.capacity.json'),capacity_proof(root,batch,**changes))
        return subprocess.CompletedProcess(args,0)
    monkeypatch.setattr(m.subprocess,'run',run)
    with pytest.raises(ValueError,match='Capacity proof binding'):
        m._capacity_preflight(root,batch,manifest,{},started=m.time.monotonic(),wall_seconds=900)


def test_native_capacity_failed_preflight_never_launches_engine(tmp_path,monkeypatch):
    root,manifest,batch=capacity_package(tmp_path);calls=[]
    monkeypatch.setenv('SLURM_JOB_ID','1234');monkeypatch.setenv('SLURM_RESTART_COUNT','0')
    monkeypatch.setattr(m.resource,'setrlimit',lambda *a:None)
    def run(args,**kwargs):calls.append(args);return subprocess.CompletedProcess(args,2)
    monkeypatch.setattr(m.subprocess,'run',run)
    with pytest.raises(ValueError,match='archive worker refused'):
        m.run_package(root,m.identity(root/'package.json')['sha256'],1024,900)
    assert len(calls)==1 and 'gefs_hummingbird_capacity.py' in calls[0][2]
    assert not Path(str(root)+'.output').exists()


def test_native_capacity_elapsed_time_debits_worker_deadline(tmp_path,monkeypatch):
    root,manifest,batch=capacity_package(tmp_path);calls=[];clock=[10.0]
    monkeypatch.setenv('SLURM_JOB_ID','1234');monkeypatch.setenv('SLURM_RESTART_COUNT','0')
    monkeypatch.setattr(m.resource,'setrlimit',lambda *a:None)
    monkeypatch.setattr(m.time,'monotonic',lambda:clock[0])
    def probe(*args,**kwargs):clock[0]+=125;return {}
    monkeypatch.setattr(m,'_capacity_preflight',probe)
    def run(args,**kwargs):calls.append(kwargs);return subprocess.CompletedProcess(args,2)
    monkeypatch.setattr(m.subprocess,'run',run)
    with pytest.raises(ValueError,match='Compute worker failed'):
        m.run_package(root,m.identity(root/'package.json')['sha256'],1024,900)
    assert calls[0]['timeout']==745


@pytest.mark.parametrize('size,remaining',[(321*m.MIB,900),(32*m.MIB,30)])
def test_native_capacity_scope_or_deadline_refuses_child(tmp_path,monkeypatch,size,remaining):
    root,manifest,batch=capacity_package(tmp_path);batch['caps']['allocated_bytes']=size
    monkeypatch.setattr(m.subprocess,'run',lambda *a,**k:pytest.fail('No process may start'))
    with pytest.raises(ValueError):m._capacity_preflight(root,batch,manifest,{},
        started=m.time.monotonic(),wall_seconds=remaining)


@pytest.mark.parametrize('change',[{},dict(actual_bytes_read_verified=1),
    dict(actual_bytes_written=1),dict(full_write_readback_verified=False),
    dict(block_accounting_available=True),dict(evidence_method='unproven')])
def test_native_capacity_full_write_fallback_requires_complete_evidence(tmp_path,monkeypatch,change):
    root,manifest,batch=capacity_package(tmp_path);monkeypatch.setenv('SLURM_JOB_ID','1234')
    fallback=dict(block_accounting_available=False,evidence_method='full_write_fsync_readback',
        actual_bytes_written=batch['caps']['allocated_bytes'],
        actual_bytes_read_verified=batch['caps']['allocated_bytes'],
        full_write_readback_verified=True,allocated_blocks_bytes=0)
    fallback.update(change)
    def run(args,**kwargs):
        write(Path(str(root)+'.storage.capacity.json'),capacity_proof(root,batch,**fallback))
        return subprocess.CompletedProcess(args,0)
    monkeypatch.setattr(m.subprocess,'run',run)
    if not change:
        assert m._capacity_preflight(root,batch,manifest,{},started=m.time.monotonic(),wall_seconds=900)
    else:
        with pytest.raises(ValueError,match='allocation/write evidence'):
            m._capacity_preflight(root,batch,manifest,{},started=m.time.monotonic(),wall_seconds=900)
