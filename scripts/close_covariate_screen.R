#!/usr/bin/env Rscript
args <- commandArgs(TRUE);stopifnot(length(args)==2L)
repo <- normalizePath(args[1],mustWork=TRUE)
for(f in c('first_gaussian_job.R','gaussian_screen_job.R','covariate_screen_job.R','compact_outputs.R','gaussian_screen_closeout.R'))
  source(file.path(repo,'R/calibration',f))
plan <- fg_read(args[2]);lapply(plan$code,fg_checked)
b <- fg_read(fg_checked(plan$batch_manifest));p <- fg_read(fg_checked(plan$proposal))
stopifnot(fg_read(file.path(dirname(plan$batch_manifest$path),'execution_receipt.json'))$phase==
  'COMPLETE_QUALIFIED_UNSCORED')
sources <- gcs_saved_case_sources(b,plan$batch_manifest)
cases <- sources$cases;batch_refs <- sources$batch_refs
old <- readRDS(fg_checked(p$prior_registry));stopifnot(nrow(old)==18L)
close <- fg_read(fg_checked(p$prior_closeout_report));stopifnot(close$qualified_cases==18L)
# Verify every reused forecast and review at its original location.
for(x in close$cases) {fg_checked(x$forecast);fg_checked(x$review);stopifnot(isTRUE(x$qualified))}
new <- lapply(seq_along(cases),function(i) {
  x <- cases[[i]]
  path <- x$runtime
  row <- list(case_id=x$case_id,origin=x$origin,run_id=x$case_id,record_dir=file.path(path,'results/compact'),
    receipt_path=file.path(path,'execution_receipt.json'),case_manifest=fg_ref(file.path(path,'manifest.json')),
    proposal=x$proposal)
  r <- gsc_case(row,batch_refs[[i]])
  stopifnot(isTRUE(r$qualified))
  list(index=data.frame(candidate=sub(paste0('-',x$origin),'',x$case_id,fixed=TRUE),
    origin=x$origin,variant='N-M-T1',run_id=x$case_id,record_dir=row$record_dir,state=r$state),
    identity=r$input_identity,review=r$review,forecast=r$forecast)
})
index <- do.call(rbind,c(list(old[setdiff(names(old),'numerical_review_ref')]),lapply(new,`[[`,'index')))
index$numerical_review_ref <- c(old$numerical_review_ref,rep(list(NULL),54L))
stopifnot(nrow(index)==72L,!anyDuplicated(paste(index$candidate,index$origin)))
expected <- vapply(p$jobs,`[[`,'','case_id')
stopifnot(setequal(paste(index$candidate,index$origin,sep='-'),expected))
# Compare realized physical products and observations across structures at each
# origin; compare feature identities only within a recipe/lambda competition.
identities <- c(lapply(close$cases,`[[`,'input_identity'),lapply(new,`[[`,'identity'))
old_rows <- read.csv(fg_checked(fg_read(fg_checked(p$prior_scoring_plan))$cases),stringsAsFactors=FALSE)
origin_order <- c(old_rows$origin,vapply(cases,`[[`,'','origin'))
for(o in unique(origin_order)) {
  ids <- which(origin_order==o)
  physical <- lapply(identities[ids],function(x)x[c('history_rows','observed_counts','product_identity','observation_identity')])
  stopifnot(all(vapply(physical,function(x)identical(x,physical[[1]]),TRUE)))
}
groups <- paste(origin_order,sub('-L[0-9]+$','',index$candidate))
for(g in unique(groups)) {
  values <- lapply(identities[groups==g],function(x)x$feature_identity)
  stopifnot(length(values)==3L,all(vapply(values,function(x)identical(x,values[[1]]),TRUE)))
}
out <- plan$output;stopifnot(!file.exists(out));dir.create(out)
saveRDS(index,file.path(out,'forecast_registry.rds'),compress=FALSE)
write.csv(index[setdiff(names(index),'numerical_review_ref')],file.path(out,'case_registry.csv'),row.names=FALSE)
fg_json(list(kind='covariate_screen_saved_closeout_v1',status='ALL_72_SAVED_RECORDS_QUALIFIED',
  qualified_cases=72L,reused_cases=18L,new_cases=54L,batch_manifest=plan$batch_manifest,
  new_fits_started=0L,forecast_regenerations=0L,verification_outcomes_read=FALSE,
  files=lapply(list.files(out,full.names=TRUE),fg_ref)),file.path(out,'report.json'))
cat('PASS: 72 saved forecasts qualified; zero fits/redraws\n')
