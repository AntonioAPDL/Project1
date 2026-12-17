library(testthat)
root<-normalizePath(test_path("..",".."))
source(file.path(root,"R/calibration/real_diagnostic_report.R"))

test_that("receipt reporting accepts JSON rounding without relaxing model evidence", {
  original<-list(method="iw_coordinate",state_factor_concentration=366,
    updated_concentration=366,effective_state_blend=1,effective_covariance_blend=1,
    scatter_method="RTS_filtered_gain_exact_lag",prior_plus_entropy=-0.008572587985327118,
    global_fixed_model_ELBO_certified=FALSE,recomputation_maximum_error=0,recomputation_passed=TRUE)
  decoded<-jsonlite::fromJSON(jsonlite::toJSON(original,auto_unbox=TRUE,digits=NA),simplifyVector=FALSE)
  expect_true(qd_covariance_receipt_equal(original,decoded))
  exal<-original;exal$prior_plus_entropy<--0.011387742680199153
  exal_json<-jsonlite::fromJSON(jsonlite::toJSON(exal,auto_unbox=TRUE,digits=NA),simplifyVector=FALSE)
  expect_true(qd_covariance_receipt_equal(exal,exal_json))
  rounded<-decoded;rounded$prior_plus_entropy<-original$prior_plus_entropy*(1+.Machine$double.eps)
  expect_true(qd_covariance_receipt_equal(original,rounded))
  for(field in c("state_factor_concentration","updated_concentration","effective_state_blend",
      "effective_covariance_blend","recomputation_maximum_error")) {
    changed<-decoded;changed[[field]]<-changed[[field]]+1e-12
    expect_false(qd_covariance_receipt_equal(original,changed))
  }
  changed<-decoded;changed$prior_plus_entropy<-changed$prior_plus_entropy+1e-12
  expect_false(qd_covariance_receipt_equal(original,changed))
  changed<-decoded;changed$method<-"legacy_plugin"
  expect_false(qd_covariance_receipt_equal(original,changed))
  changed<-decoded;changed$global_fixed_model_ELBO_certified<-TRUE
  expect_false(qd_covariance_receipt_equal(original,changed))
  changed<-decoded;changed$recomputation_passed<-FALSE
  expect_false(qd_covariance_receipt_equal(original,changed))
  for(value in list(NA_real_,Inf,numeric(),c(0,1),"-0.008")) {
    changed<-decoded;changed$prior_plus_entropy<-value
    expect_false(qd_covariance_receipt_equal(original,changed))
  }
  expect_false(qd_covariance_receipt_equal(original,decoded[-1]))
  zero<-list(prior_plus_entropy=0);different<-list(prior_plus_entropy=1e-20)
  expect_true(qd_covariance_receipt_equal(zero,zero))
  expect_false(qd_covariance_receipt_equal(zero,different))
})
