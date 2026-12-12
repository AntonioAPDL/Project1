#!/usr/bin/env python3
"""Independent bounded-byte replay of a single prospective NLDAS attempt.

No filesystem, transport, credential or permission operation occurs here. The
caller supplies the exact expected attempt and request ceilings independently
of the journal. A missing or invalid closure preserves full reserved exposure.
This audits accounting only; even a valid settlement adopts no scientific data.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json

MAX_BYTES = 8192
MAX_EVENT_BYTES = 1024
MAX_EVENTS = 64
BASE_KEYS = {'schema_version', 'event', 'at_utc', 'attempt_id', 'task_id'}
EXPECTED_KEYS = {'attempt_id', 'task_id', 'method', 'url', 'body_reservation',
                 'header_reservation', 'private_response'}
EVENT_KEYS = {
    'request': {'method', 'url', 'body_reservation', 'header_reservation', 'private_response'},
    'response_headers': {'status', 'headers'},
    'request_settled': {'clean', 'body_wire_bytes', 'header_bytes',
                        'uncertain_body_bytes', 'uncertain_header_bytes'},
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def integer(value):
    require(type(value) is int and value >= 0, 'Nonnegative integer required')
    return value


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'Duplicate JSON key')
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError('Nonfinite JSON constant')


def expected_request(value):
    """A malformed independent contract cannot establish a conservative ceiling."""
    require(type(value) is dict and set(value) == EXPECTED_KEYS, 'Exact independent request contract required')
    for key in ('attempt_id', 'task_id'):
        require(type(value[key]) is str and 0 < len(value[key]) <= 128
                and value[key].isascii() and all(ord(c) >= 32 for c in value[key]), 'Bounded request identity required')
    require(type(value['method']) is str and value['method'] in ('GET', 'POST'),
            'Expected finite HTTP method required')
    require(type(value['url']) is str and value['url'].startswith('https://')
            and len(value['url']) <= 1024 and '\r' not in value['url'] and '\n' not in value['url'],
            'Expected public request URL required')
    require(0 < integer(value['body_reservation']) <= 65536
            and 0 < integer(value['header_reservation']) <= 16384,
            'Expected NLDAS per-request ceilings required')
    require(type(value['private_response']) is bool, 'Explicit private-response indicator required')
    return value


def validate_row(row, expected):
    require(type(row) is dict and row.get('event') in EVENT_KEYS, 'Known journal event required')
    require(set(row) == BASE_KEYS | EVENT_KEYS[row['event']], 'Exact event schema required')
    require(integer(row['schema_version']) == 1 and row['attempt_id'] == expected['attempt_id']
            and row['task_id'] == expected['task_id'], 'Expected event schema and identity required')
    require(type(row['at_utc']) is str and len(row['at_utc']) <= 64, 'UTC event timestamp required')
    stamp = datetime.fromisoformat(row['at_utc'].replace('Z', '+00:00'))
    require(stamp.tzinfo is not None and stamp.utcoffset() == timezone.utc.utcoffset(stamp),
            'UTC event timestamp required')
    if row['event'] == 'request':
        for key in EVENT_KEYS['request']:
            require(type(row[key]) is type(expected[key]) and row[key] == expected[key],
                    'Independent request contract differs')
    elif row['event'] == 'response_headers':
        require(type(row['status']) is int and 100 <= row['status'] <= 599,
                'Finite HTTP status required')
        # Even nominally public ETag/Date values can reflect private input.
        # Framing is assessed in memory by the transport, not by persisting
        # arbitrary provider strings in this accounting-only journal.
        require(type(row['headers']) is dict and not row['headers'],
                'Provider header values are never journal content')
    else:
        require(type(row['clean']) is bool, 'Explicit clean settlement indicator required')
        body, header, ub, uh = [integer(row[k]) for k in
            ('body_wire_bytes', 'header_bytes', 'uncertain_body_bytes', 'uncertain_header_bytes')]
        require(0 <= ub <= body <= expected['body_reservation']
                and 0 <= uh <= header <= expected['header_reservation'], 'Settlement exceeds independently reserved costs')
        if row['clean']:
            require(body > 0 and header > 0 and ub == uh == 0, 'Clean settlement cannot contain uncertainty')
        else:
            require(body == expected['body_reservation'], 'Unclean body must preserve full reservation')


def reconcile(raw, expected, *, request_started=None):
    """Return settled costs, or full exposure if a request may have started.

    ``raw`` is the complete bounded journal bytes, or ``None`` for no journal.
    ``request_started`` is an independent witness: only explicit ``False`` can
    establish no start when no bytes exist. ``None`` means unknown. A claimed
    success inside this journal cannot supply that witness. Any nonempty
    malformed journal is also ambiguous.
    No raw journal text, exception details or possible secret is returned.
    """
    expected_request(expected)
    require(request_started is None or type(request_started) is bool, 'Typed independent start witness required')
    require(raw is None or type(raw) is bytes, 'Complete bounded journal bytes required')
    started = request_started is not False or bool(raw)
    result = dict(kind='nldas_coalesced_attempt_independent_accounting_v1',
        attempt_id=expected['attempt_id'], task_id=expected['task_id'],
        journal_bytes=0 if raw is None else len(raw),
        journal_sha256=hashlib.sha256(raw).hexdigest() if raw is not None and len(raw) <= MAX_BYTES else None,
        status='NOT_STARTED', unsettled_or_ambiguous=False, request_clean=None,
        costs=dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0),
        reason=None, network_requests=0, runtime_files_written=0,
        source_adopted=False, acquisition_authorized=False, fitting_authorized=False)
    if not raw and not started:
        return result
    try:
        require(raw is not None and 0 < len(raw) <= MAX_BYTES, 'MISSING_OR_OVERSIZED_JOURNAL')
        require(raw.endswith(b'\n'), 'TORN_JOURNAL_TAIL')
        lines = raw.splitlines(keepends=True)
        require(0 < len(lines) <= MAX_EVENTS and all(0 < len(line) <= MAX_EVENT_BYTES for line in lines),
                'EVENT_BYTES_OR_COUNT_LIMIT')
        rows = [json.loads(line.decode('utf-8'), object_pairs_hook=unique_pairs,
                           parse_constant=reject_constant) for line in lines]
        for row in rows:
            validate_row(row, expected)
        events = [row['event'] for row in rows]
        require(events in (['request', 'request_settled'],
                           ['request', 'response_headers', 'request_settled']), 'EXACT_SINGLE_ATTEMPT_CLOSURE_REQUIRED')
        settlement = rows[-1]
        require(not settlement['clean'] or events[1] == 'response_headers', 'CLEAN_HEADER_WITNESS_REQUIRED')
        if events[1] != 'response_headers':
            require(settlement['header_bytes'] == expected['header_reservation'], 'MISSING_HEADERS_REQUIRE_FULL_RESERVATION')
        result.update(status='SETTLED', request_clean=settlement['clean'])
        result['costs'] = dict(attempts=1, body=settlement['body_wire_bytes'],
            header=settlement['header_bytes'], uncertain_body=settlement['uncertain_body_bytes'],
            uncertain_header=settlement['uncertain_header_bytes'])
    except (ValueError, TypeError, KeyError, UnicodeError, OverflowError, RecursionError):
        # Invalid bytes cannot erase a possible sent request or select their own
        # cheaper budget. Keep the independent contract's complete reservation.
        result.update(status='HOLD_AMBIGUOUS', unsettled_or_ambiguous=True,
                      reason='JOURNAL_NOT_AN_EXACT_BOUNDED_SETTLEMENT')
        result['costs'] = dict(attempts=1, body=expected['body_reservation'],
            header=expected['header_reservation'], uncertain_body=expected['body_reservation'],
            uncertain_header=expected['header_reservation'])
    return result
