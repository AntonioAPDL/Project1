#!/usr/bin/env Rscript
# One unchanged 48-state fixture checks the newly scoped adapter's old branch.
args <- commandArgs(TRUE)
stopifnot(length(args)==4L)
repo <- normalizePath(args[1]); runtime <- normalizePath(args[2])
prior <- normalizePath(args[3]); output <- args[4]; setwd(repo)
source(file.path(repo,"R/calibration/real_diagnostic.R")); qd_load(repo)
Sys.unsetenv("MODEL_REAL_DIAGNOSTIC_MANIFEST")
receipt_path <- file.path(prior,"jobs/exAL-M-T1.q50/receipt.json")
receipt <- qd_read(receipt_path)
old <- readRDS(qd_checked(receipt$forecast))
fit <- pc_quantile_fit(repo,file.path(prior,"fixtures/exAL-M-T1"),
  file.path(output,"driver"),"exAL-M-T1",.5)
prediction <- pc_quantile_predict(fit)
theta <- fit$capture$new.theta.out
stopifnot(identical(old$forecast_log1p,prediction$forecast_log1p),
  identical(old$endpoint_summaries$mean,as.numeric(theta$sm[,ncol(theta$sm)])),
  identical(old$endpoint_summaries$covariance,theta$sC[,,dim(theta$sC)[3L]]),
  identical(old$controls,pc_controls(fit$capture$local_scope)))
jsonlite::write_json(list(status="PASS_UNCHANGED_SYNTHETIC_BRANCH_EXACT_PARITY",
  variant="exAL-M-T1",probability=.5,history_rows=48L,iterations=4L,
  maximum_forecast_error=0,tolerance=0,reference_receipt=qd_ref(receipt_path),
  current_adapter=qd_ref(file.path(repo,"scripts/run_quantile_audit_integration.R")),
  source_adopted=FALSE,calibration_agreed=FALSE,real_data_fit=FALSE),
  file.path(output,"receipt.json"),auto_unbox=TRUE,pretty=TRUE,digits=NA)
