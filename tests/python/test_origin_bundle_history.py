"""Historical recipes must preserve dates, available versions and immutable refs."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from scripts.origin_bundle_history import (
    PRIMARY_POLICY, build_history_assets, compose_nwm_history, coverage,
    fingerprint, load_issue_exception_approvals, normalize_daily, read_origin_history,
)


def daily(dates, values, label):
    return normalize_daily(pd.DataFrame({'date': dates, 'flow': values}), 'flow', label)


class HistoryPolicyTest(unittest.TestCase):
    def setUp(self):
        self.v20 = daily(['2018-12-30', '2018-12-31'], [20, 21], 'v20')
        self.v21 = daily(['2018-12-30', '2018-12-31', '2019-01-01', '2020-12-31'], [120, 121, 122, 123], 'v21')
        self.v30 = daily(['2021-01-01', '2021-04-20', '2021-04-21'], [301, 302, 303], 'v30')
        self.synthetic = pd.DataFrame({
            'date': ['2019-01-01', '2021-01-01', '2021-04-21'],
            'value': [1.2, 2.0, 2.1], 'source_id': ['s_v12', 's_v20', 's_v21'],
            'issue_date': ['2018-12-31', '2020-12-31', '2021-04-20'],
            'forecast_version': ['1.2', '2.0', '2.1']})

    def compose(self, policy, version, end='2021-04-21'):
        return compose_nwm_history(self.v20, self.v21, self.v30, self.synthetic,
            policy=policy, forecast_version=version, end_date=end)

    def test_primary_uses_matched_v20_then_actual_older_operational_version(self):
        out = self.compose(PRIMARY_POLICY, '2.0').set_index('date')
        self.assertEqual(out.loc['2018-12-31', 'value'], 21)
        self.assertEqual(out.loc['2019-01-01', 'value'], 1.2)
        self.assertEqual(out.loc['2019-01-01', 'forecast_version'], '1.2')
        self.assertFalse(out.loc['2019-01-01', 'matches_origin_forecast_version'])
        self.assertNotIn('2021-04-20', out.index)  # No silent v3.0 gap fill.

    def test_primary_v21_retains_v20_issued_values_in_early2021(self):
        out = self.compose(PRIMARY_POLICY, '2.1').set_index('date')
        self.assertEqual(out.loc['2020-12-31', 'value'], 123)
        self.assertEqual(out.loc['2021-01-01', 'value'], 2.0)
        self.assertFalse(out.loc['2021-01-01', 'matches_origin_forecast_version'])
        self.assertTrue(out.loc['2021-04-21', 'matches_origin_forecast_version'])

    def test_original_base_is_a_separate_recipe(self):
        out = self.compose('long_history_base', '2.1').set_index('date')
        self.assertEqual(out.loc['2021-01-01', 'value'], 301)
        self.assertEqual(out.loc['2021-04-21', 'value'], 303)

    def test_earlier_documented_gap_recipe_remains_identifiable(self):
        out = self.compose('documented_matching', '2.1').set_index('date')
        self.assertEqual(out.loc['2021-04-20', 'source_id'], 'v30')
        self.assertEqual(out.loc['2021-04-21', 'value'], 2.1)

    def test_primary_never_extends_beyond_origin(self):
        out = self.compose(PRIMARY_POLICY, '2.1', '2021-01-01')
        self.assertEqual(out.date.max(), '2021-01-01')

    def test_no_prior1993_fill_or_missing_issue_fill(self):
        out = self.compose(PRIMARY_POLICY, '2.0')
        result = coverage(out, '2018-12-29', '2019-01-02')
        self.assertEqual(result['missing_dates'], ['2018-12-29', '2019-01-02'])

    def test_later_issue_cannot_become_synthetic_history(self):
        self.synthetic.loc[0, 'issue_date'] = '2019-01-01'
        with self.assertRaisesRegex(ValueError, 'previous-day'):
            self.compose(PRIMARY_POLICY, '2.0')

    def test_only_explicitly_approved_two_day_issue_is_allowed(self):
        approved = pd.DataFrame({'date': ['2019-03-11'], 'value': [1.2], 'source_id': ['approved_s_v12'],
            'issue_date': ['2019-03-09'], 'forecast_version': ['1.2']})
        self.synthetic = pd.concat([self.synthetic, approved], ignore_index=True)
        out = self.compose(PRIMARY_POLICY, '2.0').set_index('date')
        self.assertEqual(out.loc['2019-03-11', 'issue_lead_days'], 2)
        self.assertTrue(out.loc['2019-03-11', 'approved_earlier_issue_exception'])
        self.synthetic.loc[self.synthetic.date.eq('2019-03-11'), 'issue_date'] = '2019-03-08'
        with self.assertRaisesRegex(ValueError, 'previous-day'):
            self.compose(PRIMARY_POLICY, '2.0')

    def test_duplicate_negative_nonfinite_or_intraday_inputs_fail(self):
        bad = [(['2021-01-01'] * 2, [1, 2]), (['2021-01-01'], [-1]),
               (['2021-01-01'], [np.nan]), (['2021-01-01T12:00:00'], [1])]
        for dates, values in bad:
            with self.subTest(dates=dates, values=values), self.assertRaises(ValueError):
                daily(dates, values, 'bad')

    def test_additional_issue_requires_approved_ledger_and_exact_cycle(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'approval.json'
            record = {'issue_date': '2020-03-13', 'cycle_hour_utc': 6,
                      'approval_status': 'approved', 'approval_reference': 'Synthetic test approval only'}
            path.write_text(json.dumps({'exceptions': {'2020-03-15': record}}))
            approvals = load_issue_exception_approvals(path)
            synthetic = pd.DataFrame({'date': ['2020-03-15'], 'value': [1.2], 'source_id': ['test_exception'],
                'issue_date': ['2020-03-13'], 'forecast_version': ['2.0'], 'source_issue_hours_utc': ['6']})
            args = dict(policy=PRIMARY_POLICY, forecast_version='2.0', end_date='2021-01-01')
            with self.assertRaisesRegex(ValueError, 'previous-day'):
                compose_nwm_history(self.v20, self.v21, self.v30, synthetic, **args)
            out = compose_nwm_history(self.v20, self.v21, self.v30, synthetic,
                issue_exception_approvals=approvals, **args).set_index('date')
            self.assertEqual(out.loc['2020-03-15', 'issue_lead_days'], 2)
            self.assertEqual(out.loc['2020-03-15', 'issue_exception_approved_cycle_hour_utc'], 6)
            synthetic['source_issue_hours_utc'] = '12'
            with self.assertRaisesRegex(ValueError, 'cycle differs'):
                compose_nwm_history(self.v20, self.v21, self.v30, synthetic,
                    issue_exception_approvals=approvals, **args)

    def test_pending_or_undocumented_approval_is_never_activated(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'approval.json'
            base = {'issue_date': '2020-03-13', 'cycle_hour_utc': 6,
                    'approval_status': 'approved', 'approval_reference': 'Synthetic test approval only'}
            for changes in [{'approval_status': 'pending'}, {'approval_reference': ''},
                            {'cycle_hour_utc': 5}, {'issue_date': '2020-03-15'}]:
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    path.write_text(json.dumps({'2020-03-15': {**base, **changes}}))
                    load_issue_exception_approvals(path)


class HistoryIntegrationTest(unittest.TestCase):
    def fixture(self, root):
        canonical = root / 'canonical'
        source = canonical / 'source_series'
        support = canonical / 'supporting_inputs/covariates'
        source.mkdir(parents=True)
        support.mkdir(parents=True)
        dates = pd.date_range('2010-01-01', '2021-02-20').strftime('%Y-%m-%d')
        frame = pd.DataFrame({'date': dates, 'discharge_cms': 1.0})
        gauge = root / 'gauge.csv'
        frame.to_csv(gauge, index=False)
        v20 = root / 'v20.csv'
        frame[frame.date <= '2018-12-31'].rename(columns={'discharge_cms': 'streamflow_cms'}).to_csv(v20, index=False)
        frame[frame.date <= '2020-12-31'].to_csv(source / 'nws_retro_v21_daily.csv', index=False)
        frame.to_csv(source / 'nws_retro_v30_daily.csv', index=False)
        frame.to_csv(source / 'hist_v21_htessel_cons_point.csv', index=False)
        (source / 'hist_v21_htessel_cons_point.meta.json').write_text('{}')
        frame.rename(columns={'date': 'Date', 'discharge_cms': 'PRCP_mm'}).to_csv(support / 'cov_03_PPT.csv', index=False)
        frame.rename(columns={'date': 'Date', 'discharge_cms': 'Daily_Avg_Soil_Moisture'}).to_csv(support / 'cov_04_SOIL.csv', index=False)
        meta = canonical / 'stable_inputs/site=11160500/cutoff_date=2021-01-23/run_id=20260510_publication_shared_r01/meta.yaml'
        meta.parent.mkdir(parents=True)
        meta.write_text(yaml.safe_dump({'histfix': {'usgs_daily_source_path': str(gauge)}}))
        synthetic = root / 'synthetic.csv'
        s = frame[frame.date >= '2019-01-01'].copy()
        s['issue_date'] = (pd.to_datetime(s.date) - pd.Timedelta(days=1)).dt.strftime('%Y-%m-%d')
        s['forecast_version'] = '2.0'
        s['source_id'] = 'synthetic_v20'
        s['status'] = 'complete'
        s.to_csv(synthetic, index=False)
        return canonical, v20, synthetic

    def test_shared_components_and_origin_slices_have_separate_verification(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical, v20, synthetic = self.fixture(root)
            original = fingerprint(canonical / 'source_series/nws_retro_v21_daily.csv')
            manifest = build_history_assets(root / 'out', ['2021-01-23'], canonical_root=canonical,
                nwm_v20_csv=v20, nwm_synthetic_csv=synthetic, data_start='2010-01-01', audit_originals=False)
            self.assertEqual(manifest['selected_history_policy'], PRIMARY_POLICY)
            self.assertFalse(manifest['model_fitting_authorized'])
            self.assertTrue(manifest['origins']['2021-01-23']['policies'][PRIMARY_POLICY]['complete_since_2010'])
            out = read_origin_history(root / 'out/manifest.json', '2021-01-23', policy=PRIMARY_POLICY)
            self.assertEqual(out.date.min(), '2010-01-01')
            self.assertEqual(out.date.max(), '2021-01-23')
            self.assertTrue(np.allclose(out.usgs_cms_log1p, np.log(2)))
            self.assertEqual(out.iloc[-1].nws_cms_source_id, 'synthetic_v20')
            verification = pd.read_csv(manifest['components']['gauge_verification']['path'])
            self.assertEqual(verification.date.max(), '2021-02-20')
            self.assertEqual(fingerprint(canonical / 'source_series/nws_retro_v21_daily.csv'), original)
            with self.assertRaises(FileExistsError):
                build_history_assets(root / 'out', ['2021-01-23'])

    def test_component_mutation_is_rejected_on_load(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical, v20, synthetic = self.fixture(root)
            manifest = build_history_assets(root / 'out', ['2021-01-23'], canonical_root=canonical,
                nwm_v20_csv=v20, nwm_synthetic_csv=synthetic, data_start='2010-01-01', audit_originals=False)
            path = Path(manifest['components']['ppt']['path'])
            path.write_text(path.read_text() + '\n')
            with self.assertRaisesRegex(RuntimeError, 'hash mismatch'):
                read_origin_history(root / 'out/manifest.json', '2021-01-23', policy=PRIMARY_POLICY)

    def test_missing_synthetic_issue_is_reported_and_prevents_loading(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical, v20, synthetic = self.fixture(root)
            frame = pd.read_csv(synthetic)
            frame.loc[frame.date == '2020-06-01', 'status'] = 'missing'
            frame.to_csv(synthetic, index=False)
            manifest = build_history_assets(root / 'out', ['2021-01-23'], canonical_root=canonical,
                nwm_v20_csv=v20, nwm_synthetic_csv=synthetic, data_start='2010-01-01', audit_originals=False)
            check = manifest['origins']['2021-01-23']['policies'][PRIMARY_POLICY]
            self.assertFalse(check['complete_since_2010'])
            self.assertEqual(check['coverage']['2010-01-01']['nwm']['missing_dates'], ['2020-06-01'])
            with self.assertRaisesRegex(ValueError, 'incomplete'):
                read_origin_history(root / 'out/manifest.json', '2021-01-23', policy=PRIMARY_POLICY)

    def test_synthetic_and_builder_approval_ledger_identities_must_match(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical, v20, synthetic = self.fixture(root)
            ledger = root / 'approved.json'
            ledger.write_text(json.dumps({'exceptions': {}}))
            metadata = synthetic.with_suffix('.metadata.json')
            metadata.write_text(json.dumps({'issue_exception_ledger': {'sha256': '0' * 64}}))
            args = dict(canonical_root=canonical, nwm_v20_csv=v20, nwm_synthetic_csv=synthetic,
                        data_start='2010-01-01', audit_originals=False)
            with self.assertRaisesRegex(ValueError, 'explicitly supply'):
                build_history_assets(root / 'missing', ['2021-01-23'], **args)
            with self.assertRaisesRegex(ValueError, 'hashes differ'):
                build_history_assets(root / 'mismatch', ['2021-01-23'],
                    issue_exception_ledger=ledger, **args)
            metadata.write_text(json.dumps({'issue_exception_ledger': fingerprint(ledger)}))
            manifest = build_history_assets(root / 'matching', ['2021-01-23'],
                issue_exception_ledger=ledger, **args)
            self.assertEqual(manifest['historical_issue_exception_ledger']['sha256'], fingerprint(ledger)['sha256'])


if __name__ == '__main__':
    unittest.main()
