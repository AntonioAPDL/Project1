"""Exact additional scope, cross-language binding and finite scheduling; zero fits."""
import copy
import csv
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
import parsimonious_followup as pi

class ParsimoniousTests(unittest.TestCase):
 def fixture(self,root):
  pi.prepare_recovery(root/'policy')
  policy=pi.read(root/'policy/policy.json');actual=Path(policy['parent_runtime'])
  parent=root/'parent';parent.mkdir()
  shutil.copyfile(actual/'batch_approval.json',parent/'batch_approval.json')
  original=pi.read(pi.read(pi.PREPARATION)['source_batch']['path'])
  shutil.copyfile(actual/'batch_proposal.json',parent/'batch_proposal.json')
  comparison=parent/'completion/comparison';(comparison/'closeout').mkdir(parents=True)
  (comparison/'scoring').mkdir()
  pi.write(parent/'completion/comparison_receipt.json',dict(fixture=True))
  shutil.copyfile(pi.read(pi.PREPARATION)['original_protocol']['path'],comparison/'scoring/plan.json')
  rows=pi.previous.read_csv(original['source_registry']['path'])
  with (comparison/'closeout/case_registry.csv').open('w',newline='') as stream:
   fields=list(rows[0]);writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
   for candidate in pi.CANDIDATES[:2]:
    saved=next(x for x in rows if x['candidate']==candidate)
    for origin in original['origins']:
     row=dict(saved,origin=origin,run_id=f'{candidate}-{origin}');writer.writerow(row)
  # build() hashes this registry; fixtures validate handoff, not saved readback.
  (comparison/'closeout/forecast_registry.rds').write_text('explicit binding fixture only; no forecasts generated')
  policy['parent_runtime']=str(parent);pi.write(root/'policy/policy.json',policy)
  a=pi.read(root/'policy/approval_template.json');a['policy']=pi.ref(root/'policy/policy.json')
  a.update(bounded_completion_fitting_authorized=True,saved_calibration_scoring_authorized=True,reviewed_restarts_authorized=True)
  pi.write(root/'approval.json',a)
  return root/'approval.json',policy

 def test_approval_rejects_widening(self):
  with tempfile.TemporaryDirectory(dir=REPO) as d:
   root=Path(d);approval,_=self.fixture(root);a=pi.read(approval)
   pi.validate_approval(approval)
   for key,value in [('maximum_new_fits',16),('maximum_saved_forecasts',64),
      ('saved_calibration_scoring_authorized',False),('automatic_retry_authorized',True),
      ('assessment_scoring_authorized',True),('higher_lambda_authorized',True)]:
    altered=copy.deepcopy(a);altered[key]=value;pi.write(root/'bad.json',altered)
    with self.assertRaisesRegex(ValueError,'EXACT_PI_APPROVAL'):pi.validate_approval(root/'bad.json')

 def test_exact_reviewed_restart_scope(self):
  with tempfile.TemporaryDirectory(dir=REPO) as d:
   root=Path(d);approval,_=self.fixture(root);a=pi.read(approval)
   for key,value in [('maximum_reviewed_restarts',5),('maximum_unstarted_fits',12),
      ('reviewed_restarts_authorized',False),('reviewed_restart_ids',a['reviewed_restart_ids'][:-1])]:
    changed=copy.deepcopy(a);changed[key]=value;pi.write(root/'bad.json',changed)
    with self.assertRaisesRegex(ValueError,'EXACT_REVIEWED_PI_RECOVERY'):pi.validate_approval(root/'bad.json')

 def test_15_case_binding_R_and_duplicate_launch(self):
  with tempfile.TemporaryDirectory(dir=REPO) as d:
   root=Path(d);approval,_=self.fixture(root);a=pi.read(approval)
   with patch.object(pi,'parent_ready',return_value=True):
    p=pi.build(a['policy']);self.assertEqual((p['new_count'],p['reused_count'],p['total_count']),(15,48,63))
    pi.write(root/'batch_proposal.json',p);a['batch_proposal']=pi.ref(root/'batch_proposal.json');pi.write(approval,a)
    pi.validate(approval)
    class Detached:pid=999999999
    with patch.object(pi.subprocess,'Popen',return_value=Detached()) as spawn, patch.object(pi.subprocess,'check_output',return_value='1111111111111111111111111111111111111111\n'):
     pi.launch(approval,root/'batch');self.assertEqual(spawn.call_count,1)
     with self.assertRaisesRegex(ValueError,'PI_BATCH_ALREADY_CLAIMED'):pi.launch(approval,root/'duplicate')
    m=pi.read(root/'batch/manifest.json');self.assertEqual(len(m['cases']),15)
    self.assertTrue(all(not Path(x['fit_claim']).exists() for x in m['cases']))
    script="""source('R/calibration/first_gaussian_job.R');source('R/calibration/calibration_completion_job.R');
    source('R/calibration/parsimonious_job.R');b<-fg_read(file.path(commandArgs(TRUE)[1],'manifest.json'));
    for(x in b$cases)pi_validate_case(fg_read(file.path(x$runtime,'manifest.json')));
    z<-fg_read(file.path(b$cases[[1]]$runtime,'manifest.json'));z$git_revision<-NULL;
    stopifnot(inherits(tryCatch({pi_validate_case(z);NULL},error=function(e)e),'error'));
    source('R/calibration/compact_outputs.R');x<-fg_read(b$cases[[1]]$proposal$path);
    z<-fg_read(file.path(b$cases[[1]]$runtime,'manifest.json'));
    dates<-as.character(as.Date(x$origin)+1:28);d<-file.path(commandArgs(TRUE)[1],'synthetic_export');
    meta<-list(run_id='synthetic_export_only',origin=x$origin,role='calibration',variant='N-M-T1',
      decision_time=paste0(x$origin,'T23:59:00Z'),source_revision=z$git_revision,
      effective_config=list(synthetic_fixture=TRUE),seed=list(forecast=1L),status='converged',
      diagnostics_qualified=TRUE,iterations=50L,representation_kind='monte_carlo_marginals',
      forecast_adapter=list(support_policy='clip_zero'),source_refs=list(cco_file_ref(b$cases[[1]]$proposal$path)),
      input_refs=list(cco_file_ref(b$cases[[1]]$proposal$path)));
    cco_export(matrix(1,2000L,28L),dates,meta,d);
    checkpoint<-file.path(commandArgs(TRUE)[1],'checkpoint_fixture');dir.create(checkpoint);
    for(n in c('forecast_replay.rds','endpoint.rds','numerical_trace.rds'))saveRDS(list(synthetic=TRUE),file.path(checkpoint,n));
    q<-list(numerically_qualified=FALSE,warnings=list('synthetic_warning'),checks=list(sigma_extra_sweep=FALSE));
    fg_save_numerical_checkpoint(checkpoint,q,z);
    saved<-fg_read(file.path(checkpoint,'numerical_review_checkpoint.json'));
    stopifnot(identical(saved$review,q),identical(saved$source_revision,z$git_revision));
    cat('PASS_15_PI_BINDINGS_EXPORT_CHECKPOINT_ZERO_FITS\\n')"""
    result=subprocess.run(['Rscript','--vanilla','-e',script,str(root/'batch')],cwd=REPO,capture_output=True,text=True,timeout=180)
    self.assertEqual(result.returncode,0,result.stdout+result.stderr)
    self.assertIn('PASS_15_PI',result.stdout)
    a['maximum_new_fits']=16;pi.write(approval,a)
    result=subprocess.run(['Rscript','--vanilla','-e',script,str(root/'batch')],cwd=REPO,capture_output=True,text=True,timeout=90)
    self.assertNotEqual(result.returncode,0) # Independent R binding rejects changed approval bytes.

 def test_health_snapshot_preserves_terminal_status(self):
  with tempfile.TemporaryDirectory(dir=REPO) as d:
   root=Path(d);pi.write(root/'status.json',dict(phase='PI_HOLD_REQUIRES_REVIEW'))
   before=pi.ref(root/'status.json');value=pi.health(root)
   self.assertEqual(value['status']['phase'],'PI_HOLD_REQUIRES_REVIEW')
   self.assertEqual(before,pi.ref(root/'status.json'))
   self.assertEqual(len(list((root/'health_checks').glob('*/report.json'))),1)

 def test_unrelated_parent_hold_is_never_repaired(self):
  with tempfile.TemporaryDirectory(dir=REPO) as d:
   root=Path(d);parent=root/'parent/completion';parent.mkdir(parents=True)
   pi.write(parent/'comparison_status.json',dict(phase='COMPLETION_HOLD_REQUIRES_REVIEW',error='NUMERICAL_HOLD'))
   policy=dict(parent_runtime=str(root/'parent'),parent_resolution_runtime=str(root/'resolution'))
   with self.assertRaisesRegex(ValueError,'UNRELATED_PARENT_HOLD'):pi.resolve_parent_readback(policy)
   self.assertFalse((root/'resolution').exists())

 def test_parent_review_is_ready_and_schedule_is_unique(self):
  with tempfile.TemporaryDirectory(dir=REPO) as d:
   root=Path(d);pi.prepare_recovery(root/'policy');policy=pi.read(root/'policy/policy.json')
   self.assertTrue(pi.parent_ready(policy))
   a=pi.read(root/'policy/approval_template.json');a.update(bounded_completion_fitting_authorized=True,saved_calibration_scoring_authorized=True,reviewed_restarts_authorized=True)
   pi.write(root/'approval.json',a)
   class Detached:pid=999999999
   with patch.object(pi.subprocess,'Popen',return_value=Detached()) as spawn:
    pi.schedule(root/'approval.json',root/'scheduled');self.assertEqual(spawn.call_count,1)
    with self.assertRaisesRegex(ValueError,'PI_ALREADY_SCHEDULED'):pi.schedule(root/'approval.json',root/'duplicate')
    altered=pi.read(a['policy']['path']);altered['wait_deadline_utc']='2026-12-30T00:00:00+00:00'
    pi.write(root/'policy2.json',altered);a['policy']=pi.ref(root/'policy2.json');pi.write(root/'approval2.json',a)
    with self.assertRaisesRegex(ValueError,'PI_ALREADY_SCHEDULED'):pi.schedule(root/'approval2.json',root/'duplicate2')

if __name__=='__main__':unittest.main()
