"""Reviewed restart scope and cross-language checks without model fitting."""
import copy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
import covariate_recovery as r
APPROVAL=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariate_recovery_authorization_20261218_r01/owner_approval.json')

class RecoveryTests(unittest.TestCase):
    def test_approved_partition_and_scope_are_exact(self):
        a,p=r.validate(APPROVAL);rp=r.read(a['recovery_proposal']['path'])
        self.assertEqual([len(rp[k]) for k in ('completed_new_to_preserve','interrupted_cases_to_restart_once','unstarted_cases_to_continue')],[12,4,38])
        with tempfile.TemporaryDirectory(dir=REPO) as d:
            path=Path(d)/'approval.json'
            for k,v in [('maximum_recovery_cases',43),('maximum_reviewed_restarts',5),
                        ('four_reviewed_restarts_authorized',False),('automatic_retry_authorized',True),
                        ('assessment_scoring_authorized',True)]:
                changed=copy.deepcopy(a);changed[k]=v;r.write(path,changed)
                with self.assertRaisesRegex(ValueError,'EXACT_RECOVERY_APPROVAL'):r.validate(path)

    def test_42_case_launch_bindings_and_duplicate_prevention_without_fitting(self):
        class Detached:pid=999999999
        with tempfile.TemporaryDirectory(dir=REPO) as d:
            root=Path(d);runtime=root/'recovery'
            with patch.object(r.subprocess,'Popen',return_value=Detached()) as spawn,\
                 patch.object(r.subprocess,'check_output',return_value='fixture\n'):
                result=r.launch(APPROVAL,runtime)
                self.assertEqual(result['reused'],30);self.assertEqual(result['reviewed_restarts'],4)
                self.assertEqual(spawn.call_count,1)
                m=r.read(runtime/'manifest.json')
                self.assertEqual(len(m['cases']),42)
                self.assertEqual(sum(x['reviewed_restart'] for x in m['cases']),4)
                self.assertTrue(all(not Path(x['fit_claim']).exists() for x in m['cases']))
                rp=r.read(m['recovery_proposal']['path'])
                self.assertFalse(set(x['case_id'] for x in m['cases']) & set(x['case_id'] for x in rp['completed_new_to_preserve']))
                with self.assertRaisesRegex(ValueError,'RECOVERY_ALREADY_CLAIMED'):
                    r.launch(APPROVAL,root/'second')
            code='''source('R/calibration/first_gaussian_job.R');
source('R/calibration/covariate_screen_job.R');
b<-fg_read(file.path(commandArgs(TRUE)[1],'manifest.json'));
for(x in b$cases)gcs_validate_case(fg_read(file.path(x$runtime,'manifest.json')));
cat('PASS_42_REVIEWED_RECOVERY_BINDINGS_ZERO_FITS\\n')'''
            result=subprocess.run(['Rscript','--vanilla','-e',code,str(runtime)],cwd=REPO,
                capture_output=True,text=True,timeout=180)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertIn('PASS_42',result.stdout)

    def test_recovery_dispatch_stops_after_a_new_hold(self):
        for failure in (False,True):
            with tempfile.TemporaryDirectory(dir=REPO) as d:
                root=Path(d);cases=[];spawned=[];ap=root/'fixture_approval.json';r.write(ap,{})
                for i in range(42):
                    path=root/str(i);path.mkdir()
                    cases.append(dict(case_id=str(i),origin='2021-03-24',**{'lambda':.97},runtime=str(path)))
                r.write(root/'manifest.json',dict(approval=r.ref(ap),code=[],cases=cases,reused_count=30,
                  retained_MiB_batch=4096,controller_script='scripts/covariate_recovery.py'))
                class Child:
                    returncode=0
                    def __init__(self,cmd,**kwargs):
                        p=Path(cmd[-1]);spawned.append(p.name)
                        r.write(p/'execution_receipt.json',dict(phase='COMPLETE_HOLD_NUMERICAL_REVIEW' if failure and p.name=='0' else r.runner.SUCCESS))
                    def poll(self):return 0
                    def terminate(self):pass
                    def wait(self,**kwargs):return 0
                with patch.object(r.runner.subprocess,'Popen',Child),patch.object(r.runner.time,'sleep'),\
                     patch.object(r.runner.signal,'signal'),patch.object(r.runner,'resource_problem',return_value=None):
                    r.runner.control(root,validator=lambda _:None)
                s=r.read(root/'execution_receipt.json')
                self.assertEqual(len(spawned),4 if failure else 42)
                self.assertEqual(s['qualified_total'],33 if failure else 72)
                self.assertEqual(s['not_started'],38 if failure else 0)
                self.assertEqual(s['active_jobs'],0)

if __name__=='__main__':unittest.main()
