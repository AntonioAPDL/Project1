"""Evidence-scope and finite handoff regressions; no network or model fitting."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2]/'scripts/prepare_source_qualification_handoff.py'
spec = importlib.util.spec_from_file_location('source_handoff_under_test', SCRIPT)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class CohortScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.editions = m.checked(m.PARENT_REFS['editions'])
        cls.candidate = m.checked(m.PARENT_REFS['candidate'])

    def test_grouping_preserves_every_requirement_and_origin_role(self):
        result = m.cohort_matrix(self.editions)
        expected = {(r['source'], r['origin'], c) for r in self.editions['source_by_origin'] for c in m.CRITERIA}
        observed = [(g['source'], origin, g['criterion']) for g in result['cohorts'] for origin in g['origins']]
        self.assertEqual(len(observed), 408)
        self.assertEqual(set(observed), expected)
        self.assertLess(result['shared_closing_groups'], 408)
        self.assertEqual(result['origin_roles'], self.editions['origin_roles'])
        self.assertFalse(result['source_adopted'])

    def test_history_cohort_is_not_split_by_operational_minor_version(self):
        result = m.cohort_matrix(self.editions)
        groups = [g for g in result['cohorts'] if g['source'] == 'glofas_discharge'
                  and g['criterion'] == 'historical_numerical_edition']
        components = {r['historical_component'] for r in self.editions['source_by_origin'] if r['source'] == 'glofas_discharge'}
        self.assertEqual({g['component'] for g in groups}, components)
        self.assertEqual(sum(len(g['origins']) for g in groups), 51)

    def test_release_day_uncertainty_survives_grouping(self):
        result = m.cohort_matrix(self.editions)
        groups = [g for g in result['cohorts'] if g['source'] == 'glofas_discharge'
                  and '2022-12-14' in g['origins']]
        self.assertEqual(len(groups), 4)
        self.assertTrue(all(g['status'] == 'UNKNOWN' for g in groups))

    def test_relabelled_origin_refused(self):
        data = copy.deepcopy(self.editions)
        data['origin_roles']['2021-01-23'] = 'assessment'
        with self.assertRaisesRegex(ValueError, 'origins/roles'):
            m.cohort_matrix(data)

    def test_duplicate_source_row_refused(self):
        data = copy.deepcopy(self.editions)
        data['source_by_origin'][-1] = data['source_by_origin'][0]
        with self.assertRaisesRegex(ValueError, 'Missing/duplicate'):
            m.cohort_matrix(data)

    def test_numerical_match_cannot_promote_publication(self):
        data = copy.deepcopy(self.editions)
        data['source_by_origin'][0]['forecast_original_publication_by_cutoff'] = 'PASS'
        with self.assertRaisesRegex(ValueError, 'separate scoped review'):
            m.cohort_matrix(data)

    def test_cutoff_cannot_be_shifted(self):
        data = copy.deepcopy(self.editions)
        data['source_by_origin'][0]['information_cutoff_utc'] = '2021-01-24T00:00:00Z'
        with self.assertRaisesRegex(ValueError, 'Deadline'):
            m.cohort_matrix(data)

    def test_cfs_sample_does_not_certify_edition(self):
        data = copy.deepcopy(self.editions)
        data['CFS']['cells'][0]['numerical_edition'] = 'PASS'
        with self.assertRaisesRegex(ValueError, 'samples cannot'):
            m.cohort_matrix(data)

    def test_carry_in_is_explicit_precipitation_only(self):
        result = m.cohort_matrix(self.editions)
        carry = result['CFS_carry_in']
        self.assertEqual((carry['start'], carry['end'], carry['days'], carry['variable']),
                         ('1992-12-04', '1992-12-31', 28, 'PRATE_ONLY'))
        self.assertEqual(carry['numerical_edition'], 'UNKNOWN')

    def test_all_origins_visible_without_invented_complete_bundles(self):
        result = m.origin_readiness(m.cohort_matrix(self.editions), self.candidate)
        self.assertEqual(len(result['rows']), 51)
        self.assertEqual(result['source_pairs'], 459)
        self.assertEqual(result['accepted_origins'], 0)
        self.assertTrue(all(len(r['source_status']) == 9 for r in result['rows']))
        self.assertTrue(all(set(r['source_status'].values()) == {'HOLD_NO_ACCEPTED_SOURCE_RELEASE'} for r in result['rows']))


class MetadataTimingTests(unittest.TestCase):
    def test_shared_resource_profile_counts_both_roots_without_mutating_authority(self):
        auth=dict(additional_retention_roots=[str(m.COMMON)], additional_ancillary_roots=[str(m.COMMON)])
        original=copy.deepcopy(auth)
        profile=m.resource_profile(auth)
        second=str(m.COMMON.parent/'common_input_qualification_20261209_r01')
        self.assertIn(second,profile['additional_retention_roots'])
        self.assertIn(second,profile['additional_ancillary_roots'])
        self.assertEqual(auth,original)

    def action(self, **updates):
        args = dict(now='2026-12-11T04:00:00Z', deadline='2026-12-11T03:46:06Z',
            future_settled=True, older_settled=True, terminal_accepted=True,
            metadata_phase='waiting_for_existing_downloads_and_terminal_audit', metadata_attempts=0)
        args.update(updates)
        return m.metadata_transition(**args)

    def test_existing_wait_is_preserved(self):
        self.assertEqual(self.action(now='2026-12-10T08:00:00Z'),
                         'PRESERVE_EXISTING_WATCHER_AND_WAIT_WITHIN_ITS_BOUND')

    def test_expired_wait_does_not_restart_unsettled_parent(self):
        self.assertIn('WITHOUT_NEW_REQUESTS', self.action(older_settled=False))

    def test_no_terminal_pass_no_new_packet(self):
        self.assertIn('AUDIT_NOT_ACCEPTED', self.action(terminal_accepted=False))

    def test_failed_inventory_is_not_successful_settlement(self):
        self.assertIn('FAILED_OR_INCOMPLETE', self.action(older_inventory_usable=False))

    def test_zero_spend_follow_on_is_proposal_only(self):
        action = self.action()
        self.assertIn('NO_AUTOMATIC_EXECUTION_OR_ALLOWANCE_RESET', action)

    def test_partial_spend_cannot_be_reset(self):
        self.assertIn('AUDIT_SPENT_HISTORY', self.action(metadata_attempts=1))

    def test_completed_metadata_needs_scope_review(self):
        self.assertEqual(self.action(metadata_phase='complete'), 'REVIEW_ACTUAL_METADATA_RESULT_AND_SCOPE')

    def test_naive_timestamp_refused(self):
        with self.assertRaisesRegex(ValueError, 'Timezone'):
            self.action(now='2026-12-11T04:00:00')


class AtomicCompletionTests(unittest.TestCase):
    def completion(self):
        return dict(kind='gefs_mean_terminal_audit_completion',status='HOLD',
            network_requests=0,model_fits_started=0,source_adopted=False,fitting_authorized=False,
            finished_utc='2026-12-11T03:46:00Z')

    def test_terminal_maximum_kept_without_atomic_completion(self):
        self.assertEqual(m.terminal_reserve_for_state(None,False,0),16*1024**2)

    def test_live_owner_keeps_its_remaining_authority(self):
        self.assertEqual(m.terminal_reserve_for_state(self.completion(),True,1024),16*1024**2)

    def test_measured_stopped_hold_releases_unused_output_not_source_eligibility(self):
        self.assertEqual(m.terminal_reserve_for_state(self.completion(),False,1024),0)
        self.assertEqual(self.completion()['status'],'HOLD')

    def test_overbound_output_cannot_release_reserve(self):
        self.assertEqual(m.terminal_reserve_for_state(self.completion(),False,16*1024**2+1),16*1024**2)

    def test_unqualified_completion_keeps_reservation(self):
        value=self.completion();value['model_fits_started']=1
        self.assertEqual(m.terminal_reserve_for_state(value,False,1024),16*1024**2)

    def test_draft_cannot_release_allowance(self):
        value=self.completion();value['status']='DRAFT'
        self.assertEqual(m.terminal_reserve_for_state(value,False,1024),16*1024**2)

    def test_draft_assessment_cannot_stand_for_completion(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p/'assessment.json').write_text(json.dumps({'status':'PASS','numerical_terminal_accepted':True}))
            self.assertIsNone(m.terminal_receipt(p))

    def test_hash_bound_completion_accepted_and_mutation_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            assessment = p/'assessment.json'
            assessment.write_text(json.dumps({'status':'PASS','numerical_terminal_accepted':True}))
            value = dict(kind='gefs_mean_terminal_audit_completion', status='PASS', numerical_terminal_accepted=True,
                assessment=m.identity(assessment), network_requests=0, model_fits_started=0, source_adopted=False,
                fitting_authorized=False)
            (p/'completion.json').write_text(json.dumps(value))
            self.assertIsNotNone(m.terminal_receipt(p))
            assessment.write_text('{}')
            with self.assertRaisesRegex(ValueError, 'changed'):
                m.terminal_receipt(p)

    def test_hold_completion_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p/'completion.json').write_text(json.dumps({'kind':'gefs_mean_terminal_audit_completion',
                'status':'HOLD','numerical_terminal_accepted':False}))
            self.assertIsNone(m.terminal_receipt(p))


if __name__ == '__main__':
    unittest.main()
