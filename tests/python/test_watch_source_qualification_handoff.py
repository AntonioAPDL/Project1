import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

PATH = Path(__file__).resolve().parents[2]/'scripts/watch_source_qualification_handoff.py'
spec = importlib.util.spec_from_file_location('local_handoff_observer', PATH)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class ObserverTests(unittest.TestCase):
    def test_observation_keeps_identities_without_copied_raw_status(self):
        observation = dict(observed_utc='2026-12-10T08:00:00Z',future_collected=23,
            future_pending=27,future_held={'2022-12-25':'exhausted'},older_visited=100480,
            older_total=173600, observations={'future':dict(path='/bound/status',bytes=1,
            sha256='a'*64,value={'status':'running','raw_secret_should_not_be_copied':'excluded'})},
            metadata_next_action='WAIT',original_deadline_utc='2026-12-11T03:46:00Z',
            terminal_accepted_receipt=None,older_inventory_closed_and_usable=False,
            metadata_acquisition_directories=[],metadata_acquisition_ledgers=[])
        result = m.compact(observation)
        self.assertEqual(result['phases'],{'future':'running'})
        self.assertNotIn('raw_secret_should_not_be_copied',json.dumps(result))
        self.assertFalse(result['automatically_launches_follow_on'])
        self.assertEqual(result['observer_network_requests'],0)
        observation['observations']['future']['value']['updated_utc']='2026-12-10T07:00:00Z'
        stale=m.compact(observation)
        self.assertEqual(stale['status_freshness']['future']['status'],'STALE_OR_FUTURE_CLOCK')
        self.assertEqual(stale['phases']['future'],'running')

    def test_status_replaces_atomically_without_output_growth(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'status.json'
            m.put_status(path,{'counter':1})
            m.put_status(path,{'counter':2})
            self.assertEqual(json.loads(path.read_text()),{'counter':2})
            self.assertEqual([p.name for p in Path(tmp).iterdir()],['status.json'])

    def test_oversized_snapshot_leaves_previous_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'status.json'
            m.put_status(path,{'status':'original'})
            with self.assertRaisesRegex(ValueError,'8 KiB'):
                m.put_status(path,{'oversized':'x'*8192})
            self.assertEqual(json.loads(path.read_text()),{'status':'original'})

    def test_bad_authority_cannot_start_observer(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'auth.json'
            path.write_text(json.dumps({'root_review_approved':False,'network_requests_authorized':0,
                'maximum_output_bytes':16384,'poll_seconds':60}))
            with self.assertRaisesRegex(ValueError,'authority'):
                m.execute(path)

    def test_auth_cannot_extend_promised_observation_deadline(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'auth.json';helper=Path(tmp)/'helper.py';helper.write_text('')
            path.write_text(json.dumps({'root_review_approved':True,'network_requests_authorized':0,
                'maximum_output_bytes':16384,'poll_seconds':60,'observer_sha256':m.sha(PATH),
                'helper':{'path':str(helper),'sha256':m.sha(helper)},'until_utc':'2026-12-12T20:00:00Z'}))
            with self.assertRaisesRegex(ValueError,'noon Pacific'):
                m.execute(path)


if __name__=='__main__':
    unittest.main()
