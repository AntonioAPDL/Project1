"""Pure SFTP package/return planning; no SSH, SFTP or NOAA connections."""
import hashlib
import json
import os
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_hummingbird as packaging
import gefs_hummingbird_sftp as s


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'create_connection',lambda *a,**k:pytest.fail('Network forbidden'))
    monkeypatch.setattr(packaging.os,'fsync',lambda _:None)


def package(tmp_path):
    src=tmp_path/'worker.py';src.write_text('print("fixture")\n')
    batch=tmp_path/'batch.input.json';batch.write_bytes(packaging.canonical(dict(fields=[])))
    root=tmp_path/'package'
    packaging.prepare_remote_package([packaging.identity(src)],root,batch_path=batch,
        entrypoint='worker.py',arguments=[])
    script=tmp_path/'pilot.sbatch';script.write_text('#!/bin/bash\ntrue\n')
    return root,script


def test_upload_enumerates_only_explicit_bound_members_and_directories(tmp_path):
    root,script=package(tmp_path)
    expected=packaging.identity(root/'package.json')['sha256']
    text=s.render_upload(root,'/mnt/beegfs/home/u/project/package',script,
                         expected_package_sha256=expected)
    lines=text.splitlines()
    assert lines[0]=='@mkdir "/mnt/beegfs/home/u/project/package"'
    assert lines[1]=='@mkdir "/mnt/beegfs/home/u/project/package/sources"'
    members=packaging.verify_package(root)['members']
    assert len([x for x in lines if x.startswith('@put ')])==len(members)+2
    assert lines[-1].endswith('"/mnt/beegfs/home/u/project/package.sbatch"')
    assert not any(x.startswith(('!','rm','-','reput','put -r','get')) for x in lines)
    assert '*' not in text and '.netrc' not in text


@pytest.mark.parametrize('change',['member','manifest','script_symlink','script_hardlink','expected_hash'])
def test_changed_or_unsafe_upload_source_refused(tmp_path,change):
    root,script=package(tmp_path);expected=packaging.identity(root/'package.json')['sha256']
    if change=='member':(root/'sources'/'worker.py').write_text('changed')
    elif change=='manifest':(root/'package.json').write_text('{}\n')
    elif change=='script_symlink':
        link=tmp_path/'linked.sbatch';link.symlink_to(script);script=link
    elif change=='script_hardlink':os.link(script,tmp_path/'alias')
    elif change=='expected_hash':expected='0'*64
    with pytest.raises(ValueError):s.render_upload(root,'/mnt/beegfs/home/u/package',script,
                                                  expected_package_sha256=expected)


def test_download_is_exact_nonrecursive_new_return_list(tmp_path):
    pairs=[('/mnt/beegfs/home/u/output.return.json',str(tmp_path/'return.json'))]
    text=s.render_download(pairs)
    assert text==f'@get "/mnt/beegfs/home/u/output.return.json" "{tmp_path}/return.json"\n'
    assert ' -a ' not in text and ' -r ' not in text


@pytest.mark.parametrize('path',['/etc/passwd','relative','/mnt/beegfs/x/../escape',
    '/mnt/beegfs/x//y','/mnt/beegfs/x/./y','/mnt/beegfs/x;ls','/mnt/beegfs/x\ny',
    '/mnt/beegfs/x*','/mnt/beegfs/x"','/mnt/beegfs/x\\y','/mnt/beegfs/x$(id)'])
def test_remote_path_control_glob_and_escape_refused(tmp_path,path):
    with pytest.raises(ValueError):s.render_download([(path,str(tmp_path/'new'))])


@pytest.mark.parametrize('change',['exists','duplicate_remote','duplicate_local','empty','too_many',
                                   'parent_symlink','local_relative','local_glob'])
def test_download_unsafe_or_unbounded_pairs_refused(tmp_path,change):
    pairs=[('/mnt/beegfs/home/u/a',str(tmp_path/'a'))]
    if change=='exists':(tmp_path/'a').write_text('spent')
    elif change=='duplicate_remote':pairs.append((pairs[0][0],str(tmp_path/'b')))
    elif change=='duplicate_local':pairs.append(('/mnt/beegfs/home/u/b',pairs[0][1]))
    elif change=='empty':pairs=[]
    elif change=='too_many':pairs=[('/mnt/beegfs/home/u/'+str(i),str(tmp_path/str(i))) for i in range(2049)]
    elif change=='parent_symlink':
        (tmp_path/'real').mkdir();(tmp_path/'link').symlink_to(tmp_path/'real')
        pairs[0]=(pairs[0][0],str(tmp_path/'link'/'a'))
    elif change=='local_relative':pairs[0]=(pairs[0][0],'relative')
    elif change=='local_glob':pairs[0]=(pairs[0][0],str(tmp_path/'*'))
    with pytest.raises(ValueError):s.render_download(pairs)


def bind_socket(tmp_path):
    root=tmp_path/'private';root.mkdir(mode=0o700)
    sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
    path=root/'control.sock';sock.bind(str(path));path.chmod(0o600)
    return sock,path


def test_private_owned_socket_is_bound_and_changes_are_detected(tmp_path):
    sock,path=bind_socket(tmp_path)
    try:
        reference=s.socket_identity(path)
        assert s.checked_socket(reference)==str(path)
        path.chmod(0o660)
        with pytest.raises(ValueError):s.checked_socket(reference)
    finally:sock.close()


@pytest.mark.parametrize('change',['file','symlink','socket_mode','parent_mode'])
def test_unsafe_socket_refused(tmp_path,change):
    sock,path=bind_socket(tmp_path)
    try:
        if change=='file':path.unlink();path.write_text('not a socket')
        elif change=='symlink':
            alias=path.parent/'alias';alias.symlink_to(path);path=alias
        elif change=='socket_mode':path.chmod(0o666)
        elif change=='parent_mode':path.parent.chmod(0o755)
        with pytest.raises(ValueError):s.socket_identity(path)
    finally:sock.close()


def test_command_uses_only_direct_host_no_shell_and_bounded_private_mux(tmp_path):
    batch=tmp_path/'transfer.sftp';batch.write_text('@get "/home/u/a" "'+str(tmp_path/'a')+'"\n')
    sock,path=bind_socket(tmp_path)
    try:
        vector=s.sftp_command(batch,'jaguir26',str(path),timeout_seconds=120)
        assert vector[:6]==['timeout','--signal=TERM','--kill-after=5','120','sftp','-q']
        assert vector[-1]=='jaguir26@hb.ucsc.edu'
        assert '-oControlPath='+str(path) in vector
        assert '-oBatchMode=yes' in vector and '-oStrictHostKeyChecking=yes' in vector
        assert all('hbfeeder' not in arg for arg in vector)
    finally:sock.close()


@pytest.mark.parametrize('user,timeout',[('u;id',300),('user\n',300),('user',0),('user',601),('user',True)])
def test_bad_user_or_timeout_refused(tmp_path,user,timeout):
    batch=tmp_path/'transfer.sftp';batch.write_text('@get "/home/u/a" "/home/u/b"\n')
    with pytest.raises(ValueError):s.sftp_command(batch,user,timeout_seconds=timeout)


@pytest.mark.parametrize('line',['!id','-get "/home/u/a" "/home/u/b"',
    'get "/home/u/a" "/home/u/b"','@get -r "/home/u/a" "/home/u/b"',
    '@reget "/home/u/a" "/home/u/b"','@rm "/home/u/a"',
    '@get "/home/u/*" "/home/u/b"'])
def test_command_rejects_arbitrary_or_unbounded_sftp_batch_text(tmp_path,line):
    path=tmp_path/'unsafe.sftp';path.write_text(line+'\n')
    with pytest.raises(ValueError,match='SFTP_BATCH_COMMAND_REFUSED'):
        s.sftp_command(path,'user')


def test_control_socket_binding_ignores_access_or_modification_time(tmp_path):
    sock,path=bind_socket(tmp_path)
    try:
        reference=s.control_socket_identity(path)
        assert set(reference)=={'path','device','inode','uid','mode'}
        os.utime(path,ns=(1,2))
        assert s.validate_control_socket(reference)==str(path)
    finally:sock.close()


def test_too_many_download_members_rejected_at_exact_boundary(tmp_path):
    pairs=[('/mnt/beegfs/home/u/'+str(i),str(tmp_path/str(i))) for i in range(262)]
    with pytest.raises(ValueError,match='FINITE_EXPLICIT_DOWNLOAD_PAIRS_REQUIRED'):
        s.render_download(pairs)
