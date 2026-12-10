#!/usr/bin/env python3
"""Read-only union proof and last-origin cross-environment numerical replay.

Inherits the old actual terminal replay; it does not decode all old fields again.
Run with the exact Python executable bound by the terminal r02 authorization.
"""
import argparse
from collections import Counter
import csv
from datetime import date, timedelta
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

import complete_gefs_held_origin as supplement

BASE = supplement.previous.BASE
TERMINAL = BASE / 'terminal_reconciliation_20261210_r01/terminal_audit_r02'
AUTHORIZATION = TERMINAL.parent / 'terminal_audit_authorization.r02.json'
ROOT = supplement.ROOT
require, read, checked, identity = supplement.require, supplement.read, supplement.checked, supplement.identity


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def ledger_totals(path):
    """Independent body/attempt replay; receipt summaries cannot create spending."""
    pending, requests = {}, []
    observed = uncertain = 0
    with Path(path).open() as stream:
        for line in stream:
            require(line.endswith('\n'), 'Incomplete durable ledger line')
            event = json.loads(line)
            kind, request_id = event['event'], event.get('request_id')
            if kind == 'request':
                require(request_id not in pending, 'Duplicate unsettled request')
                reserve = event['reserved_bytes']
                require(type(reserve) is int and reserve > 0, 'Invalid durable reservation')
                pending[request_id] = dict(reserved=reserve, remaining=reserve)
                requests.append((event['url'], event.get('byte_start'), event.get('byte_end')))
            elif kind in ('body_charge', 'uncertain_body_bound_charge', 'interrupted_request_bound_charge'):
                amount = event['read_bytes'] if kind == 'body_charge' else event['charged_bytes']
                require(type(amount) is int and amount > 0 and request_id in pending
                        and amount <= pending[request_id]['remaining'], 'Unbound or excessive durable body charge')
                pending[request_id]['remaining'] -= amount
                if kind == 'body_charge': observed += amount
                else: uncertain += amount
                if kind == 'interrupted_request_bound_charge': pending.pop(request_id)
            elif kind in ('request_complete', 'request_error', 'response', 'interrupted_request_settled'):
                require(request_id in pending, 'Unbound durable request termination')
                if kind == 'request_complete':
                    # Index reservations are a maximum, not their actual size.
                    # A complete body must match its observed charge, while
                    # unused reservation is released rather than charged.
                    charged = pending[request_id]['reserved'] - pending[request_id]['remaining']
                    require(type(event.get('response_body_bytes')) is int
                            and event['response_body_bytes'] > 0
                            and event['response_body_bytes'] == charged,
                            'Successful GET body does not match its durable charge')
                pending.pop(request_id)
    require(not pending, 'Composite verification requires closed request accounting')
    return dict(attempts=len(requests), observed_bytes=observed, uncertain_bytes=uncertain,
                charged_body_bytes=observed + uncertain, pending_requests=0, requests=requests)


def insert_fields(table, record, tasks_by_url):
    task = record['task']
    require(task == tasks_by_url.get(task['url']), 'Field outside registered immutable task calendar')
    require(len(record['fields']) == 2 and {f['variable'] for f in record['fields']} == {'APCP', 'SOILW'},
            'Exact two-variable parent required')
    for field in record['fields']:
        key = (task['origin'], task['url'], field['variable'])
        signature = canonical_digest(dict(native_payload=field['evidence']['payload'],
            native_range=field['range'], decoded=field['decoded']))
        # A payload reference includes its immutable path. Every inherited field
        # in the composite must reference that same original native object.
        require(key not in table, 'Duplicate scientific field key')
        table[key] = signature


def union_scope(old_fields, last_fields, expected):
    overlap = set(old_fields) & set(last_fields)
    require(all(old_fields[key] == last_fields[key] for key in overlap),
            'Overlapping old/new scientific field fingerprint differs')
    merged = dict(old_fields)
    merged.update(last_fields)
    require(set(merged) == set(expected), 'Composite field union does not match complete registered scope')
    return dict(inherited_fields=len(old_fields), last_origin_fields=len(last_fields),
                overlapping_fields=len(overlap), additional_fields=len(set(last_fields) - set(old_fields)),
                union_fields=len(merged), field_set_sha256=canonical_digest(sorted(merged)),
                fingerprints_sha256=canonical_digest([[list(key), merged[key]] for key in sorted(merged)]))


def direct_daily_check(origin, records, rows):
    """Separate literal 30:1 formula and UTC endpoint calendar; no daily helper."""
    values = {}
    for record in records:
        for field in record['fields']:
            key = (record['task']['role'], record['task']['lead'], field['variable'])
            require(key not in values, 'Duplicate daily-oracle source field')
            values[key] = Fraction(field['decoded']['value'])
    require(len(records) == 224 and len(values) == 448 and len(rows) == 28,
            'Direct daily check requires all224 parents/448fields/28days')
    for day, row in enumerate(rows):
        require(row['date'] == (date.fromisoformat(origin) + timedelta(days=day + 1)).isoformat(),
                'Direct daily calendar is shifted')
        for variable, column, divisor in [('APCP', 'ppt_mm', 1), ('SOILW', 'soil_m3_m3', 4)]:
            exact = Fraction()
            for offset in (6, 12, 18, 24):
                lead = 48 + day * 24 + offset
                exact += (30 * values[('provider_mean', lead, variable)] + values[('control', lead, variable)]) / 31
            require(float(row[column]) == float(exact / divisor), 'Direct daily value differs: ' + column)
    return 56


def verify():
    require((ROOT / 'run.receipt.json').is_file() and (ROOT / 'completion.json').is_file(),
            'Supplemental worker must complete before independent verification')
    receipt = read(ROOT / 'run.receipt.json')
    require(receipt['status'] == 'complete', 'Supplemental execution is held')
    proof = read(checked(receipt['result']))
    require(proof['status'] == 'complete' and proof['origin'] == supplement.ORIGIN
            and proof['source_adopted'] is False and proof['model_fits_started'] == 0,
            'Unexpected supplemental completion or source promotion')
    authorization = read(AUTHORIZATION)
    require(Path(sys.executable).absolute() == Path(authorization['python_executable']).absolute(),
            'Use the exact terminal-r02 qualified Python executable')
    ctx, manifest, old_receipt, inv, tasks_last = supplement.old_context()
    environment = supplement.previous.future.original.daily.environment_evidence()
    require(environment == manifest['decoder_environment'], 'Qualified replay environment differs from old manifest')
    terminal_completion = read(TERMINAL / 'completion.json')
    terminal = read(checked(terminal_completion['assessment']))
    require(terminal_completion['status'] == terminal['status'] == 'PASS'
            and terminal['numerical_terminal_accepted'] is True
            and terminal['actual_replay']['checked_native_fields'] == 22776
            and terminal['ledger_after'] == proof['old_ledger'], 'Original native replay/ancestry not qualified')
    old_count = ledger_totals(checked(proof['old_ledger']))
    new_count = ledger_totals(checked(proof['supplemental_ledger']))
    require(old_count['attempts'] == 30397 and old_count['charged_body_bytes'] == 2217773305
            and old_count['uncertain_bytes'] == 0, 'Original body accounting differs')
    require(new_count['attempts'] == 72 and new_count['observed_bytes'] == 6867267
            and new_count['uncertain_bytes'] == 0, 'Supplemental spending differs from complete72-field plan')
    inventory = read(checked(proof['old_inventory']))
    expected_requests = [(tasks_last[row['task_index']]['url'], row['start'], row['end'])
                         for row in inventory['needed']]
    require(Counter(new_count['requests']) == Counter(expected_requests)
            and len(set(new_count['requests'])) == 72, 'Supplemental exact requests differ or were retried')
    tasks_all = manifest['tasks']
    registered = {task['origin'] for task in tasks_all}
    require(len(registered) == 51 and len(tasks_all) == 11424, 'Registered calendar changed')
    tasks_by_url = {task['url']: task for task in tasks_all}
    expected = {(task['origin'], task['url'], variable) for task in tasks_all for variable in ('APCP', 'SOILW')}
    old_fields, last_fields, records = {}, {}, []
    for ref in old_receipt['parent_records']:
        insert_fields(old_fields, read(checked(ref)), tasks_by_url)
    for ref in proof['parent_records']:
        record = read(checked(ref))
        supplement.previous.legacy.verify_record(record['task'], record, inv, decode=True)
        insert_fields(last_fields, record, tasks_by_url)
        records.append(record)
    scope = union_scope(old_fields, last_fields, expected)
    require(scope['inherited_fields'] == 22776 and scope['last_origin_fields'] == 448
            and scope['overlapping_fields'] == 376 and scope['additional_fields'] == 72
            and scope['union_fields'] == 22848, 'Composite scope counts differ')
    old_origins = set(terminal['actual_replay']['completed_origins'])
    require(len(old_origins) == 50 and old_origins | {supplement.ORIGIN} == registered,
            'Fifty inherited origins and the new origin do not cover the registered51')
    with checked(proof['daily_means']).open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    means = direct_daily_check(supplement.ORIGIN, records, rows)
    checked(proof['old_ledger'])
    return dict(kind='gefs_forecast51_composite_independent_verification_v1', status='PASS',
        source=identity(__file__), original_terminal_completion=identity(TERMINAL / 'completion.json'),
        original_terminal_assessment=terminal_completion['assessment'],
        supplemental_completion=identity(ROOT / 'completion.json'),
        old_ledger=proof['old_ledger'], supplemental_ledger=proof['supplemental_ledger'],
        origin_count=51, complete_registered_origin_calendar=True, scope=scope,
        composite_attempts=old_count['attempts'] + new_count['attempts'],
        composite_charged_body_bytes=old_count['charged_body_bytes'] + new_count['charged_body_bytes'],
        composite_uncertain_bytes=0, duplicate_supplemental_requests=0,
        qualified_replay_python=sys.executable, qualified_replay_environment=environment,
        original_manifest_environment=manifest['decoder_environment'],
        qualified_replay_environment_matches_original=True,
        last_origin_native_fields_redecoded_in_qualified_environment=448,
        inherited_terminal_native_fields_redecoded_here=False,
        independent_rational_daily_means_checked=means,
        counter_scope='RESPONSE_BODY_BYTES;RAW_HTTP_HEADERS_NOT_MEASURED',
        origin_roles_changed=False, network_requests=0, model_fits_started=0,
        source_adopted=False, source_eligibility='UNRESOLVED', article_changed=False,
        member_paths_reconstructed=False, all30_member_participation_proved=False)


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(verify(), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
