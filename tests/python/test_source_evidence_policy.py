"""Two-document policy changes preserve counters, source scope and service stops."""
import copy
import fcntl
import io
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import cfs_bounded_capture as m
import gdex_authenticated_metadata as access
import run_cfs_fixed_day_campaign as base


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Real network attempted'))


class Response(io.BytesIO):
    status=200
    def __init__(self):
        super().__init__(b'abcd');self.headers={'Content-Length':'4'}


def task(i):
    return dict(id='doc_'+str(i),url='https://www.ncei.noaa.gov/archive/doc'+str(i)+'.xml',
        method='GET',category='metadata',metadata_only=True,max_body_bytes=8,
        timeout_seconds=30,expected_status=200,automatic_retries=0)


def put(path,value):
    path.write_bytes(m.canonical(value));return access.identity(path)


def fixture(tmp_path):
    source=tmp_path/'source_runtime'/'original';source.mkdir(parents=True)
    old=m.BoundedCapture(source/'capture',opener=lambda *a,**k:Response(),pace_seconds=0)
    oldtasks=[task(i+100) for i in range(40)]
    old.register_manifest('prior',oldtasks);old.fetch(oldtasks[0])
    with old._state() as s:
        s['hosts']['tds.gdex.ucar.edu']={'blocked':True,'reason':'HTTP429','recovery':{'used':1}}
    middle=tmp_path/'source_runtime'/'abc';middle.mkdir()
    access.fork_capture(source,middle)
    old=m.BoundedCapture(middle/'capture',opener=lambda *a,**k:Response(),pace_seconds=0)
    old.amend_policy(base.POLICY,expected_state=access.identity(middle/'capture/state.json'),
        expected_journal=access.identity(middle/'capture/journal.jsonl'),
        parent=access.identity(middle/'capture_fork.json'),reason='Existing explicit C fixture')
    target=tmp_path/'target_runtime'/'documentary'
    base.fork_preserved(middle,target)
    collector=m.BoundedCapture(target/'capture',policy=base.POLICY,pace_seconds=0,
        opener=lambda *a,**k:Response())
    manifest=put(target/'manifest.json',dict(kind='cfs_targeted_source_evidence_manifest',tasks=[task(0),task(1)]))
    auth=put(target/'auth.json',dict(kind='cfs_source_evidence_capture_authorization',
        scope_urls=[task(0)['url'],task(1)['url']],maximum_new_requests=2,
        maximum_new_body_bytes=2*1024**2,old_A_logical_requests=40,new_A_logical_requests=42,
        source_adopted=False,model_fits_started=0))
    args=dict(expected_state=access.identity(target/'capture/state.json'),
        expected_journal=access.identity(target/'capture/journal.jsonl'),
        parent=access.identity(target/'capture_fork.json'),authorization=auth,manifest=manifest,
        reason='Two named original archival documentary records')
    return collector,args,middle


def test_exact_extension_preserves_every_counter_and_service_stop(tmp_path):
    c,args,parent=fixture(tmp_path);before=c.snapshot();parent_ref=access.identity(parent/'capture/state.json')
    amendment=c.amend_source_evidence_policy(**args);after=c.snapshot()
    comparison=copy.deepcopy(after);comparison['policy']=before['policy']
    comparison['policy_amendments']=before['policy_amendments'];comparison['revision']=before['revision']
    assert comparison==before
    assert after['hosts']['tds.gdex.ucar.edu']['blocked']
    assert after['packages']==before['packages'] and after['attempts']==1
    assert amendment['authorization']==args['authorization'] and amendment['network_requests']==0
    assert access.identity(parent/'capture/state.json')==parent_ref
    assert m.BoundedCapture(c.root,policy=m.SOURCE_EVIDENCE_POLICY).snapshot()==after
    with pytest.raises(m.CaptureError):c.amend_source_evidence_policy(**args)


@pytest.mark.parametrize('mutation',['A_bytes','A_attempts','A_keys43','B_worker','C_bytes','noC','bool'])
def test_named_extension_does_not_accept_other_policy_changes(mutation):
    p=copy.deepcopy(m.SOURCE_EVIDENCE_POLICY)
    if mutation=='A_bytes':p['A']['bytes']+=1
    if mutation=='A_attempts':p['A']['attempts']+=1
    if mutation=='A_keys43':p['A']['logical_requests']=43
    if mutation=='B_worker':p['B']['workers']=1
    if mutation=='C_bytes':p['C']['bytes']+=1
    if mutation=='noC':p.pop('C')
    if mutation=='bool':p['A']['workers']=True
    with pytest.raises(ValueError):m.validate_policy(p)


def test_unamended_or_fresh_namespace_cannot_claim_new_allowance(tmp_path):
    c,args,_=fixture(tmp_path)
    with pytest.raises(m.CaptureError):m.BoundedCapture(c.root,policy=m.SOURCE_EVIDENCE_POLICY)
    with pytest.raises(m.CaptureError):m.BoundedCapture(tmp_path/'fresh_runtime'/'capture',policy=m.SOURCE_EVIDENCE_POLICY)
    assert not (tmp_path/'fresh_runtime'/'capture').exists()


@pytest.mark.parametrize('change',['hash','parent','auth_scope','request_count','native','too_large','other_host','retry','timeout','changed_parent'])
def test_changed_or_excessive_scope_refused_without_mutation(tmp_path,change):
    c,args,parent=fixture(tmp_path);before=access.identity(c.root/'state.json')
    if change=='hash':args['expected_state']['sha256']='0'*64
    elif change=='parent':args['parent']=args['expected_state']
    elif change=='changed_parent':(parent/'capture/state.json').write_bytes(b'changed')
    else:
        key='authorization' if change in ('auth_scope','request_count') else 'manifest'
        p=Path(args[key]['path']);value=json.loads(p.read_bytes())
        if change=='auth_scope':value['scope_urls']=['https://www.ncei.noaa.gov/unrelated']
        elif change=='request_count':value['maximum_new_requests']=3
        elif change=='native':value['tasks'][0]['category']='native_probe'
        elif change=='too_large':value['tasks'][0]['max_body_bytes']=1024**2+1
        elif change=='other_host':value['tasks'][0]['url']='https://gdex.ucar.edu/archive/doc0.xml'
        elif change=='retry':value['tasks'][0]['automatic_retries']=1
        elif change=='timeout':value['tasks'][0]['timeout_seconds']=31
        args[key]=put(p,value)
    with pytest.raises((ValueError,m.CaptureError)):c.amend_source_evidence_policy(**args)
    assert access.identity(c.root/'state.json')==before


def test_registration_cannot_spend_new_slots_on_other_urls_or_raise_caps(tmp_path):
    c,args,_=fixture(tmp_path);c.amend_source_evidence_policy(**args);before=access.identity(c.root/'state.json')
    with pytest.raises(m.CaptureError):c.register_manifest('unrelated',[task(2)])
    with pytest.raises(m.CaptureError):c.register_manifest('larger',[dict(task(0),max_body_bytes=9)])
    assert access.identity(c.root/'state.json')==before
    c.register_manifest('approved',[task(0),task(1)])
    assert len(c.snapshot()['packages']['A']['logical_keys'])==42
    assert c.fetch(task(0))[0]==b'abcd'
    assert c.summary()['attempts']==2


def test_active_operation_refuses_amendment(tmp_path):
    c,args,_=fixture(tmp_path)
    with (c.root/'operation.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_SH)
        with pytest.raises(m.CaptureError,match='active writer'):c.amend_source_evidence_policy(**args)


def test_changed_authorization_is_detected_when_reopening(tmp_path):
    c,args,_=fixture(tmp_path);c.amend_source_evidence_policy(**args)
    Path(args['authorization']['path']).write_bytes(b'{}')
    with pytest.raises(m.CaptureError):m.BoundedCapture(c.root,policy=m.SOURCE_EVIDENCE_POLICY)
