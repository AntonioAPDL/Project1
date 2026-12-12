"""Finite Session tests; all provider bytes and credentials are fictional."""
import base64
import io
import json
from pathlib import Path
import socket
import sys
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import nldas_monthly_session as s
import audit_nldas_monthly_campaign as independent
from qualify_nldas_monthly_campaign_offline import monthly_csv


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def refuse(*a, **k): raise AssertionError('No real connection or credential lookup')
    monkeypatch.setattr(socket, 'socket', refuse)
    monkeypatch.setattr(socket, 'create_connection', refuse)
    monkeypatch.setattr(s.campaign.core.frozen, 'credential_pair', refuse)


class Fixture:
    def __init__(self, root, selected=(0,)):
        self.root, self.selected = root, selected
        self.now = 0.0
        self.credentials_calls = 0
        self.calls, self.connections, self.publications, self.contexts = [], [], [], []
        self.gate = lambda *a: True
        self.guard = lambda *a: True
        self.credential_action = lambda: None
        self.factory_action = lambda: None
        self.connect_action = lambda: None
        self.publish_action = lambda *a: None
        self.auth_body = None
        self.status = 200
        self.with_connect = True
        self.close_raises = False

    def qualification(self, phase, context):
        self.contexts.append((phase, context))
        return self.gate(phase, context)

    def credentials(self):
        self.credentials_calls += 1
        self.credential_action()
        return ('fixture-user-' + str(self.credentials_calls), 'fixture-password-CANARY')

    def publish(self, event, category):
        if category == 'metadata':
            month = s.campaign.calendar()[event['index']//3][0]
            path = self.root/('month='+month)/event['expected']['task_id']/'intent.json'
            cap = 1024
        elif category == 'derived':
            path = self.root/('month='+event['calendar'][0])/'manifest.json'; cap = 131072
        else: path, cap = self.root/'session.receipt.json', 32768
        path.parent.mkdir(parents=True, exist_ok=True)
        answer = dict(identity=s.native.save_new(path,s.campaign.canonical(event),cap),durable=True)
        self.publications.append((event,category)); self.publish_action(event,category)
        return answer

    def factory(self, *args, **kwargs):
        owner = self
        class Connection:
            def __init__(self): self.closed=False;self.stream=None
            def connect(self): owner.connect_action()
            def request(self, method, path, body=None, headers=None):
                role = 'earthdata_auth' if method == 'POST' else ('precipitation' if 'Rainf' in path else 'soil')
                owner.calls.append((role,headers['Authorization']))
                token = 'fixture-token-CANARY-' + str(owner.credentials_calls)
                if role == 'earthdata_auth':
                    wanted=base64.b64encode(('fixture-user-'+str(owner.credentials_calls)+':fixture-password-CANARY').encode()).decode()
                    assert headers['Authorization']=='Basic '+wanted
                    raw = owner.auth_body if owner.auth_body is not None else json.dumps(dict(access_token=token)).encode()
                else:
                    assert headers['Authorization']=='Bearer '+token
                    month=owner.selected[owner.credentials_calls-1]
                    raw=monthly_csv(s.campaign.expected_request(month*3+(1 if role=='precipitation' else 2)),
                                    s.campaign.calendar()[month])
                self.stream=io.BytesIO(b'HTTP/1.1 '+str(owner.status).encode()+b' Fixture\r\nContent-Length: '+
                    str(len(raw)).encode()+b'\r\nContent-Type: text/csv\r\n\r\n'+raw)
            def makefile(self,*a,**k): return self.stream
            def settimeout(self,*a,**k): pass
            def getresponse(self):
                response=self.response_class(self);response.begin();return response
            def close(self):
                self.closed=True
                if owner.close_raises: raise RuntimeError('CLOSE_PRIVATE_CANARY')
        if not self.with_connect: del Connection.connect
        connection=Connection();self.connections.append(connection)
        self.factory_action()
        return connection

    def session(self, **changes):
        options=dict(artifact_root=self.root, selected_months=self.selected,
            fixed_control_bytes=0,qualification_gate=self.qualification,
            resource_guard=lambda p,c:self.guard(p,c),publisher=self.publish,
            credential_loader=self.credentials,connection_factory=self.factory,
            monotonic=lambda:self.now,review_deadline=600.,closeout_deadline=630.)
        options.update(changes)
        return s.Session(**options)

    def artifacts(self):
        return b''.join(p.read_bytes() for p in self.root.rglob('*') if p.is_file())


def test_two_months_rotate_private_auth_and_share_independently_replayed_campaign(tmp_path):
    f=Fixture(tmp_path,(0,37));session=f.session();report=session.run()
    assert report['status']=='OFFLINE_SELECTED_SCOPE_COMPLETE' and report['closed']
    assert f.credentials_calls==2 and len(f.calls)==6
    assert [role for role,_ in f.calls]==list(s.campaign.ROLES)*2
    assert f.calls[1][1]!=f.calls[4][1] and f.calls[1][1]==f.calls[2][1]
    replay=independent.verify_receipt(report['campaign_receipt'],tmp_path,selected_months=(0,37))
    assert replay['status']=='PASS' and replay['attempts']==6
    assert all(c.closed and c.stream.closed for c in f.connections)
    raw=f.artifacts()+s.campaign.canonical(report)+s.campaign.canonical(f.contexts)
    assert not any(secret in raw for secret in (b'fixture-user',b'fixture-password',b'fixture-token',b'Basic ',b'Bearer '))
    assert session._basic is None and session._token is None and session._secrets==()
    assert report['fixed_closeout_bytes']==report['receipt_identity']['bytes']<=32768
    assert report['source_adopted'] is report['production_executor_ready'] is report['acquisition_authorized'] is False


@pytest.mark.parametrize('which',['qualification','resource','clock'])
def test_initial_holds_have_no_files_credentials_publication_or_factory(tmp_path,which):
    f=Fixture(tmp_path)
    if which=='qualification':f.gate=lambda *a:False
    elif which=='resource':f.guard=lambda *a:False
    else:f.now=600.
    session=f.session();assert session.report()['status']=='READY'
    report=session.run()
    assert report['status']=='HOLD' and report['campaign_receipt'] is None
    assert not f.publications and not f.connections and f.credentials_calls==0
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('stage',['INITIAL','BEFORE_CREDENTIALS','AFTER_CREDENTIALS','BEFORE_ATTEMPT_INTENT'])
def test_slow_gate_stops_next_stage_before_request(tmp_path,stage):
    f=Fixture(tmp_path)
    def gate(phase, context):
        if phase==stage:f.now=600.
        return True
    f.gate=gate;report=f.session().run()
    assert report['status']=='HOLD' and not f.connections and not f.calls
    assert report['private_state_present'] is False


def test_slow_credentials_refuse_before_campaign_and_intent(tmp_path):
    f=Fixture(tmp_path);f.credential_action=lambda:setattr(f,'now',600.)
    report=f.session().run()
    assert report['failure_category']=='REVIEW_DEADLINE_REACHED'
    assert not f.publications and not f.connections and report['private_state_present'] is False


def test_slow_durable_intent_still_accounted_but_no_factory_after_expiry(tmp_path):
    f=Fixture(tmp_path)
    f.publish_action=lambda e,c:setattr(f,'now',601.) if c=='metadata' else None
    report=f.session().run();state=report['campaign_receipt']['state']
    assert report['status']=='HOLD' and not f.connections
    assert state['attempts']==1 and state['costs']['body']==16384
    assert report['receipt_identity'] is not None # hard closeout clock remains open
    assert any(c=='derived' for _,c in f.publications)


@pytest.mark.parametrize('stage',['factory','connect'])
def test_late_factory_or_connect_closes_connection_before_send(tmp_path,stage):
    f=Fixture(tmp_path)
    setattr(f,stage+'_action',lambda:setattr(f,'now',600.))
    report=f.session().run()
    assert report['status']=='HOLD' and len(f.connections)==1 and not f.calls
    assert f.connections[0].closed


def test_per_request_real_deadline_holds_even_with_open_review_clock(tmp_path,monkeypatch):
    f=Fixture(tmp_path);real=[1000.]
    monkeypatch.setattr(time,'monotonic',lambda:real[0])
    f.factory_action=lambda:real.__setitem__(0,1121.)
    report=f.session().run()
    assert report['failure_category']=='REQUEST_DEADLINE_REACHED'
    assert len(f.connections)==1 and f.connections[0].closed and not f.calls


def test_late_factory_close_exception_is_safe_and_never_skips_close_attempt(tmp_path):
    f=Fixture(tmp_path);f.factory_action=lambda:setattr(f,'now',600.);f.close_raises=True
    report=f.session().run()
    assert report['cleanup_failed'] and f.connections[0].closed and not f.calls
    assert b'CLOSE_PRIVATE_CANARY' not in f.artifacts()+s.campaign.canonical(report)


def test_core_cleanup_failure_is_in_session_aggregate(tmp_path):
    f=Fixture(tmp_path);f.close_raises=True
    report=f.session().run()
    assert report['cleanup_failed'] is True and report['status']=='HOLD'
    assert len(f.calls)==1 and all(c.closed for c in f.connections)
    assert b'CLOSE_PRIVATE_CANARY' not in f.artifacts()+s.campaign.canonical(report)


@pytest.mark.parametrize('body',[b'{}',b'{"access_token":""}',b'not-json',b'{"access_token":true}'])
def test_invalid_auth_never_uses_fallback_or_science_request(tmp_path,body):
    f=Fixture(tmp_path);f.auth_body=body
    session=f.session();report=session.run()
    assert report['failure_category']=='AUTHENTICATION_REFUSED'
    assert [role for role,_ in f.calls]==['earthdata_auth'] and f.credentials_calls==1
    assert report['private_state_present'] is False and report['campaign_receipt']['state']['attempts']==1
    assert not list(tmp_path.rglob('native.response.gz'))
    assert not list(tmp_path.rglob('public.headers.json'))
    with pytest.raises(ValueError):session.step()


def test_no_connect_injected_factory_remains_supported(tmp_path):
    f=Fixture(tmp_path);f.with_connect=False
    report=f.session().run()
    assert report['status']=='OFFLINE_SELECTED_SCOPE_COMPLETE' and len(f.calls)==3


def test_source_hold_after_auth_allows_only_reserved_evidence_closeout(tmp_path):
    f=Fixture(tmp_path);session=f.session();session.step()
    f.gate=lambda *a:False
    session.step();report=session.close()
    assert report['status']=='HOLD' and len(f.calls)==1
    assert report['receipt_identity'] is not None and report['private_state_present'] is False
    manifest=json.loads((tmp_path/'month=1993-01/manifest.json').read_bytes())
    assert not manifest['completed'] and len(manifest['attempts'])==1


def test_hard_closeout_expiry_preserves_prior_artifacts_and_reports_missing_receipt(tmp_path):
    f=Fixture(tmp_path);session=f.session();session.step();f.now=631.
    report=session.close()
    assert report['receipt_identity'] is None and report['closeout_failure_category']=='CLOSEOUT_PUBLICATION_REFUSED'
    assert (tmp_path/'month=1993-01/earthdata_auth/attempt.jsonl').is_file()
    assert report['private_state_present'] is False


def test_resource_receives_explicit_final_fixed_control_reservation(tmp_path):
    f=Fixture(tmp_path);seen=[]
    def guard(phase,context):
        if phase=='BEFORE_SESSION_PUBLICATION':seen.append(context)
        return True
    f.guard=guard;f.session().run()
    assert seen[0]['maximum_fixed_control_bytes']==32768


def test_failed_final_acknowledgement_has_unknown_cost_not_zero_and_cannot_resume(tmp_path):
    f=Fixture(tmp_path);original=f.publish
    def publish(event,category):
        result=original(event,category)
        if category=='fixed_control':raise OSError('PRIVATE_ACK_CANARY')
        return result
    session=f.session(publisher=publish);report=session.run()
    assert report['status']=='HOLD' and report['receipt_identity'] is None
    assert report['fixed_closeout_bytes'] is None
    assert (tmp_path/'session.receipt.json').is_file()
    before=list(f.calls);assert session.run()==report and f.calls==before
    assert b'PRIVATE_ACK_CANARY' not in f.artifacts()+s.campaign.canonical(report)


def test_mutated_callback_context_cannot_rewrite_request_or_next_callback(tmp_path):
    f=Fixture(tmp_path);seen=[]
    def gate(phase,context):
        if phase=='BEFORE_ATTEMPT_INTENT':
            seen.append(context['expected']['url'])
            context['expected']['url']='https://PRIVATE-CANARY.invalid'
            context['state']['costs']['body']=999999
        context['selected_month_indices'].append(332)
        return True
    f.gate=gate;report=f.session().run()
    assert report['status']=='OFFLINE_SELECTED_SCOPE_COMPLETE'
    assert all('PRIVATE-CANARY' not in url for url in seen)
    assert b'PRIVATE-CANARY' not in f.artifacts()


@pytest.mark.parametrize('field,value', [('fixed_control_bytes',500*1024),('review_deadline',float('nan')),
    ('review_deadline',True),('closeout_deadline',599.),('selected_months',(1,0)),
    ('credential_loader',None),('connection_factory',None)])
def test_invalid_configuration_refused_before_any_callbacks(tmp_path,field,value):
    f=Fixture(tmp_path)
    with pytest.raises(ValueError):f.session(**{field:value})
    assert f.credentials_calls==0 and not f.connections and not f.publications and not f.contexts


def test_public_configuration_properties_cannot_be_reassigned(tmp_path):
    session=Fixture(tmp_path).session()
    for key,value in [('root',tmp_path/'other'),('selected',(332,)),('review_deadline',999.),
                      ('fixed_control_bytes',500*1024)]:
        with pytest.raises(AttributeError):setattr(session,key,value)
