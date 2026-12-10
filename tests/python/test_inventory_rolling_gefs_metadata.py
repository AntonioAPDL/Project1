"""Finite metadata-only transport/accounting tests; fake sockets, no HTTP."""
from collections import Counter
from datetime import timedelta,datetime,timezone
import importlib.util
import io
import json
from pathlib import Path
import fcntl
import sys
import time
from types import SimpleNamespace
import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/inventory_rolling_gefs_metadata.py'
spec=importlib.util.spec_from_file_location('rolling_metadata_tests',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
URL='https://noaa-gefs-pds.s3.amazonaws.com/gefs.20200924/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f054'
STAMP='Thu, 24 Sep 2020 04:27:05 GMT'


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);return m.save(path,value)


def rawledger(*rows):return b''.join((json.dumps(r)+'\n').encode() for r in rows)


def budget(tmp_path,prior=None,spend=None,maximum=4):
    return m.Budget(tmp_path,prior or Counter(),spend or dict(attempts=0,body_bytes=0,header_bytes=0,attempt_keys=set()),
        lambda **kw:None,maximum,time.monotonic()+30)


def response(body=b'',status=200,**headers):
    values={'Content-Length':str(len(body)),'ETag':'"etag"','Last-Modified':STAMP,**headers}
    return (f'HTTP/1.1 {status} status\r\n'+''.join(f'{k}: {v}\r\n' for k,v in values.items())+'\r\n').encode()+body


def connection(raw,calls):
    class FakeSocket:
        def makefile(self,*a):return io.BytesIO(raw)
    class Connection:
        def __init__(self,*a,**k):calls.append(('new',a,k))
        def request(self,method,path,headers):self.method=method;calls.append((method,path,headers))
        def getresponse(self):
            result=self.response_class(FakeSocket(),method=self.method);result.begin();return result
        def close(self):calls.append(('close',))
    return Connection


def test_head_is_body_free_and_bounded(tmp_path):
    b=budget(tmp_path);calls=[];raw=response(b'not read',**{'Content-Length':'15262519'})
    value=m.request_once('HEAD',URL,b,connection(raw,calls))
    assert value['body']==b'' and value['metadata']['size']==15262519 and b.body==0
    assert b.new==1 and b.header==len(raw)-len(b'not read') and len([x for x in calls if x[0]=='new'])==1


def test_index_get_captures_exact_identity_and_only_index_body(tmp_path):
    b=budget(tmp_path);calls=[];body=b'index bytes\n'
    value=m.request_once('GET',URL+'.idx',b,connection(response(body),calls))
    assert value['body']==body and value['metadata']['size']==len(body)
    assert b.body==len(body) and b.uncertain_body==0


@pytest.mark.parametrize('method,url',[
    ('GET',URL),('HEAD',URL+'.idx'),('GET',URL+'.idx?alias=1'),('GET',URL.replace('https:','http:')+'.idx'),
    ('GET',URL.replace('noaa-gefs-pds.s3.amazonaws.com','foreign.test')+'.idx')])
def test_native_or_alias_requests_refused_before_wire(tmp_path,method,url):
    b=budget(tmp_path)
    with pytest.raises(m.Hold,match='Only exact public'):m.request_once(method,url,b,lambda *a,**k:pytest.fail('No connection'))
    assert b.new==0


@pytest.mark.parametrize('status,extra',[(503,{}),(429,{}),(200,{'Retry-After':'900'})])
def test_service_stop_leaves_error_body_unread_and_never_retries(tmp_path,status,extra):
    b=budget(tmp_path);calls=[]
    with pytest.raises(m.ServiceHold):m.request_once('GET',URL+'.idx',b,connection(response(b'error body',status,**extra),calls))
    assert b.body==0 and b.new==1 and len([x for x in calls if x[0]=='new'])==1
    assert json.loads(b.ledger.read_bytes().splitlines()[-1])['event']=='metadata_settled'


@pytest.mark.parametrize('extra,reason',[
    ({'Location':'https://foreign.test/'},'redirect'),({'Content-Encoding':'gzip'},'Encoded'),
    ({'Transfer-Encoding':'chunked'},'Encoded'),({'Content-Length':str(128*1024+1)},'128KiB'),
    ({'Content-Length':'bad'},'Content-Length'),({'ETag':''},'identity incomplete'),
])
def test_invalid_metadata_headers_refused_without_reading_body(tmp_path,extra,reason):
    b=budget(tmp_path)
    with pytest.raises(m.Hold,match=reason):m.request_once('GET',URL+'.idx',b,connection(response(b'data',**extra),[]))
    assert b.body==0


def test_redirect_status_never_followed(tmp_path):
    b=budget(tmp_path);calls=[]
    with pytest.raises(m.Hold,match='status/redirect'):m.request_once('HEAD',URL,b,connection(response(status=302),calls))
    assert b.new==1


def test_truncated_index_charges_remaining_declared_exposure(tmp_path):
    b=budget(tmp_path)
    with pytest.raises(m.Hold,match='Truncated'):m.request_once('GET',URL+'.idx',b,connection(response(b'abc',**{'Content-Length':'10'}),[]))
    assert b.body==10 and b.uncertain_body==7


def test_header_reader_stops_at_exact_per_response_cap(tmp_path):
    b=budget(tmp_path)
    with pytest.raises(m.Boundary,match='header exposure'):m.request_once('HEAD',URL,b,
        connection(response(**{'Huge':'a'*17000}),[]))
    assert b.header==16*1024 and b.body==0


def test_header_read_failure_is_conservatively_charged(tmp_path):
    class Broken:
        def readline(self,n):raise OSError('broken')
    b=budget(tmp_path);b.request_id='header';r=m.HeaderReader(Broken(),b)
    with pytest.raises(OSError):r.readline(4)
    assert b.header==b.uncertain_header==16*1024


def test_third_get_forbidden_and_head_method_not_alias(tmp_path):
    b=budget(tmp_path,Counter({m.exact('GET',URL+'.idx'):2}))
    with pytest.raises(m.Hold,match='third attempt'):b.before('GET',URL+'.idx')
    b.before('HEAD',URL);assert b.new==1


def test_new_run_cannot_retry_prior_inventory_request(tmp_path):
    spent=dict(attempts=1,body_bytes=0,header_bytes=0,attempt_keys={m.exact('GET',URL+'.idx')})
    b=budget(tmp_path,spend=spent)
    with pytest.raises(m.Hold,match='new run alias'):b.before('GET',URL+'.idx')
    assert b.new==0


def test_metadata_ceilings_accumulate_across_waves(tmp_path):
    spent=dict(attempts=1896,body_bytes=0,header_bytes=0,attempt_keys=set())
    b=budget(tmp_path,spend=spent)
    with pytest.raises(m.Boundary,match='attempt allowance'):b.before('HEAD',URL)
    spent['attempts']=1;spent['body_bytes']=m.LIMITS['body_bytes'];b=budget(tmp_path,spend=spent)
    with pytest.raises(m.Boundary,match='response/header allowance'):b.before('GET',URL+'.idx')


def test_ancestry_normalizes_old_task_requests_and_exact_ranges():
    rows=rawledger(dict(event='request',task=dict(url=URL,headers={'Range':'bytes=3-8'})),
        dict(event='request_started',method='HEAD',url=URL),dict(event='metadata_request',method='GET',url=URL+'.idx'))
    counts=m.request_events(rows)
    assert counts[m.exact('GET',URL,3,8)]==counts[m.exact('HEAD',URL)]==counts[m.exact('GET',URL+'.idx')]==1


def test_copied_prefix_spending_counted_once_without_deduping_independent_requests(tmp_path):
    root=rawledger(dict(event='request',url=URL,at_utc='a'))
    a=tmp_path/'a';a.write_bytes(root)
    b=tmp_path/'b';b.write_bytes(root+rawledger(dict(event='request',url=URL+'.idx',at_utc='b')))
    c=tmp_path/'c';c.write_bytes(rawledger(dict(event='request',url=URL,at_utc='different')))
    counts=m.ancestry_counts([dict(identity=m.identity(p),prefix=False) for p in (a,b,c)])
    assert counts[m.exact('GET',URL)]==2 and counts[m.exact('GET',URL+'.idx')]==1


def test_active_prefix_can_append_without_granting_new_allowance(tmp_path):
    p=tmp_path/'live';p.write_bytes(rawledger(dict(event='request',url=URL)));ref=m.identity(p)
    with p.open('ab') as h:h.write(rawledger(dict(event='request',url=URL+'.idx')))
    counts=m.ancestry_counts([dict(identity=ref,prefix=True)])
    assert counts[m.exact('GET',URL)]==1 and counts[m.exact('GET',URL+'.idx')]==0


def selector_rows(role='provider_mean'):
    marker='ENS=ens mean' if role=='provider_mean' else 'ENS=low-res ctl'
    return [dict(start=0,end=9,short_name='SOILW',description='54 hour fcst',raw='row:'+marker),
        dict(start=10,end=19,short_name='APCP',description='48-54 hour acc fcst',raw='row:'+marker)]


def test_existing_selector_is_reused_with_explicit_role_and_interval_checks():
    rows=selector_rows();selector=SimpleNamespace(selected_ranges=lambda *a:rows);item=dict(role='provider_mean',lead_hours=54)
    assert m.validate_ranges(selector,item,b'raw',dict(size=99))==rows
    rows[0]['description']='48 hour fcst'
    with pytest.raises(m.Hold,match='interval'):m.validate_ranges(selector,item,b'raw',dict(size=99))
    rows[0]['description']='54 hour fcst';rows[0]['raw']='row:ENS=low-res ctl'
    with pytest.raises(m.Hold,match='ensemble role'):m.validate_ranges(selector,item,b'raw',dict(size=99))


def boundary_fixture(tmp_path):
    rt=tmp_path/'parent';rt.mkdir();ledger=rt/'requests.jsonl';ledger.write_bytes(b'');ref=m.identity(ledger)
    (rt/'.worker.lock').touch();family=tmp_path/'family';family.mkdir();(family/'.owner.lock').touch()
    assessment=save(tmp_path/'assessment.json',dict(status='PASS',numerical_terminal_accepted=True,ledger_before=ref,ledger_after=ref,
        source_adopted=False,fitting_authorized=False))
    terminal=save(tmp_path/'completion.json',dict(kind='gefs_mean_terminal_audit_completion',status='PASS',numerical_terminal_accepted=True,assessment=assessment))
    resource=SimpleNamespace(observation=lambda a:dict(running=False),probe_owner=lambda *a:None)
    manifest=dict(runtime=str(rt),family_claim=dict(path=str(family/'claims_v2/claim.json')),
        sources=[dict(frozen=dict(path=str(rt/'sources/continue_gefs_mean_future.py')))])
    auth=dict(terminal_audit_completion=terminal,settled_parent_ledger=ref)
    return auth,manifest,dict(monitor={}),resource


def test_settled_partial_scope_pass_is_allowed_without_51_claim(tmp_path):
    auth,manifest,consumer,resource=boundary_fixture(tmp_path);m.settled_boundary(auth,manifest,consumer,resource)


def test_live_parent_prevents_metadata_acquisition(tmp_path):
    auth,manifest,consumer,resource=boundary_fixture(tmp_path);resource.observation=lambda a:dict(running=True)
    with pytest.raises(m.Hold,match='still running'):m.settled_boundary(auth,manifest,consumer,resource)


def test_missing_or_hold_parent_completion_cannot_launch(tmp_path):
    auth,manifest,consumer,resource=boundary_fixture(tmp_path)
    p=Path(auth['terminal_audit_completion']['path']);value=m.read(p);value['status']='HOLD';p.write_text(json.dumps(value))
    auth['terminal_audit_completion']=m.identity(p)
    with pytest.raises(m.Hold,match='audit PASS'):m.settled_boundary(auth,manifest,consumer,resource)


def test_parent_ledger_change_after_terminal_pass_refused(tmp_path):
    auth,manifest,consumer,resource=boundary_fixture(tmp_path)
    Path(auth['settled_parent_ledger']['path']).write_bytes(b'changed')
    with pytest.raises(m.Hold,match='changed'):m.settled_boundary(auth,manifest,consumer,resource)


def test_pilot_refuses_unexercised_or_failed_real_interfaces(tmp_path):
    ref=save(tmp_path/'receipt',dict(status='service_hold',error={'status':503}))
    with pytest.raises(m.Hold,match='pilot incomplete'):m.assess_pilot(ref,{})


def test_default_command_does_not_expose_http(monkeypatch,capsys):
    monkeypatch.setattr(m,'plan',lambda *a:dict(counts=dict(parents=960)))
    monkeypatch.setattr(m,'request_once',lambda *a:pytest.fail('No default network'))
    assert m.main([])==0
    assert json.loads(capsys.readouterr().out)['status']=='plan_only'


def execution_fixture(tmp_path,monkeypatch):
    auth,manifest,consumer,resource=boundary_fixture(tmp_path)
    resource.resource_report=lambda *a,**k:{}
    script=tmp_path/'resource.py';script.write_text('# bound fixture')
    selector=tmp_path/'selector.py';selector.write_text('# bound fixture')
    monkeypatch.setattr(m,'module',lambda path,name:resource if 'resources' in name else SimpleNamespace(selected_ranges=lambda item,*a:selector_rows(item['role'])))
    plan_ref=save(tmp_path/'plan.json',{})
    inventory=tmp_path/'new/inventory'
    items=[]
    for role,stem in [('provider_mean','geavg'),('control','gec00')]:
        url=URL.replace('geavg',stem);item=dict(source_key=url.split('.com/')[1],url=url,role=role,lead_hours=54)
        items.append(dict(task=item,parent=None,index_payload=None,native_cache_bytes=0))
    auth.update(inventory_root=str(inventory),output_root=str(inventory/'run=pilot_r01'),resource_auditor=m.identity(script),
        selector_source=m.identity(selector),historical_ledger_ancestry=[],prior_runs=[],maximum_new_attempts=4,maximum_seconds=60,
        task_keys=[x['task']['source_key'] for x in items],phase='pilot',source=m.identity(SOURCE),plan=plan_ref)
    auth['additional_preparation_roots']=[str(tmp_path/'new'),str(tmp_path/'another_stage')]
    def transport(method,url,b):
        body=b'index\n' if method=='GET' else b'';headers={'Content-Length':str(len(body) if method=='GET' else 100),'ETag':'"etag"','Last-Modified':STAMP}
        return m.request_once(method,url,b,connection(response(body,**headers),[]))
    return auth,dict(tasks=items),manifest,consumer,transport


def test_end_to_end_fake_pilot_validates_both_real_transport_paths(tmp_path,monkeypatch):
    auth,p,manifest,consumer,transport=execution_fixture(tmp_path,monkeypatch)
    result=m.execute(auth,p,manifest,consumer,transport)
    assert result['status']=='phase_complete' and result['network_attempts']==4 and result['completed_this_wave']==2
    assessment=m.read(result['pilot_assessment']['path'])
    assert assessment['status']=='PASS' and assessment['actual_methods']==['GET','HEAD']
    receipt=m.read(result['receipt']['path'])
    assert receipt['native_GRIB_GETs']==0 and receipt['historical_publication_proven'] is False
    for ref in receipt['parent_results'].values():
        value=m.read(ref['path'])
        assert value['parent_retrieval']['kind']=='current_HEAD' and value['index_retrieval']['metadata']['etag']=='"etag"'


def test_next_wave_reuses_pilot_without_reset_or_new_requests(tmp_path,monkeypatch):
    auth,p,manifest,consumer,transport=execution_fixture(tmp_path,monkeypatch)
    first=m.execute(auth,p,manifest,consumer,transport);receipt=m.read(first['receipt']['path'])
    auth['prior_runs']=[dict(receipt=first['receipt'],ledger=receipt['ledger'])]
    auth['output_root']=str(Path(auth['inventory_root'])/'run=inventory_r01');auth['phase']='inventory'
    result=m.execute(auth,p,manifest,consumer,lambda *a:pytest.fail('Cached complete parent must not request again'))
    new=m.read(result['receipt']['path'])
    assert new['new_attempts']==0 and new['cumulative_metadata_attempts']==4 and len(new['parent_results'])==2


def test_service_hold_stops_entire_pilot_without_assessment(tmp_path,monkeypatch):
    auth,p,manifest,consumer,transport=execution_fixture(tmp_path,monkeypatch);calls=[]
    def refused(method,url,b):
        calls.append(url);return m.request_once(method,url,b,connection(response(b'no',status=503),[]))
    result=m.execute(auth,p,manifest,consumer,refused)
    assert result['status']=='service_hold' and len(calls)==1 and result['pilot_assessment'] is None


def test_unbound_previous_run_ledger_cannot_be_ignored(tmp_path):
    root=tmp_path/'inventory';(root/'run=old').mkdir(parents=True);(root/'run=old/requests.jsonl').write_bytes(b'')
    with pytest.raises(m.Hold,match='Every previous inventory ledger'):m.load_prior(root,dict(prior_runs=[]))


def test_negative_old_metadata_charge_cannot_restore_budget(tmp_path):
    root=tmp_path/'inventory';run=root/'run=old';run.mkdir(parents=True)
    rows=rawledger(dict(event='metadata_request',request_id='1',method='GET',url=URL+'.idx',body_reservation=128*1024,header_reservation=16*1024),
        dict(event='metadata_body_charge',request_id='1',observed_bytes=-1,uncertain_bytes=0),dict(event='metadata_settled',request_id='1'))
    p=run/'requests.jsonl';p.write_bytes(rows);ref=m.identity(p)
    receipt=save(run/'receipt.json',dict(status='fatal',ledger=ref,plan={},**m.FLAGS))
    with pytest.raises(m.Hold,match='Invalid prior charge'):m.load_prior(root,dict(plan={},prior_runs=[dict(ledger=ref,receipt=receipt)]))


def test_parent_family_lock_stays_owned_during_each_metadata_request(tmp_path,monkeypatch):
    auth,p,manifest,consumer,transport=execution_fixture(tmp_path,monkeypatch)
    family=Path(manifest['family_claim']['path']).parent.parent
    def checked_transport(*args):
        with (family/'.owner.lock').open('r') as contender:
            with pytest.raises(BlockingIOError):fcntl.flock(contender,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (Path(manifest['runtime'])/'.worker.lock').open('r') as contender:
            with pytest.raises(BlockingIOError):fcntl.flock(contender,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return transport(*args)
    assert m.execute(auth,p,manifest,consumer,checked_transport)['status']=='phase_complete'
    with (family/'.owner.lock').open('r') as contender:fcntl.flock(contender,fcntl.LOCK_EX|fcntl.LOCK_NB)


def test_parent_family_race_refused_before_any_metadata_http(tmp_path,monkeypatch):
    auth,p,manifest,consumer,transport=execution_fixture(tmp_path,monkeypatch)
    family=Path(manifest['family_claim']['path']).parent.parent
    with (family/'.owner.lock').open('r') as other:
        fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(m.Hold,match='still owned'):m.execute(auth,p,manifest,consumer,
            lambda *a:pytest.fail('No HTTP after ownership race'))


def test_shared_guard_counts_all_explicit_old_and_new_preparation_roots(tmp_path,monkeypatch):
    auth,p,manifest,consumer,transport=execution_fixture(tmp_path,monkeypatch);observed=[]
    real_module=m.module
    def loader(path,name):
        obj=real_module(path,name)
        if 'resources' in name:
            obj.resource_report=lambda profile,*a,**k:observed.append(profile)
        return obj
    monkeypatch.setattr(m,'module',loader)
    m.execute(auth,p,manifest,consumer,transport)
    assert observed and all(row['additional_retention_roots']==auth['additional_preparation_roots']
        and row['additional_ancillary_roots']==auth['additional_preparation_roots'] for row in observed)


def test_header_deadline_refuses_next_read_without_acquisition(tmp_path):
    b=budget(tmp_path);b.deadline=time.monotonic()-1
    class NeverRead:
        def readline(self,n):pytest.fail('No header read after deadline')
    with pytest.raises(m.Boundary,match='header-read wall-time'):m.HeaderReader(NeverRead(),b).readline(100)
