#!/usr/bin/env python3
"""Read-only GEFS progress and a compact, historically verified batch handoff.

The handoff is evidence, never an acquisition authority. No file or lock is
created, no old receipt is rewritten, and no provider connection is permitted.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
from types import SimpleNamespace

MIB = 1024**2
FROZEN = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_bounded_reader_recovery_20261211')
ACCEPTANCE = dict(path=str(FROZEN/'scripts/accept_gefs_bounded_metadata_clock.py'),
                  bytes=28762, sha256='e82e411fdf95a16b634696cd9c6cf150889e242633ab7a0c58cfc647dd65f417')
AUTHORITY = dict(path=str(FROZEN/'docs/model_audit/gefs_metadata_clock_acceptance_authority_20261211.json'),
                 bytes=1650, sha256='68151787fe9d1b199774d6befc26a714747ddb6d6cffb16fd5129c27153d8e02')
FLAGS = dict(execution_authorized=False, network_requests=0, native_GRIB_GETs=0,
             model_fits_started=0, source_adopted=False, input_release_promoted=False,
             article_changed=False, reference_fits_modified=False,
             old_allowances_reset=False, original_receipts_changed=False)
_ACCEPTOR = None


def need(value, message):
    if not value:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def counts_digest(counts):
    """Same streamed exact-query digest as the original951 manifest."""
    value = hashlib.sha256()
    for key in sorted(counts):
        value.update(key.encode()+b'\0'+str(counts[key]).encode()+b'\0')
    return value.hexdigest()


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, 'Duplicate JSON key')
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, 'Nonfinite JSON'))


def stamp(row):
    return (row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns,
            row.st_ctime_ns, row.st_mode, row.st_nlink)


def read_bytes(path, maximum, *, growing=False):
    path = Path(path)
    need(path.is_absolute() and path == path.resolve(), 'Canonical absolute evidence path required')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= maximum, 'Bounded unaliased regular evidence required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), 'Evidence changed before open')
        raw = stream.read(before.st_size)
        after = os.fstat(stream.fileno())
        if growing:
            need(after.st_size >= before.st_size, 'Growing ledger shrank')
            stream.seek(0)
            need(stream.read(before.st_size) == raw, 'Growing ledger prefix changed')
            need((after.st_dev, after.st_ino, after.st_mode, after.st_nlink) ==
                 (before.st_dev, before.st_ino, before.st_mode, before.st_nlink), 'Ledger identity changed')
        else:
            need(stamp(after) == stamp(before), 'Evidence changed during read')
    current = path.lstat()
    need((current.st_dev, current.st_ino, current.st_mode, current.st_nlink) ==
         (before.st_dev, before.st_ino, before.st_mode, before.st_nlink), 'Evidence path changed')
    need(len(raw) == before.st_size, 'Short evidence read')
    return raw


def identity(path, maximum=64*MIB):
    raw = read_bytes(path, maximum)
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def bound(ref, maximum=4*MIB):
    need(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'}
         and type(ref['bytes']) is int and 0 < ref['bytes'] <= maximum,
         'Exact bounded evidence reference required')
    raw = read_bytes(ref['path'], maximum)
    need(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'],
         'Bound evidence changed')
    return raw


def acceptor():
    global _ACCEPTOR
    bound(ACCEPTANCE)
    if _ACCEPTOR is None:
        spec = importlib.util.spec_from_file_location('_handoff_frozen_acceptance', ACCEPTANCE['path'])
        value = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = value
        spec.loader.exec_module(value)
        _ACCEPTOR = value
    return _ACCEPTOR


def context():
    """Bind historical inputs without calling an expired admission routine."""
    a = acceptor()
    auth = parse(bound(AUTHORITY))
    plan = parse(bound(auth['plan']))
    c = a.controller()
    need(auth == a.make_authority(Path(auth['plan']['path'])) and auth['source'] == ACCEPTANCE,
         'Exact original acceptance authority required')
    grant = parse(bound(plan['production_authority']))
    producer = parse(bound(grant['plan']))
    manifest = parse(bound(producer['remaining_manifest']))
    need(plan['source'] == ACCEPTANCE and plan['producer'] == producer['source'] == a.CONTROLLER_REF
         and plan['production_authority'] == auth['production_authority']
         and plan['production_plan'] == grant['plan']
         and plan['remaining_manifest'] == producer['remaining_manifest']
         and grant['maximum_parents'] == 128 and type(grant['maximum_parents']) is int
         and producer['metadata_plan'] == manifest['metadata_plan'], 'Frozen producer lineage differs')
    need(grant['review_utc'] == plan['review_utc'] == a.REVIEW.isoformat()
         and grant['expires_utc'] == plan['expires_utc'] == a.EXPIRY.isoformat(),
         'Historical grant clocks differ')
    return SimpleNamespace(a=a, c=c, auth=auth, plan=plan, grant=grant,
                           producer=producer, manifest=manifest)


def ledger_snapshot(path, *, domain=None, review=None, expiry=None, checkpoint=None):
    """A complete-line progress prefix; in-flight requests remain pending."""
    raw = read_bytes(path, 64*MIB, growing=True)
    if checkpoint is not None:
        need(checkpoint['path'] == str(path)
             and hashlib.sha256(raw[:checkpoint['prefix_bytes']]).hexdigest() == checkpoint['sha256'],
             'Independently verified ledger prefix changed')
    end = raw.rfind(b'\n') + 1
    pending, responses, settled, exact = {}, set(), set(), set()
    totals = Counter()
    for line in raw[:end].splitlines():
        need(len(line) <= 256*1024, 'Oversized ledger line')
        event = parse(line)
        kind, key = event['event'], event['request_id']
        need(isinstance(key, str), 'String request ID required')
        if kind == 'metadata_request':
            query = event['method'], event['url']
            need(key not in pending and key not in settled and query not in exact,
                 'Duplicate request or exact query')
            if domain is not None:
                need(query in domain, 'Live request is outside the finite admitted metadata domain')
                issued = datetime.fromisoformat(event['at_utc'])
                need(issued.utcoffset() is not None and issued.utcoffset().total_seconds() == 0
                     and issued < review and issued < expiry, 'Live request is outside the historical grant clock')
            body_cap = 131072 if event['method'] == 'GET' else 0
            need(event['method'] in ('HEAD', 'GET')
                 and type(event['body_reservation']) is int and event['body_reservation'] == body_cap
                 and type(event['header_reservation']) is int and event['header_reservation'] == 16384,
                 'Live metadata reservation widened')
            exact.add(query)
            pending[key] = dict(body=0, header=0, body_cap=body_cap)
            totals['requests'] += 1
        elif kind in ('metadata_header_charge', 'metadata_body_charge'):
            observed, uncertain = event['observed_bytes'], event['uncertain_bytes']
            need(key in pending and type(observed) is int and type(uncertain) is int
                 and min(observed, uncertain) >= 0 and observed+uncertain > 0, 'Invalid live charge')
            part = 'body' if kind == 'metadata_body_charge' else 'header'
            pending[key][part] += observed+uncertain
            need(pending[key][part] <= (16384 if part == 'header' else pending[key]['body_cap']),
                 'Live metadata charge exceeds its reservation')
            totals[part+'_bytes'] += observed + uncertain
            totals['uncertain_'+part+'_bytes'] += uncertain
        elif kind == 'metadata_response':
            need(key in pending and key not in responses, 'Unbound live response')
            responses.add(key)
            need(type(event['status']) is int, 'Integer HTTP status required')
            totals['HTTP_'+str(event['status'])] += 1
        else:
            need(kind == 'metadata_settled' and key in pending and key in responses,
                 'Unbound live settlement')
            pending.pop(key)
            settled.add(key)
    return dict(complete_prefix_bytes=end, complete_prefix_sha256=hashlib.sha256(raw[:end]).hexdigest(),
                trailing_partial_line=bool(raw[end:]), responses=len(responses), settled=len(settled),
                pending=len(pending), **{k: totals[k] for k in
                ('requests', 'body_bytes', 'header_bytes', 'uncertain_body_bytes', 'uncertain_header_bytes')},
                HTTP_status_counts={k[5:]: v for k, v in totals.items() if k.startswith('HTTP_')})


def observe(ctx=None):
    ctx = ctx or context()
    a = ctx.a
    closed = a.closed_producers(ctx.plan)
    ledger = a.OUTPUT/'requests.jsonl'
    parents = list((a.OUTPUT/'parents').glob('*.json'))
    for path in parents:
        row = path.lstat()
        need(path == path.resolve() and stat.S_ISREG(row.st_mode) and row.st_nlink == 1,
             'Captured parent is aliased or special')
    need(len(parents) <= 128, 'More captured parents than the finite admitted scope')
    checkpoint = parse(read_bytes(a.CONTROL/'first_mixed12.audit.json', 128*1024))
    prefix = checkpoint['ledger_prefix']
    need(checkpoint['source'] == ctx.plan['producer']
         and checkpoint['authority'] == ctx.plan['production_authority']
         and checkpoint['status'] == 'PASS' and checkpoint['parents'] == checkpoint['requests'] == 12
         and prefix == dict(path=str(ledger), prefix_bytes=31345,
                            sha256='606b3a920f34c07557050e8b6d857fb49c7947a54c26323868a5fd3205ca913e'),
         'Exact first-twelve checkpoint required')
    status = 'ACTIVE' if not closed['all_closed'] else 'CLOSED_PENDING_ACCEPTANCE'
    if closed['all_closed'] and (a.OUTPUT/'receipt.json').exists():
        receipt = parse(read_bytes(a.OUTPUT/'receipt.json', 2*MIB))
        if receipt['status'] not in ('phase_complete', 'HOLD') or (receipt['status'] == 'HOLD'
                and receipt['error'] != ctx.plan['only_permitted_HOLD_error']):
            status = 'FAILED'
        if len(receipt.get('parent_results', {})) != 128:
            status = 'FAILED'
    return dict(kind='gefs_metadata_progress_observation_v1', status=status, observed_utc=now().isoformat(),
                captured_parents=len(parents), admitted_parents=128,
                admitted_parents_not_yet_captured=max(0, 128-len(parents)),
                captured_is_final_verified_completion=False, closed_producers=closed,
                first_twelve_checkpoint='PASS',
                ledger=ledger_snapshot(ledger, domain=ctx.c.query_domain(ctx.c.mixed_order(ctx.manifest['remaining_rows'])[:128]),
                    review=datetime.fromisoformat(ctx.grant['review_utc']),
                    expiry=datetime.fromisoformat(ctx.grant['expires_utc']), checkpoint=prefix),
                acceptance_certificate_present=a.CERTIFICATE.is_file(),
                successor_scope=None, **FLAGS)


def certificate_writer_closed(ctx, cert):
    recorded = cert['verifier_process']
    interpreter = ctx.grant['python_executable']
    command = [interpreter, '-B', ACCEPTANCE['path'], '--authority', AUTHORITY['path'], '--wait']
    need(type(recorded['pid']) is int and recorded['pid'] > 0
         and type(recorded['start_ticks']) is int and recorded['start_ticks'] > 0
         and recorded['exists'] is True and recorded['alive'] is True,
         'Exact acceptance writer witness required')
    need(recorded['argv'] == command, 'Acceptance writer command is not the bound cohort')
    actual = ctx.c.process_identity(recorded['pid'])
    active = actual.get('alive') and actual.get('start_ticks') == recorded['start_ticks']
    if active:
        need(actual['argv'] == recorded['argv'], 'Acceptance writer argv changed')
    return not active


def registry(prior_runs, output):
    known = {str(Path(run['directory'])) for run in prior_runs} | {str(output)}
    actual = {str(path) for path in output.parent.glob('run=*')}
    need(actual == known and all(Path(path) == Path(path).resolve() and Path(path).is_dir() for path in actual),
         'Unknown or aliased metadata run; handoff requires exact three-run closure')
    ledgers = {run['ledger']['path'] for run in prior_runs} | {str(output/'requests.jsonl')}
    observed = {str(path) for path in output.parent.rglob('requests.jsonl')}
    need(observed == ledgers and all(Path(path) == Path(path).resolve() for path in observed),
         'Unknown, missing or aliased physical metadata ledger')


def scope(manifest, selected_keys, worker, historical, spent):
    rows = manifest['remaining_rows']
    all_keys = [r['task']['source_key'] for r in rows]
    need(len(all_keys) == len(set(all_keys)) == 951 and len(selected_keys) == 128
         and selected_keys <= set(all_keys), 'Exact predecessor completion set required')
    indices = [i for i, key in enumerate(all_keys) if key not in selected_keys]
    remaining = [rows[i] for i in indices]
    modes = Counter()
    domain = {}
    for row in remaining:
        modes[('both_missing' if row['parent'] is None and row['index_payload'] is None else
               'HEAD_only_missing' if row['parent'] is None else 'other')] += 1
        for method, missing in [('HEAD', row['parent'] is None), ('GET', row['index_payload'] is None)]:
            if not missing:
                continue
            url = row['task']['url'] + ('.idx' if method == 'GET' else '')
            key = worker.exact(method, url)
            count = historical[key]
            need(key not in domain and key not in spent and type(count) is int and 0 <= count < 2,
                 'Duplicate, previously spent or exhausted successor query')
            domain[key] = count
    need(len(indices) == 823 and len(domain) == 1642
         and dict(modes) == dict(both_missing=819, HEAD_only_missing=4), 'Derived successor scope differs')
    return dict(remaining_row_indices=indices, remaining_parents=len(indices), remaining_queries=len(domain),
                row_index_basis='predecessor_manifest.remaining_rows_zero_based',
                HEADs=823, index_GETs=819, modes=dict(modes), query_projection_sha256=digest(domain),
                remaining_keys_sha256=digest([r['task']['source_key'] for r in remaining]),
                additional_body_reservation_bytes=819*128*1024,
                additional_header_reservation_bytes=1642*16384)


def prepare(ctx=None):
    ctx = ctx or context()
    a, c, p, manifest = ctx.a, ctx.c, ctx.producer, ctx.manifest
    need(a.closed_producers(ctx.plan)['all_closed'], 'Original producers are active; handoff is pending')
    need(a.CERTIFICATE.is_file(), 'Independent acceptance certificate is pending')
    certificate_ref = identity(a.CERTIFICATE)
    cert = parse(bound(certificate_ref))
    need(cert['kind'] == 'gefs_closed_metadata_clock_acceptance_certificate_v1'
         and cert['status'] == 'ACCEPTED_UNDER_ORIGINAL_PRODUCTION_GRANT'
         and cert['source'] == ACCEPTANCE and cert['acceptance_authority'] == AUTHORITY
         and cert['acceptance_plan'] == ctx.auth['plan']
         and cert['production_authority'] == ctx.plan['production_authority']
         and cert['production_plan'] == ctx.plan['production_plan']
         and c.typed_flags(cert, a.FLAGS), 'Source-bound acceptance certificate differs')
    need(certificate_writer_closed(ctx, cert), 'Acceptance writer is still closing')
    review = datetime.fromisoformat(ctx.grant['review_utc'])
    expiry = datetime.fromisoformat(ctx.grant['expires_utc'])
    finished = datetime.fromisoformat(cert['finished_utc'])
    need(finished.utcoffset() is not None and finished.utcoffset().total_seconds() == 0
         and finished < review and finished < expiry
         and cert['actual_review_utc'] == review.isoformat()
         and cert['original_resource_expiry_utc'] == expiry.isoformat(), 'Acceptance historical clock differs')
    receipt = parse(read_bytes(a.OUTPUT/'receipt.json', 2*MIB))
    original = a.closed_original_status(ctx.plan, receipt)
    need(original == cert['original_status'] and cert['original_HOLD_rewritten'] is False
         and cert['old_parser_or_controller_mutated'] is False, 'Original terminal evidence differs')
    refs = a.evidence_refs(original['phase_receipt'], original['parent_receipt'],
                           original['outer_exit'], cert['original_ledger'])
    need(a.evidence_digest(refs) == cert['evidence_closure'], 'Acceptance evidence closure differs')
    need(receipt['ledger'] == cert['original_ledger']
         and receipt['source'] == receipt['frozen_library_source'] == p['sources']['worker']
         and receipt['adapter_source'] == receipt['producing_source'] == a.CONTROLLER_REF
         and receipt['authority'] == ctx.plan['production_authority']
         and receipt['candidate_plan'] == ctx.plan['production_plan']
         and receipt['remaining_manifest'] == p['remaining_manifest']
         and receipt['plan'] == p['metadata_plan']
         and receipt['role_compatibility'] == p['sources']['role_compatibility']
         and receipt['native_download_authorized'] is False and c.typed_flags(receipt)
         and receipt['previous_complete_parents'] == 9 and type(receipt['previous_complete_parents']) is int
         and receipt['registered_parents'] == 960 and type(receipt['registered_parents']) is int
         and receipt['all_960_metadata_complete'] is False,
         'Original completed receipt lineage differs')
    selected = c.mixed_order(manifest['remaining_rows'])[:128]
    need(cert['original_ledger']['path'] == str(a.OUTPUT/'requests.jsonl'), 'Exact third ledger required')
    proof = a.audit_records(p, selected, receipt['parent_results'],
                            Path(cert['original_ledger']['path']), review, expiry)
    need(proof == cert['independent_audit'], 'Independent science/ledger replay differs from acceptance')
    old_parser = c.load(a.OLD_PARSER_REF, '_handoff_original_ledger_parser')
    need(old_parser.REVIEW == datetime(2026, 12, 12, 0, tzinfo=timezone.utc)
         and old_parser.EXPIRY == expiry, 'Exact frozen old parser clocks required')
    try:
        old_result = old_parser.audit_metadata_ledger(Path(cert['original_ledger']['path']))
        old_clock = dict(status='PASS', review_utc=old_parser.REVIEW.isoformat())
        need(original['phase_status'] == 'phase_complete' and old_result[0] == proof['totals'],
             'Original success must pass original clock parser')
    except ValueError as error:
        need(type(error) is ValueError and str(error) == 'Metadata request outside prospective UTC clock'
             and original['phase_status'] == 'HOLD', 'Unrelated old parser or original-status failure')
        old_clock = dict(status='REJECTED_ONLY_BY_LEGACY_REVIEW', error_type='ValueError',
                         error=str(error), review_utc=old_parser.REVIEW.isoformat())
    need(old_clock == cert['old_parser_diagnosis'], 'Original clock diagnosis changed')
    costs = proof['totals']
    for key, value in dict(new_attempts=244, body_bytes=costs['body'], header_bytes=costs['header'],
                           uncertain_body_bytes=0, uncertain_header_bytes=0,
                           cumulative_metadata_attempts=254,
                           cumulative_metadata_body_bytes=costs['body']+26033,
                           cumulative_metadata_header_bytes=costs['header']+3980).items():
        need(type(receipt.get(key)) is int and receipt[key] == value, 'Original receipt costs differ')
    for key, expected in dict(verified_new_parents=128, verified_new_queries=244,
                              cumulative_metadata_queries=254, total_verified_parents=137,
                              remaining_parents=823, remaining_missing_queries=1642).items():
        need(type(cert.get(key)) is int and cert[key] == expected, 'Acceptance counts differ')
    old_manifest = c.manifest_module(p)
    role = c.old_role(p)
    old_auth = parse(read_bytes(old_manifest.CONTROL/'authority.json', 2*MIB))
    old_plan = parse(bound(old_auth['plan']))
    worker = c.load(p['sources']['worker'], '_handoff_original_worker')
    need(c.typed_flags(receipt, worker.FLAGS), 'Original worker typed permissions differ')
    selector = c.load(p['sources']['selector'], '_handoff_original_selector')
    compatibility = c.role_module(p)
    prior_runs, completed, _ = old_manifest.closed_sample(role, old_plan, worker, selector, compatibility)
    need(prior_runs == manifest['prior_runs'] == p['prior_runs'], 'Exact first two closed runs required')
    totals = Counter(costs)
    spent, prior_spent = Counter(), Counter()
    all_queries = set()
    for run in prior_runs:
        ledger = Path(run['ledger']['path'])
        bound(run['ledger'], 64*MIB)
        prior_cost, queries, _ = a.audit_metadata_ledger(ledger, review, expiry)
        need(not all_queries.intersection(queries), 'Duplicate query across closed ledgers')
        all_queries.update(queries)
        totals.update(prior_cost)
        query_counts = worker.request_events(read_bytes(ledger, 64*MIB))
        need(query_counts == Counter({worker.exact(method, url): 1 for method, url in queries}),
             'Metadata ledger must contain exact unranged query identities')
        spent.update(query_counts)
        prior_spent.update(query_counts)
    third_queries = set(c.query_domain(selected))
    need(not all_queries.intersection(third_queries), 'Third ledger repeats a prior query')
    third_spent = worker.request_events(bound(cert['original_ledger'], 64*MIB))
    need(third_spent == Counter({worker.exact(method, url): 1 for method, url in third_queries}),
         'Third ledger has a ranged query alias')
    spent.update(third_spent)
    need(totals['attempts'] == len(spent) == 254 and totals['uncertain_body'] == totals['uncertain_header'] == 0
         and totals['body'] == costs['body']+26033 and totals['header'] == costs['header']+3980,
         'Three-ledger costs must be charged exactly once')
    selected_keys = set(receipt['parent_results'])
    need(not selected_keys.intersection(completed) and len(completed) == 9, 'Completed parent sets overlap')
    metadata_paths = {run['ledger']['path'] for run in prior_runs} | {cert['original_ledger']['path']}
    ancestry_paths = [row['identity']['path'] for row in manifest['ancestry']['ledger_refs']]
    need(len(metadata_paths) == 3 and len(ancestry_paths) == len(set(ancestry_paths))
         and not metadata_paths.intersection(ancestry_paths), 'Metadata/ancestry physical ledgers overlap')
    worker.validate_ancestry_refs(manifest['ancestry']['ledger_refs'])
    historical = worker.ancestry_counts(manifest['ancestry']['ledger_refs'])
    # The saved951 projection includes the first two metadata ledgers already.
    # The full numerical/native ancestry is replayed separately, then all three
    # metadata ledgers are added exactly once.
    historical.update(prior_spent)
    need(len(historical) == manifest['ancestry']['full_replayed_key_count']
         and sum(historical.values()) == manifest['ancestry']['full_replayed_attempts']
         and counts_digest(historical) == manifest['ancestry']['full_counts_sha256'],
         'Original full lifetime ancestry does not reproduce')
    historical.update(third_spent)
    result_scope = scope(manifest, selected_keys, worker, historical, set(spent))
    need(totals['attempts']+result_scope['remaining_queries'] == 1896
         and totals['body']+result_scope['additional_body_reservation_bytes'] <= 128*MIB
         and totals['header']+result_scope['additional_header_reservation_bytes'] <= 32*MIB,
         'Remaining first-pass reservations exceed original cumulative caps')
    registry(prior_runs, a.OUTPUT)
    # Recheck all immutable references after the more expensive ancestry replay.
    for ref in [certificate_ref, AUTHORITY, ACCEPTANCE, ctx.auth['plan'], ctx.plan['production_authority'],
                ctx.plan['production_plan'], p['remaining_manifest'], p['metadata_plan'], *refs,
                *p['sources'].values(), *[ref for run in prior_runs for ref in (run['receipt'], run['ledger'])]]:
        bound(ref, 64*MIB)
    # The original closure contains a182MB ledger; its unchanged streaming
    # checker avoids loading that evidence into the512MiB process at once.
    for ref in manifest['closed_evidence']:
        c.checked(ref)
    registry(prior_runs, a.OUTPUT)
    need(a.closed_producers(ctx.plan)['all_closed'], 'Closed producer identity became live again')
    need(certificate_writer_closed(ctx, cert), 'Acceptance writer became live again')
    return dict(kind='gefs_closed_metadata_handoff_v1', source=identity(Path(__file__).resolve()),
                status='PREPARED_NOT_AUTHORIZED', acceptance=certificate_ref,
                predecessor_manifest=p['remaining_manifest'], original_task_plan=p['metadata_plan'],
                prior_runs=[*prior_runs, dict(directory=str(a.OUTPUT), receipt=original['phase_receipt'],
                                             ledger=cert['original_ledger'], independent_acceptance=certificate_ref)],
                total_verified_parents=137, original_HOLD_preserved=True,
                worker_prior_ready=False, certificate_aware_successor_required=True,
                accepted_derivative_receipt_required=original['phase_status'] == 'HOLD',
                inherited_costs=dict(totals), completed_keys_sha256=digest(sorted(set(completed)|selected_keys)),
                full_ancestry=dict(ledger_refs=manifest['ancestry']['ledger_refs'],
                    distinct_keys=len(historical), attempts=sum(historical.values()),
                    counts_sha256=counts_digest(historical)),
                remaining=result_scope, attempts_after_all_first_pass_queries=1896,
                discretionary_retry_capacity=0, prospective_output=None,
                future_production_window=None, fresh_resource_qualification_required=True, **FLAGS)


def watch(*, until, poll_seconds=30, maximum_seconds=7200):
    need(until.tzinfo is not None and until.utcoffset().total_seconds() == 0
         and now() < until and 1 <= poll_seconds <= 60 and 0 < maximum_seconds <= 10800,
         'Explicit finite UTC watch window required')
    started = time.monotonic()
    ctx = context()
    while now() < until and time.monotonic()-started < maximum_seconds:
        # Cheap immutable-input revalidation avoids a stale cached grant while
        # sleeping; no resource admission or campaign-tree scan is performed.
        ctx = context()
        state = observe(ctx)
        if state['status'] == 'FAILED':
            raise ValueError('Original batch failed; preserve partial work without continuation')
        if state['closed_producers']['all_closed'] and state['acceptance_certificate_present']:
            cert = parse(read_bytes(ctx.a.CERTIFICATE, 2*MIB))
            if certificate_writer_closed(ctx, cert):
                return prepare()
        remaining = min((until-now()).total_seconds(), maximum_seconds-(time.monotonic()-started))
        if remaining <= 0:
            break
        time.sleep(min(poll_seconds, remaining))
    raise TimeoutError('Read-only handoff wait ended; no acquisition or runtime writes')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--status', action='store_true')
    group.add_argument('--watch-until', type=datetime.fromisoformat)
    group.add_argument('--validate', type=Path)
    parser.add_argument('--poll-seconds', type=int, default=30)
    parser.add_argument('--maximum-seconds', type=int, default=7200)
    args = parser.parse_args(argv)
    a = acceptor()
    a.forbid_network()
    resource.setrlimit(resource.RLIMIT_AS, (512*MIB, 512*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64*MIB, 64*MIB))
    if args.validate:
        saved = parse(read_bytes(args.validate, 128*1024))
        need(saved == prepare(), 'Saved handoff does not reproduce exact accepted evidence')
        value = saved
    elif args.status:
        value = observe()
    elif args.watch_until:
        value = watch(until=args.watch_until, poll_seconds=args.poll_seconds,
                      maximum_seconds=args.maximum_seconds)
    else:
        value = prepare()
    print(json.dumps(value, sort_keys=True, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
