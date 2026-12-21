#!/usr/bin/env Rscript
# Reuse only the complete six-origin JTD profile; preserve the original batch hold.
a<-commandArgs(TRUE);repo<-normalizePath(a[1],mustWork=TRUE)
for(f in c('first_gaussian_job.R','gaussian_screen_job.R','compact_outputs.R','gaussian_screen_closeout.R'))
 source(file.path(repo,'R/calibration',f))
plan<-fg_read(a[2]);policy<-fg_read(fg_checked(plan$policy));c<-policy$continuation
fg_need(length(c$qualified_joint)==6L&&length(c$excluded_joint)==6L,'Exact joint disposition required')
fg_need(identical(fg_read(fg_checked(c$source_terminal))$phase,'HOLD_REQUIRES_REVIEW'),'Preserve original hold')
index<-list()
for(row in c$qualified_joint) {
 path<-row$runtime;fg_checked(row$review);fg_checked(row$forecast)
 fg_need(identical(row$profile,'JTD'),'Only complete JTD may be reused')
 checked<-gsc_case(list(case_id=row$case_id,origin=row$origin,run_id=row$case_id,
  record_dir=file.path(path,'results/compact'),receipt_path=file.path(path,'execution_receipt.json'),
  case_manifest=fg_ref(file.path(path,'manifest.json')),proposal=row$proposal),c$joint_manifest)
 fg_need(isTRUE(checked$qualified),'Joint source readback failed')
 index[[length(index)+1L]]<-data.frame(candidate=row$candidate,origin=row$origin,variant='N-M-T1',
  run_id=row$case_id,record_dir=file.path(path,'results/compact'),state='READBACK_PASSED_UNSCORED',stringsAsFactors=FALSE)
}
index<-do.call(rbind,index);index$numerical_review_ref<-rep(list(NULL),nrow(index))
fg_need(nrow(index)==6L&&setequal(index$origin,unlist(policy$screen_origins)),'Incomplete joint profile')
fg_need(!file.exists(plan$output),'Preserve readback');dir.create(plan$output)
saveRDS(index,file.path(plan$output,'forecast_registry.rds'),compress=FALSE)
write.csv(index[setdiff(names(index),'numerical_review_ref')],file.path(plan$output,'case_registry.csv'),row.names=FALSE)
fg_json(list(qualified_cases=6L,new_fits=0L,original_hold=c$source_terminal,excluded_profile='JTS'),file.path(plan$output,'report.json'))
cat('PASS_SIX_JTD_SAVED_RECORDS_ZERO_FITS\n')
