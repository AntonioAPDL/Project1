#!/usr/bin/env python3
"""Derivative technical handoff from the closed fourth GEFS metadata batch.

The original HOLD, ledgers, controls and scientific decisions remain unchanged.
This module grants no collection authority and does not replay the older full
project ancestry. That source-bound proof remains a separate launch gate.
"""
from __future__ import annotations
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path

import audit_gefs_capacity_partial_closeout as diagnostic

MIB = 1024**2
DIAGNOSTIC_REF = dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd/docs/model_audit/gefs_capacity_partial_closeout_20261212.json',
    bytes=113714, sha256='023f8d10f66698e67efedbf91b5e932007eccc29cc387c8aac86bc68fc3253ff')
FLAGS = dict(execution_authorized=False, acquisition_authorized=False, source_adopted=False,
    input_release_promoted=False, fitting_authorized=False, model_fits_started=0,
    native_GRIB_GETs=0, new_HTTP_requests=0, original_receipts_changed=False,
    original_ledgers_changed=False, old_allowances_reset=False, full_ancestry_replayed=False)


def need(ok, message='PARTIAL_HANDOFF_REFUSED'):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return diagnostic.canonical(value)


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def receipt_detail(value):
    """Unwrap a reserved failure without turning its detail into success."""
    if value.get('kind') == 'gefs_preallocated_successor_cleanup_v1':
        need(value.get('status') == 'HOLD' and value.get('new_work_authorized') is False
             and type(value.get('scientific_HTTP_requests')) is int and value['scientific_HTTP_requests'] == 0)
        result = value['detail']
        need(type(result) is dict and result.get('status', '').startswith('HOLD'))
        return result, 'RESERVED_FAILURE_WRAPPER'
    need(type(value) is dict and value.get('kind') in
         ('gefs_successor_parent_receipt_v1', 'rolling_gefs_metadata_inventory_receipt',
          'gefs_cached_pilot_requalification_receipt_v1'))
    if value['kind'] == 'gefs_cached_pilot_requalification_receipt_v1':
        need(value.get('status') == 'phase_complete' and type(value.get('parent_results')) is dict
             and len(value['parent_results']) == 1)
    return value, 'NORMAL_RECEIPT'


def ledger_registry(raw, allowed):
    """Read exact metadata spending only, including failed historical statuses."""
    need(raw.endswith(b'\n') and len(raw) <= 8*MIB)
    pending, responses, settled, order = {}, set(), set(), []
    costs = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
    for line in raw.splitlines():
        need(0 < len(line) <= 256*1024)
        event = diagnostic.strict_json(line); canonical(event)
        kind, key = event['event'], event['request_id']
        need(type(key) is str)
        if kind == 'metadata_request':
            query = (event['method'], event['url'])
            need(key not in pending and key not in settled and query in allowed and query not in order)
            need(type(event['body_reservation']) is int and event['body_reservation'] == (131072 if query[0] == 'GET' else 0)
                 and type(event['header_reservation']) is int and event['header_reservation'] == 16384)
            issued = datetime.fromisoformat(event['at_utc'])
            need(issued.utcoffset() is not None and issued.utcoffset().total_seconds() == 0
                 and issued < diagnostic.REVIEW)
            pending[key] = dict(body=0, header=0, body_cap=event['body_reservation'])
            order.append(query); costs['attempts'] += 1
        elif kind in ('metadata_header_charge', 'metadata_body_charge'):
            part = 'header' if kind == 'metadata_header_charge' else 'body'
            observed, uncertain = event['observed_bytes'], event['uncertain_bytes']
            need(key in pending and type(observed) is int and type(uncertain) is int
                 and min(observed, uncertain) >= 0 and observed + uncertain > 0)
            pending[key][part] += observed + uncertain
            need(pending[key][part] <= (16384 if part == 'header' else pending[key]['body_cap']))
            costs[part] += observed + uncertain; costs['uncertain_'+part] += uncertain
        elif kind == 'metadata_response':
            need(key in pending and key not in responses and type(event['status']) is int
                 and 100 <= event['status'] <= 599)
            responses.add(key)
        else:
            need(kind == 'metadata_settled' and key in pending and key in responses)
            pending.pop(key); settled.add(key)
    need(not pending and len(order) == len(settled) == len(responses))
    return order, costs


def compose(saved, fresh, plan, handoff, manifest, metadata, failure, receipts, ledgers):
    """Pure exact partition, with already identity-bound documents as input."""
    stable = ('kind', 'status', 'original_plan', 'original_authority', 'failed_receipt', 'closed_ledger',
        'costs', 'cumulative_metadata_costs', 'prior_successful_batch_closures', 'prior_accepted_parents',
        'closed_parent_records_checked', 'completed_parent_candidates', 'trailing_HEAD',
        'conditional_remaining_method_url_sha256', 'input_file_identities')
    need(all(saved[key] == fresh[key] for key in stable))
    need(saved['status'] == 'DIAGNOSTIC_PASS_ACCEPTANCE_AND_CONTINUATION_HELD'
         and all(type(saved[key]) is type(value) and saved[key] == value for key, value in diagnostic.FLAGS.items()))
    original_rows = metadata['tasks']; original = {row['task']['source_key']: row for row in original_rows}
    need(len(original_rows) == len(original) == 960)
    original_domain = diagnostic.query_domain(original_rows)
    need(len(original_domain) == len(set(original_domain)) == 1896)
    allowed = set(original_domain)
    spent, totals = [], Counter()
    for raw in ledgers:
        queries, costs = ledger_registry(raw, allowed)
        need(not set(spent).intersection(queries))
        spent.extend(queries); totals.update(costs)
    expected_costs = dict(attempts=1141, body=3115427, header=455886, uncertain_body=0, uncertain_header=0)
    need(dict(totals) == expected_costs and saved['cumulative_metadata_costs'] ==
         {key: expected_costs[key] for key in ('attempts', 'body', 'header')})
    previous = {}
    for receipt in receipts:
        value, _ = receipt_detail(receipt)
        for key, ref in value['parent_results'].items():
            need(key in original and key not in previous)
            previous[key] = ref
    need(len(previous) == 521)
    provisional = saved['completed_parent_candidates']
    need(len(provisional) == 61 and set(failure['parent_results']) == {row['source_key'] for row in provisional})
    complete = dict(previous)
    for candidate in provisional:
        key = candidate['source_key']
        need(key in original and key not in complete and failure['parent_results'][key] == candidate['parent_record'])
        complete[key] = candidate['parent_record']
    remaining = [manifest['remaining_rows'][i] for i in handoff['remaining']['remaining_row_indices']]
    ordered = [remaining[i] for batch in plan['batch_row_indices'] for i in batch]
    need(len(ordered) == 823 and len({row['task']['source_key'] for row in ordered}) == 823)
    remaining_rows = [dict(row) for row in ordered if row['task']['source_key'] not in complete]
    need(len(remaining_rows) == 378 and len(complete) == 582
         and set(complete).isdisjoint(row['task']['source_key'] for row in remaining_rows)
         and set(complete) | {row['task']['source_key'] for row in remaining_rows} == set(original))
    last = saved['trailing_HEAD']; key = last['source_key']
    need(last['kind'] == 'VIRTUAL_DERIVATION_FROM_CLOSED_SETTLEMENT_ONLY'
         and last['original_ledger'] == saved['closed_ledger'] and last['request_id'] == '123'
         and last['method'] == 'HEAD' and type(last['status']) is int and last['status'] == 200
         and last['receipt_bound_parent_record_exists'] is False and last['partial_HEAD_promoted_to_parent'] is False)
    matches = [row for row in remaining_rows if row['task']['source_key'] == key]
    need(len(matches) == 1)
    row = matches[0]
    need(row['parent'] is None and row['index_payload'] is None and last['url'] == row['task']['url']
         and ('HEAD', last['url']) in spent and ('GET', last['url']+'.idx') not in spent)
    headers = last['response_headers']; size = headers['Content-Length']
    need(type(size) is str and size.isdecimal() and int(size) > 0
         and type(headers['ETag']) is str and headers['ETag'] and type(headers['Last-Modified']) is str)
    row['parent'] = dict(size=int(size), etag=headers['ETag'], last_modified=headers['Last-Modified'])
    row['journal_derived_parent_evidence'] = dict(kind='QUALIFIED_CLOSED_HEAD_IDENTITY',
        original_ledger=last['original_ledger'], failed_receipt=saved['failed_receipt'], request_id='123',
        method='HEAD', url=last['url'], response_headers=headers, old_parent_record_exists=False)
    remaining_rows = [row] + [other for other in remaining_rows if other['task']['source_key'] != key]
    residual = diagnostic.query_domain(remaining_rows)
    need(len(residual) == len(set(residual)) == 755 and not set(residual).intersection(spent)
         and set(residual) | set(spent) == allowed
         and digest(residual) == saved['conditional_remaining_method_url_sha256'])
    # The diagnostic digest uses original order. Moving the HEAD-only row first
    # does not change it: it was the first unfinished row of the stopped prefix.
    batches = [list(range(i, min(i+128, len(remaining_rows)))) for i in range(0, len(remaining_rows), 128)]
    need([len(batch) for batch in batches] == [128, 128, 122])
    query_counts = [len(diagnostic.query_domain([remaining_rows[i] for i in batch])) for batch in batches]
    need(query_counts == [255, 256, 244])
    return dict(kind='gefs_partial_metadata_handoff_v1', status='TECHNICAL_HANDOFF_QUALIFIED_NOT_AUTHORIZED',
        original_plan=saved['original_plan'], original_authority=saved['original_authority'],
        original_handoff=plan['handoff'], predecessor_manifest=handoff['predecessor_manifest'],
        metadata_plan=plan['metadata_plan'], original_sources=plan['sources'],
        full_ancestry=handoff['full_ancestry'], original_projection=handoff['remaining'],
        prior_accepted_parents=521, qualified_partial_parents=61, technically_complete_parents=582,
        previously_accepted_parent_records=previous, newly_qualified_parent_records={c['source_key']: c['parent_record'] for c in provisional},
        trailing_HEAD_evidence=row['journal_derived_parent_evidence'], rows=remaining_rows,
        batch_row_indices=batches, batch_parent_counts=[128, 128, 122], batch_query_counts=query_counts,
        residual_requests=residual, residual_requests_sha256=digest(residual),
        spent_requests=spent, spent_requests_sha256=digest(spent), inherited_costs=expected_costs,
        remaining_caps=dict(attempts=755, body=128*MIB-3115427, header=32*MIB-455886),
        global_caps=dict(attempts=1896, body=128*MIB, header=32*MIB, retained=24*MIB),
        producer_closure=fresh['producer_closure'], old_HOLD_preserved=True,
        journal_HEAD_is_not_an_old_parent_record=True, scientific_eligibility_qualified=False, **FLAGS)


def prepare(*, diagnostic_ref=DIAGNOSTIC_REF, diagnostic_replayer=None):
    reader = diagnostic.Reader(total_cap=64*MIB)
    saved = reader.bound_json(diagnostic_ref, 256*1024)
    source = saved['source']; reader.read(source['path'], 128*1024, source)
    if diagnostic_replayer is None:
        spec = importlib.util.spec_from_file_location('_closed_partial_diagnostic', source['path'])
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        diagnostic_replayer = module.build
    fresh = diagnostic_replayer()
    # Include the frozen diagnostic's exact native-index/parent/control inputs
    # in this derivative's final reread and later immutable launch witnesses.
    for reference in fresh['input_file_identities']:
        reader.read(reference['path'], 8*MIB, reference)
    plan = reader.bound_json(saved['original_plan'])
    handoff = reader.bound_json(plan['handoff'])
    manifest = reader.bound_json(handoff['predecessor_manifest'])
    metadata = reader.bound_json(plan['metadata_plan'])
    failure = reader.bound_json(saved['failed_receipt'])
    receipt_refs = [run['receipt'] for run in handoff['prior_runs']]
    receipt_refs += [row['receipt'] for row in saved['prior_successful_batch_closures']]
    receipts = [reader.bound_json(ref) for ref in receipt_refs]
    ledger_refs = [run['ledger'] for run in handoff['prior_runs']]
    ledger_refs += [receipt['ledger'] for receipt in receipts[len(handoff['prior_runs']):]]
    ledger_refs += [saved['closed_ledger']]
    need(len(ledger_refs) == len({ref['path'] for ref in ledger_refs}) == 7)
    ledgers = [reader.read(ref['path'], 8*MIB, ref)[0] for ref in ledger_refs]
    result = compose(saved, fresh, plan, handoff, manifest, metadata, failure, receipts, ledgers)
    own_ref = reader.read(Path(__file__).resolve(), 128*1024)[1]
    reader.recheck_consumed()
    result.update(source=own_ref, diagnostic=diagnostic_ref, consumed_references=list(reader.references.values()),
        final_input_identities_rechecked=True, metadata_ledgers_replayed=7, metadata_ledger_refs=ledger_refs)
    need(len(canonical(result)) <= MIB)
    return result


if __name__ == '__main__':
    print(canonical(prepare()).decode(), end='')
