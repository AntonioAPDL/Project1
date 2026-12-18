closeout_repo <- normalizePath(testthat::test_path("..",".."))
for(p in c("compact_outputs.R","first_gaussian_job.R","gaussian_screen_job.R","gaussian_screen_closeout.R"))
  source(file.path(closeout_repo,"R/calibration",p))

testthat::test_that("review checks do not promote flags over actual residuals or iteration limits", {
  pointer <- fg_read(file.path(closeout_repo,"config/current_first_gaussian_execution.json"))
  review <- fg_read(fg_checked(pointer$numerical_review));p <- fg_read(fg_checked(review$proposal))
  testthat::expect_true(gsc_review_ok(review,p))
  for(field in names(review$checks)) {
    x <- review;x$checks[[field]] <- FALSE
    testthat::expect_false(gsc_review_ok(x,p))
  }
  for(value in c(NA_real_,Inf,-1,1)) {
    x <- review;x$state_factor_consistency$forecast_cov_update_max_relative <- value
    testthat::expect_false(gsc_review_ok(x,p))
  }
  for(value in c(19,501)) {
    x <- review;x$iterations <- value
    testthat::expect_false(gsc_review_ok(x,p))
  }
})

closeout_fixture <- function(root) {
  first <- fg_read(file.path(closeout_repo,"config/current_first_calibration_job.json"))
  p <- fg_read(fg_checked(first$proposal));caseid <- "fixture-case"
  proposal <- file.path(root,"proposal.json");fg_json(p,proposal)
  dummy <- file.path(root,"batch.json");fg_json(list(fixture=TRUE),dummy)
  bref <- gsc_canonical(fg_ref(dummy));pref <- gsc_canonical(fg_ref(proposal))
  refs <- list(gsc_canonical(fg_ref(file.path(closeout_repo,"tests/testthat/test_gaussian_screen_closeout.R"))))
  m <- list(case_id=caseid,batch_manifest=bref,proposal=pref,approval=pref,code=refs,input_refs=refs)
  mpath <- file.path(root,"manifest.json");fg_json(m,mpath)
  record_dir <- file.path(root,"results/compact")
  meta <- list(run_id=caseid,origin=p$origin,role="calibration",variant="N-M-T1",
    decision_time=paste0(p$origin,"T23:59:00Z"),source_revision="fixture",
    effective_config=gs_configuration(p$effective_constants,p),seed=list(forecast=1L),
    status="converged",diagnostics_qualified=TRUE,iterations=50L,
    representation_kind="monte_carlo_marginals",source_refs=refs,input_refs=refs)
  cco_export(matrix(.7,2000,28),as.character(as.Date(p$origin)+1:28),meta,record_dir)
  checks <- as.list(setNames(rep(TRUE,5),c("native_convergence","warnings_absent",
    "positive_definite_forecast_covariances","sigma_extra_sweep","covariance_extra_sweep")))
  r <- list(kind="approved_gaussian_screen_case_review_v1",proposal=pref,approval=pref,
    numerically_qualified=TRUE,checks=checks,warnings=list(),forecast_replay_exact=TRUE,forecast_finite=TRUE,
    state_factor_consistency=list(final_state_refreshed=TRUE,sigma_mean_update_max_relative=1e-8,
      forecast_cov_update_max_relative=1e-8),iterations=50L,negative_predictions_clipped=0L,
    future_gauge_outcomes_used=FALSE,selection_performed=FALSE,article_changed=FALSE,
    forecast_ref=fg_ref(file.path(record_dir,"forecast.rds")))
  fg_json(r,file.path(root,"results/review.json"))
  for(name in c("forecast_replay.rds","endpoint.rds","numerical_trace.rds"))
    saveRDS(list(fixture=TRUE),file.path(root,"results",name))
  fg_json(list(history_rows=10250L,feature_identity="fixture",product_identity="fixture",
    observation_identity="fixture"),file.path(root,"preflight.json"))
  receipt_path <- file.path(root,"execution_receipt.json")
  fg_json(list(phase="COMPLETE_QUALIFIED_UNSCORED",manifest=fg_ref(mpath),proposal=pref,
    exit_code=0L,model_fits_started=1L,elapsed_seconds=1,maximum_RSS_KiB=1),receipt_path)
  row <- gsc_canonical(list(case_id=caseid,origin=p$origin,run_id=caseid,record_dir=record_dir,
    receipt_path=receipt_path,case_manifest=fg_ref(mpath),proposal=pref))
  list(row=row,batch_manifest=bref)
}

testthat::test_that("saved case readback checks identity and never regenerates or scores", {
  x <- closeout_fixture(withr::local_tempdir())
  before <- fg_ref(file.path(x$row$record_dir,"forecast.rds"))
  got <- gsc_case(x$row,x$batch_manifest)
  testthat::expect_true(got$qualified)
  testthat::expect_identical(got$state,"READBACK_PASSED_UNSCORED")
  testthat::expect_null(got$record$scores)
  testthat::expect_identical(before,fg_ref(file.path(x$row$record_dir,"forecast.rds")))
  wrong <- x$row;wrong$run_id <- "different"
  testthat::expect_error(gsc_case(wrong,x$batch_manifest),"Unexpected compact run_id")
  wrong <- x$row;wrong$receipt_path <- paste0(x$row$receipt_path,".missing")
  testthat::expect_identical(gsc_case(wrong,x$batch_manifest)$state,"NOT_RETURNED")
})

testthat::test_that("partial closeout preserves the entire grid and original run without ranking", {
  parent <- withr::local_tempdir();output <- file.path(parent,"results")
  pointer <- fg_read(file.path(closeout_repo,"config/current_gaussian_screen_execution.json"))
  batch <- fg_read(fg_checked(pointer$manifest));s <- fg_read(fg_checked(batch$screen_proposal))
  rows <- lapply(s$jobs,function(row)list(case_id=row$case_id,
    candidate=sprintf("N-M-T1-P0-L%02d",round(100*row$lambda)),origin=row$origin,lambda=row$lambda,
    reused=identical(row$action,"reuse_completed"),run_id=if(row$action=="reuse_completed")
      batch$reuse$original_run_id else row$case_id,
    record_dir=if(row$action=="reuse_completed")batch$reuse$record_dir else file.path(parent,row$case_id),
    receipt_path=file.path(parent,paste0(row$case_id,".missing"))))
  p <- list(rows=rows,reuse=batch$reuse,batch_manifest=pointer$manifest)
  report <- gsc_collect(p,"HOLD_REQUIRES_REVIEW",output)
  registry <- utils::read.csv(file.path(output,"case_registry.csv"))
  index <- readRDS(file.path(output,"forecast_registry.rds"))
  testthat::expect_equal(nrow(registry),18)
  testthat::expect_equal(sum(registry$state=="NOT_RETURNED"),17)
  testthat::expect_equal(report$qualified_cases,1)
  testthat::expect_identical(report$status,"HOLD_REQUIRES_REVIEW")
  testthat::expect_true(batch$reuse$original_run_id %in% index$run_id)
  testthat::expect_false("complexity_rank" %in% names(index))
  testthat::expect_false(report$selection_performed)
  testthat::expect_false(report$verification_outcomes_read)
  testthat::expect_equal(report$new_fits_started,0)
  testthat::expect_equal(nrow(utils::read.csv(file.path(output,"predictive_quantiles.csv"))),196)
})
