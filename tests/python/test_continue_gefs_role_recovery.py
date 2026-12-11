"""Source-bound role recovery fixtures: retained evidence and no provider calls."""
from contextlib import contextmanager
from datetime import datetime,timezone
import ast,copy,importlib.util,json,socket,sys
from pathlib import Path
from types import SimpleNamespace
from collections import Counter
import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/continue_gefs_role_recovery.py'
spec=importlib.util.spec_from_file_location('gefs_role_recovery_test',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def put(path,value):
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value));return m.identity(path)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
 monkeypatch.setattr(socket.socket,'connect',lambda *args:pytest.fail('No test provider requests'))


@pytest.fixture
def planned(tmp_path,monkeypatch):
 control=tmp_path/'control';control.mkdir();monkeypatch.setattr(m,'CONTROL',control)
 monkeypatch.setattr(m,'now',lambda:datetime(2026,12,11,21,tzinfo=timezone.utc))
 old=m.legacy();monkeypatch.setattr(old,'terminal',lambda *args:{'unchanged_scientific_scope':True})
 root=tmp_path/'root.md';root.write_text('Fixture prospective plan')
 p=m.prepare(root);path=control/'plan.json';put(path,p);a=m.make_authority(path);put(control/'authority.json',a)
 return SimpleNamespace(p=p,a=a,path=path,auth=control/'authority.json',control=control,root=root)


def test_retained_real_pilot_proof_preserves_original_fields_costs_and_plain_role(planned):
 e=planned.p['inherited_pilot']
 assert e['totals']==dict(attempts=2,body=5209,header=796,uncertain_body=0,uncertain_header=0)
 assert e['parent']['size']==12931906 and e['selected_native_bytes']==177855
 assert e['index_payload']['bytes']==5209 and e['observed_index_etag_matches_md5'] is True
 assert e['role_signature']['terminal_token_counts']=={'ens mean':85}
 assert [part['end']-part['start']+1 for part in e['ranges']]==[96158,81697]
 assert all(part['raw'].endswith(':ens mean') for part in e['ranges'])
 assert e['original_status']=='HOLD' and e['new_recovery_network_attempts']==0
 assert m.read(e['original_receipt']['path'])['status']=='HOLD'


def test_prospective_plan_binds_new_producer_old_library_and_tightened_missing_query_grant(planned):
 a,p=m.validate(planned.auth)
 assert a['source']==p['source']==m.identity(SOURCE)
 assert p['maximum_new_attempts']==p['planned_missing_queries']==8
 assert p['unchanged_original_residual_attempt_ceiling']==16
 assert p['maximum_cumulative_metadata_attempts']==18 and p['inherited_metadata_attempts']==2
 assert p['maximum_new_owned_children']==2 and p['cumulative_owned_children_ceiling']==6
 assert p['child_address_space_bytes']==512*m.MIB and p['parent_address_space_bytes']==2*1024*m.MIB
 assert p['sources']['previous_recovery']==m.OLD_RECOVERY_REF
 assert Path(p['sources']['previous_recovery']['path']).parent!=SOURCE.parent
 assert p['output_roots']=={'inventory':str(m.META/'run=required_weather_inventory_r02')}


@pytest.mark.parametrize('key,value',[('maximum_new_attempts',9),('maximum_cumulative_metadata_attempts',20),
 ('inherited_metadata_attempts',0),('child_address_space_bytes',1024*m.MIB),('old_allowances_reset',True)])
def test_rebinding_cannot_reset_old_spend_or_expand_finite_scope(planned,key,value):
 ref=put(planned.path,dict(planned.p,**{key:value}));put(planned.auth,dict(planned.a,plan=ref))
 with pytest.raises(ValueError,match='plan or closed'):m.validate(planned.auth)


@pytest.mark.parametrize('key,value',[('source_adopted',True),('python_executable','/wrong/python'),
 ('model_fits_started',False),('expires_utc','2026-12-14T00:00:00+00:00')])
def test_authority_type_source_and_clock_cannot_change(planned,key,value):
 put(planned.auth,dict(planned.a,**{key:value}))
 with pytest.raises(ValueError,match='authority source'):m.validate(planned.auth)


def test_current_review_blocks_work_while_cleanup_can_validate_closed_evidence(planned,monkeypatch):
 monkeypatch.setattr(m,'now',lambda:m.REVIEW)
 with pytest.raises(ValueError,match='review or expiry'):m.validate(planned.auth)
 assert m.validate(planned.auth,cleanup=True)[0]==planned.a


def test_new_source_guard_and_owner_math_exactly_match_frozen_reviewed_functions():
 oldtree=ast.parse(Path(m.OLD_RECOVERY_REF['path']).read_text());newtree=ast.parse(SOURCE.read_text())
 for name in ('resource_guard','resources','owned_family','ownership','process_identity','stop_owned','drain_child','invoke'):
  old=next(node for node in oldtree.body if getattr(node,'name',None)==name)
  new=next(node for node in newtree.body if getattr(node,'name',None)==name)
  assert ast.dump(old,include_attributes=False)==ast.dump(new,include_attributes=False)


@pytest.fixture
def derived(planned,monkeypatch):
 monkeypatch.setattr(m,'save',lambda p,path,value,**kwargs:put(path,value))
 ref=m.derive_cached_pilot(planned.auth)
 return SimpleNamespace(**planned.__dict__,ref=ref)


def test_cache_derivative_is_new_distinct_evidence_with_zero_new_http(derived):
 r=m.read(derived.ref['path']);e=derived.p['inherited_pilot']
 assert r['kind']=='gefs_cached_pilot_requalification_receipt_v1' and r['status']=='phase_complete'
 assert r['original_status']=='HOLD' and r['original_failed_receipt']==e['original_receipt']
 assert r['producing_source']==r['adapter_source']==derived.p['source']==m.identity(SOURCE)
 assert r['source']==r['frozen_library_source']==derived.p['sources']['worker']
 assert r['new_attempts']==r['original_ledger_attempts']==r['reused_prior_attempts']==2
 assert r['new_recovery_network_attempts']==0 and r['ledger']==e['original_ledger']
 assert not (derived.control/'requests.jsonl').exists()
 parent=m.read(next(iter(r['parent_results'].values()))['path'])
 assert parent['index_payload']==e['index_payload'] and parent['ranges']==e['ranges']
 assert all(part['raw'].endswith(':ens mean') for part in parent['ranges'])
 assert m.read(e['original_receipt']['path'])['status']=='HOLD'
 with pytest.raises(ValueError,match='single-use'):m.derive_cached_pilot(derived.auth)


def test_unchanged_prior_loader_charges_original_ledger_exactly_once(derived):
 worker=m.load(derived.p['sources']['worker'],'_role_test_prior_worker')
 auth=dict(plan=derived.p['metadata_plan'],prior_runs=[dict(receipt=derived.ref,ledger=derived.p['inherited_pilot']['original_ledger'])])
 counts,spend,parents=worker.load_prior(m.META,auth)
 assert spend['attempts']==2 and spend['body_bytes']==5209 and spend['header_bytes']==796
 assert len(spend['attempt_keys'])==len(counts)==2 and len(parents)==1
 assert worker.exact('HEAD',derived.p['inherited_pilot']['task']['url']) in spend['attempt_keys']


@pytest.mark.parametrize('which',['producer','status','spend','ledger','old_status','raw'])
def test_cached_derivative_corruption_fails_independent_audit(derived,which):
 r=m.read(derived.ref['path'])
 if which=='producer':r['producing_source']=r['source']
 elif which=='status':r['status']='HOLD'
 elif which=='spend':r['new_recovery_network_attempts']=1
 elif which=='ledger':r['ledger']=dict(r['ledger'],sha256='0'*64)
 elif which=='old_status':r['original_status']='phase_complete'
 else:
  pref=next(iter(r['parent_results'].values()));parent=m.read(pref['path']);parent['ranges'][0]['raw']+=' malformed'
  r['parent_results'][derived.p['inherited_pilot']['task']['source_key']]=put(Path(pref['path']),parent)
 put(Path(derived.ref['path']),r)
 with pytest.raises(ValueError):m.audit_cached_pilot(derived.p,derived.auth)


def test_remaining_domain_is_exact_missing8_and_excludes_all_cached_control_queries(derived):
 old=m.legacy();op=m.read(derived.p['preceding_plan']['path']);ready={'ledger':derived.p['inherited_pilot']['original_ledger']}
 tasks=m.read(derived.p['metadata_plan']['path']);base=m.read(op['old_authority']['path'])
 keys=[r['task']['source_key'] for r in tasks['tasks'] if r['task']['source_key'] not in base['pilot_task_keys']][:8]
 domain=m.remaining_domain(tasks,{'task_keys':keys})
 assert len(domain)==8 and {method for method,url in domain}=={'HEAD','GET'}
 for row in tasks['tasks']:
  if row['task']['source_key'] in keys and row['parent'] is not None:
   assert ('HEAD',row['task']['url']) not in domain and ('GET',row['task']['url']+'.idx') not in domain
 worker=m.load(derived.p['sources']['worker'],'_role_domain_worker')
 budget=old.registered_budget(worker,domain,derived.control,Counter(),
  dict(attempts=2,body_bytes=5209,header_bytes=796,attempt_keys=set()),
  lambda **kw:pytest.fail('Unregistered cached query cannot reach guard'),8,m.time.monotonic()+60)
 cached=next(row for row in tasks['tasks'] if row['task']['source_key'] in keys and row['parent'] is not None)
 with pytest.raises(ValueError,match='Unregistered exact'):budget.before('HEAD',cached['task']['url'])
 assert budget.new==0


def test_worker_proxy_keeps_transport_budget_selector_and_original_range_records(planned):
 old=m.legacy();worker=m.load(planned.p['sources']['worker'],'_role_proxy_worker')
 selector=m.load(planned.p['sources']['selector'],'_role_proxy_selector');compat=m.role_module(planned.p)
 e=planned.p['inherited_pilot'];raw=m.checked(e['index_payload']).read_bytes();proxy=m.CompatibleWorker(worker,compat)
 assert proxy.request_once is worker.request_once and proxy.Budget is worker.Budget
 assert proxy.validate_ranges(selector,e['task'],raw,e['parent'])==selector.selected_ranges(e['task'],raw,e['parent'])==e['ranges']
 with pytest.raises(ValueError,match='ensemble role'):worker.validate_ranges(selector,e['task'],raw,e['parent'])


@pytest.fixture
def phase_fixture(derived,tmp_path,monkeypatch):
 p=copy.deepcopy(derived.p);meta=tmp_path/'metadata';meta.mkdir();output=meta/'run=required_weather_inventory_r02'
 p['output_roots']={'inventory':str(output)}
 monkeypatch.setattr(m,'META',meta);monkeypatch.setattr(m,'validate',lambda *args,**kwargs:(derived.a,p))
 original_qualification=m.qualification
 monkeypatch.setattr(m,'qualification',lambda *args:{'fixture':True})
 worker=m.load(p['sources']['worker'],'_role_phase_worker');tasks=m.read(p['metadata_plan']['path']);base=m.read(p['old_authority']['path'])
 keys=[row['task']['source_key'] for row in tasks['tasks'] if row['task']['source_key'] not in base['pilot_task_keys']][:8]
 child=dict(plan=p['metadata_plan'],source=p['sources']['worker'],limits=p['limits'],inventory_root=str(meta),
  output_root=str(output),phase='inventory',task_keys=keys,maximum_new_attempts=8,maximum_seconds=1800,
  historical_ledger_ancestry=[],prior_runs=[],**worker.FLAGS)
 spend=dict(attempts=2,body_bytes=5209,header_bytes=796,attempt_keys={worker.exact(method,p['inherited_pilot']['task']['url']+('.idx' if method=='GET' else '')) for method in ('HEAD','GET')})
 previous={p['inherited_pilot']['task']['source_key']:{}}
 monkeypatch.setattr(worker,'ancestry_counts',lambda *args:Counter())
 monkeypatch.setattr(worker,'load_prior',lambda *args:(Counter(),spend,previous))
 requests={};old=m.legacy()
 for row in tasks['tasks']:
  if row['task']['source_key'] not in keys:continue
  item=row['task'];raw=old.diagnosis.fixture_index(item)
  if row['parent'] is None:requests['HEAD',item['url']]=old.diagnosis.http_fixture(b'',150)
  if row['index_payload'] is None:requests['GET',item['url']+'.idx']=old.diagnosis.http_fixture(raw,len(raw))
 original=worker.request_once
 def local(method,url,budget,connection_factory=None):
  return original(method,url,budget,connection_factory=connection_factory or
   (lambda *args,**kwargs:old.diagnosis.FixtureConnection(requests[method,url])))
 monkeypatch.setattr(worker,'request_once',local)
 monkeypatch.setattr(m,'setup',lambda *args:(worker,tasks,{}, {},{'output_root':str(output)},child))
 monkeypatch.setattr(m,'guard_factory',lambda *args,**kwargs:lambda *args,**kwargs:None)
 @contextmanager
 def ownership(*args):yield
 monkeypatch.setattr(m,'ownership',ownership)
 monkeypatch.setattr(m,'_OFFLINE_NETWORK_FORBIDDEN',True)
 monkeypatch.setattr(m,'_TERMINATING',False)
 return SimpleNamespace(**dict(derived.__dict__,p=p,worker=worker,tasks=tasks,child=child,output=output,spend=spend,requests=requests,qualification=original_qualification))


def test_remaining_phase_with_original_frozen_transport_local_http_and_preserved_spend(phase_fixture):
 f=phase_fixture;r=m.phase(f.auth)
 assert r['status']=='phase_complete' and r['new_attempts']==8 and len(r['parent_results'])==8
 assert r['cumulative_metadata_attempts']==10 and r['cumulative_metadata_body_bytes']==r['body_bytes']+5209
 assert r['cumulative_metadata_header_bytes']==r['header_bytes']+796
 assert r['inherited_pilot_attempts']==2 and r['producing_source']==f.p['source']
 assert r['historical_ancestry_projection']['projected_exact_key_count']==8
 with pytest.raises(ValueError,match='single-use'):m.phase(f.auth)


def test_new_realguard_offline_qualification_covers_cached_plain_role_and_full8fixture(phase_fixture,monkeypatch):
 f=phase_fixture
 monkeypatch.setattr(m.resource,'getrlimit',lambda *args:(512*m.MIB,512*m.MIB))
 report=m.qualify_phase(f.auth)
 assert report['status']=='PASS_REAL_GUARDS_AND_ROLE_COMPATIBILITY'
 assert report['network_requests']==0 and report['network_connect_audit_forbidden'] is True
 assert report['inherited_actual_spend']==dict(attempts=2,body_bytes=5209,header_bytes=796,attempt_key_count=2)
 assert report['trace']['parents']==8 and report['trace']['simulated_wire_attempts']==8
 assert report['trace']['guard_calls']==23 and report['trace']['unsettled_requests']==0
 assert any(row['signature']['terminal_token_counts'].get('ens mean') for row in report['retained_real_data_regressions'])
 assert not f.output.exists()


def test_qualification_requires_actual_connection_audit_before_any_work(monkeypatch):
 monkeypatch.setattr(m,'_OFFLINE_NETWORK_FORBIDDEN',False)
 monkeypatch.setattr(m,'validate',lambda *args:pytest.fail('No work before offline network restriction'))
 with pytest.raises(ValueError,match='connection audit'):m.qualify_phase('/fixture')


def test_strict_json_refuses_duplicate_and_nonfinite_controls(tmp_path):
 p=tmp_path/'control.json'
 for raw in ('{"a":1,"a":2}','{"a":NaN}'):
  p.write_text(raw)
  with pytest.raises(ValueError):m.read(p)


@pytest.mark.parametrize('location,key,value',[
 ('receipt','source_adopted',0),('receipt','native_GRIB_GETs',False),
 ('receipt','fitting_authorized',True),('receipt','cumulative_metadata_attempts',0),
 ('receipt','cumulative_metadata_body_bytes',0),('receipt','cumulative_metadata_header_bytes',0),
 ('parent','source_adopted',0),('parent','native_GRIB_GETs',False),
 ('parent','selected_native_bytes',1),('parent','native_cache_bytes',1),
 ('parent','head_id','2'),('parent','get_kind','retained_bound_index_payload')])
def test_cached_audit_rejects_typed_flags_sizes_cumulative_costs_and_retrieval_aliases(derived,location,key,value):
 r=m.read(derived.ref['path'])
 if location=='receipt':r[key]=value
 else:
  pref=next(iter(r['parent_results'].values()));parent=m.read(pref['path'])
  if key=='head_id':parent['parent_retrieval']['request_id']=value
  elif key=='get_kind':parent['index_retrieval']['kind']=value
  else:parent[key]=value
  r['parent_results'][derived.p['inherited_pilot']['task']['source_key']]=put(Path(pref['path']),parent)
 put(Path(derived.ref['path']),r)
 with pytest.raises(ValueError):m.audit_cached_pilot(derived.p,derived.auth)


@pytest.mark.parametrize('location,key,value',[
 ('receipt','source_adopted',0),('receipt','native_GRIB_GETs',False),
 ('receipt','fitting_authorized',True),('receipt','native_download_authorized',0),
 ('parent','source_adopted',0),('parent','native_GRIB_GETs',False),
 ('parent','selected_native_bytes',1),('parent','native_cache_bytes',1)])
def test_inventory_audit_rejects_typed_flags_and_size_mutations(phase_fixture,location,key,value):
 f=phase_fixture;m.phase(f.auth);path=f.output/'receipt.json';r=m.read(path)
 if location=='receipt':r[key]=value
 else:
  pkey,pref=next(iter(r['parent_results'].items()));parent=m.read(pref['path']);parent[key]=value
  r['parent_results'][pkey]=put(Path(pref['path']),parent)
 put(path,r)
 with pytest.raises(ValueError):m.audit_inventory(f.p,f.auth)


def test_independent_inventory_audit_passes_real_frozen_transport_fixture(phase_fixture):
 f=phase_fixture;m.phase(f.auth);result=m.audit_inventory(f.p,f.auth)
 assert result['status']=='PASS' and result['parents']==8
 assert result['new_attempts']==8 and result['inherited_attempts']==2 and result['cumulative_attempts']==10


def test_inventory_audit_binds_each_retrieval_to_its_exact_request_id_method_url(phase_fixture):
 f=phase_fixture;m.phase(f.auth);path=f.output/'receipt.json';r=m.read(path)
 items=[]
 for key,ref in r['parent_results'].items():
  parent=m.read(ref['path'])
  if parent['parent_retrieval']['kind']=='current_HEAD':items.append((key,ref,parent))
 first,second=items[:2]
 # Fixture HEADs deliberately share the same headers and size. Only exact
 # ledger request->parent URL binding can detect the swapped identifier.
 first[2]['parent_retrieval']['request_id']=second[2]['parent_retrieval']['request_id']
 r['parent_results'][first[0]]=put(Path(first[1]['path']),first[2]);put(path,r)
 with pytest.raises(ValueError,match='response/header'):m.audit_inventory(f.p,f.auth)


@pytest.mark.parametrize('key,value',[('network_requests',False),('source_adopted',0),
 ('native_GRIB_GETs',False),('real_resource_guard_callback_executed',False),
 ('network_connect_audit_forbidden',False)])
def test_qualification_requires_typed_flags_actual_guards_and_network_forbidden_proof(phase_fixture,monkeypatch,key,value):
 f=phase_fixture;monkeypatch.setattr(m.resource,'getrlimit',lambda *args:(512*m.MIB,512*m.MIB))
 m.qualify_phase(f.auth)
 path=f.control/'qualification.inventory.json';q=m.read(path);q[key]=value;put(path,q)
 with pytest.raises(ValueError):f.qualification(f.p,f.auth)


def test_cli_qualification_uses_512mib_and_connection_audit_before_any_fixture(monkeypatch,capsys):
 calls=[]
 monkeypatch.setattr(m.signal,'signal',lambda *args:None)
 monkeypatch.setattr(m.resource,'setrlimit',lambda kind,value:calls.append(('memory',value)))
 monkeypatch.setattr(m,'forbid_qualification_network',lambda:calls.append(('forbid',True)))
 monkeypatch.setattr(m,'qualify_phase',lambda *args:calls.append(('qualify',True)) or {'status':'PASS_REAL_GUARDS_AND_ROLE_COMPATIBILITY'})
 monkeypatch.setattr(m,'phase',lambda *args:pytest.fail('No production from qualification mode'))
 assert m.main(['--authority','/fixture','--qualification-phase','inventory'])==0
 assert calls==[('memory',(512*m.MIB,512*m.MIB)),('forbid',True),('qualify',True)]


def test_actual_qualification_audit_hook_refuses_dns_connect_and_connect_ex_in_child():
 import subprocess
 code='''from pathlib import Path
import importlib.util,json,socket,sys
p=Path(sys.argv[1]);s=importlib.util.spec_from_file_location('offline_role_test',p)
m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m.forbid_qualification_network();refused=[]
for name,operation in [('dns',lambda:socket.getaddrinfo('example.invalid',80)),('connect',lambda:socket.socket().connect(('127.0.0.1',9))),('connect_ex',lambda:socket.socket().connect_ex(('127.0.0.1',9)))]:
 try:operation()
 except RuntimeError as error:
  assert 'forbids network' in str(error);refused.append(name)
 else:raise AssertionError('Network operation was not refused before execution')
print(json.dumps(refused))
'''
 result=subprocess.run([sys.executable,'-B','-c',code,str(SOURCE)],capture_output=True,text=True,timeout=10)
 assert result.returncode==0,result.stderr
 assert json.loads(result.stdout)==['dns','connect','connect_ex']
