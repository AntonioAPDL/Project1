"""Offline partition and failure-provenance checks; no HTTP or model fits."""
from collections import Counter
import importlib.util
import json
import os
from pathlib import Path
import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/prepare_gefs_expanded_recovery.py'
spec=importlib.util.spec_from_file_location('recovery_handoff_tests',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def fixture_plan():
    rows=[];requests=[]
    for i in range(5208):
        month=1 if i<2863 else 2+min(10,(i-2863)*11//2345)
        task=dict(url=f'https://example.invalid/parent{i}',historical_targets=[f'2022-{month:02d}-12'])
        rows.append(dict(parent_key=f'k{i}',task=task))
        requests.extend(dict(method=method,url=task['url']+('.idx' if method=='GET' else '')) for method in ('HEAD','GET'))
    complete={f'k{i}' for i in range(2863)}
    spent={(q['method'],q['url']) for q in requests[:5727]}
    counts=Counter({m.exact(method,url):1 for method,url in spent})
    head=dict(request=dict(url=rows[2863]['task']['url']))
    return dict(rows=rows,requests=requests),complete,spent,counts,head


def head_rows():
    task=dict(url='https://example.invalid/parent')
    rows=[dict(event='metadata_request',request_id='175',method='HEAD',url=task['url'],body_reservation=0,header_reservation=16384),
          dict(event='metadata_header_charge',request_id='175',observed_bytes=410,uncertain_bytes=0),
          dict(event='metadata_response',request_id='175',status=200,headers={
            'Content-Length':'14910434','ETag':'"generation"','Last-Modified':'Thu, 10 Feb 2022 04:10:35 GMT',
            'Location':None,'Transfer-Encoding':None,'Content-Encoding':None}),
          dict(event='metadata_settled',request_id='175')]
    return task,rows


def raw(rows):return b''.join((json.dumps(x)+'\n').encode() for x in rows)


def test_exact_complement_reuses_one_head_and_preserves_order():
    plan,complete,spent,counts,head=fixture_plan()
    rows,requests,groups=m.complement(plan,complete,spent,counts,head)
    assert len(rows)==2345 and len(requests)==4689 and len(groups)==11
    assert rows[0]['needed_methods']==['GET'] and rows[0]['head_reuse']==head
    assert sum(q['method']=='HEAD' for q in requests)==2344
    assert sum(q['method']=='GET' for q in requests)==2345
    assert not {(q['method'],q['url']) for q in requests}&spent
    assert set(i for g in groups for i in g['row_indices'])==set(range(2345))


def test_cannot_repeat_the_orphan_head():
    plan,complete,spent,counts,head=fixture_plan()
    with pytest.raises(m.Hold):m.complement(plan,complete,spent,counts,None)


def test_prior_attempt_on_proposed_index_is_not_a_new_request():
    plan,complete,spent,counts,head=fixture_plan()
    counts[m.exact('GET',head['request']['url']+'.idx')]=1
    with pytest.raises(m.Hold,match='retry forbidden'):m.complement(plan,complete,spent,counts,head)


def test_incomplete_spent_set_rejected():
    plan,complete,spent,counts,head=fixture_plan();spent.pop()
    with pytest.raises(m.Hold):m.complement(plan,complete,spent,counts,head)


def test_wrong_completed_partition_rejected():
    plan,complete,spent,counts,head=fixture_plan();complete.remove('k0')
    with pytest.raises(m.Hold):m.complement(plan,complete,spent,counts,head)


def test_substituted_or_reordered_query_domain_rejected():
    plan,complete,spent,counts,head=fixture_plan()
    plan['requests'][-1]['url']='https://other.invalid/substitution.idx'
    with pytest.raises(m.Hold):m.complement(plan,complete,spent,counts,head)


def test_qualified_head_retains_original_generation_and_no_body():
    task,rows=head_rows();value=m.orphan_head(raw(rows),'175',task,{'ledger':'bound'},{'source':'bound'})
    assert value['generation']==dict(size=14910434,etag='"generation"',last_modified='Thu, 10 Feb 2022 04:10:35 GMT')
    assert value['header_bytes']==410 and value['body_bytes']==0
    assert value['original_parent_record_exists'] is False and value['index_GET_already_spent'] is False
    assert value['request']==rows[0] and value['response']==rows[2]


@pytest.mark.parametrize('mutation', ['missing_settlement','duplicate_response','not200','wrong_url','uncertain','body','bad_generation','encoding'])
def test_unqualified_head_never_becomes_reuse(mutation):
    task,rows=head_rows()
    if mutation=='missing_settlement':rows.pop()
    elif mutation=='duplicate_response':rows.insert(2,dict(rows[2]))
    elif mutation=='not200':rows[2]['status']=503
    elif mutation=='wrong_url':task['url']='https://other.invalid/'
    elif mutation=='uncertain':rows[1]['uncertain_bytes']=1
    elif mutation=='body':rows.insert(2,dict(event='metadata_body_charge',request_id='175',observed_bytes=1,uncertain_bytes=0))
    elif mutation=='bad_generation':rows[2]['headers']['ETag']=''
    elif mutation=='encoding':rows[2]['headers']['Content-Encoding']='gzip'
    with pytest.raises((m.Hold,ValueError)):m.orphan_head(raw(rows),'175',task,{}, {})


def test_costs_include_partial_prefix_once():
    a=dict(requests=5552,settled=5552,body_bytes=15294428,header_bytes=2223009,uncertain_body_bytes=0,uncertain_header_bytes=0,unsettled_requests=0)
    b=dict(requests=175,settled=175,body_bytes=478954,header_bytes=70057,uncertain_body_bytes=0,uncertain_header_bytes=0,unsettled_requests=0)
    assert m.add_costs([a,b])==m.EXPECTED_COSTS


@pytest.mark.parametrize('key,value',[('body_bytes',-1),('header_bytes',True),('uncertain_body_bytes',1),('unsettled_requests',1)])
def test_negative_boolean_or_unsettled_costs_refused(key,value):
    costs=dict(m.EXPECTED_COSTS);costs[key]=value
    with pytest.raises(m.Hold):m.add_costs([costs])


def test_source_flags_are_exact_and_cannot_adopt_or_fit():
    good=dict(m.FLAGS);m.strict_flags(good)
    for key in ('source_adopted','input_release_promoted','fitting_authorized','old_allowances_reset'):
        bad=dict(good);bad[key]=True
        with pytest.raises(m.Hold):m.strict_flags(bad)
    bad=dict(good);bad['model_fits_started']=False
    with pytest.raises(m.Hold):m.strict_flags(bad)


def test_own_live_process_prevents_recovery():
    values=Path(f'/proc/{os.getpid()}/stat').read_text().rsplit(')',1)[1].split()
    with pytest.raises(m.Hold,match='remains alive'):
        m.closed_process(dict(pid=os.getpid(),start_ticks=int(values[19])))


def test_original_pid_may_be_absent_without_becoming_a_new_process_authority():
    result=m.closed_process(dict(pid=99999999,start_ticks=1))
    assert result['original_process_closed'] and not result['observed_exists']


def test_identity_and_immutable_output_detect_changes(tmp_path):
    p=tmp_path/'evidence.json';ref=m.write_new(p,{'x':1})
    with pytest.raises(FileExistsError):m.write_new(p,{'x':2})
    p.write_text('{}')
    with pytest.raises(m.Hold):m.checked(ref)


def test_original_namespace_cannot_be_an_output_even_when_empty(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'OLD_ROOT',tmp_path)
    with pytest.raises(m.Hold,match='separate'):m.prepare(tmp_path/'handoff')


def test_duplicate_json_keys_refused(tmp_path):
    p=tmp_path/'evidence.json';p.write_text('{"x":1,"x":2}')
    with pytest.raises(m.Hold):m.read(p)


def test_actual_output_bytes_fit_before_namespace_creation(monkeypatch):
    monkeypatch.setattr(m,'MANIFEST_LIMIT',15)
    monkeypatch.setattr(m,'COMPLETION_LIMIT',1)
    monkeypatch.setattr(m,'OUTPUT_LIMIT',16)
    assert m.check_output_bound(b'x'*15,b'y')==16
    with pytest.raises(m.Hold,match='output bound'):
        m.check_output_bound(b'x'*16,b'y')
    with pytest.raises(m.Hold,match='output bound'):
        m.check_output_bound(b'x'*15,b'yy')
    monkeypatch.setattr(m,'OUTPUT_LIMIT',15)
    with pytest.raises(m.Hold,match='output bound'):
        m.check_output_bound(b'x'*15,b'y')
