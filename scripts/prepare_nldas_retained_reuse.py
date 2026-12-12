#!/usr/bin/env python3
"""Read-only conditional reuse proof for four retained NLDAS boundary responses.

This prepares a prospective residual request manifest. It opens only explicit
small identity references, never discovers files, and grants no acquisition,
scientific adoption or model-fitting authority. The CLI has no path override.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import audit_nldas_monthly_campaign as independent
import audit_nldas_giovanni_pilot as wire

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
HISTORY = BASE / 'qualified_input_preparation_20261210_r01/history'
BOUNDARY_RECEIPTS = (
    dict(path=str(HISTORY/'nldas_boundary_january1993_r01/receipt.json'), bytes=4687,
         sha256='a37d54f82800a5d52b41ae461d5cbd3a51455de40509e6530a78bf63d4bb7420'),
    dict(path=str(HISTORY/'nldas_boundary_january1993_r02/receipt.json'), bytes=11685,
         sha256='178418a6c42e40bebcff6fd71a75148015058b0837b45c0b22bcb7d48683c7c0'),
    dict(path=str(HISTORY/'nldas_boundary_september2020_r02/receipt.json'), bytes=16237,
         sha256='3f71517080c333d9a500e0db806f6e55d888c43fd8cd0807948487e2b7229392'),
)
SOURCE_VIEW_REF = dict(path=str(BASE/'source_evidence_resolution_20261210_r01/evidence/source_evidence_view.r02.json'),
    bytes=50956, sha256='1c0e12e963266b65a68c748823551e5deba6038ccd920d4f76c927de292fe594')
CAPTURED = 'BOUNDARY_CALENDAR_METADATA_CAPTURED_NATIVE_PARITY_NOT_ASSESSED'
PARITY = 'NOT_ASSESSED_NO_BOUNDARY_NATIVE_REFERENCES'
COST_KEYS = ('body_wire_bytes', 'header_bytes', 'uncertain_body_bytes', 'uncertain_header_bytes')
FALSE_FLAGS = ('source_adopted', 'spatial_definition_changed', 'historical_publication_proven',
    'fitting_authorized', 'article_changed', 'full_history_acquired', 'auth_body_retained',
    'credentials_retained', 'token_retained')
PROFILE_FACTS = {
    'nldas_fora_rainf_prefix': ('NLDAS_FORA0125_H.2.0', 'Rainf'),
    'nldas_noah_soil0_10_prefix': ('NLDAS_NOAH0125_H.2.0', 'SoilM_0_10cm'),
}
MAX_FILE_BYTES = 128 * 1024
MAX_FILES = 128
MAX_DISTINCT_BYTES = 4 * 1024 * 1024
MAX_REPORT_BYTES = 1024 * 1024


def require(ok):
    if not ok:
        raise ValueError('RETAINED_REUSE_EVIDENCE_REFUSED')


def integer(value):
    require(type(value) is int and value >= 0)
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


class Evidence:
    """Finite fixed-reference reads; every consumed reference is reread at close."""
    def __init__(self):
        self.refs = {}
        self.raw = {}
        self.distinct_bytes = 0

    def read(self, ref, cap=MAX_FILE_BYTES):
        require(type(ref) is dict and set(ref) == {'path', 'bytes', 'sha256'})
        require(type(ref['path']) is str and integer(ref['bytes']) <= cap <= MAX_FILE_BYTES)
        path = ref['path']
        if path in self.refs:
            require(self.refs[path] == ref)
            return self.raw[path]
        require(len(self.refs) < MAX_FILES and self.distinct_bytes + ref['bytes'] <= MAX_DISTINCT_BYTES)
        raw = independent.checked_file(ref, Path(path).parent, cap)
        self.refs[path] = dict(ref)
        self.raw[path] = raw
        self.distinct_bytes += len(raw)
        return raw

    def document(self, ref):
        value = independent.decode_json(self.read(ref))
        require(type(value) is dict)
        canonical(value)  # Also refuse floating exponent overflow anywhere in JSON.
        return value

    def close(self):
        for path, ref in self.refs.items():
            require(independent.checked_file(ref, Path(path).parent, MAX_FILE_BYTES) == self.raw[path])


def old_task(index):
    row = independent.expected_request(index)
    return dict(name=row['task_id'], method=row['method'], url=row['url'],
                max_body_bytes=row['body_reservation'], private_response=row['private_response'])


def typed_tasks(tasks, expected):
    require(type(tasks) is list and len(tasks) == len(expected))
    for actual, wanted in zip(tasks, expected):
        require(type(actual) is dict and set(actual) == set(wanted))
        integer(actual['max_body_bytes'])
        require(type(actual['private_response']) is bool and actual == wanted)


def typed_costs(costs):
    require(type(costs) is dict and set(costs) == set(COST_KEYS))
    for value in costs.values():
        integer(value)
    return costs


def replay_ledger(evidence, ref, tasks):
    """Harden only the permissive seams before unchanged historical wire replay."""
    raw = evidence.read(ref, 65536)
    require(raw.endswith(b'\n') and raw and len(raw.splitlines()) <= 1024)
    headers = {}
    settlements = {}
    fields = {
        'request': {'method', 'url', 'body_reservation', 'header_reservation', 'private_response'},
        'wire_charge': {'part', 'observed_bytes', 'uncertain_bytes'},
        'response_headers': {'status', 'headers'},
        'request_settled': {'clean', *COST_KEYS},
    }
    for line in raw.splitlines():
        row = independent.decode_json(line)
        require(type(row) is dict and row.get('event') in fields)
        kind = row['event']
        require(set(row) == {'event', 'recorded_at_utc', 'name'} | fields[kind])
        require(type(row['recorded_at_utc']) is str and type(row['name']) is str)
        if kind == 'request':
            integer(row['body_reservation']); integer(row['header_reservation'])
            require(type(row['private_response']) is bool)
        elif kind == 'wire_charge':
            integer(row['observed_bytes']); integer(row['uncertain_bytes'])
        elif kind == 'response_headers':
            require(type(row['status']) is int and row['status'] == 200
                    and type(row['headers']) is dict and row['name'] not in headers
                    and all(type(k) is str and type(v) is str for k, v in row['headers'].items()))
            headers[row['name']] = row
        else:
            typed_costs({key: row[key] for key in COST_KEYS})
            require(row['clean'] is True and row['uncertain_body_bytes'] == row['uncertain_header_bytes'] == 0
                    and row['body_wire_bytes'] > 0 and row['header_bytes'] > 0
                    and row['name'] not in settlements)
            settlements[row['name']] = row
    names, costs = wire.ledger(raw, tasks)
    require(len(names) == len(set(names)) and set(names) == set(headers) == set(settlements))
    typed_costs(costs)
    return names, costs, headers, settlements


def bind_context(evidence, receipt, plan):
    require(type(receipt['source_bindings']) is list and 0 < len(receipt['source_bindings']) <= 32
            and receipt['source_bindings'] == plan['source_bindings'])
    for ref in receipt['source_bindings']:
        evidence.read(ref)
    authority = evidence.document(receipt['authority'])
    require(authority['plan'] == receipt['plan'] and authority['source_bindings'] == receipt['source_bindings']
            and authority['kind'] == receipt['kind'] and authority['fitting_authorized'] is False
            and authority['source_adoption_authorized'] is False)
    evidence.read(receipt['resource_authorization'])
    for key in ('spatial_proof', 'effective_prefix_policy'):
        evidence.read(plan[key])
    require(type(plan['prior_interface_context']) is list and len(plan['prior_interface_context']) <= 8)
    for ref in plan['prior_interface_context']:
        evidence.read(ref)


def check_plan(plan, profile, revision, tasks, month):
    require(plan['kind'] == f'nldas_giovanni_old_prefix_boundary_v{revision}:' + profile
            and plan['profile'] == profile and plan['target_start'] == month['target_start']
            and plan['target_end'] == month['target_end'] and type(plan['target_days']) is int
            and plan['target_days'] == month['target_days'] and plan['point'] == [37.0625, -122.0625]
            and plan['native_references'] == [] and plan['native_parity_assessment'] == PARITY
            and plan['closing_midnight_is_native_support_not_extra_target'] is True)
    expected_counts = dict(precipitation=month['rain_hourly_values'], soil=month['soil_hourly_values'])
    require(type(plan['expected_hourly_rows']) is dict and set(plan['expected_hourly_rows']) == set(expected_counts))
    for key, value in expected_counts.items():
        require(type(plan['expected_hourly_rows'][key]) is int and plan['expected_hourly_rows'][key] == value)
    require(type(plan['expected_selected_soil_endpoints']) is int
            and plan['expected_selected_soil_endpoints'] == month['soil_selected_endpoints'])
    for flag in ('source_adopted', 'spatial_definition_changed', 'historical_publication_proven',
                 'full_history_acquisition_authorized', 'fitting_authorized', 'article_changed'):
        require(plan[flag] is False)
    typed_tasks(plan['tasks'], tasks)


def check_receipt(receipt, profile, revision, status):
    require(receipt['kind'] == f'nldas_giovanni_old_prefix_boundary_v{revision}:' + profile
            and receipt['profile'] == profile and receipt['status'] == status)
    require(all(receipt[key] is False for key in FALSE_FLAGS)
            and type(receipt['model_fits_started']) is int and receipt['model_fits_started'] == 0
            and type(receipt['boundary_native_reference_count']) is int
            and receipt['boundary_native_reference_count'] == 0 and receipt['native_parity_assessment'] == PARITY)
    start, finish = [datetime.fromisoformat(receipt[key].replace('Z', '+00:00'))
                     for key in ('started_utc', 'finished_utc')]
    require(start.utcoffset() == finish.utcoffset() == timedelta(0) and start < finish)
    return start, finish


def assessment_matches(assessment, result, role):
    require(assessment['variable'] == role and assessment['status'] == CAPTURED
            and type(assessment['service_rows']) is int and assessment['service_rows'] == result['service_rows']
            and assessment['exact_hourly_calendar_qualified'] is True
            and assessment['all_daily_partitions_checked'] is True
            and type(assessment['boundary_native_reference_count']) is int
            and assessment['boundary_native_reference_count'] == 0
            and assessment['source_adopted'] is False and assessment['historical_publication_proven'] is False)
    for key in ('metadata', 'daily', 'empty_csv_rows_skipped', 'native_parity_assessment',
                'literal_reported_decimal_resolutions'):
        require(assessment[key] == result[key])
    require(type(assessment['empty_csv_rows_skipped']) is int)
    for row in assessment['daily']:
        require(type(row['native_endpoints']) is int)


def build(*, receipts=BOUNDARY_RECEIPTS, source_view=SOURCE_VIEW_REF):
    """Return technical compatibility, held science, and exact conditional slots.

    Explicit refs are a synthetic-test seam, not a production path-discovery API.
    The caller receives no authority to reuse data or execute the listed requests.
    """
    try:
        return _build(receipts, source_view)
    except Exception:
        raise ValueError('RETAINED_REUSE_EVIDENCE_REFUSED') from None


def _build(receipts, source_view):
    require(type(receipts) in (tuple, list) and len(receipts) == 3)
    evidence = Evidence()
    rows = [evidence.document(ref) for ref in receipts]
    require(len({ref['path'] for ref in receipts}) == 3)
    plans = [evidence.document(row['plan']) for row in rows]
    months = independent.canonical_months()
    full_january = [old_task(i) for i in range(3)]
    full_september = [old_task(i) for i in range(996, 999)]
    specs = [('january1993', 1, 'HOLD', full_january, months[0]),
             ('january1993', 2, CAPTURED, [full_january[0], full_january[2]], months[0]),
             ('september2020', 2, CAPTURED, full_september, months[-1])]
    historical = dict(attempts=0, **{key: 0 for key in COST_KEYS})
    ledger_details = []
    chronology = []
    for receipt, plan, spec in zip(rows, plans, specs):
        profile, revision, status, tasks, month = spec
        chronology.append(check_receipt(receipt, profile, revision, status))
        check_plan(plan, profile, revision, tasks, month)
        bind_context(evidence, receipt, plan)
        names, costs, headers, settled = replay_ledger(evidence, receipt['ledger'], tasks)
        expected_names = [task['name'] for task in tasks][:2] if revision == 1 else [task['name'] for task in tasks]
        require(names == expected_names and type(receipt['attempts']) is int
                and receipt['attempts'] == len(names) and typed_costs(receipt['costs']) == costs)
        historical['attempts'] += len(names)
        for key in COST_KEYS:
            historical[key] += costs[key]
        ledger_details.append((headers, settled))
    require(chronology[0][1] <= chronology[1][0] and chronology[1][1] <= chronology[2][0])
    jan_old, jan_new, september = rows
    require(jan_old['comparisons'] == [] and len(jan_old['records']) == 1
            and [record['name'] for record in jan_old['records']] == ['precipitation']
            and [record['name'] for record in jan_new['records']] == ['soil']
            and [record['name'] for record in september['records']] == ['precipitation', 'soil'])
    for i in (1, 2):
        plan = plans[i]
        previous = evidence.document(plan['superseded_plan'])
        previous_authority = evidence.document(plan['superseded_authority'])
        expected = full_january if i == 1 else full_september
        check_plan(previous, specs[i][0], 1, expected, specs[i][4])
        require(previous_authority['plan'] == plan['superseded_plan']
                and previous_authority['kind'] == previous['kind']
                and previous_authority['source_bindings'] == previous['source_bindings']
                and previous_authority['fitting_authorized'] is False
                and previous_authority['source_adoption_authorized'] is False)
        for ref in previous['source_bindings']:
            evidence.read(ref)
        if i == 1:
            require(plan['superseded_plan'] == jan_old['plan'] and plan['superseded_authority'] == jan_old['authority']
                    and plan['prior_attempt_receipt'] == receipts[0]
                    and plan['reused_native_records'] == jan_old['records']
                    and type(plan['prior_attempts_preserved']) is int and plan['prior_attempts_preserved'] == 2
                    and type(plan['cumulative_january_attempt_ceiling']) is int
                    and plan['cumulative_january_attempt_ceiling'] == 4)
        else:
            require(plan['reused_native_records'] == [] and type(plan['prior_attempts_preserved']) is int
                    and plan['prior_attempts_preserved'] == 0)
    fields = []
    native_paths = set()
    for index, receipt in enumerate(rows):
        month = specs[index][4]
        headers, settled = ledger_details[index]
        require(type(receipt['comparisons']) is list)
        expected_assessed = [] if index == 0 else [r['name'] for r in receipt['records']]
        require([a['variable'] for a in receipt['comparisons']] == expected_assessed)
        for record in receipt['records']:
            role = record['name']
            require(type(record['status']) is int and record['status'] == 200
                    and record['headers'] == headers[role]['headers'] and role in settled)
            ref = record['native_gzip']
            require(ref['path'] not in native_paths)
            native_paths.add(ref['path'])
            evidence.read(ref, 65536)
            descriptor = dict(representation='decoded_http_entity', complete=True, http_status=record['status'],
                raw_bytes=record['uncompressed_bytes'], raw_sha256=record['uncompressed_sha256'], gzip=ref)
            raw = independent.read_native_descriptor(descriptor, Path(ref['path']).parent)
            public_headers = {key.lower(): value for key, value in record['headers'].items()}
            require(len(public_headers) == len(record['headers'])
                    and public_headers.get('transfer-encoding') is None
                    and public_headers.get('content-encoding') in (None, '', 'identity')
                    and type(public_headers.get('content-length')) is str
                    and public_headers['content-length'].isdecimal()
                    and int(public_headers['content-length']) == len(raw) == settled[role]['body_wire_bytes'])
            result = independent.strict_daily(raw, role, month['target_start'], month['target_end'])
            if index:
                assessment_matches(next(a for a in receipt['comparisons'] if a['variable'] == role), result, role)
            fields.append(dict(month_index=0 if index < 2 else 332, month=month['month'], variable=role,
                query=old_task((0 if index < 2 else 996) + independent.ROLES.index(role)),
                native=descriptor, hourly_values=result['service_rows'], daily_partitions=len(result['daily']),
                daily_sha256=hashlib.sha256(canonical(result['daily'])).hexdigest(),
                blank_separator_rows=result['empty_csv_rows_skipped'],
                native_parity_assessment=PARITY, same_query_point_calendar_numerical_support=True,
                scientific_edition_compatibility='CONDITIONAL_NOT_PROVEN_BY_PRODUCT_ID', reuse_authorized=False))
    require(len(fields) == 4 and sum(row['hourly_values'] for row in fields) == 2678
            and sum(row['daily_partitions'] for row in fields) == 112 and historical['attempts'] == 7)
    view = evidence.document(source_view)
    require(view['kind'] == 'scoped_source_evidence_view_v1' and view['source_adopted'] is False)
    science = {}
    for key, ids in PROFILE_FACTS.items():
        profile = view['profiles'][key]
        require(profile['provider_dataset_id'] == ids[0] and profile['native_field_id'] == ids[1]
                and profile['numerical_edition_status'] == profile['publication_status'] == 'UNKNOWN'
                and profile['complete_consumed_support'] is False and profile['accepted_for_model_inputs'] is False)
        science[key] = {name: profile[name] for name in ('provider_dataset_id', 'native_field_id',
            'numerical_edition_status', 'publication_status', 'complete_consumed_support', 'accepted_for_model_inputs')}
    remaining = list(range(1, 332))
    requests = [dict(month_index=month, canonical_index=3*month+role,
                     **independent.expected_request(3*month+role)) for month in remaining for role in range(3)]
    fresh = dict(attempts=len(requests), body_wire_bytes=sum(row['body_reservation'] for row in requests),
                 header_bytes=sum(row['header_reservation'] for row in requests))
    combined = {key: historical[key] + fresh[key] for key in fresh}
    # Explicit code references only; no directory/module discovery or source edits.
    code_paths = [Path(__file__).resolve()] + [Path(module.__file__).resolve() for module in
        (independent, independent.attempts, independent.native_reader, independent.native_reader.prior,
         independent.inventory, wire)]
    code_refs = []
    for path in code_paths:
        with path.open('rb') as stream:
            raw = stream.read(MAX_FILE_BYTES + 1)
        require(len(raw) <= MAX_FILE_BYTES)
        ref = dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        evidence.read(ref)
        code_refs.append(ref)
    evidence.close()
    report = dict(kind='nldas_retained_boundary_conditional_reuse_v1', status='TECHNICAL_SUPPORT_VERIFIED_SCIENCE_HELD',
        consumed_references=list(evidence.refs.values()), consumed_distinct_bytes=evidence.distinct_bytes,
        source_bindings=code_refs,
        references_final_reread=True, closed_receipts=[dict(reference=ref, status=row['status'],
            profile=row['profile'], attempts=row['attempts'], costs=row['costs']) for ref, row in zip(receipts, rows)],
        historical_spending=historical, historical_spending_scope='THREE_BOUNDARY_EXECUTIONS_ONLY_NOT_PROJECT_LIFETIME',
        conditional_reuse=dict(month_indices=[0, 332], months=2, target_dates=56, public_fields=4,
            variable_days=112, hourly_values=2678, fields=fields, authorized=False,
            original_january_hold_preserved=True, native_parity_assessment=PARITY),
        source_evidence=dict(reference=source_view, status='HOLD_UNKNOWN_EDITION_AND_PUBLICATION', profiles=science),
        conditional_residual=dict(policy='PROSPECTIVE_NO_RETRY_NOT_EXECUTABLE', month_indices=remaining,
            months=len(remaining), target_dates=sum(months[i]['target_days'] for i in remaining),
            auth_requests=331, public_science_requests=662, request_count=len(requests), requests=requests,
            requests_sha256=hashlib.sha256(canonical(requests)).hexdigest(), fresh_reservation_caps=fresh,
            historical_actual_plus_fresh_reservation_caps=combined),
        network_requests=0, credentials_read=False, acquisition_authorized=False, reuse_authorized=False,
        source_adopted=False, historical_publication_proven=False, full_prefix_native_history_qualified=False,
        production_executor_ready=False, fitting_authorized=False, model_fits_started=0, article_changed=False)
    require(len(canonical(report)) <= MAX_REPORT_BYTES)
    return report


def main():
    try:
        report = build()
    except Exception:
        print(json.dumps(dict(kind='nldas_retained_boundary_conditional_reuse_v1', status='HOLD',
            error_category='RETAINED_REUSE_EVIDENCE_REFUSED', acquisition_authorized=False,
            source_adopted=False, fitting_authorized=False, model_fits_started=0)))
        return 2
    print(canonical(report).decode('utf-8'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
