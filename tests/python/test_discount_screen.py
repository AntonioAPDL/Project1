"""Finite grid, source binding and approval negative checks; no model fits."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
import discount_screen as ds

class DiscountScreenTests(unittest.TestCase):
 def test_counts_and_identity(self):
  self.assertEqual(len(ds.profiles('TSD')),10)
  self.assertEqual(len(ds.profiles('TSDZPB')),22)
  self.assertEqual(6*22+24+30+36+30,252)
  ids=[ds.candidate_id(k,l) for k in ['BASE',*ds.profiles('TSDZPB')] for l in [.97,.99,.995,.999]]
  self.assertEqual(len(ids),len(set(ids)))
 def test_cross_language_and_native_constants(self):
  prep=ds.read(ds.PREP);template=ds.read(prep['inherited_template']['path'])
  with tempfile.TemporaryDirectory(dir=REPO) as tmp:
   path=Path(tmp)/'cases.json';cases=[]
   for structure in ['PI','PAI']:
    for name,discounts in {'BASE':ds.BASE,**ds.profiles('TSDZPB')}.items():
     for lam in [.97,.99,.995,.999]:
      row=dict(structure=structure,origin=ds.SCREEN[0],profile=name,discounts=discounts,**{'lambda':lam})
      cases.append(dict(row=row,proposal=ds.materialize(template,row,prep['carry_in'])))
   ds.write(path,dict(template=prep['inherited_template'],carry=prep['carry_in'],cases=cases))
   result=subprocess.run(['Rscript','--vanilla',str(REPO/'tests/check_discount_native_binding.R'),str(REPO),str(path)],
      cwd=REPO,text=True,capture_output=True,timeout=180)
   self.assertEqual(result.returncode,0,result.stdout+result.stderr)
 def test_exact_approval_and_duplicate_schedule(self):
  with tempfile.TemporaryDirectory(dir=REPO) as tmp:
   root=Path(tmp);ds.prepare(root/'prepared');a=ds.read(root/'prepared/owner_approval.json')
   ds.validate(root/'prepared/owner_approval.json')
   for key,value in [('maximum_new_fits',253),('automatic_retry_authorized',True),
                     ('assessment_scoring_authorized',True),('bounded_fitting_authorized',False)]:
    bad=dict(a);bad[key]=value;ds.write(root/'bad.json',bad)
    with self.assertRaises(ValueError):ds.validate(root/'bad.json')
   class Child:pid=999999999
   with patch.object(ds.subprocess,'Popen',return_value=Child()):
    ds.schedule(root/'scheduled',root/'prepared/owner_approval.json')
    with self.assertRaisesRegex(ValueError,'ALREADY_SCHEDULED'):
     ds.schedule(root/'duplicate',root/'prepared/owner_approval.json')


class WorkerBindingTests(unittest.TestCase):
 def test_actual_R_scope_rejects_revision_and_setting_changes(self):
  with tempfile.TemporaryDirectory(dir=REPO) as tmp:
   root=Path(tmp);ds.prepare(root/'policy',resolve=True,continuation=True)
   policy=ds.read(root/'policy/policy.json');approval=ds.ref(root/'policy/owner_approval.json')
   prep=ds.read(ds.PREP);template=ds.read(prep['inherited_template']['path'])
   row=dict(case_id='SYNTHETIC_BINDING_ONLY',structure='PI',origin=ds.SCREEN[0],profile='D0p9995',
      discounts=ds.profiles('D')['D0p9995'],**{'lambda':.995},fit_claim=str(root/'NEVER_FIT'))
   ds.write(root/'proposal.json',ds.materialize(template,row,prep['carry_in']))
   row.update(proposal=ds.ref(root/'proposal.json'),input_refs=[ds.ref(root/'policy/policy.json')])
   b=dict(kind='approved_discount_batch_v1',approval=approval,policy=policy and ds.ref(root/'policy/policy.json'),
      code=policy['code'],cases=[row],git_revision=policy['git_revision'])
   ds.write(root/'batch.json',b)
   m=dict(kind='approved_discount_case_v1',case_id=row['case_id'],batch_manifest=ds.ref(root/'batch.json'),
     approval=approval,code=policy['code'],proposal=row['proposal'],input_refs=row['input_refs'],
     fit_claim=row['fit_claim'],git_revision=policy['git_revision'])
   ds.write(root/'case.json',m)
   script="""source('R/calibration/first_gaussian_job.R');source('R/calibration/calibration_completion_job.R');
   source('R/calibration/discount_screen_job.R');m<-fg_read(commandArgs(TRUE)[1]);ds_validate_case(m);
   bad<-m;bad$git_revision<-NULL;stopifnot(inherits(tryCatch({ds_validate_case(bad);NULL},error=function(e)e),'error'));
   bad<-m;bad$case_id<-'undeclared';stopifnot(inherits(tryCatch({ds_validate_case(bad);NULL},error=function(e)e),'error'));
   cat('PASS_SCOPE_BINDING_AND_NEGATIVE_CHECKS_ZERO_FITS\\n')"""
   result=subprocess.run(['Rscript','--vanilla','-e',script,str(root/'case.json')],cwd=REPO,
                         capture_output=True,text=True,timeout=60)
   self.assertEqual(result.returncode,0,result.stdout+result.stderr)
   self.assertFalse(Path(row['fit_claim']).exists())

class ResolutionTests(unittest.TestCase):
 def test_exact_complete_profile_disposition_and_guard(self):
  inventory=ds.resolution_inventory()
  self.assertEqual((len(inventory['qualified_cases']),len(inventory['excluded_cases'])),(54,6))
  self.assertEqual(sum(x['attempted'] for x in inventory['excluded_cases']),4)
  profile_names={x['profile'] for x in inventory['qualified_cases']}
  self.assertEqual(len(profile_names),9)
  self.assertNotIn('D0p995',ds.permitted_profiles({'resolution':inventory},'TSDZPB'))
  self.assertEqual(len(ds.permitted_profiles({'resolution':inventory},'TSD')),9)
  with tempfile.TemporaryDirectory(dir=REPO) as tmp:
   root=Path(tmp);p=root/'cases/example/native_progress.log';p.parent.mkdir(parents=True)
   p.write_text('\n'.join(f'[gamsig_progress] iter={i} cov_cap_clipped=1000' for i in [3,4,5]))
   self.assertEqual(ds.persistent_cap_event(root)['case_id'],'example')
   p.write_text('\n'.join(f'[gamsig_progress] iter={i} cov_cap_clipped=0 cov_floor_clipped=1000' for i in [3,4,5]))
   self.assertIsNone(ds.persistent_cap_event(root))
   p.write_text('\n'.join(f'[gamsig_progress] iter={i} cov_cap_clipped=1000' for i in [3,3,4]))
   self.assertIsNone(ds.persistent_cap_event(root))
 def test_resolution_approval_cannot_widen_or_restore_excluded_profile(self):
  with tempfile.TemporaryDirectory(dir=REPO) as tmp:
   root=Path(tmp);ds.prepare(root/'policy',resolve=True)
   a=ds.read(root/'policy/owner_approval.json');ds.validate(root/'policy/owner_approval.json')
   for key,value in [('reviewed_disposition_authorized',False),('maximum_additional_fits',193)]:
    changed=dict(a);changed[key]=value;ds.write(root/'bad.json',changed)
    with self.assertRaises(ValueError):ds.validate(root/'bad.json')
   p=ds.read(root/'policy/policy.json');p['resolution']['excluded_profiles']=[]
   ds.write(root/'bad_policy.json',p);changed=dict(a,policy=ds.ref(root/'bad_policy.json'));ds.write(root/'bad.json',changed)
   with self.assertRaises(ValueError):ds.validate(root/'bad.json')

class ContinuationTests(unittest.TestCase):
 def test_inventory_and_approval_cannot_restore_failed_profile(self):
  inventory=ds.continuation_inventory()
  self.assertEqual(len(inventory['qualified_joint']),6)
  self.assertEqual(len(inventory['excluded_joint']),6)
  self.assertEqual(inventory['maximum_additional_fits'],108)
  with tempfile.TemporaryDirectory(dir=REPO) as tmp:
   root=Path(tmp);ds.prepare(root/'policy',resolve=True,continuation=True)
   ds.validate(root/'policy/owner_approval.json')
   a=ds.read(root/'policy/owner_approval.json')
   for key,value in [('joint_disposition_authorized',False),('continuation_maximum_new_fits',109)]:
    bad=dict(a);bad[key]=value;ds.write(root/'bad.json',bad)
    with self.assertRaises(ValueError):ds.validate(root/'bad.json')
   p=ds.read(root/'policy/policy.json');p['continuation']['excluded_profiles']=[]
   ds.write(root/'bad_policy.json',p);ds.write(root/'bad.json',dict(a,policy=ds.ref(root/'bad_policy.json')))
   with self.assertRaises(ValueError):ds.validate(root/'bad.json')
 def test_saved_catalogue_and_joint_readback_zero_fits(self):
  with tempfile.TemporaryDirectory(dir=REPO) as tmp:
   root=Path(tmp);ds.prepare(root/'policy',resolve=True,continuation=True)
   policy=ds.read(root/'policy/policy.json');out=root/'readback';out.mkdir()
   catalogue=ds.continuation_catalogue(out,root/'policy/owner_approval.json',policy,'PI')
   self.assertEqual(len(catalogue),153)
   self.assertEqual(sum(k[0]=='JTD' for k in catalogue),6)
   self.assertFalse(any(k[0]=='JTS' for k in catalogue))
   self.assertFalse(list(out.rglob('fit_claim')))
   self.assertEqual(ds.read(out/'joint_readback/report.json')['new_fits'],0)

if __name__=='__main__':unittest.main()
