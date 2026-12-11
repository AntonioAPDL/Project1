"""Finite third-run accounting, strict original parser and three retained modes."""
from collections import Counter
from contextlib import contextmanager
from datetime import datetime,timezone
from pathlib import Path
from types import SimpleNamespace
import copy,importlib.util,json,os,resource,socket,ssl,subprocess,sys
import pytest
SOURCE=Path(__file__).resolve().parents[2]/'scripts/continue_gefs_bounded_metadata.py'
spec=importlib.util.spec_from_file_location('bounded_metadata_test',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
RUNTIME=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROLE_PATH=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_role_recovery_20261211/scripts/continue_gefs_role_recovery.py')


def put(path,value):
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value));return m.identity(path)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
 monkeypatch.setattr(socket.socket,'connect',lambda *args:pytest.fail('No provider request permitted'))
 # Local HTTP fixture never creates a TLS socket; avoid repeated truststore scans.
 monkeypatch.setattr(ssl,'create_default_context',lambda:None)


@pytest.fixture
def original():
 ref=m.identity(RUNTIME/'gefs_service_retry_20261211_r01/monitor/required_metadata_role_r01/plan.json')
 p=m.read(m.checked(ref));p=dict(p,sources=dict(p['sources'],prior_role_controller=m.identity(ROLE_PATH)))
 old=m.old_role(p).legacy();worker=m.load(p['sources']['worker'],'_bounded_original_worker')
 return SimpleNamespace(p=p,old=old,worker=worker,diag=old.diagnosis)


@pytest.fixture
def mixed(tmp_path,original):
 rows=[];plan=m.read(m.checked(original.p['metadata_plan']))
 for i,row in enumerate(plan['tasks'][:12]):
  row=copy.deepcopy(row);row['native_cache_bytes']=0
  if i>=4:
   raw=original.diag.fixture_index(row['task']);path=tmp_path/('retained.%d.idx'%i);path.write_bytes(raw)
   row['index_payload']=m.identity(path)
  else:row['index_payload']=None
  row['parent']=None if i<8 else dict(size=150,etag='"offline-fixture"',last_modified='Thu, 24 Sep 2020 04:00:00 GMT')
  rows.append(row)
 return rows


@pytest.fixture
def captured(tmp_path,original,mixed):
 output=tmp_path/'fixture';domain=m.query_domain(mixed)
 spend=dict(attempts=10,body_bytes=26033,header_bytes=3980,attempt_keys=set())
 guards=[]
 trace=m.offline_fixture(original.p,original.worker,mixed,output,Counter(),spend,domain,
  lambda incoming=0:guards.append(incoming),m.time.monotonic()+60)
 refs={json.loads(x.read_text())['source_key']:m.identity(x) for x in (output/'parents').iterdir()}
 return SimpleNamespace(output=output,rows=mixed,refs=refs,trace=trace,guards=guards,p=original.p,worker=original.worker)


def test_three_mode_offline_capture_uses_original_http_parser_and_strict_auditor(captured):
 assert captured.trace['parents']==12
 assert captured.trace['modes']=={'both_missing':4,'head_only':4,'fully_cached':4}
 assert captured.trace['simulated_wire_attempts']==12
 assert captured.trace['independent_audit']['status']=='PASS'
 assert captured.trace['independent_audit']['totals']['uncertain_body']==0
 assert len(captured.trace['original_cached_index_regressions'])==8
 assert len(captured.guards)==31


@pytest.mark.parametrize('field,value',[('source_adopted',True),('source_adopted',0),('native_GRIB_GETs',False),
 ('selected_native_bytes',1),('native_cache_bytes',True)])
def test_parent_flags_and_native_totals_refuse_rebound_mutations(captured,field,value):
 key=next(iter(captured.refs));ref=captured.refs[key];path=Path(ref['path']);parent=m.read(path)
 captured.refs[key]=put(path,dict(parent,**{field:value}))
 with pytest.raises(ValueError):m.audit_records(captured.p,captured.rows,captured.refs,captured.output/'requests.jsonl')


def test_parent_current_retrieval_cannot_borrow_other_actual_request(captured):
 key=next(k for k,v in captured.refs.items() if m.read(v['path'])['parent_retrieval']['kind']=='current_HEAD')
 path=Path(captured.refs[key]['path']);parent=m.read(path);parent['parent_retrieval']['request_id']='3'
 captured.refs[key]=put(path,parent)
 with pytest.raises(ValueError,match='request-ID'):m.audit_records(captured.p,captured.rows,captured.refs,captured.output/'requests.jsonl')


def test_cached_parent_cannot_change_retained_kind_or_trigger_request(captured):
 key=next(k for k,v in captured.refs.items() if m.read(v['path'])['parent_retrieval']['kind'].startswith('retained'))
 path=Path(captured.refs[key]['path']);parent=m.read(path);parent['parent_retrieval']['kind']='current_HEAD'
 captured.refs[key]=put(path,parent)
 with pytest.raises(ValueError,match='Retained provenance'):m.audit_records(captured.p,captured.rows,captured.refs,captured.output/'requests.jsonl')


def test_registered_gate_refuses_unknown_native_cached_control_before_guard_event(original,tmp_path,mixed):
 old=original.old;worker=original.worker;output=tmp_path/'budget';output.mkdir();(output/'requests.jsonl').touch()
 domain=m.query_domain(mixed);calls=[]
 budget=old.registered_budget(worker,domain,output,Counter(),dict(attempts=10,body_bytes=26033,header_bytes=3980,attempt_keys=set()),
  lambda incoming=0:calls.append(incoming),len(domain),m.time.monotonic()+10)
 url=mixed[8]['task']['url']
 for method,bad in [('HEAD',url),('GET',url),('POST',url+'.idx'),('GET','https://noaa-gefs-pds.s3.amazonaws.com/unknown.idx')]:
  with pytest.raises(ValueError,match='Unregistered'):budget.before(method,bad)
 assert calls==[] and budget.new==0 and budget.ledger.read_bytes()==b''


@pytest.mark.parametrize('seed',[0,1,2])
def test_same_exact_key_lifetime_cap_parity(original,tmp_path,mixed,seed):
 worker=original.worker;old=original.old;url=mixed[0]['task']['url'];domain={('HEAD',url)}
 root=tmp_path/'b';root.mkdir();(root/'requests.jsonl').touch();counter=Counter({worker.exact('HEAD',url):seed})
 budget=old.registered_budget(worker,domain,root,counter,dict(attempts=10,body_bytes=26033,header_bytes=3980,attempt_keys=set()),
  lambda incoming=0:None,2,m.time.monotonic()+10)
 if seed==2:
  with pytest.raises(worker.Hold):budget.before('HEAD',url)
 else:
  budget.before('HEAD',url);assert budget.attempts[worker.exact('HEAD',url)]==seed+1


def test_original_prior_attempt_key_cannot_be_reset(original,tmp_path,mixed):
 worker=original.worker;url=mixed[0]['task']['url'];root=tmp_path/'b';root.mkdir();(root/'requests.jsonl').touch()
 budget=original.old.registered_budget(worker,{('HEAD',url)},root,Counter(),
  dict(attempts=10,body_bytes=26033,header_bytes=3980,attempt_keys={worker.exact('HEAD',url)}),lambda incoming=0:None,2,m.time.monotonic()+10)
 with pytest.raises(worker.Hold,match='Earlier inventory'):budget.before('HEAD',url)
 assert budget.new==0


def test_receipt_includes_every_original_worker_flag(captured,tmp_path):
 auth=tmp_path/'authority.json';put(auth,{'fixture':True})
 a=dict(source={'new':'source'},plan={'new':'plan'});budget=SimpleNamespace(ledger=captured.output/'requests.jsonl',
  new=12,body=100,header=200,uncertain_body=0,uncertain_header=0)
 p=dict(captured.p,inherited_costs=dict(attempts=10,body_bytes=26033,header_bytes=3980),remaining_manifest={'manifest':'ref'})
 value=m.receipt_value(p,a,auth,budget,p['inherited_costs'],captured.refs,'phase_complete',None,{})
 assert m.typed_flags(value,captured.worker.FLAGS)
 assert value['cumulative_metadata_attempts']==22 and value['previous_complete_parents']==9
 assert value['all_960_metadata_complete'] is False


def test_mixed_order_covers_all_three_modes_before_remaining951(mixed):
 rows=[]
 for i in range(951):
  row=copy.deepcopy(mixed[0 if i<939 else 4 if i<947 else 8]);row['task']['source_key']=str(i);row['task']['url']='https://noaa-gefs-pds.s3.amazonaws.com/'+str(i)
  rows.append(row)
 ordered=m.mixed_order(rows)
 assert len(ordered)==951 and Counter(m.mode(r) for r in ordered[:12])=={'both_missing':4,'head_only':4,'fully_cached':4}
 assert len({r['task']['source_key'] for r in ordered})==951
 assert len(m.query_domain(rows))==1886


def test_dns_and_connect_audit_forbidden_in_disposable_qualification_process():
 code="import importlib.util,socket; s=importlib.util.spec_from_file_location('m',%r);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m.forbid_qualification_network(); n=0\nfor f in [lambda:socket.getaddrinfo('example.invalid',443),lambda:socket.socket().connect(('127.0.0.1',9)),lambda:socket.socket().connect_ex(('127.0.0.1',9)),lambda:socket.gethostbyname('example.invalid'),lambda:socket.gethostbyaddr('127.0.0.1')]:\n try:f()\n except RuntimeError:n+=1\nassert n==5"%str(SOURCE)
 result=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,timeout=10)
 assert result.returncode==0,result.stderr.decode()


@pytest.mark.parametrize('mode',[['--qualify'],['--phase','inventory']])
def test_main_applies_actual_kernel_child_address_and_file_limits(mode):
 code="""import importlib.util,resource
s=importlib.util.spec_from_file_location('m',%r);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
def check(*args):
 assert resource.getrlimit(resource.RLIMIT_AS)==(512*m.MIB,512*m.MIB)
 assert resource.getrlimit(resource.RLIMIT_FSIZE)==(64*m.MIB,64*m.MIB)
 return {'status':'phase_complete'}
m.qualify_phase=check;m.phase=check
raise SystemExit(m.main(['--authority','/tmp/nonexistent-no-authority',*%r]))
"""%(str(SOURCE),mode)
 result=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,timeout=10)
 assert result.returncode==0,result.stderr.decode()


def test_prospective_same_query_never_retried_even_when_lifetime_cap_has_room(original,tmp_path,mixed):
 worker=original.worker;url=mixed[0]['task']['url'];root=tmp_path/'onepass';root.mkdir();(root/'requests.jsonl').touch();calls=[]
 budget=m.one_pass_budget(worker,{('HEAD',url)},root,Counter(),dict(attempts=10,body_bytes=26033,header_bytes=3980,attempt_keys=set()),
  lambda incoming=0:calls.append(incoming),2,m.time.monotonic()+10)
 budget.before('HEAD',url);before=budget.ledger.read_bytes()
 with pytest.raises(ValueError,match='retry refused'):budget.before('HEAD',url)
 assert budget.new==1 and len(calls)==1 and budget.ledger.read_bytes()==before


@pytest.fixture
def authority_fixture(tmp_path,monkeypatch):
 control=tmp_path/'control';control.mkdir();output=tmp_path/'new_output'
 monkeypatch.setattr(m,'CONTROL',control);monkeypatch.setattr(m,'OUTPUT',output)
 root=tmp_path/'root.md';root.write_text('Prospective fixture root plan')
 evidence=tmp_path/'module.py';evidence.write_text('# fixture identity\n')
 canonical=dict(kind='gefs_bounded_metadata_candidate_plan_v1',source=m.identity(SOURCE),runtime=str(control),output_root=str(output),
  root_plan=m.identity(root),sources={'worker':m.identity(evidence)},prior_runs=[],remaining_manifest=m.identity(root),
  maximum_new_attempts=1886,maximum_cumulative_attempts=1896,inherited_costs=dict(attempts=10,body_bytes=26033,header_bytes=3980),
  child_address_space_bytes=512*m.MIB,source_publication_eligibility_adopted=False,**m.FLAGS)
 pth=control/'plan.json';put(pth,canonical);a=m.make_authority(pth);auth=control/'qualification.authority.json';put(auth,a)
 monkeypatch.setattr(m,'prepare',lambda *args,**kwargs:copy.deepcopy(canonical))
 monkeypatch.setattr(m,'manifest_module',lambda p:SimpleNamespace(validate_manifest=lambda *args,**kwargs:dict(prior_runs=[],output_root=str(output))))
 monkeypatch.setattr(m,'now',lambda:datetime(2026,12,11,22,tzinfo=timezone.utc))
 return SimpleNamespace(canonical=canonical,plan=pth,a=a,auth=auth)


def test_exact_candidate_and_mode_authority_validate(authority_fixture):
 a,p=m.validate(authority_fixture.auth);assert a==authority_fixture.a and p==authority_fixture.canonical


@pytest.mark.parametrize('key,value',[('maximum_new_attempts',1887),('maximum_cumulative_attempts',2000),
 ('child_address_space_bytes',1024*m.MIB),('source_publication_eligibility_adopted',0),('inherited_costs',{'attempts':0}),
 ('sources',{'worker':{'path':'/bin/true','bytes':1,'sha256':'x'}})])
def test_rebound_candidate_source_caps_and_bool_cannot_change(authority_fixture,key,value):
 f=authority_fixture;ref=put(f.plan,dict(f.canonical,**{key:value}));put(f.auth,dict(f.a,plan=ref))
 with pytest.raises(ValueError,match='immutable candidate'):m.validate(f.auth)


@pytest.mark.parametrize('key,value',[('mode','production'),('maximum_parents',True),('maximum_waves',True),
 ('maximum_new_owned_children',1),('old_allowances_reset',True),('expires_utc','2026-12-13T02:00:00+00:00')])
def test_authority_counter_types_clocks_and_child_scope_are_exact(authority_fixture,key,value):
 f=authority_fixture;put(f.auth,dict(f.a,**{key:value}))
 with pytest.raises(ValueError):m.validate(f.auth)


def test_complete_guard_timing_includes_validation_and_packet_wait(monkeypatch):
 clock=[0.0];session=SimpleNamespace()
 def validation(*args):clock[0]+=2
 @contextmanager
 def packet():
  clock[0]+=3;yield
 def inner(incoming):clock[0]+=5;return {'status':'ALLOW'}
 session.guard=inner
 monkeypatch.setattr(m,'validate',validation);monkeypatch.setattr(m,'resources',lambda p:SimpleNamespace(packet_lock=packet))
 monkeypatch.setattr(m.time,'monotonic',lambda:clock[0]);monkeypatch.setattr(m,'now',lambda:datetime(2026,12,11,22,tzinfo=timezone.utc))
 assert m.guard_factory(Path('/tmp/a'),{},session)(123)=={'status':'ALLOW'}
 assert session.complete_guard_seconds==[10.0]


def test_owned_control_admission_and_write_share_exact_packet_transaction(tmp_path,monkeypatch):
 control=tmp_path/'control';control.mkdir();active=[False];observed=[]
 @contextmanager
 def packet():
  assert active[0] is False;active[0]=True
  try:yield
  finally:active[0]=False
 def guard(incoming=0,packet_incoming=0):
  assert active[0];assert incoming==packet_incoming>0;observed.append(incoming)
 monkeypatch.setattr(m,'CONTROL',control);monkeypatch.setattr(m,'_OWNED_FAMILY',{'fixture_owned':True})
 monkeypatch.setattr(m,'validate',lambda *a:None);monkeypatch.setattr(m,'resources',lambda p:SimpleNamespace(packet_lock=packet))
 monkeypatch.setattr(m,'now',lambda:datetime(2026,12,11,22,tzinfo=timezone.utc))
 monkeypatch.setattr(m.os,'fsync',lambda fd:observed.append(('write_still_owned',active[0])))
 m.save_owned({},control/'one.json',{'test':True},SimpleNamespace(guard=guard),Path('/tmp/a'))
 assert observed[1]==('write_still_owned',True) and active[0] is False


@pytest.fixture
def qualification_fixture(tmp_path,monkeypatch):
 control=tmp_path/'control';control.mkdir();monkeypatch.setattr(m,'CONTROL',control)
 plan=control/'plan.json';put(plan,{'fixture_plan':True});auth=control/'qualification.authority.json';put(auth,{'fixture_authority':True})
 p=dict(source=m.identity(SOURCE),remaining_manifest=m.identity(plan))
 q=dict(kind='gefs_bounded_metadata_offline_qualification_v1',status='PASS_REAL_GUARDS_ALL_THREE_MODES',
  source=p['source'],plan=m.identity(plan),authority=m.identity(auth),remaining_manifest=p['remaining_manifest'],
  network_requests=0,network_connect_audit_forbidden=True,address_space_limit_bytes=512*m.MIB,
  production_guard_executed=True,real_resource_guard_callback_executed=True,
  fixture=dict(parents=12,modes={'both_missing':4,'head_only':4,'fully_cached':4}),**m.FLAGS)
 path=control/'qualification.json';ref=put(path,q)
 return SimpleNamespace(p=p,q=q,path=path,ref=ref)


@pytest.mark.parametrize('field,value',[('network_requests',False),('production_guard_executed',0),
 ('real_resource_guard_callback_executed',False),('address_space_limit_bytes',1024*m.MIB),
 ('source_adopted',True),('source_adopted',0),('native_GRIB_GETs',False)])
def test_qualification_typed_flags_zero_wire_and_real_guards_required(qualification_fixture,field,value):
 f=qualification_fixture;ref=put(f.path,dict(f.q,**{field:value}))
 with pytest.raises(ValueError,match='qualification required'):m.qualification_proof(f.p,ref)


def test_complete_receipt_using_actual_worker_flags_passes_independent_audit(captured,tmp_path,monkeypatch):
 output=captured.output;monkeypatch.setattr(m,'OUTPUT',output)
 p=dict(captured.p,source=m.identity(SOURCE),remaining_manifest={'path':'/tmp/manifest','bytes':0,'sha256':'x'},
  inherited_costs=dict(attempts=10,body_bytes=26033,header_bytes=3980))
 auth=tmp_path/'authority.json';put(auth,{'fixture':True});a=dict(source=p['source'],plan={'candidate':'plan'},maximum_parents=12)
 totals=captured.trace['independent_audit']['totals']
 budget=SimpleNamespace(ledger=output/'requests.jsonl',new=totals['attempts'],body=totals['body'],header=totals['header'],
  uncertain_body=0,uncertain_header=0)
 receipt=m.receipt_value(p,a,auth,budget,p['inherited_costs'],captured.refs,'phase_complete',None,{})
 put(output/'receipt.json',receipt)
 monkeypatch.setattr(m,'validate',lambda *args,**kwargs:(a,p));monkeypatch.setattr(m,'setup',lambda p:(captured.worker,
  {'remaining_rows':captured.rows},None,None,None,None));monkeypatch.setattr(m,'mixed_order',lambda rows:rows)
 assert m.audit_inventory(p,auth)['cumulative_attempts']==22
 for value in (True,0):
  put(output/'receipt.json',dict(receipt,source_adopted=value))
  with pytest.raises(ValueError,match='typed flags'):m.audit_inventory(p,auth)


def test_exact_historical_manifest_reader_accepts_actual3941765_bytes_without_broadening_generic_reader():
 ref=m.RESOURCE_MANIFEST_REF
 assert ref['bytes']==3941765
 with pytest.raises(ValueError,match='Bounded JSON evidence required'):m.read(m.checked(ref))
 value=m.read_resource_manifest(ref)
 assert value['kind']=='gefs_future_mean_continuation_campaign' and value['schema_version']==2
 assert value['runtime']==str(m.BASE/'gefs_service_recovery_20261209_r01/future_mean')


@pytest.mark.parametrize('field,value',[('bytes',3941766),('sha256','0'*64),('path','/tmp/unrelated-resource-manifest.json')])
def test_resource_role_reader_refuses_other_exact_bindings(field,value):
 with pytest.raises(ValueError,match='Exact historical resource manifest identity'):
  m.read_resource_manifest(dict(m.RESOURCE_MANIFEST_REF,**{field:value}))


@pytest.mark.parametrize('raw,message',[(b'{"x":1,"x":2}','Duplicate JSON key'),(b'{"x":NaN}','Nonfinite JSON')])
def test_role_specific_json_parser_retains_duplicate_and_nonfinite_refusal(tmp_path,raw,message):
 path=tmp_path/'role.json';path.write_bytes(raw)
 with pytest.raises(ValueError,match=message):m._read_exact_bounded_json(m.identity(path),4*m.MIB)


def test_role_specific_parser_requires_unchanged_identity_after_read(tmp_path,monkeypatch):
 path=tmp_path/'role.json';path.write_text('{"x":1}');ref=m.identity(path);original=m.identity;calls=[0]
 def identity(file):
  calls[0]+=1;value=original(file)
  return value if calls[0]==1 else dict(value,sha256='0'*64)
 monkeypatch.setattr(m,'identity',identity)
 with pytest.raises(ValueError,match='changed during read'):m._read_exact_bounded_json(ref,4*m.MIB)


def test_role_specific_parser_still_has_finite4MiB_limit(tmp_path):
 path=tmp_path/'large.json';path.write_bytes(b' '*(4*m.MIB+1))
 with pytest.raises(ValueError,match='finite bound'):m._read_exact_bounded_json(m.identity(path),4*m.MIB)


def test_setup_routes_actual_historical_manifest_through_exact_role_reader(monkeypatch):
 path=RUNTIME/'gefs_service_retry_20261211_r01/monitor/bounded_metadata_r01/plan.json';p=m.read(path)
 monkeypatch.setattr(m,'manifest_module',lambda p:SimpleNamespace(validate_manifest=lambda *a,**k:{'fixture':True}))
 worker,remaining,manifest,consumer,profile,child=m.setup(p)
 assert manifest['kind']=='gefs_future_mean_continuation_campaign'
 assert profile['runtime']==manifest['runtime'] and consumer['kind']
 assert p['resource_manifest']==m.RESOURCE_MANIFEST_REF


def test_closed_reader_failure_is_preserved_and_stopped_without_allowance_reset():
 proof=m.preceding_failure()
 assert proof['source']==m.PRECEDING_SOURCE_REF
 assert proof['status']=='HOLD_PRESERVED_READER_FAILURE_BEFORE_RESOURCE_ENGINE'
 assert proof['new_HTTP_requests']==0 and proof['new_metadata_ledger_created'] is False
 assert proof['old_allowances_reset'] is False and len(proof['stopped_processes'])==2
 assert any(Path(ref['path']).name=='qualification.child.diagnostic.json' for ref in proof['controls'])
 assert m.REMAINING_MANIFEST_SOURCE_REF['path'].split('/')[-3]=='gefs_bounded_continuation_20261211'


def test_closed_control_cache_still_rejects_source_only_mutation(monkeypatch):
 m.preceding_failure();cached=m._PRECEDING_CACHE;original=m.checked;calls=[]
 def source_changed(ref):
  if ref==m.PRECEDING_SOURCE_REF:
   calls.append(ref);raise ValueError('Exact evidence binding changed: source-only fixture mutation')
  return original(ref)
 monkeypatch.setattr(m,'checked',source_changed)
 with pytest.raises(ValueError,match='source-only fixture mutation'):m.preceding_failure()
 assert calls==[m.PRECEDING_SOURCE_REF] and m._PRECEDING_CACHE is cached


def test_exact_role_parser_refuses_rewritten_parsed_bytes_even_if_final_file_reverted(tmp_path,monkeypatch):
 path=tmp_path/'parsed.json';path.write_text('{"x":1}');ref=m.identity(path);original=m.checked
 def changed_after_checked(value):
  result=original(value);path.write_text('{"x":2}');return result
 monkeypatch.setattr(m,'checked',changed_after_checked)
 with pytest.raises(ValueError,match='bytes changed before parse'):m._read_exact_bounded_json(ref,4*m.MIB)


@pytest.mark.parametrize('filename,field,value',[
 ('qualification.child.launch.json','source',{'wrong':'source'}),
 ('qualification.child.launch.json','authority',{'wrong':'authority'}),
 ('qualification.parent.launch.json','command',['unrelated','command']),
 ('qualification.child.diagnostic.json','child',{'wrong':'child'}),
 ('qualification.parent.exit.json','launch',{'wrong':'launch'}),
])
def test_preceding_failure_semantically_rejects_changed_parsed_lineage(monkeypatch,filename,field,value):
 original=m.read;monkeypatch.setattr(m,'_PRECEDING_CACHE',None)
 def parsed(path):
  result=original(path)
  if Path(path)==m.PRECEDING_CONTROL/filename:result=dict(result,**{field:value})
  return result
 monkeypatch.setattr(m,'read',parsed)
 with pytest.raises(ValueError,match='lineage required'):m.preceding_failure()


def test_preceding_failure_known_parent_must_remain_stopped_on_cache_hit(monkeypatch):
 proof=m.preceding_failure();row=proof['stopped_processes'][0];original=m.process_identity
 monkeypatch.setattr(m,'process_identity',lambda pid:dict(pid=pid,alive=True,start_ticks=row['start_ticks']) if pid==row['pid'] else original(pid))
 with pytest.raises(ValueError,match='owner remains active'):m.preceding_failure()
