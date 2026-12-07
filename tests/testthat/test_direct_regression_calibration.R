repo_direct <- normalizePath(testthat::test_path("..", ".."))
source(file.path(repo_direct, "R", "calibration", "direct_regression.R"))
source(file.path(repo_direct, "R", "calibration", "input_contract.R"))

direct_fixture_env <- c(DIRECT_REGRESSION_ENABLED = "true",
  DIRECT_REGRESSION_FEATURES = "SOIL,PPT", DIRECT_REGRESSION_PRIOR_VARIANCE = "0.5",
  DIRECT_REGRESSION_DISCOUNT = "0.9999", DIRECT_REGRESSION_U_FORECAST_RULE = "historical_discount")

testthat::test_that("opt-in input metadata preserves explicit features and controls", {
  withr::local_envvar(c(direct_fixture_env, CALIBRATION_CODE_ROOT = repo_direct))
  hist <- matrix(c(1:6, seq(.1, .6, .1)), 6, 2,
    dimnames = list(NULL, c("PPT", "SOIL")))
  future <- matrix(c(7:9, .7, .8, .9), 3, 2,
    dimnames = list(NULL, c("PPT", "SOIL")))
  inputs <- list(X_hist = hist, X_future = future,
    calibration = list(fitting_authorized = FALSE))
  old_env <- Sys.getenv(names(direct_fixture_env))
  for (v in c("N-U-T1", "N-M-T0", "N-M-T1", "AL-U-T1", "AL-M-T0",
              "AL-M-T1", "exAL-U-T1", "exAL-M-T0", "exAL-M-T1")) {
    out <- calibration_direct_apply_inputs(inputs, variant = v)
    testthat::expect_identical(out$X_direct_hist, hist[, c("SOIL", "PPT")])
    testthat::expect_identical(out$X_direct_future, future[, c("SOIL", "PPT")])
    testthat::expect_identical(out$X_hist, hist)
    testthat::expect_identical(out$X_future, future)
    testthat::expect_identical(out$calibration$fitting_authorized, FALSE)
    testthat::expect_identical(out$direct_regression$specification_id, "direct_transfer_v1")
    testthat::expect_true(out$direct_regression$forecast_direct_active)
    testthat::expect_match(out$direct_regression$configuration_sha256, "^[0-9a-f]{64}$")
    testthat::expect_identical(out$direct_regression,
      calibration_direct_apply_inputs(inputs, variant = v)$direct_regression)
  }
  testthat::expect_identical(Sys.getenv(names(direct_fixture_env)), old_env)
})

testthat::test_that("off path is unchanged and declarations cannot override active controls", {
  withr::local_envvar(c(direct_fixture_env, CALIBRATION_CODE_ROOT = repo_direct))
  settings <- list(enabled = TRUE, feature_names = c("SOIL", "PPT"),
    prior_variance = .5, discount = .9999)
  testthat::expect_no_error(calibration_direct_configuration(settings, "AL-M-T0"))
  settings$discount <- .99
  testthat::expect_error(calibration_direct_configuration(settings), "Declared and active")
  withr::local_envvar(c(DIRECT_REGRESSION_ENABLED = "false"))
  x <- list(y = 1:3, arbitrary_old_field = "unchanged")
  testthat::expect_identical(calibration_direct_apply_inputs(x), x)
  testthat::expect_error(calibration_direct_configuration(list(enabled = TRUE,
    feature_names = "SOIL", prior_variance = .5, discount = .99)), "Declared and active")
})

testthat::test_that("direct covariance dimensions are retained in both forecast variants", {
  for (family in c("N", "AL", "exAL")) for (mode in c("T0", "T1")) {
    d <- 3L * 2L + 3L + if (mode == "T1") 2L else 0L
    out <- calibration_covariance_witness(paste(family, "M", mode, sep = "-"),
      diag(d), c = 1, epsilon = 10, n_features = 1L,
      common_dim = 2L, n_direct = 3L)
    testthat::expect_equal(out$d, d)
    testthat::expect_equal(if (family == "N") nrow(out$S0) else
      nrow(out$covariance_mean_used), d)
  }
})
