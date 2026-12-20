#!/usr/bin/env Rscript
# Individual qualified readback from an explicitly held predecessor; no fits/scores.
a<-commandArgs(TRUE);repo<-normalizePath(a[1],mustWork=TRUE)
for(f in c('first_gaussian_job.R','gaussian_screen_job.R','compact_outputs.R','gaussian_screen_closeout.R'))
 source(file.path(repo,'R/calibration',f))
plan<-fg_read(a[2]);policy<-fg_read(fg_checked(plan$policy));resolution<-policy$resolution
fg_need(is.list(resolution)&&length(resolution$qualified_cases)==54L&&length(resolution$excluded_cases)==6L,
 'Missing exact reviewed source disposition')
fg_checked(resolution$source_manifest);fg_checked(resolution$source_terminal);fg_checked(resolution$diagnosis)
fg_need(identical(fg_read(resolution$source_terminal$path)$phase,'HOLD_REQUIRES_REVIEW'),
 'Original hold must remain recorded')
index<-list()
for(row in resolution$qualified_cases) {
 path<-row$runtime;fg_checked(row$review);fg_checked(row$forecast)
 checked<-gsc_case(list(case_id=row$case_id,origin=row$origin,run_id=row$case_id,
  record_dir=file.path(path,'results/compact'),receipt_path=file.path(path,'execution_receipt.json'),
  case_manifest=fg_ref(file.path(path,'manifest.json')),proposal=row$proposal),resolution$source_manifest)
 fg_need(isTRUE(checked$qualified),'Reviewed individual readback failed')
 index[[length(index)+1L]]<-data.frame(candidate=row$candidate,origin=row$origin,variant='N-M-T1',
  run_id=row$case_id,record_dir=file.path(path,'results/compact'),state='READBACK_PASSED_UNSCORED',stringsAsFactors=FALSE)
}
index<-do.call(rbind,index);index$numerical_review_ref<-rep(list(NULL),nrow(index))
fg_need(nrow(index)==54L&&!anyDuplicated(paste(index$candidate,index$origin)), 'Resolved source count/identity mismatch')
for(candidate in unique(index$candidate))fg_need(setequal(index$origin[index$candidate==candidate],unlist(policy$screen_origins)),
 'A profile has incomplete/favorable-origin readback')
fg_need(!file.exists(plan$output),'Preserve source readback');dir.create(plan$output)
saveRDS(index,file.path(plan$output,'forecast_registry.rds'),compress=FALSE)
write.csv(index[setdiff(names(index),'numerical_review_ref')],file.path(plan$output,'case_registry.csv'),row.names=FALSE)
fg_json(list(kind='reviewed_individual_discount_readback_v1',status='54_INDIVIDUAL_RECORDS_QUALIFIED_ORIGINAL_BATCH_HELD',
 original_hold=resolution$source_terminal,excluded_profile='D0p995',qualified_cases=54L,new_fits=0L,
 forecast_regenerations=0L,verification_outcomes_read=FALSE,files=lapply(list.files(plan$output,full.names=TRUE),fg_ref)),
 file.path(plan$output,'report.json'))
cat('PASS_54_SAVED_RECORDS_ORIGINAL_HOLD_PRESERVED_ZERO_FITS\n')
