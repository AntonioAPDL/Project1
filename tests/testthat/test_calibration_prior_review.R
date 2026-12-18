review_repo <- normalizePath(testthat::test_path("..",".."))
source(file.path(review_repo,"R/model_audit/quantile_math_v3.R"))
source(file.path(review_repo,"R/calibration/prior_review.R"))
source(file.path(review_repo,"R/calibration/shared_gaussian_consumer.R"))

testthat::test_that("clean Gaussian constructor environment restores a single named variable", {
  keys <- names(Sys.getenv());keys <- keys[grepl("^(NDLM_|CALIBRATION_|DIRECT_REGRESSION_|UNIFIED_)",keys)]
  if(length(keys))withr::local_envvar(stats::setNames(rep(NA_character_,length(keys)),keys))
  withr::local_envvar(c(CALIBRATION_CODE_ROOT="original_fixture_root"))
  testthat::expect_identical(shared_gaussian_environment(review_repo,function()"returned"),"returned")
  testthat::expect_identical(Sys.getenv("CALIBRATION_CODE_ROOT"),"original_fixture_root")
  testthat::expect_error(shared_gaussian_environment(review_repo,function()stop("fixture_error")),"fixture_error")
  testthat::expect_identical(Sys.getenv("CALIBRATION_CODE_ROOT"),"original_fixture_root")
})

testthat::test_that("transfer response respects current forcing and finite-horizon gain", {
  X <- cbind(PPT=rep(1,28),SOIL=rep(0,28))
  x <- cpr_transfer_design(X,.97)
  testthat::expect_equal(x[,1],(1-.97^(1:28))/(1-.97))
  testthat::expect_equal(unname(x[1,1]),1)
  X[,1] <- c(1,rep(0,27))
  testthat::expect_equal(cpr_transfer_design(X,.95)[,1],.95^(0:27))
  testthat::expect_error(cpr_transfer_design(X,1),"Invalid")
})

testthat::test_that("new residual sampler agrees with independent quantile probability", {
  set.seed(4102)
  n <- 24000L
  for(p in c(.05,.5,.95))for(g in c(0,.5*qm3_support(p)[2])) {
    z <- cpr_quantile_residual(rep(2,n),rep(g,n),p)
    testthat::expect_equal(mean(z<=0),p,tolerance=.015)
    # Independent analytic convolution reference, not the new sampler.
    testthat::expect_equal(qm3_exal_cdf(0,p,g,sigma=2)$value,p,tolerance=1e-8)
  }
  testthat::expect_equal(cpr_al_iqr(.5),4*log(2))
})

testthat::test_that("wide t prior uses a stable bounded sampler without changing support", {
  set.seed(3101)
  z <- cpr_truncated_t(4000,c(-2,5),0,1e10,1)
  testthat::expect_true(all(z> -2 & z<5))
  testthat::expect_equal(mean(z),1.5,tolerance=.1)
  testthat::expect_error(cpr_truncated_t(4,c(1,1)),"Invalid")
})

testthat::test_that("state-prior audit reads the actual routed expressions", {
  Y <- matrix(c(1,2,3,4,2,4),2)
  for(route in c("U","drop","keep")) {
    got <- cpr_quantile_state_anchor(review_repo,route,Y)
    testthat::expect_equal(got$kk,.5*stats::sd(as.numeric(Y)))
    testthat::expect_equal(got$psi_variance,rep(.05*stats::sd(as.numeric(Y)),2))
    testthat::expect_match(got$source_expression,"0.1 \\* kk")
  }
})

testthat::test_that("M-T0 removes transfer while retaining the direct prior response", {
  X <- cbind(PPT=rep(1,28),SOIL=rep(2,28))
  anchor <- list(psi_variance=c(1,1),zeta_variance=2,covariance_units="analysis_state_covariance")
  set.seed(44)
  got <- cpr_predictive_summaries(X,.97,anchor,rep(1,128),rep(0,128),.5,"N",keep_transfer=FALSE)
  testthat::expect_equal(got$per_lead$transfer_width90,rep(0,28))
  testthat::expect_true(all(got$per_lead$direct_width90>0))
  testthat::expect_false(got$posterior_forecast)
  testthat::expect_false(got$process_innovations_simulated)
})
