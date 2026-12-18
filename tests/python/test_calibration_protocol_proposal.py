import copy
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import prepare_calibration_protocol_proposal as protocol


class ProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.proposal=protocol.build(ROOT)

    def test_reuses_source_scope_and_completed_bounded_review(self):
        p=self.proposal
        self.assertTrue(p['source_adopted'])
        self.assertEqual(len(p['origin_register']),51)
        self.assertEqual(sum(x['primary_input_eligible'] for x in p['origin_register']),47)
        self.assertEqual(p['screening_origins'],protocol.SCREEN)
        self.assertEqual(p['budget']['p0_gaussian_screen_upper'],18)
        self.assertEqual(p['budget']['accepted_20_origin_assessment'],900)
        self.assertFalse(p['finalist_allocation']['four_way_structure_by_profile_cross_product_authorized'])

    def test_cannot_promote_fitting_or_prior_examples(self):
        for k in protocol.FALSE:
            p=copy.deepcopy(self.proposal);p[k]=True
            with self.assertRaises(ValueError):protocol.validate(p)
        for k in ('production_parameters','component_review_is_full_forecast_qualification'):
            p=copy.deepcopy(self.proposal);p['priors'][k]=True
            with self.assertRaises(ValueError):protocol.validate(p)

    def test_cannot_claim_missing_p1_or_wrong_reach_emos_is_ready(self):
        p=copy.deepcopy(self.proposal);p['features']['P1']['available']=True
        with self.assertRaises(ValueError):protocol.validate(p)
        p=copy.deepcopy(self.proposal);p['baseline_dependencies']['new_study_emos_ready']=True
        with self.assertRaises(ValueError):protocol.validate(p)

    def test_cannot_change_origin_or_budget_silently(self):
        p=copy.deepcopy(self.proposal);p['screening_origins'][0]='2022-01-18'
        with self.assertRaises(ValueError):protocol.validate(p)
        p=copy.deepcopy(self.proposal);p['budget']['queued_jobs']=1
        with self.assertRaises(ValueError):protocol.validate(p)


if __name__=='__main__':unittest.main()
