import importlib.util
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('expanded_scope', Path(__file__).resolve().parents[2]/'scripts/prepare_gefs_expanded_scope.py')
m = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(m)

ORIGINS = ['2021-01-23', '2021-02-07', '2021-02-22', '2021-03-09', '2021-03-24', '2021-04-08', '2021-04-23', '2021-05-08', '2021-05-23', '2021-06-07', '2021-06-22', '2021-07-07', '2021-07-22', '2021-08-06', '2021-08-21', '2021-09-05', '2021-09-20', '2021-10-05', '2021-10-20', '2021-11-04', '2021-11-12', '2021-11-19', '2021-12-04', '2021-12-19', '2021-12-21', '2022-01-03', '2022-01-18', '2022-02-02', '2022-02-17', '2022-03-04', '2022-03-19', '2022-04-03', '2022-04-18', '2022-05-03', '2022-05-11', '2022-05-18', '2022-06-02', '2022-06-17', '2022-07-02', '2022-07-17', '2022-08-01', '2022-08-16', '2022-08-31', '2022-09-15', '2022-09-30', '2022-10-15', '2022-10-30', '2022-11-14', '2022-11-29', '2022-12-14', '2022-12-25']

def future():
    rows = []
    for origin in ORIGINS:
        issue = (date.fromisoformat(origin)-timedelta(days=1)).isoformat()
        for role in ('provider_mean', 'control'):
            for lead in range(54, 721, 6):
                t = m.source_task(issue, role, lead)
                rows.append(dict(issue=issue, role=role, lead=lead, key=t['source_key'], url=t['url'], origin=origin))
    return rows

def encoded(rows):
    return b''.join((json.dumps(row)+'\n').encode() for row in rows)

class CalendarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks, cls.sets, cls.days = m.calendar(ORIGINS, future())

    def test_exact_union_and_residual(self):
        self.assertEqual(len(self.tasks), 17592)
        self.assertEqual(len(self.sets['residual']), 5208)
        self.assertEqual(len(self.days), 651)
        self.assertEqual((self.days[0], self.days[-1]), ('2021-01-25', '2022-12-25'))
        self.assertFalse(self.sets['current'] & self.sets['future'])

    def test_physical_day_keys_independent_count(self):
        # Every future issue supplies28days; history821days includes50ofthese.
        daily = set()
        for origin in ORIGINS:
            issue = date.fromisoformat(origin)-timedelta(days=1)
            daily.update((issue.isoformat(), (issue+timedelta(days=k)).isoformat()) for k in range(2, 30))
        start = date(2020, 9, 26)
        daily.update(((start+timedelta(days=n-2)).isoformat(), (start+timedelta(days=n)).isoformat()) for n in range(821))
        self.assertEqual(len(daily), 2199)

    def test_month_partition_and_pilot_complement(self):
        rows = m.make_rows(self.tasks, self.sets['residual'], Counter(), {})
        groups = m.month_groups(rows)
        self.assertEqual(len(groups), 24)
        self.assertEqual(sum(g['parents'] for g in groups), 5208)
        self.assertLessEqual(max(len(g['days']) for g in groups), 29)
        pilot = ['2021-01-25', '2021-01-26', '2021-07-01', '2022-12-25']
        complement = m.month_groups(rows, pilot)
        self.assertEqual(sum(g['parents'] for g in complement), 5176)
        self.assertEqual(sum(g['requests'] for g in complement), 10352)
        self.assertEqual(sum(len(r['needed_requests']) for r in rows), 10416)

    def test_missing_future_rejected(self):
        with self.assertRaises(m.Hold): m.calendar(ORIGINS, future()[:-1])

    def test_wrong_future_issue_rejected(self):
        rows = future(); rows[0]['issue'] = '2021-01-21'
        with self.assertRaises(m.Hold): m.calendar(ORIGINS, rows)

    def test_duplicate_origins_rejected(self):
        with self.assertRaises(m.Hold): m.calendar(ORIGINS[:-1]+[ORIGINS[-2]], future())

    def test_roles_and_leads_enforced(self):
        for role, lead in [('ensemble31', 54), ('control', 53), ('control', 726)]:
            with self.assertRaises(m.Hold): m.source_task('2021-01-23', role, lead)

class LedgerTests(unittest.TestCase):
    def metadata(self):
        return [dict(event='metadata_request', request_id='1', method='HEAD', url='u'),
                dict(event='metadata_header_charge', request_id='1', observed_bytes=100, uncertain_bytes=0),
                dict(event='metadata_response', request_id='1', status=200),
                dict(event='metadata_settled', request_id='1')]

    def native(self):
        return [dict(event='request', field_id='a', method='GET', start=10, end=19, url='u'),
                dict(event='headers', field_id='a', status=206, headers={'Content-Range': 'bytes 10-19/50', 'Content-Length': '10'}),
                dict(event='complete', field_id='a', body_bytes=10)]

    def test_metadata_closed_exact_key(self):
        counts, states = m.metadata_ledger(encoded(self.metadata()))
        self.assertEqual(counts, {m.exact('HEAD', 'u'): 1})
        self.assertTrue(states[m.exact('HEAD', 'u')]['settled'])

    def test_metadata_pending_refused(self):
        with self.assertRaises(m.Hold): m.metadata_ledger(encoded(self.metadata()[:-1]))

    def test_metadata_uncertain_refused(self):
        rows = self.metadata(); rows[1]['uncertain_bytes'] = 1
        with self.assertRaises(m.Hold): m.metadata_ledger(encoded(rows))

    def test_metadata_non200_preserved(self):
        rows = self.metadata(); rows[2]['status'] = 503
        _, states = m.metadata_ledger(encoded(rows))
        self.assertEqual(states[m.exact('HEAD', 'u')]['status'], 503)

    def test_metadata_duplicate_id_refused(self):
        with self.assertRaises(m.Hold): m.metadata_ledger(encoded(self.metadata()+self.metadata()))

    def test_native_new_range_schema_never_parent_get(self):
        counts, states = m.native_ledger(encoded(self.native()))
        self.assertEqual(counts, {m.exact('GET', 'u', 10, 19): 1})
        self.assertNotIn(m.exact('GET', 'u'), counts)
        self.assertTrue(states[m.exact('GET', 'u', 10, 19)]['settled'])

    def test_native_wrong_response_range_refused(self):
        rows = self.native(); rows[1]['headers']['Content-Range'] = 'bytes 11-20/50'
        with self.assertRaises(m.Hold): m.native_ledger(encoded(rows))

    def test_native_wrong_body_refused(self):
        rows = self.native(); rows[2]['body_bytes'] = 9
        with self.assertRaises(m.Hold): m.native_ledger(encoded(rows))

    def test_native_pending_refused(self):
        with self.assertRaises(m.Hold): m.native_ledger(encoded(self.native()[:-1]))

    def test_native_200_refused(self):
        rows = self.native(); rows[1]['status'] = 200
        with self.assertRaises(m.Hold): m.native_ledger(encoded(rows))

    def test_truncated_ledger_refused(self):
        with self.assertRaises(m.Hold): m.native_ledger(encoded(self.native()).rstrip(b'\n'))

class PartitionAndIdentityTests(unittest.TestCase):
    def task(self):
        task = m.source_task('2021-01-23', 'control', 54)
        task['historical_targets'] = ['2021-01-25']
        return task

    def test_parent_reuse_omits_head(self):
        task = self.task(); url = task['url']
        rows = m.make_rows({url: task}, {url}, Counter(), {}, parents={url: {'identity': 'bound', 'parent': 'generation'}})
        self.assertEqual([q['method'] for q in rows[0]['needed_requests']], ['GET'])

    def test_index_without_generation_refused(self):
        task = self.task(); url = task['url']
        with self.assertRaises(m.Hold): m.make_rows({url: task}, {url}, Counter(), {}, indexes={url: 'idx'})

    def test_prior_failed_or_unknown_never_first_attempt(self):
        task = self.task(); url = task['url']; key = m.exact('HEAD', url)
        row = m.make_rows({url: task}, {url}, Counter({key: 2}), {})[0]
        self.assertTrue(row['needed_requests'][0]['recovery_review_required'])
        self.assertFalse(row['needed_requests'][0]['request_is_first_attempt'])
        self.assertFalse(row['needed_requests'][0]['prior_states'][0]['settled'])

    def test_native_ancestry_retained_without_offsets_in_index(self):
        task = self.task(); url = task['url']
        row = m.make_rows({url: task}, {url}, Counter({m.exact('GET', url, 100, 199): 1}), {})[0]
        self.assertEqual(row['native_exact_attempts'][0]['attempts'], 1)
        self.assertIsNone(row['native_selected_bytes'])
        self.assertIsNone(row['native_missing_bytes'])

    def test_exact_cache_url_hash_and_old_receipt_hash_distinct(self):
        task = self.task()
        paths = m.cache_locations({'root': '/tmp/cache', 'layout': 'url_sha256'}, task)
        self.assertIn('/responses/', str(paths[0]))
        self.assertNotEqual(paths[0].stem, paths[0].parent.parent.name)

    def test_cache_candidate_preserved_and_rejected_by_caller(self):
        task = self.task(); row = {'task': task}
        with tempfile.TemporaryDirectory() as directory:
            entry = {'root': directory, 'layout': 'flat'}
            p = m.cache_locations(entry, task)[0]; p.parent.mkdir(); p.write_text('{}')
            present, proof = m.probe_caches([row], [entry])
            self.assertEqual(proof['parents_with_unqualified_candidates'], 1)
            self.assertEqual(present[task['url']][0]['bytes'], 2)

    def test_duplicate_json_keys_refused(self):
        with self.assertRaises(m.Hold): m.strict('{"a":1,"a":2}')

    def test_identity_change_refused_and_output_immutable(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)/'out.json'; ref = m.immutable(p, {'a': 1})
            with self.assertRaises(FileExistsError): m.immutable(p, {'a': 2})
            p.write_text('{}')
            with self.assertRaises(m.Hold): m.checked(ref)

if __name__ == '__main__': unittest.main()
