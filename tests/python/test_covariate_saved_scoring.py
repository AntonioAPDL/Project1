"""Exercise the 72-record scoring boundary using fixture exports of already scored P0 marginals.

This fixture neither creates fitted results nor investigates new model skill.
All temporary fixture records and scoring sidecars are discarded after the test.
"""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
import covariate_screen as c
import score_gaussian_screen as scoring

class SavedScoringTests(unittest.TestCase):
    def test_72_fixture_exports_keep_existing_scores_and_masks(self):
        p=c.build();old=c.read(p['prior_scoring_plan']['path'])
        with tempfile.TemporaryDirectory(dir=REPO) as d:
            root=Path(d)
            # Read only preserved P0 marginals. Export uniquely identified,
            # explicitly labelled temporary fixtures; leave originals intact.
            code='''source('R/calibration/compact_outputs.R');
x<-readRDS(commandArgs(TRUE)[1]);root<-dirname(commandArgs(TRUE)[2]);
y<-do.call(rbind,lapply(c('P0','PI','PA','PAI'),function(s) {
 z<-x;z$candidate<-sub('P0',s,z$candidate,fixed=TRUE);
 z$numerical_review_ref<-rep(list(NULL),nrow(z));
 for(i in seq_len(nrow(z))) {
   rec<-readRDS(file.path(z$record_dir[i],'forecast.rds'));
   z$run_id[i]<-paste('fixture',z$candidate[i],z$origin[i],sep='-');
   z$record_dir[i]<-file.path(root,z$run_id[i]);z$state[i]<-'READBACK_PASSED_UNSCORED';
   meta<-rec$metadata;meta$run_id<-z$run_id[i];meta$status<-'converged';
   meta$diagnostics_qualified<-TRUE;meta$source_revision<-'synthetic-fixture-no-fit';
   meta$effective_config$fixture_record<-TRUE;
   cco_export(rec$forecast_matrix,rec$target_dates,meta,z$record_dir[i])
 };z }));
stopifnot(nrow(y)==72L);saveRDS(y,commandArgs(TRUE)[2])'''
            r=subprocess.run(['Rscript','--vanilla','-e',code,old['registry']['path'],str(root/'registry.rds')],
                capture_output=True,text=True,timeout=120)
            self.assertEqual(r.returncode,0,r.stderr)
            plan=dict(old,repo=str(REPO),kind='bounded_covariate_screen_scoring_plan_v1',
                expected_cases=72,registry=c.ref(root/'registry.rds'),protocol=p['scoring_protocol'],
                code=[c.ref(REPO/'scripts/score_gaussian_screen.R')])
            c.write(root/'plan.json',plan)
            scoring.extract_observations(plan,root)
            r=subprocess.run(['Rscript','--vanilla',str(REPO/'scripts/score_gaussian_screen.R'),
                str(root),c.ref(root/'plan.json')['sha256']],cwd=REPO,capture_output=True,text=True,timeout=180)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            report=c.read(root/'results/report.json')
            self.assertEqual(report['cases_scored'],72)
            self.assertEqual(report['eligible_origin_target_pairs'],167)
            self.assertEqual(report['primary_winner'],'N-M-T1-P0-L99')
            self.assertEqual(report['new_fits_started'],0)
            self.assertTrue(report['forecast_files_unchanged'])
            self.assertFalse(report['future_assessment_outcomes_used'])

if __name__=='__main__':unittest.main()
