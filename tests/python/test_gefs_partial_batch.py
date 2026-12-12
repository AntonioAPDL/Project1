"""Fictional no-network proof of partial-handoff and batch policy composition."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import prepare_gefs_partial_handoff as h
import gefs_partial_batch as q


def ref(name):
    return dict(path='/fictional/'+name, bytes=1, sha256='a'*64)


def synthetic_handoff():
    rows = [dict(task=dict(source_key=f'fixture.{i:04d}', url=f'https://noaa-gefs-pds.s3.amazonaws.com/fixture.f{i:04d}'),
        parent=None, index_payload=None, native_cache_bytes=0) for i in range(960)]
    for row in rows[:8]:
        row.update(parent=dict(size=150, etag='"fixture"', last_modified='fixture'), index_payload=ref('old.idx'))
    for row in rows[8:12]+rows[137:141]:
        row['index_payload'] = ref('old.idx')
    metadata = dict(tasks=rows)
    manifest = dict(remaining_rows=rows[9:])
    old_handoff = dict(remaining=dict(remaining_row_indices=list(range(128, 951))),
        predecessor_manifest=ref('manifest.json'), full_ancestry=dict(ledger_refs=[ref('ancestry.jsonl')],
            counts_sha256='b'*64, attempts=211000))
    remaining = rows[137:]
    plan = dict(handoff=ref('handoff.json'), metadata_plan=ref('metadata.json'), sources={},
                batch_row_indices=[list(range(i, min(i+128, 823))) for i in range(0, 823, 128)])
    candidates = [dict(source_key=row['task']['source_key'], parent_record=ref(f'partial{i}.json'))
                  for i, row in enumerate(rows[521:582])]
    failed = dict(parent_results={row['source_key']: row['parent_record'] for row in candidates})
    old_receipts = [dict(kind='rolling_gefs_metadata_inventory_receipt', status='phase_complete',
        parent_results={row['task']['source_key']: ref(f'accepted{i}.json') for i, row in enumerate(rows[:521])})]
    source_key = rows[582]['task']['source_key']; url = rows[582]['task']['url']
    last = dict(kind='VIRTUAL_DERIVATION_FROM_CLOSED_SETTLEMENT_ONLY', source_key=source_key, request_id='123',
        method='HEAD', url=url, status=200, response_headers={'Content-Length':'150','ETag':'"fixture"','Last-Modified':'fixture'},
        original_ledger=ref('failed.jsonl'), receipt_bound_parent_record_exists=False, partial_HEAD_promoted_to_parent=False)
    modified = [dict(row) for row in rows[582:]]
    modified[0]['parent'] = dict(size=150, etag='"fixture"', last_modified='fixture')
    residual = h.diagnostic.query_domain(modified)
    saved = dict(kind='gefs_capacity_partial_closed_prefix_diagnostic_v1',
        status='DIAGNOSTIC_PASS_ACCEPTANCE_AND_CONTINUATION_HELD', original_plan=ref('plan.json'),
        original_authority=ref('authority.json'), failed_receipt=ref('failed.json'), closed_ledger=ref('failed.jsonl'),
        costs=dict(attempts=123, body=335753, header=49086, uncertain_body=0, uncertain_header=0),
        cumulative_metadata_costs=dict(attempts=1141, body=3115427, header=455886), prior_successful_batch_closures=[],
        prior_accepted_parents=521, closed_parent_records_checked=61, completed_parent_candidates=candidates,
        trailing_HEAD=last, conditional_remaining_method_url_sha256=h.digest(residual), input_file_identities=[],
        producer_closure={}, **h.diagnostic.FLAGS)
    queries = h.diagnostic.query_domain(rows[:582]) + [('HEAD', url)]
    assert len(queries) == 1141
    get_count = sum(method == 'GET' for method, _ in queries)
    body_base, body_remainder = divmod(3115427, get_count)
    header_base, header_remainder = divmod(455886, 1141)
    events = []; get_index = 0
    for index, (method, query_url) in enumerate(queries):
        rid = str(index+1)
        events.append(dict(event='metadata_request', request_id=rid, method=method, url=query_url,
            at_utc='2026-12-11T00:00:00+00:00', body_reservation=131072 if method=='GET' else 0, header_reservation=16384))
        events.append(dict(event='metadata_header_charge', request_id=rid, observed_bytes=header_base+(index<header_remainder), uncertain_bytes=0))
        if method == 'GET':
            events.append(dict(event='metadata_body_charge', request_id=rid, observed_bytes=body_base+(get_index<body_remainder), uncertain_bytes=0))
            get_index += 1
        events.append(dict(event='metadata_response', request_id=rid, status=200, headers={}))
        events.append(dict(event='metadata_settled', request_id=rid))
    ledger = b''.join(h.canonical(event) for event in events)
    args = dict(saved=saved, fresh=json.loads(json.dumps(saved)), plan=plan, handoff=old_handoff,
        manifest=manifest, metadata=metadata, failure=failed, receipts=old_receipts, ledgers=[ledger])
    handoff = h.compose(**args)
    return handoff, args


class FakeBudget:
    def __init__(self, output, historical, spend, guard, maximum, deadline):
        self.ledger = output/'requests.jsonl'; self.guard=guard; self.maximum=maximum; self.spend=spend
        self.new=self.body=self.header=self.uncertain_body=self.uncertain_header=0
        self.request_id = None
    def before(self, method, url):
        self.guard(512*1024)
        assert self.new < self.maximum and self.spend['attempts']+self.new < 1896
        self.new += 1; self.header += 100; self.body += 10 if method=='GET' else 0
        self.request_id = str(self.new)
        with self.ledger.open('ab') as stream:
            stream.write(h.canonical(dict(method=method,url=url)))


class FakeWorker:
    Budget = FakeBudget
    @staticmethod
    def exact(method,url): return method+' '+url
    @staticmethod
    def identity(path): return q.file_identity(path)
    @staticmethod
    def save(path, value):
        path.write_bytes(h.canonical(value)); return q.file_identity(path)


class FakeAdapter:
    def capture_parent(self, worker, selector, row, output, budget, transport, guard):
        for method, url in h.diagnostic.query_domain([row]):
            transport(method,url,budget)
        value = dict(kind='rolling_gefs_parent_metadata_inventory', source_key=row['task']['source_key'],
            parent_retrieval=dict(kind='retained_bound_parent_identity') if row['parent'] is not None else dict(kind='current_HEAD'))
        return worker.save(output/'parents'/(row['task']['source_key']+'.json'),value)


def batch_fixture(tmp_path, *, number=1, handoff=None, prior_receipts=()):
    handoff = synthetic_handoff()[0] if handoff is None else handoff
    output = tmp_path/f'batch{number}'
    contract = dict(kind='gefs_partial_batch_contract_v1', source=q.file_identity(Path(q.__file__).resolve()),
        handoff_sha256=h.digest(handoff), batch_number=number, output_root=str(output),
        review_utc='2026-12-12T20:00:00+00:00', expires_utc='2026-12-12T21:00:00+00:00',
        acquisition_seconds=7200, qualification_only=True)
    calls = dict(source=[], guard=[], transport=[], publish=[])
    state = dict(monotonic=100., utc=datetime(2026,12,12,10,tzinfo=timezone.utc))
    def source(phase,context): calls['source'].append((phase,context)); return True
    def guard(incoming): calls['guard'].append(incoming); return dict(status='ALLOW')
    def transport(method,url,budget):
        calls['transport'].append((method,url)); budget.before(method,url)
    def publish(path,value):
        calls['publish'].append(str(path)); return FakeWorker.save(path,value)
    def audit(rows,refs,ledger):
        queries = h.diagnostic.query_domain(rows)
        return dict(status='PASS',parents=len(rows),requests=len(queries),totals=dict(attempts=len(queries),
            body=10*sum(method=='GET' for method,_ in queries),header=100*len(queries),uncertain_body=0,uncertain_header=0))
    selected = [handoff['rows'][i] for i in handoff['batch_row_indices'][number-1]]
    kwargs = dict(worker=FakeWorker,selector=None,capture_adapter=FakeAdapter(),compatibility=SimpleNamespace(),
        source_gate=source,guard=guard,transport=transport,publish=publish,audit_records=audit,
        historical_projection={query:1 for query in h.diagnostic.query_domain(selected)},
        prior_receipts=prior_receipts,clock=lambda:state['monotonic'],utc_now=lambda:state['utc'])
    return dict(contract=contract,handoff=handoff,kwargs=kwargs,calls=calls,state=state,output=output)


def run(fixture):
    return q.run_batch(fixture['contract'],fixture['handoff'],**fixture['kwargs'])


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('No network'))
    monkeypatch.setattr(socket,'create_connection',lambda *a,**k:pytest.fail('No network'))


def test_pure_handoff_preserves_spending_and_exact_residual():
    result,args=synthetic_handoff()
    assert len(result['rows'])==378 and len(result['spent_requests'])==1141
    assert result['batch_query_counts']==[255,256,244] and result['remaining_caps']['attempts']==755
    assert result['inherited_costs']['attempts']+len(result['residual_requests'])==1896
    assert result['technically_complete_parents']==582 and result['old_HOLD_preserved']
    assert result['rows'][0]['parent']['size']==150
    assert result['rows'][0]['journal_derived_parent_evidence']['old_parent_record_exists'] is False
    assert not result['full_ancestry_replayed'] and not result['acquisition_authorized']


def test_three_batches_carry_costs_and_preserve_journal_head(tmp_path):
    handoff,_=synthetic_handoff(); receipts=[]
    for number in (1,2,3):
        fixture=batch_fixture(tmp_path,number=number,handoff=handoff,prior_receipts=tuple(receipts))
        receipt=run(fixture);receipts.append(receipt)
        assert receipt['status']=='PHASE_COMPLETE'
        assert len(fixture['calls']['transport'])==[255,256,244][number-1]
    assert receipts[-1]['cumulative_costs']['attempts']==1896
    first_parent=json.loads(Path(next(iter(receipts[0]['parent_results'].values()))['path']).read_bytes())
    assert first_parent['journal_derived_parent_evidence']==handoff['trailing_HEAD_evidence']


@pytest.mark.parametrize('mutation',['spent','source','bodycap','projection','prior'])
def test_invalid_scope_refuses_before_side_effect(tmp_path,mutation):
    fixture=batch_fixture(tmp_path)
    if mutation=='spent':
        fixture['handoff']['spent_requests'][0]=fixture['handoff']['residual_requests'][0]
        fixture['handoff']['spent_requests_sha256']=h.digest(fixture['handoff']['spent_requests'])
        fixture['contract']['handoff_sha256']=h.digest(fixture['handoff'])
    elif mutation=='source':fixture['contract']['source']['sha256']='0'*64
    elif mutation=='bodycap':
        fixture['handoff']['global_caps']['body']+=1;fixture['contract']['handoff_sha256']=h.digest(fixture['handoff'])
    elif mutation=='projection':fixture['kwargs']['historical_projection'][next(iter(fixture['kwargs']['historical_projection']))]=True
    else:fixture['kwargs']['prior_receipts']=({'status':'HOLD'},)
    with pytest.raises(ValueError):run(fixture)
    assert not fixture['output'].exists() and not fixture['calls']['guard'] and not fixture['calls']['transport']


def test_source_hold_creates_nothing(tmp_path):
    fixture=batch_fixture(tmp_path);fixture['kwargs']['source_gate']=lambda *a:False
    with pytest.raises(ValueError):run(fixture)
    assert not fixture['output'].exists() and not fixture['calls']['guard'] and not fixture['calls']['publish']


def test_slow_guard_expiry_blocks_first_request(tmp_path):
    fixture=batch_fixture(tmp_path)
    def guard(incoming):
        fixture['state']['monotonic']+=7200;return True
    fixture['kwargs']['guard']=guard
    with pytest.raises(ValueError):run(fixture)
    assert not fixture['output'].exists() and not fixture['calls']['transport']


def test_capture_failure_is_hold_no_retry_or_later_parent(tmp_path):
    fixture=batch_fixture(tmp_path)
    def transport(method,url,budget):
        fixture['calls']['transport'].append((method,url));budget.before(method,url)
        raise OSError('PRIVATE_PROVIDER_CANARY')
    fixture['kwargs']['transport']=transport
    receipt=run(fixture)
    assert receipt['status']=='HOLD' and receipt['new_costs']['attempts']==1
    assert len(fixture['calls']['transport'])==1 and 'PRIVATE_PROVIDER_CANARY' not in json.dumps(receipt)


def test_reserved_receipt_is_failure_not_success(tmp_path):
    fixture=batch_fixture(tmp_path)
    fixture['kwargs']['publish']=lambda *a:(_ for _ in ()).throw(OSError('PRIVATE_PUBLICATION_CANARY'))
    receipt=run(fixture)
    assert receipt['status']=='HOLD' and receipt['kind']=='gefs_partial_batch_reserved_failure_v1'
    assert q.receipt_detail(receipt)[1]=='RESERVED_FAILURE_WRAPPER'
    assert receipt['detail']['new_costs']['attempts']==255
    assert len((fixture['output']/'cleanup.reserve').read_bytes())<=32768
    assert 'PRIVATE_PUBLICATION_CANARY' not in json.dumps(receipt)


def test_old_reserved_wrapper_is_never_promoted():
    wrapper=dict(kind='gefs_preallocated_successor_cleanup_v1',status='HOLD',new_work_authorized=False,
        scientific_HTTP_requests=0,detail=dict(kind='gefs_successor_parent_receipt_v1',status='HOLD_INDEPENDENT_REVIEW'))
    assert h.receipt_detail(wrapper)[1]=='RESERVED_FAILURE_WRAPPER'
    wrapper['detail']['status']='ALL_960_METADATA_COMPLETE'
    with pytest.raises(ValueError):h.receipt_detail(wrapper)


def test_preflight_callback_exception_is_public_category_only(tmp_path):
    fixture=batch_fixture(tmp_path)
    fixture['kwargs']['source_gate']=lambda *a:(_ for _ in ()).throw(OSError('PRIVATE_GATE_CANARY'))
    with pytest.raises(ValueError,match='^PARTIAL_BATCH_REFUSED$') as raised:
        run(fixture)
    assert 'PRIVATE_GATE_CANARY' not in str(raised.value) and not fixture['output'].exists()


def test_exact_early_cached_pilot_receipt_adapter_preserves_its_single_parent():
    value=dict(kind='gefs_cached_pilot_requalification_receipt_v1',status='phase_complete',
               parent_results={'one':ref('cached_parent.json')})
    assert h.receipt_detail(value)==(value,'NORMAL_RECEIPT')
    value['status']='HOLD'
    with pytest.raises(ValueError):h.receipt_detail(value)
