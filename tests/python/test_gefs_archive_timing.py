"""Timing joins must fail on changed identities and retain scientific limits."""
import copy
import importlib.util
from pathlib import Path
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location('archive_timing', SCRIPTS/'audit_gefs_archive_timing.py')
a = importlib.util.module_from_spec(spec); spec.loader.exec_module(a)


class TimingTests(unittest.TestCase):
    def setUp(self):
        self.url = ('https://noaa-gefs-pds.s3.amazonaws.com/gefs.20210122/00/'
                    'atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f054')
        self.rng = dict(start=10, end=19)
        self.fid = a.field_id(self.url, self.rng, 'APCP')
        self.expected = {self.fid: (dict(field_id=self.fid, bytes=10, sha256='1'*64),
                                   ('2021-01-22', '2021-01-24'))}
        self.consumers = {self.fid: {('2021-02-07', 'history'), ('2021-01-23', 'forecast')}}
        self.parent = a.parent_metadata(dict(etag='"'+'2'*32+'"', size=100,
                                            last_modified='Fri, 22 Jan 2021 04:04:34 GMT'))

    def row(self, **kwargs):
        v = dict(url=self.url, rng=self.rng, variable='APCP', issue='2021-01-22', lead=54,
                 role='provider_mean', expected=self.expected, consumers=self.consumers)
        v.update(kwargs); return a.field_record(**v)

    def test_iso_rfc_same_instant(self):
        self.assertEqual(a.stamp('2021-01-22T04:04:34.000Z'), self.parent['last_modified'])

    def test_offset_normalized(self):
        self.assertEqual(a.stamp('2021-01-21T20:04:34-08:00'), self.parent['last_modified'])

    def test_timezone_required(self):
        for value in ('2021-01-22T04:04:34', '2021-01-22', None, 'nonsense'):
            with self.subTest(value=value), self.assertRaises(ValueError): a.utc(value)

    def test_multipart_not_treated_as_md5(self):
        self.assertTrue(a.parent_metadata(dict(etag='"'+'2'*32+'-7"', size=100,
                        last_modified=self.parent['last_modified']))['multipart_etag'])

    def test_unexpected_etag_rejected(self):
        with self.assertRaises(ValueError):
            a.parent_metadata(dict(etag='any-string', size=100, last_modified=self.parent['last_modified']))

    def test_index_cannot_substitute_for_native_parent(self):
        with self.assertRaises(ValueError): self.row(url=self.url+'.idx')

    def test_unrelated_host_rejected(self):
        with self.assertRaises(ValueError): self.row(url=self.url.replace('noaa-gefs-pds', 'other'))

    def test_wrong_issue_rejected(self):
        with self.assertRaises(ValueError): self.row(issue='2021-01-23')

    def test_wrong_lead_rejected(self):
        with self.assertRaises(ValueError): self.row(lead=60)

    def test_wrong_role_rejected(self):
        with self.assertRaises(ValueError): self.row(role='control')

    def test_unconsumed_field_rejected(self):
        with self.assertRaises(ValueError): self.row(variable='SOILW')

    def test_native_length_mismatch_rejected(self):
        expected = copy.deepcopy(self.expected); expected[self.fid][0]['bytes'] = 11
        with self.assertRaises(ValueError): self.row(expected=expected)

    def test_earliest_actual_consumer_governs(self):
        row = self.row()
        self.assertEqual(row['deadline'], '2021-01-23T23:59:00Z')
        self.assertEqual(row['consumers'][0], ['2021-01-23', 'forecast'])

    def test_timestamp_before_deadline(self):
        result = a.timing(self.row(), self.parent)
        self.assertFalse(result['modified_after_deadline'])
        self.assertFalse(result['modified_before_issue'])
        self.assertEqual(result['timestamp_margin_seconds'], 158066)

    def test_later_version_flagged(self):
        p = dict(self.parent, last_modified='2021-01-24T00:00:00Z')
        self.assertTrue(a.timing(self.row(), p)['modified_after_deadline'])

    def test_before_issue_flagged(self):
        p = dict(self.parent, last_modified='2021-01-21T23:59:59Z')
        self.assertTrue(a.timing(self.row(), p)['modified_before_issue'])

    def test_range_outside_parent_rejected(self):
        with self.assertRaises(ValueError): a.timing(self.row(), dict(self.parent, size=19))

    def test_header_identity_and_range_checked(self):
        h = dict(ETag=self.parent['etag'], **{'Last-Modified':self.parent['last_modified'],
                                             'Content-Range':'bytes 10-19/100'})
        a.check_headers(h, self.parent, 10, 19)
        for key, bad in [('ETag', '"'+'3'*32+'"'), ('Content-Range', 'bytes 10-19/101'),
                         ('Last-Modified', '2021-01-22T04:04:35Z')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                a.check_headers(dict(h, **{key:bad}), self.parent, 10, 19)

    def test_header_alias_conflicts_rejected(self):
        with self.assertRaises(ValueError): a.headers({'ETag':'one', 'etag':'two'})

    def test_inherited_parent_claim_is_not_raw_http_headers(self):
        self.assertTrue(a.historical_basis('current_HEAD', self.parent).startswith('frozen_parent'))
        self.assertTrue(a.historical_basis(dict(kind='retained_bound_parent_identity'), self.parent)
                        .startswith('retained_bound_parent_identity'))
        with self.assertRaises(ValueError): a.historical_basis(dict(kind='current_index_GET'), self.parent)
        with self.assertRaises(ValueError): a.historical_basis(dict(kind='retained_bound_parent_identity',
                                                                   unexpected=True), self.parent)

    def test_reused_history_and_forecast_both_count(self):
        ref = self.expected[self.fid][0]
        c = dict(origins=['2021-01-23', '2021-02-07'],
                 records=[dict(core=dict(weather_issue_date='2021-01-22', target_date='2021-01-24'),
                               source_fields=[ref])],
                 views={'2021-01-23':dict(history_rows=[], forecast_rows=[0]),
                        '2021-02-07':dict(history_rows=[0], forecast_rows=[])})
        expected, consumers = a.required_fields(c)
        self.assertEqual(expected, self.expected); self.assertEqual(consumers, self.consumers)
        c['views']['2021-02-07']['history_rows'] = [0, 0]
        with self.assertRaises(ValueError): a.required_fields(c)

    def test_timestamp_evidence_does_not_authorize_adoption_or_fitting(self):
        for key in ('source_adopted', 'input_release_promoted', 'historical_publication_proven',
                    'fitting_authorized', 'article_changed'):
            self.assertIs(a.FLAGS[key], False)
        self.assertEqual(a.FLAGS['model_fits_started'], 0)


if __name__ == '__main__': unittest.main()
