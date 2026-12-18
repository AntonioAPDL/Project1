from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import gaussian_screen_closeout as closeout


class CloseoutTests(unittest.TestCase):
    def test_complete_immutable_register_includes_original_run(self):
        p=closeout.make_plan(ROOT)
        self.assertEqual(len(p['rows']),18)
        self.assertEqual(len({x['case_id'] for x in p['rows']}),18)
        reuse=[x for x in p['rows'] if x['reused']]
        self.assertEqual(len(reuse),1)
        self.assertEqual(reuse[0]['run_id'],p['reuse']['original_run_id'])
        self.assertFalse(p['scoring_authorized'])
        self.assertFalse(p['new_model_fits_authorized'])

    def test_dead_batch_controller_is_terminal_review_not_more_waiting(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root=Path(directory);closeout.write(root/'launch.json',dict(controller_pid=999999999))
            closeout.write(root/'status.json',dict(phase='RUNNING'))
            p=dict(batch_runtime=str(root),batch_launch=closeout.ref(root/'launch.json'))
            result=closeout.batch_state(p)
            self.assertTrue(result['terminal'])
            self.assertEqual(result['phase'],'STALE_CONTROLLER_REQUIRES_REVIEW')

    def test_watch_reads_outputs_once_after_completion_and_never_launches_a_fit(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root=Path(directory);dummy=root/'batch.json';closeout.write(dummy,{})
            plan=dict(code=[],batch_manifest=closeout.ref(dummy),maximum_wait_seconds=100,poll_seconds=60)
            closeout.write(root/'plan.json',plan)
            states=[dict(terminal=False,phase='RUNNING',counts={},receipt=None),
                    dict(terminal=True,phase='COMPLETE_QUALIFIED_UNSCORED',counts={},receipt=None)]
            class Returned:
                returncode=0
            def reader(command,**kwargs):
                self.assertIn('close_gaussian_screen.R',command[2])
                target=root/'results';target.mkdir()
                closeout.write(target/'report.json',dict(status='READY_FOR_PROTOCOL_AGREEMENT_UNSCORED',
                    qualified_cases=18))
                return Returned()
            with patch.object(closeout,'batch_state',side_effect=states),\
                 patch.object(closeout.time,'sleep'),patch.object(closeout.subprocess,'run',side_effect=reader) as run:
                closeout.watch(root)
                self.assertEqual(run.call_count,1)
            report=closeout.read(root/'execution_receipt.json')
            self.assertEqual(report['new_fits_started'],0)
            self.assertFalse(report['scoring_performed'])

    def test_wait_timeout_leaves_the_existing_batch_untouched(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root=Path(directory);dummy=root/'batch.json';closeout.write(dummy,{})
            closeout.write(root/'plan.json',dict(code=[],batch_manifest=closeout.ref(dummy),
                maximum_wait_seconds=0,poll_seconds=60))
            with patch.object(closeout,'batch_state',return_value=dict(terminal=False,phase='RUNNING',counts={})),\
                 patch.object(closeout.subprocess,'run') as run:
                closeout.watch(root);run.assert_not_called()
            self.assertEqual(closeout.read(root/'status.json')['phase'],'WAIT_LIMIT_REQUIRES_REVIEW')


if __name__=='__main__':unittest.main()
