#!/usr/bin/env python3
"""One source-bound cold ancestry projection, without any acquisition path."""
from __future__ import annotations
from collections import Counter
import importlib.util
from pathlib import Path
import sys

import prepare_gefs_partial_handoff as handoff_module
import audit_gefs_capacity_partial_closeout as evidence

MIB = 1024**2


def need(ok):
    if not ok:
        raise ValueError('PARTIAL_PROJECTION_REFUSED')


def ancestry_references(rows):
    """Keep the frozen worker's explicit prefix-vs-whole ledger contracts."""
    need(type(rows) is list)
    refs, prefixes = [], {}
    for row in rows:
        need(type(row) is dict and set(row) == {'identity', 'prefix'} and type(row['prefix']) is bool)
        ref = row['identity']
        need(type(ref) is dict and set(ref) == {'path', 'bytes', 'sha256'}
             and type(ref['path']) is str and type(ref['bytes']) is int and ref['bytes'] >= 0
             and type(ref['sha256']) is str and len(ref['sha256']) == 64
             and ref['path'] not in prefixes)
        refs.append(ref); prefixes[ref['path']] = row['prefix']
    return refs, prefixes


def compile_projection(base_counts, metadata_counts, handoff, expected_prefix, *, exact, counts_digest):
    """Pure projection over a completely replayed counter, including absent keys."""
    need(type(base_counts) in (Counter, dict) and type(metadata_counts) in (list, tuple) and len(metadata_counts) == 7)
    full = Counter(base_counts); metadata = Counter()
    need(all(type(key) is str and type(value) is int and value >= 0 for key, value in full.items()))
    prefix = None
    for index, counts in enumerate(metadata_counts):
        need(type(counts) in (Counter, dict) and all(type(key) is str and type(value) is int and value == 1
                                                   for key, value in counts.items()))
        need(not set(metadata).intersection(counts))
        full.update(counts); metadata.update(counts)
        if index == 2:
            need(len(full) == expected_prefix['distinct_keys'] and sum(full.values()) == expected_prefix['attempts']
                 and counts_digest(full) == expected_prefix['counts_sha256'])
            prefix = dict(distinct_keys=len(full), attempts=sum(full.values()), counts_sha256=counts_digest(full))
    spent = Counter({exact(*query): 1 for query in handoff['spent_requests']})
    need(metadata == spent and len(metadata) == sum(metadata.values()) == 1141)
    requested = [tuple(query) for query in handoff['residual_requests']]
    need(len(requested) == len(set(requested)) == 755 and not set(requested).intersection(map(tuple, handoff['spent_requests'])))
    result = []
    for method, url in requested:
        value = full[exact(method, url)]
        need(type(value) is int and 0 <= value < 2)
        result.append(dict(method=method, url=url, historical_count=value))
    return dict(kind='gefs_partial_cold_ancestry_projection_v1', status='PROJECTED_NOT_AUTHORIZED',
        old_prefix_reproduced=prefix, full_replayed_ancestry=dict(distinct_keys=len(full), attempts=sum(full.values()),
            counts_sha256=counts_digest(full)), metadata_requests_replayed=1141,
        metadata_request_counts_sha256=counts_digest(metadata), projection=result,
        projection_sha256=handoff_module.digest(result), projection_queries=755,
        absent_keys_evaluated_after_complete_replay=True, full_ancestry_replayed=True,
        prospective_metadata_retries_authorized=False, acquisition_authorized=False,
        source_adopted=False, fitting_authorized=False, model_fits_started=0, new_HTTP_requests=0)


def prepare(handoff_ref):
    reader = evidence.Reader(total_cap=16*MIB)
    handoff = reader.bound_json(handoff_ref, MIB)
    need(handoff['kind'] == 'gefs_partial_metadata_handoff_v1' and handoff['acquisition_authorized'] is False
         and handoff['full_ancestry_replayed'] is False and handoff['metadata_ledgers_replayed'] == 7)
    plan = reader.bound_json(handoff['original_plan'])
    source = plan['source']; reader.read(source['path'], 128*1024, source)
    sys.path.insert(0, str(Path(source['path']).parent))
    spec = importlib.util.spec_from_file_location('_partial_projection_old_controller', source['path'])
    controller = importlib.util.module_from_spec(spec); sys.modules[spec.name] = controller; spec.loader.exec_module(controller)
    _, prior_handoff = controller.baseline()
    need(prior_handoff['full_ancestry'] == handoff['full_ancestry'])
    worker = controller.load(plan['sources']['worker'], '_partial_projection_original_worker')
    ledger_refs = handoff['metadata_ledger_refs']; native_rows = handoff['full_ancestry']['ledger_refs']
    native_refs, prefixes = ancestry_references(native_rows)
    need(len(ledger_refs) == 7 and len({ref['path'] for ref in native_refs+ledger_refs}) == len(native_refs)+7)
    # Hash all explicitly retained inputs once, then use inode/ctime witnesses to
    # detect any later change without repeatedly reading the large old ledgers.
    refs = [handoff_ref, source, plan['sources']['worker'], *native_refs, *ledger_refs,
            *handoff['consumed_references']]
    unique = {}
    for ref in refs:
        need(ref['path'] not in unique or unique[ref['path']] == ref)
        unique[ref['path']] = ref
    for ref in unique.values():
        if ref['path'] in prefixes:
            worker.checked(ref, prefix=prefixes[ref['path']])
        else:
            controller.checked(ref)
    witnesses = controller.stamps(list(unique.values()))
    base = worker.ancestry_counts(native_rows)
    metadata_counts = []
    for ref in ledger_refs:
        raw = reader.read(ref['path'], 8*MIB, ref)[0]
        metadata_counts.append(worker.request_events(raw))
    result = compile_projection(base, metadata_counts, handoff, handoff['full_ancestry'],
        exact=worker.exact, counts_digest=controller.counts_digest)
    need(controller.stamps(list(unique.values())) == witnesses)
    own = reader.read(Path(__file__).resolve(), 128*1024)[1]
    reader.recheck_consumed()
    result.update(source=own, handoff=handoff_ref, old_controller=source,
        original_worker=plan['sources']['worker'], full_native_ledger_refs=native_rows,
        metadata_ledger_refs=ledger_refs, immutable_witness_references=list(unique.values()),
        immutable_stat_witnesses={path: list(stamp) for path, stamp in witnesses.items()},
        final_immutable_witnesses_rechecked=True)
    need(len(handoff_module.canonical(result)) <= MIB)
    return result
