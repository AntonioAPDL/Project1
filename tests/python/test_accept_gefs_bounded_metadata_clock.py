"""Acceptance-only exact clock bridge; no network, live writes or producer edits."""
from collections import Counter
from contextlib import contextmanager
from datetime import datetime,timezone
from pathlib import Path
from types import SimpleNamespace
import ast,base64,copy,hashlib,importlib.util,json,os,socket,ssl,subprocess,sys
import pytest
SOURCE=Path(__file__).resolve().parents[2]/'scripts/accept_gefs_bounded_metadata_clock.py'
spec=importlib.util.spec_from_file_location('clock_acceptance_test',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
UTC=timezone.utc
REVIEW=datetime(2026,12,12,1,30,tzinfo=UTC)
EXPIRY=datetime(2026,12,12,2,tzinfo=UTC)


def put(path,value):
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value));return m.identity(path)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
 monkeypatch.setattr(socket.socket,'connect',lambda *a:pytest.fail('Acceptance test cannot connect'))
 monkeypatch.setattr(ssl,'create_default_context',lambda:None)


def event(kind,**kw):return dict(event=kind,request_id='1',at_utc='2026-12-12T00:05:00+00:00',**kw)

def events():
 return [event('metadata_request',method='GET',url='https://noaa-gefs-pds.s3.amazonaws.com/exact.idx',body_reservation=128*1024,header_reservation=16384),
  event('metadata_header_charge',observed_bytes=100,uncertain_bytes=0),
  event('metadata_body_charge',observed_bytes=10,uncertain_bytes=0),event('metadata_response',status=200,headers={}),event('metadata_settled')]


def ledger(path,rows):
 path.write_text(''.join(json.dumps(row)+'\n' for row in rows));return path


def test_parser_is_exact_frozen_body_except_explicit_grant_clock_arguments():
 old=ast.parse(Path(m.OLD_PARSER_REF['path']).read_text());new=ast.parse(SOURCE.read_text())
 a=next(n for n in old.body if getattr(n,'name',None)=='audit_metadata_ledger');b=next(n for n in new.body if getattr(n,'name',None)=='audit_metadata_ledger')
 a.body=a.body[1:];b.body=b.body[1:];a.args=b.args
 class Clock(ast.NodeTransformer):
  def visit_Name(self,node):
   if node.id in ('review','expiry'):node.id={'review':'REVIEW','expiry':'EXPIRY'}[node.id]
   return node
 b=Clock().visit(b)
 assert ast.dump(a,include_attributes=False)==ast.dump(b,include_attributes=False)


def test_real_grant_clock_accepts_settled_post16_requests_while_original_clock_refuses(tmp_path):
 path=ledger(tmp_path/'requests.jsonl',events())
 totals,queries,responses=m.audit_metadata_ledger(path,REVIEW,EXPIRY)
 assert totals==dict(attempts=1,body=10,header=100,uncertain_body=0,uncertain_header=0)
 assert queries==[('GET','https://noaa-gefs-pds.s3.amazonaws.com/exact.idx')] and responses['1']['status']==200
 with pytest.raises(ValueError,match='outside prospective UTC clock'):
  m.audit_metadata_ledger(path,datetime(2026,12,12,0,tzinfo=UTC),EXPIRY)


@pytest.mark.parametrize('kind,field,value',[
 ('metadata_request','at_utc','2026-12-12T01:30:00+00:00'),('metadata_request','at_utc','2026-12-12T00:05:00'),
 ('metadata_request','url','https://other.invalid/exact.idx'),('metadata_request','method','POST'),
 ('metadata_request','body_reservation',256*1024),('metadata_request','header_reservation',32768),
 ('metadata_body_charge','observed_bytes',True),('metadata_body_charge','observed_bytes',-1),
 ('metadata_header_charge','observed_bytes',16385)])
def test_preserved_parser_invariants_refuse_mutations(tmp_path,kind,field,value):
 rows=events();row=next(r for r in rows if r['event']==kind);row[field]=value
 with pytest.raises((ValueError,TypeError)):m.audit_metadata_ledger(ledger(tmp_path/'r',rows),REVIEW,EXPIRY)


def test_parser_refuses_unsettled_duplicate_exact_and_truncated_lines(tmp_path):
 path=ledger(tmp_path/'r',events()[:-1])
 with pytest.raises(ValueError,match='unsettled'):m.audit_metadata_ledger(path,REVIEW,EXPIRY)
 rows=events()+[dict(row,request_id='2') for row in events()]
 with pytest.raises(ValueError,match='Repeated exact'):m.audit_metadata_ledger(ledger(path,rows),REVIEW,EXPIRY)
 path.write_bytes(b'{"event":"x"}')
 with pytest.raises(ValueError,match='Truncated'):m.audit_metadata_ledger(path,REVIEW,EXPIRY)
 path.write_bytes(b' '* (256*1024)+b'\n')
 with pytest.raises(ValueError,match='Truncated'):m.audit_metadata_ledger(path,REVIEW,EXPIRY)


@pytest.fixture
def captured(tmp_path,monkeypatch):
 c=m.controller();p=c.read(c.CONTROL/'plan.json');worker=c.load(p['sources']['worker'],'_clock_fixture_worker')
 selector=c.load(p['sources']['selector'],'_clock_fixture_selector');adapter=c.load(p['sources']['legacy_adapter'],'_clock_fixture_capture')
 old=c.old_role(p).legacy();diag=old.diagnosis;plan=c.read(c.checked(p['metadata_plan']));rows=[];requests={}
 monkeypatch.setattr(os,'fsync',lambda fd:None)
 for i,value in enumerate(plan['tasks'][:12]):
  row=copy.deepcopy(value);row['native_cache_bytes']=0;raw=diag.fixture_index(row['task']);url=row['task']['url']
  if i>=4:
   path=tmp_path/('cached.%d.idx'%i);path.write_bytes(raw);row['index_payload']=c.identity(path)
  else:row['index_payload']=None
  row['parent']=None if i<8 else dict(size=150,etag='"offline-fixture"',last_modified='Thu, 24 Sep 2020 04:00:00 GMT')
  if row['parent'] is None:requests['HEAD',url]=diag.http_fixture(b'',150)
  if row['index_payload'] is None:requests['GET',url+'.idx']=diag.http_fixture(raw,len(raw)).replace(b'"offline-fixture"',('"'+hashlib.md5(raw).hexdigest()+'"').encode())
  rows.append(row)
 output=tmp_path/'out';output.mkdir();(output/'parents').mkdir();(output/'indexes').mkdir();(output/'requests.jsonl').touch()
 budget=c.one_pass_budget(worker,c.query_domain(rows),output,Counter(),dict(attempts=10,body_bytes=26033,header_bytes=3980,attempt_keys=set()),lambda incoming=0:None,12,c.time.monotonic()+30)
 proxy=c.CompatibleWorker(worker,c.role_module(p));transport=diag.fixture_transport(worker,requests);refs={}
 for row in rows:refs[row['task']['source_key']]=adapter.capture_parent(proxy,selector,row,output,budget,transport,lambda incoming=0:None)
 # Reproduce a closed post16 file. This changes ONLY private fixture timestamps.
 log=output/'requests.jsonl';entries=[json.loads(line) for line in log.read_text().splitlines()]
 for e in entries:e['at_utc']='2026-12-12T00:05:00+00:00'
 ledger(log,entries)
 return SimpleNamespace(p=p,rows=rows,refs=refs,ledger=log,output=output)


def test_independent_original_scientific_audit_covers_all_three_modes_after_old_review(captured):
 proof=m.audit_records(captured.p,captured.rows,captured.refs,captured.ledger,REVIEW,EXPIRY)
 assert proof['parents']==12 and proof['requests']==12 and proof['totals']['uncertain_body']==0
 assert proof['strict_role_and_original_ranges_checked'] is True


@pytest.mark.parametrize('field,value',[('source_adopted',True),('source_adopted',0),('native_GRIB_GETs',False),('selected_native_bytes',1)])
def test_acceptor_refuses_rebound_parent_flags_and_range_totals(captured,field,value):
 key=next(iter(captured.refs));path=Path(captured.refs[key]['path']);parent=m.read(path)
 captured.refs[key]=put(path,dict(parent,**{field:value}))
 with pytest.raises(ValueError):m.audit_records(captured.p,captured.rows,captured.refs,captured.ledger,REVIEW,EXPIRY)


def test_acceptor_refuses_retrieval_request_id_swapped_between_parents(captured):
 key=next(iter(captured.refs));path=Path(captured.refs[key]['path']);parent=m.read(path);parent['parent_retrieval']['request_id']='3';captured.refs[key]=put(path,parent)
 with pytest.raises(ValueError,match='request-ID'):m.audit_records(captured.p,captured.rows,captured.refs,captured.ledger,REVIEW,EXPIRY)


def diagnostic(child,authority,code):
 return dict(source=m.CONTROLLER_REF,authority=authority,child=child,exit_code=code,stop_reason=None,no_diagnostic_HTTP_requests=True,
  stderr_retained_limit_bytes=32768,stderr_total_read_cap_bytes=128*1024,stderr_observed_bytes=0,stderr_retained_bytes=0,
  stderr_base64='',stderr_retained_sha256=hashlib.sha256(b'').hexdigest(),stderr_truncated=False,stderr_excerpt='')


@pytest.fixture
def closure(tmp_path,monkeypatch):
 control=tmp_path/'control';control.mkdir();output=tmp_path/'out';output.mkdir();monkeypatch.setattr(m,'CONTROL',control);monkeypatch.setattr(m,'OUTPUT',output)
 auth=put(control/'authority.json',{'grant':True});parent=dict(source=m.CONTROLLER_REF,authority=auth,pid=10,start_ticks=20,command=['parent'])
 child=dict(source=m.CONTROLLER_REF,authority=auth,pid=11,start_ticks=21,command=['child'])
 parentref=put(control/'production.parent.launch.json',parent);childref=put(control/'inventory.launch.json',child)
 plan=dict(production_authority=auth,root_parent_launch=parentref,child_launch=childref,
  only_permitted_HOLD_error={'type':'ValueError','message':'Metadata request outside prospective UTC clock'})
 return SimpleNamespace(plan=plan,control=control,output=output,parent=parent,child=child,auth=auth)


def close_state(f,hold):
 code=2 if hold else 0;receipt=dict(status='HOLD' if hold else 'phase_complete',error=f.plan['only_permitted_HOLD_error'] if hold else None)
 put(f.output/'receipt.json',receipt);c=m.controller()
 detail=dict(source=m.CONTROLLER_REF,authority=f.auth,status='HOLD_INDEPENDENT_REVIEW' if hold else 'BOUNDED_METADATA_COMPLETE',**c.FLAGS)
 if hold:
  d=diagnostic(f.child,f.auth,2);ref=put(f.control/'inventory.diagnostic.json',d)
  df={k:d[k] for k in ('exit_code','stop_reason','stderr_observed_bytes','stderr_retained_bytes','stderr_retained_sha256')}
  df.update(diagnostic=ref,stderr_prefix_base64='',stderr_excerpt='');detail.update(error_type='MetadataChildFailure',child_failure_diagnostic=df)
 parentref=put(f.control/'production.parent.receipt.json',{'detail':detail} if hold else detail)
 exit_record=dict(source=m.CONTROLLER_REF,authority=f.auth,launch=f.plan['root_parent_launch'],terminal_receipt=parentref,
  acknowledged=True,exit_code=code,diagnostic=diagnostic(f.parent,f.auth,code))
 put(f.control/'production.parent.exit.json',exit_record);return receipt


@pytest.mark.parametrize('hold',[False,True])
def test_original_normal_success_and_exact_clock_hold_both_preserved(closure,hold):
 receipt=close_state(closure,hold);before=(closure.output/'receipt.json').read_bytes()
 proof=m.closed_original_status(closure.plan,receipt)
 assert proof['phase_status']==receipt['status'] and proof['all_original_receipts_preserved'] is True
 assert (closure.output/'receipt.json').read_bytes()==before


@pytest.mark.parametrize('error',[{'type':'ValueError','message':'another cause'},None])
def test_any_other_original_hold_cause_refused(closure,error):
 receipt=close_state(closure,True);receipt['error']=error
 with pytest.raises(ValueError,match='clock-only HOLD'):m.closed_original_status(closure.plan,receipt)


def test_clock_hold_requires_complete_original_diagnostic_and_hash(closure):
 receipt=close_state(closure,True);path=closure.control/'inventory.diagnostic.json';value=m.read(path);value['stderr_retained_sha256']='0'*64
 put(path,value)
 with pytest.raises(ValueError):m.closed_original_status(closure.plan,receipt)


def test_observer_requires_live_kernel_parent_ppid_then_retains_historical_witness(tmp_path,monkeypatch):
 c=m.controller();control=tmp_path/'control';control.mkdir();monkeypatch.setattr(m,'CONTROL',control)
 command=[sys.executable,'-c','import time;time.sleep(15)'];proc=subprocess.Popen(command)
 try:
  child=c.process_identity(proc.pid);observer=c.process_identity(os.getpid())
  put(control/'production.parent.launch.json',dict(pid=proc.pid,start_ticks=child['start_ticks'],command=command))
  given={key:observer[key] for key in ('pid','start_ticks','argv')}
  witness=m.observer_witness(given)
  assert witness['parent_ppid']==os.getpid() and witness['parent_pid']==proc.pid
  assert witness['physical_observer_script_source'] is None
  with pytest.raises(ValueError,match='Observer argv'):m.observer_witness(dict(given,argv=['wrong']))
 finally:proc.terminate();proc.wait(timeout=5)
 assert m.observer_witness(witness,allow_closed=True)==witness
 with pytest.raises(ValueError,match='live parent/observer'):m.observer_witness(given)


def test_wait_has_no_publication_or_verification_while_any_owner_is_live(monkeypatch):
 monkeypatch.setattr(m,'validate',lambda p:({},dict(maximum_wait_seconds=10800)))
 monkeypatch.setattr(m,'closed_producers',lambda p:{'all_closed':False})
 monkeypatch.setattr(m,'verify',lambda p:pytest.fail('No audit while owner live'))
 monkeypatch.setattr(m,'publish',lambda *a:pytest.fail('No runtime write while owner live'))
 with pytest.raises(ValueError,match='still running'):m.run(Path('/tmp/input'),wait=False)


def test_waited_closure_at_finite_wait_deadline_cannot_bypass_cutoff(monkeypatch):
 monkeypatch.setattr(m,'validate',lambda p:({},dict(maximum_wait_seconds=10800)))
 monkeypatch.setattr(m,'closed_producers',lambda p:{'all_closed':True})
 monkeypatch.setattr(m,'now',lambda:m.WAIT_UNTIL)
 monkeypatch.setattr(m,'verify',lambda p:pytest.fail('No audit after wait cutoff'))
 with pytest.raises(ValueError,match='Bounded acceptance wait ended'):m.run(Path('/tmp/input'),wait=True)


@pytest.fixture
def publication(captured,tmp_path,monkeypatch):
 actual=m.controller();control=tmp_path/'publication';control.mkdir();certificate_path=control/'certificate.json'
 monkeypatch.setattr(m,'CERTIFICATE',certificate_path)
 auth=put(tmp_path/'input.authority.json',{'authority':True});planref=put(tmp_path/'input.plan.json',{'plan':True})
 phase=put(captured.output/'receipt.json',dict(status='phase_complete',parent_results=captured.refs))
 parent=put(control/'parent.json',{});outer=put(control/'outer.json',{});ledgerref=m.identity(captured.ledger)
 refs=m.evidence_refs(phase,parent,outer,ledgerref)
 a=dict(source=m.identity(SOURCE),plan=planref);p={'test_plan':True};active=[False];mutate=[lambda:None]
 @contextmanager
 def packet():
  assert active[0] is False;active[0]=True
  try:yield
  finally:active[0]=False
 def guard(n,packet):
  assert active[0] and packet=='monitor' and n>0;mutate[0]()
 helper=SimpleNamespace(packet_lock=packet,guard=guard,target=lambda path,packet:path)
 class Proxy:
  def __getattr__(self,name):return getattr(actual,name)
  def validate(self,*a,**k):return {},{}
  def resources(self,*a):return helper
 monkeypatch.setattr(m,'controller',lambda:Proxy())
 monkeypatch.setattr(m,'validate',lambda path:(a,p));monkeypatch.setattr(m,'closed_producers',lambda p:{'all_closed':True})
 clock=[datetime(2026,12,11,23,tzinfo=UTC)];monkeypatch.setattr(m,'now',lambda:clock[0])
 certificate=dict(source=a['source'],acceptance_authority=auth,acceptance_plan=planref,evidence_closure=m.evidence_digest(refs),
  original_status=dict(phase_receipt=phase,parent_receipt=parent,outer_exit=outer),original_ledger=ledgerref)
 return SimpleNamespace(auth=Path(auth['path']),certificate=certificate,path=certificate_path,mutate=mutate,clock=clock,
  ledger=captured.ledger,phase=Path(phase['path']),parent=Path(parent['path']),index=Path(m.read(next(iter(captured.refs.values()))['path'])['index_payload']['path']),
  parent_record=Path(next(iter(captured.refs.values()))['path']),active=active)


@pytest.mark.parametrize('field',['ledger','phase','parent','parent_record','index'])
def test_postguard_scientific_or_terminal_mutation_refuses_publication(publication,field):
 f=publication;target=getattr(f,field);f.mutate[0]=lambda:target.write_bytes(target.read_bytes()+b' ')
 with pytest.raises(ValueError,match='binding changed'):m.publish(f.auth,f.certificate)
 assert not f.path.exists() and f.active[0] is False


def test_postguard_review_crossing_refuses_publication(publication):
 f=publication;f.mutate[0]=lambda:f.clock.__setitem__(0,m.REVIEW)
 with pytest.raises(ValueError,match='finite clock after resource guard'):m.publish(f.auth,f.certificate)
 assert not f.path.exists() and f.active[0] is False


def test_successful_counted_publication_keeps_packet_owned_through_fsync(publication,monkeypatch):
 f=publication;seen=[];monkeypatch.setattr(os,'fsync',lambda fd:seen.append(f.active[0]))
 ref=m.publish(f.auth,f.certificate)
 assert m.read(ref['path'])==f.certificate and seen==[True] and f.active[0] is False


def test_acceptance_dns_and_socket_paths_forbidden_in_disposable_process():
 code="import importlib.util,socket;s=importlib.util.spec_from_file_location('m',%r);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m.forbid_network();n=0\nfor f in [lambda:socket.getaddrinfo('invalid.example',443),lambda:socket.socket().connect(('127.0.0.1',9)),lambda:socket.socket().connect_ex(('127.0.0.1',9))]:\n try:f()\n except RuntimeError:n+=1\nassert n==3"%str(SOURCE)
 result=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,timeout=10)
 assert result.returncode==0,result.stderr.decode()


@pytest.mark.parametrize('hold',[False,True])
def test_full128_actual_task_domain_244_fixture_requests_passes_acceptance_only_verifier(closure,tmp_path,monkeypatch,hold):
 c=m.controller();grant=c.read(c.CONTROL/'authority.json');p=c.read(c.checked(grant['plan']))
 remaining=json.loads(c.checked(p['remaining_manifest']).read_text());rows=c.mixed_order(remaining['remaining_rows'])[:128]
 assert Counter(c.mode(r) for r in rows)=={'both_missing':120,'head_only':4,'fully_cached':4}
 worker=c.load(p['sources']['worker'],'_full_clock_fixture_worker');selector=c.load(p['sources']['selector'],'_full_clock_fixture_selector')
 adapter=c.load(p['sources']['legacy_adapter'],'_full_clock_fixture_capture');old=c.old_role(p).legacy();diag=old.diagnosis
 output=closure.output;(output/'parents').mkdir();(output/'indexes').mkdir();(output/'requests.jsonl').touch()
 requests={}
 for row in rows:
  raw=c.checked(row['index_payload']).read_bytes() if row['index_payload'] is not None else diag.fixture_index(row['task'])
  url=row['task']['url']
  if row['parent'] is None:
   size=max(int(line.split(b':',2)[1]) for line in raw.splitlines())+1024*1024 if row['index_payload'] else 150
   requests['HEAD',url]=diag.http_fixture(b'',size)
  if row['index_payload'] is None:requests['GET',url+'.idx']=diag.http_fixture(raw,len(raw)).replace(b'"offline-fixture"',('"'+hashlib.md5(raw).hexdigest()+'"').encode())
 monkeypatch.setattr(os,'fsync',lambda fd:None)
 spend=dict(attempts=10,body_bytes=26033,header_bytes=3980,attempt_keys=set())
 budget=c.one_pass_budget(worker,c.query_domain(rows),output,Counter(),spend,lambda incoming=0:None,244,c.time.monotonic()+30)
 proxy=c.CompatibleWorker(worker,c.role_module(p));transport=diag.fixture_transport(worker,requests);refs={}
 for row in rows:refs[row['task']['source_key']]=adapter.capture_parent(proxy,selector,row,output,budget,transport,lambda incoming=0:None)
 assert budget.new==244
 log=output/'requests.jsonl';entries=[json.loads(line) for line in log.read_text().splitlines()]
 for e in entries:e['at_utc']='2026-12-12T00:05:00+00:00' if hold else '2026-12-11T23:05:00+00:00'
 ledger(log,entries);close_state(closure,hold)
 receipt=c.receipt_value(p,grant,Path(closure.auth['path']),budget,spend,refs,'HOLD' if hold else 'phase_complete',
  closure.plan['only_permitted_HOLD_error'] if hold else None,{})
 put(output/'receipt.json',receipt)
 acceptance_plan=dict(closure.plan,production_plan=grant['plan'],remaining_manifest=p['remaining_manifest'])
 inputauth=put(tmp_path/'acceptance.authority.json',{'input':True});inputplan=put(tmp_path/'acceptance.plan.json',{'plan':True})
 a=dict(source=m.identity(SOURCE),plan=inputplan)
 class ProxyController:
  def __getattr__(self,name):return getattr(c,name)
  def validate(self,*args,**kwargs):return grant,p
  def setup(self,p):return worker,remaining,None,None,None,None
 monkeypatch.setattr(m,'controller',lambda:ProxyController())
 monkeypatch.setattr(m,'validate',lambda path:(a,acceptance_plan));monkeypatch.setattr(m,'closed_producers',lambda p:{'all_closed':True})
 monkeypatch.setattr(m,'now',lambda:datetime(2026,12,12,0,15,tzinfo=UTC))
 cert=m.verify(Path(inputauth['path']))
 assert cert['status']=='ACCEPTED_UNDER_ORIGINAL_PRODUCTION_GRANT'
 assert (cert['verified_new_parents'],cert['verified_new_queries'],cert['cumulative_metadata_queries'])==(128,244,254)
 assert (cert['total_verified_parents'],cert['remaining_parents'],cert['remaining_missing_queries'])==(137,823,1642)
 assert cert['original_status']['phase_status']==receipt['status'] and cert['original_HOLD_rewritten'] is False
 assert cert['old_parser_diagnosis']['status']==('REJECTED_ONLY_BY_LEGACY_REVIEW' if hold else 'PASS')
 assert cert['evidence_closure']['files']>=250
 assert m.read(output/'receipt.json')==receipt
 put(output/'receipt.json',dict(receipt,source_adopted=True))
 with pytest.raises(ValueError,match='typed permissions'):m.verify(Path(inputauth['path']))
 put(output/'receipt.json',dict(receipt,cumulative_metadata_attempts=253))
 with pytest.raises(ValueError,match='counters differ'):m.verify(Path(inputauth['path']))
 incomplete=dict(refs);incomplete.pop(next(iter(incomplete)))
 put(output/'receipt.json',dict(receipt,parent_results=incomplete))
 with pytest.raises(ValueError,match='Exact registered completed parent set'):m.verify(Path(inputauth['path']))
