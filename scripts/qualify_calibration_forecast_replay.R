#!/usr/bin/env Rscript
# Re-export three already saved, small synthetic fits. Never evaluate a fitter.
args <- commandArgs(trailingOnly = TRUE)
if (identical(args, "--help")) {
  cat("Rscript scripts/qualify_calibration_forecast_replay.R --output NEW_DIRECTORY\n")
  quit(status = 0L)
}
if (length(args) != 2L || args[1L] != "--output") stop("Require --output NEW_DIRECTORY")
script <- normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE)[1L]), mustWork = TRUE)
repo <- dirname(dirname(script))
for (file in c("compact_outputs.R", "driver_adapters.R", "finalize_forecast.R"))
  source(file.path(repo, "R/calibration", file))
output <- args[2L]
if (file.exists(output)) stop("Use a new immutable qualification directory")
dir.create(output, recursive = TRUE)
parent <- "/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/all_model_optimization_20261206_r01/candidate_gaussian"
mapping <- c("N-U-T1" = "U", "N-M-T0" = "drop", "N-M-T1" = "keep")
revision <- system2("git", c("-C", shQuote(repo), "rev-parse", "HEAD"), stdout = TRUE)
records <- lapply(names(mapping), function(variant) {
  path <- file.path(parent, paste0(mapping[[variant]], "_capture"), "repeat_01/scientific_payload.rds")
  receipt_path <- file.path(dirname(dirname(path)), "receipt.json")
  receipt <- jsonlite::read_json(receipt_path, simplifyVector = FALSE)
  stopifnot(identical(receipt$guard$status, "pass"),
    identical(receipt$guard$scope, "bounded_deterministic_synthetic"),
    receipt$guard$history_rows == 48, identical(receipt$spec$model, variant),
    receipt$spec$sweeps == 4, receipt$spec$draws == 64,
    identical(cco_sha256(path), receipt$results[[1L]]$scientific_payload_sha256),
    identical(cco_sha256(receipt$guard$manifest_path), receipt$guard$manifest_sha256))
  fixture <- readRDS(path)
  stopifnot(fixture$fit$T == 48L, fixture$fit$K == 12L,
    fixture$fit$iterations_completed <= 4L)
  n_target <- ncol(calibration_gaussian_forecast(fixture$fit, variant, 971L,
    repo_root = repo)$forecast_matrix)
  origin <- receipt$guard$cutoff_date
  metadata <- list(run_id = paste0("saved-synthetic-", variant), origin = origin,
    role = "fixture", variant = variant, decision_time = paste0(origin, "T12:00:00Z"),
    source_revision = revision,
    effective_config = list(purpose = "saved synthetic forecast-only replay",
      history_rows = fixture$fit$T, controls = fixture$fit$discount_factors,
      no_scientific_ranking = TRUE),
    seed = list(forecast = 971L),
    status = if (isTRUE(fixture$fit$converged)) "conjugate_fixture_complete" else "iteration_capped_diagnostic",
    diagnostics_qualified = FALSE,
    iterations = as.integer(fixture$fit$iterations_completed),
    representation_kind = "monte_carlo_marginals",
    source_refs = list(cco_file_ref(script)), input_refs = list(cco_file_ref(path),
      cco_file_ref(receipt_path), cco_file_ref(receipt$guard$manifest_path)))
  started <- proc.time()[[3L]]
  result <- calibration_finalize_gaussian(fixture$fit,
    as.character(as.Date(origin) + seq_len(n_target)), metadata,
    file.path(output, variant), 971L, repo_root = repo,
    observed_raw = rep(2, n_target), verification_refs = list(cco_file_ref(script)),
    endpoint_summaries = list(sigma = fixture$fit$sigma,
      sigma_by_source = fixture$fit$sigma_by_source,
      interpretation = "Synthetic endpoint summaries; no interval-accuracy claim"))
  elapsed <- proc.time()[[3L]] - started
  read <- cco_read(file.path(output, variant), expected_role = "fixture")
  stopifnot(identical(read$record$forecast_matrix, result$record$forecast_matrix),
    identical(read$record$scores, result$record$scores))
  retained <- sum(file.info(list.files(file.path(output, variant), full.names = TRUE))$size)
  list(variant = variant, source = cco_file_ref(path),
    fitted_history_rows = fixture$fit$T, targets = n_target,
    values = nrow(result$record$forecast_matrix), numerical_status = metadata$status,
    eligible_for_selection = FALSE, observed_values_are_synthetic = TRUE,
    elapsed_seconds = elapsed, retained_bytes = retained,
    source_payload_bytes = file.info(path)$size,
    storage_reduction_from_benchmark_payload_percent = 100 * (1 - retained / file.info(path)$size),
    forecast_and_score_readback_identical = TRUE,
    capabilities = result$record$capabilities)
})
report <- list(schema_version = 1L, kind = "saved_synthetic_compact_replay",
  model_fitting_executed = FALSE, source_revision = revision,
  actual_saved_routes = records, six_quantile_routes =
    "Separate seven-anchor synthetic adapter/finalizer tests; these are not six newly fitted models",
  storage_comparison_scope = "Saved benchmark payload, not a production-fit storage or runtime prediction",
  source = cco_file_ref(script))
jsonlite::write_json(report, file.path(output, "qualification.json"),
  auto_unbox = TRUE, pretty = TRUE, digits = NA)
writeLines(capture.output(sessionInfo()), file.path(output, "session_info.txt"))
cat(jsonlite::toJSON(report, auto_unbox = TRUE, pretty = TRUE, digits = NA), "\n")
