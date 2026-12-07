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
    testthat::expect_null(got$record$metadata$model_specification)
    testthat::expect_null(got$manifest$model_specification_id)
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
    testthat::expect_null(got$record$metadata$model_specification)
    testthat::expect_null(got$manifest$model_specification_id)
  }
  testthat::expect_error(calibration_finalize_quantile(cube[c(1, 4, 7), , ],
    c(.05, .5, .95), dates, final_metadata("AL-U-T1"), file.path(tmp, "bad"),
    931L, repo_root = repo_final), "seven fitted")
})

# Independent small expected metadata, rather than the constructor under test.
# These numbers are synthetic fixture controls, not selected model settings.
final_direct_expected <- function(variance = .5, rule = NULL) {
  out <- list(specification_id = "direct_transfer_v1",
    direct_feature_names = c("PPT", "SOIL"),
    identity_scope = "direct_regression_and_declared_forecast_rule",
    prior_mean = 0, prior_variance = variance, discount = .9999,
    coefficient_scope = "common_gauge_and_product_component", forecast_direct_active = TRUE)
  if (!is.null(rule)) out$univariate_quantile_forecast_rule <- rule
  out$direct_configuration_sha256 <- digest::digest(jsonlite::toJSON(out,
    auto_unbox = TRUE, digits = NA, null = "null"), algo = "sha256", serialize = FALSE)
  out
}

final_direct_raw <- function(variance = .5, rule = NULL) {
  out <- list(specification_id = "direct_transfer_v1",
    settings = list(feature_names = c("PPT", "SOIL"),
      prior_variance = variance, discount = .9999))
  if (!is.null(rule)) out$forecast_rule <- rule
  out
}

final_gaussian_fixture <- function(variant, direct = TRUE) {
  theta <- list(internal_scale = "log1p_cms")
  if (variant == "N-U-T1") theta$predictive_distribution <- list(
    family = "student_t", df = 31, location = c(1, 1.1),
    scale2 = c(.1, .2), internal_scale = "log1p_cms") else
      theta$forecast_mean_draws_loglog1p <- matrix(seq(.8, 1.2, length.out = 24), 12)
  out <- list(new_theta = theta, samp_sigma = matrix(.1, 1, 12,
    dimnames = list("usgs", NULL)))
  if (direct) {
    out$model_specification <- final_direct_raw()
    out$new_theta$covariate_state <- final_direct_raw()
  }
  out
}

testthat::test_that("all Gaussian finalizers bind the effective direct identity and check requests", {
  withr::local_envvar(c(UNIFIED_NDLM_FORECAST_DRAWS = NA,
    UNIFIED_NDLM_FORECAST_RESAMPLE = NA, UNIFIED_NDLM_FORECAST_SEED = NA))
  tmp <- withr::local_tempdir()
  dates <- c("2022-12-26", "2022-12-27")
  expected <- final_direct_expected()
  for (variant in c("N-U-T1", "N-M-T0", "N-M-T1")) {
    fit <- final_gaussian_fixture(variant)
    requested <- final_metadata(variant)
    # Both automatic promotion and agreement with an explicit request matter.
    if (variant != "N-U-T1") requested$model_specification <- expected
    got <- calibration_finalize_gaussian(fit, dates, requested,
      file.path(tmp, variant), 931L, repo_root = repo_final)
    replay <- cco_read(file.path(tmp, variant))
    testthat::expect_identical(replay$record$metadata$model_specification, expected)
    testthat::expect_identical(replay$record$metadata$forecast_adapter$model_specification, expected)
    testthat::expect_identical(replay$manifest$model_specification_id, "direct_transfer_v1")
    testthat::expect_identical(replay$manifest$model_direct_configuration_sha256,
      expected$direct_configuration_sha256)
    testthat::expect_identical(replay$record$forecast_matrix, got$record$forecast_matrix)
    testthat::expect_identical(replay$record$metadata$effective_config, requested$effective_config)
    wrong <- final_metadata(variant); wrong$model_specification <- final_direct_expected(.8)
    rejected <- file.path(tmp, paste0(variant, "_wrong_request"))
    testthat::expect_error(calibration_finalize_gaussian(fit, dates, wrong,
      rejected, 931L, repo_root = repo_final), "model specifications differ")
    testthat::expect_false(file.exists(rejected))
    fit$new_theta$covariate_state <- final_direct_raw(.8)
    testthat::expect_error(calibration_gaussian_forecast(fit, variant, 931L,
      repo_root = repo_final), "Fitted Gaussian result and state model specifications differ")
  }
  requested <- final_metadata("N-U-T1"); requested$model_specification <- expected
  rejected <- file.path(tmp, "legacy_mislabeled")
  testthat::expect_error(calibration_finalize_gaussian(
    final_gaussian_fixture("N-U-T1", direct = FALSE), dates, requested,
    rejected, 931L, repo_root = repo_final), "without new-model identity")
  testthat::expect_false(file.exists(rejected))
})

testthat::test_that("six quantile finalizers retain all constituent identities and reject mismatches", {
  testthat::skip_if_not_installed("exdqlm")
  tmp <- withr::local_tempdir()
  dates <- c("2022-12-26", "2022-12-27")
  for (variant in setdiff(calibration_models(), c("N-U-T1", "N-M-T0", "N-M-T1"))) {
    rule <- if (endsWith(variant, "U-T1")) "historical_discount" else NULL
    variances <- c(.3, rep(.5, 6L))
    expected <- list(specification_id = "direct_transfer_v1",
      identity_scope = "quantile_constituent_direct_specifications",
      probabilities = cco_probabilities,
      constituents = lapply(variances, final_direct_expected, rule = rule))
    expected$direct_configuration_sha256 <- digest::digest(jsonlite::toJSON(expected,
      auto_unbox = TRUE, digits = NA, null = "null"), algo = "sha256", serialize = FALSE)
    raw <- list(specification_id = "direct_transfer_v1", probabilities = cco_probabilities,
      constituents = lapply(variances, final_direct_raw, rule = rule))
    cube <- array(seq(1, 2, length.out = 7 * 12 * 2), c(7, 12, 2))
    attr(cube, "model_specification") <- raw
    requested <- final_metadata(variant)
    if (startsWith(variant, "exAL")) requested$model_specification <- expected
    if (startsWith(variant, "exAL")) {
      attr(cube, "model_specification") <- NULL
      got <- calibration_finalize_quantile(cube, cco_probabilities, dates,
        requested, file.path(tmp, variant), 931L, grid_M = 101L, repo_root = repo_final,
        model_specification = raw)
    } else got <- calibration_finalize_quantile(cube, cco_probabilities, dates,
      requested, file.path(tmp, variant), 931L, grid_M = 101L, repo_root = repo_final)
    replay <- cco_read(file.path(tmp, variant))
    testthat::expect_identical(replay$record$metadata$model_specification, expected)
    testthat::expect_identical(replay$record$metadata$forecast_adapter$model_specification, expected)
    testthat::expect_identical(replay$manifest$model_direct_configuration_sha256,
      expected$direct_configuration_sha256)
    testthat::expect_length(replay$record$metadata$model_specification$constituents, 7L)
    testthat::expect_identical(replay$record$forecast_matrix, got$record$forecast_matrix)
    testthat::expect_identical(replay$record$metadata$effective_config, requested$effective_config)
    wrong_spec <- expected
    wrong_spec$constituents[[1L]] <- final_direct_expected(.8, rule)
    wrong_spec$direct_configuration_sha256 <- NULL
    wrong_spec$direct_configuration_sha256 <- digest::digest(jsonlite::toJSON(wrong_spec,
      auto_unbox = TRUE, digits = NA, null = "null"), algo = "sha256", serialize = FALSE)
    wrong <- requested; wrong$model_specification <- wrong_spec
    rejected <- file.path(tmp, paste0(variant, "_wrong_request"))
    testthat::expect_error(calibration_finalize_quantile(cube, cco_probabilities, dates,
      wrong, rejected, 931L, grid_M = 101L, repo_root = repo_final,
      model_specification = raw), "model specifications differ")
    testthat::expect_false(file.exists(rejected))
    bad_raw <- raw; bad_raw$probabilities[1L] <- .04
    attr(cube, "model_specification") <- bad_raw
    testthat::expect_error(calibration_quantile_forecast(cube, cco_probabilities,
      variant, 931L, grid_M = 101L, repo_root = repo_final),
      "Forecast probabilities and constituent model specifications differ")
    rejected <- file.path(tmp, paste0(variant, "_conflicting_actual_identity"))
    testthat::expect_error(calibration_finalize_quantile(cube, cco_probabilities, dates,
      requested, rejected, 931L, grid_M = 101L, repo_root = repo_final,
      model_specification = raw), "Forecast cube and supplied model specifications differ")
    testthat::expect_false(file.exists(rejected))
    attr(cube, "model_specification") <- NULL
    requested$model_specification <- expected
    rejected <- file.path(tmp, paste0(variant, "_missing_actual_identity"))
    testthat::expect_error(calibration_finalize_quantile(cube, cco_probabilities, dates,
      requested, rejected, 931L, grid_M = 101L, repo_root = repo_final), "without new-model identity")
    testthat::expect_false(file.exists(rejected))
  }
})

testthat::test_that("an invalid adapter identity cannot be promoted as effective metadata", {
  spec <- final_direct_expected(); spec$direct_configuration_sha256 <- strrep("0", 64)
  adapted <- calibration_physical_forecast(matrix(1, 12, 2), "clip_zero")
  adapted$adapter <- list(variant = "N-U-T1", seed = 931L,
    representation_kind = "monte_carlo_marginals", model_specification = spec,
    source_refs = final_metadata("N-U-T1")$source_refs)
  rejected <- file.path(withr::local_tempdir(), "invalid_identity")
  testthat::expect_error(calibration_finalize_forecast(adapted,
    c("2022-12-26", "2022-12-27"), final_metadata("N-U-T1"), rejected,
    adapter_source = file.path(repo_final, "R/calibration/driver_adapters.R")), "invalid identity")
  testthat::expect_false(file.exists(rejected))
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
