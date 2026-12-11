"""Pure remaining-scope/accounting tests; no provider access or runtime writes."""
from collections import Counter
import copy
import importlib.util
import json
import os
from pathlib import Path
import socket
from types import SimpleNamespace

import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/prepare_gefs_remaining_manifest.py'
spec=importlib.util.spec_from_file_location('_remaining_manifest_tests',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**kw:pytest.fail('No network permitted'))


@pytest.fixture(scope='module')
def context():
    role=m.load(m.ROLE_REF,'_remaining_test_frozen_role')
    authority=m.read(m.CONTROL/'authority.json');p=m.read(m.checked(authority['plan']))
    return SimpleNamespace(role=role,p=p,worker=m.load(p['sources']['worker'],'_remaining_test_frozen_worker'),
        selector=m.load(p['sources']['selector'],'_remaining_test_frozen_selector'),
        compatibility=m.load(p['sources']['role_compatibility'],'_remaining_test_role_compatibility'),
        plan=m.read(m.checked(m.PLAN_REF)))


def test_exact_remaining_three_modes_and_all_queries(context):
    c=context;done={row['task']['source_key'] for row in c.plan['tasks'][:9]}
    rows,queries,domain,modes=m.remaining_scope(c.plan,done,c.worker,Counter())
    assert len(rows)==951 and len(queries)==len(domain)==1886
    assert modes==dict(both_missing=939,HEAD_only_missing=8,fully_retained=4)
    assert Counter(q['method'] for q in queries)=={'HEAD':947,'GET':939}
    assert not done.intersection(row['task']['source_key'] for row in rows)
    original={row['task']['source_key']:row for row in c.plan['tasks']}
    for row in rows:
        expected=original[row['task']['source_key']]
        assert all(row[key]==value for key,value in expected.items())
        assert len(row['query_keys'])==((row['parent'] is None)+(row['index_payload'] is None))
    assert sum(q['body_reservation_bytes'] for q in queries)==123076608
    assert sum(q['header_reservation_bytes'] for q in queries)==30900224
    assert 3+sum(1+(r['parent'] is None)+2*(r['index_payload'] is None) for r in rows)==3779


@pytest.mark.parametrize('mutation',['wrong_done','duplicate_task','missing_task','altered_mode'])
def test_wrong_scope_or_reuse_counts_refuse(context,mutation):
    plan=copy.deepcopy(context.plan);done={r['task']['source_key'] for r in plan['tasks'][:9]}
    if mutation=='wrong_done':done.pop();done.add(plan['tasks'][9]['task']['source_key'])
    elif mutation=='duplicate_task':plan['tasks'][-1]=plan['tasks'][-2]
    elif mutation=='missing_task':plan['tasks'].pop()
    else:plan['tasks'][10]['parent']={'unqualified':'size'}
    with pytest.raises(ValueError):m.remaining_scope(plan,done,context.worker,Counter())


@pytest.mark.parametrize('count',[2,3,-1,True])
def test_exhausted_negative_or_boolean_lifetime_counts_refuse(context,count):
    row=next(r for r in context.plan['tasks'][9:] if r['parent'] is None)
    full=Counter({context.worker.exact('HEAD',row['task']['url']):count})
    with pytest.raises(ValueError,match='Exhausted remaining'):
        m.remaining_scope(context.plan,{r['task']['source_key'] for r in context.plan['tasks'][:9]},context.worker,full)


def test_verbatim_range_identity_never_collapses_native_requests(context):
    row=next(r for r in context.plan['tasks'][9:] if r['parent'] is None);url=row['task']['url']
    full=Counter({context.worker.exact('GET',url,0,100):17,
        context.worker.exact('HEAD',url):1})
    _,_,domain,_=m.remaining_scope(context.plan,{r['task']['source_key'] for r in context.plan['tasks'][:9]},context.worker,full)
    assert domain[context.worker.exact('HEAD',url)]==1
    assert context.worker.exact('GET',url,0,100) not in domain


def test_actual_closed_sample_is_nine_parents_and_ten_distinct_inherited_requests(context,tmp_path):
    c=context;prior,parents,refs=m.closed_sample(c.role,c.p,c.worker,c.selector,c.compatibility)
    assert len(prior)==2 and len(parents)==len(refs)==9
    # This test concerns the historical two-run sample. Later legitimate runs
    # now share the real inventory, so use an isolated view of exactly those
    # immutable directories instead of asking the frozen two-run loader to
    # admit today's larger live registry. Exact-registry refusals are covered
    # separately below; no production admission rule is relaxed.
    registry=tmp_path/'historical_registry';registry.mkdir()
    for index,run in enumerate(prior):
        (registry/('run=historical%d'%index)).symlink_to(run['directory'],target_is_directory=True)
    counts,spend,results=c.worker.load_prior(registry,dict(prior_runs=prior,plan=m.PLAN_REF))
    assert spend['attempts']==len(counts)==10 and spend['body_bytes']==26033 and spend['header_bytes']==3980
    assert len(results)==9
    assert sum(v['selected_native_bytes'] for v in parents.values())==1720915
    assert sum(v['native_cache_bytes'] for v in parents.values())==752759


@pytest.mark.parametrize('mutation',['body','cumulative','source','permission','numeric_permission','boolean_counter'])
def test_independent_sample_audit_rejects_cost_source_and_permission_changes(context,monkeypatch,mutation):
    original=m.read;changed=m.read(m.checked(m.INVENTORY_REF))
    if mutation=='body':changed['body_bytes']+=1
    elif mutation=='cumulative':changed['cumulative_metadata_attempts']=0
    elif mutation=='source':changed['producing_source']=changed['source']
    elif mutation=='permission':changed['source_adopted']=True
    elif mutation=='numeric_permission':changed['source_adopted']=0
    else:changed['uncertain_body_bytes']=False
    monkeypatch.setattr(m,'read',lambda path:copy.deepcopy(changed) if Path(path)==Path(m.INVENTORY_REF['path']) else original(path))
    with pytest.raises(ValueError):m.closed_sample(context.role,context.p,context.worker,context.selector,context.compatibility)


@pytest.mark.parametrize('mutation',['role','range','cached_bytes','boolean_cached_bytes','permission','retrieval_id'])
def test_independent_sample_parent_science_and_provenance_refuse(context,monkeypatch,mutation):
    inventory=m.read(m.checked(m.INVENTORY_REF));ref=next(iter(inventory['parent_results'].values()))
    changed=m.read(m.checked(ref));original=m.read
    if mutation=='role':changed['task']['role']='control'
    elif mutation=='range':changed['ranges'][0]['end']+=1
    elif mutation=='cached_bytes':changed['native_cache_bytes']=1
    elif mutation=='boolean_cached_bytes':changed['native_cache_bytes']=False
    elif mutation=='permission':changed['fitting_authorized']=True
    else:changed['parent_retrieval']['request_id']='2'
    monkeypatch.setattr(m,'read',lambda path:copy.deepcopy(changed) if Path(path)==Path(ref['path']) else original(path))
    with pytest.raises(ValueError):m.closed_sample(context.role,context.p,context.worker,context.selector,context.compatibility)


def test_extra_cached_control_request_is_not_silently_credited(context,monkeypatch):
    old=context.role.legacy();original=old.audit_metadata_ledger
    control=next(r['task']['url'] for r in context.plan['tasks'][:9] if r['task']['role']=='control')
    def altered(path):
        costs,queries,responses=original(path)
        return costs,[*queries,('HEAD',control)],responses
    monkeypatch.setattr(old,'audit_metadata_ledger',altered)
    with pytest.raises(ValueError):
        m.closed_sample(context.role,context.p,context.worker,context.selector,context.compatibility)


@pytest.fixture
def registry(tmp_path,monkeypatch):
    root=tmp_path/'metadata';root.mkdir();output=root/'run=bounded_continuation_r01'
    monkeypatch.setattr(m,'META',root);monkeypatch.setattr(m,'OUTPUT',output)
    prior=[]
    for name in ('pilot','inventory'):
        directory=root/('run='+name);directory.mkdir();path=directory/'requests.jsonl';path.write_bytes(b'old\n')
        prior.append(dict(directory=str(directory),ledger=m.identity(path)))
    return SimpleNamespace(root=root,output=output,prior=prior)


def test_exact_ledger_registry_accepts_old_two_and_only_explicit_new_output(registry):
    f=registry;m.exact_registry(f.prior)
    f.output.mkdir();(f.output/'requests.jsonl').write_bytes(b'current\n')
    with pytest.raises(ValueError):m.exact_registry(f.prior)
    m.exact_registry(f.prior,allow_prospective_output=True)
    rogue=f.root/'run=unknown';rogue.mkdir();(rogue/'requests.jsonl').write_bytes(b'unknown\n')
    with pytest.raises(ValueError):m.exact_registry(f.prior,allow_prospective_output=True)


def test_ledger_alias_cannot_hide_an_unknown_request_history(registry):
    f=registry;rogue=f.root/'run=unknown';rogue.mkdir()
    (rogue/'requests.jsonl').symlink_to(Path(f.prior[0]['ledger']['path']))
    with pytest.raises(ValueError):m.exact_registry(f.prior)


def test_static_metadata_measurement_excludes_only_new_output_not_other_occupancy(registry):
    f=registry;before,paths=m.measure_closed_metadata();f.output.mkdir();(f.output/'requests.jsonl').write_bytes(b'new\n')
    after,later=m.measure_closed_metadata();assert before==after and paths==later
    assert before['live_resource_guard_must_measure_root_directory'] is True
    extra=f.root/'source.json';extra.write_bytes(b'{}');changed,_=m.measure_closed_metadata()
    assert changed['logical_bytes']==before['logical_bytes']+2


def test_identity_and_json_read_reject_changed_bound_file_aliases_and_invalid_json(tmp_path):
    p=tmp_path/'value.json';p.write_text('{"value":1}');ref=m.identity(p);p.write_text('{"value":2}')
    with pytest.raises(ValueError):m.checked(ref)
    os.link(p,tmp_path/'alias.json')
    with pytest.raises(ValueError):m.identity(p)
    (tmp_path/'alias.json').unlink()
    for raw in ('{"a":1,"a":2}','{"a":NaN}'):
        p.write_text(raw)
        with pytest.raises(ValueError):m.read(p)


@pytest.fixture
def cached_validator(registry,monkeypatch):
    f=registry;control=f.root.parent/'control';control.mkdir();monkeypatch.setattr(m,'CONTROL',control)
    for name in ('coordinator.launch.json','qualification.inventory.launch.json','inventory.launch.json'):
        (control/name).write_text(json.dumps(dict(pid=1,start_ticks=123)))
    fake=SimpleNamespace(prior_plan=lambda:None,process_identity=lambda pid:dict(alive=False))
    monkeypatch.setattr(m,'load',lambda *a:fake)
    data=f.root.parent/'closed.txt';data.write_bytes(b'old!')
    value=dict(kind='gefs_remaining_metadata_manifest_v1',source=m.identity(SOURCE),prior_runs=f.prior,
        closed_evidence=[m.identity(data)],**m.FLAGS)
    target=f.root.parent/'manifest.json';target.write_text(json.dumps(value));ref=m.identity(target)
    calls=[]
    def build(**kwargs):
        calls.append(kwargs)
        for evidence in value['closed_evidence']:m.checked(evidence)
        return copy.deepcopy(value)
    monkeypatch.setattr(m,'build',build);monkeypatch.setattr(m,'_CACHE',{})
    return SimpleNamespace(value=value,ref=ref,data=data,calls=calls,registry=f)


def test_cached_validation_still_checks_closed_identity_and_new_registry(cached_validator):
    f=cached_validator;assert m.validate_manifest(f.ref)==f.value;assert m.validate_manifest(f.ref)==f.value
    assert len(f.calls)==1
    unknown=f.registry.root/'run=unregistered';unknown.mkdir()
    with pytest.raises(ValueError):m.validate_manifest(f.ref)


def test_exact_prospective_output_is_only_a_registry_allowance_not_old_retirement_reexecution(cached_validator):
    f=cached_validator;f.registry.output.mkdir();(f.registry.output/'requests.jsonl').write_bytes(b'active\n')
    assert m.validate_manifest(f.ref,allow_prospective_output=True)==f.value
    assert f.calls==[dict(admission=False,allow_prospective_output=True)]


def test_same_size_rewrite_with_restored_mtime_invalidates_cached_proof(cached_validator):
    f=cached_validator;m.validate_manifest(f.ref);old=f.data.stat()
    f.data.write_bytes(b'new!');os.utime(f.data,ns=(old.st_atime_ns,old.st_mtime_ns))
    with pytest.raises(ValueError,match='identity changed'):m.validate_manifest(f.ref)
    assert len(f.calls)==2


@pytest.mark.parametrize('kind',['hardlink','symlink'])
def test_cached_alias_or_symlink_is_refused(cached_validator,kind):
    f=cached_validator;m.validate_manifest(f.ref)
    if kind=='hardlink':os.link(f.data,f.data.with_suffix('.alias'))
    else:
        old=f.data.with_suffix('.original');f.data.rename(old);f.data.symlink_to(old)
    with pytest.raises(ValueError):m.validate_manifest(f.ref)


def test_manifest_cannot_grant_execution_or_replace_numeric_types(cached_validator):
    f=cached_validator;p=Path(f.ref['path'])
    for key,value in [('execution_authorized',True),('source_adopted',0),('network_requests',False)]:
        p.write_text(json.dumps(dict(f.value,**{key:value})))
        with pytest.raises(ValueError):m.validate_manifest(m.identity(p))
