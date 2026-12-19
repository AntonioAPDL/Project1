"""Changed finite-scope orchestration only; no model fits or outcome-based tuning."""
import copy
import csv
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
import overnight_calibration as n
POLICY=n.ROOT/'overnight_calibration_policy_20261218_r01/policy.json'
APPROVAL=POLICY.parent/'owner_approval.json'

class OvernightTests(unittest.TestCase):
 def test_approval_rejects_scope_expansion(self):
  a,p=n.approval_check(APPROVAL,n.ref(POLICY));self.assertEqual(len(p['origins']),21)
  self.assertEqual(len(set(p['origins'])-set(p['screen_origins'])),15)
  with tempfile.TemporaryDirectory(dir=REPO) as d:
   f=Path(d)/'a.json'
   for key,value in [('maximum_new_fits',31),('bounded_completion_fitting_authorized',False),
    ('assessment_scoring_authorized',True),('automatic_retry_authorized',True),('AL_exAL_fitting_authorized',True)]:
    changed=copy.deepcopy(a);changed[key]=value;n.write(f,changed)
    with self.assertRaisesRegex(ValueError,'EXACT_OVERNIGHT_APPROVAL'):n.approval_check(f,n.ref(POLICY))

 def test_all_structure_date_lambda_handoffs_match_R_without_fits(self):
  policy=n.read(POLICY);template=n.read(policy['inherited_template']['path']);cases=[]
  for o in set(policy['origins'])-set(policy['screen_origins']):
   for structure,(recipe,_) in n.screen.RECIPES.items():
    for lam in (.95,.97,.99):
     row=dict(origin=o,structure=structure,recipe=recipe,**{'lambda':lam})
     cases.append(dict(row=row,expected=n.materialize(template,row,policy['carry_in'])))
  with tempfile.TemporaryDirectory(dir=REPO) as d:
   f=Path(d)/'cases.json';n.write(f,dict(template=template,carry=policy['carry_in'],cases=cases))
   script="""source('R/calibration/first_gaussian_job.R');source('R/calibration/calibration_completion_job.R');
   x<-fg_read(commandArgs(TRUE)[1]);for(v in x$cases)stopifnot(identical(v$expected,gcc_expected_case(x$template,v$row,x$carry)));
   cat('PASS_180_HANDOFFS_ZERO_FITS\\n')"""
   result=subprocess.run(['Rscript','--vanilla','-e',script,str(f)],cwd=REPO,capture_output=True,text=True,timeout=90)
   self.assertEqual(result.returncode,0,result.stdout+result.stderr);self.assertIn('PASS_180',result.stdout)

 def fixture(self,root):
  policy=n.read(POLICY);original=n.read(policy['source_proposal']['path'])
  old=n.read_csv(n.read(original['prior_scoring_plan']['path'])['cases']['path'])
  old_by={(x['candidate'],x['origin']):x for x in old}
  directory=root/'source';(directory/'comparison/closeout').mkdir(parents=True)
  shutil.copyfile(original['prior_registry']['path'],directory/'comparison/closeout/forecast_registry.rds')
  n.write(directory/'execution_receipt.json',dict(phase=n.runner.SUCCESS))
  p=directory/'scoring_plan.json';n.write(p,dict(protocol=policy['source_protocol']))
  report=dict(cases_scored=72,forecast_files_unchanged=True,future_assessment_outcomes_used=False,
    nomination_is_final_study_selection=False,provisional_nominees=['N-M-T1-P0-L97','N-M-T1-P0-L99'],
    primary_winner='N-M-T1-P0-L99',protocol=n.ref(p))
  rp=directory/'report.json';n.write(rp,report)
  n.write(directory/'comparison_receipt.json',dict(phase='COMPLETE_SCORED_PROVISIONAL_NOMINATION',report=n.ref(rp)))
  fields=['candidate','origin','record_dir','state','variant','run_id']
  with (directory/'comparison/closeout/case_registry.csv').open('w',newline='') as stream:
   w=csv.DictWriter(stream,fieldnames=fields);w.writeheader()
   for candidate in policy['allowed_candidates']:
    for origin in policy['screen_origins']:
     saved=old_by.get((candidate,origin),old_by[('N-M-T1-P0-L97',origin)])
     w.writerow(dict(candidate=candidate,origin=origin,record_dir=saved['record_dir'],state='READBACK_PASSED_UNSCORED',variant='N-M-T1',run_id=f'{candidate}-{origin}'))
  return directory,policy

 def test_partition_and_bilingual_batch_validation_no_fits(self):
  with tempfile.TemporaryDirectory(dir=REPO) as d:
   root=Path(d);source,policy=self.fixture(root)
   with patch.object(n,'SOURCE',source),patch.object(n,'make_policy',return_value=policy):
    p=n.build(n.ref(POLICY));self.assertEqual((p['new_count'],p['reused_count'],p['total_count']),(30,12,42))
    self.assertTrue(all(x['origin'] not in policy['screen_origins'] for x in p['jobs'] if x['action']=='proposed_new_fit'))
    proposal=root/'proposal.json';n.write(proposal,p)
    a=n.read(APPROVAL);a['batch_proposal']=n.ref(proposal);ap=root/'approval.json';n.write(ap,a)
    n.validate(ap)
    class Detached:pid=999999999
    with patch.object(n.subprocess,'Popen',return_value=Detached()) as spawn, patch.object(n.subprocess,'check_output',return_value='fixture\n'):
     result=n.launch(ap,root/'batch');self.assertEqual(result['new_fits'],30);self.assertEqual(spawn.call_count,1)
     with self.assertRaisesRegex(ValueError,'COMPLETION_ALREADY_CLAIMED'):n.launch(ap,root/'duplicate')
    m=n.read(root/'batch/manifest.json');self.assertFalse(any(Path(x['fit_claim']).exists() for x in m['cases']))
    script="""source('R/calibration/first_gaussian_job.R');source('R/calibration/calibration_completion_job.R');
    b<-fg_read(file.path(commandArgs(TRUE)[1],'manifest.json'));for(x in b$cases)gcc_validate_case(fg_read(file.path(x$runtime,'manifest.json')));
    cat('PASS_30_CASE_BINDINGS_ZERO_FITS\\n')"""
    result=subprocess.run(['Rscript','--vanilla','-e',script,str(root/'batch')],cwd=REPO,capture_output=True,text=True,timeout=180)
    self.assertEqual(result.returncode,0,result.stdout+result.stderr);self.assertIn('PASS_30',result.stdout)
    n.write(source/'execution_receipt.json',dict(phase='HOLD_REQUIRES_REVIEW'))
    with self.assertRaisesRegex(ValueError,'SOURCE_FIT_HOLD'):n.source_ready()

 def test_pending_source_with_dead_controller_stops(self):
  with tempfile.TemporaryDirectory(dir=REPO) as d:
   with patch.object(n,'SOURCE',Path(d)),patch.object(n.runner,'status',return_value=dict(controller_alive=False)):
    with self.assertRaisesRegex(ValueError,'SOURCE_CONTROLLER_NOT_HEALTHY'):n.source_ready()

if __name__=='__main__':unittest.main()
