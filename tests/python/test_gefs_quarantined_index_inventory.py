"""Offline actual-budget and partial-state tests; every HTTP path is mocked."""
from contextlib import nullcontext
from datetime import date, timedelta
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

SCRIPTS = Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0, str(SCRIPTS))
import gefs_quarantined_index_inventory as n


class QuarantinedIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        n.install_runner(SCRIPTS/'qualify_gefs_transport_recovery.py')
        import prepare_gefs_remaining_origins
        cls.module = prepare_gefs_remaining_origins
        cls.extra = {'attempts': 5, 'charged': 10076160, 'observed': 10076160, 'uncertain': 0}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def budget(self, *, interrupted=False, source_cap=40000000000, attempt_cap=1041600):
        limits = {'source_body_bytes': source_cap, 'index_body_bytes': 1100000000,
            'retained_bytes': 40*1024**3, 'workers': 1, 'maximum_attempts_per_request': 2,
            'maximum_total_attempts': attempt_cap, 'minimum_free_bytes': 30*1024**3}
        path = self.root/'requests.jsonl'
        if not path.exists():
            events = [
                {'event': 'request', 'request_id': 'original', 'url': n.URL+'.idx',
                 'byte_start': None, 'byte_end': None, 'reserved_bytes': 10},
                {'event': 'body_charge', 'request_id': 'original', 'read_bytes': 4}]
            if not interrupted:
                events.append({'event': 'request_complete', 'request_id': 'original'})
            path.write_text(''.join(json.dumps(x)+'\n' for x in events))
        storage = self.module.Storage(self.root, limits)
        return self.module.Budget(self.root, limits, storage, 'indices', 64)

    def test_real_frozen_budget_seed_once_preserves_index_and_window_counts(self):
        budget = self.budget(); prefix = n.r.identity(self.root/'requests.jsonl')
        n.seed_external(budget, self.extra)
        self.assertEqual((budget.request_attempts, budget.bytes, budget.observed_bytes), (6, 10076164, 10076164))
        self.assertEqual(budget.index_bytes, 4); self.assertEqual(budget.new_requests, 0)
        self.assertEqual(budget.attempts[budget.key(n.URL+'.idx')], 1)
        with self.assertRaisesRegex(ValueError, 'already seeded'):
            n.seed_external(budget, self.extra)
        self.assertEqual(n.r.identity(self.root/'requests.jsonl'), prefix)

    def test_new_process_restore_does_not_reset_or_double_count_external(self):
        one = n.seed_external(self.budget(), self.extra)
        two = n.seed_external(self.budget(), self.extra)
        self.assertEqual(n.r.counters(one), n.r.counters(two))

    def test_interrupted_restore_settles_then_adds_external_exactly_once(self):
        one = n.seed_external(self.budget(interrupted=True), self.extra)
        self.assertEqual((one.bytes, one.observed_bytes, one.uncertain_bytes, one.index_bytes),
                         (10076170, 10076164, 6, 10))
        after = n.r.identity(self.root/'requests.jsonl')
        two = n.seed_external(self.budget(), self.extra)
        self.assertEqual(n.r.counters(one), n.r.counters(two))
        self.assertEqual(n.r.identity(self.root/'requests.jsonl'), after)
        self.assertFalse(two.pending)

    def test_combined_body_cap_boundary_and_overflow_before_wire(self):
        budget = self.budget(source_cap=10076164); n.seed_external(budget, self.extra)
        with self.assertRaises(RuntimeError):
            budget.reserve(1)
        other = self.budget(source_cap=10076163)
        with self.assertRaisesRegex(ValueError, 'lifetime cap'):
            n.seed_external(other, self.extra)
        self.assertEqual(other.new_requests, 0)

    def test_combined_attempt_cap_boundary_and_overflow_before_wire(self):
        budget = self.budget(attempt_cap=6); n.seed_external(budget, self.extra)
        with self.assertRaisesRegex(ValueError, 'Total request'):
            budget.before_request(n.URL+'.idx')
        other = self.budget(attempt_cap=5)
        with self.assertRaisesRegex(ValueError, 'lifetime cap'):
            n.seed_external(other, self.extra)
        self.assertEqual(other.new_requests, 0)

    def test_original_ledger_prefix_allows_append_and_refuses_edit(self):
        path = self.root/'ledger'; path.write_text('original\n'); before = n.r.identity(path)
        with path.open('a') as f:
            f.write('new\n')
        n.protected(before, before)
        path.write_text('modified\nnew\n')
        with self.assertRaisesRegex(ValueError, 'prefix changed'):
            n.protected(before, before)

    def diagnostic_receipts(self):
        kinds = ['gefs_exact_parent_head_diagnostic', 'gefs_one_parent_acquisition_receipt',
                 'gefs_exact_google_mirror_metadata_receipt']
        records = []
        for index, (kind, count, charged) in enumerate(zip(kinds, (2, 1, 2), (0, 10076160, 0))):
            ledger = self.root/f'external{index}.jsonl'; events = []
            for number in range(count):
                events.extend([{'event': 'request_started'}, {'event': 'request_settled',
                    'body_bytes_charged': charged, 'body_bytes_observed': charged, 'uncertain_body_bytes': 0}])
            ledger.write_text(''.join(json.dumps(x)+'\n' for x in events))
            receipt = self.root/f'external{index}.json'
            receipt.write_text(json.dumps({'kind': kind, 'status': 'complete', 'protected_unchanged': True,
                'ledger': n.r.identity(ledger), 'wire_attempts': count, 'body_bytes_charged': charged,
                'body_bytes_observed': charged, 'uncertain_body_bytes': 0}))
            records.append(n.r.identity(receipt))
        return records

    def test_three_closed_receipts_produce_actual_five_attempt_offset(self):
        self.assertEqual(n.diagnostic_totals(self.diagnostic_receipts()), self.extra)

    def test_missing_mirror_receipt_refused(self):
        with self.assertRaisesRegex(ValueError, 'All three'):
            n.diagnostic_totals(self.diagnostic_receipts()[:2])

    def test_duplicate_receipt_kind_refused(self):
        records = self.diagnostic_receipts(); p = Path(records[2]['path']); value = json.loads(p.read_text())
        value['kind'] = 'gefs_exact_parent_head_diagnostic'; p.write_text(json.dumps(value)); records[2] = n.r.identity(p)
        with self.assertRaisesRegex(ValueError, 'kind counted twice'):
            n.diagnostic_totals(records)

    def test_unsettled_external_request_refused(self):
        records = self.diagnostic_receipts(); p = Path(records[2]['path']); value = json.loads(p.read_text())
        ledger = Path(value['ledger']['path']); lines = ledger.read_text().splitlines(); ledger.write_text('\n'.join(lines[:-1])+'\n')
        value['ledger'] = n.r.identity(ledger); p.write_text(json.dumps(value)); records[2] = n.r.identity(p)
        with self.assertRaisesRegex(ValueError, 'Unsettled'):
            n.diagnostic_totals(records)

    def test_real_exact_quarantine_rechecks_original_bounds(self):
        raw = self.index_fixture()
        inv = {'objects': {n.KEY: {'size': 10076160}}}
        (self.root/'native_audit.json').write_text(json.dumps({
            'original_public_index': {'sha256': self.module.legacy.sha256_bytes(raw)}}))
        with patch.object(n, 'DIAGNOSTIC', self.root):
            result = n.qualified_quarantine(self.module, n.QUARANTINE, raw, inv, {'quarantine_task': n.QUARANTINE})
            self.assertEqual(result['status'], 'quarantined'); self.assertFalse(result['selected_field_values_produced'])
            with self.assertRaisesRegex(ValueError, 'exact bound task'):
                n.qualified_quarantine(self.module, {**n.QUARANTINE, 'member': 16}, raw, inv,
                                       {'quarantine_task': n.QUARANTINE})
            with patch.object(self.module, 'index_record', side_effect=ValueError('different issue')):
                with self.assertRaisesRegex(ValueError, 'exact known bounds failure'):
                    n.qualified_quarantine(self.module, n.QUARANTINE, raw, inv, {'quarantine_task': n.QUARANTINE})

    def index_fixture(self):
        return ('1:11105331:d=2021100400:SOILW:0-0.1 m below ground:588 hour fcst:ENS=+15\n'
                '2:11199577:d=2021100400:WEASD:surface:588 hour fcst:ENS=+15\n'
                '3:12792160:d=2021100400:APCP:surface:582-588 hour acc fcst:ENS=+15\n'
                '4:12882538:d=2021100400:CSNOW:surface:582-588 hour ave fcst:ENS=+15\n').encode()

    def missing_cache_fixture(self):
        payload = self.root/'index.idx'; payload.write_text('original')
        record = n.r.identity(payload)
        audit = self.root/'native_audit.json'; audit.write_text(json.dumps({'original_public_index': record}))
        cache = self.root/'cache.json'; cache.write_text(json.dumps({'payload': record}))
        payload.unlink()
        return {'quarantine_index_cache': n.r.identity(cache), 'preserved_origin_plans': []}

    def test_missing_quarantine_payload_stops_before_any_payload_or_http_call(self):
        binding = self.missing_cache_fixture()
        payload = Mock(side_effect=AssertionError('HTTP must not be attempted'))
        origin = n.QUARANTINE['study_origin']; key = n.KEY
        module = SimpleNamespace(directories=lambda *args: self.root,
            old=SimpleNamespace(pilot_tasks=lambda *args: [n.QUARANTINE]),
            legacy=SimpleNamespace(HTTP_ROOT='https://noaa-gefs-pds.s3.amazonaws.com'), payload=payload)
        cfg = {'origins': [{'study_origin': origin}], '_inventories': {origin: {'objects': {key+'.idx': {}}}}}
        with patch.object(n, 'DIAGNOSTIC', self.root), patch.object(n, 'progress'):
            with self.assertRaises(ValueError):
                n.inventory(module, cfg, self.root, None, binding)
        payload.assert_not_called()

    def test_unknown_structural_error_is_fatal_and_not_quarantined(self):
        origin = '2021-10-20'; task = {**n.QUARANTINE, 'study_origin': origin,
            'object_url': n.URL.replace('gep15', 'gep16'), 'member': 16}
        key = task['object_url'].split('amazonaws.com/')[1]
        raw = self.index_fixture()
        module = SimpleNamespace(directories=lambda *args: self.root,
            old=SimpleNamespace(pilot_tasks=lambda *args: [task]), legacy=self.module.legacy,
            daily=self.module.daily, payload=lambda *args: (raw, {}),
            index_record=Mock(side_effect=ValueError(n.BOUND_ERROR)))
        cfg = {'origins': [{'study_origin': origin}], '_inventories': {origin: {
            'objects': {key: {'size': 100}, key+'.idx': {}}}}}
        with patch.object(n, 'progress'), patch.object(n, 'write') as output:
            with self.assertRaisesRegex(ValueError, n.BOUND_ERROR):
                n.inventory(module, cfg, self.root, None, {'preserved_origin_plans': []})
        self.assertFalse(output.call_args[0][2]['auto_quarantined'])

    def test_native_and_replay_dispatch_are_hard_refused(self):
        for phase in ('native', 'replay', 'arbitrary'):
            with self.assertRaisesRegex(ValueError, 'unconditionally forbidden'):
                n.child_command(self.root, phase)
        command = n.child_command(self.root, 'indices')
        self.assertIn('--controller-child', command)
        self.assertNotIn('native', command); self.assertNotIn('replay', command)

    def test_partial_artifact_cannot_pass_unchanged_native_preflight(self):
        (self.root/'index_release.json').write_text(json.dumps({'kind': 'gefs_index_inventory_with_quarantine',
            'status': 'inventory_complete_with_quarantine'}))
        with self.assertRaisesRegex(ValueError, 'complete matching frozen index'):
            self.module.preflight_native({}, self.root)

    def test_controller_runs_one_index_child_and_marks_partial_final_state(self):
        (self.root/'source_binding.json').write_text('{}\n')
        calls = []
        child = SimpleNamespace(pid=999999, wait=lambda **kwargs: 0)
        def popen(command, **kwargs):
            calls.append(command); return child
        old_phases = n.r.PHASES
        with patch.object(n, 'verify_binding', return_value={}), patch.object(n, 'qualification_prerequisites'), \
             patch.object(n, 'previous_inactive'), patch.object(n.r, 'exclusive', return_value=nullcontext()):
            with n.index_only_controller_scope(self.root):
                self.assertEqual(n.r.PHASES, ('indices',))
                self.assertEqual(n.r.run_controller(self.root, popen=popen), 0)
        self.assertEqual(n.r.PHASES, old_phases); self.assertEqual(len(calls), 1)
        result = json.loads((self.root/'controller_final_receipt.json').read_text())
        self.assertEqual(result['kind'], 'gefs_partial_index_controller')
        self.assertEqual(result['status'], 'inventory_complete_with_quarantine')
        self.assertFalse(result['native_authorized']); self.assertFalse(result['complete_index_release_authorized'])
        self.assertEqual(result['completed_phases'], ['indices'])

    def test_wire_authorization_is_required_and_native_permission_refused(self):
        with self.assertRaises(FileNotFoundError):
            n.verify_wire_authorization(self.root, 'qualification')
        (self.root/'sources').mkdir(); source = self.root/'sources'/Path(n.__file__).name; source.write_text('source')
        binding = self.root/'source_binding.json'; binding.write_text('{}\n')
        auth = {'kind': 'gefs_partial_index_execution_authorization', 'root_review_approved': True,
            'mode': 'qualification', 'source_binding': n.r.identity(binding), 'source': n.r.identity(source),
            'maximum_new_requests': 64, 'native_authorized': True}
        (self.root/'qualification_authorization.json').write_text(json.dumps(auth))
        with self.assertRaisesRegex(ValueError, 'Index-only request authorization differs'):
            n.verify_wire_authorization(self.root, 'qualification')

    def test_full_synthetic_partial_calendar_has_exact_counts_and_no_complete_release(self):
        # Exercise the real orchestration over 50*3472 task dictionaries. Only
        # tiny identity files are written; native and network work are forbidden.
        origins = [(date(2021, 2, 7)+timedelta(days=15*i)).isoformat() for i in range(50)]
        tasks, existing, preserved, items, inventories = {}, {}, [], [], {}
        for number, origin in enumerate(origins):
            issue = (date.fromisoformat(origin)-timedelta(days=1)).isoformat()
            values = [{'study_origin': origin, 'weather_issue_date': issue, 'member': member,
                'lead_hours': lead, 'object_url': self.module.legacy.object_url(issue, member, lead)}
                for member in range(31) for lead in range(54, 721, 6)]
            tasks[origin] = values
            item = {'study_origin': origin, 'inventory': {'synthetic': origin}}; items.append(item)
            objects = {}
            for task in values:
                key = task['object_url'].removeprefix(self.module.legacy.HTTP_ROOT+'/')
                objects[key] = {'size': 20000000}; objects[key+'.idx'] = {'size': 5}
            inventories[origin] = {'objects': objects}
            if number < 16:
                directory = self.root/('origin='+origin); directory.mkdir()
                path = directory/'index_plan.json'; path.write_text('immutable synthetic identity '+origin)
                preserved.append(n.r.identity(path))
                existing[str(path)] = {'kind': 'gefs_origin_frozen_index_plan', 'study_origin': origin,
                    'inventory': item['inventory'], 'tasks': [{'task': task} for task in values]}
        recorded, payloads = [], []
        def directory(root, origin):
            path = self.root/('origin='+origin); path.mkdir(exist_ok=True); return path
        def output(path, value):
            recorded.append((Path(path), value))
            Path(path).write_text(value['kind'])
        def payload(url, *args):
            payloads.append(url); return b'index', {}
        module = SimpleNamespace(directories=directory, legacy=self.module.legacy,
            old=SimpleNamespace(pilot_tasks=lambda origin: tasks[origin]), payload=payload,
            index_record=lambda task, *args: {'task': task, 'selected_native_bytes': 2},
            native=Mock(side_effect=AssertionError('No native phase')), indices=Mock(side_effect=AssertionError('No old release')))
        budget = SimpleNamespace(storage=SimpleNamespace(json=output))
        blocked = {'task': n.QUARANTINE, 'status': 'quarantined'}
        original_read = n.read
        def read_plan(path):
            return existing[str(path)] if str(path) in existing else original_read(path)
        with patch.object(n, 'read', side_effect=read_plan), patch.object(n, 'progress'), \
             patch.object(n, 'quarantine_cache_ready') as cache_ready, \
             patch.object(n, 'qualified_quarantine', return_value=blocked) as quarantine, \
             patch.object(n, 'write', side_effect=lambda root, path, value, **kwargs: output(path, value)):
            result = n.inventory(module, {'origins': items, '_inventories': inventories}, self.root, budget,
                                 {'preserved_origin_plans': preserved})
        self.assertEqual((result['visited_tasks'], result['qualified_tasks'], result['quarantined_tasks'],
            result['complete_origins'], result['reused_bound_complete_origins']), (173600, 173599, 1, 49, 16))
        partial = [value for _, value in recorded if value['kind'] == 'gefs_origin_partial_index_plan']
        self.assertEqual(len(partial), 1); self.assertEqual(len(partial[0]['tasks']), 3471)
        self.assertEqual(partial[0]['quarantined_tasks'], [blocked]); self.assertFalse(partial[0]['complete'])
        self.assertEqual(sum(x['complete'] for x in result['origins']), 49)
        self.assertEqual(len(payloads), 34*3472); cache_ready.assert_called_once(); quarantine.assert_called_once()
        self.assertFalse(any(path.name == 'index_release.json' for path, _ in recorded))
        self.assertFalse(result['native_authorized']); self.assertFalse(result['complete_index_release_authorized'])
        module.native.assert_not_called(); module.indices.assert_not_called()


if __name__ == '__main__':
    unittest.main()
