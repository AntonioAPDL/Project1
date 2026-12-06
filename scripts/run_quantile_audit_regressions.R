#!/usr/bin/env Rscript
# Selected quantile regressions only; never invokes the Gaussian campaign.
args <- commandArgs(TRUE)
stopifnot(length(args)==1L,requireNamespace("jsonlite",quietly=TRUE),requireNamespace("testthat",quietly=TRUE))
out <- args[[1L]]
if(dir.exists(out)) stop("Fresh output directory required")
dir.create(out,recursive=TRUE)
files <- c("test_post_quantile_synthesis_rearrangement.R","test_post_quantile_subset_contract.R",
           "test_disc_w_sampling_contracts.R","test_disc_w_state_blend.R","test_disc_w_fit_guards.R",
           "test_disc_w_gamsig_laplace.R","test_disc_w_state_refresh_schedule.R",
           "test_univar_legacy_scale_contract.R","test_model_audit_quantile.R",
           "test_exdqlm_keep_kalman_fixture.R", "test_covariate_feature_engineering.R",
           "test_univar_featurecov_design_contract.R", "test_exdqlm_multivar_structure_contract.R")
rows <- list()
for(file in files) {
  result <- tryCatch(testthat::test_file(file.path("tests/testthat",file),reporter="silent",
                                         stop_on_failure=FALSE,stop_on_warning=FALSE),error=identity)
  if(inherits(result,"error")) {
    rows[[length(rows)+1L]] <- list(id=file,status="inconclusive",detail=conditionMessage(result))
  } else {
    d <- as.data.frame(result)
    for(i in seq_len(nrow(d))) {
      status <- if(d$failed[i]>0L || d$error[i]) "fail" else if(d$skipped[i]) "not_run" else "pass"
      rows[[length(rows)+1L]] <- list(id=paste(file,d$test[i],sep="/"),status=status,
        metrics=as.list(d[i,intersect(c("nb","failed","skipped","error","warning","passed"),names(d)),drop=FALSE]),
        detail=paste(capture.output(print(d$result[[i]])),collapse="\n"))
    }
  }
  jsonlite::write_json(list(rows=rows),file.path(out,"regression_summary.json"),auto_unbox=TRUE,pretty=TRUE,null="null")
}
if(any(vapply(rows,function(x)x$status %in% c("fail","inconclusive","not_run"),FALSE)))quit(status=1L)
