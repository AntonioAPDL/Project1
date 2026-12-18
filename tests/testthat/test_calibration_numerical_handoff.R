handoff_repo <- normalizePath(testthat::test_path("..", ".."))
source(file.path(handoff_repo, "R/calibration/compact_outputs.R"))
source(file.path(handoff_repo, "R/calibration/selection.R"))
source(file.path(handoff_repo, "R/calibration/verification_scores.R"))

handoff_fixture <- function(root) {
  write <- function(x,p)jsonlite::write_json(x,p,auto_unbox=TRUE,digits=NA,null="null")
  proposal <- file.path(root,"proposal.json");approval <- file.path(root,"approval.json")
  constants <- list(lambda=.97, harmonics=c(1,2), direct=list(features=c("PPT","SOIL")))
  write(list(variant="N-M-T1",origin="2021-01-23",effective_constants=constants,
    numerical_acceptance=list(extra_sweep_sigma_relative_limit=2.5e-4,
      extra_sweep_covariance_relative_limit=2.5e-4)),proposal)
  write(list(proposal=cco_file_ref(proposal),single_job_fitting_authorized=TRUE,
    maximum_fits=1L),approval)
  record_dir <- file.path(root,"compact")
  metadata <- list(run_id="first",origin="2021-01-23",role="calibration",variant="N-M-T1",
    decision_time="2021-01-23T23:59:00Z",source_revision="fixture",
    effective_config=list(constants=constants),seed=list(forecast=1L),
    status="NUMERICALLY_QUALIFIED_UNSCORED",iterations=50L,
    representation_kind="monte_carlo_marginals",
    source_refs=list(cco_file_ref(proposal)),input_refs=list(cco_file_ref(approval)))
  cco_export(matrix(1,2,28),as.character(as.Date("2021-01-23")+1:28),metadata,record_dir)
  review <- list(kind="approved_first_gaussian_job_review_v1",numerically_qualified=TRUE,
    checks=as.list(setNames(rep(TRUE,5),c("native_convergence","warnings_absent",
      "positive_definite_forecast_covariances","sigma_extra_sweep","covariance_extra_sweep"))),
    warnings=list(),forecast_replay_exact=TRUE,forecast_finite=TRUE,iterations=50L,
    state_factor_consistency=list(final_state_refreshed=TRUE,
      sigma_mean_update_max_relative=1e-7,forecast_cov_update_max_relative=1e-5),
    forecast_ref=cco_file_ref(file.path(record_dir,"forecast.rds")),
    proposal=cco_file_ref(proposal),approval=cco_file_ref(approval))
  review_path <- file.path(root,"review.json");write(review,review_path)
  list(record_dir=record_dir,record=cco_read(record_dir)$record,review=review,
    review_path=review_path,ref=cco_file_ref(review_path),write=write)
}

testthat::test_that("native review enables exact immutable reuse, never a status-only promotion", {
  x <- handoff_fixture(withr::local_tempdir())
  original_hash <- cco_sha256(file.path(x$record_dir,"forecast.rds"))
  testthat::expect_false(calibration_record_eligibility(x$record,x$record_dir,"converged"))
  testthat::expect_true(calibration_record_eligibility(x$record,x$record_dir,"converged",x$ref))
  testthat::expect_false(calibration_record_eligibility(x$record,x$record_dir,"conjugate_complete",x$ref))
  # Numerical eligibility without verification must NOT supply a ranked score.
  index <- data.frame(candidate="base",origin="2021-01-23",variant="N-M-T1",
    run_id="first",record_dir=x$record_dir,complexity_rank=0L)
  index$numerical_review_ref <- list(x$ref)
  out <- calibration_rank_records(index,"2021-01-23","converged",0,0)
  testthat::expect_null(out$winner)
  testthat::expect_false(out$summary$eligible)
  obs <- data.frame(target_date=x$record$target_dates,observed_raw=rep(1,28),
    eligible=TRUE,exclusion_reason="")
  sidecar <- paste0(x$record_dir,"-verification")
  calibration_export_verification(x$record_dir,obs,list(x$ref),sidecar)
  index$verification_dir <- sidecar
  out <- calibration_rank_records(index,"2021-01-23","converged",0,0)
  testthat::expect_identical(out$winner,"base")
  testthat::expect_true(out$policy$explicit_numerical_reviews)
  testthat::expect_identical(cco_sha256(file.path(x$record_dir,"forecast.rds")),original_hash)
  testthat::expect_null(cco_read(x$record_dir)$record$scores)
})

testthat::test_that("failed, mismatched and modified evidence cannot qualify a cached forecast", {
  x <- handoff_fixture(withr::local_tempdir())
  check <- function(review) {
    x$write(review,x$review_path)
    calibration_record_eligibility(x$record,x$record_dir,"converged",cco_file_ref(x$review_path))
  }
  for(field in names(x$review$checks)) {
    review <- x$review;review$checks[[field]] <- FALSE
    testthat::expect_false(check(review))
  }
  for(field in c("numerically_qualified","forecast_replay_exact","forecast_finite")) {
    review <- x$review;review[[field]] <- FALSE
    testthat::expect_false(check(review))
  }
  review <- x$review;review$warnings <- list("warning")
  testthat::expect_false(check(review))
  review <- x$review;review$state_factor_consistency$forecast_cov_update_max_relative <- 1
  testthat::expect_false(check(review))
  review <- x$review;review$iterations <- 20L
  testthat::expect_error(check(review),"iterations differ")
  review <- x$review;review$checks$native_convergence <- NULL
  testthat::expect_error(check(review),"Incomplete native")
  other <- handoff_fixture(withr::local_tempdir())
  review <- x$review;review$forecast_ref <- other$review$forecast_ref
  testthat::expect_error(check(review),"different forecast")
  x$write(x$review,x$review_path)
  record <- x$record;record$metadata$effective_config$constants$lambda <- .99
  testthat::expect_error(calibration_record_eligibility(record,x$record_dir,"converged",x$ref),
    "settings or iterations")
  cat(" ",file=x$review_path,append=TRUE)
  testthat::expect_error(calibration_record_eligibility(x$record,x$record_dir,"converged",x$ref),"hash mismatch")
})
