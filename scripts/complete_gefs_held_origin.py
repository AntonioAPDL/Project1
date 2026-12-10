#!/usr/bin/env python3
"""Finite supplemental completion of one held GEFS origin; inventory is offline.

This is a new explicitly charged acquisition, never a reset or restart of the
closed collector. Numerical operators and exact transport are reused unchanged.
"""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction
import csv
import hashlib
import io
import json
import os
from pathlib import Path

import continue_gefs_mean_future as previous
import physical_input_resources as resources

ORIGIN = '2022-12-25'
OLD = previous.RUNTIME
ROOT = resources.ROOT / 'gefs'
DEADLINE = '2026-12-10T23:00:00+00:00'
OLD_LEDGER_SHA256 = '7acdd60ff4c5f097517b5ad937ad9bf064d9afc49f48cef8b99717e31bede0e5'
MAXIMUM_RETAINED_BYTES = 24 * 1024**2
require, read, checked, identity = previous.require, previous.read, previous.checked, previous.identity


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def key(url, start, end):
    return previous.future.original.Budget.key(url, start, end)


def old_context():
    ctx = previous.Context(OLD)
    manifest = ctx.manifest()
    receipt = read(OLD / 'campaign_receipt.json')
    require(receipt['closed'] is True and receipt['status'] == 'finished_with_holds'
            and receipt['pending_requests'] == receipt['active_reservations'] == 0,
            'Original generation must remain closed and settled')
    checked(receipt['manifest'])
    ledger = identity(OLD / 'requests.jsonl')
    require(ledger == receipt['ledger'] and ledger['sha256'] == OLD_LEDGER_SHA256,
            'Immutable original ledger changed')
    require(receipt['counters']['request_attempts'] == 30397
            and receipt['counters']['uncertain_bytes'] == 0, 'Original counters changed')
    catalogue = read(checked(manifest['catalogue']))
    inv = previous.future.inventories(catalogue)
    tasks = [task for task in manifest['tasks'] if task['origin'] == ORIGIN]
    require(len(tasks) == 224, 'Require the complete registered origin')
    return ctx, manifest, receipt, inv, tasks


def find_record(ctx, manifest, task, inv, *, decode=False):
    matches = []
    for root in ctx.roots(manifest):
        directory = previous.future.preflight.cache_directory(
            root, dict(url=task['url'], weather_issue_date=task['issue']))
        path = directory / 'parent_completion.json'
        if path.exists():
            record = previous.legacy.verify_record(task, read(path), inv, decode=decode)
            signature = [(f['variable'], f['decoded'], f['evidence']['payload']['sha256'])
                         for f in record['fields']]
            require(not matches or signature == matches[0][2], 'Conflicting parent records')
            matches.append((identity(path), record, signature))
    return None if not matches else matches[0][:2]


def prior_attempts(ledger):
    counts = Counter()
    with Path(ledger).open() as stream:
        for line in stream:
            event = json.loads(line)
            if event['event'] == 'request':
                counts[key(event['url'], event.get('byte_start'), event.get('byte_end'))] += 1
    return counts


def build_inventory():
    """Inspect every exact field, not merely the exhausted request."""
    ctx, manifest, receipt, inv, tasks = old_context()
    attempts = prior_attempts(OLD / 'requests.jsonl')
    missing, records, field_slots, range_identities = [], [], 0, []
    for task_index, task in enumerate(tasks):
        record = find_record(ctx, manifest, task, inv)
        index = previous.cache_find(ctx, manifest, task, inv[ORIGIN]['objects'][task['key'] + '.idx'])
        require(index is not None, 'Every exact index must already be retained; no index HTTP fallback')
        plan = previous.future.index_record(task, *index, inv[ORIGIN])
        range_identities.append([task_index, plan['index_sha256'], plan['ranges']])
        if record:
            records.append(record[0])
        present = 0
        for field in plan['ranges']:
            hit = previous.cache_find(ctx, manifest, task, inv[ORIGIN]['objects'][task['key']],
                                      start=field['start'], end=field['end'])
            if hit is not None:
                present += 1
            else:
                request_key = key(task['url'], field['start'], field['end'])
                missing.append(dict(task_index=task_index, variable=field['short_name'],
                    start=field['start'], end=field['end'], request_key=request_key,
                    prior_attempts=attempts[request_key]))
        field_slots += present
        require((present == 2) == bool(record), 'Complete cached parent lacks its retained record')
    held = read(OLD / 'service_state.json')['request_holds']
    overrides = [dict(request_key=row['request_key'], previous_attempts=row['attempts']) for row in held]
    require(len(overrides) == 1 and overrides[0]['previous_attempts'] == 2,
            'Exactly one exhausted old request requires supplemental authority')
    require(len(records) == 188 and field_slots == 376 and len(missing) == 72
            and len({x['task_index'] for x in missing}) == 36, 'Held-origin scope changed; review new inventory')
    for row in missing:
        require(row['prior_attempts'] == 0 or
                row['prior_attempts'] == 2 and row['request_key'] == overrides[0]['request_key'],
                'Unexpected previous-attempt disposition')
    return dict(kind='gefs_held_origin_exact_cache_inventory_v1', origin=ORIGIN,
        old_manifest=identity(OLD / 'manifest.json'), old_receipt=identity(OLD / 'campaign_receipt.json'),
        old_ledger=identity(OLD / 'requests.jsonl'), old_counters=receipt['counters'],
        catalogue=manifest['catalogue'], tasks_sha256=digest(tasks),
        selected_ranges_sha256=digest(range_identities), exact_indexes_retained=224,
        complete_parent_records=188, reusable_field_slots=376, missing_parent_count=36,
        missing_field_slots=72, needed=missing, prior_exhausted_request_overrides=overrides,
        maximum_new_requests=len(missing),
        maximum_new_body_bytes=sum(row['end'] - row['start'] + 1 for row in missing),
        network_requests=0, source_adopted=False, model_fits_started=0)


def source_bindings():
    # Explicit executed numerical/transport closure is independent of unrelated
    # modules imported by the coordinating process or the pytest harness.
    modules = set(previous.future.execution_dependencies().values()) | {
        previous, previous.future, previous.legacy, resources}
    paths = {Path(module.__file__).resolve() for module in modules}
    paths.add(Path(__file__).resolve())
    paths.add(previous.REFERENCE.resolve())
    return [identity(path) for path in sorted(paths)]


def prepare():
    require(not (ROOT / 'inventory.json').exists(), 'Never overwrite an earlier supplemental inventory')
    inventory = build_inventory()
    resources.guard(512 * 1024, packet='gefs')
    ROOT.mkdir(parents=True, exist_ok=True)
    resources.save(ROOT / 'inventory.json', inventory, packet='gefs')
    return inventory


def proposed_authority():
    inventory = read(ROOT / 'inventory.json')
    require(build_inventory() == inventory, 'Offline inventory changed before authority')
    return dict(kind='gefs_held_origin_supplemental_authority_v1', root_review_approved=True,
        runtime=str(ROOT), origin=ORIGIN, inventory=identity(ROOT / 'inventory.json'),
        source=identity(__file__), dependencies=source_bindings(), expires_utc=DEADLINE,
        maximum_new_requests=72, maximum_new_attempts_per_exact_request=1,
        maximum_new_body_bytes=inventory['maximum_new_body_bytes'],
        maximum_retained_bytes=MAXIMUM_RETAINED_BYTES,
        prior_exhausted_request_overrides=inventory['prior_exhausted_request_overrides'],
        old_counter_reset=False, old_ledger_modified=False, old_collector_restarted=False,
        historical_requests_authorized=False, index_requests_authorized=False,
        automatic_retries=0, source_adoption_authorized=False, fitting_authorized=False,
        article_changes_authorized=False, preserve_all_51_origin_roles=True)


def verify_authority(path):
    authority = read(path)
    inventory = read(checked(authority['inventory']))
    require(authority['kind'] == 'gefs_held_origin_supplemental_authority_v1'
            and authority['root_review_approved'] is True and authority['runtime'] == str(ROOT)
            and authority['origin'] == ORIGIN and authority['source'] == identity(__file__)
            and authority['maximum_new_requests'] == 72
            and authority['maximum_new_attempts_per_exact_request'] == 1
            and authority['maximum_new_body_bytes'] == inventory['maximum_new_body_bytes']
            and authority['maximum_retained_bytes'] == MAXIMUM_RETAINED_BYTES
            and authority['prior_exhausted_request_overrides'] == inventory['prior_exhausted_request_overrides']
            and authority['expires_utc'] == DEADLINE
            and authority['preserve_all_51_origin_roles'] is True
            and authority['automatic_retries'] == 0,
            'Exact reviewed supplemental authority required')
    for flag in ('old_counter_reset', 'old_ledger_modified', 'old_collector_restarted',
                 'historical_requests_authorized', 'index_requests_authorized',
                 'source_adoption_authorized', 'fitting_authorized', 'article_changes_authorized'):
        require(authority[flag] is False, 'Forbidden supplemental permission: ' + flag)
    require(authority['dependencies'] == source_bindings(), 'Exact executed source closure differs from authority')
    for ref in authority['dependencies']:
        checked(ref)
    require(datetime.now(timezone.utc) < datetime.fromisoformat(authority['expires_utc']), 'Supplemental authority expired')
    old_context()
    return authority, inventory


class Storage(previous.future.original.Storage):
    def guard(self, incoming=0):
        require(self.bytes + incoming + 65536 <= MAXIMUM_RETAINED_BYTES, 'GEFS packet retention exhausted')
        resources.guard(int(incoming) + 65536, packet='gefs')


class Budget(previous.future.original.Budget):
    def __init__(self, storage, inventory):
        self.allowed = {row['request_key']: row for row in inventory['needed']}
        limits = dict(previous.LIMITS, source_body_bytes=inventory['maximum_new_body_bytes'],
            index_body_bytes=0, retained_bytes=MAXIMUM_RETAINED_BYTES,
            maximum_attempts_per_request=1, maximum_total_attempts=72)
        super().__init__(ROOT, limits, storage, 'native', maximum_new_requests=72, settle_abandoned=False)

    def before_request(self, url, start=None, end=None):
        require(start is not None and end is not None and not url.endswith('.idx'), 'Native-only supplemental authority')
        require(self.key(url, start, end) in self.allowed, 'Request outside exact supplemental field inventory')
        require(datetime.now(timezone.utc) < datetime.fromisoformat(DEADLINE), 'Supplemental execution deadline reached')
        super().before_request(url, start, end)


def own_directory(task):
    path = ROOT / 'cache' / hashlib.sha256(task['url'].encode()).hexdigest()
    for folder in ('responses', 'indexes', 'native_messages'):
        (path / folder).mkdir(parents=True, exist_ok=True)
    return path


def independent_daily_check(rows, records):
    """Direct rational formula, separate from the qualified aggregation helper."""
    lookup = {}
    for record in records:
        task = record['task']
        for field in record['fields']:
            item = (task['role'], task['lead'], field['variable'])
            require(item not in lookup, 'Independent daily oracle found duplicate native field')
            lookup[item] = Fraction(field['decoded']['value'])
    require(len(records) == 224 and len(lookup) == 448 and len(rows) == 28,
            'Independent daily oracle requires the complete origin')
    for day, row in enumerate(rows):
        require(row['date'] == (date.fromisoformat(ORIGIN) + timedelta(days=day + 1)).isoformat(),
                'Independent daily oracle found shifted target dates')
        for variable, column, divisor in [('APCP', 'ppt_mm', 1), ('SOILW', 'soil_m3_m3', 4)]:
            exact = sum(((30 * lookup[('provider_mean', 48 + 24 * day + offset, variable)]
                           + lookup[('control', 48 + 24 * day + offset, variable)]) / 31
                          for offset in (6, 12, 18, 24)), Fraction()) / divisor
            require(row[column] == float(exact), 'Independent daily formula differs: ' + column)
    return 56


def final_proof(ctx, manifest, inv, tasks, storage, budget, inventory):
    records, refs = [], []
    for task in tasks:
        path = own_directory(task) / 'parent_completion.json'
        if path.exists():
            ref, record = identity(path), read(path)
        else:
            old = find_record(ctx, manifest, task, inv, decode=False)
            require(old is not None, 'Missing parent blocks publication of origin summary')
            ref, record = old
        previous.legacy.verify_record(task, record, inv, decode=True)
        refs.append(ref)
        records.append(record)
    rows = previous.future.daily_rows(ORIGIN, records)
    # Replay numerical arithmetic independently of the acquisition loop.
    require(rows == previous.future.daily_rows(ORIGIN, [read(checked(ref)) for ref in refs]),
            'Complete-origin record replay differs')
    independent_means = independent_daily_check(rows, records)
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=sorted(rows[0]))
    writer.writeheader(); writer.writerows(rows)
    raw = buffer.getvalue().encode()
    storage.guard(len(raw))
    with (ROOT / 'daily_means.csv').open('xb') as output:
        output.write(raw); output.flush(); os.fsync(output.fileno())
    storage.added(len(raw))
    proof = dict(kind='gefs_held_origin_composite_numerical_proof_v1', status='complete',
        origin=ORIGIN, mean_control_parents=224, native_fields=448, daily_rows=28,
        old_inventory=identity(ROOT / 'inventory.json'), old_ledger=inventory['old_ledger'],
        old_counters=inventory['old_counters'], supplemental_ledger=identity(ROOT / 'requests.jsonl'),
        supplemental_counters=previous.future.counters(budget),
        composite_request_attempts=inventory['old_counters']['request_attempts'] + budget.request_attempts,
        composite_body_charge=inventory['old_counters']['bytes'] + budget.bytes,
        prior_exhausted_request_overrides=inventory['prior_exhausted_request_overrides'],
        parent_records=refs, daily_means=identity(ROOT / 'daily_means.csv'),
        independently_recomputed_daily_means=independent_means,
        counter_scope='BODY_BYTES_AND_DURABLE_ATTEMPTS;HTTP_HEADER_BYTES_NOT_MEASURED',
        old_originals_preserved=True, source_eligibility='UNRESOLVED',
        first_publication_proven=False, source_adopted=False, fitting_authorized=False,
        model_fits_started=0, article_changed=False, current_reader_release_qualified=False,
        member_level_paths_reconstructed=False, actual_all30_participation_proven=False)
    storage.json(ROOT / 'completion.json', proof)
    return proof


def run(authority_path):
    authority, inventory = verify_authority(authority_path)
    require(not (ROOT / 'run.started.json').exists(), 'Supplement is single execution; never restart or reset')
    require(build_inventory() == inventory, 'Exact cached scope changed before the first supplemental GET')
    with resources.packet_lock():
        resources.guard(inventory['maximum_new_body_bytes'] + 4 * 1024**2, packet='gefs')
        resources.save(ROOT / 'run.started.json', dict(authorization=identity(authority_path),
            started_utc=previous.now(), source=identity(__file__)), packet='gefs')
        ctx, manifest, _, inv, tasks = old_context()
        storage = Storage(ROOT, dict(retained_bytes=MAXIMUM_RETAINED_BYTES))
        budget = Budget(storage, inventory)
        error = None
        try:
            with previous.future.candidate_transport.transport(
                    previous.future.original, previous.future.core, tasks, inv) as payload:
                payload.retry_enabled = False
                needed_tasks = {row['task_index'] for row in inventory['needed']}
                for task_index in sorted(needed_tasks):
                    task = tasks[task_index]
                    own = own_directory(task)
                    index = previous.cache_find(ctx, manifest, task, inv[ORIGIN]['objects'][task['key'] + '.idx'])
                    require(index is not None, 'Retained index vanished; HTTP fallback forbidden')
                    plan = previous.future.index_record(task, *index, inv[ORIGIN])
                    index_receipt = previous.future.core.response_receipt(own, task['url'] + '.idx', None, None)
                    storage.json(index_receipt, read(checked(index[1]['receipt'])))
                    fields = []
                    for field in plan['ranges']:
                        verify_authority(authority_path)
                        hit = previous.cache_find(ctx, manifest, task, inv[ORIGIN]['objects'][task['key']],
                                                  start=field['start'], end=field['end'])
                        if hit is None:
                            payload(task['url'], budget, own, inv[ORIGIN]['objects'][task['key']],
                                    start=field['start'], end=field['end'])
                            hit = previous.future.preflight.cached_payload(
                                own, task['url'], inv[ORIGIN]['objects'][task['key']],
                                start=field['start'], end=field['end'])
                            require(hit is not None, 'New exact native response not retained')
                        fields.append(previous.decode_field(task, field, *hit))
                    record = dict(task=task, index=plan, fields=fields)
                    previous.legacy.verify_record(task, record, inv, decode=True)
                    storage.json(own / 'parent_completion.json', record)
                    storage.json(ROOT / 'progress.json', dict(updated_utc=previous.now(),
                        completed_new_parents=sum(1 for p in (ROOT / 'cache').glob('*/parent_completion.json')),
                        supplemental_counters=previous.future.counters(budget),
                        expected_new_parents=36, expected_new_fields=72), immutable=False)
            require(not budget.pending and not budget.reservations and budget.uncertain_bytes == 0,
                    'Supplemental request accounting unresolved')
            result = final_proof(ctx, manifest, inv, tasks, storage, budget, inventory)
        except BaseException as caught:
            error = dict(type=type(caught).__name__, message=str(caught))
            result = dict(kind='gefs_held_origin_supplemental_hold_v1', status='HOLD', error=error,
                supplemental_counters=previous.future.counters(budget),
                pending_requests=len(budget.pending), reservations=len(budget.reservations),
                old_ledger=inventory['old_ledger'], source_adopted=False, model_fits_started=0)
        checked(inventory['old_ledger'])
        storage.json(ROOT / 'run.receipt.json', dict(finished_utc=previous.now(),
            authorization=identity(authority_path), result=result if error else identity(ROOT / 'completion.json'),
            status='HOLD' if error else 'complete', old_counters_reset=False))
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['inventory', 'prepare', 'propose-authority', 'run'])
    parser.add_argument('--authority', type=Path)
    args = parser.parse_args()
    if args.action == 'inventory':
        result = build_inventory()
    elif args.action == 'prepare':
        result = prepare()
    elif args.action == 'propose-authority':
        result = proposed_authority()
    else:
        require(args.authority is not None, 'Root-reviewed exact authority required for HTTP')
        result = run(args.authority)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
