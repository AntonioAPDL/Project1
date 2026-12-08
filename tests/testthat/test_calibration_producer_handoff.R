repo_handoff <- normalizePath(testthat::test_path("..", ".."))
for (file in c("compact_outputs.R", "driver_adapters.R", "finalize_forecast.R", "producer_handoff.R"))
  source(file.path(repo_handoff, "R/calibration", file))

handoff_metadata <- function(variant = "AL-U-T1", run_id = "cohort") list(
  run_id = run_id, origin = "2022-12-25", role = "fixture", variant = variant,
  decision_time = "2022-12-25T23:59:00Z", source_revision = "synthetic-only",
  effective_config = list(purpose = "prepared-constituent handoff test"),
  seed = list(fit = 51L, projection = 81L, forecast = 931L),
  status = "iteration_capped_diagnostic", iterations = 2L,
  representation_kind = "monte_carlo_marginals",
  source_refs = list(cco_file_ref(file.path(repo_handoff, "R/calibration/producer_handoff.R"))),
  input_refs = list(cco_file_ref(file.path(repo_handoff,
    "tests/testthat/test_calibration_producer_handoff.R"))))

handoff_spec <- function(variance = .5, features = c("PPT", "SOIL"))
  list(specification_id = "direct_transfer_v1", direct_settings = list(
    feature_names = features, prior_variance = variance, discount = .9999))

handoff_worker <- function(i, variant = "AL-U-T1", change = identity,
    direct = TRUE, group_id = "cohort", draws = 8L, days = 2L,
    projection_method = "synthetic_fixture_projection") {
  metadata <- handoff_metadata(variant, paste0("worker-", i))
  metadata <- change(metadata)
  targets <- as.character(as.Date(metadata$origin) + seq_len(days))
  values <- outer(seq_len(draws), seq_len(days), function(draw, day)
    .2 + i/10 + draw/100 + day/1000)
  # Per-quantile numerical settings can differ and survive in actual identity.
  if (direct) attr(values, "model_specification") <- handoff_spec(.1 + i/10)
  calibration_quantile_constituent(values, cco_probabilities[i], targets, metadata,
    group_id, scale = "log1p_cms", projection = list(method = projection_method,
      source_refs = metadata$source_refs,
      rng = list(policy = "deterministic_synthetic_fixture")))
}

handoff_workers <- function(variant = "AL-U-T1", direct = TRUE)
  lapply(seq_len(7L), handoff_worker, variant = variant, direct = direct)

testthat::test_that("seven workers assemble by probability without altering draws or RNG", {
  workers <- handoff_workers()
  set.seed(176L); before <- .Random.seed
  assembled <- calibration_assemble_quantile_constituents(
    workers[c(7, 3, 1, 6, 2, 5, 4)], handoff_metadata())
  testthat::expect_identical(.Random.seed, before)
  testthat::expect_identical(assembled$probabilities, c(.05, .2, .35, .5, .65, .8, .95))
  expected <- array(NA_real_, c(7L, 8L, 2L))
  for (i in seq_len(7L)) for (draw in seq_len(8L)) for (day in seq_len(2L))
    expected[i, draw, day] <- .2 + i/10 + draw/100 + day/1000
  testthat::expect_identical(as.vector(assembled$forecast_cube_log1p), as.vector(expected))
  testthat::expect_identical(assembled$target_dates, c("2022-12-26", "2022-12-27"))
  summaries <- assembled$metadata$quantile_constituents
  testthat::expect_identical(vapply(summaries, function(x) x$worker_run_id, ""),
    paste0("worker-", 1:7))
  testthat::expect_identical(vapply(summaries, function(x)
    x$model_specification$prior_variance, numeric(1)), .1 + (1:7)/10)
  testthat::expect_false(any(vapply(summaries, function(x)
    "forecast_log1p" %in% names(x), logical(1))))
  testthat::expect_identical(attr(assembled$forecast_cube_log1p, "model_specification"),
    assembled$metadata$model_specification)
  names(workers) <- paste0("completed-worker-", 1:7)
  named <- calibration_assemble_quantile_constituents(
    workers[c(3, 7, 1, 4, 2, 6, 5)], handoff_metadata())
  testthat::expect_identical(named, assembled)
  legacy <- calibration_assemble_quantile_constituents(handoff_workers(direct = FALSE),
    handoff_metadata())
  testthat::expect_null(legacy$metadata$model_specification)
})

testthat::test_that("constituent validation binds scale, shape, actual identity and content", {
  worker <- handoff_worker(1L)
  testthat::expect_silent(calibration_validate_quantile_constituent(worker))
  changed <- worker; changed$forecast_log1p[1, 1] <- 99
  testthat::expect_error(calibration_validate_quantile_constituent(changed), "checksum")
  changed <- worker; changed$projection$method <- "another_projection"
  testthat::expect_error(calibration_validate_quantile_constituent(changed), "checksum")
  values <- matrix(1, 8L, 2L)
  args <- list(values, .05, worker$target_dates, handoff_metadata(run_id = "worker"),
    "cohort", "raw_cms", worker$projection)
  testthat::expect_error(do.call(calibration_quantile_constituent, args), "log1p_cms")
  args[[6L]] <- "log1p_cms"; args[[1L]][1, 1] <- NA_real_
  testthat::expect_error(do.call(calibration_quantile_constituent, args), "finite forecast-only")
  args[[1L]] <- matrix(1, 8L, 3L)
  testthat::expect_error(do.call(calibration_quantile_constituent, args), "forecast/date")
  args[[1L]] <- values; args[[2L]] <- .1
  testthat::expect_error(do.call(calibration_quantile_constituent, args), "seven fitted")
  args[[2L]] <- .05
  args[[4L]]$model_specification <- calibration_model_specification(handoff_spec())
  testthat::expect_error(do.call(calibration_quantile_constituent, args), "without new-model identity")
  attr(args[[1L]], "model_specification") <- handoff_spec(.8)
  args$model_specification <- handoff_spec(.9)
  testthat::expect_error(do.call(calibration_quantile_constituent, args), "matrix and supplied")
})

testthat::test_that("assembly rejects different cohorts rather than repairing or truncating", {
  workers <- handoff_workers(); metadata <- handoff_metadata()
  testthat::expect_error(calibration_assemble_quantile_constituents(workers[-1L], metadata), "seven")
  wrong <- workers; wrong[[7L]] <- workers[[1L]]
  testthat::expect_error(calibration_assemble_quantile_constituents(wrong, metadata), "exactly once")
  cases <- list(
    list(worker = handoff_worker(7L, group_id = "another-cohort"), message = "cohort/run"),
    list(worker = handoff_worker(7L, variant = "exAL-U-T1"), message = "variant"),
    list(worker = handoff_worker(7L, change = function(x) {x$origin <- "2022-12-26"; x}), message = "origin"),
    list(worker = handoff_worker(7L, change = function(x) {x$role <- "calibration"; x}), message = "role"),
    list(worker = handoff_worker(7L, change = function(x) {x$decision_time <- "2022-12-25T12:00:00Z"; x}), message = "decision_time"),
    list(worker = handoff_worker(7L, change = function(x) {x$source_revision <- "other"; x}), message = "source_revision"),
    list(worker = handoff_worker(7L, change = function(x) {x$effective_config <- list(purpose = "other"); x}), message = "effective_config"),
    list(worker = handoff_worker(7L, change = function(x) {x$input_refs <- x$source_refs; x}), message = "input identities"),
    list(worker = handoff_worker(7L, draws = 7L), message = "dimensions"),
    list(worker = handoff_worker(7L, days = 3L), message = "target dates"),
    list(worker = handoff_worker(7L, projection_method = "another_method"), message = "projection methods"),
    list(worker = handoff_worker(7L, change = function(x) {x$run_id <- "worker-1"; x}), message = "unique"),
    list(worker = handoff_worker(7L, direct = FALSE), message = "mixed legacy")
  )
  for (case in cases) {
    wrong <- workers; wrong[[7L]] <- case$worker
    testthat::expect_error(calibration_assemble_quantile_constituents(wrong, metadata), case$message)
  }
  wrong <- workers
  wrong[[7L]] <- handoff_worker(7L, change = function(x) {x$status <- "converged"; x})
  testthat::expect_error(calibration_assemble_quantile_constituents(wrong, metadata), "Mixed constituent statuses")
  mixed <- metadata; mixed$status <- "constituent_statuses_differ"
  assembled <- calibration_assemble_quantile_constituents(wrong, mixed)
  testthat::expect_identical(assembled$metadata$status, "constituent_statuses_differ")
  testthat::expect_identical(assembled$metadata$quantile_constituents[[7L]]$status, "converged")
  wrong_meta <- metadata; wrong_meta$status <- "converged"
  testthat::expect_error(calibration_assemble_quantile_constituents(workers, wrong_meta), "preserve")
  wrong_meta <- metadata; wrong_meta$iterations <- 99
  testthat::expect_error(calibration_assemble_quantile_constituents(workers, wrong_meta), "maximum")
  wrong_meta <- metadata; wrong_meta$diagnostics_qualified <- TRUE
  testthat::expect_error(calibration_assemble_quantile_constituents(workers, wrong_meta), "unqualified")
  changed <- workers[[7L]]
  changed$model_specification <- calibration_model_specification(handoff_spec(.8, "PPT"))
  changed$metadata$model_specification <- changed$model_specification
  changed$payload_sha256 <- NULL
  changed$payload_sha256 <- calibration_handoff_hash(changed)
  wrong <- workers; wrong[[7L]] <- changed
  testthat::expect_error(calibration_assemble_quantile_constituents(wrong, metadata), "layout/rule")
})

testthat::test_that("default opt-out evaluates no payload and leaves files and RNG alone", {
  set.seed(77L); before <- .Random.seed
  tmp <- file.path(withr::local_tempdir(), "no-output")
  testthat::expect_null(calibration_finalize_quantile_constituents(
    constituents = stop("must not evaluate workers"), metadata = stop("metadata"),
    output_dir = tmp, seed = stop("seed")))
  testthat::expect_identical(.Random.seed, before)
  testthat::expect_false(file.exists(tmp))
})

testthat::test_that("enabled handoff reuses finalizer outputs and existing RNG behavior", {
  testthat::skip_if_not_installed("exdqlm")
  tmp <- withr::local_tempdir()
  # Distinct U and M routes exercise this generic handoff; existing tests
  # separately cover the six adapters/finalizers. No fitter runs here.
  for (variant in c("AL-U-T1", "exAL-M-T0")) {
    workers <- handoff_workers(variant); metadata <- handoff_metadata(variant)
    assembled <- calibration_assemble_quantile_constituents(workers, metadata)
    set.seed(551L)
    expected <- calibration_finalize_quantile(assembled$forecast_cube_log1p,
      cco_probabilities, assembled$target_dates, assembled$metadata,
      file.path(tmp, paste0(variant, "-direct")), 931L, grid_M = 101L,
      repo_root = repo_handoff)
    expected_rng <- .Random.seed
    set.seed(551L)
    actual <- calibration_finalize_quantile_constituents(TRUE,
      workers[c(3, 7, 1, 6, 4, 2, 5)], metadata,
      file.path(tmp, variant), 931L, grid_M = 101L, repo_root = repo_handoff)
    testthat::expect_identical(.Random.seed, expected_rng)
    testthat::expect_identical(actual$record$forecast_matrix, expected$record$forecast_matrix)
    testthat::expect_identical(actual$record$final_quantiles_raw, expected$record$final_quantiles_raw)
    testthat::expect_identical(actual$record$anchors, expected$record$anchors)
    testthat::expect_identical(actual$record$metadata$status, "iteration_capped_diagnostic")
    replay <- cco_read(file.path(tmp, variant))
    testthat::expect_identical(replay$record$metadata$quantile_constituents,
      assembled$metadata$quantile_constituents)
    testthat::expect_identical(replay$record$metadata$model_specification,
      assembled$metadata$model_specification)
    testthat::expect_false(replay$record$capabilities$exact_restart)
    testthat::expect_false(replay$record$capabilities$endpoint_parameter_plots)
    testthat::expect_error(calibration_finalize_quantile_constituents(TRUE,
      workers, metadata, file.path(tmp, variant), 931L, grid_M = 101L,
      repo_root = repo_handoff), "existing output path")
  }
  rejected <- file.path(tmp, "rejected")
  workers <- handoff_workers(); workers[[7L]] <- handoff_worker(7L, group_id = "other")
  testthat::expect_error(calibration_finalize_quantile_constituents(TRUE,
    workers, handoff_metadata(), rejected, 931L, repo_root = repo_handoff), "cohort/run")
  testthat::expect_false(file.exists(rejected))
})
