"""Versioned continuation boundaries; fixtures cannot open real HTTP."""
from datetime import datetime,timedelta,timezone
import hashlib
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import continue_gefs_mean_future as m
from test_gefs_mean_control_transport import environment,Response,INDEX
from test_prepare_weather_mean_campaign import cache


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value));return m.identity(path)


def empty_state():
    return dict(recovery_check_pending=False,recovery_checks_failed=0,recovery_request_class=None,recovery_classes={},
        family_not_before_utc=None,deferred_requests={},request_holds=[],origin_holds={})


def error(key='native',*,exhausted=False,seconds=900):
    now=datetime(2026,12,10,tzinfo=timezone.utc)
    return SimpleNamespace(url='https://example.test/data'+('.idx' if key=='index' else ''),key=key,
        service_not_before_utc=(now+timedelta(seconds=seconds)).isoformat(),
        not_before_utc=None if exhausted else (now+timedelta(seconds=seconds)).isoformat(),exhausted=exhausted)


def test_latest_actual_chain_restores_all1500_requests_once():
    chain=m.ancestry(m.DEFAULT_PARENT)
    assert len(chain)==2 and chain[-1]['counters']==dict(bytes=102076900,index_bytes=2446784,
        observed_bytes=102076900,request_attempts=1500,uncertain_bytes=0)
    assert chain[0]['counters']['request_attempts']==1322
    assert m.checked(chain[-1]['ledger']).read_bytes().startswith(m.checked(chain[0]['ledger']).read_bytes())


def test_reference_oracle_is_the_frozen_v1_not_the_working_canonical():
    assert m.identity(m.REFERENCE)['sha256']=='fd22ebaa988fae36d806f73ad72c3f7dcf4a1774883a9ba1847bd633e5804d40'
    assert m.REFERENCE.resolve()!=Path(m.__file__).resolve()


def test_initial_source_limits_and_native_gate_are_nested():
    assert m.LIMITS['maximum_total_attempts']==68634 and m.LIMITS['maximum_attempts_per_request']==2
    assert 112*2*128*1024<=m.WINDOWS['index_probe']['body_bytes']
    assert m.WINDOWS['pilot']==dict(attempts=896,body_bytes=128*1024**2)
    assert m.WINDOWS['native_probe']==dict(attempts=25,body_bytes=16*1024**2)


@pytest.mark.parametrize('value',['2026-12-09T12:00:00',5,None])
def test_utc_requires_aware_explicit_timestamps(value):
    if value is None:assert m.utc().tzinfo is not None
    else:
        with pytest.raises((ValueError,TypeError)):m.utc(value)


def test_utc_converts_offset_to_same_instant():
    assert m.utc('2026-12-09T16:00:00-08:00')==datetime(2026,12,10,tzinfo=timezone.utc)


def test_prefix_proof_survives_append_but_detects_edit(tmp_path):
    ledger=tmp_path/'requests.jsonl';ledger.write_bytes(b'{"event":"marker"}\n');ref=m.identity(ledger)
    with ledger.open('ab') as stream:stream.write(b'{"event":"later"}\n')
    assert m.prefix_checked(ref)==ledger
    ledger.write_bytes(b'changed\n')
    with pytest.raises(ValueError):m.prefix_checked(ref)


def test_same_body_zero_request_generations_have_distinct_claim_tokens():
    root={'sha256':'a'};parent={'sha256':'b'}
    first=dict(root_manifest=root,parent_manifest=parent,parent_receipt={'sha256':'c'},parent_ledger={'sha256':'same'})
    second=dict(first,parent_receipt={'sha256':'d'})
    assert m.claim_token(first)!=m.claim_token(second)


def test_family_tip_refuses_sibling_but_accepts_closed_child_parent(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'FAMILY',tmp_path/'family')
    root={'sha256':'root'};parent={'sha256':'parent'};receipt={'sha256':'receipt'}
    first=m.Context(tmp_path/'first');first.runtime.mkdir();put(first.runtime/'manifest.json',{'first':True})
    manifest=dict(root_manifest=root,parent_manifest=parent,parent_receipt=receipt,parent_ledger={'sha256':'same'},ancestry=[])
    m.claim_child(first,manifest)
    sibling=m.Context(tmp_path/'sibling');sibling.runtime.mkdir();put(sibling.runtime/'manifest.json',{'sibling':True})
    with pytest.raises(ValueError,match='Stale parent'):m.claim_child(sibling,manifest)
    child=m.Context(tmp_path/'child');child.runtime.mkdir();put(child.runtime/'manifest.json',{'child':True})
    newer=dict(manifest,parent_manifest=m.identity(first.runtime/'manifest.json'),parent_receipt={'sha256':'different'})
    m.claim_child(child,newer)
    assert m.read(m.FAMILY/'tip_v2.json')['child_manifest']==m.identity(child.runtime/'manifest.json')


def test_native_probe_attempt_boundary_precedes_reservation(environment):
    e=environment;ctx=m.Context(e['root']);base=dict(bytes=0,request_attempts=0)
    budget=m.Budget(ctx,{},e['budget'].storage,'native_probe',base);budget.request_attempts=25
    with pytest.raises(m.WindowBoundary,match='attempt'):budget.before_request(e['task']['url'],0,9)
    assert not budget.pending and not budget.reservations and not e['calls']


def test_native_phase_body_boundary_is_exact(environment):
    e=environment;budget=m.Budget(m.Context(e['root']),{},e['budget'].storage,'native_probe',dict(bytes=0,request_attempts=0))
    budget.bytes=16*1024**2-10;budget.before_request(e['task']['url'],0,9)
    budget.bytes+=1
    with pytest.raises(m.WindowBoundary,match='body'):budget.before_request(e['task']['url'],0,9)


def test_pilot_reuses_probe_baseline_not_another896_allowance(environment):
    e=environment;budget=m.Budget(m.Context(e['root']),{},e['budget'].storage,'pilot',dict(bytes=0,request_attempts=0))
    budget.request_attempts=896
    with pytest.raises(m.WindowBoundary):budget.before_request(e['task']['url'],0,9)


def test_deadline_survives_window_identifiers(tmp_path):
    ctx=m.Context(tmp_path);store=m.future.original.Storage(tmp_path,m.LIMITS)
    first=m.execution_clock(ctx,store);second=m.execution_clock(ctx,store)
    assert first==second
    assert (m.utc(first['deadline_utc'])-m.utc(first['started_utc'])).total_seconds()<=86400.01


def test_stop_checked_before_any_wire_request(tmp_path):
    ctx=m.Context(tmp_path);(tmp_path/'STOP_AFTER_SETTLED_REQUEST').touch()
    with pytest.raises(m.WindowBoundary):m.before_get(ctx,dict(deadline_utc='2099-01-01T00:00:00Z'))


def test_index_success_does_not_clear_native_outage(monkeypatch):
    now=datetime(2026,12,10,tzinfo=timezone.utc);real=m.utc
    monkeypatch.setattr(m,'utc',lambda value=None:now if value is None else real(value))
    state=empty_state();m.service_failure(state,error());m.service_success(state,'index')
    assert state['recovery_check_pending'] and state['recovery_classes']['native']['pending']
    m.service_success(state,'native');assert not state['recovery_check_pending']


def test_recovery_class_failures_remain_independent(monkeypatch):
    now=datetime(2026,12,10,tzinfo=timezone.utc);real=m.utc
    monkeypatch.setattr(m,'utc',lambda value=None:now if value is None else real(value))
    state=empty_state();m.service_failure(state,error());m.service_failure(state,error('index'));m.service_success(state,'index')
    assert state['recovery_classes']['native']['pending'] and not state['recovery_classes']['index']['pending']


def test_consecutive_failed_checks_have15_30_60_backoff(monkeypatch):
    now=datetime(2026,12,10,tzinfo=timezone.utc);real=m.utc
    monkeypatch.setattr(m,'utc',lambda value=None:now if value is None else real(value))
    state=empty_state()
    for count,seconds in [(0,900),(1,1800),(2,3600),(3,3600)]:
        m.service_failure(state,error())
        assert state['recovery_checks_failed']==count
        assert m.utc(state['family_not_before_utc'])==now+timedelta(seconds=seconds)


def test_exhausted503_honors_long_server_family_deadline(monkeypatch):
    now=datetime(2026,12,10,tzinfo=timezone.utc);real=m.utc
    monkeypatch.setattr(m,'utc',lambda value=None:now if value is None else real(value))
    state=empty_state();m.service_failure(state,error(exhausted=True,seconds=7200))
    assert m.utc(state['family_not_before_utc'])==now+timedelta(hours=2)
    assert state['deferred_requests']['native']['not_before_utc'] is None


def test_valid_external_cache_at_attempt_cap_is_reused_without_get(environment,tmp_path):
    e=environment;ctx=m.Context(e['root']/'new');ctx.runtime.mkdir();external=tmp_path/'external'
    expected=e['objects'][e['task']['origin']]['objects'][e['task']['key']+'.idx']
    cache(external,e['task']['url']+'.idx',expected,INDEX)
    e['budget'].attempts[e['budget'].key(e['task']['url']+'.idx')]=2
    manifest={'cache_roots':[dict(name='external',root=str(external),layout='flat')]}
    raw,ref=m.reuse_or_fetch(ctx,manifest,e['task'],expected,e['budget'],lambda *a,**k:pytest.fail('GET'))
    assert raw==INDEX and m.checked(ref['receipt']).parent.parent==ctx.directory(e['task'])
    assert not e['calls'] and not e['budget'].request_attempts


def test_corrupt_external_cache_never_falls_back(environment,tmp_path):
    e=environment;ctx=m.Context(e['root']/'new');ctx.runtime.mkdir();external=tmp_path/'external'
    expected=e['objects'][e['task']['origin']]['objects'][e['task']['key']+'.idx']
    _,body=cache(external,e['task']['url']+'.idx',expected,INDEX);body.write_bytes(b'changed')
    with pytest.raises(ValueError):m.reuse_or_fetch(ctx,{'cache_roots':[dict(name='bad',root=str(external),layout='flat')]},e['task'],expected,e['budget'],lambda *a,**k:pytest.fail('GET'))


def test_partial_native_survives_second_field_checkpoint(environment,monkeypatch):
    e=environment;ctx=m.Context(e['root']/'new');ctx.runtime.mkdir();store=e['budget'].storage
    put(ctx.runtime/'execution_clock.json',dict(deadline_utc='2099-01-01T00:00:00Z'))
    task=e['task'];expected=e['objects'][task['origin']]['objects'][task['key']]
    own=ctx.directory(task,True);cache(own,task['url'],expected,b'S'*10,start=0,end=9)
    monkeypatch.setattr(m,'decode_field',lambda task,field,raw,evidence:dict(variable=field['short_name'],range=field,evidence=evidence,decoded=dict(value=len(raw))))
    def boundary(*args,**kwargs):raise m.WindowBoundary('second field cap')
    plan=dict(task=task,ranges=[dict(short_name='SOILW',start=0,end=9),dict(short_name='APCP',start=10,end=19)])
    with pytest.raises(m.WindowBoundary):m.process_parent(ctx,{'cache_roots':[]},plan,e['objects'],store,e['budget'],boundary)
    assert (own/'field=SOILW_completion.json').is_file() and not (own/'parent_completion.json').exists()
    assert m.retained_field_count(ctx,{})==1


def test_offline_replay_refuses_network_and_restores_socket():
    before=socket.create_connection
    with m.offline_network():
        with pytest.raises(RuntimeError,match='refuses network'):socket.create_connection(('example.invalid',80))
    assert socket.create_connection is before


def test_native_success_keys_deduplicate_retries_and_ignore_indexes(tmp_path):
    ledger=tmp_path/'requests.jsonl';events=[dict(event='request',request_id='i',url='x.idx'),dict(event='request_complete',request_id='i'),
        dict(event='request',request_id='n',url='x',byte_start=0,byte_end=9),dict(event='request_error',request_id='n'),
        dict(event='request',request_id='n',url='x',byte_start=0,byte_end=9),dict(event='request_complete',request_id='n')]
    ledger.write_text('\n'.join(json.dumps(x) for x in events)+'\n')
    assert len(m.native_success_keys(ledger,0))==1


def test_qualified_profile_requires_code_specific_schema(tmp_path):
    source=tmp_path/'source.py';source.write_text('tested source');ref=m.identity(source);root={'sha256':'root'}
    q=dict(kind='gefs_weather_producer_qualification',schema_version=1,status='qualified',root_review_approved=True,root_manifest=root,
        numerical_engine_sha256='60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb',producer_sources=[ref],
        supported_schemas=[dict(manifest_kind='gefs_future_mean_continuation_campaign',manifest_schema_version=2,
            completion_kind='gefs_future_mean_origin_candidate',completion_schema_version=2,producer_sha256=ref['sha256'])])
    assert m.qualified_profile(q,ref,root)==[ref]
    q['supported_schemas'][0]['producer_sha256']='wrong'
    with pytest.raises(ValueError,match='schema qualification'):m.qualified_profile(q,ref,root)


def test_actual635_retained_parent_records_match_their_native_evidence(tmp_path):
    chain=m.ancestry(m.DEFAULT_PARENT);root=m.read(m.checked(chain[0]['manifest']));parent=m.read(m.checked(chain[-1]['manifest']))
    manifest=dict(ancestry=chain,tasks=root['tasks'],cache_roots=parent['cache_roots'])
    inv=m.future.inventories(m.read(m.checked(root['catalogue'])))
    records,refs=m.known_records(m.Context(tmp_path),manifest,inv,decode=False)
    assert len(records)==len(refs)==635
    assert sum(record['task']['origin']=='2022-12-25' for record in records.values())==187
    assert all(len(record['fields'])==2 for record in records.values())


def test_actual_control720_is_complete_cache_only_salvage_candidate(tmp_path):
    import subprocess
    executable=Path('/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python')
    assert executable.is_file()
    script='''import sys,json
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import continue_gefs_mean_future as m
chain=m.ancestry(m.DEFAULT_PARENT)
root=m.read(m.checked(chain[0]['manifest']));parent=m.read(m.checked(chain[-1]['manifest']))
manifest=dict(cache_roots=parent['cache_roots'])
ctx=m.Context(sys.argv[2]);inv=m.future.inventories(m.read(m.checked(root['catalogue'])))
task=next(t for t in root['tasks'] if t['origin']=='2022-12-25' and t['role']=='control' and t['lead']==720)
index=m.cache_find(ctx,manifest,task,inv[task['origin']]['objects'][task['key']+'.idx'])
plan=m.future.index_record(task,*index,inv[task['origin']])
with m.offline_network():
 fields=[m.field_from_cache(ctx,manifest,task,field,inv) for field in plan['ranges']]
assert len(fields)==2 and all(fields)
print(json.dumps(dict(variables=[f['variable'] for f in fields],values=[f['decoded']['value'] for f in fields])))
'''
    result=subprocess.run([str(executable),'-B','-c',script,str(Path(m.__file__).parent),str(tmp_path)],capture_output=True,text=True,timeout=60,check=True)
    value=json.loads(result.stdout);assert set(value['variables'])=={'APCP','SOILW'} and all(x>=0 for x in value['values'])
