import copy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import gaussian_screen as screen


class ScreenExecutionTests(unittest.TestCase):
    def test_exact_batch_approval_and_origin_sources(self):
        approval,proposal=screen.validate(ROOT/'config/gaussian_screen_approval_20261217.json')
        self.assertEqual(approval['maximum_new_fits'],17)
        template=screen.read(proposal['inherited_template']['path'])
        for origin in proposal['screening_origins']:
            refs=screen.input_refs(template,origin)
            self.assertEqual(len(refs),15)
            for ref in refs:screen.checked(ref)
            self.assertTrue(any(origin in x['path'] for x in refs))

    def test_unapproved_and_expanded_scopes_are_rejected_before_creation(self):
        baseline=screen.read(ROOT/'config/gaussian_screen_approval_20261217.json')
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            path=Path(directory)/'approval.json'
            for key,value in [('maximum_new_fits',18),('bounded_screen_fitting_authorized',False),
                              ('assessment_scoring_authorized',True),('automatic_retry_authorized',True)]:
                approval=copy.deepcopy(baseline);approval[key]=value;screen.write(path,approval)
                with self.assertRaisesRegex(ValueError,'APPROVAL_SCOPE'):
                    screen.launch(path,Path(directory)/'must-not-exist')
                self.assertFalse((Path(directory)/'must-not-exist').exists())

    def test_launch_binds_17_cases_and_blocks_duplicate_without_running_workers(self):
        class Detached:
            pid=999999
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            parent=Path(directory);runtime=parent/'batch'
            with patch.object(screen.subprocess,'Popen',return_value=Detached()) as spawn,\
                 patch.object(screen.subprocess,'check_output',return_value='fixture\n'):
                result=screen.launch(ROOT/'config/gaussian_screen_approval_20261217.json',runtime)
                self.assertEqual(result['new_fits_authorized'],17)
                self.assertEqual(spawn.call_count,1)
                manifest=screen.read(runtime/'manifest.json')
                self.assertEqual(len(manifest['cases']),17)
                self.assertNotIn('N-M-T1-P0-L97-2021-01-23',[x['case_id'] for x in manifest['cases']])
                for case in manifest['cases']:
                    proposal=screen.read(case['proposal']['path'])
                    self.assertEqual(proposal['origin'],case['origin'])
                    self.assertEqual(proposal['effective_constants']['lambda'],case['lambda'])
                    self.assertFalse(Path(case['fit_claim']).exists())
                with self.assertRaisesRegex(ValueError,'BATCH_ALREADY_CLAIMED'):
                    screen.launch(ROOT/'config/gaussian_screen_approval_20261217.json',parent/'second')
                self.assertEqual(spawn.call_count,1)
            # Validate the actual Python-written JSON through the R worker's
            # exact approval/inheritance reader. No driver or data array loads.
            code = ('source("R/calibration/first_gaussian_job.R");'
                    'source("R/calibration/gaussian_screen_job.R");'
                    'b<-fg_read(file.path(commandArgs(TRUE)[1],"manifest.json"));'
                    'for(x in b$cases)gs_validate_case(fg_read(file.path(x$runtime,"manifest.json")));'
                    'cat("ALL_17_PYTHON_R_CASE_BINDINGS_PASS\\n")')
            result=screen.subprocess.run(['Rscript','--vanilla','-e',code,str(runtime)],
                cwd=ROOT,stdout=screen.subprocess.PIPE,stderr=screen.subprocess.STDOUT,
                text=True,timeout=120)
            self.assertEqual(result.returncode,0,result.stdout)
            self.assertIn('ALL_17_PYTHON_R_CASE_BINDINGS_PASS',result.stdout)

    def dispatch_fixture(self,parent,failure=False):
        runtime=parent/'batch';runtime.mkdir();cases=[]
        for i in range(17):
            path=runtime/str(i);path.mkdir()
            cases.append(dict(case_id=str(i),origin='2021-01-23',**{'lambda':.95},runtime=str(path)))
        screen.write(runtime/'manifest.json',dict(approval=screen.ref(ROOT/'config/gaussian_screen_approval_20261217.json'),
            code=[],cases=cases))
        spawned=[]
        class Child:
            returncode=0
            def __init__(self,command,**kwargs):
                path=Path(command[-1]);spawned.append(path.name)
                phase='COMPLETE_HOLD_NUMERICAL_REVIEW' if failure and path.name=='0' else screen.SUCCESS
                screen.write(path/'execution_receipt.json',dict(phase=phase))
            def poll(self):return 0
            def terminate(self):pass
            def wait(self,**kwargs):return 0
        with patch.object(screen.subprocess,'Popen',Child),patch.object(screen.time,'sleep'),\
             patch.object(screen.signal,'signal'),patch.object(screen,'resource_problem',return_value=None):
            screen.control(runtime)
        return spawned,screen.read(runtime/'execution_receipt.json')

    def test_dispatch_holds_remaining_queue_after_failure(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            spawned,receipt=self.dispatch_fixture(Path(directory),failure=True)
            self.assertEqual(len(spawned),4)
            self.assertEqual(receipt['phase'],'HOLD_REQUIRES_REVIEW')
            self.assertEqual(receipt['qualified_total'],4)  # three new plus one reused
            self.assertEqual(receipt['not_started'],13)
            self.assertEqual(receipt['active_jobs'],0)
            self.assertEqual(receipt['held_or_failed'],1)

    def test_success_finishes_exact_queue_without_scoring(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            spawned,receipt=self.dispatch_fixture(Path(directory))
            self.assertEqual(len(spawned),17)
            self.assertEqual(receipt['qualified_total'],18)
            self.assertEqual(receipt['remaining_to_qualify'],0)
            self.assertEqual(receipt['phase'],screen.SUCCESS)
            self.assertFalse(receipt['calibration_selection_performed'])

    def test_dead_controller_is_never_reported_healthy(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            path=Path(directory)
            screen.write(path/'launch.json',dict(controller_pid=999999999))
            screen.write(path/'status.json',dict(phase='RUNNING'))
            self.assertEqual(screen.status(path)['phase'],'STALE_CONTROLLER_REQUIRES_REVIEW')


if __name__=='__main__':unittest.main()
