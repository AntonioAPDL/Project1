"""Focused quality-policy and saved-score extraction checks; zero fitting."""
import csv,json,sys,tempfile,unittest
from pathlib import Path
REPO=Path(__file__).resolve().parents[2];sys.path.insert(0,str(REPO/'scripts'))
import usgs_verification_revision as u
import score_gaussian_screen as scoring
from qualify_precalibration import write,ref

class VerificationRevisionTests(unittest.TestCase):
 def test_quality_policy(self):
  for flag in [None,[],['REVISED']]:self.assertTrue(u.accepted_quality(json.dumps(dict(approval_status='Approved',qualifier=flag))))
  for status,flag in [('Provisional',None),('Approved',['ESTIMATED']),('Approved',['REVISED','ESTIMATED']),('Approved',['unknown'])]:
   self.assertFalse(u.accepted_quality(json.dumps(dict(approval_status=status,qualifier=flag))))
 def test_native_reintegration_and_independent_coverage(self):
  import gzip
  d=u.day_review(u.points(json.loads(gzip.open(u.DEC,'rt').read())),'2021-12-13')
  self.assertTrue(d['all_samples_approved_unflagged_or_revised'])
  self.assertAlmostEqual(float(d['mean_discharge_cms']),53.15268259976135,places=10)
  october=u.points(json.loads((u.ROOT/'continuous.response.json').read_text()))
  for day in ['2021-10-19','2021-10-20']:self.assertFalse(u.day_review(october,day)['candidate_complete'])
 def test_revision_is_explicitly_required_for_extraction(self):
  release=u.read(u.ROOT/'release.json');plan=u.read(u.SOURCE/'03_pairs/scoring/plan.json')
  plan.update(gauge=release['gauge'],verification_release=u.ref(u.ROOT/'release.json'))
  with tempfile.TemporaryDirectory(dir=REPO) as tmp:
   root=Path(tmp);good=root/'good';good.mkdir();scoring.extract_observations(plan,good)
   with (good/'observations/2021-11-19.csv').open() as f:rows=list(csv.DictReader(f))
   row=next(r for r in rows if r['target_date']=='2021-12-13')
   self.assertEqual(row['eligible'],'TRUE');self.assertAlmostEqual(float(row['observed_raw']),53.15268259976135)
   bad=dict(plan);bad.pop('verification_release');d=root/'bad';d.mkdir()
   with self.assertRaises(ValueError):scoring.extract_observations(bad,d)
 def test_only_declared_value_changes_and_old_masks_preserved(self):
  release=u.read(u.ROOT/'release.json')
  with Path(release['gauge']['path']).open() as f:new=list(csv.DictReader(f))
  old={}
  with u.GAUGE.open() as f:
   for r in csv.DictReader(f):
    if r['date']>max(x['date'] for x in new):break
    old[r['date']]=r
  changed=[r['date'] for r in new if r['gauge_cms']!=old[r['date']]['gauge_cms'] or r['gauge_observed']!=old[r['date']]['gauge_observed']]
  self.assertEqual(changed,['2021-12-13']);self.assertEqual(release['eligible_cases'],586)
  self.assertFalse(release['training_inputs_changed']);self.assertFalse(release['assessment_outcomes_read'])

class FollowupScopeTests(unittest.TestCase):
 def test_exact_followup_and_R_scope_zero_fits(self):
  import subprocess
  with tempfile.TemporaryDirectory(dir=REPO) as tmp:
   root=Path(tmp);u.prepare(root/'policy');approval=root/'policy/owner_approval.json'
   a,p=u.ds.validate(approval)
   bad=dict(a,maximum_verification_followup_fits=67);write(root/'bad.json',bad)
   with self.assertRaises(ValueError):u.ds.validate(root/'bad.json')
   row=dict(case_id='BINDING_ONLY_NEVER_FIT',structure='PI',origin=u.ds.SCREEN[0],profile='D0p9995',
       discounts=u.ds.profiles('D')['D0p9995'],**{'lambda':.995},fit_claim=str(root/'NEVER_FIT'))
   template=u.read(p['inherited_template']['path']);write(root/'proposal.json',u.ds.materialize(template,row,p['carry_in']))
   row.update(proposal=ref(root/'proposal.json'),input_refs=[ref(root/'policy/policy.json')])
   b=dict(kind='approved_discount_batch_v1',approval=ref(approval),policy=a['policy'],code=p['code'],cases=[row],git_revision=p['git_revision'])
   write(root/'batch.json',b)
   m=dict(kind='approved_discount_case_v1',case_id=row['case_id'],batch_manifest=ref(root/'batch.json'),approval=ref(approval),code=p['code'],proposal=row['proposal'],input_refs=row['input_refs'],fit_claim=row['fit_claim'],git_revision=p['git_revision'])
   write(root/'case.json',m)
   script="source('R/calibration/first_gaussian_job.R');source('R/calibration/calibration_completion_job.R');source('R/calibration/discount_screen_job.R');ds_validate_case(fg_read(commandArgs(TRUE)[1]));cat('PASS_ZERO_FITS')"
   r=subprocess.run(['Rscript','--vanilla','-e',script,str(root/'case.json')],cwd=REPO,capture_output=True,text=True,timeout=90)
   self.assertEqual(r.returncode,0,r.stdout+r.stderr);self.assertFalse(Path(row['fit_claim']).exists())

if __name__=='__main__':unittest.main()
