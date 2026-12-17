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


if __name__=='__main__':unittest.main()
