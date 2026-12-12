#!/usr/bin/env python3
"""Finite one-pass batch core; ownership and provider authority are external.

All transports, source/resource gates, publication and independent audit are
mandatory injections. No default transport, CLI, authority or process is made.
"""
from __future__ import annotations
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import time

import audit_gefs_capacity_partial_closeout as evidence
import continue_gefs_bounded_metadata as frozen
import prepare_gefs_partial_handoff as handoff_module

MIB = 1024**2
FLAGS = dict(source_adopted=False, input_release_promoted=False, fitting_authorized=False,
    model_fits_started=0, native_GRIB_GETs=0, retries_authorized=False,
    old_allowances_reset=False, original_receipts_changed=False, original_ledgers_changed=False)
CONTRACT_KEYS = {'kind', 'source', 'handoff_sha256', 'batch_number', 'output_root', 'review_utc',
                 'expires_utc', 'acquisition_seconds', 'qualification_only'}


def need(ok):
    if not ok:
        raise ValueError('PARTIAL_BATCH_REFUSED')


def canonical(value):
    return handoff_module.canonical(value)


def detached(value):
    return evidence.strict_json(canonical(value))


def digest(value):
    return handoff_module.digest(value)


def integer(value):
    need(type(value) is int and value >= 0)
    return value


def file_identity(path, cap=128*1024):
    return evidence.Reader(total_cap=cap).read(path, cap)[1]


def receipt_detail(value):
    if value.get('kind') == 'gefs_partial_batch_reserved_failure_v1':
        need(value.get('status') == 'HOLD' and value.get('new_work_authorized') is False)
        detail = value['detail']
        need(detail['status'] == 'HOLD')
        return detail, 'RESERVED_FAILURE_WRAPPER'
    need(value.get('kind') == 'gefs_partial_batch_receipt_v1')
    return value, 'NORMAL_RECEIPT'


def scope(contract, handoff, historical_projection, prior_receipts):
    """Pure rejection comes before every callback, file creation or provider I/O."""
    need(type(contract) is dict and set(contract) == CONTRACT_KEYS
         and contract['kind'] == 'gefs_partial_batch_contract_v1'
         and contract['handoff_sha256'] == digest(handoff)
         and handoff['kind'] == 'gefs_partial_metadata_handoff_v1'
         and handoff['status'] == 'TECHNICAL_HANDOFF_QUALIFIED_NOT_AUTHORIZED')
    number = integer(contract['batch_number'])
    need(1 <= number <= 3 and type(contract['qualification_only']) is bool
         and type(contract['acquisition_seconds']) is int and contract['acquisition_seconds'] == 7200)
    need(handoff['batch_parent_counts'] == [128, 128, 122] and handoff['batch_query_counts'] == [255, 256, 244])
    for key in ('acquisition_authorized', 'execution_authorized', 'source_adopted', 'fitting_authorized', 'full_ancestry_replayed'):
        need(handoff[key] is False)
    rows = handoff['rows']; batches = handoff['batch_row_indices']
    need(type(rows) is list and len(rows) == 378 and type(batches) is list and len(batches) == 3
         and [index for batch in batches for index in batch] == list(range(378)))
    need(all(type(index) is int for batch in batches for index in batch)
         and [len(batch) for batch in batches] == [128, 128, 122])
    residual = [tuple(query) for query in handoff['residual_requests']]
    spent = [tuple(query) for query in handoff['spent_requests']]
    need(len(residual) == len(set(residual)) == 755 and len(spent) == len(set(spent)) == 1141
         and digest(residual) == handoff['residual_requests_sha256']
         and digest(spent) == handoff['spent_requests_sha256'] and not set(residual).intersection(spent))
    need(evidence.query_domain(rows) == list(residual)
         and [len(evidence.query_domain([rows[i] for i in batch])) for batch in batches] == [255, 256, 244]
         and len({row['task']['source_key'] for row in rows}) == 378)
    inherited = handoff['inherited_costs']
    need(set(inherited) == {'attempts', 'body', 'header', 'uncertain_body', 'uncertain_header'}
         and all(type(value) is int and value >= 0 for value in inherited.values())
         and inherited == dict(attempts=1141, body=3115427, header=455886, uncertain_body=0, uncertain_header=0))
    need(handoff['global_caps'] == dict(attempts=1896, body=128*MIB, header=32*MIB, retained=24*MIB)
         and all(type(value) is int for value in handoff['global_caps'].values()))
    need(type(prior_receipts) in (tuple, list) and len(prior_receipts) == number-1)
    costs = dict(inherited); completed = set(); prior_queries = set()
    for index, claimed in enumerate(prior_receipts, 1):
        prior, disposition = receipt_detail(claimed)
        need(disposition == 'NORMAL_RECEIPT' and prior['status'] == 'PHASE_COMPLETE'
             and type(prior['batch_number']) is int and prior['batch_number'] == index
             and prior['handoff_sha256'] == contract['handoff_sha256'] and prior['error_category'] is None
             and type(prior.get('qualification_only')) is bool
             and prior['qualification_only'] is contract['qualification_only']
             and prior['source'] == contract['source']
             and all(type(prior.get(key)) is type(value) and prior.get(key) == value for key, value in FLAGS.items()))
        expected_keys = {rows[i]['task']['source_key'] for i in batches[index-1]}
        need(set(prior['parent_results']) == expected_keys and not completed.intersection(expected_keys))
        completed.update(expected_keys)
        expected_requests = set(evidence.query_domain([rows[i] for i in batches[index-1]]))
        need(prior['new_costs']['attempts'] == len(expected_requests)
             and prior['new_costs']['uncertain_body'] == prior['new_costs']['uncertain_header'] == 0)
        for key in costs:
            costs[key] += integer(prior['new_costs'][key])
        need(prior['cumulative_costs'] == costs)
        prior_queries.update(expected_requests)
    selected = [rows[i] for i in batches[number-1]]
    domain = set(evidence.query_domain(selected))
    need(not domain.intersection(spent) and not domain.intersection(prior_queries)
         and len(domain) == handoff['batch_query_counts'][number-1]
         and type(historical_projection) in (dict, Counter))
    need(all(type(value) is int and 0 <= value < 2 for value in historical_projection.values()))
    need(set(historical_projection) == domain)
    need(costs['attempts'] + sum(handoff['batch_query_counts'][number-1:]) == 1896
         and costs['body'] <= 128*MIB and costs['header'] <= 32*MIB)
    return selected, domain, costs, set(spent) | prior_queries


class WorkerProxy:
    def __init__(self, worker, compatibility, rows, admit):
        self.worker, self.compatibility, self.admit = worker, compatibility, admit
        self.proofs = {row['task']['source_key']: row['journal_derived_parent_evidence']
                       for row in rows if 'journal_derived_parent_evidence' in row}
    def __getattr__(self, key):
        return getattr(self.worker, key)
    def validate_ranges(self, selector, task, raw, parent):
        return self.compatibility.validate_ranges(self.worker, selector, task, raw, parent)
    def save(self, path, value):
        value = detached(value)
        key = value.get('source_key')
        if key in self.proofs:
            need(value['parent_retrieval'] == dict(kind='retained_bound_parent_identity'))
            value['journal_derived_parent_evidence'] = detached(self.proofs[key])
        self.admit('BEFORE_PARENT_PUBLICATION', 16*1024)
        return self.worker.save(path, value)


def _run_batch(contract, handoff, *, worker, selector, capture_adapter, compatibility,
              source_gate, guard, transport, publish, audit_records, historical_projection,
              prior_receipts=(), clock=time.monotonic, utc_now=lambda: datetime.now(timezone.utc)):
    """Run only under externally owned process/resource/provider authorization.

    Source and resource callbacks are trusted bounded local functions. The parent
    must enforce OS limits, wall time, owned cleanup and a finite grant. Supplied
    prior receipts require independent producer/ledger acceptance by source_gate.
    """
    contract, handoff = detached(contract), detached(handoff)
    historical_projection = dict(historical_projection)
    rows, domain, before_costs, banned = scope(contract, handoff, historical_projection, prior_receipts)
    output = Path(contract['output_root'])
    need(output.is_absolute() and output.resolve() == output and not output.exists())
    review, expiry = [datetime.fromisoformat(contract[key]) for key in ('review_utc', 'expires_utc')]
    need(review.utcoffset() is not None and review.utcoffset().total_seconds() == 0
         and expiry.utcoffset() is not None and expiry.utcoffset().total_seconds() == 0 and review < expiry)
    def tick():
        value = clock(); need(type(value) in (int, float) and math.isfinite(value)); return value
    deadline = tick() + contract['acquisition_seconds']
    source = file_identity(Path(__file__).resolve())
    need(contract['source'] == source)
    def check_clock():
        moment = utc_now()
        need(isinstance(moment, datetime) and moment.utcoffset() is not None
             and moment.utcoffset().total_seconds() == 0 and moment < review and moment < expiry
             and tick() + 30 < deadline)
    def admit(phase, incoming=0):
        check_clock()
        need(file_identity(Path(source['path'])) == source)
        context = dict(batch_number=contract['batch_number'], output_root=str(output),
            handoff_sha256=contract['handoff_sha256'], incoming=integer(incoming),
            cumulative_costs_before=before_costs, contract=contract)
        need(source_gate(phase, detached(context)) is True)
        check_clock()
        need(file_identity(Path(source['path'])) == source)
        if incoming:
            verdict = guard(incoming)
            need(verdict is True or type(verdict) is dict and verdict.get('status') == 'ALLOW')
            check_clock(); need(source_gate('AFTER_RESOURCE_'+phase, detached(context)) is True)
            check_clock()
            need(file_identity(Path(source['path'])) == source)
    admit('INITIAL', 512*1024)
    need(not output.exists())
    output.mkdir(); (output/'parents').mkdir(); (output/'indexes').mkdir()
    (output/'requests.jsonl').touch()
    reserve = output/'cleanup.reserve'
    with reserve.open('xb') as stream:
        stream.write(bytes(32768)); stream.flush(); os.fsync(stream.fileno())
    spend = dict(attempts=before_costs['attempts'], body_bytes=before_costs['body'],
        header_bytes=before_costs['header'], attempt_keys={worker.exact(*query) for query in banned})
    projection = Counter({worker.exact(*query): value for query, value in historical_projection.items()})
    budget = frozen.one_pass_budget(worker, domain, output, projection, spend,
        lambda incoming=0: admit('RESOURCE_GUARD', incoming or 1), len(domain), deadline)
    original_before, issued = budget.before, set()
    def before(method, url):
        query = method, url
        need(query in domain and query not in banned and query not in issued)
        admit('BEFORE_REQUEST')
        issued.add(query)  # An ambiguous attempted reservation cannot be retried.
        return original_before(method, url)
    budget.before = before
    complete, status, error = {}, 'PHASE_COMPLETE', None
    proxy = WorkerProxy(worker, compatibility, rows, admit)
    try:
        for row in rows:
            admit('BEFORE_PARENT')
            key = row['task']['source_key']
            need(key not in complete)
            complete[key] = capture_adapter.capture_parent(proxy, selector, detached(row), output,
                budget, transport, lambda incoming=0: admit('CAPTURE_GUARD', incoming or 1))
        admit('BEFORE_INDEPENDENT_AUDIT')
        proof = audit_records(detached(rows), detached(complete), budget.ledger)
        need(proof['status'] == 'PASS' and type(proof['parents']) is int and proof['parents'] == len(rows)
             and type(proof['requests']) is int and proof['requests'] == len(domain))
        observed = dict(attempts=budget.new, body=budget.body, header=budget.header,
                        uncertain_body=budget.uncertain_body, uncertain_header=budget.uncertain_header)
        need(proof['totals'] == observed and len(issued) == len(domain)
             and observed['uncertain_body'] == observed['uncertain_header'] == 0)
    except BaseException:
        status, error = 'HOLD', 'CAPTURE_GATE_OR_AUDIT_REFUSED'
    new = dict(attempts=integer(budget.new), body=integer(budget.body), header=integer(budget.header),
        uncertain_body=integer(budget.uncertain_body), uncertain_header=integer(budget.uncertain_header))
    cumulative = {key: before_costs[key]+new[key] for key in new}
    need(cumulative['attempts'] <= 1896 and cumulative['body'] <= 128*MIB and cumulative['header'] <= 32*MIB)
    value = dict(kind='gefs_partial_batch_receipt_v1', status=status, source=source,
        handoff_sha256=contract['handoff_sha256'], batch_number=contract['batch_number'],
        qualification_only=contract['qualification_only'], new_costs=new, cumulative_costs=cumulative,
        parent_results=complete, completed_parent_count=len(complete), ledger=file_identity(budget.ledger, 8*MIB),
        error_category=error, finished_utc=utc_now().isoformat(), **FLAGS)
    try:
        admit('BEFORE_RECEIPT_PUBLICATION', 128*1024)
        need(len(canonical(value)) <= 128*1024)
        ref = publish(output/'receipt.json', detached(value))
        need(ref == file_identity(output/'receipt.json'))
    except BaseException:
        # Rewrite only the already allocated private reserve. The full native
        # objects and journal stay retained; no successful closure is invented.
        detail = dict(value, status='HOLD', error_category='RECEIPT_PUBLICATION_REFUSED',
            parent_results={}, completed_parent_keys_sha256=digest(sorted(complete)))
        wrapper = dict(kind='gefs_partial_batch_reserved_failure_v1', status='HOLD',
            new_work_authorized=False, detail=detail)
        raw = canonical(wrapper); need(len(raw) <= 32768)
        with reserve.open('r+b') as stream:
            stream.seek(0); stream.write(raw); stream.truncate(); stream.flush(); os.fsync(stream.fileno())
        return wrapper
    return value


def run_batch(contract, handoff, *, worker, selector, capture_adapter, compatibility,
              source_gate, guard, transport, publish, audit_records, historical_projection,
              prior_receipts=(), clock=time.monotonic, utc_now=lambda: datetime.now(timezone.utc)):
    """Public boundary: provider/callback exception text never becomes a result."""
    try:
        return _run_batch(contract, handoff, worker=worker, selector=selector,
            capture_adapter=capture_adapter, compatibility=compatibility, source_gate=source_gate,
            guard=guard, transport=transport, publish=publish, audit_records=audit_records,
            historical_projection=historical_projection, prior_receipts=prior_receipts,
            clock=clock, utc_now=utc_now)
    except Exception:
        raise ValueError('PARTIAL_BATCH_REFUSED') from None
