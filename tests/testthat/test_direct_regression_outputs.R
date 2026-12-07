repo_direct_outputs <- normalizePath(testthat::test_path("..", ".."))
source(file.path(repo_direct_outputs, "R", "calibration", "driver_adapters.R"))
source(file.path(repo_direct_outputs, "R", "calibration", "compact_outputs.R"))
direct_post_owner <- new.env(parent = globalenv())
sys.source(file.path(repo_direct_outputs, "R", "environmetrics", "02_helpers_core.R"),
  envir = direct_post_owner)

testthat::test_that("saved loading selection includes direct covariance terms and fails closed", {
  C <- matrix(c(1, .3, -.2, .3, 2, .4, -.2, .4, 1), 3)
  H <- rbind(c(1, 2, 1), c(1, -3, 1))
  theta <- list(sm = matrix(1, 3, 2),
    direct_regression_metadata = list(specification_id = "direct_transfer_v1",
      gauge_loadings_history = H, gauge_loadings_forecast = list(H)))
  for (i in 1:2) {
    h <- direct_post_owner$post_covariate_state_loading(theta, "history", i)
    testthat::expect_equal(h, H[i, ])
    got <- direct_post_owner$post_complete_location_moments(c(.2, .4, -.1), C, h)
    testthat::expect_equal(unname(got["mean"]), sum(c(.2, .4, -.1) * H[i, ]))
    testthat::expect_equal(unname(got["variance"]), sum(outer(H[i, ], H[i, ]) * C))
    testthat::expect_equal(direct_post_owner$post_covariate_state_loading(theta,
      "forecast", i, segment = 1L, local_index = i), H[i, ])
  }
  testthat::expect_null(direct_post_owner$post_covariate_state_loading(list(), "history", 1L))
  testthat::expect_error(direct_post_owner$post_covariate_state_loading(
    list(specification_id = "direct_transfer_v1"), "history", 1L), "lacks its saved complete")
})

testthat::test_that("compact records retain a bound small new-model identity", {
  spec <- calibration_model_specification(list(specification_id = "direct_transfer_v1",
    settings = list(feature_names = c("PPT", "SOIL"), prior_variance = .5, discount = .9999)))
  root <- tempfile("direct-compact-"); dir.create(root)
  withr::defer(unlink(root, recursive = TRUE))
  code <- file.path(root, "source.txt"); writeLines("synthetic fixture", code)
  metadata <- list(run_id = "direct_fixture", origin = "2021-01-23", role = "fixture",
    variant = "AL-M-T0", decision_time = "2021-01-23T23:59:00Z",
    source_revision = "fixture_revision", effective_config = list(lambda = .97),
    seed = list(value = 23L), status = "capped_diagnostic", iterations = 1L,
    representation_kind = "monte_carlo_marginals",
    source_refs = list(cco_file_ref(code)), input_refs = list(cco_file_ref(code)))
  metadata <- calibration_compact_model_metadata(metadata,
    list(adapter = list(model_specification = spec)))
  forecasts <- matrix(seq(.1, 1.2, length.out = 12), 6, 2)
  out <- cco_export(forecasts, c("2021-01-24", "2021-01-25"), metadata,
    file.path(root, "compact"))
  testthat::expect_identical(out$record$metadata$model_specification, spec)
  testthat::expect_identical(out$manifest$model_specification_id, "direct_transfer_v1")
  testthat::expect_identical(out$manifest$model_direct_configuration_sha256, spec$direct_configuration_sha256)
  testthat::expect_lt(out$storage_measurement$total_bytes, 50000)
  bad <- metadata; bad$model_specification$prior_variance <- 10
  testthat::expect_error(cco_metadata(bad), "specification hash mismatch")
  testthat::expect_error(calibration_compact_model_metadata(bad,
    list(adapter = list(model_specification = spec))), "specifications differ")
  testthat::expect_error(calibration_compact_model_metadata(metadata,
    list(adapter = list())), "without new-model identity")
  constituents <- list(specification_id = "direct_transfer_v1", probabilities = c(.05, .5, .95),
    constituents = rep(list(spec), 3L))
  constituents$constituents[[1L]]$prior_variance <- .2
  # Rebuild each constituent's identity from its declared settings.
  combined <- calibration_model_specification(constituents)
  metadata$model_specification <- combined
  testthat::expect_no_error(cco_metadata(metadata))
  testthat::expect_false(identical(combined$constituents[[1L]]$direct_configuration_sha256,
    combined$constituents[[2L]]$direct_configuration_sha256))
  out2 <- cco_export(forecasts, c("2021-01-24", "2021-01-25"), metadata,
    file.path(root, "constituents"))
  testthat::expect_identical(out2$record$metadata$model_specification, combined)
})
