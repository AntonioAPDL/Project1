"""No-network successor coverage: original parsers, lifetime costs and finite stages."""
from collections import Counter
from contextlib import contextmanager
from datetime import datetime,timezone,timedelta
from pathlib import Path
from types import SimpleNamespace
import copy,importlib.util,json,os,resource,socket,ssl,subprocess,sys
import pytest
SOURCE=Path(__file__).resolve().parents[2]/'scripts/continue_gefs_successor_metadata.py'
spec=importlib.util.spec_from_file_location('successor_controller_tests',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value));return m.identity(path)

@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(socket.socket,'connect',lambda *a:pytest.fail('Provider access forbidden'))
    monkeypatch.setattr(ssl,'create_default_context',lambda:None)

@pytest.fixture(scope='module')
def original():
    ctx=m.handoff_module().context();worker=ctx.c.load(ctx.producer['sources']['worker'],'_successor_fixture_worker')
    diagnosis=ctx.c.old_role(ctx.producer).legacy().diagnosis
    return SimpleNamespace(ctx=ctx,worker=worker,diag=diagnosis,p=ctx.producer,h=m.read(m.HANDOFF))

@pytest.fixture
def rows(tmp_path,original):
    rows=[]
    for i,value in enumerate(original.ctx.manifest['remaining_rows'][:8]):
        row=copy.deepcopy(value);row['native_cache_bytes']=0;row['parent']=None
        if i<4:row['index_payload']=None
        else:
            path=tmp_path/('retained%d.idx'%i);path.write_bytes(original.diag.fixture_index(row['task']))
            row['index_payload']=m.identity(path)
        rows.append(row)
    return rows

@pytest.fixture
def captured(tmp_path,monkeypatch,original,rows):
    monkeypatch.setattr(m,'baseline',lambda:(original.ctx,original.h))
    spend=dict(attempts=254,body_bytes=685308,header_bytes=101680,attempt_keys=set())
    guards=[];output=tmp_path/'normal'
    proof=m.offline_fixture(original.p,original.worker,rows,output,Counter(),spend,m.query_domain(rows),
        lambda incoming=0:guards.append(incoming),m.time.monotonic()+60)
    refs={m.read(x)['source_key']:m.identity(x) for x in (output/'parents').iterdir()}
    return SimpleNamespace(proof=proof,rows=rows,refs=refs,output=output,guards=guards,p=original.p,worker=original.worker)


def residual(rows):
    result=[]
    for i in range(823):
        r=copy.deepcopy(rows[0 if i<819 else 4]);r['task']['source_key']='synthetic-%04d'%i
        r['task']['url']='https://noaa-gefs-pds.s3.amazonaws.com/gefs.20210101/00/pgrb2bp5/synthetic%04d'%i
        result.append(r)
    return result


def test_seven_partitions_are_disjoint_and_sample_all_available_modes(rows):
    batches=m.partition(residual(rows));assert [len(b) for b in batches]==[128]*6+[55]
    assert [len(m.query_domain(b)) for b in batches]==[252,256,256,256,256,256,110]
    assert Counter(m.mode(r) for r in batches[0][:8])==dict(both_missing=4,head_only=4)
    assert len({r['task']['source_key'] for b in batches for r in b})==823
    assert len(set.union(*(set(m.query_domain(b)) for b in batches)))==1642

@pytest.mark.parametrize('mutation',['duplicate','cached','extra','missing'])
def test_partition_rejects_wrong_parent_scope(rows,mutation):
    values=residual(rows)
    if mutation=='duplicate':values[1]=copy.deepcopy(values[0])
    elif mutation=='cached':values[0]['parent']={'size':100}
    elif mutation=='extra':values.append(copy.deepcopy(values[-1]))
    else:values.pop()
    with pytest.raises(ValueError):m.partition(values)


def test_real_frozen_capture_and_independent_science_audit(captured):
    assert captured.proof['parents']==8 and captured.proof['modes']==dict(both_missing=4,head_only=4)
    assert captured.proof['simulated_wire_attempts']==12
    assert captured.proof['independent_audit']['status']=='PASS'
    assert captured.proof['independent_audit']['totals']['uncertain_body']==0
    assert len(captured.guards)>=27

@pytest.mark.parametrize('field,value', [('source_adopted',True),('source_adopted',0),('native_GRIB_GETs',False),
    ('selected_native_bytes',1),('native_cache_bytes',True)])
def test_science_audit_refuses_typed_permissions_and_native_totals(captured,field,value):
    key=next(iter(captured.refs));path=Path(captured.refs[key]['path']);v=m.read(path)
    captured.refs[key]=put(path,dict(v,**{field:value}))
    with pytest.raises(ValueError):m.audit_records(captured.p,captured.rows,captured.refs,captured.output/'requests.jsonl')


def test_science_audit_refuses_swapped_method_request_id(captured):
    key=next(iter(captured.refs));path=Path(captured.refs[key]['path']);v=m.read(path)
    v['parent_retrieval']['request_id']=v['index_retrieval']['request_id'];captured.refs[key]=put(path,v)
    with pytest.raises(ValueError):m.audit_records(captured.p,captured.rows,captured.refs,captured.output/'requests.jsonl')


def test_science_audit_preserves_retained_index_without_get(captured):
    key=captured.rows[4]['task']['source_key'];v=m.read(captured.refs[key]['path'])
    assert v['index_retrieval']=={'kind':'retained_bound_index_payload'}
    v['index_retrieval']['kind']='current_index_GET';captured.refs[key]=put(Path(captured.refs[key]['path']),v)
    with pytest.raises((KeyError,ValueError)):m.audit_records(captured.p,captured.rows,captured.refs,captured.output/'requests.jsonl')


def test_failure_is_settled503_without_second_attempt_or_later_batch(tmp_path,monkeypatch,original,rows):
    monkeypatch.setattr(m,'baseline',lambda:(original.ctx,original.h))
    proof=m.failure_fixture(original.p,original.worker,rows[0],tmp_path/'failed',
        dict(attempts=254,body_bytes=685308,header_bytes=101680,attempt_keys=set()),lambda incoming=0:None,m.time.monotonic()+30)
    assert proof['status']=='PASS_STOP_WITHOUT_RETRY_OR_NEXT_BATCH'
    assert proof['simulated_attempts']==1 and proof['settled_503'] is True

@pytest.mark.parametrize('seed',[0,1,2])
def test_original_lifetime_cap_and_no_prospective_retry(tmp_path,original,rows,seed):
    w=original.worker;method,url=next(iter(m.query_domain(rows)));key=w.exact(method,url)
    output=tmp_path/'budget';output.mkdir();(output/'requests.jsonl').touch();calls=[]
    b=m.one_pass_budget(w,{(method,url)},output,Counter({key:seed}),
        dict(attempts=254,body_bytes=685308,header_bytes=101680,attempt_keys=set()),
        lambda incoming=0:calls.append(incoming),2,m.time.monotonic()+10)
    if seed==2:
        with pytest.raises(w.Hold):b.before(method,url)
        assert b.new==0 and calls==[]
    else:
        b.before(method,url);assert b.new==1 and b.attempts[key]==seed+1
        before=(output/'requests.jsonl').read_bytes()
        with pytest.raises(ValueError,match='retry refused'):b.before(method,url)
        assert len(calls)==1 and (output/'requests.jsonl').read_bytes()==before

@pytest.mark.parametrize('part', ['attempts','body','header','expired','spent','maximum'])
def test_original_caps_cannot_be_reset_in_new_namespace(tmp_path,original,rows,part):
    w=original.worker;query=('GET',rows[0]['task']['url']+'.idx');key=w.exact(*query)
    out=tmp_path/'b';out.mkdir();(out/'requests.jsonl').touch();calls=[]
    prior=dict(attempts=254,body_bytes=685308,header_bytes=101680,attempt_keys=set());limit=1;deadline=m.time.monotonic()+10
    if part=='attempts':prior['attempts']=1896
    elif part=='body':prior['body_bytes']=128*m.MIB
    elif part=='header':prior['header_bytes']=32*m.MIB
    elif part=='expired':deadline=m.time.monotonic()-1
    elif part=='spent':prior['attempt_keys']={key}
    else:limit=0
    b=m.one_pass_budget(w,{query},out,Counter(),prior,lambda incoming=0:calls.append(incoming),limit,deadline)
    with pytest.raises(w.Hold):b.before(*query)
    assert b.new==0 and (out/'requests.jsonl').read_bytes()==b'' and calls==[]

@pytest.mark.parametrize('method,url', [('POST','https://noaa-gefs-pds.s3.amazonaws.com/no.idx'),
 ('GET','https://evil.invalid/no.idx'),('GET','https://noaa-gefs-pds.s3.amazonaws.com/no'),
 ('GET','https://noaa-gefs-pds.s3.amazonaws.com/no.idx?alias=1')])
def test_query_domain_refusal_precedes_guard_event_wire(tmp_path,original,rows,method,url):
    out=tmp_path/'b';out.mkdir();(out/'requests.jsonl').touch();calls=[]
    b=m.one_pass_budget(original.worker,m.query_domain(rows),out,Counter(),
        dict(attempts=254,body_bytes=685308,header_bytes=101680,attempt_keys=set()),
        lambda incoming=0:calls.append(incoming),12,m.time.monotonic()+10)
    with pytest.raises(ValueError,match='Unregistered'):b.before(method,url)
    assert b.new==0 and calls==[] and (out/'requests.jsonl').read_bytes()==b''


def test_full_replay_projection_retains_registered_counts_and_releases_others(original,rows):
    w=original.worker;domain=m.query_domain(rows);history=Counter({'irrelevant older ranged key':2})
    history.update({w.exact(*query):i%2 for i,query in enumerate(domain)})
    projected,actual,proof=m.project(w,history,dict(attempt_keys=set()),rows)
    assert actual==domain and len(projected)==12 and not history
    assert proof['full_key_count']==13 and proof['projected_key_count']==12
    assert proof['full_ancestry_replayed_before_projection'] is True


def test_previously_spent_and_exhausted_projection_refuse(original,rows):
    w=original.worker;key=w.exact(*next(iter(m.query_domain(rows))))
    with pytest.raises(ValueError):m.project(w,Counter({key:2}),dict(attempt_keys=set()),rows)
    with pytest.raises(ValueError):m.project(w,Counter(),dict(attempt_keys={key}),rows)

@pytest.mark.parametrize('value',[True,1.0])
def test_typed_recursive_semantics_reject_bool_int_float_masquerades(value):
    assert not m.same(dict(children=1),dict(children=value))


def test_frozen_handoff_replay_copy_differs_only_registry_binding_and_source_role():
    import ast
    old=ast.parse(Path(m.HANDOFF_SOURCE['path']).read_text());new=ast.parse(SOURCE.read_text())
    a=next(x for x in old.body if isinstance(x,ast.FunctionDef) and x.name=='prepare')
    b=next(x for x in new.body if isinstance(x,ast.FunctionDef) and x.name=='_baseline_replay')
    # The code is a deliberately auditable historical copy. Normalize only its
    # entry/context and frozen source/flags role; registry is this module's
    # strict3+7 function rather than a monkeypatch of the original global.
    x=ast.unparse(a).replace('def prepare(', 'def _baseline_replay(').replace('ctx or context()', 'ctx or handoff_module().context()')
    x=x.replace('source=identity(Path(__file__).resolve())','source=HANDOFF_SOURCE').replace('**FLAGS','**handoff_module().FLAGS')
    assert ast.dump(ast.parse(x),include_attributes=False)==ast.dump(ast.parse(ast.unparse(b)),include_attributes=False)


def test_registry_allows_only_contiguous_registered_runs_and_exact_ledgers(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'META',tmp_path)
    roots=[]
    for name in ('run=old1','run=old2','run=old3'):
        p=tmp_path/name;p.mkdir();(p/'requests.jsonl').touch();roots.append(p)
    runs=[dict(directory=str(p)) for p in roots[:2]]
    assert m.registry(runs,roots[2])==0
    p=m.output_path(1);p.mkdir();(p/'requests.jsonl').touch();assert m.registry(runs,roots[2])==1
    q=m.output_path(3);q.mkdir();(q/'requests.jsonl').touch()
    with pytest.raises(ValueError,match='gap'):m.registry(runs,roots[2])

@pytest.mark.parametrize('mutation',['unknown','nested','missing','symlink','hardlink'])
def test_registry_rejects_unknown_or_aliased_physical_ledger(tmp_path,monkeypatch,mutation):
    monkeypatch.setattr(m,'META',tmp_path);roots=[]
    for i in range(3):
        p=tmp_path/('run=old%d'%i);p.mkdir();(p/'requests.jsonl').touch();roots.append(p)
    if mutation=='unknown':(tmp_path/'run=unknown').mkdir()
    elif mutation=='nested':(roots[0]/'extra').mkdir();(roots[0]/'extra/requests.jsonl').touch()
    elif mutation=='missing':(roots[0]/'requests.jsonl').unlink()
    elif mutation=='symlink':(roots[0]/'requests.jsonl').unlink();(roots[0]/'requests.jsonl').symlink_to(roots[1]/'requests.jsonl')
    else:os.link(roots[0]/'requests.jsonl',tmp_path/'alias')
    with pytest.raises(ValueError):m.registry([dict(directory=str(p)) for p in roots[:2]],roots[2])


def test_identity_and_witness_reject_hardlinks_and_rewrites_with_restored_mtime(tmp_path):
    p=tmp_path/'evidence';p.write_bytes(b'one');refs=[m.identity(p)];before=m.stamps(refs)
    old=p.stat();p.write_bytes(b'two');os.utime(p,ns=(old.st_atime_ns,old.st_mtime_ns))
    assert before[str(p)]!=m.stamps(refs)[str(p)]
    os.link(p,tmp_path/'alias')
    with pytest.raises(ValueError):m.identity(p)


def test_offline_audit_hook_blocks_dns_connect_and_connect_ex_in_real_child():
    code="import importlib.util,socket; s=importlib.util.spec_from_file_location('m',%r);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m.forbid_qualification_network(); n=0\nfor f in [lambda:socket.getaddrinfo('example.invalid',443),lambda:socket.socket().connect(('127.0.0.1',9)),lambda:socket.socket().connect_ex(('127.0.0.1',9)),lambda:socket.gethostbyname('example.invalid'),lambda:socket.gethostbyaddr('127.0.0.1')]:\n try:f()\n except RuntimeError:n+=1\nassert n==5"%str(SOURCE)
    result=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,timeout=10)
    assert result.returncode==0,result.stderr.decode()

@pytest.mark.parametrize('mode',[['--qualify-child'],['--batch-child','1']])
def test_real_child_kernel_memory_and_file_limits(mode):
    code="""import importlib.util,resource
s=importlib.util.spec_from_file_location('m',%r);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
def check(*args):
 assert resource.getrlimit(resource.RLIMIT_AS)==(512*m.MIB,512*m.MIB)
 assert resource.getrlimit(resource.RLIMIT_FSIZE)==(64*m.MIB,64*m.MIB)
 return {'status':'phase_complete'}
m.qualify_phase=check;m.phase=check
raise SystemExit(m.main(['--authority','/tmp/no-authority',*%r]))
"""%(str(SOURCE),mode)
    result=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,timeout=10)
    assert result.returncode==0,result.stderr.decode()


def test_failed_first_child_never_launches_a_second_batch(tmp_path,monkeypatch):
    control=tmp_path/'control';control.mkdir();monkeypatch.setattr(m,'CONTROL',control)
    p=dict(source={'fixture':True});a=dict(mode='production',source=p['source'],timing_assessment={'fixture':True});calls=[];published=[]
    monkeypatch.setattr(m,'validate',lambda *a,**k:(globals_a,p))
    globals_a=a
    monkeypatch.setattr(m,'now',lambda:datetime(2026,12,11,23,tzinfo=timezone.utc))
    monkeypatch.setattr(m,'identity',lambda path:dict(path=str(path),bytes=1,sha256='a'*64))
    monkeypatch.setattr(m,'save',lambda p,path,value,**k:published.append(value))
    monkeypatch.setattr(m,'prior_state',lambda *a,**k:(None,None,{}, {}, []))
    monkeypatch.setattr(m,'validate_timing',lambda *a:dict(projected_total_seconds=100))
    def invoke(*a,**k):calls.append(k['number']);raise ValueError('settled503 failure')
    monkeypatch.setattr(m,'invoke',invoke)
    value=m.run(control/'production.authority.json')
    assert calls==[1] and value['status']=='HOLD_INDEPENDENT_REVIEW' and value['completed_batch_numbers']==[]


def test_guard_rechecks_review_and_acquisition_deadline_after_slow_scan(monkeypatch,tmp_path):
    helper=SimpleNamespace()
    @contextmanager
    def lock():yield
    helper.packet_lock=lock
    p={};session=SimpleNamespace(guard=lambda incoming:None)
    monkeypatch.setattr(m,'resources',lambda p:helper);monkeypatch.setattr(m,'validate',lambda *a:None)
    ticks=iter([datetime(2026,12,12,20,tzinfo=timezone.utc)])
    monkeypatch.setattr(m,'now',lambda:next(ticks))
    with pytest.raises(ValueError,match='review/expiry'):m.guard_factory(tmp_path/'a',p,session)()
    monkeypatch.setattr(m,'now',lambda:datetime(2026,12,11,23,tzinfo=timezone.utc))
    with pytest.raises(ValueError,match='deadline'):m.guard_factory(tmp_path/'a',p,session,deadline=m.time.monotonic()+20)()


def test_helper_instance_is_reused_for_same_source_transaction(monkeypatch):
    made=[]
    helper=SimpleNamespace(ROOT=m.ROOT,AUTHORITY=m.CONTROL/'resource.authorization.json',EXPIRES=m.EXPIRY.isoformat())
    module=SimpleNamespace(make_helper=lambda:made.append(helper) or helper)
    monkeypatch.setattr(m,'load',lambda *a:module);monkeypatch.setattr(m,'_HELPERS',{})
    p=dict(sources=dict(resources=dict(path='/fixture/source',sha256='a'*64)))
    assert m.resources(p) is m.resources(p) is helper and len(made)==1


def test_all823_local_parents_reach_exact_lifetime1896_without_counter_reset(tmp_path,monkeypatch,original):
    # Suppress physical fsync latency only in this private fixture; the real
    # production library and HTTP parser/ledger/scientific checks stay intact.
    monkeypatch.setattr(os,'fsync',lambda fd:None)
    monkeypatch.setattr(m,'baseline',lambda:(original.ctx,original.h))
    values=copy.deepcopy(m.rows_for(original.ctx,original.h))
    for i,row in enumerate(values):
        row['native_cache_bytes']=0
        if row['index_payload'] is not None:
            path=tmp_path/('retained-full-%d.idx'%i);path.write_bytes(original.diag.fixture_index(row['task']))
            row['index_payload']=m.identity(path)
    ordered=[r for batch in m.partition(values) for r in batch]
    proof=m.offline_fixture(original.p,original.worker,ordered,tmp_path/'all823',Counter(),
        dict(attempts=254,body_bytes=685308,header_bytes=101680,attempt_keys={'old-request-%03d'%i for i in range(254)}),
        m.query_domain(ordered),lambda incoming=0:None,m.time.monotonic()+120)
    assert proof['parents']==823 and proof['simulated_wire_attempts']==1642
    assert 254+proof['simulated_wire_attempts']==1896
    assert proof['independent_audit']['totals']['uncertain_body']==0
    assert proof['simulated_body_bytes']+685308<128*m.MIB
    assert proof['simulated_header_bytes']+101680<32*m.MIB

@pytest.fixture
def timing_fixture(tmp_path,monkeypatch,original,rows):
    control=tmp_path/'control';control.mkdir();monkeypatch.setattr(m,'CONTROL',control)
    p=dict(source={'fixture':'source'},handoff={'fixture':'handoff'});put(control/'plan.json',p)
    q=dict(complete_guard_seconds=[1.0]*28,complete_guard_calls=28,cold_setup_seconds=100.0,total_seconds=150.0)
    qref=put(control/'qualification.json',q)
    h=copy.deepcopy(original.h);ledger=tmp_path/'timing.ledger';ledger.write_text('fixture')
    h['prior_runs'][2]['ledger']=m.identity(ledger)
    monkeypatch.setattr(m,'qualification_proof',lambda *a,**k:q)
    monkeypatch.setattr(m,'baseline',lambda:(original.ctx,h))
    monkeypatch.setattr(m,'rows_for',lambda *a:residual(rows))
    monkeypatch.setattr(m,'request_durations',lambda path:dict(HEAD=[5.0]*124,GET=[4.0]*120))
    clock=datetime(2026,12,11,23,tzinfo=timezone.utc);monkeypatch.setattr(m,'now',lambda:clock)
    return SimpleNamespace(p=p,q=q,qref=qref,clock=clock)


def test_timing_estimator_prices_all_callbacks_requests_and_full_cold_setup(timing_fixture):
    t=timing_fixture;v=m.timing_value(t.p,t.qref,t.clock)
    assert [x['complete_resource_callbacks'] for x in v['batches']]==[510,518,518,518,518,518,225]
    assert sum(x['HEADs'] for x in v['batches'])==823
    assert sum(x['index_GETs'] for x in v['batches'])==819
    assert v['cold_setup_bound_seconds']==125 and v['complete_guard_cost']==1.1
    assert v['batches'][0]['projected_seconds']==510*1.1+128*5+124*4+125+180
    assert v['status']=='PASS_PRESPECIFIED_DESCRIPTIVE_BOUNDS'


def test_timing_gate_refuses_slow128_batches_without_widening_caps(timing_fixture):
    t=timing_fixture;t.q['complete_guard_seconds']=[20.0]*28
    v=m.timing_value(t.p,t.qref,t.clock)
    assert v['status']=='REFUSED_PRESPECIFIED_BOUNDS'
    assert not all(x['fits7200'] for x in v['batches']) and v['policy']['per_child_seconds']==7200
    ref=put(m.CONTROL/'timing.assessment.json',v)
    with pytest.raises(ValueError,match='fit unchanged'):m.validate_timing(t.p,ref)

@pytest.mark.parametrize('bad',[None,0,True,float('nan')])
def test_timing_cannot_omit_or_fake_complete_cold_setup(timing_fixture,bad):
    t=timing_fixture;t.q['cold_setup_seconds']=bad
    with pytest.raises((ValueError,TypeError)):m.timing_value(t.p,t.qref,t.clock)


def test_timing_rejects_rebound_query_cost_or_callback_count(timing_fixture):
    t=timing_fixture;v=m.timing_value(t.p,t.qref,t.clock);v['batches'][0]['HEADs']=127
    ref=put(m.CONTROL/'timing.assessment.json',v)
    with pytest.raises(ValueError):m.validate_timing(t.p,ref)
    t.q['complete_guard_calls']=27
    with pytest.raises(ValueError):m.timing_value(t.p,t.qref,t.clock)


def test_request_timing_uses_actual_closed244_ledger(original):
    values=m.request_durations(Path(original.h['prior_runs'][2]['ledger']['path']))
    assert len(values['HEAD'])==124 and len(values['GET'])==120
    assert m.nearest_rank(values['HEAD'],.95)==pytest.approx(5.236931)
    assert m.nearest_rank(values['GET'],.95)==pytest.approx(4.757418)


def test_authority_binds_exact_resource_authority_bytes(tmp_path,monkeypatch):
    control=tmp_path/'control';control.mkdir();monkeypatch.setattr(m,'CONTROL',control)
    resourcepath=control/'resource.authorization.json';put(resourcepath,dict(created_utc='original'))
    p=dict(source={'fixture':True},prior_failed_qualification={'fixture':'closedzeroHTTP'},prior_closed_r02_qualification={'fixture':'closedfailedr02'});planpath=control/'plan.json';put(planpath,p)
    monkeypatch.setattr(m,'resources',lambda p:SimpleNamespace(AUTHORITY=resourcepath))
    first=m.make_authority(planpath);put(resourcepath,dict(created_utc='rebound'))
    second=m.make_authority(planpath)
    assert not m.same(first,second) and first['resource_authority']!=second['resource_authority']


def test_production_factory_requires_closed_qualification_and_explicit_timing(tmp_path,monkeypatch):
    plan=tmp_path/'p.json';put(plan,{})
    calls=[]
    monkeypatch.setattr(m,'qualification_proof',lambda *a,**k:calls.append(('q',k)))
    def timing(*args):calls.append(('timing',{}));raise ValueError('timing not approved')
    monkeypatch.setattr(m,'validate_timing',timing)
    with pytest.raises(ValueError,match='not approved'):m.make_authority(plan,mode='production',qualification={'q':1},timing=None)
    assert calls==[('q',dict(require_parent_closed=True)),('timing',{})]


def test_main_installs_parent_sigterm_handler_to_close_owned_child(monkeypatch):
    signals=[]
    monkeypatch.setattr(m.signal,'signal',lambda *a:signals.append(a))
    monkeypatch.setattr(m.resource,'setrlimit',lambda *a:None)
    monkeypatch.setattr(m.resource,'getrlimit',lambda *a:(2048*m.MIB,2048*m.MIB))
    monkeypatch.setattr(m,'run',lambda p:dict(status='HOLD_INDEPENDENT_REVIEW'))
    assert m.main(['--run','--authority','/tmp/no-runtime'])==2
    assert (m.signal.SIGTERM,m.terminate_owned_child) in signals


def test_failure_diagnostic_survives_exit_publication_refusal(tmp_path,monkeypatch):
    control=tmp_path/'control';control.mkdir();monkeypatch.setattr(m,'CONTROL',control)
    monkeypatch.setattr(m,'now',lambda:datetime(2026,12,11,23,tzinfo=timezone.utc))
    calls=[];p=dict(source={'fixture':'source'})
    def save(p,path,value,**kwargs):
        calls.append(Path(path).name)
        if Path(path).name.endswith('.exit.json'):raise ValueError('monitor cap')
    monkeypatch.setattr(m,'save',save);monkeypatch.setattr(m,'identity',lambda path:dict(path=str(path),bytes=1,sha256='a'*64))
    proc=SimpleNamespace(pid=123,stderr=None,poll=lambda:2)
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**k:proc)
    def process(pid):
        command=[sys.executable,'-B',str(SOURCE),'--authority','/tmp/authority','--batch-child','1']
        return dict(exists=True,alive=True,pid=pid,start_ticks=44,argv=command)
    monkeypatch.setattr(m,'process_identity',process)
    diagnostic=dict(stop_reason=None,stderr_observed_bytes=9,stderr_retained_bytes=9,
        stderr_retained_sha256='b'*64,stderr_base64='ZXhpdDI=',stderr_excerpt='original503')
    monkeypatch.setattr(m,'drain_child',lambda *a:(2,diagnostic))
    with pytest.raises(m.MetadataChildFailure) as caught:m.invoke('/tmp/authority',p,number=1)
    detail=caught.value.child_failure_diagnostic
    assert detail['exit']['exit_code']==2 and detail['stderr_excerpt']=='original503'
    assert detail['publication_error']['message']=='monitor cap'


def test_missing_earlier_batch_blocks_later_current_ordinal(tmp_path,monkeypatch,original):
    monkeypatch.setattr(m,'META',tmp_path);monkeypatch.setattr(m,'baseline',lambda:(original.ctx,original.h))
    monkeypatch.setattr(m,'registry',lambda *a:0)
    with pytest.raises(ValueError,match='Missing earlier'):
        m.prior_state(original.p,{},tmp_path/'authority',current=3,replay=False)


def test_closed_failed_batch_blocks_later_transition(tmp_path,monkeypatch,original):
    monkeypatch.setattr(m,'META',tmp_path);monkeypatch.setattr(m,'baseline',lambda:(original.ctx,original.h))
    monkeypatch.setattr(m,'registry',lambda *a:1)
    m.output_path(1).mkdir();(m.output_path(1)/'requests.jsonl').touch()
    monkeypatch.setattr(m,'check_receipt',lambda *a:(_ for _ in ()).throw(ValueError('Prior HOLD cannot become success')))
    with pytest.raises(ValueError,match='Prior HOLD'):
        m.prior_state(original.p,{},tmp_path/'authority',current=2,replay=False)


def test_bounded_json_reader_refuses_changed_raw_before_parse(tmp_path,monkeypatch):
    path=tmp_path/'evidence.json';path.write_text('{"value":1}')
    original=m.identity(path);monkeypatch.setattr(m,'identity',lambda p:original)
    path.write_text('{"value":2}')
    with pytest.raises(ValueError,match='bytes changed before parse'):m.read(path)


def test_capacity_preserves_every_unchanged_frozen_r02_algorithm_and_limit():
    import ast
    old_path=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_successor_r02_controller_20261211/scripts/continue_gefs_successor_metadata.py')
    assert m.identity(old_path)==dict(path=str(old_path),bytes=77328,sha256='e4261721716ddaadbe384bd3bc1673969c928bebee5ca734c24092750b97b2a2')
    old=ast.parse(old_path.read_text());new=ast.parse(SOURCE.read_text())
    allowed={'output_path','_plan_value','make_authority','validate','main','prepare_storage','validate_storage','closed_r02_qualification'}
    before={x.name:ast.dump(x,include_attributes=False) for x in old.body if isinstance(x,(ast.FunctionDef,ast.ClassDef)) and x.name not in allowed}
    after={x.name:ast.dump(x,include_attributes=False) for x in new.body if isinstance(x,(ast.FunctionDef,ast.ClassDef)) and x.name not in allowed}
    assert before==after
    assert m.ROOT==Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_retry_20261211_r01')
    assert m.CONTROL.name=='metadata_capacity_r01' and m.output_path(1).name=='run=metadata_capacity_r01_batch01'
    assert m.REVIEW==datetime(2026,12,12,20,tzinfo=timezone.utc) and m.EXPIRY==datetime(2026,12,12,21,tzinfo=timezone.utc)


def test_capacity_authority_keeps_both_prior_qualifications_without_new_http_allowance(tmp_path,monkeypatch):
    control=tmp_path/'control';control.mkdir();monkeypatch.setattr(m,'CONTROL',control)
    resourcepath=control/'resource.authorization.json';put(resourcepath,dict(fixture=True))
    proof=dict(status='FAILED_OFFLINE_BEFORE_FIXTURE',new_HTTP_requests=0,prior_failed_successor_children=1)
    planpath=control/'plan.json';put(planpath,dict(prior_failed_qualification=proof,prior_closed_r02_qualification={'fixture':'failedr02'}))
    monkeypatch.setattr(m,'resources',lambda p:SimpleNamespace(AUTHORITY=resourcepath))
    a=m.make_authority(planpath)
    assert a['prior_failed_qualification']==proof and a['maximum_total_children']==8
    assert a['prior_failed_successor_children']==2 and a['total_successor_lineage_ceiling']==10
    assert a['original_bounded_children']==3 and a['total_lineage_ceiling']==13
    assert a['old_allowances_reset'] is False and a['native_GRIB_GETs']==0


def test_storage_projection_requires_exact_counted_artifact_before_production(tmp_path,monkeypatch):
    control=tmp_path/'control';control.mkdir();monkeypatch.setattr(m,'CONTROL',control)
    p=dict(sources=dict(resources={'fixture':'source'}));p_ref=put(control/'plan.json',p)
    q={'fixture':'qualifiedcurrentcallback'};report=dict(status='PASS_TOTAL_REMAINING_STORAGE_RESERVED',meta_limit=24*m.MIB)
    calls=[]
    module=SimpleNamespace(validate_storage_assessment=lambda ref,plan,qualification:calls.append((ref,plan,qualification)) or report)
    monkeypatch.setattr(m,'load',lambda *a:module)
    with pytest.raises(ValueError):m.validate_storage(p,None,q)
    wrong=put(control/'wrong.json',report)
    with pytest.raises(ValueError):m.validate_storage(p,wrong,q)
    correct=put(control/'storage.assessment.json',report)
    assert m.validate_storage(p,correct,q)==report and calls==[(correct,p_ref,q)]


def test_total_storage_projection_cannot_be_replaced_by_timing_pass(tmp_path,monkeypatch):
    path=tmp_path/'plan.json';put(path,dict(prior_failed_qualification={},prior_closed_r02_qualification={}))
    calls=[]
    monkeypatch.setattr(m,'qualification_proof',lambda *a,**k:calls.append('qualified'))
    monkeypatch.setattr(m,'validate_timing',lambda *a:calls.append('timingPASS'))
    def refuse(*args):calls.append('storageREFUSE');raise ValueError('Joint ancillary reservation does not fit')
    monkeypatch.setattr(m,'validate_storage',refuse)
    with pytest.raises(ValueError,match='Joint ancillary'):
        m.make_authority(path,mode='production',qualification={'q':1},timing={'t':1},storage={'s':1})
    assert calls==['qualified','timingPASS','storageREFUSE']


def test_qual_authority_cannot_carry_storage_or_other_production_permissions(tmp_path):
    path=tmp_path/'plan.json';put(path,{})
    with pytest.raises(ValueError,match='no production permission'):
        m.make_authority(path,storage={'pretend':'storagePASS'})


def test_actual_closed_r02_is_preserved_as_failed_zero_http_not_pass():
    value=m.closed_r02_qualification()
    assert value['status']=='HOLD_PRESERVED_NOT_QUALIFIED' and value['qualification_PASS'] is False
    assert value['HTTP_requests']==0 and value['local_transport_started'] is False and value['production_started'] is False
    assert value['fixture_function_entered'] is True and value['fixture_directory_created'] is False
    assert value['default_resource_constructor_completed'] is True and value['fixture_HTTP_requests']==0
    assert len(value['controls'])==11 and len(value['closed_processes'])==3
    assert all(p['closed'] is True for p in value['closed_processes'])
    assert value['failed_qualification_children']==1 and value['old_allowances_reset'] is False

@pytest.mark.parametrize('target,mutation', [('parent','falseHTTP'),('parent','PASS'),('parent','stderr'),
    ('outer','success'),('authority','production')])
def test_closed_r02_semantics_refuse_rebound_failure_or_zero_http(target,mutation,monkeypatch):
    original=m.read
    def altered(path):
        value=copy.deepcopy(original(path));name=Path(path).name
        if target=='parent' and name=='qualification.parent.receipt.json':
            if mutation=='falseHTTP':value['scientific_HTTP_requests']=False
            elif mutation=='PASS':value['detail']['status']='QUALIFIED_AWAITING_SEPARATE_PRODUCTION_GRANT'
            else:value['detail']['child_failure_diagnostic']['stderr_prefix_base64']='ZmFrZQ=='
        elif target=='outer' and name=='qualification.outer.cleanup.json':value['detail']['status']='PARENT_EXITED'
        elif target=='authority' and name=='qualification.authority.json':value['mode']='production'
        return value
    monkeypatch.setattr(m,'read',altered)
    with pytest.raises(ValueError):m.closed_r02_qualification()


def test_closed_r02_refuses_live_prior_child(monkeypatch):
    actual=m.process_identity
    launch=m.read(m.R02_CONTROL/'qualification.child.launch.json')
    def process(pid):
        if pid==launch['pid']:
            return dict(alive=True,exists=True,pid=pid,start_ticks=launch['start_ticks'],argv=launch['command'])
        return actual(pid)
    monkeypatch.setattr(m,'process_identity',process)
    with pytest.raises(ValueError,match='still active'):m.closed_r02_qualification()


def test_closed_r02_refuses_unknown_or_missing_control_registration(monkeypatch):
    controls=dict(m.R02_CONTROLS);controls.pop('plan.json');monkeypatch.setattr(m,'R02_CONTROLS',controls)
    with pytest.raises(ValueError,match='controls changed'):m.closed_r02_qualification()


def test_storage_validator_returning_hold_can_never_grant_production(tmp_path,monkeypatch):
    control=tmp_path/'control';control.mkdir();monkeypatch.setattr(m,'CONTROL',control)
    p=dict(sources=dict(resources={'fixture':'source'}));put(control/'plan.json',p)
    ref=put(control/'storage.assessment.json',dict(status='HOLD'))
    module=SimpleNamespace(validate_storage_assessment=lambda *a:dict(status='HOLD'))
    monkeypatch.setattr(m,'load',lambda *a:module)
    with pytest.raises(ValueError,match='did not pass'):m.validate_storage(p,ref,{'qualification':'ref'})
