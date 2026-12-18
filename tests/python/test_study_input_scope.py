import copy
from pathlib import Path
import sys
import unittest
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import adopt_study_input_scope as adoption


class StudyInputScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.approval = ROOT / 'config/study_input_scope_approval_20261217.json'
        cls.release = adoption.build(ROOT, cls.approval)

    def test_accepts_only_approved_scope_and_preserves_all_catalogue_dates(self):
        r = self.release
        self.assertTrue(r['source_adopted'])
        self.assertEqual(r['summary']['catalogue_origins'], 51)
        self.assertEqual(r['summary']['input_scope_accepted_origins'], 47)
        self.assertEqual(r['summary']['accepted_planned_role_counts'],
                         dict(calibration=21, separation=2, assessment=20, illustration=4))
        self.assertEqual(r['summary']['accepted_planned_assessment_seasons'],dict(wet=7,dry=13))
        self.assertEqual(r['summary']['excluded_origins'],
                         ['2022-01-03','2022-03-04','2022-03-19','2022-04-03'])
        self.assertTrue(all(not x['production_fit_ready'] for x in r['origins']))
        self.assertFalse(r['data_values_changed'])

    def test_cannot_promote_calibration_or_fitting_permission(self):
        for key in adoption.UNAUTHORIZED + ['production_fit_ready']:
            r = copy.deepcopy(self.release)
            r[key] = True
            with self.assertRaises(ValueError):adoption.validate(r)

    def test_cannot_reinstate_excluded_origin_or_change_assumptions(self):
        r = copy.deepcopy(self.release)
        excluded = next(x for x in r['origins'] if not x['primary_input_eligible'])
        excluded['primary_input_eligible'] = True
        r['summary'] = adoption.summary(r['origins'])
        with self.assertRaisesRegex(ValueError,'CALENDAR'):adoption.validate(r)
        r = copy.deepcopy(self.release)
        r['source_dispositions'][0]['recommendation'] = 'Unchanged geometry proved'
        with self.assertRaisesRegex(ValueError,'ASSUMPTIONS'):adoption.validate(r)

    def test_cannot_claim_new_evidence_or_modify_values(self):
        for key in ('strict_historical_publication_reconstructed','automatic_weather_rescaling',
                    'data_values_changed','excluded_data_deleted'):
            r = copy.deepcopy(self.release)
            r[key] = True
            with self.assertRaises(ValueError):adoption.validate(r)
        r = copy.deepcopy(self.release)
        r['bindings']['base_numerical_release']['sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError,'UNAPPROVED_BASE_RELEASE'):adoption.validate(r)

    def test_requires_exact_approval_and_bound_proposal(self):
        record = adoption.read(self.approval)
        for field,value in [('answer','Pending'),('approved_decisions',[]),('fitting_authorized',True)]:
            r = copy.deepcopy(record)
            r[field] = value
            with self.assertRaisesRegex(ValueError,'APPROVAL_SCOPE'):adoption.approval_record(r)

    def test_read_only_cli_validates_without_creating_an_output(self):
        release_path = ROOT / 'config/current_study_input_release.json'
        release_path = adoption.read(release_path)['release']['path']
        command = [sys.executable, '-B', str(ROOT / 'scripts/adopt_study_input_scope.py'),
                   '--validate-release', release_path]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'SOURCE_SCOPE_ADOPTED_CALIBRATION_PENDING')
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'forbidden.json'
            result = subprocess.run(command + ['--output', str(out)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('VALIDATION_IS_READ_ONLY', result.stderr)
            self.assertFalse(out.exists())


if __name__ == '__main__':unittest.main()
