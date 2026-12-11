"""Read-only observer fixtures: no HTTP, process signalling or real job writes."""
from datetime import date, timedelta
import importlib.util
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/observe_existing_input_jobs.py'
spec=importlib.util.spec_from_file_location('finite_existing_observer_tests',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value)+'\n');return m.identity(path)


def test_proc_reader_is_read_only_and_identity_bound(monkeypatch):
    monkeypatch.setattr(os,'kill',lambda *_:pytest.fail('No signals, including kill0'))
    actual=m.process_record(os.getpid())
    assert actual['alive'] and actual['exists'] and actual['start_ticks']>0
    expected=dict(pid=os.getpid(),start_ticks=actual['start_ticks'],argv=actual['argv'],source=actual['argv'][0])
    assert m.owned_process(expected)['alive']
    expected['start_ticks']+=1
    with pytest.raises(ValueError,match='reused'):m.owned_process(expected)


@pytest.mark.parametrize('mutate',[lambda x:x.update(argv=['unrelated']),lambda x:x.update(start_ticks=2)])
def test_process_command_and_start_time_cannot_change(monkeypatch,mutate):
    actual=dict(pid=11,exists=True,alive=True,start_ticks=1,argv=['python','owned.py'])
    expected=dict(pid=11,start_ticks=1,argv=['python','owned.py'],source='owned.py')
    mutate(actual);monkeypatch.setattr(m,'process_record',lambda _:actual)
    with pytest.raises(ValueError):m.owned_process(expected)


def test_clock_stops_even_with_live_existing_jobs():
    live=dict(processes={k:dict(alive=True)for k in ('collector','collector_child','waiter')})
    assert m.disposition(m.REVIEW-timedelta(seconds=1),live,None,False)=='WAIT_EXISTING_JOBS'
    assert m.disposition(m.REVIEW,live,None,False)=='HOLD_OBSERVER_REVIEW_BOUND'
    assert m.disposition(m.EXPIRY,live,None,False)=='HOLD_OBSERVER_REVIEW_BOUND'


def test_terminal_then_waiter_receipt_precedence_without_new_child():
    live=dict(processes={k:dict(alive=False)for k in ('collector','collector_child','waiter')})
    at=m.REVIEW-timedelta(hours=1)
    assert m.disposition(at,live,None,True)=='AUDIT_TERMINAL'
    assert m.disposition(at,live,dict(status='PASS'),True)=='AUDIT_FOLLOWON'
    assert m.disposition(at,live,dict(status='PASS'),False)=='HOLD_WAITER_STOPPED_WITHOUT_RECEIPT'


def terminal_fixture():
    binding=dict(path='/synthetic',bytes=1,sha256='a'*64)
    f=dict(kind='gefs_partial_index_controller',status='inventory_complete_with_quarantine',completed_phases=['indices'],
        child_return_code=0,source_binding=binding,native_authorized=False,model_fits_started=0,
        source_recipe_adopted=False,complete_index_release_authorized=False)
    p=dict(kind='gefs_quarantined_index_invocation_receipt',status='PHASE_COMPLETED',qualified=True,error=None,
        source_binding=binding,native_authorized=False,model_fits_started=0,source_recipe_adopted=False)
    return f,p,binding


def test_exact_index_only_terminal_headers():m.terminal_headers(*terminal_fixture())


@pytest.mark.parametrize('key,value',[('status','complete'),('completed_phases',['indices','native']),
    ('child_return_code',2),('native_authorized',True),('complete_index_release_authorized',True)])
def test_terminal_does_not_promote_quarantine_or_permissions(key,value):
    f,p,b=terminal_fixture();f[key]=value
    with pytest.raises(ValueError):m.terminal_headers(f,p,b)


def test_phase_source_and_error_bindings_are_required():
    f,p,b=terminal_fixture();p['source_binding']=dict(b,sha256='b'*64)
    with pytest.raises(ValueError):m.terminal_headers(f,p,b)
    f,p,b=terminal_fixture();p['error']='failure'
    with pytest.raises(ValueError):m.terminal_headers(f,p,b)


def test_legacy_ledger_preserves_uncertainty_and_index_charges(tmp_path):
    events=[dict(event='request',request_id='r',reserved_bytes=10,url='https://example.invalid/a.idx'),
        dict(event='body_charge',request_id='r',read_bytes=4),
        dict(event='uncertain_body_bound_charge',request_id='r',charged_bytes=6),
        dict(event='request_error',request_id='r')]
    path=tmp_path/'ledger';path.write_text(''.join(json.dumps(x)+'\n'for x in events))
    totals,keys=m.legacy_ledger(path)
    assert totals==dict(bytes=10,observed_bytes=4,uncertain_bytes=6,index_bytes=10,request_attempts=1)
    assert max(keys.values())==1


@pytest.mark.parametrize('events',[
    [dict(event='request',request_id='r',reserved_bytes=1,url='u')],
    [dict(event='body_charge',request_id='r',read_bytes=1)],
    [dict(event='request',request_id='r',reserved_bytes=1,url='u'),dict(event='body_charge',request_id='r',read_bytes=2)],
    [dict(event='unreviewed_accounting',request_id='r')]])
def test_legacy_unknown_pending_and_excessive_accounting_refuses(tmp_path,events):
    p=tmp_path/'ledger';p.write_text(''.join(json.dumps(x)+'\n'for x in events))
    with pytest.raises(ValueError):m.legacy_ledger(p)


def test_ledger_review_bound_interrupts_without_changing_input(tmp_path,monkeypatch):
    p=tmp_path/'ledger';p.write_text('{"event":"unreviewed"}\n');before=p.read_bytes()
    monkeypatch.setattr(m,'now',lambda:m.REVIEW)
    with pytest.raises(ValueError,match='review bound'):m.legacy_ledger(p,deadline=m.REVIEW)
    assert p.read_bytes()==before


@pytest.fixture
def sample(tmp_path,monkeypatch):
    waiter=tmp_path/'waiter';metadata=tmp_path/'metadata'
    monkeypatch.setattr(m,'WAITER',waiter);monkeypatch.setattr(m,'METADATA',metadata)
    worker=put(tmp_path/'worker.json',dict(unit_fixture=True))
    task=dict(source_key='candidate',role='provider_mean',lead_hours=54)
    plan=put(tmp_path/'plan.json',dict(tasks=[dict(task=task)]))
    profile=dict(waiter_authority=put(tmp_path/'waiter.auth',dict(unit_fixture=True,review_utc=m.REVIEW.isoformat(),
        until_utc=m.EXPIRY.isoformat(),metadata_maximum_parents=9,metadata_maximum_new_attempts=18)),worker_source=worker,metadata_plan=plan)
    run=metadata/'run=overnight_pilot_r01';run.mkdir(parents=True)
    raw=b'1:0:d=2020092400:SOILW:0-0.1 m below ground:54 hour fcst:ENS=ens mean\n2:5:d=2020092400:APCP:surface:48-54 hour acc fcst:ENS=ens mean\n'
    (run/'index.idx').write_bytes(raw)
    ranges=[dict(short_name=variable,start=start,end=end,raw=line,description=description)
        for variable,start,end,line,description in [('SOILW',0,4,raw.decode().splitlines()[0],'54 hour fcst'),
            ('APCP',5,9,raw.decode().splitlines()[1],'48-54 hour acc fcst')]]
    parent=put(run/'parent.json',dict(source_key='candidate',task=task,index_payload=m.identity(run/'index.idx'),
        parent=dict(size=10),ranges=ranges,selected_native_bytes=10))
    events=[]
    for i,method in enumerate(('HEAD','GET')):
        key=str(i);url='https://noaa-gefs-pds.s3.amazonaws.com/parent'+('.idx'if method=='GET'else'')
        events += [dict(event='metadata_request',request_id=key,method=method,url=url,
            body_reservation=131072 if method=='GET'else 0,header_reservation=16384),
            dict(event='metadata_response',request_id=key,status=200,headers=dict(Location=None,**{'Retry-After':None})),
            dict(event='metadata_header_charge',request_id=key,observed_bytes=2,uncertain_bytes=0)]
        if method=='GET':events.append(dict(event='metadata_body_charge',request_id=key,observed_bytes=len(raw),uncertain_bytes=0))
        events.append(dict(event='metadata_settled',request_id=key))
    ledger=run/'requests.jsonl';ledger.write_text(''.join(json.dumps(e)+'\n'for e in events))
    r=dict(kind='rolling_gefs_metadata_inventory_receipt',registered_parents=960,new_attempts=2,
        body_bytes=len(raw),header_bytes=4,uncertain_body_bytes=0,uncertain_header_bytes=0,
        source=worker,plan=plan,parent_results=dict(candidate=parent),status='phase_complete',error=None,
        ledger=m.identity(ledger),source_adopted=False,input_release_promoted=False,fitting_authorized=False,
        native_download_authorized=False,controller_mutated=False,model_fits_started=0,native_GRIB_GETs=0)
    receipt=put(run/'receipt.json',r)
    assessment=put(run/'pilot_assessment.json',dict(kind='rolling_gefs_metadata_pilot_assessment',status='PASS',receipt=receipt,actual_methods=['GET','HEAD']))
    put(waiter/'metadata_handoff_r01/pilot.authorization.json',dict(kind='rolling_gefs_metadata_authorization',
        root_review_approved=True,phase='pilot',source=worker,plan=plan,output_root=str(run),
        maximum_new_attempts=2,maximum_seconds=120,task_keys=['candidate']))
    summary=put(waiter/'metadata_handoff_r01/receipt.json',dict(status='PILOT_PASS_COSTED_REMAINDER_HELD',
        pilot_receipt=receipt,pilot_assessment=assessment,parents_completed=1,registered_parents=960,full_historical_metadata_complete=False))
    final=put(waiter/'receipt.json',dict(authority=profile['waiter_authority'],sample_receipt=summary,
        network_requests_started_by_waiter=0,native_GRIB_GETs=0,model_fits_started=0,status='PILOT_PASS_COSTED_REMAINDER_HELD'))
    return SimpleNamespace(root=tmp_path,profile=profile,receipt=final,run=run,waiter=waiter,events=events)


def test_actual_sample_is_metadata_only_and_incomplete(sample):
    result=m.audit_sample(sample.receipt,sample.profile)
    assert result['status']=='PASS'and result['parents_completed']==1 and result['attempts']==2
    assert result['registered_historical_parents']==960 and result['full_historical_metadata_complete']is False
    assert result['body_bytes']>0 and result['header_bytes']==4 and result['network_requests']==0


def test_metadata_ledger_refuses_native_GET_and_unsettled_charge(sample):
    events=sample.events.copy();events[4]=dict(event='metadata_request',request_id='evil',method='GET',url='https://noaa-gefs-pds.s3.amazonaws.com/native',body_reservation=131072,header_reservation=16384)
    path=sample.root/'bad';path.write_text(''.join(json.dumps(e)+'\n'for e in events))
    with pytest.raises(ValueError,match='Native/nonqualified'):m.metadata_ledger(path)
    path.write_text(json.dumps(sample.events[0])+'\n')
    with pytest.raises(ValueError,match='pending'):m.metadata_ledger(path)


def test_failed_pilot_costs_remain_visible_without_summary(sample):
    r=m.read(sample.run/'receipt.json');r.update(status='service_hold',error=dict(type='ServiceHold'),parent_results={})
    put(sample.run/'receipt.json',r)
    final=m.read(sample.receipt['path']);final.pop('sample_receipt');final['status']='HOLD'
    ref=put(Path(sample.receipt['path']),final)
    result=m.audit_sample(ref,sample.profile)
    assert result['status']=='HOLD_EXISTING_SAMPLE'and result['attempts']==2 and result['body_bytes']>0


def test_existing_run_without_closed_receipt_is_not_not_run(sample):
    (sample.run/'receipt.json').unlink();final=m.read(sample.receipt['path']);final.pop('sample_receipt')
    ref=put(Path(sample.receipt['path']),final)
    with pytest.raises(ValueError,match='without a closed receipt'):m.audit_sample(ref,sample.profile)


def test_closed_pilot_does_not_hide_unclosed_inventory_costs(sample):
    (m.METADATA/'run=overnight_inventory_r01').mkdir()
    final=m.read(sample.receipt['path']);final.pop('sample_receipt');final['status']='HOLD'
    with pytest.raises(ValueError,match='inventory.*costs are unresolved'):
        m.audit_sample(put(Path(sample.receipt['path']),final),sample.profile)


def test_shifted_native_interval_refuses_even_with_rehashed_parent(sample):
    r=m.read(sample.run/'receipt.json');parent=m.read(r['parent_results']['candidate']['path']);parent['ranges'][0]['end']=5
    r['parent_results']['candidate']=put(Path(r['parent_results']['candidate']['path']),parent)
    new=put(sample.run/'receipt.json',r)
    summary=m.read(sample.waiter/'metadata_handoff_r01/receipt.json');summary['pilot_receipt']=new
    summaryref=put(sample.waiter/'metadata_handoff_r01/receipt.json',summary)
    final=m.read(sample.receipt['path']);final['sample_receipt']=summaryref
    with pytest.raises(ValueError,match='range arithmetic'):m.audit_sample(put(Path(sample.receipt['path']),final),sample.profile)


def test_oversized_sample_authority_refuses(sample):
    p=sample.waiter/'metadata_handoff_r01/pilot.authorization.json';a=m.read(p);a['maximum_new_attempts']=3;put(p,a)
    with pytest.raises(ValueError,match='authority differs'):m.audit_sample(sample.receipt,sample.profile)


def test_exposed_child_start_must_precede_review(sample):
    p=sample.waiter/'metadata_handoff_r01/pilot.authorization.json';a=m.read(p);a['child_started_utc']=m.REVIEW.isoformat();put(p,a)
    with pytest.raises(ValueError,match='child start is past review'):m.audit_sample(sample.receipt,sample.profile)


def test_timezone_and_expiry_evidence_are_explicit():
    assert m.utc_stamp('2026-12-11T16:00:00Z')==m.REVIEW
    with pytest.raises(ValueError,match='Explicit UTC'):m.utc_stamp('2026-12-11T16:00:00')


def test_failed_pilot_uncertainty_is_not_zeroed(sample):
    events=[]
    for e in sample.events:
        e=dict(e)
        if e['event']=='metadata_body_charge':e.update(observed_bytes=0,uncertain_bytes=131072)
        events.append(e)
    ledger=sample.run/'requests.jsonl';ledger.write_text(''.join(json.dumps(e)+'\n'for e in events))
    r=m.read(sample.run/'receipt.json');r.update(status='service_hold',error=dict(type='ServiceHold'),
        parent_results={},ledger=m.identity(ledger),body_bytes=131072,uncertain_body_bytes=131072)
    put(sample.run/'receipt.json',r)
    final=m.read(sample.receipt['path']);final.pop('sample_receipt');final['status']='HOLD'
    result=m.audit_sample(put(Path(sample.receipt['path']),final),sample.profile)
    assert result['status']=='HOLD_EXISTING_SAMPLE'and result['uncertain_body_bytes']==131072


def test_observer_waits_once_then_closes_at_review_without_shared_lock_or_restart(tmp_path,monkeypatch):
    root=tmp_path/'observer';waiter=tmp_path/'oldwaiter'
    monkeypatch.setattr(m,'ROOT',root);monkeypatch.setattr(m,'WAITER',waiter)
    clock=[m.REVIEW-timedelta(seconds=1)];monkeypatch.setattr(m,'now',lambda:clock[0])
    guards=[];monkeypatch.setitem(sys.modules,'source_resolution_resources',SimpleNamespace(guard=lambda *a,**k:guards.append((a,k))))
    p=dict(output=str(root/'control/terminal_observer_r01'),poll_seconds=300,source=m.identity(SOURCE))
    profile=tmp_path/'profile';put(profile,p)
    auth=tmp_path/'authority';put(auth,dict(kind='finite_existing_input_observer_authority_v1',root_review_approved=True,
        profile=m.identity(profile),source=p['source'],stop_utc=m.REVIEW.isoformat()))
    monkeypatch.setattr(m,'validate_profile',lambda _:None)
    monkeypatch.setattr(m,'snapshot',lambda _:dict(processes={k:dict(alive=True)for k in ('collector','collector_child','waiter')}))
    sleeps=[]
    def sleep(seconds):sleeps.append(seconds);clock[0]=m.REVIEW
    result=m.execute(profile,auth,sleeper=sleep)
    assert result['status']=='HOLD_OBSERVER_REVIEW_BOUND'and sleeps==[1]
    assert result['network_requests']==result['new_children_started']==result['existing_processes_signalled']==0
    assert result['old_storage_reservation_released']is False
    assert (Path(p['output'])/'receipt.json').exists()
    with pytest.raises(ValueError,match='unexpired|single-use'):m.execute(profile,auth,sleeper=sleep)


def test_source_corruption_refuses_file_identity(tmp_path):
    p=tmp_path/'source';p.write_text('fixed');ref=m.identity(p);p.write_text('changed')
    with pytest.raises(ValueError,match='changed'):m.checked(ref)


def test_cleanup_hold_persists_when_later_resource_admission_fails(tmp_path,monkeypatch):
    root=tmp_path/'observer';waiter=tmp_path/'waiter'
    monkeypatch.setattr(m,'ROOT',root);monkeypatch.setattr(m,'WAITER',waiter)
    monkeypatch.setattr(m,'now',lambda:m.REVIEW-timedelta(hours=1))
    calls=[]
    def guard(*a,**k):
        calls.append((a,k))
        if len(calls)>=3:raise ValueError('later free-space admission refused')
    monkeypatch.setitem(sys.modules,'source_resolution_resources',SimpleNamespace(guard=guard))
    p=dict(output=str(root/'control/terminal_observer_r01'),poll_seconds=300,source=m.identity(SOURCE))
    profile=tmp_path/'profile';put(profile,p)
    auth=tmp_path/'authority';put(auth,dict(kind='finite_existing_input_observer_authority_v1',root_review_approved=True,
        profile=m.identity(profile),source=p['source'],stop_utc=m.REVIEW.isoformat()))
    monkeypatch.setattr(m,'validate_profile',lambda _:None)
    monkeypatch.setattr(m,'snapshot',lambda _:dict(processes={k:dict(alive=False)for k in ('collector','collector_child','waiter')}))
    monkeypatch.setattr(m,'audit_terminal',lambda *_:dict(status='PASS'))
    result=m.execute(profile,auth,sleeper=lambda _:pytest.fail('No sleep after failure'))
    assert result['status']=='HOLD_INDEPENDENT_REVIEW'
    assert result['error']['message']=='later free-space admission refused'
    assert result['cleanup_from_preallocated_reserve']is True and result['terminal_audit']is None
    saved=m.read(Path(p['output'])/'receipt.json')
    assert saved==result and not (Path(p['output'])/'cleanup.reserve').exists()
    assert len(calls)==3


def inventory_fixture(monkeypatch):
    # Generate the full cardinality in memory; no native files/data are invented.
    origins=[(date(2021,2,7)+timedelta(days=15*i)).isoformat() for i in range(50)]
    refs={origin:dict(path='/fictional/inventory/'+origin,bytes=0,sha256='a'*64)for origin in origins}
    quarantine=dict(study_origin='2021-10-05',weather_issue_date='2021-10-04',member=15,lead_hours=588,
        object_url='https://noaa-gefs-pds.s3.amazonaws.com/gefs.20211004/00/atmos/pgrb2ap5/gep15.t00z.pgrb2a.0p50.f588')
    entries=[dict(study_origin=o,plan=dict(path='/fictional/plan/'+o,bytes=0,sha256='b'*64),
        complete=o!='2021-10-05',qualified_tasks=3471 if o=='2021-10-05' else 3472,
        quarantined_tasks=1 if o=='2021-10-05' else 0,bound_existing_plan_reused=i<16)for i,o in enumerate(origins)]
    value=dict(kind='gefs_index_inventory_with_quarantine',status='inventory_complete_with_quarantine',
        origins=entries,**m.COUNTS,native_authorized=False,complete_index_release_authorized=False,
        source_recipe_adopted=False,model_fits_started=0,source_eligibility='UNKNOWN')
    binding=dict(original_source=dict(configuration=dict(path='/fictional/config',bytes=0,sha256='c'*64)),quarantine_task=quarantine)
    def read(path,*_):
        path=str(path)
        if path=='/fictional/top':return value
        if path=='/fictional/config':return dict(origins=[dict(study_origin=o,inventory=refs[o])for o in origins])
        if path=='/fictional/audit':return dict(status='quarantined',candidate_fields=[],derived_ranges=[],
            framing=dict(problem=dict(reason='declared_message_exceeds_parent_or_too_short')))
        o=path.rsplit('/',1)[1];issue=(date.fromisoformat(o)-timedelta(days=1)).isoformat();rows=[]
        for member in range(31):
            stem='gec00'if member==0 else'gep%02d'%member
            for lead in range(54,721,6):
                if o=='2021-10-05'and member==15 and lead==588:continue
                key='gefs.%s/00/atmos/pgrb2ap5/%s.t00z.pgrb2a.0p50.f%03d'%(issue.replace('-',''),stem,lead)
                rows.append(dict(task=dict(study_origin=o,weather_issue_date=issue,member=member,lead_hours=lead,
                    object_url='https://noaa-gefs-pds.s3.amazonaws.com/'+key)))
        plan=dict(study_origin=o,inventory=refs[o],tasks=rows)
        if o=='2021-10-05':plan.update(complete=False,quarantined_tasks=[dict(task=quarantine,status='quarantined',
            reason='proven_truncated_archived_parent',selected_field_values_produced=False,native_audit=dict(path='/fictional/audit'))])
        return plan
    monkeypatch.setattr(m,'read',read);monkeypatch.setattr(m,'checked',lambda r:Path(r['path']))
    monkeypatch.setattr(m,'identity',lambda p:dict(path=str(p),bytes=0,sha256='d'*64))
    return value,binding


def test_full50_origin_inventory_replay_has_exact_quarantine_denominator(monkeypatch):
    _,binding=inventory_fixture(monkeypatch)
    result=m.audit_inventory('/fictional/top',binding)
    assert result['older_origins']==50 and result['study_origins']==51
    assert result['complete_origins']==49 and result['partial_origins']==1
    assert result['visited_tasks']==173600 and result['qualified_tasks']==173599


@pytest.mark.parametrize('edit',[
    lambda v:v.update(complete_origins=50),
    lambda v:v.update(quarantined_tasks=0),
    lambda v:v['origins'].append(v['origins'][0]),
    lambda v:v['origins'][0].update(qualified_tasks=3471)])
def test_inventory_wrong_counts_and51st_origin_refuse(monkeypatch,edit):
    value,binding=inventory_fixture(monkeypatch);edit(value)
    with pytest.raises(ValueError):m.audit_inventory('/fictional/top',binding)
