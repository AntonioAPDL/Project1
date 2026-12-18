import copy
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import prepare_calibration_decision_packet as packet


class PacketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Small metadata only; no source arrays, verification values or solver.
        cls.proposal=packet.build(ROOT)

    def test_calendar_exclusions_and_compute_counts(self):
        summary=self.proposal['calendar_summary']
        self.assertEqual(summary['catalogue_role_counts'],packet.ROLES)
        self.assertEqual(summary['proposed_primary_role_counts'],
                         dict(calibration=21,separation=2,assessment=20,illustration=4))
        self.assertEqual(summary['calibration_season_counts'],dict(wet=9,dry=12))
        self.assertEqual(summary['assessment_constituents_proposed_primary'],900)
        self.assertEqual(summary['calibration_target_occurrences'],588)
        self.assertEqual(summary['calibration_distinct_target_dates'],328)
        self.assertEqual(summary['proposed_assessment_season_counts'],dict(wet=7,dry=13))
        self.assertEqual(len(summary['proposed_30_day_assessment_origins']),11)
        self.assertEqual(summary['proposed_30_day_assessment_constituents'],495)

    def test_cannot_promote_proposal_or_drop_origins_silently(self):
        for flag in packet.FALSE_FLAGS:
            x=copy.deepcopy(self.proposal);x[flag]=True
            with self.assertRaises(ValueError):packet.validate(x)
        for key,value in [('executable',True),('approved_decisions',['source_adopted'])]:
            x=copy.deepcopy(self.proposal);x[key]=value
            with self.assertRaises(ValueError):packet.validate(x)
        x=copy.deepcopy(self.proposal);x['origins'][0]['role']='assessment'
        with self.assertRaises(ValueError):packet.validate(x)
        x=copy.deepcopy(self.proposal);x['origins'].pop()
        with self.assertRaises(ValueError):packet.validate(x)

    def test_cannot_invent_overlap_or_change_budget(self):
        for field in ('concurrent_overlap_present','bias_mapping_estimated'):
            x=copy.deepcopy(self.proposal);x['weather_transition'][field]=True
            with self.assertRaises(ValueError):packet.validate(x)
        x=copy.deepcopy(self.proposal);x['calendar_summary']['assessment_constituents_proposed_primary']=1035
        with self.assertRaises(ValueError):packet.validate(x)
        self.assertFalse(self.proposal['first_batch_proposal']['full_history_job_authorized'])
        self.assertTrue(all(x['selected'] is False for x in self.proposal['candidate_proposals']['prior_examples'].values()))

    def test_prior_implications_are_analytical_and_first_jobs_are_reused(self):
        review=self.proposal['analytical_prior_implications']
        self.assertFalse(review['prior_predictive_simulations_performed'])
        gains=[x['constant_input_gain_per_unit_immediate_coefficient'] for x in review['transfer']]
        for got,want in zip(gains,(20,100/3,100)):self.assertAlmostEqual(got,want)
        ratios={x['epsilon']:x['state_covariance_to_mean_ratio'] for x in review['covariance']
                if x['illustrative_active_dimension']==30}
        self.assertAlmostEqual(ratios[365],366/397)
        self.assertAlmostEqual(ratios[30],.5)
        first=self.proposal['first_batch_proposal']
        self.assertEqual(first['sequence'][0]['first_variant'],'N-M-T1')
        self.assertEqual(first['sequence'][1]['first_variant'],'exAL-M-T1')
        self.assertFalse(first['all_45_required_before_structure_nomination'])
        self.assertEqual(first['history_rows'],10250)
        self.assertFalse(self.proposal['background_execution']['started'])

    def test_cannot_claim_unperformed_prior_work_or_change_first_job_order(self):
        for section,field in [('prior_review_requirements','completed'),
                              ('background_execution','started'),
                              ('background_execution','production_queue_enabled'),
                              ('first_batch_proposal','full_history_job_authorized'),
                              ('production_handoff_requirements','enabled'),
                              ('production_handoff_requirements','kernel_guards_changed'),
                              ('production_handoff_requirements','forecast_draw_count_selected')]:
            x=copy.deepcopy(self.proposal);x[section][field]=True
            with self.assertRaises(ValueError):packet.validate(x)
        x=copy.deepcopy(self.proposal)
        x['analytical_prior_implications']['covariance'][0]['state_covariance_to_mean_ratio']=1
        with self.assertRaises(ValueError):packet.validate(x)
        x=copy.deepcopy(self.proposal)
        x['first_batch_proposal']['all_45_required_before_structure_nomination']=True
        with self.assertRaises(ValueError):packet.validate(x)


if __name__=='__main__':unittest.main()
