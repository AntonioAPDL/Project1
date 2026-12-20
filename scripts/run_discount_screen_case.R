#!/usr/bin/env Rscript
args<-commandArgs(TRUE);stopifnot(length(args)==2L)
repo<-normalizePath(args[1],mustWork=TRUE);runtime<-normalizePath(args[2],mustWork=TRUE);setwd(repo)
for(p in c('first_gaussian_job.R','gaussian_screen_job.R','calibration_completion_job.R','discount_screen_job.R',
 'covariate_study_inputs.R','shared_gaussian_consumer.R','gaussian_forecast_replay.R',
 'driver_adapters.R','compact_outputs.R','finalize_forecast.R'))source(file.path(repo,'R/calibration',p))
tryCatch(ds_execute(repo,runtime),error=function(e) {
 fg_status(runtime,'FAILED',error=conditionMessage(e),
  model_fits_started=as.integer(dir.exists(fg_read(file.path(runtime,'manifest.json'))$fit_claim)))
 stop(e)
})
