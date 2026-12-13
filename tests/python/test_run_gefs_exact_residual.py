"""Offline checks of the cache-preserving, single-use completion adapter."""
from copy import deepcopy
import json
from pathlib import Path
import socket
import sys
import time

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_gefs_exact_residual as r
import test_gefs_parallel_native as fixture


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'create_connection',lambda *a,**k:pytest.fail('Network forbidden'))
    monkeypatch.setattr(r.decoder,'qualify_field',fixture.qualify)
    monkeypatch.setattr(r.os,'fsync',lambda fd:None)


def plan():
    rows=fixture.fields(tuple('2021-01-%02d'%d for d in range(24,28)))[:r.REQUESTS]
    return dict(missing=rows,prior_attempts={x['field_id']:int(i==0) for i,x in enumerate(rows)})


def run(tmp_path,*,fetcher=fixture.fetch,guard=lambda:None,publish_failure=False,deadline=None):
    p=plan();store=tmp_path/'store';store.mkdir();(store/'native').mkdir();(store/'qualified').mkdir()
    journal=r.engine.Journal(store/'requests.jsonl')
    def publish(row,raw,record):
        if publish_failure:raise ValueError('fixture publication failure')
        r.engine.write_new(store/'native'/(row['field_id']+'.grib2'),raw)
        r.new(store/'qualified'/(row['field_id']+'.json'),record)
    try:
        records=r.acquire(p['missing'],p['prior_attempts'],fetcher,journal,publish,guard,
                          time.time()+120 if deadline is None else deadline)
        error=None
    except BaseException as exc:records=[];error=exc
    finally:journal.close()
    return p,store,records,error


@pytest.mark.parametrize('count',[5,57])
def test_complete_request_replay(tmp_path,monkeypatch,count):
    monkeypatch.setattr(r,'REQUESTS',count)
    p,store,records,error=run(tmp_path)
    assert error is None and len(records)==count
    actual,costs=r.audit_new(p,store,True)
    assert actual==records and costs['requests']==costs['qualified_fields']==count
    assert costs['body_reserved_or_observed_bytes']==count*100
    assert costs['header_reserved_or_observed_bytes']==count*r.engine.HEADER_RESERVE
    assert costs['uncertain_body_bytes']==0 and costs['complete']
    events=r.read_events(store/'requests.jsonl')
    assert len(events)==3*count and events[0]['previous_attempts']==1
    assert all(e['previous_attempts']==0 for e in events[3:] if e['event']=='intent')


@pytest.mark.parametrize('failure',['transport','truncated','generation','status','headers','url'])
def test_failed_first_request_stops_and_preserves_full_exposure(tmp_path,failure):
    calls=[]
    def fetch(row,deadline):
        calls.append(row['field_id'])
        if failure=='transport':raise r.engine.FetchFailure('HTTP_OR_PAYLOAD_FAILURE',body_bytes=20,header_bytes=500)
        value=fixture.fetch(row,deadline)
        if failure=='truncated':value['raw']=b'x'
        elif failure=='generation':value['response']['headers']['ETag']='"'+'1'*32+'"'
        elif failure=='status':value['response']['status']=200
        elif failure=='headers':value['observed_header_bytes']=1
        elif failure=='url':value['response']['url']+='changed'
        return value
    p,store,_,error=run(tmp_path,fetcher=fetch)
    assert isinstance(error,ValueError) and len(calls)==1
    _,costs=r.audit_new(p,store)
    assert costs['requests']==1 and costs['uncertain_body_bytes']==100
    assert costs['uncertain_header_bytes']==r.engine.HEADER_RESERVE
    assert r.partial_costs(p,store)['requests']==1
    with pytest.raises(ValueError):r.audit_new(p,store,True)


@pytest.mark.parametrize('failure',['guard','expired'])
def test_no_intent_or_get_before_admission(tmp_path,failure):
    calls=[]
    def guard():raise ValueError('space refusal')
    def fetch(*args):calls.append(1);raise AssertionError('Unexpected request')
    p,store,_,error=run(tmp_path,fetcher=fetch,guard=guard if failure=='guard' else lambda:None,
                       deadline=time.time()-1 if failure=='expired' else None)
    assert isinstance(error,ValueError) and not calls
    assert (store/'requests.jsonl').read_bytes()==b''
    assert r.partial_costs(p,store)['requests']==0


def test_publication_failure_keeps_successful_transport_cost(tmp_path):
    p,store,_,error=run(tmp_path,publish_failure=True)
    assert isinstance(error,ValueError)
    costs=r.partial_costs(p,store)
    assert costs['requests']==1 and costs['body_reserved_or_observed_bytes']==100
    assert costs['uncertain_body_bytes']==0
    assert len(r.read_events(store/'requests.jsonl'))==2


@pytest.mark.parametrize('change',['duplicate','prior_bool','prior_retry','prior_missing','count'])
def test_invalid_acquisition_domain_never_issues(change):
    p=plan();calls=[]
    if change=='duplicate':p['missing'][-1]=p['missing'][0]
    elif change=='prior_bool':p['prior_attempts'][p['missing'][0]['field_id']]=True
    elif change=='prior_retry':p['prior_attempts'][p['missing'][1]['field_id']]=1
    elif change=='prior_missing':p['prior_attempts'].pop(p['missing'][1]['field_id'])
    elif change=='count':p['missing'].pop()
    with pytest.raises(ValueError):
        r.acquire(p['missing'],p['prior_attempts'],lambda *a:calls.append(1),None,None,None,time.time()+10)
    assert not calls


@pytest.mark.parametrize('change',['method','digest','range','prior','sequence','duplicate',
    'order','unknown','sha','body','qualified','raw','unassigned'])
def test_journal_or_native_tampering_refused(tmp_path,change):
    p,store,_,error=run(tmp_path);assert error is None
    values=r.read_events(store/'requests.jsonl');key=p['missing'][0]['field_id']
    if change=='method':values[0]['method']='HEAD'
    elif change=='digest':values[0]['field_digest']='0'*64
    elif change=='range':values[0]['range']['end']+=1
    elif change=='prior':values[0]['previous_attempts']=0
    elif change=='sequence':values[0]['sequence']=99
    elif change=='duplicate':values[3]=deepcopy(values[0]);values[3]['sequence']=4
    elif change=='order':values[2]['event']='intent'
    elif change=='unknown':values[2]['event']='other'
    elif change=='sha':values[2]['qualified_sha256']='0'*64
    elif change=='body':values[1]['body_sha256']='0'*64
    elif change=='qualified':(store/'qualified'/(key+'.json')).write_text('{}')
    elif change=='raw':(store/'native'/(key+'.grib2')).write_bytes(b'changed')
    elif change=='unassigned':values[0]['field_id']='0'*64
    (store/'requests.jsonl').write_bytes(b''.join(r.engine.canonical(x) for x in values))
    with pytest.raises((ValueError,KeyError)):r.audit_new(p,store,True)


def test_safe_error_never_records_private_exception_message():
    try:
        try:raise TimeoutError('private token contents')
        except TimeoutError:raise r.engine.FetchFailure('HTTP_OR_PAYLOAD_FAILURE')
    except r.engine.FetchFailure as error:assert r.safe_error(error)=='TimeoutError'


@pytest.mark.parametrize('kind',['symlink','hardlink','oversized'])
def test_seal_refuses_unsafe_tree(tmp_path,kind):
    root=tmp_path/'tree';root.mkdir();p=root/'data';p.write_text('x')
    if kind=='symlink':(root/'alias').symlink_to(p)
    elif kind=='hardlink':r.os.link(p,root/'alias')
    else:
        with p.open('wb') as f:f.truncate(32*r.MIB+1)
    with pytest.raises(ValueError):r.tree_seal(root)


def test_metadata_seal_detects_changed_timestamp(tmp_path):
    p=tmp_path/'data';p.write_text('old');before=r.tree_seal(tmp_path)
    # Some filesystems coalesce two immediate writes into one timestamp tick.
    # This is explicitly a metadata seal; audit_new above verifies byte hashes.
    s=p.stat();r.os.utime(p,ns=(s.st_atime_ns,s.st_mtime_ns+1_000_000_000))
    assert r.tree_seal(tmp_path)!=before


def test_failure_reason_never_exposes_arbitrary_message():
    assert r.safe_failure_reason(ValueError('private token contents'))=='UNCLASSIFIED_TRANSPORT_REASON'
    assert r.safe_failure_reason(ValueError('DUPLICATE_OR_MISSING_HEADER'))=='DUPLICATE_OR_MISSING_HEADER'


def test_missing_actual_proof_cannot_launch(tmp_path,monkeypatch):
    monkeypatch.setattr(r,'authority',lambda path:({}, {}, tmp_path,tmp_path))
    monkeypatch.setattr(r.subprocess,'Popen',lambda *a,**k:pytest.fail('Unexpected launch'))
    with pytest.raises(FileNotFoundError):r.launch(tmp_path/'authority.json')


def test_existing_single_use_claim_refuses_preparation(tmp_path,monkeypatch):
    claim=tmp_path/'claim';claim.write_text('{}');monkeypatch.setattr(r,'CLAIM',claim)
    with pytest.raises(ValueError,match='ALREADY_CLAIMED'):r.prepare(tmp_path/'new',tmp_path/'store')
    assert not (tmp_path/'new').exists()
