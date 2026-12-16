library(testthat)
root <- normalizePath(testthat::test_path("..",".."))
source(file.path(root,"R/calibration/real_diagnostic.R"))
source(file.path(root,"R/calibration/real_diagnostic_report.R"))

review_fixture <- function() {
  result <- list(kind="real_diagnostic_forecast_worker_v1",variant="exAL-M-T1",probability=.5,
    converged=FALSE,numerical_status="iteration_cap",source_adopted=FALSE,
    calibration_agreed=FALSE,production_fitting_qualified=FALSE,historical_draws_saved=FALSE,
    exact_restart=FALSE,target_dates=as.character(as.Date("2021-01-23")+1:28),
    forecast_log1p=matrix(1,256,28),endpoint_summaries=list(mean=c(0,0),covariance=diag(2)),
    factor_counts=c(4041,4069),factor_quadrature_accepted=TRUE,
    binding=list(synthetic_fixture=FALSE,historical_availability_qualified=FALSE,
      production_fitting_authorized=FALSE))
  list(result=result,receipt=result[c("variant","probability","converged","numerical_status")],
    campaign=list(origin="2021-01-23",n_draws=256))
}
test_that("finite predictive moments do not turn an iteration cap into convergence", {
  x <- review_fixture(); out <- do.call(qd_review_result,x)
  expect_true(out$forecast_finite); expect_true(out$factor_quadrature_accepted)
  expect_false(out$observed_stopping_criteria_satisfied)
  expect_false(out$production_fitting_qualified)
  expect_false(out$posterior_accuracy_assessed)
})
test_that("an invalid covariance and incomplete forecasts cannot be exported", {
  x <- review_fixture(); x$result$endpoint_summaries$covariance[1,1] <- -1
  expect_error(do.call(qd_review_result,x),"indefinite")
  x <- review_fixture(); x$result$forecast_log1p <- matrix(1,256,27)
  expect_error(do.call(qd_review_result,x),"incomplete")
  x <- review_fixture(); x$result$source_adopted <- TRUE
  expect_error(do.call(qd_review_result,x),"scope")
})
test_that("inverse-transform overflow remains visible without truncating tails", {
  x <- review_fixture(); x$result$forecast_log1p[1,1] <- 1000
  expect_false(do.call(qd_review_result,x)$inverse_transform_finite)
  expect_equal(x$result$forecast_log1p[1,1],1000)
})
