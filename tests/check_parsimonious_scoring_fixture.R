# One end-to-end test of the changed 21-origin saved-score path; no model fitting.
a<-commandArgs(TRUE);stopifnot(length(a)==2L)
repo<-normalizePath(a[1],mustWork=TRUE);out<-a[2];stopifnot(!file.exists(out));dir.create(out)
source(file.path(repo,'R/calibration/compact_outputs.R'));source(file.path(repo,'R/calibration/first_gaussian_job.R'))
policy<-fg_read('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/overnight_calibration_policy_20261218_r01/policy.json')
origins<-unlist(policy$origins);candidates<-c('N-M-T1-P0-L97','N-M-T1-PAI-L99','N-M-T1-PI-L99')
fixture<-file.path(out,'fixture_source.txt');writeLines('SYNTHETIC scoring fixture; zero model fits; not scientific results',fixture)
rows<-list();observations<-list()
for(o in origins) {
 dates<-as.character(as.Date(o)+1:28)
 obs<-data.frame(target_date=dates,observed_raw=1,eligible=TRUE,exclusion_reason='')
 path<-file.path(out,paste0('observed_',o,'.csv'));write.csv(obs,path,row.names=FALSE);observations[[o]]<-fg_ref(path)
 for(candidate in candidates) {
  id<-paste(candidate,o,sep='-');d<-file.path(out,id)
  meta<-list(run_id=id,origin=o,role='calibration',variant='N-M-T1',decision_time=paste0(o,'T23:59:00Z'),
   source_revision='explicit_synthetic_scoring_fixture',effective_config=list(fixture=TRUE),seed=list(forecast=1L),
   status='converged',diagnostics_qualified=TRUE,iterations=50L,representation_kind='monte_carlo_marginals',
   forecast_adapter=list(support_policy='clip_zero'),source_refs=list(cco_file_ref(fixture)),input_refs=list(cco_file_ref(fixture)))
  values<-seq(.5,1.5,length.out=2000)+(if(candidate==candidates[1]).5 else 0)
  cco_export(matrix(rep(values,28),2000L,28L),dates,meta,d)
  rows[[length(rows)+1L]]<-data.frame(candidate=candidate,origin=o,variant='N-M-T1',run_id=id,record_dir=d,state='READBACK_PASSED_UNSCORED')
 }
}
index<-do.call(rbind,rows);index$numerical_review_ref<-rep(list(NULL),nrow(index));registry<-file.path(out,'registry.rds');saveRDS(index,registry)
protocol<-policy$source_protocol;protocol$tie_preference<-as.list(candidates[c(1,3,2)]);protocol$maximum_nominees<-2L
proposal_path<-file.path(out,'execution_proposal.json');fg_json(list(protocol=protocol),proposal_path)
approval_path<-file.path(out,'approval.json');fg_json(list(kind='owner_parsimonious_followup_approval_v1',
 saved_calibration_scoring_authorized=TRUE,maximum_saved_forecasts=63L,batch_proposal=fg_ref(proposal_path)),approval_path)
plan<-list(kind='bounded_parsimonious_scoring_plan_v1',repo=repo,origins=as.list(origins),expected_cases=63L,
 protocol=protocol,new_fits_authorized=FALSE,assessment_scoring_authorized=FALSE,forecast_regeneration_authorized=FALSE,
 code=list(cco_file_ref(fixture)),approval=fg_ref(approval_path),execution_proposal=fg_ref(proposal_path),closeout_report=fg_ref(fixture),registry=fg_ref(registry),
 source_release=policy$source_release,gauge=fg_ref(fixture))
fg_json(plan,file.path(out,'plan.json'));fg_json(observations,file.path(out,'observations.json'))
status<-system2('Rscript',c('--vanilla',shQuote(file.path(repo,'scripts/score_gaussian_screen.R')),shQuote(out),
 digest::digest(file=file.path(out,'plan.json'),algo='sha256')),stdout=file.path(out,'score.log'),stderr=file.path(out,'score.log'))
stopifnot(status==0L)
report<-fg_read(file.path(out,'results/report.json'))
stopifnot(report$cases_scored==63L,length(report$origins)==21L,report$eligible_origin_target_pairs==588L,
 identical(report$primary_winner,candidates[3]),grepl('21-origin',report$interpretation),!report$future_assessment_outcomes_used)
cat('PASS_63_SYNTHETIC_FORECASTS_21_ORIGINS_ZERO_MODEL_FITS\n')
