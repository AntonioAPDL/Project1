#!/usr/bin/env Rscript
args<-commandArgs(TRUE);stopifnot(length(args)==2L);repo<-normalizePath(args[1],mustWork=TRUE)
for(f in c('first_gaussian_job.R','gaussian_screen_job.R','compact_outputs.R','gaussian_screen_closeout.R'))
 source(file.path(repo,'R/calibration',f))
plan<-fg_read(args[2]);lapply(plan$code,fg_checked)
b<-fg_read(fg_checked(plan$batch_manifest));p<-fg_read(fg_checked(plan$proposal))
stopifnot(fg_read(file.path(dirname(plan$batch_manifest$path),'execution_receipt.json'))$phase=='COMPLETE_QUALIFIED_UNSCORED')
source_index<-readRDS(fg_checked(p$source_registry_rds));stopifnot(nrow(source_index)==72L)
index<-list();identities<-list();review_refs<-list()
for(row in p$jobs) {
 if(identical(row$action,'reuse_completed')) {
  lapply(row[c('forecast','review','receipt','preflight')],fg_checked)
  matched<-which(source_index$candidate==row$candidate & source_index$origin==row$origin)
  stopifnot(length(matched)==1L,identical(source_index$record_dir[matched],row$saved$record_dir))
  numerical_review_ref<-source_index$numerical_review_ref[[matched]]
  record<-cco_read(row$saved$record_dir,expected_role='calibration',expected_origin=row$origin,expected_run_id=row$saved$run_id)$record
  # The first production record predates the diagnostics_qualified metadata field.
  # Its immutable registry binds the same independently verified numerical review.
  qualified_metadata<-isTRUE(record$metadata$diagnostics_qualified) ||
    (!is.null(numerical_review_ref) &&
     identical(gsc_canonical(numerical_review_ref),gsc_canonical(row$review)) &&
     identical(record$metadata$status,'NUMERICALLY_QUALIFIED_UNSCORED'))
  stopifnot(identical(record$metadata$variant,'N-M-T1'),qualified_metadata,
    is.null(record$scores),is.null(record$verification))
  review<-fg_read(row$review$path)
  stopifnot(isTRUE(review$numerically_qualified),all(unlist(review$checks)),
    isTRUE(review$forecast_replay_exact),isTRUE(review$forecast_finite),length(review$warnings)==0L)
  identity<-fg_read(row$preflight$path)[c('history_rows','observed_counts','feature_identity','product_identity','observation_identity')]
  d<-row$saved$record_dir;state<-'REUSED_PASSED_UNSCORED';run_id<-row$saved$run_id
 } else {
  selected<-Filter(function(x)identical(x$case_id,row$case_id),b$cases);stopifnot(length(selected)==1L)
  x<-selected[[1]];d<-file.path(x$runtime,'results/compact')
  checked<-gsc_case(list(case_id=x$case_id,origin=x$origin,run_id=x$case_id,record_dir=d,
    receipt_path=file.path(x$runtime,'execution_receipt.json'),case_manifest=fg_ref(file.path(x$runtime,'manifest.json')),
    proposal=x$proposal),plan$batch_manifest)
  stopifnot(isTRUE(checked$qualified));identity<-checked$input_identity;state<-checked$state
  numerical_review_ref<-NULL;run_id<-row$case_id
 }
 index[[length(index)+1L]]<-data.frame(candidate=row$candidate,origin=row$origin,variant='N-M-T1',
   run_id=run_id,record_dir=d,state=state,stringsAsFactors=FALSE)
 identities[[length(identities)+1L]]<-identity
 review_refs<-c(review_refs,list(numerical_review_ref))
}
index<-do.call(rbind,index);index$numerical_review_ref<-review_refs
stopifnot(nrow(index)==p$total_count,!anyDuplicated(paste(index$candidate,index$origin)),
 setequal(paste(index$candidate,index$origin,sep='-'),vapply(p$jobs,`[[`,'','case_id')))
for(o in unlist(p$origins)) {
 ids<-which(index$origin==o);physical<-lapply(identities[ids],function(x)x[c('history_rows','observed_counts','product_identity','observation_identity')])
 stopifnot(all(vapply(physical,function(x)identical(x,physical[[1]]),TRUE)))
}
out<-plan$output;stopifnot(!file.exists(out));dir.create(out)
saveRDS(index,file.path(out,'forecast_registry.rds'),compress=FALSE)
write.csv(index[setdiff(names(index),'numerical_review_ref')],file.path(out,'case_registry.csv'),row.names=FALSE)
fg_json(list(kind='gaussian_calibration_completion_closeout_v1',status='ALL_REQUIRED_SAVED_RECORDS_QUALIFIED',
 qualified_cases=nrow(index),reused_cases=p$reused_count,new_cases=p$new_count,batch_manifest=plan$batch_manifest,
 new_fits_started=0L,forecast_regenerations=0L,verification_outcomes_read=FALSE,
 files=lapply(list.files(out,full.names=TRUE),fg_ref)),file.path(out,'report.json'))
cat('PASS: completed-calendar saved readback; zero fits/redraws\n')
