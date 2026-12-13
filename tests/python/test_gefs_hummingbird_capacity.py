"""Slurm-side bounded write probe tests; tiny files and no archive/network."""
import errno
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import time

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_hummingbird_capacity as c


@pytest.fixture(autouse=True)
def bounded_offline(monkeypatch):
    monkeypatch.setenv('SLURM_JOB_ID','12345');monkeypatch.setenv('SLURM_RESTART_COUNT','0')
    monkeypatch.setattr(c.sys,'addaudithook',lambda _:None)
    monkeypatch.setattr(c.os,'fsync',lambda _:None)
    monkeypatch.setattr(c.shutil,'disk_usage',lambda _:SimpleNamespace(free=20*c.GIB))


def execute(tmp_path,**kwargs):
    options=dict(requested_bytes=4096,inode_count=4,batch_sha256='a'*64)
    options.update(kwargs)
    ref=c.probe_capacity(tmp_path,'batch-01',**options)
    path=Path(ref['path']);raw=path.read_bytes()
    assert ref==dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    return ref,json.loads(raw)


def test_pass_allocates_blocks_and_inodes_then_removes_only_own_scratch(tmp_path):
    original=tmp_path/'preserved';original.write_text('old source')
    _,value=execute(tmp_path)
    assert value['status']=='PASS_BATCH_WRITE_CAPACITY'
    assert value['demonstrated_bytes']==value['requested_bytes']==4096
    assert value['allocated_blocks_bytes']>=4096
    assert value['demonstrated_inodes']==value['requested_inodes']==4
    assert value['additional_chunk_files']==1 and value['work_removed'] is True
    assert not Path(value['work']).exists() and original.read_text()=='old source'
    assert value['actual_HTTP_requests']==value['subprocesses_started']==value['model_fits_started']==0
    assert value['quota_query_available'] is False and value['future_capacity_reserved'] is False
    assert value['slurm_job_id']=='12345'
    assert set(value['source'])=={'path','bytes','sha256'}
    assert set(value['actual_rlimits'])=={'AS','CPU','FSIZE','NOFILE'}


@pytest.mark.parametrize('requested,inodes',[(0,4),(-1,4),(c.MAX_BYTES+1,4),(True,4),
    (4096,0),(4096,-1),(4096,c.MAX_INODES+1),(4096,True)])
def test_invalid_scope_refused_without_namespace(tmp_path,requested,inodes):
    with pytest.raises(ValueError):execute(tmp_path,requested_bytes=requested,inode_count=inodes)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('job,restarts',[('', '0'),('abc','0'),('123','1'),('123','2')])
def test_only_unrequeued_slurm_allocation(tmp_path,monkeypatch,job,restarts):
    monkeypatch.setenv('SLURM_JOB_ID',job);monkeypatch.setenv('SLURM_RESTART_COUNT',restarts)
    with pytest.raises(ValueError,match='SLURM'):execute(tmp_path)


@pytest.mark.parametrize('value',['../escape','x/y','x;pwd','','x\ny'])
def test_probe_identifier_refuses_escape_and_shell_text(tmp_path,value):
    with pytest.raises(ValueError):c.probe_capacity(tmp_path,value,4096,4)


@pytest.mark.parametrize('deadline',[0,-1,float('nan'),float('inf')])
def test_deadline_is_finite_and_future(tmp_path,deadline):
    with pytest.raises(ValueError):execute(tmp_path,deadline_epoch=deadline)


def test_deadline_cannot_exceed_five_minutes(tmp_path):
    with pytest.raises(ValueError):execute(tmp_path,deadline_epoch=time.time()+301)


def test_success_namespace_cannot_be_repeated(tmp_path):
    execute(tmp_path)
    with pytest.raises(ValueError,match='SPENT_CAPACITY_NAMESPACE'):execute(tmp_path)


def test_hold_preserves_partial_allocation_and_publishes_reserved_receipt(tmp_path,monkeypatch):
    allocate=c._allocate;calls=[]
    def quota(fd,length,deadline,**kwargs):
        calls.append(length)
        if len(calls)>1:raise OSError(errno.EDQUOT,'private error details')
        return allocate(fd,length,deadline,**kwargs)
    monkeypatch.setattr(c,'_allocate',quota)
    _,value=execute(tmp_path)
    assert value['status']=='HOLD' and value['category']=='CAPACITY_ALLOCATION_OR_IO_FAILURE'
    assert value['work_removed'] is False and Path(value['work']).exists()
    assert (Path(value['work'])/'blocks-0001').exists()
    assert 'private error details' not in json.dumps(value)
    assert value['partials_preserved'] is True


def test_fallback_writes_zeros_only_for_unsupported_fallocate(tmp_path,monkeypatch):
    monkeypatch.setattr(c.os,'posix_fallocate',lambda *a:(_ for _ in ()).throw(OSError(errno.EOPNOTSUPP,'unsupported')))
    _,value=execute(tmp_path)
    assert value['status']=='PASS_BATCH_WRITE_CAPACITY'
    assert value['methods']==['bounded_zero_writes_fsync_readback']


def test_allocation_is_chunked_below_sixteen_mib(tmp_path,monkeypatch):
    monkeypatch.setattr(c,'CHUNK_BYTES',4096)
    _,value=execute(tmp_path,requested_bytes=9000)
    assert value['status']=='PASS_BATCH_WRITE_CAPACITY'
    assert value['additional_chunk_files']==3 and value['demonstrated_bytes']==9000


def test_low_free_space_blocks_before_write(tmp_path,monkeypatch):
    monkeypatch.setattr(c.shutil,'disk_usage',lambda _:SimpleNamespace(free=10*c.GIB))
    with pytest.raises(ValueError,match='FREE_RESERVE'):execute(tmp_path)
    assert not list(tmp_path.iterdir())


def test_unknown_or_substituted_work_file_is_preserved_and_blocks_cleanup(tmp_path,monkeypatch):
    sync=c._sync;inserted=[]
    def extra(directory):
        sync(directory)
        if str(directory).endswith('.capacity.work') and not inserted:
            inserted.append(True);(Path(directory)/'foreign-file').write_text('preserve')
    monkeypatch.setattr(c,'_sync',extra)
    _,value=execute(tmp_path)
    assert value['status']=='HOLD' and value['category']=='CAPACITY_WORK_MEMBERSHIP_CHANGED'
    work=Path(value['work']);assert (work/'foreign-file').read_text()=='preserve'
    assert (work/'blocks-0001').exists() and len(list(work.glob('inode-*')))==4


def test_source_change_prevents_success_and_preserves_owned_work(tmp_path,monkeypatch):
    original=c._file_ref;count=[]
    def changed(path):
        result=original(path)
        if Path(path).name=='gefs_hummingbird_capacity.py':
            count.append(1)
            if len(count)>1:result['sha256']='0'*64
        return result
    monkeypatch.setattr(c,'_file_ref',changed)
    _,value=execute(tmp_path)
    assert value['status']=='HOLD' and value['category']=='CAPACITY_SOURCE_CHANGED'
    assert Path(value['work']).exists()


@pytest.mark.parametrize('event',['socket.connect','socket.connect_ex','socket.getaddrinfo',
    'socket.gethostbyname','socket.gethostbyname_ex','subprocess.Popen','os.system','os.exec','os.posix_spawn'])
def test_audit_guard_blocks_network_and_processes(event):
    with pytest.raises(RuntimeError,match='CAPACITY_NETWORK_OR_SUBPROCESS_REFUSED'):c._offline(event,())
    c._offline('open',())


def test_symlink_parent_refused(tmp_path):
    (tmp_path/'real').mkdir();(tmp_path/'alias').symlink_to(tmp_path/'real')
    with pytest.raises(ValueError):c.probe_capacity(tmp_path/'alias','probe',4096,4)


def zero_block_accounting(monkeypatch, *, later_only=False):
    original=c.os.fstat
    class StatProxy:
        def __init__(self,actual):self.actual=actual
        def __getattr__(self,name):return getattr(self.actual,name)
        @property
        def st_blocks(self):return 0
    def unavailable(fd):
        actual=original(fd)
        if not later_only or os.readlink('/proc/self/fd/'+str(fd)).endswith('blocks-0002'):
            return StatProxy(actual)
        return actual
    monkeypatch.setattr(c.os,'fstat',unavailable)


def test_beegfs_zero_block_accounting_requires_full_write_fsync_readback(tmp_path,monkeypatch):
    zero_block_accounting(monkeypatch)
    _,value=execute(tmp_path)
    assert value['status']=='PASS_BATCH_WRITE_CAPACITY'
    assert value['block_accounting_available'] is False
    assert value['allocated_blocks_bytes']==0
    assert value['evidence_method']=='full_write_fsync_readback'
    assert value['actual_bytes_written']==value['actual_bytes_read_verified']==4096
    assert value['full_write_readback_verified'] is True and value['work_removed'] is True
    assert value['future_capacity_reserved'] is False and value['quota_limit_established'] is False


def test_normal_posix_fallocate_retains_fast_block_evidence(tmp_path):
    _,value=execute(tmp_path)
    assert value['status']=='PASS_BATCH_WRITE_CAPACITY'
    assert value['block_accounting_available'] is True
    assert value['evidence_method']=='posix_block_allocation'
    assert value['actual_bytes_written']==value['actual_bytes_read_verified']==0
    assert value['allocated_blocks_bytes']>=value['requested_bytes']


def test_later_missing_block_accounting_upgrades_all_previous_chunks(tmp_path,monkeypatch):
    monkeypatch.setattr(c,'CHUNK_BYTES',4096)
    zero_block_accounting(monkeypatch,later_only=True)
    _,value=execute(tmp_path,requested_bytes=9000)
    assert value['status']=='PASS_BATCH_WRITE_CAPACITY'
    assert value['block_accounting_available'] is False
    assert value['actual_bytes_written']==value['actual_bytes_read_verified']==9000
    assert value['full_write_readback_verified'] is True


@pytest.mark.parametrize('failure',['corrupt','eof','read_error','zero_write','write_error','fsync_error'])
def test_unavailable_block_accounting_never_passes_incomplete_write_readback(tmp_path,monkeypatch,failure):
    zero_block_accounting(monkeypatch)
    original_read=c.os.read;original_write=c.os.write;original_sync=c.os.fsync
    def data_fd(fd):return os.readlink('/proc/self/fd/'+str(fd)).endswith('blocks-0001')
    def read(fd,n):
        if data_fd(fd):
            if failure=='corrupt':return b'x'*n
            if failure=='eof':return b''
            if failure=='read_error':raise OSError(errno.EIO,'private details')
        return original_read(fd,n)
    def write(fd,raw):
        if data_fd(fd):
            if failure=='zero_write':return 0
            if failure=='write_error':raise OSError(errno.EDQUOT,'private details')
        return original_write(fd,raw)
    data_syncs=[]
    def sync(fd):
        if data_fd(fd):data_syncs.append(1)
        if data_fd(fd) and failure=='fsync_error' and len(data_syncs)>=2:
            raise OSError(errno.EIO,'private details')
        return original_sync(fd)
    monkeypatch.setattr(c.os,'read',read);monkeypatch.setattr(c.os,'write',write)
    monkeypatch.setattr(c.os,'fsync',sync)
    _,value=execute(tmp_path)
    assert value['status']=='HOLD' and value['work_removed'] is False
    assert value['full_write_readback_verified'] is False
    assert Path(value['work']).exists()
    assert 'private details' not in json.dumps(value)
    if failure in ('corrupt','eof','read_error','fsync_error'):
        assert value['actual_bytes_written']==4096
    else:assert value['actual_bytes_written']==0
    assert value['actual_bytes_read_verified']==0


def test_short_successful_writes_and_reads_are_completed_before_passing(tmp_path,monkeypatch):
    zero_block_accounting(monkeypatch)
    original_write=c.os.write; original_read=c.os.read
    def short_write(fd,raw):return original_write(fd,raw[:333])
    def short_read(fd,n):return original_read(fd,min(n,217))
    monkeypatch.setattr(c.os,'write',short_write);monkeypatch.setattr(c.os,'read',short_read)
    _,value=execute(tmp_path)
    assert value['status']=='PASS_BATCH_WRITE_CAPACITY'
    assert value['actual_bytes_written']==value['actual_bytes_read_verified']==4096


def test_unavailable_accounting_multichunk_probe_reads_every_requested_byte(tmp_path,monkeypatch):
    zero_block_accounting(monkeypatch);monkeypatch.setattr(c,'CHUNK_BYTES',4096)
    _,value=execute(tmp_path,requested_bytes=9999)
    assert value['status']=='PASS_BATCH_WRITE_CAPACITY'
    assert value['additional_chunk_files']==3 and value['allocated_blocks_bytes']==0
    assert value['actual_bytes_written']==value['actual_bytes_read_verified']==9999
