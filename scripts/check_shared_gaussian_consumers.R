#!/usr/bin/env Rscript
# Run with the campaign's external flock and one BLAS thread. This script
# performs either six complete-data fits (three outputs and three parity
# controls), or three separately identified masked full-fit smoke checks.
args <- commandArgs(trailingOnly = TRUE)
if (!length(args) %in% c(2L, 3L)) stop("Usage: check_shared_gaussian_consumers.R REPO_ROOT NEW_OUTPUT_DIR [masked]")
masked <- length(args) == 3L
if (masked && !identical(args[3], "masked")) stop("The only optional mode is masked")
root <- normalizePath(args[1], mustWork = TRUE)
out <- normalizePath(args[2], mustWork = FALSE)
if (dir.exists(out) || file.exists(out)) stop("Output directory must be new")
if (!all(Sys.getenv(c("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")) == "1"))
  stop("Set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS to 1")
dir.create(out, recursive = TRUE)
setwd(root)
for (f in c("shared_inputs_v2.R", "shared_product_forecasts_v2.R",
  "shared_model_inputs.R", "shared_gaussian_consumer.R")) source(file.path(root, "R/calibration", f))
source(file.path(root, "R/model_audit/shared_consumer_fixture.R"))
source(file.path(root, "R/calibration/driver_adapters.R"))
controls <- shared_gaussian_fixture_controls(max_iter = if (masked) 1L else 3L,
  n_draws = if (masked) 4L else 32L)
direct <- list(enabled = TRUE, feature_names = c("SOIL", "PPT"),
  prior_variance = controls$direct_prior_variance, discount = controls$direct_discount)
fixture <- shared_model_fixture(n_history = if (masked) 16L else 48L, missing = masked)
owner <- shared_gaussian_owner(root)
bound_paths <- unique(c(vapply(attr(owner, "source_refs"), function(x) x$path, ""),
  file.path(root, c("R/calibration/shared_inputs_v2.R", "R/calibration/input_contract.R",
    "R/calibration/shared_product_forecasts_v2.R", "R/calibration/shared_model_inputs.R",
    "R/calibration/shared_gaussian_consumer.R", "R/model_audit/shared_consumer_fixture.R",
    "R/unified/covariate_state_spec.R", "R/calibration/driver_adapters.R",
    "R/environmetrics/utils_data.R", "R/environmetrics/02_helpers_core.R",
    "scripts/check_shared_gaussian_consumers.R"))))
executed_sources <- lapply(bound_paths, function(path) list(path = normalizePath(path),
  sha256 = digest::digest(file = path, algo = "sha256")))
variants <- c("N-U-T1", "N-M-T0", "N-M-T1")
fits <- list(); rows <- list()
write_status <- function(phase, variant = NULL, completed = 0L) jsonlite::write_json(list(
  kind = "bounded_actual_gaussian_consumer_status", phase = phase, variant = variant,
  completed_actual_fits = completed, planned_actual_fits = if (masked) 3L else 6L,
  updated_utc = format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ", tz = "UTC"),
  source_adopted = FALSE, full_data_models = 0L), file.path(out, "status.json"),
  auto_unbox = TRUE, pretty = TRUE, null = "null")
write_status("started")
completed <- 0L
for (variant in variants) {
  write_status("fitting_baseline", variant, completed)
  result <- shared_gaussian_fit(fixture$view, fixture$products, variant, direct,
    controls, root, owner)
  completed <- completed + 1L
  parity_equal <- logical(); parity_seconds <- NULL
  if (!masked) {
  # Independently specify named historical channels and transformed issued
  # ensembles. This parity control bypasses the new mapper for their values.
  old <- result$inputs
  h <- fixture$history
  old$y <- log1p(h$gauge_cms)
  old$retros <- list(usgs = log1p(h$gauge_cms), nws = log1p(h$nwm_cms),
    glofas = log1p(h$glofas_cms))
  g <- log1p(as.matrix(fixture$glofas_members[, -1, drop = FALSE]))
  n <- log1p(as.matrix(fixture$nwm_members[, -1, drop = FALSE]))
  old$forecast$glofas_members <- g
  old$forecast$nws_members <- rbind(n, matrix(NA_real_, 20, 7))
  old$forecast$glofas <- unname(rowMeans(g)); old$forecast$nws <- unname(rowMeans(n))
  write_status("fitting_independent_input_parity", variant, completed)
  before <- proc.time()
  parity <- shared_gaussian_environment(root, function()
    if (variant == "N-U-T1") owner$ndlm_univar_run_closed_form(old, result$constants)
    else owner$ndlm_exact_fit(old, result$constants))
  parity_seconds <- unname((proc.time() - before)["elapsed"])
  completed <- completed + 1L
  # Compare the fitted scientific arrays and final RNG-dependent draws, not
  # elapsed log text or file paths. Input mapping cannot alter their arithmetic.
  keys <- c("new_theta", "samp_sigma", "samp_theta", "samp_theta_ens", "seq_sigma", "seq_scale", "seq_elbo")
  if (variant == "N-U-T1") keys <- c(keys, "y_fore_draws", "n_T", "S_T") else
    keys <- c(keys, "sigma_shape", "sigma_rate", "sigma_counts", "sigma_sse", "variational_factors")
  parity_equal <- vapply(keys, function(key) identical(result$fit[[key]], parity[[key]]), logical(1))
  if (!all(parity_equal)) stop("Complete-data native parity failed: ", variant, ": ",
    paste(keys[!parity_equal], collapse = ","))
  }
  # Execute the established predictive adapter now; the campaign finalizer
  # separately exercises compact export/reload/scoring on these same actual fits.
  pred <- calibration_gaussian_forecast(result$fit, variant, controls$seed + 101L,
    n_samp = controls$n_draws, repo_root = root)
  stopifnot(identical(dim(pred$forecast_matrix), c(controls$n_draws, 28L)),
    all(is.finite(pred$forecast_matrix)), all(pred$forecast_matrix >= 0))
  expected_counts <- NULL
  if (masked) {
    expected_counts <- if (variant == "N-U-T1") c(usgs = sum(fixture$history$gauge_observed)) else
      c(usgs = sum(fixture$history$gauge_observed), nws = sum(fixture$history$nwm_observed) + 8L*7L,
        glofas = sum(fixture$history$glofas_observed) + 28L*51L)
    if (variant == "N-U-T1") stopifnot(result$fit$n_T == result$constants$n0 + expected_counts) else
      stopifnot(identical(as.numeric(result$fit$sigma_counts), as.numeric(expected_counts)))
    stopifnot(all(!fixture$view$observations$observed[9, ]),
      all(!tail(fixture$view$observations$observed[, "gauge"], 2L)))
  }
  native_path <- file.path(out, paste0(variant, ".rds"))
  saveRDS(result, native_path, compress = "gzip")
  rows[[variant]] <- list(variant = variant, status = "PASS",
    baseline_seconds = result$elapsed_seconds, parity_seconds = parity_seconds,
    complete_data_native_parity = as.list(parity_equal), warnings = as.list(result$warnings),
    n_history = nrow(fixture$history), horizon = 28L,
    baseline_fits = if (masked) 0L else 1L, parity_fits = if (masked) 0L else 1L,
    masked_smoke_fits = if (masked) 1L else 0L, expected_likelihood_counts = as.list(expected_counts),
    iterations = result$fit$iterations_completed,
    converged = result$fit$converged, convergence_reason = result$fit$convergence_reason,
    stabilization = result$fit$stabilization,
    negative_predictions_clipped = pred$negative_values_clipped,
    predictive_method = pred$adapter$method,
    native_rds = list(path = native_path, bytes = unname(file.info(native_path)$size),
      sha256 = digest::digest(file = native_path, algo = "sha256")))
  fits[[variant]] <- result
  write_status("variant_complete", variant, completed)
}
saveRDS(fits, file.path(out, "actual_fits.rds"), compress = "gzip")
for (ref in executed_sources) stopifnot(identical(ref$sha256,
  digest::digest(file = ref$path, algo = "sha256")))
report <- list(kind = if (masked) "actual_shared_gaussian_masked_consumers_v1" else
    "actual_shared_gaussian_consumers_v1", schema_version = 1L,
  status = "PASS", actual_baseline_fits = if (masked) 0L else 3L,
  actual_parity_fits = if (masked) 0L else 3L, actual_masked_smoke_fits = if (masked) 3L else 0L,
  total_actual_fits = completed, rows = rows, controls = controls, direct_settings = direct,
  fixture_kind = "deterministic_synthetic_physical_inputs", source_adopted = FALSE,
  full_data_models = 0L, source_refs = executed_sources,
  session_info = capture.output(sessionInfo()),
  limitation = "Bounded M sweeps verify execution and equivalence; they do not establish VB convergence, calibration or real-data performance")
jsonlite::write_json(report, file.path(out, "assessment.json"), pretty = TRUE,
  auto_unbox = TRUE, null = "null", digits = NA)
write_status("complete", completed = completed)
cat(jsonlite::toJSON(list(status = "PASS", actual_fits = completed,
  report = file.path(out, "assessment.json")), auto_unbox = TRUE), "\n")
