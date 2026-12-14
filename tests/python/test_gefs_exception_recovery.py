"""Failure-sensitive mirror identity, range and fixed-calendar checks."""
import importlib.util
from pathlib import Path
import sys
import hashlib
import json
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SCRIPTS=Path(__file__).resolve().parents[2]/'scripts';sys.path.insert(0,str(SCRIPTS))
spec=importlib.util.spec_from_file_location('gefs_recovery',SCRIPTS/'recover_gefs_timing_exceptions.py')
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
import continue_gefs_mirror_metadata as corrected
import gefs_history_overlay as preview
read_spec=importlib.util.spec_from_file_location('independent_recovery',SCRIPTS.parent/'docs/model_audit/gefs_exception_recovery_20261213_reproduce.py')
reader=importlib.util.module_from_spec(read_spec);read_spec.loader.exec_module(reader)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.http_limits=(r.http.client._MAXLINE,r.http.client._MAXHEADERS)
        self.doc=dict(bucket=r.BUCKET,name='exact/key',generation='12345',size='100',
            timeCreated='2021-02-03T04:00:00Z',timeFinalized='2021-02-03T04:00:01Z',updated='2021-02-03T04:00:01Z')
        self.response=dict(status=206,headers={'Content-Range':'bytes 10-19/100','Content-Length':'10',
            'ETag':'exact','x-goog-generation':'12345'})

    def tearDown(self):
        r.http.client._MAXLINE,r.http.client._MAXHEADERS=self.http_limits

    def test_early_finalized_generation(self):
        result=r.gcs_metadata(self.doc,'exact/key','2021-02-07T23:59:00Z')
        self.assertTrue(result['finalized_before_deadline'])

    def test_creation_does_not_substitute_for_finalization(self):
        d=dict(self.doc);d.pop('timeFinalized')
        result=r.gcs_metadata(d,'exact/key','2021-02-07T23:59:00Z')
        self.assertTrue(result['created_before_deadline']);self.assertFalse(result['finalized_before_deadline'])

    def test_late_completion_is_not_early_creation(self):
        d=dict(self.doc,timeFinalized='2021-04-01T00:00:00Z',updated='2021-04-01T00:00:00Z')
        result=r.gcs_metadata(d,'exact/key','2021-02-07T23:59:00Z')
        self.assertTrue(result['created_before_deadline']);self.assertFalse(result['finalized_before_deadline'])

    def test_bucket_and_exact_key_required(self):
        for key,bad in [('bucket','other'),('name','wrong')]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                r.gcs_metadata(dict(self.doc,**{key:bad}),'exact/key','2021-02-07T23:59:00Z')

    def test_timezone_required(self):
        with self.assertRaises(ValueError):
            r.gcs_metadata(dict(self.doc,timeCreated='2021-02-03T04:00:00'),'exact/key','2021-02-07T23:59:00Z')

    def test_invalid_generation_or_size(self):
        for key,bad in [('generation','12.3'),('size','-1'),('size','0')]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                r.gcs_metadata(dict(self.doc,**{key:bad}),'exact/key','2021-02-07T23:59:00Z')

    def test_exact_range_and_generation(self):
        r.validate_range(self.response,b'1234567890',10,19,100,etag='exact',generation='12345')

    def test_ignored_range_refused(self):
        with self.assertRaises(ValueError):r.validate_range(dict(self.response,status=200),b'1234567890',10,19,100)

    def test_changed_generation_refused(self):
        with self.assertRaises(ValueError):r.validate_range(self.response,b'1234567890',10,19,100,generation='999')

    def test_wrong_etag_refused(self):
        with self.assertRaises(ValueError):r.validate_range(self.response,b'1234567890',10,19,100,etag='changed')

    def test_truncated_native_refused(self):
        with self.assertRaises(ValueError):r.validate_range(self.response,b'123',10,19,100)

    def test_parent_size_and_range_refused(self):
        for start,end,size in [(11,20,100),(10,19,101)]:
            with self.subTest(start=start,size=size),self.assertRaises(ValueError):
                r.validate_range(self.response,b'1234567890',start,end,size)

    def test_encoded_representation_refused(self):
        response=dict(self.response,headers={**self.response['headers'],'Content-Encoding':'gzip'})
        with self.assertRaises(ValueError):r.validate_range(response,b'1234567890',10,19,100)

    def test_fixed_calendar_and_leads(self):
        tasks=[r.candidate_task(d,role,lead) for d in ('2021-02-06','2021-03-06')
               for role in ('provider_mean','control') for lead in (78,84,90,96)]
        self.assertEqual(len(tasks),16)
        self.assertEqual({x['weather_issue_date'] for x in tasks},{'2021-02-03','2021-03-03'})
        self.assertEqual(len({x['url'] for x in tasks}),16)
        self.assertTrue(all('pgrb2a.0p50' in x['url'] and x['cycle_hour_utc']==0 for x in tasks))

    def test_redirects_never_followed(self):
        self.assertIsNone(r.NoRedirect().redirect_request(None,None,302,'',{},'https://other.example'))

    def test_pre_io_admission_rejects_exhausted_or_duplicate_requests(self):
        url=r.HOST+'exact';key=hashlib.sha256(r.canonical(['HEAD',url,{}])).hexdigest()
        for changes in [dict(requests=128),dict(body_reserved=16*r.MIB),
                        dict(started=time.monotonic()-1200),dict(seen={key})]:
            obj=r.Recovery.__new__(r.Recovery)
            obj.requests=0;obj.body_reserved=0;obj.started=time.monotonic();obj.seen=set()
            obj.__dict__.update(changes)
            with self.subTest(changes=changes),self.assertRaises(ValueError):obj.fetch('HEAD',url,0)

    def test_wrong_host_refused_before_files_or_network(self):
        obj=r.Recovery.__new__(r.Recovery)
        with self.assertRaises(ValueError):obj.fetch('GET','https://example.org/private',1024)

    def test_interrupted_request_is_journalled_and_cannot_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'stage';root.mkdir()
            with patch.object(r.os,'statvfs',return_value=SimpleNamespace(f_bavail=64,f_frsize=1024**3)):
                obj=r.Recovery(root)
                obj.opener=SimpleNamespace(open=lambda *a,**kw:(_ for _ in ()).throw(TimeoutError()))
                result=obj.fetch('GET',r.HOST+'exact',100)
                self.assertEqual(result['error'],'TimeoutError');self.assertEqual(obj.uncertain_body_reserved,101)
                with self.assertRaises(ValueError):obj.fetch('GET',r.HOST+'exact',100)
                obj.journal.close()
            events=[json.loads(x) for x in (root/'requests.jsonl').read_text().splitlines()]
            self.assertEqual([x['event'] for x in events],['intent','outcome'])
            self.assertIsNone(json.loads(Path(result['receipt']['path']).read_text())['payload'])

    def test_no_adoption_or_fitting(self):
        self.assertTrue(all(v is False for k,v in r.FLAGS.items() if k!='model_fits_started'))
        self.assertEqual(r.FLAGS['model_fits_started'],0)

    def test_corrected_metadata_projection_omits_refused_field(self):
        url=corrected.corrected_url('exact/key')
        self.assertNotIn('timeFinalized',url);self.assertIn('generation',url);self.assertIn('timeCreated',url)
        self.assertIn('exact%2Fkey',url)

    def test_historical_lookup_excludes_forecast_with_same_valid_date(self):
        forecast=dict(core=dict(target_date='2021-02-06',weather_issue_date='2021-01-22'),lineage=[dict(role='forecast')])
        history=dict(core=dict(target_date='2021-02-06',weather_issue_date='2021-02-04'),lineage=[dict(role='history')])
        self.assertEqual(reader.historical_record(dict(records=[forecast,history]),'2021-02-06'),history)

    def test_ambiguous_historical_lookup_refused(self):
        history=dict(core=dict(target_date='2021-02-06'),lineage=[dict(role='history')])
        with self.assertRaises(AssertionError):reader.historical_record(dict(records=[history,history]),'2021-02-06')

    def test_index_role_and_depth_ambiguities_refused(self):
        task=dict(weather_issue_date='2021-02-03',lead_hours=78,role='provider_mean')
        idx=('1:0:d=2021020300:SOILW:0-0.1 m below ground:78 hour fcst:ens mean\n'
             '2:40:d=2021020300:APCP:surface:72-78 hour acc fcst:ens mean\n'
             '3:80:d=2021020300:TMP:2 m above ground:78 hour fcst:ens mean\n')
        self.assertEqual(len(r.selected_ranges(task,idx.encode(),100)),2)
        for bad in [idx.replace('ens mean','ENS=low-res ctl'),idx.replace('0-0.1 m','0-0.4 m')]:
            with self.subTest(index=bad),self.assertRaises(ValueError):r.selected_ranges(task,bad.encode(),100)

    def test_duplicate_selected_field_refused(self):
        task=dict(weather_issue_date='2021-02-03',lead_hours=78,role='provider_mean')
        idx=('1:0:d=2021020300:SOILW:0-0.1 m below ground:78 hour fcst:ens mean\n'
             '2:40:d=2021020300:APCP:surface:72-78 hour acc fcst:ens mean\n'
             '3:80:d=2021020300:APCP:surface:72-78 hour acc fcst:ens mean\n')
        with self.assertRaises(ValueError):r.selected_ranges(task,idx.encode(),100)

    def test_overlay_source_promotion_refused_before_assets(self):
        fixture=dict(kind='held_shared_gefs_history_overlay_v1',changed_history_targets=['2021-02-06'],source_field_count=35184,
            scientific_source_decision_required=True,accepted_for_model_inputs=False,source_adopted=True)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'overlay.json';path.write_text(json.dumps(fixture))
            with self.assertRaises(ValueError):preview.prepare_preview(path)

    def test_overlay_scope_expansion_refused_before_assets(self):
        fixture=dict(kind='held_shared_gefs_history_overlay_v1',changed_history_targets=['2021-02-06','2021-03-06'],source_field_count=35184,
            scientific_source_decision_required=True)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'overlay.json';path.write_text(json.dumps(fixture))
            with self.assertRaises(ValueError):preview.prepare_preview(path)

    def test_explicit_preview_marker_required(self):
        with self.assertRaises(ValueError):preview.preview_origin({},'2021-02-07')


if __name__=='__main__':unittest.main()
