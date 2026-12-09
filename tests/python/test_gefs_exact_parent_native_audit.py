"""Literal framing and bounded one-object acquisition checks; no live network."""
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0, str(SCRIPTS))
import gefs_exact_parent_native_audit as n
h = n.h


def message(marker=b'S', sections=(1, 3, 4, 5, 6, 7)):
    chunks = []
    for number in sections:
        extra = marker if number == 1 else b''
        chunks.append((5+len(extra)).to_bytes(4, 'big')+bytes([number])+extra)
    body = b''.join(chunks)+b'7777'
    return b'GRIB'+b'\x00\x00\x00\x02'+(16+len(body)).to_bytes(8, 'big')+body


def describe(piece):
    return {'shortName': 'soilw' if piece[21:22] == b'S' else 'tp',
        'typeOfLevel': 'surface', 'dataDate': 20211004, 'dataTime': 0,
        'perturbationNumber': 15, 'startStep': 588, 'endStep': 588,
        'units': 'test', 'totalLength': len(piece)}


def collector(*, wrong_soil_start=False, bad_surface=False):
    def surface(piece, variable):
        if bad_surface and variable == 'SOILW':
            raise ValueError('Wrong decoded soil layer')
        return {'decoded_surface_evidence': 'native_grib_fixed_surface_codes'}

    def numeric(piece, variable, lead):
        return {'grib_data_date': 20211004, 'grib_data_time': 0, 'grib_perturbation_number': 15,
            'start_step_hours': (587 if wrong_soil_start else 588) if variable == 'SOILW' else 582,
            'end_step_hours': 588}
    return SimpleNamespace(prior=SimpleNamespace(decode_surface_evidence=surface),
        legacy=SimpleNamespace(decode_message=numeric),
        daily=SimpleNamespace(decode_source_evidence=lambda *a: {'native_point_mask_valid': True},
                              environment_evidence=lambda: {'test_fixture': True}))


class BodyResponse:
    status = 200

    def __init__(self, data, *, etag=n.ETAG, status=200, size=None, failure=None):
        self.data, self.offset, self.closed = data, 0, False
        self.status, self.failure, self.read_calls = status, failure, []
        self.headers = {'Content-Length': str(len(data) if size is None else size), 'ETag': etag,
            'Last-Modified': 'Mon, 04 Oct 2021 14:28:31 GMT', 'Content-Encoding': None}

    def geturl(self):
        return h.PARENT

    def read(self, count):
        self.read_calls.append(count)
        if self.failure is not None and self.offset:
            raise self.failure
        block = self.data[self.offset:self.offset+count]; self.offset += len(block)
        return block

    def close(self):
        self.closed = True


class Opener:
    def __init__(self, response, ledger):
        self.response, self.ledger, self.calls = response, ledger, []

    def open(self, request, timeout):
        # Durable reservation is present before any wire operation.
        start = json.loads(self.ledger.read_text().splitlines()[0])
        assert start['reserved_body_bytes'] == n.EXPECTED
        self.calls.append((request, timeout))
        return self.response


class ParentNativeAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_literal_complete_pair_qualifies(self):
        raw = message()+message(b'P')
        result = n.decode_parent(raw, collector(), describe)
        self.assertEqual(result['status'], 'qualified')
        self.assertEqual(len(result['derived_ranges']), 2)
        first, second = result['derived_ranges']
        self.assertEqual((first['start'], first['end']), (0, len(message())-1))
        self.assertEqual(second['start'], len(message()))
        self.assertFalse(result['derived_index_existed_at_original_cutoff'])

    def test_incomplete_parent_keeps_prefix_but_qualifies_no_ranges(self):
        raw = message()+message(b'P')[:-3]
        result = n.decode_parent(raw, collector(), describe)
        self.assertEqual(result['status'], 'quarantined')
        self.assertEqual(result['derived_ranges'], [])
        self.assertEqual(len(result['framing']['messages']), 1)
        self.assertEqual(result['framing']['problem']['reason'], 'declared_message_exceeds_parent_or_too_short')

    def test_trailing_bytes_are_not_scan_resynchronized(self):
        result = n.scan_grib2(message()+b'garbage'+message(b'P'))
        self.assertFalse(result['complete_single_field_parent'])
        self.assertEqual(len(result['messages']), 1)
        self.assertEqual(result['consumed_bytes'], len(message()))

    def test_multifield_sequence_is_explicitly_refused(self):
        raw = message(sections=(1, 3, 4, 5, 6, 7, 4, 5, 6, 7))
        result = n.decode_parent(raw, collector(), describe)
        self.assertEqual(result['status'], 'quarantined'); self.assertEqual(result['derived_ranges'], [])
        self.assertEqual(result['framing']['problem']['reason'], 'multifield_or_unsupported_section_sequence')

    def test_bad_edition_terminator_and_section_boundary_refused(self):
        values = [message()[:7]+b'\x01'+message()[8:], message()[:-4]+b'xxxx']
        invalid = bytearray(message()); invalid[16:20] = (99999).to_bytes(4, 'big'); values.append(bytes(invalid))
        for raw in values:
            self.assertFalse(n.scan_grib2(raw)['complete_single_field_parent'])

    def test_duplicate_targets_quarantined(self):
        result = n.decode_parent(message()+message()+message(b'P'), collector(), describe)
        self.assertEqual(result['status'], 'quarantined'); self.assertEqual(result['derived_ranges'], [])
        self.assertTrue(any(p.get('count') == 2 for p in result['problems']))

    def test_wrong_issue_member_or_lead_quarantined(self):
        for key, bad in [('dataDate', 20211005), ('dataTime', 1200), ('perturbationNumber', 14), ('endStep', 582)]:
            def wrong(piece):
                return {**describe(piece), key: bad}
            result = n.decode_parent(message()+message(b'P'), collector(), wrong)
            self.assertEqual(result['status'], 'quarantined'); self.assertEqual(result['derived_ranges'], [])

    def test_wrong_native_soil_time_interval_quarantined(self):
        result = n.decode_parent(message()+message(b'P'), collector(wrong_soil_start=True), describe)
        self.assertEqual(result['status'], 'quarantined')
        self.assertTrue(any('time interval' in p.get('reason', '') for p in result['problems']))
        self.assertEqual(result['derived_ranges'], [])

    def test_wrong_soil_layer_is_not_a_target(self):
        result = n.decode_parent(message()+message(b'P'), collector(bad_surface=True), describe)
        self.assertEqual(result['status'], 'quarantined'); self.assertEqual(result['derived_ranges'], [])
        self.assertTrue(any(p.get('short_name') == 'SOILW' and p.get('count') == 0 for p in result['problems']))

    def fixture(self):
        for name in ('native_authorization.json', 'native_exception_plan.json', 'head_receipt.json'):
            (self.root/name).write_text('{}\n')
        old = self.root/'old.json'; old.write_text('original\n')
        return {}, {'combined_request_attempts': 57327, 'combined_source_body_bytes': 299473744}, {
            'protected': [h.identity(old)]}

    def acquire(self, response):
        fixture = self.fixture(); opener = Opener(response, self.root/'native_requests.jsonl')
        with patch.object(n, 'preflight', return_value=fixture), patch.object(n, 'retain_guard'):
            result = n.acquire_once(self.root, opener)
        return result, opener

    def test_successful_stream_is_exact_bounded_and_inherited(self):
        response = BodyResponse(b'x'*n.EXPECTED)
        result, opener = self.acquire(response)
        self.assertEqual(result['status'], 'complete'); self.assertTrue(response.closed)
        self.assertEqual(result['combined_request_attempts'], 57328)
        self.assertEqual(result['combined_source_body_bytes'], 309549904)
        self.assertEqual(result['body_bytes_observed'], n.EXPECTED)
        self.assertEqual(result['uncertain_body_bytes'], 0)
        self.assertEqual(sum(response.read_calls), n.EXPECTED)
        self.assertLessEqual(max(response.read_calls), 64*1024)
        request, timeout = opener.calls[0]
        self.assertEqual(request.get_method(), 'GET'); self.assertEqual(timeout, 30)
        self.assertNotIn('Range', request.headers)
        self.assertEqual(request.get_header('If-match'), n.ETAG)
        self.assertEqual(len(opener.calls), 1)
        with patch.object(n, 'preflight', return_value=self.fixture()), patch.object(n, 'retain_guard'):
            with self.assertRaises(FileExistsError):
                n.acquire_once(self.root, opener)
        self.assertEqual(len(opener.calls), 1)

    def test_partial_read_charges_unread_reservation_and_never_retries(self):
        response = BodyResponse(b'x'*n.EXPECTED, failure=TimeoutError('read timed out'))
        result, opener = self.acquire(response)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['body_bytes_observed'], 64*1024)
        self.assertEqual(result['body_bytes_charged'], n.EXPECTED)
        self.assertEqual(result['uncertain_body_bytes'], n.EXPECTED-64*1024)
        self.assertTrue(response.closed); self.assertEqual(len(opener.calls), 1)
        self.assertIsNotNone(result['partial_response'])

    def test_interruption_also_settles_full_reserved_budget(self):
        response = BodyResponse(b'x'*n.EXPECTED, failure=KeyboardInterrupt())
        result, opener = self.acquire(response)
        self.assertEqual(result['error']['error_type'], 'KeyboardInterrupt')
        self.assertEqual(result['body_bytes_charged'], n.EXPECTED)
        self.assertEqual(len(opener.calls), 1)

    def test_header_identity_mismatch_refused_before_body_read(self):
        response = BodyResponse(b'x'*n.EXPECTED, etag='"different"')
        result, opener = self.acquire(response)
        self.assertEqual(result['status'], 'failed'); self.assertEqual(response.read_calls, [])
        self.assertEqual(result['body_bytes_charged'], 0); self.assertEqual(len(opener.calls), 1)
        self.assertFalse((self.root/'parent_response.grib').exists())

    def test_premature_eof_is_retained_and_conservatively_charged(self):
        response = BodyResponse(b'x'*100, size=n.EXPECTED)
        result, opener = self.acquire(response)
        self.assertEqual(result['status'], 'failed'); self.assertEqual(result['body_bytes_observed'], 100)
        self.assertEqual(result['body_bytes_charged'], n.EXPECTED)
        self.assertEqual(len(opener.calls), 1)

    def test_complete_body_close_warning_is_explicit_and_not_clean(self):
        response = BodyResponse(b'x'*n.EXPECTED)
        def fail_close():
            response.closed = True
            raise OSError('close failure')
        response.close = fail_close
        result, opener = self.acquire(response)
        self.assertEqual(result['status'], 'complete')
        self.assertFalse(result['transport_clean'])
        self.assertEqual(result['close_warning']['phase'], 'response_close_after_body')
        self.assertEqual(result['body_bytes_charged'], n.EXPECTED)
        self.assertIsNotNone(result['parent_response']); self.assertEqual(len(opener.calls), 1)

    def test_post_read_disk_failure_preserves_known_observed_bytes(self):
        response = BodyResponse(b'x'*n.EXPECTED)
        real_fsync = n.os.fsync; calls = [0]
        def fail_fifth(fd):
            calls[0] += 1
            if calls[0] == 5:
                raise OSError('injected body fsync failure')
            return real_fsync(fd)
        with patch.object(n.os, 'fsync', side_effect=fail_fifth):
            result, opener = self.acquire(response)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['body_bytes_observed'], 64*1024)
        self.assertEqual(result['body_bytes_charged'], n.EXPECTED)
        self.assertEqual(result['uncertain_body_bytes'], n.EXPECTED-64*1024)
        self.assertEqual(len(opener.calls), 1)


if __name__ == '__main__':
    unittest.main()
