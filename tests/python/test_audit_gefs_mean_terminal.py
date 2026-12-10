"""Offline accounting, terminal states, locks and bounded acceptance; no HTTP."""
import copy
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import socket
import sys
from types import SimpleNamespace
from datetime import timedelta
import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/audit_gefs_mean_terminal.py'
spec=importlib.util.spec_from_file_location('terminal_audit_tests',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value));return m.identity(path)


def ledger(*rows):return b''.join((json.dumps(row)+'\n').encode() for row in rows)


def request(rid='r',url='https://example.test/file',amount=10,start=0,end=9):
    return dict(event='request',request_id=rid,url=url,reserved_bytes=amount,byte_start=start,byte_end=end)


def charge(rid='r',amount=10):return dict(event='body_charge',request_id=rid,read_bytes=amount)

def settled(rid='r',event='request_complete'):return dict(event=event,request_id=rid)


def fixture(tmp_path):
    runtime=tmp_path/'old/future_mean';runtime.mkdir(parents=True)
    collector=runtime/'sources/continue_gefs_mean_future.py';collector.parent.mkdir();collector.write_text('# frozen collector\n')
    consumer_dir=tmp_path/'old/consumer';consumer_dir.mkdir()
    monitor=consumer_dir/'monitor_gefs_service_recovery.py';monitor.write_text('# frozen monitor\n')
    q=save(tmp_path/'old/q.json',dict(status='qualified'))
    consumer=save(consumer_dir/'authorization.json',dict(producer_qualification=q,monitor=m.identity(monitor),
        ancillary_roots=[],summary_roots=[]))
    manifest=save(runtime/'manifest.json',dict(producer_qualification=q,retention_roots=[str(tmp_path/'old')]))
    window='collect_r01';wa=save(runtime/'windows'/window/'authorization.json',dict(phase='collect',window_id=window,
        manifest=manifest,source=m.identity(collector)))
    requests=runtime/'requests.jsonl';requests.write_bytes(b'')
    clock=save(runtime/'execution_clock.json',dict(deadline_utc=(m.utc()+timedelta(hours=1)).isoformat()))
    original=tmp_path/'original_auditor.py';original.write_bytes(SOURCE.read_bytes())
    audit=tmp_path/'new';audit.mkdir()
    auth=dict(kind='gefs_mean_terminal_audit_authorization',schema_version=1,root_review_approved=True,
        auditor=m.identity(SOURCE),python_executable=sys.executable,runtime=str(runtime),manifest=manifest,
        collector=m.identity(collector),frozen_monitor=m.identity(monitor),consumer_authorization=consumer,
        producer_qualification=q,active_window_authorization=wa,execution_clock=clock,active_window_id=window,
        ledger_prefix_before_watch=m.identity(requests),source_bindings=[dict(original=m.identity(original),frozen=m.identity(SOURCE))],
        output_root=str(audit/'terminal_r01'),additional_retention_roots=[str(audit)],additional_ancillary_roots=[str(audit)],
        additional_summary_roots=[],wait_until_utc=(m.utc()+timedelta(hours=1)).isoformat(),
        audit_until_utc=(m.utc()+timedelta(hours=1,minutes=30)).isoformat(),replay_timeout_seconds=1800,
        maximum_output_bytes=16*1024**2,source_adopted=False,fitting_authorized=False,model_fits_started=0)
    path=audit/'authorization.json';save(path,auth);auth['_authorization_path']=str(path)
    return auth,path


def test_independent_counters_and_exact_attempt_identity():
    raw=ledger(request(),charge(),settled())
    value=m.reconcile_ledger(raw)
    assert value['counters']==dict(bytes=10,observed_bytes=10,uncertain_bytes=0,request_attempts=1,index_bytes=0)
    assert value['maximum_exact_attempts']==1 and not value['pending_requests']
    expected=m.hashlib.sha256(b'["https://example.test/file",0,9]\n').hexdigest()
    assert m.request_key('https://example.test/file',0,9)==expected


def test_settled_request_id_reuse_and_supplementary_response_are_legal():
    value=m.reconcile_ledger(ledger(request(),charge(),settled(),settled(event='response'),request(),charge(),settled(event='request_error')))
    assert value['counters']['bytes']==20 and value['maximum_exact_attempts']==2
    assert value['reused_settled_request_ids']==1 and len(value['repeated_exact_keys'])==1


def test_reusing_active_request_id_rejected():
    with pytest.raises(m.Hold,match='Duplicate active'):m.reconcile_ledger(ledger(request(),request()))


def test_third_exact_request_rejected_even_with_distinct_ids():
    rows=[]
    for rid in ('a','b','c'):rows.extend([request(rid),settled(rid,event='request_error')])
    with pytest.raises(m.Hold,match='cap exceeded'):m.reconcile_ledger(ledger(*rows))


@pytest.mark.parametrize('rows,reason',[
    ([charge()], 'Unbound'),
    ([request(),charge(amount=11)],'exceed reservation'),
    ([request(amount=11)],'differs from exact range'),
    ([request(start=-1)],'Invalid exact request range'),
    ([request(amount=True)],'Invalid request reservation'),
    ([request(url='https://example.test/file.idx',start=None,end=None,amount=128*1024+1)],'bounded index'),
    ([request(url='https://example.test/file',start=None,end=None)],'bounded index'),
])
def test_invalid_accounting_rows_rejected(rows,reason):
    with pytest.raises(m.Hold,match=reason):m.reconcile_ledger(ledger(*rows))


def test_index_and_partial_native_charges_use_observed_bytes():
    value=m.reconcile_ledger(ledger(request('a',url='https://example.test/file.idx',start=None,end=None,amount=100),
        charge('a',17),settled('a'),request('b'),charge('b',3),settled('b',event='request_error')))
    assert value['counters']['bytes']==20 and value['counters']['index_bytes']==17


def test_uncertain_and_interrupted_charges_do_not_disappear():
    value=m.reconcile_ledger(ledger(request(),charge(amount=2),
        dict(event='uncertain_body_bound_charge',request_id='r',charged_bytes=3),
        dict(event='interrupted_request_bound_charge',request_id='r',charged_bytes=5)))
    assert value['counters']['observed_bytes']==2 and value['counters']['uncertain_bytes']==8
    assert value['counters']['bytes']==10 and value['pending_requests']==0


def test_truncated_and_unsettled_ledgers_refused():
    with pytest.raises(m.Hold,match='Truncated'):m.reconcile_ledger(ledger(request())[:-1])
    with pytest.raises(m.Hold,match='Unsettled'):m.reconcile_ledger(ledger(request()))
    assert m.reconcile_ledger(ledger(request()),allow_pending=True)['pending_requests']==1


def test_body_lifetime_cap_includes_failed_attempts(monkeypatch):
    monkeypatch.setitem(m.CAPS,'body',9)
    with pytest.raises(m.Hold,match='cap exceeded'):m.reconcile_ledger(ledger(request(),charge(),settled(event='request_error')))


def test_metadata_events_never_create_charge():
    value=m.reconcile_ledger(ledger(dict(event='http503_response_evidence',body_bytes=888),dict(event='transport_recovery_decision')))
    assert value['counters']['bytes']==value['counters']['request_attempts']==0


def test_prefix_reference_allows_append_but_not_mutation(tmp_path):
    path=tmp_path/'ledger';path.write_bytes(b'abc');ref=m.identity(path);path.write_bytes(b'abc-more')
    assert m.checked(ref,prefix=True)==path
    with pytest.raises(m.Hold,match='changed'):m.checked(ref)
    path.write_bytes(b'xxx-more')
    with pytest.raises(m.Hold,match='changed'):m.checked(ref,prefix=True)


def test_network_calls_refused_without_contacting_host():
    old=socket.getaddrinfo
    with m.no_network():
        with pytest.raises(RuntimeError,match='forbids network'):socket.getaddrinfo('example.test',443)
        with pytest.raises(RuntimeError,match='forbids network'):socket.create_connection(('example.test',443))
    assert socket.getaddrinfo is old


def test_valid_root_binding_and_original_deadline(tmp_path):
    auth,path=fixture(tmp_path);assert m.validate_authorization(path)['runtime']==auth['runtime']


@pytest.mark.parametrize('key,value,reason',[
    ('active_window_id','../other','window identity'),
    ('source_adopted',True,'cannot authorize'),
    ('maximum_output_bytes',16*1024**2+1,'bounded finalization'),
    ('replay_timeout_seconds',1801,'bounded finalization'),
    ('wait_until_utc','2099-01-01T00:00:00+00:00','bounded finalization'),
    ('source_bindings',[],'source closure'),
])
def test_authorization_refuses_unbounded_or_unbound_variants(tmp_path,key,value,reason):
    auth,path=fixture(tmp_path);auth[key]=value;save(path,{k:v for k,v in auth.items() if not k.startswith('_')})
    with pytest.raises(m.Hold,match=reason):m.validate_authorization(path)


def test_output_cannot_escape_new_counted_roots(tmp_path):
    auth,path=fixture(tmp_path);auth['output_root']=str(tmp_path/'outside');save(path,auth)
    with pytest.raises(m.Hold,match='count in shared'):m.validate_authorization(path)


def test_monitor_binding_must_match_actual_consumer(tmp_path):
    auth,path=fixture(tmp_path);p=tmp_path/'other.py';p.write_text('other');auth['frozen_monitor']=m.identity(p);save(path,auth)
    with pytest.raises(m.Hold,match='consumer monitor'):m.validate_authorization(path)


def test_owner_probe_refuses_live_lock_then_releases_for_frozen_replay(tmp_path):
    family=tmp_path/'family';family.mkdir();(family/'.owner.lock').touch()
    runtime=tmp_path/'runtime';runtime.mkdir();(runtime/'.worker.lock').touch()
    manifest=dict(family_claim=dict(path=str(family/'claims_v2/claim.json')))
    auth=dict(runtime=str(runtime))
    with (family/'.owner.lock').open('r') as held:
        fcntl.flock(held,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(m.Hold,match='still owned'):m.probe_owner(auth,manifest)
    m.probe_owner(auth,manifest)
    with (family/'.owner.lock').open('r') as available:fcntl.flock(available,fcntl.LOCK_EX|fcntl.LOCK_NB)


def test_process_identity_rejects_reused_pid_without_reporting_command():
    value=m.process_record(os.getpid(),'/not-the-live-program')
    assert value['alive'] is False and value['pid_reused'] is True and 'cmdline' not in value
    actual=(Path('/proc')/str(os.getpid())/'cmdline').read_bytes().split(b'\0')[0].decode()
    assert m.process_record(os.getpid(),actual)['alive'] is True


def terminal_fixture(tmp_path,state='checkpoint'):
    auth,path=fixture(tmp_path);runtime=Path(auth['runtime']);window=runtime/'windows'/auth['active_window_id']
    value=dict(status=state,phase='collect',window_id=auth['active_window_id'],authorization=auth['active_window_authorization'],
        manifest=auth['manifest'],ledger_prefix=m.identity(runtime/'requests.jsonl'),counters=m.reconcile_ledger(b'')['counters'],
        pending_requests=0,active_reservations=0,source_adopted=False,fitting_authorized=False,model_fits_started=0,
        completed_origins={},held_origins={},registered_scope_complete=False)
    receipt=save(window/'receipt.json',value)
    monitor=dict(status=state,window_receipt=receipt,manifest=auth['manifest'],phase='collect',window_id=auth['active_window_id'],
        child_exit_code=2 if state=='fatal' else 0,source_adopted=False,fitting_authorized=False,model_fits_started=0,
        automatic_restarts=0,network_requests_made_by_monitor=0)
    save(window/'monitor/receipt.json',monitor)
    return auth,value,window


def test_startup_failure_missing_core_receipt_is_safe_hold(tmp_path):
    auth,_=fixture(tmp_path)
    with pytest.raises(m.Hold,match='Missing core terminal receipt'):
        m.terminal_receipts(auth,auth['manifest'],auth['ledger_prefix_before_watch'],{})


def test_checkpoint_allows_open_generation_with_exact_stopped_receipts(tmp_path):
    auth,value,_=terminal_fixture(tmp_path)
    result=m.terminal_receipts(auth,auth['manifest'],value['ledger_prefix'],value['counters'])
    assert result['state']=='checkpoint' and 'generation' not in result


def test_noncheckpoint_requires_closed_generation(tmp_path):
    auth,value,_=terminal_fixture(tmp_path,'finished_with_holds')
    with pytest.raises(m.Hold,match='closed-generation receipt'):
        m.terminal_receipts(auth,auth['manifest'],value['ledger_prefix'],value['counters'])


def test_closed_partial_generation_and_window_must_agree(tmp_path):
    auth,value,window=terminal_fixture(tmp_path,'finished_with_holds');runtime=Path(auth['runtime'])
    generation=dict(value,kind='generation',closed=True,ledger=value['ledger_prefix'],completed_origins=[])
    ref=save(runtime/'campaign_receipt.json',generation);save(runtime/'GENERATION_CLOSED.json',dict(receipt=ref))
    assert m.terminal_receipts(auth,auth['manifest'],value['ledger_prefix'],value['counters'])['state']=='finished_with_holds'
    generation['held_origins']={'different':'failure'};ref=save(runtime/'campaign_receipt.json',generation)
    save(runtime/'GENERATION_CLOSED.json',dict(receipt=ref))
    with pytest.raises(m.Hold,match='generation scopes differ'):
        m.terminal_receipts(auth,auth['manifest'],value['ledger_prefix'],value['counters'])


def origin_reference(tmp_path,origin,*,name=None,status='complete'):
    return save(tmp_path/(name or origin)/'completion.json',dict(origin=origin,status=status))


def test_inherited_insertion_order_and_sorted_json_have_identical_scope(tmp_path):
    refs={day:origin_reference(tmp_path,day) for day in ('2021-01-23','2021-10-05','2021-02-07')}
    window=json.loads(json.dumps(refs,sort_keys=True));generation=list(refs.values())
    result=m.completed_origin_scope_proof(window,generation)
    assert result['origin_count']==3 and result['serialized_order_differed'] is True
    assert result['numerical_validation_performed'] is False
    assert result['origins']==sorted(refs)
    assert result['identity_map_sha256']==m.completed_origin_scope_proof(window,list(reversed(generation)))['identity_map_sha256']


def test_empty_partial_scope_is_not_full_registered_scope():
    proof=m.completed_origin_scope_proof({},[])
    assert proof['origin_count']==0 and proof['numerical_validation_performed'] is False


@pytest.mark.parametrize('window,generation',[(None,[]),({},{}),([],[])])
def test_completion_scope_containers_are_typed(window,generation):
    with pytest.raises(m.Hold,match='map and generation'):m.completed_origin_scope_proof(window,generation)


def test_duplicate_generation_origin_is_not_hidden_by_set_equality(tmp_path):
    ref=origin_reference(tmp_path,'2021-01-23')
    with pytest.raises(m.Hold,match='duplicates'):m.completed_origin_scope_proof({'2021-01-23':ref},[ref,ref])


def test_two_distinct_references_for_one_origin_remain_duplicates(tmp_path):
    a=origin_reference(tmp_path,'2021-01-23',name='one');b=origin_reference(tmp_path,'2021-01-23',name='two')
    with pytest.raises(m.Hold,match='duplicates'):m.completed_origin_scope_proof({'2021-01-23':a},[a,b])


def test_reference_relocation_does_not_count_as_identical_lineage(tmp_path):
    a=origin_reference(tmp_path,'2021-01-23',name='one');b=origin_reference(tmp_path,'2021-01-23',name='two')
    assert a['sha256']==b['sha256']
    with pytest.raises(m.Hold,match='identities differ'):m.completed_origin_scope_proof({'2021-01-23':a},[b])


@pytest.mark.parametrize('missing_side',['window','generation'])
def test_missing_or_added_origin_rejected(tmp_path,missing_side):
    a=origin_reference(tmp_path,'2021-01-23');b=origin_reference(tmp_path,'2021-02-07')
    window={'2021-01-23':a,'2021-02-07':b};generation=[a,b]
    if missing_side=='window':window.pop('2021-02-07')
    else:generation.pop()
    with pytest.raises(m.Hold,match='identities differ'):m.completed_origin_scope_proof(window,generation)


def test_mislabelled_window_origin_rejected(tmp_path):
    ref=origin_reference(tmp_path,'2021-01-23')
    with pytest.raises(m.Hold,match='key and referenced'):m.completed_origin_scope_proof({'2021-02-07':ref},[ref])


@pytest.mark.parametrize('origin,status',[('bad','complete'),('2021-02-30','complete'),('2021-01-23','partial')])
def test_referenced_completion_must_identify_actual_complete_origin(tmp_path,origin,status):
    ref=origin_reference(tmp_path,origin,status=status)
    with pytest.raises(m.Hold,match='identity missing|date invalid'):
        m.completed_origin_scope_proof({origin:ref},[ref])


def test_changed_completion_content_rejected(tmp_path):
    ref=origin_reference(tmp_path,'2021-01-23');Path(ref['path']).write_text('{}')
    with pytest.raises(m.Hold,match='changed'):m.completed_origin_scope_proof({'2021-01-23':ref},[ref])


def test_terminal_closed_generation_accepts_reordering_but_retains_other_checks(tmp_path):
    auth,value,_=terminal_fixture(tmp_path,'finished_with_holds');runtime=Path(auth['runtime'])
    refs={day:origin_reference(tmp_path,day) for day in ('2021-01-23','2021-10-05','2021-02-07')}
    value['completed_origins']=json.loads(json.dumps(refs,sort_keys=True))
    window=runtime/'windows'/auth['active_window_id'];receipt=save(window/'receipt.json',value)
    monitor=m.read(window/'monitor/receipt.json');monitor['window_receipt']=receipt
    save(window/'monitor/receipt.json',monitor)
    generation=dict(value,kind='generation',closed=True,ledger=value['ledger_prefix'],completed_origins=list(refs.values()))
    ref=save(runtime/'campaign_receipt.json',generation);save(runtime/'GENERATION_CLOSED.json',dict(receipt=ref))
    actual=m.terminal_receipts(auth,auth['manifest'],value['ledger_prefix'],value['counters'])
    assert actual['completion_scope_proof']['serialized_order_differed']


def test_monitor_exit_code_must_match_typed_state(tmp_path):
    auth,value,window=terminal_fixture(tmp_path);record=m.read(window/'monitor/receipt.json');record['child_exit_code']=2
    save(window/'monitor/receipt.json',record)
    with pytest.raises(m.Hold,match='settled monitor receipt'):
        m.terminal_receipts(auth,auth['manifest'],value['ledger_prefix'],value['counters'])


def test_actual_frozen_replay_api_is_used_not_private_math(tmp_path,monkeypatch):
    auth,_=fixture(tmp_path);calls=[]
    core=SimpleNamespace(Context=lambda runtime:('actual-context',runtime),
        replay=lambda context:calls.append(context) or dict(status='passed',network_requests=0,model_fits_started=0))
    monkeypatch.setattr(m,'module_from_file',lambda path,name:core)
    assert m.replay_child(auth)['status']=='passed' and calls==[('actual-context',auth['runtime'])]


def test_50_complete_plus_one_hold_stays_partial_and_checks_existing_consumer(tmp_path):
    dates=[f'origin_{i:02d}' for i in range(51)];actual={};outputs={};calls=[]
    for origin in dates[:50]:
        producer=dict(path='/actual/producer',sha256='actual',bytes=7)
        ref=save(tmp_path/origin/'completion.json',dict(mean_control_parents=224,native_fields=448,daily_rows=28,
            producer_source=producer,manifest=dict(path='/actual/manifest',sha256='actual',bytes=9)))
        actual[origin]=ref;outputs[origin]=save(tmp_path/origin/'validation.json',dict(weather_summary=dict(path='/actual/summary',bytes=2,sha256='sum')))
    consumer=save(tmp_path/'consumer.json',{})
    monitor=SimpleNamespace(source_environment=lambda x:calls.append('source'),complete_assets=lambda t,c:calls.append('assets') or outputs)
    core=SimpleNamespace(Context=lambda x:x,origin_refs=lambda ctx,manifest:actual)
    terminal=dict(completed_origins=actual,held_origins={dates[-1]:'exhausted_lifetime_request'},registered_scope_complete=False)
    result=m.compact_proof(core,monitor,dict(runtime='/actual/runtime',consumer_authorization=consumer),
        dict(tasks=[dict(origin=x) for x in dates]),terminal)
    assert result['complete_origins']==50 and result['registered_scope_complete'] is False and result['incomplete_origins']==[dates[-1]]
    assert calls==['source','assets']
    terminal['registered_scope_complete']=True
    with pytest.raises(m.Hold,match='cannot become51'):m.compact_proof(core,monitor,
        dict(runtime='/actual/runtime',consumer_authorization=consumer),dict(tasks=[dict(origin=x) for x in dates]),terminal)
    terminal['registered_scope_complete']=False;terminal['held_origins']={dates[0]:'false hold'}
    with pytest.raises(m.Hold,match='scopes contradict'):m.compact_proof(core,monitor,
        dict(runtime='/actual/runtime',consumer_authorization=consumer),dict(tasks=[dict(origin=x) for x in dates]),terminal)


def test_postwrite_resource_failure_prevents_pass_commit(tmp_path,monkeypatch):
    auth,_=fixture(tmp_path);output=Path(auth['output_root']);output.mkdir();calls=[]
    def resource(*args,**kwargs):
        calls.append('check')
        assert not (output/'completion.json').exists()
        if len(calls)==5:raise m.Hold('post-sentinel cap reached')
        return dict(bytes=1)
    monkeypatch.setattr(m,'resource_report',resource)
    result=m.final_artifacts(auth,output,{},dict(status='PASS',numerical_terminal_accepted=True,registered_scope_complete=False))
    assert result['status']=='HOLD' and m.read(output/'completion.json')['status']=='HOLD'
    assert m.read(output/'assessment_candidate.json')['status']=='DRAFT' and (output/'resource_failure.json').exists()


def test_success_commits_only_after_receipts_and_guards(tmp_path,monkeypatch):
    auth,_=fixture(tmp_path);output=Path(auth['output_root']);output.mkdir();calls=[]
    def resource(*a,**k):
        calls.append('check');assert not (output/'completion.json').exists()
        if len(calls)==5:assert m.read(output/'completion.pending.json')['status']=='PASS'
        return dict(bytes=1)
    monkeypatch.setattr(m,'resource_report',resource)
    result=m.final_artifacts(auth,output,{},dict(status='PASS',numerical_terminal_accepted=True,registered_scope_complete=False))
    assert result['status']=='PASS' and result['completion']==m.identity(output/'completion.json')
    assert len(calls)==5 and m.read(output/'assessment_candidate.json')['numerical_terminal_accepted'] is False
    assert not (output/'resource_failure.json').exists()
    assert not (output/'completion.pending.json').exists()


def test_shared_resources_include_new_audit_root_after_write(tmp_path,monkeypatch):
    auth,_=fixture(tmp_path);output=Path(auth['output_root']);output.mkdir();(output/'receipt').write_bytes(b'x'*20)
    manifest=m.read(auth['manifest']['path']);consumer=m.read(auth['consumer_authorization']['path'])
    monkeypatch.setattr(m.shutil,'disk_usage',lambda path:SimpleNamespace(free=m.CAPS['free']+1024**2))
    value=m.resource_report(auth,manifest,consumer)
    assert value['ancillary']['logical_bytes']>=20 and value['candidate']['logical_bytes']>=value['ancillary']['logical_bytes']
    monkeypatch.setitem(m.CAPS,'ancillary',1)
    with pytest.raises(m.Hold,match='ancillary64MiB'):m.resource_report(auth,manifest,consumer)


def test_running_watcher_never_starts_replay_or_stops_existing_process(tmp_path,monkeypatch):
    auth,_=fixture(tmp_path);monkeypatch.setattr(m,'observation',lambda a:dict(running=True,processes=[]))
    monkeypatch.setattr(m,'resource_report',lambda *a,**k:{})
    monkeypatch.setattr(m,'assess',lambda *a:pytest.fail('No replay/assessment while active'))
    result=m.execute(auth,watch=False)
    assert result['status']=='HOLD' and not (Path(auth['output_root'])/'actual_frozen_replay.json').exists()
    assert m.read(Path(auth['output_root'])/'waiting_disposition.json')['model_fits_started']==0


def test_stopped_but_family_owned_waits_and_does_not_replay(tmp_path,monkeypatch):
    auth,_=fixture(tmp_path);monkeypatch.setattr(m,'observation',lambda a:dict(running=False,processes=[]))
    monkeypatch.setattr(m,'resource_report',lambda *a,**k:{})
    monkeypatch.setattr(m,'probe_owner',lambda *a:(_ for _ in ()).throw(m.Hold('family busy')))
    monkeypatch.setattr(m,'assess',lambda *a:pytest.fail('No replay while family lock held'))
    assert m.execute(auth,watch=False)['status']=='HOLD'


def test_default_plan_does_not_launch_any_subprocess(monkeypatch,capsys):
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**k:pytest.fail('No default subprocess'))
    assert m.main([])==0
    assert json.loads(capsys.readouterr().out)['status']=='plan_only'


def test_missing_conversion_remains_visible_in_retained_failure_inventory(tmp_path):
    auth,_=fixture(tmp_path);runtime=Path(auth['runtime'])
    origins=[f'origin_{i:02d}' for i in range(51)]
    manifest=dict(tasks=[dict(origin=x) for x in origins])
    producer=save(tmp_path/'producer.json',{});daily=save(tmp_path/'daily.json',{});native=save(tmp_path/'native.json',{})
    save(runtime/('origin='+origins[0])/'completion.json',dict(origin=origins[0],status='complete',
        producer_source=producer,manifest=auth['manifest'],daily_means=daily,native_provenance=native))
    value=m.retained_diagnostics(auth,manifest)
    assert value['encountered_origins']==1 and value['origins'][0]['completion']
    assert value['origins'][0]['errors'] and value['numerical_acceptance'] is False


def test_fatal_missing_receipt_assessment_preserves_diagnostics_without_replay(tmp_path,monkeypatch):
    auth,_=fixture(tmp_path);output=Path(auth['output_root']);output.mkdir();marker=dict(integrity_only=True,encountered_origins=4)
    monkeypatch.setattr(m,'retained_diagnostics',lambda *a:marker)
    monkeypatch.setattr(m,'observation',lambda *a:dict(running=False))
    monkeypatch.setattr(m,'probe_owner',lambda *a:None)
    monkeypatch.setattr(m,'ancestry_proof',lambda *a:[])
    counts=m.reconcile_ledger(b'')['counters']
    original=SimpleNamespace(Budget=lambda *a,**k:SimpleNamespace(pending={},reservations={}),Storage=lambda *a:None)
    core=SimpleNamespace(Context=lambda x:SimpleNamespace(runtime=x),verify=lambda *a,**k:None,
        future=SimpleNamespace(original=original,counters=lambda budget:counts),LIMITS={})
    monkeypatch.setattr(m,'module_from_file',lambda *a:core)
    monkeypatch.setattr(m,'run_replay',lambda *a:pytest.fail('No replay on missing terminal receipt'))
    monkeypatch.setattr(m,'resource_report',lambda *a,**k:{})
    result=m.assess(auth,output)
    assessment=m.read(output/'assessment.json')
    assert result['status']=='HOLD' and assessment['retained_diagnostics']==marker
    assert 'Missing core terminal receipt' in assessment['reason']['message']


def test_expired_finalization_cannot_launch_frozen_replay(tmp_path,monkeypatch):
    auth,_=fixture(tmp_path);auth['audit_until_utc']='2000-01-01T00:00:00+00:00'
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**k:pytest.fail('No child after deadline'))
    with pytest.raises(m.Hold,match='finalization deadline'):m.run_replay(auth,Path(auth['output_root']))


@pytest.mark.parametrize('row',[
    dict(event='mystery_charge',charged_bytes=1),
    dict(event='http503_retry_decision',charged_bytes=1),
    dict(event='transport_recovery_decision',read_bytes=1),
    dict(event='unknown_metadata'),
])
def test_unknown_charge_and_metadata_forms_are_refused(row):
    with pytest.raises(m.Hold,match='Unknown'):m.reconcile_ledger(ledger(row))


def test_supplementary_legacy_response_read_bytes_does_not_charge_twice():
    value=m.reconcile_ledger(ledger(request(),charge(),settled(),dict(event='response',request_id='r',read_bytes=10)))
    assert value['counters']['bytes']==10


def test_waiting_resource_checks_repeat_and_stop_watcher_with_hold_only(tmp_path,monkeypatch):
    auth,_=fixture(tmp_path);calls=[]
    def resources(*a,**k):
        calls.append('guard')
        if len(calls)==3:raise m.Hold('shared ancillary cap reached')
        return {}
    monkeypatch.setattr(m,'resource_report',resources)
    monkeypatch.setattr(m,'observation',lambda a:dict(running=True,processes=[]))
    monkeypatch.setattr(m,'assess',lambda *a:pytest.fail('No acquisition, stop or replay after resource refusal'))
    result=m.execute(auth,watch=True)
    assert result['status']=='HOLD' and len(calls)==3
    value=m.read(Path(auth['output_root'])/'completion.json')
    assert value['numerical_terminal_accepted'] is False and 'resource guard failed' in value['reason']


def test_unrelated_filesystem_cannot_supply_joint_free_space(tmp_path,monkeypatch):
    auth,_=fixture(tmp_path);foreign=Path('/dev/shm')
    if not foreign.exists() or foreign.stat().st_dev==Path(auth['runtime']).stat().st_dev:
        pytest.skip('An independent local filesystem is unavailable')
    auth['additional_summary_roots']=[str(foreign)]
    monkeypatch.setattr(m.shutil,'disk_usage',lambda *a:pytest.fail('Must refuse foreign-device evidence before free-space lookup'))
    with pytest.raises(m.Hold,match='same|share the runtime filesystem'):
        m.resource_report(auth,m.read(auth['manifest']['path']),m.read(auth['consumer_authorization']['path']))
