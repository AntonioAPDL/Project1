source(testthat::test_path("..", "..", "R", "calibration", "driver_adapters.R"))
repo <- normalizePath(testthat::test_path("..", ".."))

testthat::test_that("physical support is explicit and never silently removes values", {
  z <- matrix(c(-.1, .1, .2, .4), 2L)
  got <- calibration_physical_forecast(z, "clip_zero")
  testthat::expect_identical(got$forecast_matrix, pmax(expm1(z), 0))
  testthat::expect_equal(got$negative_values_clipped, 1)
  testthat::expect_error(calibration_physical_forecast(z, "reject_negative"), "Negative")
  testthat::expect_error(calibration_physical_forecast(z * NA_real_, "clip_zero"), "Invalid")
  testthat::expect_error(calibration_physical_forecast(z, "unknown"), "Declare")
})

testthat::test_that("all Gaussian adapters preserve existing fitted prediction law", {
  h <- calibration_post_helpers(repo)
  withr::local_envvar(c(UNIFIED_NDLM_FORECAST_DRAWS = NA,
                         UNIFIED_NDLM_FORECAST_RESAMPLE = NA,
                         UNIFIED_NDLM_FORECAST_SEED = NA))
  set.seed(341)
  mean_draws <- matrix(stats::rnorm(48, 1.1, .2), 12L, 4L)
  variance <- matrix(rep(.15, 12L), 1L, dimnames = list("usgs", NULL))
  for (variant in c("N-U-T1", "N-M-T0", "N-M-T1")) {
    theta <- list(internal_scale = "log1p_cms")
    direct <- NULL
    if (variant == "N-U-T1") {
      theta$predictive_distribution <- list(
        family = "student_t", df = 49, location = rep(1.1, 4L),
        scale2 = rep(.1, 4L), internal_scale = "log1p_cms")
      direct <- mean_draws
    } else theta$forecast_mean_draws_loglog1p <- mean_draws
    fit <- list(new_theta = theta, samp_sigma = variance, y_fore_draws = direct)
    family <- if (variant == "N-U-T1") "univariate" else "multivariate"
    old <- h$owner$post_ndlm_fitted_predictive_draws(
      theta, sigma_draws = variance, direct_predictive_draws = direct,
      seed = 91L, family = family, resample = FALSE)
    before <- .Random.seed
    got <- calibration_gaussian_forecast(fit, variant, seed = 91L, repo_root = repo)
    testthat::expect_identical(got$forecast_matrix, pmax(expm1(old$predictive_log1p), 0))
    testthat::expect_identical(.Random.seed, before)
    testthat::expect_identical(fit$new_theta, theta)
    testthat::expect_identical(got$adapter$variant, variant)
  }
})

testthat::test_that("explicit sampling controls cannot be overridden by ambient settings", {
  withr::local_envvar(c(UNIFIED_NDLM_FORECAST_DRAWS = "999",
                         UNIFIED_NDLM_FORECAST_RESAMPLE = "TRUE",
                         UNIFIED_NDLM_FORECAST_SEED = "432"))
  fit <- list(new_theta = list(internal_scale = "log1p_cms",
    predictive_distribution = list(family = "student_t", df = 20,
      location = c(1, 2), scale2 = c(.2, .3), internal_scale = "log1p_cms")))
  a <- calibration_gaussian_forecast(fit, "N-U-T1", 91L, n_samp = 12L, repo_root = repo)
  b <- calibration_gaussian_forecast(fit, "N-U-T1", 91L, n_samp = 12L, repo_root = repo)
  testthat::expect_identical(a$forecast_matrix, b$forecast_matrix)
  testthat::expect_identical(dim(a$forecast_matrix), c(12L, 2L))
  testthat::expect_identical(Sys.getenv("UNIFIED_NDLM_FORECAST_SEED"), "432")
})

testthat::test_that("all six quantile adapter labels use the existing seven-anchor synthesis", {
  testthat::skip_if_not_installed("exdqlm")
  probs <- c(.05, .2, .35, .5, .65, .8, .95)
  cube <- array(NA_real_, c(7L, 16L, 4L))
  for (j in 1:7) for (t in 1:4) cube[j, , t] <- 1 + j / 15 + (1:16) / 150 + t / 50
  h <- calibration_post_helpers(repo)
  expected <- h$owner$post_synthesize_rearranged_sample_cube(
    cube, probs, n_samp = 24L, seed = 917L, grid_M = 101L,
    enforce_isotonic = TRUE, rearrange = TRUE, sort_draws_by_time = TRUE)
  for (variant in setdiff(calibration_models(), c("N-U-T1", "N-M-T0", "N-M-T1"))) {
    original <- cube
    got <- calibration_quantile_forecast(cube, probs, variant, 917L,
      n_samp = 24L, grid_M = 101L, repo_root = repo)
    testthat::expect_identical(got$forecast_matrix, pmax(expm1(expected$sample_mat), 0))
    testthat::expect_identical(got$anchors$synth_anchor_log1p, expected$anchor_quantiles)
    testthat::expect_identical(got$anchors$synth_empirical_log1p, expected$quantiles)
    testthat::expect_identical(cube, original)
    testthat::expect_true(got$adapter$sorted_marginals_not_joint_paths)
  }
  testthat::expect_error(calibration_quantile_forecast(cube, rev(probs), "AL-U-T1", 1L), "increasing")
  testthat::expect_error(calibration_quantile_forecast(cube, probs, "AL-U-T1", NULL), "integer forecast seed")
})

testthat::test_that("signed log1p draws are synthesized before the declared physical support policy", {
  testthat::skip_if_not_installed("exdqlm")
  probs <- c(.05, .2, .35, .5, .65, .8, .95)
  cube <- array(seq(-1, .5, length.out = 7 * 16 * 4), c(7, 16, 4))
  helper <- calibration_post_helpers(repo)
  expected <- helper$owner$post_synthesize_rearranged_sample_cube(cube, probs,
    n_samp = 24L, seed = 917L, grid_M = 101L,
    enforce_isotonic = TRUE, rearrange = TRUE, sort_draws_by_time = TRUE)
  for (variant in setdiff(calibration_models(), c("N-U-T1", "N-M-T0", "N-M-T1"))) {
    got <- calibration_quantile_forecast(cube, probs, variant, 917L,
      n_samp = 24L, grid_M = 101L, repo_root = repo)
    testthat::expect_identical(got$forecast_matrix, pmax(expm1(expected$sample_mat), 0))
    testthat::expect_identical(got$anchors$synth_anchor_log1p, expected$anchor_quantiles)
    testthat::expect_gt(got$negative_values_clipped, 0)
    testthat::expect_true(any(got$anchors$synth_anchor_log1p < 0))
  }
  testthat::expect_error(calibration_quantile_forecast(cube, probs, "AL-U-T1", 917L,
    n_samp = 24L, grid_M = 101L, support_policy = "reject_negative", repo_root = repo), "Negative physical")
})
