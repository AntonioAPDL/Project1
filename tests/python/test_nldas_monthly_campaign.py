"""Offline monthly integration and explicitly fictional full-calendar state fold."""
from datetime import date
import hashlib
import json
from pathlib import Path
import socket
import sys
import time
from types import SimpleNamespace

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import nldas_monthly_campaign as q
import nldas_monthly_native as native
from test_nldas_coalesced_attempt import factory_for,response
from test_nldas_boundary_profiles import native_csv


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def refuse(*a,**k):raise AssertionError('No actual socket or credential lookup in campaign fixtures')
    monkeypatch.setattr(socket,'socket',refuse)
    monkeypatch.setattr(socket,'create_connection',refuse)
    monkeypatch.setattr(q.core.frozen,'credential_pair',refuse)


def identity(raw,path):
    return dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


class Fixture:
    def __init__(self,root,*,fail_index=None,mode=None):
        self.root=root;self.fail_index=fail_index;self.mode=mode;self.calls=[];self.published=[]
    def publish(self,event,category):
        if event['kind']=='nldas_monthly_campaign_intent_v1':
            i=event['index'];month=q.calendar()[i//3][0];role=q.ROLES[i%3]
            path=self.root/('month='+month)/role/'intent.json'
        else:path=self.root/('month='+event['calendar'][0])/'manifest.json'
        path.parent.mkdir(parents=True,exist_ok=True)
        raw=q.canonical(event);self.published.append((event,category))
        ref=native.save_new(path,raw,1024 if category=='metadata' else 131072)
        return dict(identity=ref,durable=True)
    def guard(self,phase,context):return True
    def runner(self,expected,row):
        index=(int(row[0][:4])-1993)*36+(int(row[0][5:])-1)*3+q.ROLES.index(expected['task_id'])
        self.calls.append(index)
        output=self.root/('month='+row[0])/expected['task_id'];output.mkdir(parents=True,exist_ok=True)
        j=q.core.AttemptJournal(output/'attempt.jsonl',expected,deadline=time.monotonic()+30)
        if expected['private_response']:body=b'{"access_token":"PRIVATE_FIXTURE_TOKEN"}'
        else:
            profile=SimpleNamespace(start=date.fromisoformat(row[1]),end=date.fromisoformat(row[2]),days=row[3])
            body=native_csv(profile,expected['task_id'])
        wire=response(body,b'Content-Type: text/csv\r\n')
        if index==self.fail_index:
            if self.mode=='http500':wire=response(b'provider failure',status=b'500 Server Error')
            elif self.mode=='parser':wire=response(body.replace(b'unit,kg m-2',b'unit,WRONG'))
            elif self.mode=='partial':wire=b'HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nPARTIAL_PUBLIC'
            elif self.mode=='raise':raise RuntimeError('PRIVATE_RUNNER_EXCEPTION')
        factory,_=factory_for(wire)
        result=native.run_capture(j,'Basic PRIVATE_BASIC' if expected['private_response'] else 'Bearer PRIVATE_FIXTURE_TOKEN',
            connection_factory=factory,known_secrets=('PRIVATE_FIXTURE_TOKEN','PRIVATE_BASIC'),output=output)
        if index==self.fail_index and self.mode=='malformed':
            result.data['journal']['sha256']='a'*64
        return result


def campaign(f,selected=(0,)):
    return q.Campaign(artifact_root=f.root,publish=f.publish,guard=f.guard,
        selected_months=selected,fixed_control_bytes=0)


def finish(c,runner):
    while c.snapshot()['status']=='OPEN':c.step(runner)
    return c.receipt()


def test_exact_existing_calendar_and_all999_requests_have_global_identity():
    rows=q.calendar()
    assert len(rows)==333 and sum(r[3] for r in rows)==10130
    requests=[q.expected_request(i) for i in range(999)]
    assert len({r['attempt_id'] for r in requests})==999
    assert sum(r['body_reservation'] for r in requests)==49102848
    assert sum(r['header_reservation'] for r in requests)==16367616
    assert requests[0]['task_id']=='earthdata_auth' and requests[-1]['task_id']=='soil'
    assert '2020-09-26T00' in requests[-1]['url']
    assert q.calendar()[37][3]==29 and '1996-03-01T00' in q.expected_request(113)['url']


def test_three_representative_months_use_native_helper_and_one_manifest_each(tmp_path):
    f=Fixture(tmp_path);c=campaign(f,(0,37,332));receipt=finish(c,f.runner)
    state=receipt['state']
    assert state['status']=='OFFLINE_SELECTED_SCOPE_COMPLETE' and state['attempts']==9
    assert state['completed_months']==3 and state['next_index'] is None
    assert f.calls==[0,1,2,111,112,113,996,997,998]
    assert state['retention_complete'] is True
    assert len(receipt['month_manifests'])==3 and len(q.canonical(receipt))<32768
    assert sum(k[1]=='metadata' for k in f.published)==9 and sum(k[1]=='derived' for k in f.published)==3
    assert state['retention']['files']==33  # Auth2 + science4+4 + month manifest.
    assert not state['source_adopted'] and not state['production_executor_ready']
    for month_index in (0,37,332):
        path=tmp_path/('month='+q.calendar()[month_index][0])/'manifest.json'
        manifest=json.loads(path.read_bytes())
        assert manifest['completed'] is True and len(manifest['attempts'])==3
        assert [r['index'] for r in manifest['attempts']]==list(range(month_index*3,month_index*3+3))
        assert manifest['attempts'][0]['daily'] is None
        assert len(manifest['attempts'][1]['daily']['daily'])==q.calendar()[month_index][3]
    observed=sum(p.stat().st_size for p in tmp_path.rglob('*') if p.is_file())
    assert observed==sum(v for k,v in state['retention'].items() if k!='files')
    persisted=b''.join(p.read_bytes() for p in tmp_path.rglob('*') if p.is_file() and p.suffix=='.json')
    assert b'PRIVATE_FIXTURE_TOKEN' not in persisted and b'PRIVATE_BASIC' not in persisted


@pytest.mark.parametrize('mode',['http500','parser','partial'])
def test_failed_soil_stops_whole_campaign_preserves_rain_and_spent_costs(tmp_path,mode):
    f=Fixture(tmp_path,fail_index=2,mode=mode);c=campaign(f,(0,1));receipt=finish(c,f.runner)
    s=receipt['state']
    assert s['status']=='HOLD' and s['attempts']==3 and s['completed_months']==0
    assert f.calls==[0,1,2] and len(receipt['month_manifests'])==1
    month=json.loads((tmp_path/'month=1993-01/manifest.json').read_bytes())
    assert month['completed'] is False and month['attempts'][1]['daily'] is not None
    assert month['attempts'][1]['native']['complete'] is True
    assert month['attempts'][2]['daily'] is None
    assert month['attempts'][2]['native'] is not None
    if mode=='partial':
        assert month['attempts'][2]['native']['representation']=='http_body_wire_prefix'
        assert s['costs']['uncertain_body']>0
    else:assert s['costs']['uncertain_body']==0
    with pytest.raises(ValueError):c.step(f.runner)


def test_storage_refusal_precedes_intent_and_cannot_resume(tmp_path):
    f=Fixture(tmp_path);c=campaign(f)
    c._guard=lambda phase,context:False
    state=c.step(f.runner)
    assert state['status']=='HOLD' and state['attempts']==0 and not f.calls and not f.published
    with pytest.raises(ValueError):c.step(f.runner)


def test_midmonth_admission_refusal_closes_existing_spent_rows_without_third_attempt(tmp_path):
    f=Fixture(tmp_path);c=campaign(f)
    c.step(f.runner);c.step(f.runner)
    c._guard=lambda phase,context:phase=='BEFORE_MONTH_PUBLICATION'
    state=c.step(f.runner)
    assert state['status']=='HOLD' and state['attempts']==2 and state['retention_complete'] is True
    assert f.calls==[0,1]
    manifest=json.loads((tmp_path/'month=1993-01/manifest.json').read_bytes())
    assert len(manifest['attempts'])==2 and manifest['completed'] is False
    assert manifest['failure_category']=='STORAGE_GUARD_REFUSED'


def test_intent_is_durable_before_runner_and_current_costs_never_reset(tmp_path):
    f=Fixture(tmp_path);c=campaign(f,(0,1));totals=[]
    original=f.runner
    def run(expected,row):
        path=tmp_path/('month='+row[0])/expected['task_id']/'intent.json'
        intent=json.loads(path.read_bytes())
        assert intent['expected']==expected
        assert c.snapshot()['costs']['attempts']==len(totals)+1
        totals.append(c.snapshot()['costs']['body'])
        return original(expected,row)
    finish(c,run)
    assert len(totals)==6 and c.snapshot()['attempts']==6 and c.snapshot()['completed_months']==2
    intents=[e for e,k in f.published if k=='metadata']
    assert intents[3]['costs_before']['attempts']==3 and intents[3]['costs_before']['body']>0


@pytest.mark.parametrize('change',['throw','not_durable','wrong_hash','wrong_size'])
def test_failed_intent_publication_never_calls_runner_or_erases_reservation(tmp_path,change):
    f=Fixture(tmp_path);c=campaign(f)
    def fail(event,category):
        if change=='throw':raise OSError('PRIVATE_PUBLICATION_EXCEPTION')
        result=f.publish(event,category)
        if change=='not_durable':result['durable']=False
        elif change=='wrong_hash':result['identity']['sha256']='b'*64
        else:result['identity']['bytes']+=1
        return result
    c._publish=fail;s=c.step(f.runner)
    assert s['status']=='HOLD' and not f.calls and s['attempts']==1
    assert s['costs']['body']==s['costs']['uncertain_body']==16384
    assert s['retention_complete'] is False
    assert 'PRIVATE_PUBLICATION' not in json.dumps(c.receipt())


@pytest.mark.parametrize('mode',['raise','malformed'])
def test_unbound_result_cannot_credit_cheap_self_reported_costs(tmp_path,mode):
    f=Fixture(tmp_path,fail_index=0,mode=mode);c=campaign(f);r=finish(c,f.runner)
    assert r['state']['status']=='HOLD' and r['state']['retention_complete'] is False
    assert r['state']['costs']['body']==r['state']['costs']['uncertain_body']==16384
    assert r['state']['costs']['header']==r['state']['costs']['uncertain_header']==16384
    assert not json.loads((tmp_path/'month=1993-01/manifest.json').read_bytes())['attempts']
    assert 'PRIVATE_RUNNER' not in json.dumps(r)


def test_changed_nested_capture_objects_cannot_rewrite_earlier_month_rows(tmp_path):
    f=Fixture(tmp_path);c=campaign(f);held=[]
    def runner(e,row):
        result=f.runner(e,row);held.append(result);return result
    c.step(runner)
    held[0].data['core_outcome']['status']=500
    c.step(runner);c.step(runner)
    m=json.loads((tmp_path/'month=1993-01/manifest.json').read_bytes())
    assert m['attempts'][0]['outcome']['status']==200 and m['completed'] is True


def test_guard_and_publisher_cannot_mutate_private_request_or_prior_row_objects(tmp_path):
    f=Fixture(tmp_path);c=campaign(f)
    def guard(phase,context):
        if phase=='BEFORE_ATTEMPT_INTENT':
            context['expected']['url']='https://unqualified.invalid/changed'
            context['reservation']['body']=0
        return True
    def publish(event,category):
        result=f.publish(event,category)
        if category=='metadata':event['expected']['url']='https://unqualified.invalid/changed'
        else:event['attempts'][0]['outcome']['status']=500
        return result
    c._guard=guard;c._publish=publish
    state=finish(c,f.runner)['state']
    assert state['status']=='OFFLINE_SELECTED_SCOPE_COMPLETE'
    manifest=json.loads((tmp_path/'month=1993-01/manifest.json').read_bytes())
    assert manifest['attempts'][0]['outcome']['status']==200
    intent=json.loads((tmp_path/'month=1993-01/earthdata_auth/intent.json').read_bytes())
    assert intent['expected']==q.expected_request(0)


def test_unknown_retention_or_zero_wire_claim_cannot_complete_a_month(tmp_path):
    f=Fixture(tmp_path);c=campaign(f)
    def runner(e,row):
        result=f.runner(e,row);result.data['retention']['metadata_bytes']=None;return result
    state=c.step(runner)
    assert state['status']=='HOLD' and state['retention_complete'] is False
    assert state['costs']['body']==16384


@pytest.mark.parametrize('change',['kind','core_kind','status_float','entity_bool','native_status_float',
    'native_cap','header_cap','artifact_mismatch','duplicate_path','completed_error'])
def test_malformed_capture_cannot_advance_or_credit_unbound_settlement(tmp_path,change):
    f=Fixture(tmp_path);c=campaign(f)
    c.step(f.runner)
    before=c.snapshot()['costs']['body']
    def runner(e,row):
        result=f.runner(e,row);data=result.data
        if change=='kind':data['kind']='other'
        elif change=='core_kind':data['core_outcome']['kind']='other'
        elif change=='status_float':data['core_outcome']['status']=200.0
        elif change=='entity_bool':data['core_outcome']['returned_entity_bytes']=True
        elif change=='native_status_float':data['native']['http_status']=200.0
        elif change=='native_cap':data['retention']['native_bytes']=65537
        elif change=='header_cap':data['retention']['header_bytes']=16385
        elif change=='artifact_mismatch':data['retention']['native_bytes']+=1
        elif change=='duplicate_path':data['safe_headers']['path']=data['native']['gzip']['path']
        else:data['core_outcome']['error_category']='CLEANUP_FAILURE'
        return result
    state=c.step(runner)
    assert state['status']=='HOLD' and state['costs']['body']==before+65536
    assert state['costs']['uncertain_body']==65536 and state['attempts']==2
    assert f.calls==[0,1]


def test_failed_month_publication_cannot_increment_completed_months(tmp_path):
    f=Fixture(tmp_path);c=campaign(f)
    def publish(event,category):
        result=f.publish(event,category)
        if category=='derived':result['durable']=False
        return result
    c._publish=publish
    result=finish(c,f.runner)
    assert result['state']['completed_months']==0 and result['state']['status']=='HOLD'
    assert result['state']['retention_complete'] is False and not result['month_manifests']


@pytest.mark.parametrize('selected',[(),(True,),(333,),(-1,),(1,0),(0,0),[0]])
def test_scope_cannot_change_canonical_calendar_or_repeat_months(tmp_path,selected):
    f=Fixture(tmp_path)
    with pytest.raises(ValueError):campaign(f,selected)


def fictional_result(expected,row,root):
    """Metadata-only fiction: no native files or physical values are generated."""
    stamp='2026-12-12T04:00:00+00:00'
    base=dict(schema_version=1,at_utc=stamp,attempt_id=expected['attempt_id'],task_id=expected['task_id'])
    events=[dict(base,event='request',**{k:expected[k] for k in ('method','url','body_reservation','header_reservation','private_response')}),
        dict(base,event='response_headers',status=200,headers={}),
        dict(base,event='request_settled',clean=True,body_wire_bytes=10,header_bytes=50,uncertain_body_bytes=0,uncertain_header_bytes=0)]
    raw=b''.join(q.canonical(e) for e in events)
    account=q.audit.reconcile(raw,expected,request_started=None)
    output=root/('month='+row[0])/expected['task_id']
    j=identity(raw,output/'attempt.jsonl')
    private=expected['private_response']
    outcome=q.core.AttemptOutcome(True,None,False,True,200,{},b'x'*10).report()
    derived=None if private else dict(variable=expected['task_id'],strict_all_nonblank_two_column_precheck=True,
        source_adopted=False,historical_publication_proven=False,
        daily=[{'fictional_metadata_only':True} for _ in range(row[3])],
        service_rows=row[6 if expected['task_id']=='precipitation' else 9])
    desc=None if private else dict(complete=True,representation='decoded_http_entity',http_status=200,
        raw_bytes=10,raw_sha256='c'*64,gzip=identity(b'fiction',output/'native.response.gz'))
    data=dict(kind='nldas_monthly_public_native_capture_v1',accounting=account,core_outcome=outcome,retention=dict(native_bytes=0 if private else 7,
        header_bytes=0 if private else 7,derived_bytes=0,metadata_bytes=len(raw),files=1 if private else 3),
        journal=j,status='PASS_PRIVATE_ACCOUNTING' if private else 'PASS_PUBLIC_CAPTURE',native=desc,
        safe_headers=None if private else identity(b'fiction',output/'public.headers.json'),derived=derived,
        private_authentication_validated=private,acquisition_authorized=False,fitting_authorized=False,
        scientific_source_adopted=False,historical_publication_proven=False,live_acquisition_authorized=False,model_fits_started=0,
        error_category=None,partial_native_withheld_reason=None)
    return SimpleNamespace(journal_raw=raw,report=lambda:data)


def test_fictional333_month_fold_proves999_no_reset_without_native_qualification(tmp_path):
    publications=[]
    def publish(event,category):
        if category=='derived':path=tmp_path/('month='+event['calendar'][0])/'manifest.json'
        else:
            e=event['expected'];path=tmp_path/(e['attempt_id']+'.intent.json')
        raw=q.canonical(event);publications.append((category,len(raw)))
        return dict(identity=identity(raw,path),durable=True) # Explicit fictional publication, no files.
    c=q.Campaign(artifact_root=tmp_path,publish=publish,guard=lambda *a:True,
        selected_months=tuple(range(333)),fixed_control_bytes=0)
    while c.snapshot()['status']=='OPEN':c.step(lambda e,row:fictional_result(e,row,tmp_path))
    result=c.receipt()
    assert result['state']['status']=='OFFLINE_SELECTED_SCOPE_COMPLETE' and result['state']['attempts']==999
    assert result['state']['completed_months']==333 and len(result['month_manifests'])==333
    assert result['state']['costs']['body']==9990 and result['state']['costs']['header']==49950
    assert len(q.canonical(result))<=32768 and len(publications)==1332
    assert result['state']['full_prefix_native_history_qualified'] is False
    assert not list(tmp_path.iterdir())
