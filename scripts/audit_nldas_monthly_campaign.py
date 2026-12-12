#!/usr/bin/env python3
"""Independent bounded replay of fictional NLDAS monthly-campaign evidence.

This module imports neither the campaign nor its native-response writer. It
opens only caller-specified, identity-bound small files under an explicit root;
it discovers no files, reads no credentials and performs no source requests.
"""
from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal
import hashlib
import io
import json
import os
from pathlib import Path
import stat
from urllib.parse import urlencode
import zlib

import audit_nldas_coalesced_attempt as attempts
import audit_nldas_boundary_profiles_v2 as native_reader
import inventory_shared_history_acquisition as inventory

AUTH_URL = 'https://urs.earthdata.nasa.gov/api/users/find_or_create_token'
SERVICE = 'https://api.giovanni.earthdata.nasa.gov/timeseries'
ROLES = ('earthdata_auth', 'precipitation', 'soil')
CAPS = dict(attempts=999, body=49102848, header=16367616)
STORAGE_CAPS = dict(native_bytes=43646976, header_bytes=16367616,
    metadata_bytes=8183808, derived_bytes=43646976, fixed_control_bytes=262144, files=4361)
COST_KEYS = ('attempts', 'body', 'header', 'uncertain_body', 'uncertain_header')
FAILURES = {'STORAGE_GUARD_REFUSED', 'PUBLICATION_REFUSED', 'RUNNER_REFUSED',
            'RESULT_CONTRACT_REFUSED', 'ATTEMPT_NOT_COMPLETE', 'CAPACITY_EXCEEDED'}
NATIVE_BYTES = 65536
STORED_NATIVE_BYTES = NATIVE_BYTES
HEADER_BYTES = 16384
SHA_CHARS = frozenset('0123456789abcdef')
FLAG_KEYS = {'full_prefix_native_history_qualified', 'production_executor_ready',
    'acquisition_authorized', 'source_adopted', 'fitting_authorized', 'model_fits_started'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def integer(value):
    require(type(value) is int and value >= 0, 'Typed nonnegative integer required')
    return value


def digest(value):
    return hashlib.sha256(value).hexdigest()


def canonical_months():
    """Use the previously reviewed pure inventory, never a producer calendar."""
    rows = [dict(zip(inventory.CHUNK_COLUMNS, row)) for row in inventory.monthly_chunks()]
    require(len(rows) == 333 and sum(row['target_days'] for row in rows) == 10130
            and rows[0]['target_start'] == '1993-01-01'
            and rows[-1]['target_end'] == '2020-09-25', 'Canonical prefix calendar differs')
    return rows


def expected_request(index):
    require(type(index) is int and 0 <= index < CAPS['attempts'], 'Canonical attempt index required')
    month = canonical_months()[index // 3]
    role = ROLES[index % 3]
    auth = role == 'earthdata_auth'
    if auth:
        url = AUTH_URL
    else:
        rain = role == 'precipitation'
        first = month['rain_first_hour_utc' if rain else 'soil_first_hour_utc'].removesuffix('Z')
        last = month['rain_last_hour_utc' if rain else 'soil_last_hour_utc'].removesuffix('Z')
        url = SERVICE + '?' + urlencode(dict(
            data='NLDAS_FORA0125_H_2_0_Rainf' if rain else 'NLDAS_NOAH0125_H_2_0_SoilM_0_10cm',
            location='[37.0625,-122.0625]', time=first + '/' + last))
    return dict(attempt_id='prefix.' + month['month'].replace('-', '') + '.' + role,
        task_id=role, method='POST' if auth else 'GET', url=url,
        body_reservation=16384 if auth else 65536, header_reservation=16384,
        private_response=auth)


def checked_file(reference, root, cap):
    """Read one exact owned-root file once; refuse aliases and excessive input."""
    require(type(reference) is dict and set(reference) == {'path', 'bytes', 'sha256'},
            'Exact file identity required')
    size = integer(reference['bytes'])
    require(size <= cap and type(reference['sha256']) is str and len(reference['sha256']) == 64
            and set(reference['sha256']) <= SHA_CHARS, 'Bounded file identity required')
    require(type(reference['path']) is str, 'Literal file path required')
    base, path = Path(root), Path(reference['path'])
    require(base.is_absolute() and base.resolve() == base and base.is_dir()
            and path.is_absolute() and path.resolve() == path and path != base
            and path.is_relative_to(base), 'File must remain inside the explicit unaliased root')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size == size, 'Single regular bounded file required')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(cap + 1)
        after = os.fstat(fd)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
                and len(raw) == size and digest(raw) == reference['sha256'], 'File identity changed')
        return raw
    finally:
        os.close(fd)


def decode_json(raw):
    return json.loads(raw.decode('utf-8'), object_pairs_hook=attempts.unique_pairs,
                      parse_constant=attempts.reject_constant)


def read_native_descriptor(descriptor, root):
    """Verify one bounded gzip member, including its exact decoded identity."""
    require(type(descriptor) is dict and set(descriptor) == {
        'representation', 'complete', 'http_status', 'raw_bytes', 'raw_sha256', 'gzip'},
        'Exact native descriptor required')
    require(type(descriptor['complete']) is bool
            and descriptor['representation'] in ('decoded_http_entity', 'http_body_wire_prefix'),
            'Explicit native representation required')
    status = descriptor['http_status']
    require(status is None or type(status) is int and 100 <= status <= 599, 'Typed HTTP status required')
    require(not descriptor['complete'] or descriptor['representation'] == 'decoded_http_entity'
            and status is not None, 'Partial wire evidence cannot be complete')
    count = integer(descriptor['raw_bytes'])
    require(0 < count <= NATIVE_BYTES and type(descriptor['raw_sha256']) is str
            and len(descriptor['raw_sha256']) == 64 and set(descriptor['raw_sha256']) <= SHA_CHARS,
            'Bounded native decoded identity required')
    packed = checked_file(descriptor['gzip'], root, STORED_NATIVE_BYTES)
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        raw = decoder.decompress(packed, NATIVE_BYTES + 1)
    except zlib.error:
        raise ValueError('Invalid bounded native gzip') from None
    require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
            and len(raw) == count and digest(raw) == descriptor['raw_sha256'],
            'Native gzip framing or decoded identity differs')
    return raw


def strict_daily(raw, role, start, end):
    """Reject every malformed nonblank row before the independent old parser."""
    require(type(raw) is bytes and 0 < len(raw) <= NATIVE_BYTES
            and role in ('precipitation', 'soil'), 'Bounded public source entity required')
    text = raw.decode('utf-8-sig')
    clean = '\n'.join(line for line in text.splitlines() if line.strip()) + '\n'
    try:
        rows = list(csv.reader(io.StringIO(clean), strict=True))
    except csv.Error:
        raise ValueError('Malformed strict native CSV') from None
    require(rows and all(len(row) == 2 and all('\n' not in value and '\r' not in value for value in row)
                         for row in rows), 'Every nonblank native row must have exactly two fields')
    start, end = date.fromisoformat(start), date.fromisoformat(end)
    metadata, values, daily, blanks = native_reader.read_native(raw, role, start, end)
    return dict(metadata=metadata, service_rows=len(values), daily=daily,
        empty_csv_rows_skipped=blanks, native_parity_assessment='NOT_ASSESSED_NO_BOUNDARY_NATIVE_REFERENCES',
        literal_reported_decimal_resolutions=sorted({str(Decimal(1).scaleb(v.as_tuple().exponent))
                                                    for v in values.values()}),
        source_adopted=False, historical_publication_proven=False)


def read_headers(reference, root, expected_status):
    value = decode_json(checked_file(reference, root, HEADER_BYTES))
    require(type(value) is dict and set(value) == {
        'schema_version', 'status', 'headers', 'known_secrets_guard_applied'}
        and type(value['schema_version']) is int and value['schema_version'] == 1
        and type(value['status']) is int and 100 <= value['status'] <= 599
        and (expected_status is None or value['status'] == expected_status)
        and value['known_secrets_guard_applied'] is True and type(value['headers']) is dict,
        'Exact safe selected-header record required')
    allowed = {'content-type', 'content-length', 'transfer-encoding', 'content-encoding',
               'date', 'etag', 'last-modified'}
    require(set(value['headers']) <= allowed
            and all(type(v) is str and '\r' not in v and '\n' not in v and '[redacted]' not in v
                    for v in value['headers'].values()), 'Only selected single-line public headers permitted')
    return value


def costs(value):
    require(type(value) is dict and set(value) == set(COST_KEYS), 'Exact cumulative cost fields required')
    for key in COST_KEYS:
        integer(value[key])
    require(value['attempts'] <= CAPS['attempts'] and value['uncertain_body'] <= value['body'] <= CAPS['body']
            and value['uncertain_header'] <= value['header'] <= CAPS['header'], 'Global campaign cost cap exceeded')
    return dict(value)


def add_costs(left, right):
    return costs({key: left[key] + right[key] for key in COST_KEYS})


def flags(value):
    require(all(value.get(key) is False for key in FLAG_KEYS - {'model_fits_started'})
            and type(value.get('model_fits_started')) is int and value['model_fits_started'] == 0,
            'Scientific or acquisition scope promoted')


def derived_matches(derived, independent, role):
    expected_keys = {'variable', 'status', 'metadata', 'service_rows', 'exact_hourly_calendar_qualified',
        'all_daily_partitions_checked', 'daily', 'boundary_native_reference_count', 'native_parity_assessment',
        'literal_reported_decimal_resolutions', 'precision_interpretation', 'source_adopted',
        'historical_publication_proven', 'strict_all_nonblank_two_column_precheck', 'blank_separator_rows'}
    require(type(derived) is dict and set(derived) == expected_keys
            and derived['variable'] == role
            and derived['status'] == 'BOUNDARY_CALENDAR_METADATA_CAPTURED_NATIVE_PARITY_NOT_ASSESSED'
            and derived['native_parity_assessment'] == independent['native_parity_assessment']
            and type(derived['boundary_native_reference_count']) is int and derived['boundary_native_reference_count'] == 0
            and derived['source_adopted'] is False and derived['historical_publication_proven'] is False
            and derived['strict_all_nonblank_two_column_precheck'] is True
            and derived['exact_hourly_calendar_qualified'] is True and derived['all_daily_partitions_checked'] is True,
            'Unsupported derived source claim or schema')
    for key in ('metadata', 'service_rows', 'daily', 'literal_reported_decimal_resolutions'):
        require(type(derived[key]) is type(independent[key]) and derived[key] == independent[key],
                'Independent literal native arithmetic differs')
    require(type(derived['blank_separator_rows']) is int
            and derived['blank_separator_rows'] == independent['empty_csv_rows_skipped'],
            'Native blank-row count differs')
    require(type(derived['precision_interpretation']) is str and len(derived['precision_interpretation']) <= 512,
            'Bounded precision interpretation required')


def verify_attempt(row, root, index, prior_costs):
    """Reconcile one intent/journal; native evidence cannot erase exposure."""
    require(type(row) is dict and set(row) == {'index', 'intent', 'journal', 'request_started', 'outcome',
        'capture_status', 'capture_error_category', 'partial_native_withheld_reason', 'native', 'safe_headers', 'daily', 'retention'}
        and type(row['index']) is int and row['index'] == index, 'Exact canonical attempt record required')
    expected = expected_request(index)
    intent = decode_json(checked_file(row['intent'], root, 8192))
    reservation = dict(attempts=1, body=expected['body_reservation'], header=expected['header_reservation'],
        uncertain_body=expected['body_reservation'], uncertain_header=expected['header_reservation'])
    require(type(intent) is dict and set(intent) == {'kind', 'index', 'expected', 'costs_before', 'reservation'}
        and intent['kind'] == 'nldas_monthly_campaign_intent_v1'
        and type(intent['index']) is int and intent['index'] == index
        and intent['expected'] == expected and costs(intent['costs_before']) == prior_costs
        and costs(intent['reservation']) == reservation, 'Intent changed task, reservation or spent ancestry')
    # Re-admit the complete reservation against already spent exposure; a low
    # final settlement cannot justify an over-budget request retrospectively.
    add_costs(prior_costs, reservation)
    require(row['request_started'] is None or type(row['request_started']) is bool,
            'Typed independent start witness required')
    raw = None
    journal_valid = True
    if row['journal'] is not None:
        try:
            raw = checked_file(row['journal'], root, attempts.MAX_BYTES)
        except (ValueError, OSError):
            journal_valid = False
    account = attempts.reconcile(raw, expected, request_started=row['request_started'])
    require(account['costs']['attempts'] == 1, 'A published campaign intent cannot restore an attempt')
    cumulative = add_costs(prior_costs, account['costs'])
    status_witness = None
    if account['status'] == 'SETTLED' and raw is not None:
        status_rows = [decode_json(line) for line in raw.splitlines()]
        witnessed = [value['status'] for value in status_rows if value['event'] == 'response_headers']
        status_witness = witnessed[0] if witnessed else None
    outcome = row['outcome']
    outcome_keys = {'kind', 'completed', 'error_category', 'cleanup_failed', 'transport_attempt_marked', 'status',
        'returned_entity_bytes', 'native_response_retained', 'partial_response_retained', 'source_adopted',
        'acquisition_authorized', 'full_history_executor_implemented', 'model_fits_started'}
    require(type(outcome) is dict and set(outcome) == outcome_keys
        and outcome['kind'] == 'nldas_offline_single_attempt_exercise_v1'
        and all(type(outcome[k]) is bool for k in ('completed', 'cleanup_failed', 'transport_attempt_marked'))
        and all(outcome[k] is False for k in ('native_response_retained', 'partial_response_retained',
                                             'source_adopted', 'acquisition_authorized', 'full_history_executor_implemented'))
        and type(outcome['model_fits_started']) is int and outcome['model_fits_started'] == 0,
        'Exact private core outcome required')
    require(outcome['status'] is None or type(outcome['status']) is int and 100 <= outcome['status'] <= 599,
            'Typed outcome HTTP status required')
    require(outcome['status'] is None or status_witness == outcome['status'], 'Outcome differs from durable status witness')
    require(outcome['returned_entity_bytes'] is None or type(outcome['returned_entity_bytes']) is int
            and 0 <= outcome['returned_entity_bytes'] <= expected['body_reservation'], 'Bounded entity count required')
    require(outcome['error_category'] in (None, 'TRANSPORT_OR_JOURNAL_FAILURE', 'CLEANUP_FAILURE',
        'TRANSPORT_OR_JOURNAL_AND_CLEANUP_FAILURE'), 'Fixed nonprivate outcome category required')
    require(not outcome['completed'] or outcome['error_category'] is None and not outcome['cleanup_failed'],
            'Completed outcome conflicts with failure')
    require(row['capture_status'] in ('PASS_PRIVATE_ACCOUNTING', 'PASS_PUBLIC_CAPTURE', 'HOLD'),
            'Fixed capture disposition required')
    require(row['capture_error_category'] in (None, 'NATIVE_CAPTURE_OR_DERIVATION_REFUSED',
                                             'PARTIAL_CHUNKED_NATIVE_WITHHELD'),
            'Fixed nonprivate capture category required')
    require(row['partial_native_withheld_reason'] in (None, 'PARTIAL_CHUNKED_PRIVACY_SCREENING_UNQUALIFIED'),
            'Fixed partial-native withholding reason required')
    if row['partial_native_withheld_reason'] is not None:
        require(row['capture_error_category'] == 'PARTIAL_CHUNKED_NATIVE_WITHHELD'
            and row['capture_status'] == 'HOLD' and row['native'] is None and row['daily'] is None,
            'Privacy-withheld partial response cannot retain native or derived data')
    if row['capture_error_category'] == 'PARTIAL_CHUNKED_NATIVE_WITHHELD':
        require(row['partial_native_withheld_reason'] == 'PARTIAL_CHUNKED_PRIVACY_SCREENING_UNQUALIFIED',
                'Partial-chunk category lacks explicit withholding reason')
    measured = dict(native_bytes=0, header_bytes=0, metadata_bytes=0, derived_bytes=0, files=0)
    if row['journal'] is not None:
        measured['metadata_bytes'] = integer(row['journal']['bytes'])
        measured['files'] = 1
    native_checks = daily_checks = 0
    if expected['private_response']:
        require(row['native'] is None and row['safe_headers'] is None and row['daily'] is None
            and row['capture_status'] != 'PASS_PUBLIC_CAPTURE', 'Private response must have no retained native evidence')
    elif row['native'] is not None:
        descriptor = row['native']
        native = read_native_descriptor(descriptor, root)
        require(status_witness is None or descriptor['http_status'] == status_witness,
                'Native descriptor differs from durable HTTP status')
        measured['native_bytes'] = descriptor['gzip']['bytes']; measured['files'] += 1
        native_checks = 1
        require(row['safe_headers'] is not None or row['capture_status'] == 'HOLD',
                'Successful public capture requires selected headers')
        if account['status'] == 'SETTLED':
            require(len(native) <= account['costs']['body'] - account['costs']['uncertain_body'],
                    'Retained native bytes exceed observed body-wire bytes')
        selected_headers = None
        if row['safe_headers'] is not None:
            selected_headers = read_headers(row['safe_headers'], root, descriptor['http_status'])
            measured['header_bytes'] = row['safe_headers']['bytes']; measured['files'] += 1
        if descriptor['representation'] == 'http_body_wire_prefix':
            require(not descriptor['complete'] and row['daily'] is None and row['capture_status'] == 'HOLD',
                    'Partial wire prefix cannot be parsed or accepted')
            if selected_headers is not None:
                headers = selected_headers['headers']
                require(headers.get('transfer-encoding') != 'chunked',
                        'Known partial chunked native evidence must remain withheld')
                if 'content-length' in headers:
                    require(headers['content-length'].isdecimal()
                        and 0 < int(headers['content-length']) <= NATIVE_BYTES,
                        'Partial declared entity length exceeds finite source scope')
        if row['daily'] is not None:
            require(descriptor['complete'] and descriptor['representation'] == 'decoded_http_entity'
                and descriptor['http_status'] == 200 and outcome['completed'] and outcome['status'] == 200
                and account['status'] == 'SETTLED' and account['request_clean'] is True,
                'Derived values require a complete successful public response')
            month = canonical_months()[index // 3]
            independent = strict_daily(native, expected['task_id'], month['target_start'], month['target_end'])
            derived_matches(row['daily'], independent, expected['task_id'])
            daily_checks = len(independent['daily'])
    else:
        require(row['daily'] is None and row['capture_status'] == 'HOLD',
                'Absent public response cannot be a successful capture')
        if row['safe_headers'] is not None:
            header = read_headers(row['safe_headers'], root, status_witness)
            measured['header_bytes'] = row['safe_headers']['bytes']; measured['files'] += 1
            if row['capture_error_category'] == 'PARTIAL_CHUNKED_NATIVE_WITHHELD':
                require(header['headers'].get('transfer-encoding') == 'chunked',
                        'Withheld partial-chunk reason lacks framing witness')
    require(type(row['retention']) is dict and set(row['retention']) == set(measured), 'Exact attempt retention fields required')
    for key in measured:
        integer(row['retention'][key])
        require(row['retention'][key] == measured[key], 'Attempt retention differs from referenced evidence')
    require(measured['metadata_bytes'] + row['intent']['bytes'] <= 8192
        and measured['native_bytes'] <= 65536 and measured['header_bytes'] <= 16384
        and measured['derived_bytes'] == 0 and measured['files'] + 1 <= 4,
        'Per-attempt storage or file ceiling exceeded')
    good = journal_valid and account['status'] == 'SETTLED' and account['request_clean'] is True \
        and outcome['completed'] and outcome['status'] == 200 and not outcome['cleanup_failed']
    if expected['private_response']:
        good = good and row['capture_status'] == 'PASS_PRIVATE_ACCOUNTING'
    else:
        good = good and row['capture_status'] == 'PASS_PUBLIC_CAPTURE' and daily_checks > 0
    require(row['capture_status'] == 'HOLD' or good and row['capture_error_category'] is None,
            'Capture success lacks independently verified support')
    return dict(costs=cumulative, account=account, passed=bool(good), native_checks=native_checks,
        daily_checks=daily_checks, measured=measured, referenced_retention=dict(row['retention']),
        intent_bytes=row['intent']['bytes'])


def verify_receipt(receipt, root, *, selected_months):
    """Verify a caller-selected finite fictional scope, without discovering files."""
    require(type(selected_months) in (tuple, list) and selected_months
        and all(type(v) is int and 0 <= v < 333 for v in selected_months)
        and list(selected_months) == sorted(set(selected_months)), 'Independent ordered unique month selection required')
    require(type(receipt) is dict and set(receipt) == FLAG_KEYS | {
        'kind', 'policy', 'artifact_root', 'state', 'month_manifest_columns', 'month_manifests'}
        and receipt['kind'] == 'nldas_monthly_campaign_fixture_receipt_v1' and receipt['policy'] == 'NO_RETRY'
        and receipt['artifact_root'] == str(root)
        and receipt['month_manifest_columns'] == ['month_index', 'bytes', 'sha256']
        and type(receipt['month_manifests']) is list and len(receipt['month_manifests']) <= len(selected_months),
        'Exact bounded fixture receipt required')
    flags(receipt)
    state = receipt['state']
    state_keys = {'status', 'next_index', 'attempts', 'completed_months', 'costs', 'retention', 'retention_complete',
        'failure_category', 'selected_month_indices', 'full_prefix_attempts_cap',
        'full_prefix_native_history_qualified', 'production_executor_ready', 'acquisition_authorized',
        'source_adopted', 'fitting_authorized', 'model_fits_started'}
    require(type(state) is dict and set(state) == state_keys
        and state['status'] in ('OPEN', 'HOLD', 'OFFLINE_SELECTED_SCOPE_COMPLETE')
        and state['selected_month_indices'] == list(selected_months)
        and type(state['full_prefix_attempts_cap']) is int and state['full_prefix_attempts_cap'] == 999
        and state['full_prefix_native_history_qualified'] is False and state['production_executor_ready'] is False
        and type(state['retention_complete']) is bool
        and state['failure_category'] in ({None} | FAILURES), 'Exact held campaign state required')
    flags(state)
    require(type(state['retention']) is dict and set(state['retention']) == set(STORAGE_CAPS), 'Exact storage counters required')
    for key, cap in STORAGE_CAPS.items():
        require(integer(state['retention'][key]) <= cap, 'Global retained-content cap exceeded')
    require(state['retention']['fixed_control_bytes'] <= STORAGE_CAPS['fixed_control_bytes'] - 32768
        and sum(v for k, v in state['retention'].items() if k != 'files')
            <= sum(v for k, v in STORAGE_CAPS.items() if k != 'files') - 32768,
        'Fixed terminal closeout reservation omitted')
    total = {k: 0 for k in COST_KEYS}
    bound_spent = {k: 0 for k in COST_KEYS}
    retained = {k: 0 for k in STORAGE_CAPS}
    verified_months = verified_native = verified_daily = total_attempts = 0
    failed = False
    for position, entry in enumerate(receipt['month_manifests']):
        require(type(entry) is list and len(entry) == 3 and type(entry[0]) is int
            and entry[0] == selected_months[position] and not failed, 'Month manifests are duplicated, reordered or follow failure')
        month_index = entry[0]; month = canonical_months()[month_index]
        reference = dict(path=str(Path(root) / ('month=' + month['month']) / 'manifest.json'), bytes=entry[1], sha256=entry[2])
        raw = checked_file(reference, root, 128 * 1024)
        manifest = decode_json(raw)
        expected_manifest_keys = FLAG_KEYS | {'kind', 'month_index', 'calendar', 'attempts', 'completed', 'failure_category',
            'costs_cumulative'}
        require(type(manifest) is dict and set(manifest) == expected_manifest_keys
            and manifest['kind'] == 'nldas_monthly_campaign_month_v1'
            and type(manifest['month_index']) is int and manifest['month_index'] == month_index
            and manifest['calendar'] == inventory.monthly_chunks()[month_index]
            and type(manifest['attempts']) is list and 0 <= len(manifest['attempts']) <= 3
            and type(manifest['completed']) is bool and manifest['failure_category'] in ({None} | FAILURES),
            'Exact canonical month manifest required')
        flags(manifest)
        retained['derived_bytes'] += len(raw); retained['files'] += 1
        month_good = True
        for role_index, row in enumerate(manifest['attempts']):
            require(month_good, 'Attempt followed failed branch')
            result = verify_attempt(row, root, month_index * 3 + role_index, total)
            total = result['costs']; total_attempts += 1
            bound_spent = add_costs(bound_spent, result['account']['costs'])
            verified_native += result['native_checks']; verified_daily += result['daily_checks']
            for key, value in result['referenced_retention'].items():
                retained[key] += value
            retained['metadata_bytes'] += result['intent_bytes']; retained['files'] += 1
            month_good = result['passed']
        # A runner/contract failure can leave its durable intent without a
        # usable row. Reconstruct that one stopped attempt from the independent
        # calendar; it remains fully reserved rather than disappearing.
        recorded = costs(manifest['costs_cumulative'])
        if recorded != total:
            require(state['retention_complete'] is False and manifest['completed'] is False
                and manifest['failure_category'] in FAILURES and len(manifest['attempts']) < 3,
                'Unexplained cumulative cost change')
            expected = expected_request(month_index * 3 + len(manifest['attempts']))
            reserve = dict(attempts=1, body=expected['body_reservation'], header=expected['header_reservation'],
                uncertain_body=expected['body_reservation'], uncertain_header=expected['header_reservation'])
            total = add_costs(total, reserve); total_attempts += 1; month_good = False
        month_good = month_good and len(manifest['attempts']) == 3
        require(manifest['completed'] is month_good and costs(manifest['costs_cumulative']) == total,
                'Month completion or cumulative no-reset costs differ')
        require((manifest['failure_category'] is None) is month_good, 'Month failure category differs')
        verified_months += int(month_good); failed = not month_good
    positions = [index * 3 + offset for index in selected_months for offset in range(3)]
    claimed_attempts = integer(state['attempts'])
    # Failure of intent/month publication can leave no final manifest. Permit
    # only a held, explicitly incomplete accounting view; reserve every missing
    # selected-prefix slot and never certify native support from that absence.
    require(total_attempts <= claimed_attempts <= len(positions), 'Final attempt count is not a selected-prefix count')
    if claimed_attempts != total_attempts:
        require(state['status'] == 'HOLD' and state['retention_complete'] is False,
                'Absent manifests cannot support campaign completion')
        for position in positions[total_attempts:claimed_attempts]:
            expected = expected_request(position)
            reserve = dict(attempts=1, body=expected['body_reservation'], header=expected['header_reservation'],
                uncertain_body=expected['body_reservation'], uncertain_header=expected['header_reservation'])
            total = add_costs(total, reserve)
        total_attempts = claimed_attempts
    reported = costs(state['costs'])
    accounting_difference = reported != total
    if accounting_difference:
        require(state['status'] == 'HOLD' and state['retention_complete'] is False
            and reported['attempts'] == total['attempts']
            and all(bound_spent[key] <= reported[key] <= total[key] for key in
                    ('body', 'header', 'uncertain_body', 'uncertain_header')),
            'Final state resets or omits reserved campaign work')
    require(integer(state['completed_months']) >= verified_months
        and state['completed_months'] <= claimed_attempts // 3
        and (state['retention_complete'] is False or state['completed_months'] == verified_months),
        'Final completed-month count lacks evidence')
    for key in retained:
        require(state['retention'][key] >= retained[key], 'Global retention omits referenced files')
    complete = len(receipt['month_manifests']) == len(selected_months) and not failed
    require(state['status'] != 'OFFLINE_SELECTED_SCOPE_COMPLETE' or complete
        and state['retention_complete'] is True and state['failure_category'] is None
        and state['next_index'] is None, 'Selected-scope completion is unsupported')
    expected_next = positions[claimed_attempts] if claimed_attempts < len(positions) else None
    require(state['next_index'] == expected_next and
        (state['next_index'] is None or type(state['next_index']) is int), 'Canonical next index differs')
    require(state['status'] != 'HOLD' or state['failure_category'] in FAILURES, 'Held campaign needs fixed failure category')
    return dict(kind='independent_nldas_monthly_campaign_fixture_replay_v1',
        status='PASS' if complete and state['status'] == 'OFFLINE_SELECTED_SCOPE_COMPLETE' else 'HOLD',
        selected_months=list(selected_months), completed_months=verified_months, attempts=total_attempts,
        costs=total, reported_costs=reported, unbound_failure_exposure_difference=accounting_difference,
        referenced_retention=retained, native_artifacts_checked=verified_native,
        daily_partitions_checked=verified_daily, source_adopted=False,
        full_prefix_native_history_qualified=False, production_executor_ready=False,
        acquisition_authorized=False, fitting_authorized=False, model_fits_started=0,
        network_requests=0, credentials_read=False, files_written=0)
