"""Continuation invariants with real durable Budget, exact caches and no HTTP."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import continue_gefs_mean_future as m
from test_gefs_mean_control_transport import environment, Response, INDEX
from test_prepare_weather_mean_campaign import cache


def test_closed_failed_ancestor_restores_exact_prefix_once(tmp_path):
    ancestor=m.failed_ancestor(); raw=m.checked(ancestor['ledger']).read_bytes()
    (tmp_path/'requests.jsonl').write_bytes(raw)
    store=m.future.original.Storage(tmp_path,m.LIMITS)
    budget=m.Budget(tmp_path,m.LIMITS,store,'native',settle_abandoned=False)
    assert m.future.counters(budget)==ancestor['counters']
    assert budget.request_attempts==1322 and budget.bytes==85252980
    assert budget.uncertain_bytes==0 and not budget.pending
    assert all(count==1 for count in budget.attempts.values())


def test_probe_wire_boundary_is_pre_reservation(tmp_path):
    budget=m.Budget(tmp_path,m.LIMITS,m.future.original.Storage(tmp_path,m.LIMITS),'native',probe=True)
    budget.new_requests=25
    with pytest.raises(m.ProbeBoundary,match='wire-attempt'):
        budget.before_request('https://example.test/file',0,9)
    assert budget.request_attempts==0 and not budget.pending and not budget.reservations


def test_probe_body_exact_boundary(tmp_path):
    budget=m.Budget(tmp_path,m.LIMITS,m.future.original.Storage(tmp_path,m.LIMITS),'native',probe=True)
    budget.bytes=16*1024**2-10
    budget.before_request('https://example.test/file',0,9)
    budget.bytes+=1
    with pytest.raises(m.ProbeBoundary,match='additional-body'):
        budget.before_request('https://example.test/file',0,9)
    assert not budget.pending and not budget.reservations


def test_second_failure_cannot_reset_lifetime_allowance(environment):
    env=environment; budget=env['budget']; url=env['task']['url']
    budget.attempts[budget.key(url,0,9)]=2
    with pytest.raises(ValueError,match='lifetime attempt'):
        budget.before_request(url,0,9)
    assert not env['calls']


def test_family_child_claim_is_idempotent_but_sibling_refused(tmp_path,monkeypatch):
    child=tmp_path/'child';child.mkdir(); (child/'manifest.json').write_text('{}')
    monkeypatch.setattr(m,'RUNTIME',child);monkeypatch.setattr(m,'FAMILY',tmp_path/'family')
    manifest={'ancestor':{'ledger':{'path':'old','sha256':'f'*64,'bytes':1}}}
    first=m.claim_child(manifest);assert m.claim_child(manifest)==first
    sibling=tmp_path/'sibling';sibling.mkdir();(sibling/'manifest.json').write_text('{}')
    monkeypatch.setattr(m,'RUNTIME',sibling)
    with pytest.raises(ValueError,match='Another child'):
        m.claim_child(manifest)


def test_family_lock_excludes_competing_worker(tmp_path,monkeypatch):
    import fcntl
    child=tmp_path/'child';child.mkdir(); (child/'manifest.json').write_text('{}')
    family=tmp_path/'family';family.mkdir()
    claim=family/'claim.json';claim.write_text(json.dumps({'child_manifest':m.identity(child/'manifest.json')}))
    monkeypatch.setattr(m,'RUNTIME',child);monkeypatch.setattr(m,'FAMILY',family)
    manifest={'family_claim':{'path':str(claim)}}
    with (family/'.owner.lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            with m.family_lock(manifest):pytest.fail('competing family owner acquired')


def test_partial_parent_reuses_first_field_and_stops_without_overwrite(environment,monkeypatch,tmp_path):
    env=environment;task=env['task'];objects=env['objects'][task['origin']]['objects']
    monkeypatch.setattr(m.future,'RUNTIME',env['root'])
    own=m.future.directory(task,create=True)
    cache(own,task['url']+'.idx',objects[task['key']+'.idx'],INDEX)
    cache(own,task['url'],objects[task['key']],b'A'*10,start=0,end=9)
    prior=m.future.preflight.cached_payload(own,task['url'],objects[task['key']],start=0,end=9)[1]
    sentinel=RuntimeError('second field interrupted')
    def payload(url,*args,**kwargs):
        assert kwargs['start']==10
        raise sentinel
    def decode(raw,**kwargs):return {'value':len(raw)}
    monkeypatch.setattr(m.future.arithmetic,'decode_grib_field',decode)
    plan={'task':task,'ranges':[{'short_name':'SOILW','start':0,'end':9},{'short_name':'APCP','start':10,'end':19}]}
    with pytest.raises(RuntimeError,match='second field'):
        m.process_parent(plan,env['objects'],{'cache_roots':[]},env['budget'].storage,env['budget'],payload)
    assert m.checked(prior['payload']).read_bytes()==b'A'*10
    assert not (own/'parent_completion.json').exists()
    assert not env['calls']


def test_immutable_daily_export_replay_never_overwrites(tmp_path):
    store=m.future.original.Storage(tmp_path,m.LIMITS);path=tmp_path/'daily.csv';rows=[dict(date='2021-01-24',ppt_mm=2)]
    m.immutable_table(path,rows,store);before=m.identity(path);m.immutable_table(path,rows,store)
    assert m.identity(path)==before
    with pytest.raises(ValueError,match='Immutable daily'):
        m.immutable_table(path,[dict(date='2021-01-24',ppt_mm=3)],store)


def test_aggregate_counts_old_runtime_as_candidate_not_ancillary(tmp_path,monkeypatch):
    mean=tmp_path/'mean';stage=tmp_path/'old';new=tmp_path/'new'
    for root,size in [(mean,7),(stage,80*1024**2),(new,11)]:
        root.mkdir();(root/'data').write_bytes(b'X'*size)
    monkeypatch.setattr(m.future.preflight,'MEAN',mean);monkeypatch.setattr(m.future,'STAGE',stage)
    monkeypatch.setattr(m,'RUNTIME',new/'future_mean')
    result=m.aggregate_usage();assert result['logical_bytes']==80*1024**2+18
    assert result['limit_bytes']==4*m.future.GIB


def test_aggregate_cap_one_byte_boundary(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'RUNTIME',tmp_path)
    monkeypatch.setattr(m,'aggregate_usage',lambda:dict(logical_bytes=4*m.future.GIB-65536,limit_bytes=4*m.future.GIB))
    monkeypatch.setattr(m.shutil,'disk_usage',lambda root:SimpleNamespace(free=100*m.future.GIB))
    assert m.aggregate_guard()['logical_bytes']==4*m.future.GIB-65536
    with pytest.raises(ValueError,match='Aggregate'):
        m.aggregate_guard(1)


def test_probe_source_and_lifetime_limits_stay_inherited():
    for name in ('source_body_bytes','index_body_bytes','workers','maximum_attempts_per_request','maximum_total_attempts'):
        assert m.LIMITS[name]==m.future.LIMITS[name]
    assert m.LIMITS['maximum_total_attempts']==68634
    assert m.PROBE==dict(maximum_new_requests=25,maximum_new_body_bytes=16*1024**2)


def test_concurrent_child_creation_grants_one_allowance_owner(tmp_path,monkeypatch):
    import multiprocessing as mp
    context=mp.get_context('fork');barrier=context.Barrier(2);queue=context.Queue()
    family=tmp_path/'family';family.mkdir();(family/'claims').mkdir()
    monkeypatch.setattr(m,'FAMILY',family)
    manifest={'ancestor':{'ledger':{'path':'old','sha256':'d'*64,'bytes':1}}}
    children=[]
    for name in ('a','b'):
        child=tmp_path/name;child.mkdir();(child/'manifest.json').write_text('{}')
        children.append(child)
    def worker(child):
        m.RUNTIME=child;barrier.wait()
        try:m.claim_child(manifest);queue.put('owned')
        except ValueError:queue.put('refused')
    processes=[context.Process(target=worker,args=(child,)) for child in children]
    for process in processes:process.start()
    for process in processes:process.join(timeout=10);assert process.exitcode==0
    assert sorted([queue.get(timeout=2),queue.get(timeout=2)])==['owned','refused']


def test_requested_checkpoint_is_seen_between_native_fields(environment,monkeypatch):
    env=environment;task=env['task'];objects=env['objects'][task['origin']]['objects']
    monkeypatch.setattr(m.future,'RUNTIME',env['root'])
    own=m.future.directory(task,create=True)
    cache(own,task['url'],objects[task['key']],b'A'*10,start=0,end=9)
    checks=iter([False,True]);monkeypatch.setattr(m,'stop_requested',lambda:next(checks))
    monkeypatch.setattr(m.future.arithmetic,'decode_grib_field',lambda raw,**kwargs:{'value':len(raw)})
    plan={'task':task,'ranges':[{'short_name':'SOILW','start':0,'end':9},{'short_name':'APCP','start':10,'end':19}]}
    with pytest.raises(m.ProbeBoundary,match='settled-request'):
        m.process_parent(plan,env['objects'],{'cache_roots':[]},env['budget'].storage,env['budget'],
            lambda *a,**k:pytest.fail('Checkpoint opened second native GET'))
    field=own/'field=SOILW_completion.json';assert field.is_file()
    assert not (own/'parent_completion.json').exists()
    monkeypatch.setattr(m,'RUNTIME',env['root'])
    assert m.retained_field_count({})==1
