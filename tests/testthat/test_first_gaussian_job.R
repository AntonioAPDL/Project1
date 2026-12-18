first_job_repo <- normalizePath(testthat::test_path("..",".."))
source(file.path(first_job_repo,"R/calibration/first_gaussian_job.R"))
source(file.path(first_job_repo,"R/calibration/shared_gaussian_consumer.R"))

testthat::test_that("first-job eligibility holds numerical failures without promoting them", {
  policy <- list(extra_sweep_sigma_relative_limit=2.5e-4,extra_sweep_covariance_relative_limit=2.5e-4)
  f <- list(converged=TRUE,new_theta=list(sC_ens=list(array(rep(diag(2),2),c(2,2,2)))),
    variational_factors=list(forecast_covariance=list(list(S=diag(2)))),
    state_factor_consistency=list(sigma_mean_update_max_relative=1e-5,forecast_cov_update_max_relative=2e-5))
  testthat::expect_true(fg_acceptance(f,policy)$numerically_qualified)
  testthat::expect_false(fg_acceptance(f,policy,"fixture warning")$numerically_qualified)
  changed <- f;changed$converged <- FALSE
  testthat::expect_false(fg_acceptance(changed,policy)$numerically_qualified)
  changed <- f;changed$variational_factors$forecast_covariance[[1]]$S <- diag(c(1,0))
  testthat::expect_false(fg_acceptance(changed,policy)$numerically_qualified)
  changed <- f;changed$new_theta$sC_ens[[1]][1,1,1] <- NA_real_
  testthat::expect_false(fg_acceptance(changed,policy)$numerically_qualified)
  for(x in c(NA_real_,Inf,-1,.01)) {
    changed <- f;changed$state_factor_consistency$sigma_mean_update_max_relative <- x
    testthat::expect_false(fg_acceptance(changed,policy)$numerically_qualified)
  }
})

testthat::test_that("native constants reproduce the exact approved proposal without fitting", {
  pointer <- jsonlite::read_json(file.path(first_job_repo,"config/current_first_calibration_job.json"),simplifyVector=FALSE)
  p <- fg_read(fg_checked(pointer$proposal));owner <- shared_gaussian_owner(first_job_repo)
  constants <- fg_constants(owner,p,first_job_repo)
  testthat::expect_equal(constants$lambda,.97)
  testthat::expect_equal(constants$forecast_iw_epsilon0,365)
  testthat::expect_identical(constants$direct_regression$feature_names,c("PPT","SOIL"))
  changed <- p;changed$effective_constants$df_t <- .9
  testthat::expect_error(fg_constants(owner,changed,first_job_repo),"constants differ")
})
