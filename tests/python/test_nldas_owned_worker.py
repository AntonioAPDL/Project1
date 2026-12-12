"""Focused public-contract and private-snapshot checks; no real credentials."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import signal

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import nldas_owned_worker as w


def private(path,text='machine urs.earthdata.nasa.gov login fixture_reader password PRIVATE_CANARY\n'):
    path.write_text(text);path.chmod(0o600);return path


def contract(tmp_path):
    root=tmp_path/'fixture';root.mkdir(mode=0o700)
    entry=root/'child.py';entry.write_text('pass\n')
    return dict(kind='nldas_owned_offline_worker_contract_v1',artifact_root=str(root),
        interpreter=w.identity(Path(sys.executable).resolve(),maximum=32*1024**2),
        entry=w.identity(entry),sources=[w.identity(Path(w.__file__).resolve())],selected_months=[0,37,332],
        child_payload=dict(kind='nldas_owned_offline_child_fixture_v1',scenario='normal',
            credential_path=str(root/'fake.netrc'),selected_month_indices=[0,37,332],output_root=str(root/'output')),
        review_deadline=time.monotonic()+30,closeout_deadline=time.monotonic()+35,
        limits=dict(address_space_bytes=128*1024**2,cpu_seconds=3,file_size_bytes=65536,
            wall_seconds=1.,term_seconds=.1,kill_seconds=.5))


def run(c,**kw):
    args=dict(contract=c,qualification_gate=lambda *a:True,resource_guard=lambda *a:True)
    args.update(kw);return w.run_owned(**args)


def test_credential_snapshot_quotes_comments_other_hosts_and_account(tmp_path):
    p=private(tmp_path/'fake.netrc', '# fixture only\n'
        'machine other.example login other password other\n'
        'machine urs.earthdata.nasa.gov login "fixture reader" account empty password "private canary"\n')
    assert w.load_credentials(p,environ={})==('fixture reader','private canary')


@pytest.mark.parametrize('key',w.OVERRIDES)
def test_environment_overrides_refused_before_open(tmp_path,monkeypatch,key):
    p=tmp_path/'absent'
    monkeypatch.setattr(os,'open',lambda *a,**k:pytest.fail('Override must refuse before file open'))
    with pytest.raises(ValueError,match='^PRIVATE_CREDENTIALS_REFUSED$'):
        w.load_credentials(p,environ={key:''})


@pytest.mark.parametrize('text',[
    'machine urs.earthdata.nasa.gov login user password first password PRIVATE_CANARY\n',
    'machine urs.earthdata.nasa.gov login one user two password PRIVATE_CANARY\n',
    'machine urs.earthdata.nasa.gov login user\n',
    'machine urs.earthdata.nasa.gov login user password\n',
    'machine urs.earthdata.nasa.gov login "bad:user" password PRIVATE_CANARY\n',
    'machine urs.earthdata.nasa.gov login user password "\nPRIVATE_CANARY"\n',
    'machine urs.earthdata.nasa.gov login user password "unterminated PRIVATE_CANARY\n',
    'macdef private\nPRIVATE_CANARY\n\n',
    'default login user password PRIVATE_CANARY\n',
])
def test_unsupported_or_ambiguous_private_syntax_has_generic_failure(tmp_path,text):
    p=private(tmp_path/'private',text)
    with pytest.raises(ValueError) as error:w.load_credentials(p,environ={})
    assert str(error.value)=='PRIVATE_CREDENTIALS_REFUSED'
    assert 'PRIVATE_CANARY' not in repr(error.value)


def test_oversized_private_file_refused(tmp_path):
    p=private(tmp_path/'private','x'*16385)
    with pytest.raises(ValueError,match='PRIVATE_CREDENTIALS_REFUSED'):w.load_credentials(p,environ={})


def test_private_parent_symlink_refused(tmp_path):
    original=tmp_path/'real';original.mkdir();private(original/'fake.netrc')
    (tmp_path/'alias').symlink_to(original,target_is_directory=True)
    with pytest.raises(ValueError):w.load_credentials(tmp_path/'alias/fake.netrc',environ={})


def test_replacement_between_lstat_and_open_refused(tmp_path,monkeypatch):
    p=private(tmp_path/'private');other=private(tmp_path/'replacement')
    original=os.open
    def replace(path,*a,**k):
        if Path(path)==p:other.replace(p)
        return original(path,*a,**k)
    monkeypatch.setattr(os,'open',replace)
    with pytest.raises(ValueError,match='PRIVATE_CREDENTIALS_REFUSED'):w.load_credentials(p,environ={})


def test_private_file_change_during_snapshot_refused(tmp_path,monkeypatch):
    p=private(tmp_path/'private');original=os.read
    def change(fd,count):
        raw=original(fd,count)
        p.write_text('machine urs.earthdata.nasa.gov login altered password PRIVATE_CANARY\n')
        return raw
    monkeypatch.setattr(os,'read',change)
    with pytest.raises(ValueError):w.load_credentials(p,environ={})


def test_wrong_private_owner_refused(tmp_path,monkeypatch):
    p=private(tmp_path/'private');uid=os.geteuid()
    monkeypatch.setattr(os,'geteuid',lambda:uid+1)
    with pytest.raises(ValueError):w.load_credentials(p,environ={})


def test_identity_stream_bound_and_actual_bytes(tmp_path):
    p=tmp_path/'public';p.write_bytes(b'public fixture')
    assert w.identity(p)==dict(path=str(p),bytes=14,sha256=hashlib.sha256(b'public fixture').hexdigest())
    with pytest.raises(ValueError):w.identity(p,maximum=3)


@pytest.mark.parametrize('field,value',[
    ('selected_months',[True]),('selected_months',[37,0]),('selected_months',[0,0]),
    ('review_deadline',True),('review_deadline',float('inf')),
    ('child_payload',{'kind':'unexpected'}),('sources',[]),
])
def test_invalid_contract_refuses_before_gates(tmp_path,field,value):
    c=contract(tmp_path);c[field]=value
    def forbidden(*a):pytest.fail('Invalid contract must refuse before callback')
    with pytest.raises(ValueError):run(c,qualification_gate=forbidden,resource_guard=forbidden)


@pytest.mark.parametrize('key,value',[
    ('address_space_bytes',True),('address_space_bytes',513*1024**2),
    ('cpu_seconds',0),('cpu_seconds',121),('file_size_bytes',257*1024),
    ('wall_seconds',0),('wall_seconds',float('nan')),('term_seconds',3),('kill_seconds',False),
])
def test_invalid_kernel_or_time_limits_refuse(tmp_path,key,value):
    c=contract(tmp_path);c['limits'][key]=value
    with pytest.raises(ValueError):w.validate(c)


def test_payload_month_and_path_substitutions_refused(tmp_path):
    c=contract(tmp_path)
    for key,value in [('selected_month_indices',[0]),('credential_path',str(tmp_path/'outside')),
                      ('scenario','private value with spaces'),('output_root','relative')]:
        changed=json.loads(json.dumps(c));changed['child_payload'][key]=value
        with pytest.raises(ValueError):w.validate(changed)


def test_initial_source_hold_needs_no_existing_artifact_root(tmp_path,monkeypatch):
    c=contract(tmp_path);root=Path(c['artifact_root']);c['artifact_root']=str(tmp_path/'held_absent')
    for key in ('credential_path','output_root'):
        c['child_payload'][key]=str(Path(c['artifact_root'])/key)
    monkeypatch.setattr(w,'identity',lambda *a,**k:pytest.fail('Held gate must precede source reading'))
    report=run(c,qualification_gate=lambda *a:False)
    assert not report['spawned'] and report['receipt_reserved_bytes']==0
    assert not Path(c['artifact_root']).exists()
    assert report['parent_private_credentials_read'] is False


def test_slow_publication_gate_cannot_spawn_after_review_expiry(tmp_path,monkeypatch):
    c=contract(tmp_path);now=[0.];c['review_deadline']=10.;c['closeout_deadline']=20.
    def source(phase,context):
        if phase=='BEFORE_PUBLICATION':now[0]=10.
        return True
    monkeypatch.setattr(w.subprocess,'Popen',lambda *a,**k:pytest.fail('No late spawn'))
    report=run(c,qualification_gate=source,monotonic=lambda:now[0])
    assert not report['spawned'] and report['request_identity'] is None
    assert not (Path(c['artifact_root'])/'supervisor.receipt.json').exists()


def test_spawn_failure_keeps_reserved_durable_public_closeout(tmp_path,monkeypatch):
    c=contract(tmp_path)
    def fail(*a,**k):raise OSError('PRIVATE_SPAWN_CANARY')
    monkeypatch.setattr(w.subprocess,'Popen',fail)
    report=run(c);root=Path(c['artifact_root'])
    assert not report['spawned'] and report['receipt_reserved_bytes']==16384
    assert report['receipt_identity']['bytes']==report['receipt_bytes']<=16384
    stored=json.loads((root/'supervisor.receipt.json').read_bytes())
    assert stored['receipt_identity'] is None and stored['receipt_bytes'] is None
    assert 'PRIVATE_SPAWN_CANARY' not in json.dumps(report)+json.dumps(stored)


def test_existing_control_objects_never_overwritten_or_restarted(tmp_path,monkeypatch):
    c=contract(tmp_path);path=Path(c['artifact_root'])/'supervisor.receipt.json';path.write_bytes(b'preserved')
    monkeypatch.setattr(w.subprocess,'Popen',lambda *a,**k:pytest.fail('No duplicate spawn'))
    report=run(c)
    assert report['status']=='HOLD' and path.read_bytes()==b'preserved' and not report['spawned']


def test_gate_context_mutations_do_not_change_canonical_scope(tmp_path,monkeypatch):
    c=contract(tmp_path);seen=[]
    def source(phase,context):
        seen.append(context['selected_month_indices'][:]);context['selected_month_indices'].append(100)
        return True
    def fail(*a,**k):raise OSError('synthetic failure')
    monkeypatch.setattr(w.subprocess,'Popen',fail)
    report=run(c,qualification_gate=source)
    assert all(row==[0,37,332] for row in seen) and report['selected_month_indices']==[0,37,332]


def test_scoped_sigterm_handler_is_restored_even_on_initial_hold(tmp_path):
    c=contract(tmp_path);previous=signal.getsignal(signal.SIGTERM)
    report=run(c,qualification_gate=lambda *a:False)
    assert report['status']=='HOLD' and signal.getsignal(signal.SIGTERM) is previous
