"""Offline scope/dispatch and cross-language handoff tests; never fit models."""
import copy
import gzip
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
import covariate_screen as c
import prepare_covariate_carry_in as carry

class CovariateScreenTests(unittest.TestCase):
    def test_proposal_keeps_exact_grid_reuse_and_prior_controls(self):
        p=c.build();t=c.read(p['inherited_template']['path'])
        self.assertEqual(p['counts'],dict(total=72,reuse=18,new=54))
        self.assertEqual(len({x['case_id'] for x in p['jobs']}),72)
        for row in p['jobs']:
            case=c.materialize(t,row,p['carry_in']);n=len(c.RECIPES[row['structure']][1])
            self.assertEqual(case['feature_names'],c.RECIPES[row['structure']][1])
            self.assertEqual(case['expected_forecast_state_dimensions'],[22+2*n]*8+[15+2*n]*20)
            actual=copy.deepcopy(case['effective_constants']);expected=copy.deepcopy(t['effective_constants'])
            actual.pop('lambda');expected.pop('lambda')
            actual['direct_regression'].pop('feature_names');expected['direct_regression'].pop('feature_names')
            self.assertEqual(actual,expected)
        self.assertFalse(p['fitting_authorized'])

    def test_launch_gate_duplicate_prevention_and_54_python_R_bindings(self):
        class Detached:pid=999999999
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);proposal=root/'proposal';c.prepare(proposal)
            approval=c.read(proposal/'approval_template.json');ap=root/'fixture_approval.json'
            c.write(ap,approval)
            with self.assertRaisesRegex(ValueError,'EXPLICIT_54'):
                c.launch(ap,root/'denied')
            self.assertFalse((root/'denied').exists())
            approval.update(bounded_screen_fitting_authorized=True,carry_in_scope_adopted=True,
                            saved_calibration_scoring_authorized=True)
            c.write(ap,approval)
            with patch.object(c.subprocess,'Popen',return_value=Detached()) as spawn,\
                 patch.object(c.subprocess,'check_output',return_value='fixture\n'):
                c.launch(ap,root/'batch')
                self.assertEqual(spawn.call_count,1)
                m=c.read(root/'batch/manifest.json')
                self.assertEqual(len(m['cases']),54)
                self.assertEqual(m['reused_count'],18)
                self.assertTrue(all('-P0-' not in x['case_id'] for x in m['cases']))
                self.assertTrue(all(not Path(x['fit_claim']).exists() for x in m['cases']))
                with self.assertRaisesRegex(ValueError,'BATCH_ALREADY_CLAIMED'):
                    c.launch(ap,root/'duplicate')
            code='''source('R/calibration/first_gaussian_job.R');
source('R/calibration/covariate_screen_job.R');
source('R/calibration/shared_gaussian_consumer.R');
owner<-shared_gaussian_owner(getwd());
b<-fg_read(file.path(commandArgs(TRUE)[1],'manifest.json'));
for(x in b$cases) {v<-gcs_validate_case(fg_read(file.path(x$runtime,'manifest.json')));
fg_constants(owner,v$proposal,getwd())};
cat('PASS_ALL_54_PYTHON_R_BINDINGS_ZERO_FITS\\n')'''
            r=subprocess.run(['Rscript','--vanilla','-e',code,str(root/'batch')],cwd=REPO,
                capture_output=True,text=True,timeout=180)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertIn('PASS_ALL_54',r.stdout)
            # Every explicit denial must be present and false; no missing flags.
            for key in c.DENIED:
                changed=copy.deepcopy(approval);changed.pop(key);c.write(ap,changed)
                with self.assertRaisesRegex(ValueError,'EXPLICIT_54'):c.validate(ap)

    def test_dispatch_uses_54_limit_and_stops_remaining_on_hold(self):
        for fail in (False,True):
            with tempfile.TemporaryDirectory() as d:
                root=Path(d);cases=[];spawned=[]
                for i in range(54):
                    path=root/str(i);path.mkdir()
                    cases.append(dict(case_id=str(i),origin='2021-01-23',**{'lambda':.97},runtime=str(path)))
                approval=root/'fixture.json';c.write(approval,{})
                c.write(root/'manifest.json',dict(approval=c.ref(approval),code=[],cases=cases,
                    reused_count=18,retained_MiB_batch=4096,controller_script='scripts/covariate_screen.py'))
                class Child:
                    returncode=0
                    def __init__(self,command,**kwargs):
                        path=Path(command[-1]);spawned.append(path.name)
                        phase='COMPLETE_HOLD_NUMERICAL_REVIEW' if fail and path.name=='0' else c.runner.SUCCESS
                        c.write(path/'execution_receipt.json',dict(phase=phase))
                    def poll(self):return 0
                    def terminate(self):pass
                    def wait(self,**kwargs):return 0
                with patch.object(c.runner.subprocess,'Popen',Child),patch.object(c.runner.time,'sleep'),\
                     patch.object(c.runner.signal,'signal'),patch.object(c.runner,'resource_problem',return_value=None):
                    c.runner.control(root,validator=lambda _:None)
                r=c.read(root/'execution_receipt.json')
                self.assertEqual(len(spawned),4 if fail else 54)
                self.assertEqual(r['qualified_total'],21 if fail else 72)
                self.assertEqual(r['not_started'],50 if fail else 0)
                self.assertEqual(r['active_jobs'],0)

    def test_native_carry_parser_accepts_separator_rejects_missing_and_metadata_changes(self):
        # Public retained data only; never contact NASA or load credentials.
        raw=gzip.decompress((c.ROOT/'covariate_carry_in_20261218_r01/native_precipitation.csv.gz').read_bytes())
        r=carry.decode(raw)
        self.assertEqual(r['service_rows'],144)
        self.assertEqual([x['physical_value'] for x in r['daily'][:3]],['17.0155','3.1823','9.9162'])
        for bad in (raw.replace(b'NLDAS_FORA0125_H.2.0',b'NLDAS_FORA0125_H.9.0'),
                    b'\n'.join(raw.splitlines()[:-1])+b'\n'):
            with self.assertRaises((ValueError,AssertionError)):carry.decode(bad)

if __name__=='__main__':unittest.main()
