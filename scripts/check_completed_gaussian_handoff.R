#!/usr/bin/env Rscript
# Read the existing unscored result through the new numerical-eligibility path.
# This is not a fit, forecast regeneration, verification export or ranking.
a <- commandArgs(TRUE)
stopifnot(length(a)==1L, !dir.exists(a[1]), !file.exists(a[1]))
repo <- normalizePath(getwd(),mustWork=TRUE)
source(file.path(repo,"R/calibration/compact_outputs.R"))
source(file.path(repo,"R/calibration/selection.R"))
pointer <- jsonlite::read_json(file.path(repo,"config/current_first_gaussian_execution.json"),
  simplifyVector=FALSE)
cco_check_refs(list(pointer$execution_receipt,pointer$numerical_review,
  pointer$independent_completed_readback),"completed_job")
review <- jsonlite::read_json(pointer$numerical_review$path,simplifyVector=FALSE)
record_dir <- dirname(review$forecast_ref$path)
record <- cco_read(record_dir,expected_role="calibration",expected_origin="2021-01-23")$record
before <- cco_file_ref(review$forecast_ref$path)
stopifnot(calibration_record_eligibility(record,record_dir,"converged",pointer$numerical_review),
  is.null(record$scores),is.null(record$verification))
index <- data.frame(candidate="N-M-T1-P0-L97",origin=record$metadata$origin,
  variant=record$metadata$variant,run_id=record$metadata$run_id,
  record_dir=record_dir,complexity_rank=0L)
index$numerical_review_ref <- list(pointer$numerical_review)
stopifnot(identical(before,cco_file_ref(review$forecast_ref$path)),dir.create(a[1]))
saveRDS(index,file.path(a[1],"reusable_index.rds"),compress=FALSE)
report <- list(kind="completed_gaussian_selection_handoff_v1",
  status="NUMERICAL_HANDOFF_READY_UNSCORED",numerical_eligibility=TRUE,
  forecast=before,numerical_review=pointer$numerical_review,
  reusable_index=cco_file_ref(file.path(a[1],"reusable_index.rds")),
  original_record_modified=FALSE,new_fits_started=0L,forecast_regenerations=0L,
  verification_outcomes_read=FALSE,selection_performed=FALSE,
  calibration_protocol_agreed=FALSE,fitting_authorized=FALSE,
  code=lapply(c("R/calibration/selection.R","scripts/check_completed_gaussian_handoff.R"),
    function(p)cco_file_ref(file.path(repo,p))))
jsonlite::write_json(report,file.path(a[1],"report.json"),auto_unbox=TRUE,pretty=TRUE,digits=NA,null="null")
cat(report$status,"\n")
