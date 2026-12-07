source(testthat::test_path("..", "..", "R", "calibration", "compact_outputs.R"))

compact_fixture <- function() {
  root <- tempfile("compact_fixture_")
  dir.create(root)
  source <- file.path(root, "source.txt"); input <- file.path(root, "input.txt")
  truth <- file.path(root, "verification.rds")
  writeLines("frozen synthetic source", source)
  writeLines("frozen synthetic inputs", input)
  targets <- c("2021-01-24", "2021-01-25")
  saveRDS(data.frame(target_date = targets, observed_raw = c(1.5, 4)), truth)
  list(root = root, targets = targets, matrix = matrix(c(0:3, 2:5), 4L, 2L),
    truth = truth, metadata = list(run_id = "fixture_n_mt1", origin = "2021-01-23",
      role = "fixture", variant = "N_M_T1", decision_time = "2021-01-23T23:00:00Z",
      source_revision = "explicit_fixture_revision", effective_config = list(lambda = .97),
      seed = list(value = 123L, kind = "Mersenne-Twister"), status = "complete",
      iterations = 2L, representation_kind = "monte_carlo_marginals",
      source_refs = list(cco_file_ref(source)), input_refs = list(cco_file_ref(input))))
}

testthat::test_that("seven final quantiles give hand-calculated WIS and interval decomposition", {
  x <- matrix(0:3, 4L, 1L)
  answer <- cco_score(x, 1.5)
  testthat::expect_equal(unname(answer$final_quantiles_raw[, 1]), c(.15, .6, 1.05, 1.5, 1.95, 2.4, 2.85))
  testthat::expect_equal(answer$per_target$wis_raw, 2 * .81 / 7, tolerance = 1e-14)
  # Independently calculate standard WIS using median + interval scores.
  standard <- (.5 * 0 + sum(c(.1, .4, .7)/2 * c(2.7, 1.8, .9))) / 3.5
  testthat::expect_equal(answer$per_target$wis_raw, standard, tolerance = 1e-14)
  testthat::expect_equal(answer$per_target$effective_values, 4L)
  testthat::expect_true(all(answer$quantile_coverage$observed_below_or_equal ==
    (1.5 <= answer$quantile_coverage$quantile_raw)))
  testthat::expect_true(all(answer$intervals$covered))
  testthat::expect_equal(answer$intervals$width_raw, c(2.4, 2.7, 2.85))
})

testthat::test_that("finite ECDF CRPS differs from explicitly labelled legacy approximation", {
  answer <- cco_score(matrix(0:3, 4L), 1.5)$per_target
  testthat::expect_equal(answer$crps_ecdf_raw, .375, tolerance = 1e-14)
  testthat::expect_equal(answer$legacy_k_over_m_plus_1_raw, .5, tolerance = 1e-14)
  # Independent O(n^2) energy formula across ties, asymmetry and point masses.
  for (x in list(c(0, 0, 2, 8), rep(3, 7), c(1, 5), 4)) {
    y <- .75
    oracle <- mean(abs(x - y)) - mean(abs(outer(x, x, "-"))) / 2
    testthat::expect_equal(cco_ecdf_crps(x, y), oracle, tolerance = 1e-14)
  }
  # The difference-based ECDF formula avoids weighted-sum overflow/cancellation.
  testthat::expect_equal(cco_ecdf_crps(rep(1e300, 7), 1e300), 0)
  point <- cco_score(matrix(3, 1L, 1L), 8)
  testthat::expect_equal(point$per_target$wis_raw, 5)
  testthat::expect_equal(point$per_target$crps_ecdf_raw, 5)
  testthat::expect_equal(point$intervals$interval_score_raw,
                        2 / (1 - c(.8, .9, .95)) * 5)
})

testthat::test_that("raw-before-type7 is explicit and not confused with transformed log quantiles", {
  raw <- matrix(c(0, 3), 2L)
  answer <- cco_score(log1p(raw), 1, "log1p_cms")
  testthat::expect_equal(unname(answer$final_quantiles_raw[4L, 1L]), 1.5)
  testthat::expect_equal(unname(expm1(answer$final_quantiles_log1p[4L, 1L])), 1)
  testthat::expect_equal(answer$final_quantiles_raw, cco_quantiles(raw))
  testthat::expect_true(all(diff(answer$final_quantiles_raw[, 1]) >= 0))
  testthat::expect_true(all(answer$intervals$lower_raw <= answer$intervals$upper_raw))
  testthat::expect_error(cco_score(matrix(1000, 1L), 2, "log1p_cms"), "nonfinite")
  testthat::expect_error(cco_score(matrix(-.1, 1L), 2), "no implicit clipping")
  testthat::expect_error(cco_score(matrix(NA_real_, 1L), 2), "finite")
  testthat::expect_error(cco_score(matrix(1, 1L), NA_real_), "observed_raw")
  testthat::expect_error(cco_wis(matrix(7:1, 7L), 3), "nondecreasing")
  testthat::expect_error(cco_score(matrix(1e308, 1L), 0), "Scoring produced nonfinite")
})

testthat::test_that("lossless compact round trip replays final scores and distinguishes anchors", {
  f <- compact_fixture(); on.exit(unlink(f$root, recursive = TRUE))
  f$matrix[1L, 1L] <- 1 + .Machine$double.eps
  anchors <- list(stage = "rearranged_synthesis_anchors", probabilities = cco_probabilities,
                  values = matrix(10, 7L, 2L), scale = "raw_cms")
  out <- cco_export(f$matrix, f$targets, f$metadata, file.path(f$root, "complete"),
    observed_raw = c(1.5, 4), verification_refs = list(cco_file_ref(f$truth)),
    endpoint_summaries = data.frame(parameter = "beta", center = .2, lower = .1, upper = .3),
    anchors = anchors)
  storage.mode(f$matrix) <- "double"
  testthat::expect_identical(out$record$forecast_matrix, f$matrix)
  testthat::expect_equal(out$record$forecast_matrix[1L, 1L], 1 + .Machine$double.eps, tolerance = 0)
  testthat::expect_false(identical(out$record$anchors$values, out$record$final_quantiles_raw))
  testthat::expect_false(out$record$anchors$used_as_final_predictive_quantiles)
  testthat::expect_identical(out$record$final_quantiles_raw, cco_quantiles(f$matrix))
  expected <- cco_score(f$matrix, c(1.5, 4)); expected$per_target$target_date <- f$targets
  testthat::expect_identical(out$record$scores, expected)
  testthat::expect_equal(out$manifest$value_count, 4)
  testthat::expect_equal(out$manifest$target_count, 2)
  testthat::expect_equal(out$manifest$probability_count, 7)
  testthat::expect_true(out$references_verified)
  testthat::expect_identical(out$record$schema, "calibration_compact_forecast_v2")
  testthat::expect_true(out$record$capabilities$endpoint_summaries_saved)
  testthat::expect_false(out$record$capabilities$endpoint_parameter_plots)
  testthat::expect_false(out$record$capabilities$exact_restart)
  testthat::expect_false(out$record$capabilities$unrestricted_resynthesis)
  testthat::expect_identical(sort(list.files(file.path(f$root, "complete"))),
                            c("forecast.rds", "manifest.json"))
  testthat::expect_true(out$storage_measurement$total_bytes > out$manifest$storage$payload_bytes)
  testthat::expect_error(cco_export(f$matrix, f$targets, f$metadata,
    file.path(f$root, "complete")), "existing output")
  testthat::expect_error(cco_read(file.path(f$root, "complete"), expected_role = "assessment"), "Unexpected")
})

testthat::test_that("forecast-only path neither requires nor reads verification", {
  f <- compact_fixture(); on.exit(unlink(f$root, recursive = TRUE))
  unlink(f$truth)
  out <- cco_export(f$matrix, f$targets, f$metadata, file.path(f$root, "forecast_only"))
  testthat::expect_null(out$record$verification)
  testthat::expect_null(out$record$scores)
  testthat::expect_false(out$record$capabilities$scores_saved)
  testthat::expect_false(out$record$capabilities$endpoint_summaries_saved)
  testthat::expect_false(out$record$capabilities$endpoint_parameter_plots)
  testthat::expect_error(cco_export(f$matrix, f$targets, f$metadata,
    file.path(f$root, "forbidden"), verification_refs = list(list(path = f$truth, sha256 = "bad"))),
    "must not inspect verification")
  testthat::expect_error(cco_export(f$matrix, f$targets, f$metadata,
    file.path(f$root, "unbound_truth"), observed_raw = c(1.5, 4)), "verification references")
})

testthat::test_that("immutable v1 records retain their historical metadata when read", {
  f <- compact_fixture(); on.exit(unlink(f$root, recursive = TRUE))
  for (has_endpoint in c(FALSE, TRUE)) {
    fresh <- cco_export(f$matrix, f$targets, f$metadata,
      file.path(f$root, paste0("v2_", has_endpoint)),
      observed_raw = c(1.5, 4), verification_refs = list(cco_file_ref(f$truth)),
      endpoint_summaries = if (has_endpoint) list(beta = .2) else NULL)
    # Independently spell the original v1 contract. This creates a new synthetic
    # compatibility fixture; no existing exported record is migrated or edited.
    legacy <- fresh$record
    legacy$schema <- "calibration_compact_forecast_v1"
    legacy$capabilities <- list(forecast_replay = TRUE,
      score_replay_with_explicit_observations = TRUE, scores_saved = TRUE,
      predictive_plots = TRUE, endpoint_parameter_plots = has_endpoint,
      exact_restart = FALSE, unrestricted_resynthesis = FALSE)
    legacy_dir <- file.path(f$root, paste0("legacy_", has_endpoint))
    dir.create(legacy_dir)
    payload <- file.path(legacy_dir, "forecast.rds")
    saveRDS(legacy, payload, compress = FALSE, version = 3L)
    manifest <- fresh$manifest
    manifest$schema <- legacy$schema
    manifest$capabilities <- legacy$capabilities
    manifest$files[[1L]]$sha256 <- cco_sha256(payload)
    manifest$files[[1L]]$bytes <- unname(file.info(payload)$size)
    manifest$storage$payload_bytes <- unname(file.info(payload)$size)
    manifest_path <- file.path(legacy_dir, "manifest.json")
    jsonlite::write_json(manifest, manifest_path,
      auto_unbox = TRUE, digits = NA, null = "null")
    before <- vapply(c(payload, manifest_path), cco_sha256, "")
    out <- cco_read(legacy_dir)
    testthat::expect_identical(out$record, legacy)
    testthat::expect_identical(out$record$forecast_matrix, fresh$record$forecast_matrix)
    testthat::expect_identical(out$record$scores, fresh$record$scores)
    testthat::expect_identical(out$record$capabilities$endpoint_parameter_plots, has_endpoint)
    testthat::expect_null(out$record$capabilities$endpoint_summaries_saved)
    testthat::expect_identical(vapply(c(payload, manifest_path), cco_sha256, ""), before)
  }
})

testthat::test_that("new capability claims and manifest/payload schema must agree", {
  f <- compact_fixture(); on.exit(unlink(f$root, recursive = TRUE))
  path <- file.path(f$root, "new_schema")
  out <- cco_export(f$matrix, f$targets, f$metadata, path,
    endpoint_summaries = list(beta = .2))
  bad <- out$record
  bad$capabilities$endpoint_parameter_plots <- TRUE
  testthat::expect_error(cco_record_validate(bad), "Invalid capabilities")
  bad <- out$record
  bad$capabilities$endpoint_summaries_saved <- FALSE
  testthat::expect_error(cco_record_validate(bad), "Invalid capabilities")
  bad <- out$record; bad$schema <- "unrecognized_schema"
  testthat::expect_error(cco_record_validate(bad), "Unknown compact schema")
  manifest <- out$manifest
  manifest$schema <- "calibration_compact_forecast_v1"
  jsonlite::write_json(manifest, file.path(path, "manifest.json"),
    auto_unbox = TRUE, digits = NA, null = "null")
  testthat::expect_error(cco_read(path), "Manifest/payload compact schema mismatch")
})

testthat::test_that("identity and date failures do not fall back to previous results", {
  f <- compact_fixture(); on.exit(unlink(f$root, recursive = TRUE))
  bad <- f$metadata; bad$source_refs[[1L]]$sha256 <- strrep("0", 64)
  testthat::expect_error(cco_export(f$matrix, f$targets, bad,
    file.path(f$root, "bad_source")), "source/hash mismatch")
  bad <- f$metadata; bad$effective_config <- NULL
  testthat::expect_error(cco_export(f$matrix, f$targets, bad,
    file.path(f$root, "missing_config")), "Missing required metadata")
  bad <- f$metadata; bad$role <- "unspecified"
  testthat::expect_error(cco_export(f$matrix, f$targets, bad,
    file.path(f$root, "bad_role")), "Unknown explicit")
  testthat::expect_error(cco_export(f$matrix, rev(f$targets), f$metadata,
    file.path(f$root, "bad_dates")), "consecutive")
  testthat::expect_error(cco_read(f$root), "no old-file fallback")
  testthat::expect_error(cco_check_small(array(1, c(2L, 2L, 2L)), "metadata"), "historical array")
  testthat::expect_error(cco_check_small(data.frame(value = seq_len(1000)), "metadata"), "historical table")
  bad <- f$metadata; bad$decision_time <- "unrecorded"
  testthat::expect_error(cco_export(f$matrix, f$targets, bad,
    file.path(f$root, "bad_time")), "UTC ISO timestamp")
  bad <- f$metadata; bad$decision_time <- "2021-01-24T12:00:00Z"
  testthat::expect_error(cco_export(f$matrix, f$targets, bad,
    file.path(f$root, "future_time")), "precede")
  out <- cco_export(f$matrix, f$targets, f$metadata, file.path(f$root, "valid"))
  writeLines("changed source", f$metadata$source_refs[[1L]]$path)
  testthat::expect_error(cco_read(file.path(f$root, "valid")), "source/hash mismatch")
})

testthat::test_that("tampering with the matrix, counts or final-quantile convention is rejected", {
  f <- compact_fixture(); on.exit(unlink(f$root, recursive = TRUE))
  path <- file.path(f$root, "valid")
  cco_export(f$matrix, f$targets, f$metadata, path)
  original_manifest <- jsonlite::read_json(file.path(path, "manifest.json"), simplifyVector = FALSE)
  manifest <- original_manifest; manifest$value_count <- 999
  jsonlite::write_json(manifest, file.path(path, "manifest.json"), auto_unbox = TRUE, digits = NA)
  testthat::expect_error(cco_read(path), "forecast counts mismatch")
  manifest <- original_manifest; manifest$quantile_definition$raw_order <- "type7_then_inverse_transform"
  jsonlite::write_json(manifest, file.path(path, "manifest.json"), auto_unbox = TRUE, digits = NA)
  testthat::expect_error(cco_read(path), "quantile convention mismatch")
  jsonlite::write_json(original_manifest, file.path(path, "manifest.json"), auto_unbox = TRUE, digits = NA)
  connection <- file(file.path(path, "forecast.rds"), "ab"); writeBin(as.raw(1), connection); close(connection)
  testthat::expect_error(cco_read(path), "source/hash mismatch")
})

testthat::test_that("explicit CLI exports forecast-only and requires opt-in verification", {
  f <- compact_fixture(); on.exit(unlink(f$root, recursive = TRUE))
  forecast <- file.path(f$root, "predictions.rds"); saveRDS(f$matrix, forecast)
  script <- normalizePath(testthat::test_path("..", "..", "scripts", "export_calibration_compact.R"))
  spec_path <- file.path(f$root, "spec.json")
  spec <- list(forecast_rds = forecast, target_dates = f$targets,
               metadata = f$metadata, scale = "raw_cms")
  jsonlite::write_json(spec, spec_path, auto_unbox = TRUE, digits = NA)
  run <- function(output, extra = character()) suppressWarnings(system2(file.path(R.home("bin"), "Rscript"),
    c(shQuote(script), "--spec", shQuote(spec_path), "--output", shQuote(output), extra),
    stdout = TRUE, stderr = TRUE))
  result <- run(file.path(f$root, "cli_forecast"))
  testthat::expect_null(attr(result, "status"))
  testthat::expect_null(cco_read(file.path(f$root, "cli_forecast"))$record$verification)
  spec$verification_rds <- f$truth
  jsonlite::write_json(spec, spec_path, auto_unbox = TRUE, digits = NA)
  rejected <- run(file.path(f$root, "cli_rejected"))
  testthat::expect_equal(attr(rejected, "status"), 1L)
  testthat::expect_true(any(grepl("not read without explicit", rejected)))
  accepted <- run(file.path(f$root, "cli_scored"), "--with-verification")
  testthat::expect_null(attr(accepted, "status"))
  testthat::expect_true(cco_read(file.path(f$root, "cli_scored"))$record$capabilities$scores_saved)
})
