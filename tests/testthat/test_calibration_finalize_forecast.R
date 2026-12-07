repo_final <- normalizePath(testthat::test_path("..", ".."))
source(file.path(repo_final, "R/calibration/compact_outputs.R"))
source(file.path(repo_final, "R/calibration/driver_adapters.R"))
source(file.path(repo_final, "R/calibration/finalize_forecast.R"))

final_metadata <- function(variant) list(run_id = paste0("fixture-", variant),
  origin = "2022-12-25", role = "fixture", variant = variant,
  decision_time = "2022-12-25T12:00:00Z", source_revision = "fixture",
  effective_config = list(purpose = "forecast-only interface qualification"),
  seed = list(forecast = 931L), status = "iteration_capped_diagnostic", iterations = 2,
  representation_kind = "monte_carlo_marginals",
  source_refs = list(cco_file_ref(file.path(repo_final, "R/calibration/driver_adapters.R"))),
  input_refs = list(cco_file_ref(file.path(repo_final, "tests/testthat/test_calibration_finalize_forecast.R"))))

testthat::test_that("Gaussian finalizers retain exact forecasts and numerical status", {
  withr::local_envvar(c(UNIFIED_NDLM_FORECAST_DRAWS = NA,
    UNIFIED_NDLM_FORECAST_RESAMPLE = NA, UNIFIED_NDLM_FORECAST_SEED = NA))
  tmp <- withr::local_tempdir()
  dates <- as.character(as.Date("2022-12-25") + 1:28)
  for (variant in c("N-U-T1", "N-M-T0", "N-M-T1")) {
    theta <- list(internal_scale = "log1p_cms")
    if (variant == "N-U-T1") theta$predictive_distribution <- list(
      family = "student_t", df = 31, location = rep(1, 28),
      scale2 = rep(.1, 28), internal_scale = "log1p_cms") else
        theta$forecast_mean_draws_loglog1p <- matrix(rep(seq(.8, 1.2, length.out = 12), 28), 12)
    fit <- list(new_theta = theta, samp_sigma = matrix(.1, 1, 12,
      dimnames = list("usgs", NULL)))
    adapted <- calibration_gaussian_forecast(fit, variant, 931L, repo_root = repo_final)
    got <- calibration_finalize_gaussian(fit, dates, final_metadata(variant),
      file.path(tmp, variant), 931L, repo_root = repo_final)
    testthat::expect_identical(got$record$forecast_matrix, adapted$forecast_matrix)
    testthat::expect_identical(got$record$metadata$status, "iteration_capped_diagnostic")
    testthat::expect_false(got$record$capabilities$exact_restart)
    testthat::expect_identical(got$record$metadata$forecast_adapter$seed, 931L)
  }
})

testthat::test_that("six full quantile finalizers preserve anchors and predictive summaries", {
  testthat::skip_if_not_installed("exdqlm")
  tmp <- withr::local_tempdir()
  dates <- as.character(as.Date("2022-12-25") + 1:28)
  cube <- array(seq(1, 2, length.out = 7 * 12 * 28), c(7, 12, 28))
  for (variant in setdiff(calibration_models(), c("N-U-T1", "N-M-T0", "N-M-T1"))) {
    got <- calibration_finalize_quantile(cube, cco_probabilities, dates,
      final_metadata(variant), file.path(tmp, variant), 931L, grid_M = 101L,
      repo_root = repo_final)
    replay <- cco_read(file.path(tmp, variant))
    testthat::expect_identical(replay$record$forecast_matrix, got$record$forecast_matrix)
    testthat::expect_identical(replay$record$final_quantiles_raw,
      cco_quantiles(got$record$forecast_matrix))
    testthat::expect_true(got$record$metadata$forecast_adapter$sorted_marginals_not_joint_paths)
    testthat::expect_false(got$record$capabilities$exact_restart)
  }
  testthat::expect_error(calibration_finalize_quantile(cube[c(1, 4, 7), , ],
    c(.05, .5, .95), dates, final_metadata("AL-U-T1"), file.path(tmp, "bad"),
    931L, repo_root = repo_final), "seven fitted")
})

testthat::test_that("finalization rejects wrong provenance rather than marking completion", {
  matrix <- matrix(1, 12, 28)
  adapted <- calibration_physical_forecast(matrix, "clip_zero")
  adapted$adapter <- list(variant = "N-U-T1", seed = 931L,
    representation_kind = "monte_carlo_marginals", source_refs = final_metadata("N-U-T1")$source_refs)
  tmp <- withr::local_tempdir()
  dates <- as.character(as.Date("2022-12-25") + 1:28)
  testthat::expect_error(calibration_finalize_forecast(adapted, dates,
    final_metadata("N-M-T1"), file.path(tmp, "wrong")), "variant mismatch")
  meta <- final_metadata("N-U-T1"); meta$seed$forecast <- 12L
  testthat::expect_error(calibration_finalize_forecast(adapted, dates, meta,
    file.path(tmp, "seed")), "actual adapter seed")
  testthat::expect_false(dir.exists(file.path(tmp, "wrong")))
  meta <- final_metadata("N-U-T1"); meta$seed <- list(fit = 123L)
  adapted$adapter$seed <- NULL
  testthat::expect_error(calibration_finalize_forecast(adapted, dates, meta,
    file.path(tmp, "missing-seed")), "integer forecast seed")
})
