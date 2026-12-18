#!/usr/bin/env Rscript
a <- commandArgs(TRUE);stopifnot(length(a)==3L)
plan <- jsonlite::read_json(a[1],simplifyVector=FALSE)
for(r in plan$code)stopifnot(identical(digest::digest(file=r$path,algo="sha256"),r$sha256))
batch <- jsonlite::read_json(plan$batch_manifest$path,simplifyVector=FALSE)
# Use the compact and execution contracts actually frozen for the fitted batch.
for(p in c("compact_outputs.R","first_gaussian_job.R","gaussian_screen_job.R")) {
  path <- file.path(batch$repo,"R/calibration",p)
  refs <- Filter(function(r)identical(r$path,path),batch$code)
  stopifnot(length(refs)==1L,identical(digest::digest(file=path,algo="sha256"),refs[[1]]$sha256))
  source(path)
}
fg_checked(plan$batch_manifest)
source(file.path(plan$closeout_repo,"R/calibration/gaussian_screen_closeout.R"))
report <- gsc_collect(plan,a[2],a[3]);cat(report$status,"\n")
