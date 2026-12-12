"""Independent policy seams for the partial GEFS continuation, with fake I/O."""
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import gefs_partial_batch as q
import prepare_gefs_partial_handoff as h
from test_gefs_partial_batch import batch_fixture, synthetic_handoff, run, FakeWorker


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError('Only fictional GEFS requests are permitted')
    monkeypatch.setattr(socket, 'socket', denied)
    monkeypatch.setattr(socket, 'create_connection', denied)
    monkeypatch.setattr(socket, 'getaddrinfo', denied)


def rebind(f):
    f['contract']['handoff_sha256'] = h.digest(f['handoff'])


def no_effects(f):
    assert not f['output'].exists()
    assert not any(f['calls'][name] for name in ('source', 'guard', 'transport', 'publish'))


def valid_prior(f):
    handoff = f['handoff']
    rows = [handoff['rows'][i] for i in handoff['batch_row_indices'][0]]
    queries = h.diagnostic.query_domain(rows)
    new = dict(attempts=len(queries), body=10 * sum(m == 'GET' for m, _ in queries),
               header=100 * len(queries), uncertain_body=0, uncertain_header=0)
    return dict(kind='gefs_partial_batch_receipt_v1', status='PHASE_COMPLETE',
        source=copy.deepcopy(f['contract']['source']), qualification_only=True,
        batch_number=1, handoff_sha256=f['contract']['handoff_sha256'],
        error_category=None, parent_results={row['task']['source_key']: dict(
            path='/fictional/' + row['task']['source_key'] + '.json', bytes=1, sha256='a' * 64)
            for row in rows}, new_costs=new,
        cumulative_costs={key: handoff['inherited_costs'][key] + new[key] for key in new}, **q.FLAGS)


@pytest.mark.parametrize('change', ['spent_overlap', 'spent_duplicate', 'unknown_query',
    'wrong_digest', 'bool_batch', 'bool_seconds', 'bool_cap', 'missing_projection',
    'exhausted_projection', 'bool_projection', 'wrong_partition'])
def test_invalid_domains_and_counters_fail_before_all_callbacks(tmp_path, change):
    f = batch_fixture(tmp_path)
    handoff = f['handoff']
    if change == 'spent_overlap':
        handoff['spent_requests'][0] = handoff['residual_requests'][0]
        handoff['spent_requests_sha256'] = h.digest(handoff['spent_requests'])
        rebind(f)
    elif change == 'spent_duplicate':
        handoff['spent_requests'][0] = handoff['spent_requests'][1]
        handoff['spent_requests_sha256'] = h.digest(handoff['spent_requests'])
        rebind(f)
    elif change == 'unknown_query':
        handoff['residual_requests'][0] = ('GET', 'https://noaa-gefs-pds.s3.amazonaws.com/unregistered.idx')
        handoff['residual_requests_sha256'] = h.digest(handoff['residual_requests'])
        rebind(f)
    elif change == 'wrong_digest': f['contract']['handoff_sha256'] = '0' * 64
    elif change == 'bool_batch': f['contract']['batch_number'] = True
    elif change == 'bool_seconds': f['contract']['acquisition_seconds'] = True
    elif change == 'bool_cap':
        handoff['global_caps']['attempts'] = True
        rebind(f)
    elif change == 'wrong_partition':
        handoff['batch_row_indices'][0][1] = handoff['batch_row_indices'][0][0]
        rebind(f)
    else:
        projection = f['kwargs']['historical_projection']
        key = next(iter(projection))
        if change == 'missing_projection': projection.pop(key)
        else: projection[key] = 2 if change == 'exhausted_projection' else True
    with pytest.raises(ValueError): run(f)
    no_effects(f)


@pytest.mark.parametrize('change', ['qualification_to_production', 'other_source',
    'scientific_promotion', 'retry_promotion', 'nonzero_error', 'failure_wrapper'])
def test_prior_success_requires_same_mode_source_and_unpromoted_closure(tmp_path, change):
    f = batch_fixture(tmp_path, number=2)
    prior = valid_prior(f)
    if change == 'qualification_to_production': f['contract']['qualification_only'] = False
    elif change == 'other_source': prior['source']['sha256'] = '0' * 64
    elif change == 'scientific_promotion': prior['source_adopted'] = True
    elif change == 'retry_promotion': prior['retries_authorized'] = True
    elif change == 'nonzero_error': prior['error_category'] = 'PREVIOUS_FAILURE'
    else:
        prior = dict(kind='gefs_partial_batch_reserved_failure_v1', status='HOLD',
                     new_work_authorized=False, detail=dict(prior, status='HOLD'))
    f['kwargs']['prior_receipts'] = (prior,)
    with pytest.raises(ValueError): run(f)
    no_effects(f)


@pytest.mark.parametrize('failure', ['resource_refused', 'utc_passed_during_resource',
                                  'source_passed_during_resource'])
def test_late_initial_admission_cannot_create_output(tmp_path, failure):
    f = batch_fixture(tmp_path)
    old_gate = f['kwargs']['source_gate']
    def gate(phase, context):
        if failure == 'source_passed_during_resource' and phase == 'AFTER_RESOURCE_INITIAL':
            return False
        return old_gate(phase, context)
    def guard(incoming):
        f['calls']['guard'].append(incoming)
        if failure == 'resource_refused': return dict(status='HOLD')
        if failure == 'utc_passed_during_resource':
            f['state']['utc'] = datetime(2026, 12, 12, 20, tzinfo=timezone.utc)
        return dict(status='ALLOW')
    f['kwargs'].update(source_gate=gate, guard=guard)
    with pytest.raises(ValueError): run(f)
    assert not f['output'].exists() and not f['calls']['transport'] and not f['calls']['publish']


def test_source_change_inside_gate_is_rechecked_before_initial_write(tmp_path, monkeypatch):
    f = batch_fixture(tmp_path)
    original = q.file_identity
    changed = [False]
    own = Path(q.__file__).resolve()
    def identity(path, cap=128 * 1024):
        value = original(path, cap)
        if Path(path) == own and changed[0]: value['sha256'] = '0' * 64
        return value
    def gate(phase, context):
        if phase == 'INITIAL': changed[0] = True
        return True
    monkeypatch.setattr(q, 'file_identity', identity)
    f['kwargs']['source_gate'] = gate
    with pytest.raises(ValueError): run(f)
    assert not f['output'].exists() and not f['calls']['guard'] and not f['calls']['transport']


def test_spent_request_inside_capture_is_rejected_before_request_callbacks(tmp_path):
    f = batch_fixture(tmp_path)
    observation = {}
    spent = tuple(f['handoff']['spent_requests'][0])
    def capture(worker, selector, row, output, budget, transport, guard):
        before = {key: len(f['calls'][key]) for key in ('source', 'guard', 'transport')}
        try: budget.before(*spent)
        finally:
            observation['before'] = before
            observation['after'] = {key: len(f['calls'][key]) for key in before}
    f['kwargs']['capture_adapter'] = SimpleNamespace(capture_parent=capture)
    receipt = run(f)
    assert observation['before'] == observation['after']
    assert receipt['status'] == 'HOLD' and receipt['new_costs']['attempts'] == 0
    assert not f['calls']['transport']


def test_ambiguous_first_attempt_cannot_repeat_or_reach_next_parent(tmp_path):
    f = batch_fixture(tmp_path)
    observation = {}
    def transport(method, url, budget):
        budget.before(method, url)
        f['calls']['transport'].append((method, url))
        prior = {key: len(f['calls'][key]) for key in ('source', 'guard')}
        try: budget.before(method, url)
        finally:
            observation['before'] = prior
            observation['after'] = {key: len(f['calls'][key]) for key in prior}
    f['kwargs']['transport'] = transport
    receipt = run(f)
    assert observation['before'] == observation['after']
    assert receipt['status'] == 'HOLD' and receipt['new_costs']['attempts'] == 1
    assert len(f['calls']['transport']) == 1


def test_late_request_gate_stops_before_simulated_provider_io(tmp_path):
    f = batch_fixture(tmp_path)
    old_gate = f['kwargs']['source_gate']
    f['kwargs']['source_gate'] = lambda phase, context: False if phase == 'BEFORE_REQUEST' else old_gate(phase, context)
    def transport(method, url, budget):
        budget.before(method, url)
        f['calls']['transport'].append((method, url))
    f['kwargs']['transport'] = transport
    receipt = run(f)
    assert receipt['status'] == 'HOLD' and receipt['new_costs']['attempts'] == 0
    assert not f['calls']['transport']


def test_final_independent_audit_failure_retains_costs_without_success(tmp_path):
    f = batch_fixture(tmp_path)
    f['kwargs']['audit_records'] = lambda *args: dict(status='HOLD', parents=128, requests=255, totals={})
    receipt = run(f)
    assert receipt['status'] == 'HOLD' and receipt['new_costs']['attempts'] == 255
    assert receipt['completed_parent_count'] == 128 and len(receipt['parent_results']) == 128


def test_effect_then_raise_publication_returns_reserved_failure_not_sidewritten_success(tmp_path):
    f = batch_fixture(tmp_path)
    def publisher(path, value):
        FakeWorker.save(path, value)
        raise OSError('PRIVATE_AFTER_PUBLICATION_CANARY')
    f['kwargs']['publish'] = publisher
    result = run(f)
    detail, disposition = q.receipt_detail(result)
    assert result['status'] == detail['status'] == 'HOLD'
    assert disposition == 'RESERVED_FAILURE_WRAPPER' and detail['new_costs']['attempts'] == 255
    assert json.loads((f['output'] / 'receipt.json').read_bytes())['status'] == 'PHASE_COMPLETE'
    assert json.loads((f['output'] / 'cleanup.reserve').read_bytes()) == result
    assert 'PRIVATE_AFTER_PUBLICATION_CANARY' not in json.dumps(result)


def test_callback_context_is_detached_from_contract_and_cost_state(tmp_path):
    f = batch_fixture(tmp_path)
    original = copy.deepcopy(f['contract'])
    def gate(phase, context):
        context['contract']['acquisition_seconds'] = 1
        context['contract']['source']['sha256'] = '0' * 64
        context['cumulative_costs_before']['attempts'] = 0
        return True
    f['kwargs']['source_gate'] = gate
    result = run(f)
    assert result['status'] == 'PHASE_COMPLETE' and f['contract'] == original
    assert result['cumulative_costs']['attempts'] == 1141 + 255


@pytest.mark.parametrize('change', ['fresh_disagrees', 'promoted_diagnostic', 'missing_previous',
                                  'wrong_head_id', 'head_to_completed_parent'])
def test_handoff_partition_and_virtual_head_cannot_be_substituted(change):
    _, args = synthetic_handoff()
    if change == 'fresh_disagrees': args['fresh']['trailing_HEAD']['request_id'] = '124'
    elif change == 'promoted_diagnostic':
        args['saved']['source_adopted'] = args['fresh']['source_adopted'] = True
    elif change == 'missing_previous': args['receipts'][0]['parent_results'].pop(next(iter(args['receipts'][0]['parent_results'])))
    elif change == 'wrong_head_id':
        args['saved']['trailing_HEAD']['request_id'] = args['fresh']['trailing_HEAD']['request_id'] = '124'
    else:
        key = next(iter(args['receipts'][0]['parent_results']))
        args['saved']['trailing_HEAD']['source_key'] = args['fresh']['trailing_HEAD']['source_key'] = key
    with pytest.raises(ValueError): h.compose(**args)
