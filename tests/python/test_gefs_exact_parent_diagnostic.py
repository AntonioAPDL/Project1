"""Offline refusal/accounting tests for the two-HEAD-only exception."""
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

ENTRY = Path(__file__).resolve().parents[2]/'scripts/gefs_exact_parent_diagnostic.py'
SPEC = importlib.util.spec_from_file_location('gefs_exact_head_test', ENTRY)
d = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(d)


class Response:
    status = 200

    def __init__(self, url, *, status=200, size='10076160'):
        self.url, self.status, self.closed = url, status, False
        self.headers = {'Content-Length': size, 'ETag': '"original"',
            'Last-Modified': 'Mon, 04 Oct 2021 14:28:31 GMT', 'Date': 'Wed, 09 Dec 2026 18:00:00 GMT'}

    def geturl(self):
        return self.url

    def read(self, *args):
        raise AssertionError('A HEAD diagnostic must never read a body')

    def close(self):
        self.closed = True


class Opener:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def open(self, request, timeout):
        self.calls.append((request, timeout))
        result = self.responses.pop(0)
        if isinstance(result, BaseException):
            raise result
        return result


class ExactParentHeadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def fixture(self):
        protected = self.root/'old.json'; protected.write_text('{"unchanged":true}\n')
        base = {'protected': [d.identity(protected)], 'archive_objects': {},
            'inherited_counters': {'request_attempts': 57325, 'bytes': 299473744},
            'original_limits': {}, 'source_eligibility': 'UNKNOWN'}
        manifest = {'requests': [{'url': u, 'method': 'HEAD'} for u in d.URLS],
            'maximum_wire_attempts': 2, 'response_body_allowance': 0,
            'source': d.identity(ENTRY), **base}
        (self.root/'authorization.json').write_bytes(d.canonical(manifest))
        return base

    def test_head_only_zero_reads_and_durable_settlement(self):
        response = Response(d.PARENT); opener = Opener([response]); ledger = self.root/'ledger.jsonl'
        result = d.head_once(d.PARENT, opener, ledger)
        self.assertEqual(result['body_bytes_read'], 0)
        self.assertTrue(response.closed)
        request, timeout = opener.calls[0]
        self.assertEqual(request.get_method(), 'HEAD'); self.assertEqual(timeout, 30)
        self.assertNotIn('Authorization', request.headers)
        events = [json.loads(line) for line in ledger.read_text().splitlines()]
        self.assertEqual([r['event'] for r in events], ['request_started', 'response_headers', 'request_settled'])
        self.assertEqual(events[-1]['uncertain_body_bytes'], 0)

    def test_out_of_scope_url_refused_before_attempt(self):
        opener = Opener([]); ledger = self.root/'ledger.jsonl'
        with self.assertRaisesRegex(ValueError, 'exact registered'):
            d.head_once(d.PARENT+'.other', opener, ledger)
        self.assertEqual(opener.calls, []); self.assertFalse(ledger.exists())

    def test_redirect_status_refused_and_closed(self):
        response = Response(d.PARENT, status=302); opener = Opener([response])
        with self.assertRaisesRegex(ValueError, 'HTTP200'):
            d.head_once(d.PARENT, opener, self.root/'ledger.jsonl')
        self.assertTrue(response.closed); self.assertEqual(len(opener.calls), 1)
        self.assertIsNone(d.NoRedirect().redirect_request(None, None, 302, '', {}, d.PARENT+'.idx'))

    def test_changed_response_url_refused(self):
        response = Response(d.PARENT+'.idx')
        with self.assertRaisesRegex(ValueError, 'URL changed'):
            d.head_once(d.PARENT, Opener([response]), self.root/'ledger.jsonl')
        self.assertTrue(response.closed)

    def test_invalid_length_fails_without_read(self):
        for number, size in enumerate(('0', '-1', 'bad')):
            response = Response(d.PARENT, size=size)
            with self.assertRaises(ValueError):
                d.head_once(d.PARENT, Opener([response]), self.root/f'ledger{number}.jsonl')
            self.assertTrue(response.closed)

    def test_http_error_closed_and_not_retried(self):
        body = io.BytesIO(b'error body must remain unread')
        error = HTTPError(d.PARENT, 404, 'missing', {}, body)
        opener = Opener([error]); ledger = self.root/'ledger.jsonl'
        with self.assertRaises(HTTPError):
            d.head_once(d.PARENT, opener, ledger)
        self.assertEqual(len(opener.calls), 1)
        self.assertTrue(body.closed)
        self.assertEqual(json.loads(ledger.read_text().splitlines()[-1])['body_bytes_charged'], 0)

    def test_two_attempts_inherit_counters_and_rerun_is_refused(self):
        base = self.fixture(); opener = Opener([Response(u) for u in d.URLS])
        with patch.object(d, 'evidence', return_value=base), patch.object(d, 'free_guard'):
            result = d.execute(self.root, opener)
            self.assertEqual(result['status'], 'complete'); self.assertEqual(result['wire_attempts'], 2)
            self.assertEqual(result['combined_request_attempts'], 57327)
            self.assertEqual(result['combined_source_body_bytes'], 299473744)
            self.assertTrue(result['protected_unchanged'])
            self.assertFalse(result['collector_resumption']); self.assertFalse(result['source_adoption'])
            with self.assertRaises(FileExistsError):
                d.execute(self.root, opener)
        self.assertEqual(len(opener.calls), 2)

    def test_failure_stops_before_second_attempt(self):
        base = self.fixture(); opener = Opener([TimeoutError('bounded timeout')])
        with patch.object(d, 'evidence', return_value=base), patch.object(d, 'free_guard'):
            result = d.execute(self.root, opener)
        self.assertEqual(result['status'], 'failed'); self.assertEqual(result['wire_attempts'], 1)
        self.assertEqual(result['combined_request_attempts'], 57326)
        self.assertEqual(len(opener.calls), 1)

    def test_changed_original_evidence_refused_before_wire(self):
        base = self.fixture(); Path(base['protected'][0]['path']).write_text('changed')
        opener = Opener([])
        with self.assertRaisesRegex(ValueError, 'evidence changed'):
            d.execute(self.root, opener)
        self.assertEqual(opener.calls, [])

    def test_altered_authorization_refused(self):
        self.fixture(); p = self.root/'authorization.json'; value = json.loads(p.read_text())
        value['maximum_wire_attempts'] = 3; p.write_bytes(d.canonical(value))
        opener = Opener([])
        with self.assertRaisesRegex(ValueError, 'authorization differs'):
            d.execute(self.root, opener)
        self.assertEqual(opener.calls, [])

    def test_storage_guard_blocks_before_network(self):
        base = self.fixture(); opener = Opener([])
        with patch.object(d, 'evidence', return_value=base), patch.object(d, 'free_guard', side_effect=ValueError('reserve')):
            with self.assertRaisesRegex(ValueError, 'reserve'):
                d.execute(self.root, opener)
        self.assertEqual(opener.calls, []); self.assertFalse((self.root/'requests.jsonl').exists())


if __name__ == '__main__':
    unittest.main()
