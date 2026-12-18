import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
import score_gaussian_screen as scoring
from qualify_precalibration import ref


class ScoringPreparationTests(unittest.TestCase):
    def fixture(self, root, missing=None, exclusion=None):
        import datetime as dt
        source = root/'gauge.csv'
        fields = ['date','gauge_cms','gauge_observed','numerically_complete',
                  'approved_unflagged_used_samples','unavailable_reason']
        with source.open('w',newline='') as stream:
            w = csv.DictWriter(stream,fieldnames=fields);w.writeheader()
            for h in range(1,30):
                if h == missing:
                    continue
                # The unrequested later row is deliberately invalid: it must
                # never become part of the verification or influence eligibility.
                w.writerow(dict(date=str(dt.date(2021,1,23)+dt.timedelta(days=h)),
                    gauge_cms='bad' if h==29 else '' if h==exclusion else h,
                    gauge_observed='FALSE' if h==exclusion else 'TRUE',
                    numerically_complete='TRUE',approved_unflagged_used_samples='TRUE',
                    unavailable_reason='QUALITY' if h==exclusion else ''))
        return dict(origins=['2021-01-23'],gauge=ref(source))

    def test_exact_calendar_quality_mask_and_no_later_outcome_use(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root=Path(directory);plan=self.fixture(root,exclusion=3)
            out=root/'out';out.mkdir()
            refs=scoring.extract_observations(plan,out)
            with Path(refs['2021-01-23']['path']).open() as stream:
                rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),28)
            self.assertEqual(rows[2]['observed_raw'],'')
            self.assertEqual(rows[2]['eligible'],'FALSE')
            self.assertEqual(rows[2]['exclusion_reason'],'QUALITY')
            self.assertEqual(sum(r['eligible']=='TRUE' for r in rows),27)

    def test_missing_calendar_holds_instead_of_dropping_target(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root=Path(directory);plan=self.fixture(root,missing=12)
            out=root/'out';out.mkdir()
            with self.assertRaisesRegex(ValueError,'MISSING_CALIBRATION_TARGET_CALENDAR'):
                scoring.extract_observations(plan,out)
            self.assertFalse((out/'observations').exists())

    def test_changed_source_holds_before_extraction(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root=Path(directory);plan=self.fixture(root)
            (root/'gauge.csv').write_text('changed')
            out=root/'out';out.mkdir()
            with self.assertRaisesRegex(ValueError,'CHANGED_REFERENCED_FILE'):
                scoring.extract_observations(plan,out)

    def test_frozen_plan_mismatch_prevents_any_work(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root=Path(directory);(root/'plan.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'FROZEN_PLAN_CHANGED'):
                scoring.run(root,'0'*64)
            self.assertFalse((root/'observations').exists())


if __name__=='__main__':
    unittest.main()
