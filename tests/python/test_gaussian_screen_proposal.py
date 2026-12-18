import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
import prepare_gaussian_screen as screen


class ScreenProposalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proposal = screen.build(ROOT)

    def test_closed_job_reuse_and_exact_finite_calendar(self):
        p = self.proposal
        self.assertEqual(len(p['jobs']), 18)
        reuse = [x for x in p['jobs'] if x['action'] == 'reuse_completed']
        self.assertEqual([(x['origin'], x['lambda']) for x in reuse], [('2021-01-23', .97)])
        self.assertEqual(p['counts']['proposed_new_fits'], 17)
        self.assertEqual(p['counts']['queued'], 0)
        self.assertEqual(len({x['case_id'] for x in p['jobs']}), 18)
        self.assertFalse(p['next_boundaries']['verification_outcomes_read'])

    def test_materialization_changes_only_declared_origin_and_lambda_controls(self):
        template = screen.read(self.proposal['inherited_template']['path'])
        original = copy.deepcopy(template)
        for row in self.proposal['jobs']:
            case = screen.materialize(template, row)
            self.assertEqual(case['origin'], row['origin'])
            self.assertEqual(case['effective_constants']['lambda'], row['lambda'])
            self.assertEqual(float(case['requested_environment']['NDLM_LAMBDA']), row['lambda'])
            lhs = copy.deepcopy(case['effective_constants']);rhs = copy.deepcopy(template['effective_constants'])
            lhs.pop('lambda');rhs.pop('lambda')
            self.assertEqual(lhs, rhs)
            self.assertEqual(case['forecasting'], template['forecasting'])
            self.assertEqual(case['numerical_acceptance'], template['numerical_acceptance'])
            self.assertEqual(case['effective_constants']['min_total_iters'], 50)
            self.assertFalse(case['executable'])
        self.assertEqual(template, original)

    def test_cannot_promote_approval_alter_budget_or_add_assessment_cases(self):
        for field, value in [('fitting_authorized', True), ('executable', True),
                             ('calibration_selection_authorized', True)]:
            p = copy.deepcopy(self.proposal);p[field] = value
            with self.assertRaises(ValueError):screen.validate(p, ROOT)
        p = copy.deepcopy(self.proposal);p['jobs'][0]['origin'] = '2022-01-18'
        with self.assertRaises(ValueError):screen.validate(p, ROOT)
        p = copy.deepcopy(self.proposal);p['fixed_controls']['min_iterations'] = 20
        with self.assertRaises(ValueError):screen.validate(p, ROOT)
        p = copy.deepcopy(self.proposal);p['proposed_resources']['local_workers'] = 64
        with self.assertRaises(ValueError):screen.validate(p, ROOT)


if __name__ == '__main__':unittest.main()
