"""Independent replay contracts using fictional journal bytes only."""
import copy
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import audit_nldas_coalesced_attempt as audit


@pytest.fixture(autouse=True)
def no_io(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('Pure replay may not open files or use a network')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(Path, 'open', forbidden)
    monkeypatch.setattr(Path, 'read_bytes', forbidden)
    monkeypatch.setattr(Path, 'write_bytes', forbidden)


@pytest.fixture
def expected():
    return dict(attempt_id='fixture-attempt-01', task_id='fixture-soil', method='GET',
        url='https://fixture.invalid/science?field=soil', body_reservation=64,
        header_reservation=128, private_response=False)


def rows(expected, *, clean=True, headers=True):
    base = dict(schema_version=1, at_utc='2026-12-12T04:00:00+00:00',
        attempt_id=expected['attempt_id'], task_id=expected['task_id'])
    request = dict(base, event='request', **{k: expected[k] for k in
        ('method', 'url', 'body_reservation', 'header_reservation', 'private_response')})
    header = dict(base, event='response_headers', status=200, headers={})
    settled = dict(base, event='request_settled', clean=clean,
        body_wire_bytes=30 if clean else expected['body_reservation'],
        header_bytes=47 if headers else expected['header_reservation'],
        uncertain_body_bytes=0 if clean else 50,
        uncertain_header_bytes=0 if headers else 99)
    return [request, header, settled] if headers else [request, settled]


def pack(events):
    return b''.join((json.dumps(row, sort_keys=True, separators=(',', ':'))+'\n').encode()
                    for row in events)


def full_exposure(result, expected):
    assert result['status'] == 'HOLD_AMBIGUOUS'
    assert result['unsettled_or_ambiguous'] is True
    assert result['costs'] == dict(attempts=1, body=expected['body_reservation'],
        header=expected['header_reservation'], uncertain_body=expected['body_reservation'],
        uncertain_header=expected['header_reservation'])
    assert result['source_adopted'] is result['acquisition_authorized'] is result['fitting_authorized'] is False
    assert result['network_requests'] == result['runtime_files_written'] == 0


def test_exact_clean_settlement_retains_wire_cost_not_decoded_entity_size(expected):
    # A fictional three-byte chunked entity can consume thirty wire-body bytes.
    result = audit.reconcile(pack(rows(expected)), expected, request_started=True)
    assert result['status'] == 'SETTLED' and result['request_clean'] is True
    assert result['unsettled_or_ambiguous'] is False
    assert result['costs'] == dict(attempts=1, body=30, header=47, uncertain_body=0, uncertain_header=0)
    assert result['source_adopted'] is result['acquisition_authorized'] is result['fitting_authorized'] is False


@pytest.mark.parametrize('headers', [True, False])
def test_valid_partial_header_or_body_settlement_preserves_reserved_exposure(expected, headers):
    result = audit.reconcile(pack(rows(expected, clean=False, headers=headers)), expected)
    assert result['status'] == 'SETTLED' and result['request_clean'] is False
    assert result['costs']['body'] == expected['body_reservation']
    assert result['costs']['uncertain_body'] == 50
    assert result['costs']['header'] == (47 if headers else expected['header_reservation'])


@pytest.mark.parametrize('raw', [None, b''])
def test_independent_start_witness_prevents_missing_journal_from_erasing_request(expected, raw):
    full_exposure(audit.reconcile(raw, expected, request_started=True), expected)
    result = audit.reconcile(raw, expected, request_started=False)
    assert result['status'] == 'NOT_STARTED'
    assert result['costs'] == dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)


@pytest.mark.parametrize('raw', [None, b''])
def test_unknown_start_with_missing_journal_cannot_invent_zero_cost(expected, raw):
    full_exposure(audit.reconcile(raw, expected), expected)


@pytest.mark.parametrize('cut', [1, 20, -1, -2, -50])
def test_torn_or_missing_finalization_never_invents_reuse_credit(expected, cut):
    raw = pack(rows(expected))
    full_exposure(audit.reconcile(raw[:cut], expected), expected)


@pytest.mark.parametrize('stage', [1, 2])
def test_only_reservation_or_reservation_and_headers_keep_full_exposure(expected, stage):
    full_exposure(audit.reconcile(pack(rows(expected)[:stage]), expected), expected)


@pytest.mark.parametrize('mutation', ['wrong_attempt', 'wrong_task', 'wrong_url', 'changed_body_cap',
    'bool_body_cap', 'privacy', 'wrong_schema', 'bool_schema', 'unknown_event', 'duplicate_reservation',
    'duplicate_settlement', 'reordered', 'unknown_field', 'bool_body', 'negative_header', 'body_over_cap',
    'uncertainty_over_body', 'unclean_under_cap', 'clean_uncertainty', 'clean_without_headers',
    'no_headers_under_header_cap', 'secret_header', 'unnormalized_header', 'multiline_header',
    'nominally_public_header',
    'boolean_status', 'invalid_status', 'local_timestamp', 'invalid_timestamp'])
def test_tampered_or_incoherent_event_stream_is_conservatively_refused(expected, mutation):
    event = rows(expected)
    if mutation == 'wrong_attempt': event[0]['attempt_id'] = 'other'
    elif mutation == 'wrong_task': event[1]['task_id'] = 'other'
    elif mutation == 'wrong_url': event[0]['url'] = 'https://different.invalid/'
    elif mutation == 'changed_body_cap': event[0]['body_reservation'] = 1
    elif mutation == 'bool_body_cap': event[0]['body_reservation'] = True
    elif mutation == 'privacy': event[0]['private_response'] = True
    elif mutation == 'wrong_schema': event[0]['schema_version'] = 2
    elif mutation == 'bool_schema': event[0]['schema_version'] = True
    elif mutation == 'unknown_event': event[1]['event'] = 'wire_charge'
    elif mutation == 'duplicate_reservation': event.insert(1, copy.deepcopy(event[0]))
    elif mutation == 'duplicate_settlement': event.append(copy.deepcopy(event[-1]))
    elif mutation == 'reordered': event[0], event[1] = event[1], event[0]
    elif mutation == 'unknown_field': event[1]['token'] = 'secret-fixture'
    elif mutation == 'bool_body': event[-1]['body_wire_bytes'] = True
    elif mutation == 'negative_header': event[-1]['header_bytes'] = -1
    elif mutation == 'body_over_cap': event[-1]['body_wire_bytes'] = 65
    elif mutation == 'uncertainty_over_body': event[-1]['uncertain_body_bytes'] = 31
    elif mutation == 'unclean_under_cap': event[-1].update(clean=False, body_wire_bytes=30)
    elif mutation == 'clean_uncertainty': event[-1]['uncertain_body_bytes'] = 1
    elif mutation == 'clean_without_headers': event.pop(1)
    elif mutation == 'no_headers_under_header_cap':
        event = rows(expected, clean=False, headers=False); event[-1]['header_bytes'] = 127
    elif mutation == 'secret_header': event[1]['headers']['set-cookie'] = 'secret-fixture'
    elif mutation == 'unnormalized_header': event[1]['headers']['Authorization'] = 'secret-fixture'
    elif mutation == 'multiline_header': event[1]['headers']['etag'] = 'safe\nsecret-fixture'
    elif mutation == 'nominally_public_header': event[1]['headers']['etag'] = 'secret-fixture'
    elif mutation == 'boolean_status': event[1]['status'] = True
    elif mutation == 'invalid_status': event[1]['status'] = 600
    elif mutation == 'local_timestamp': event[0]['at_utc'] = '2026-12-11T20:00:00-08:00'
    elif mutation == 'invalid_timestamp': event[0]['at_utc'] = 'not a timestamp'
    result = audit.reconcile(pack(event), expected, request_started=True)
    full_exposure(result, expected)
    assert 'secret-fixture' not in json.dumps(result)


@pytest.mark.parametrize('raw', [b'\xff\n', b'[]\n', b'null\n', b'{}\n',
    b'{"event":"request","event":"request"}\n', b'{"event":NaN}\n'])
def test_malformed_nonfinite_duplicate_or_nonobject_json_is_never_a_settlement(expected, raw):
    full_exposure(audit.reconcile(raw, expected), expected)


def test_byte_event_and_total_caps_are_independent_of_claimed_events(expected):
    full_exposure(audit.reconcile(b'x' * 8193, expected), expected)
    event = rows(expected); event[1]['headers']['etag'] = 'x' * 1024
    full_exposure(audit.reconcile(pack(event), expected), expected)
    full_exposure(audit.reconcile(b'{}\n' * 65, expected), expected)


@pytest.mark.parametrize('field,bad', [('body_reservation', True), ('body_reservation', 0),
    ('body_reservation', 65537), ('header_reservation', 16385), ('private_response', 0),
    ('method', []), ('url', 'http://fixture.invalid/'), ('attempt_id', ''), ('task_id', '\n')])
def test_independent_contract_itself_must_be_valid(expected, field, bad):
    expected[field] = bad
    with pytest.raises(ValueError): audit.reconcile(None, expected)


def test_private_attempt_receipt_has_accounting_without_native_body_or_secret(expected):
    expected.update(task_id='fixture-private-auth', method='POST', private_response=True)
    result = audit.reconcile(pack(rows(expected)), expected)
    assert result['status'] == 'SETTLED'
    assert all(key not in result for key in ('body', 'headers', 'token', 'authorization', 'password'))
