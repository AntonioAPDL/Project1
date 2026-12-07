#!/usr/bin/env Rscript
# Bounded synthetic/unit qualification. This runner never accepts real inputs
# or launches calibration, full-history pilots, or replacement reference fits.
args <- commandArgs(TRUE)
if (length(args) != 1L) stop("Supply a fresh evidence directory outside the repository")
root <- normalizePath(getwd(), mustWork = TRUE)
out <- normalizePath(args[[1L]], mustWork = FALSE)
if (startsWith(out, paste0(root, "/")) || file.exists(out))
  stop("Use a fresh evidence directory outside the repository")
dir.create(out, recursive = TRUE)
Sys.setenv(OPENBLAS_NUM_THREADS = "1", OMP_NUM_THREADS = "1")
source(file.path(root, "R/unified/direct_regression_config.R"))
sources <- unified_direct_source_records(root)
tests <- c(Sys.glob("tests/testthat/test_direct*.R"),
  "tests/testthat/test_univar_quantile_direct.R",
  "tests/R/test_calibration_input_contract.R",
  "tests/R/test_calibration_gaussian_inputs.R",
  "tests/R/test_calibration_quantile_inputs.R",
  "tests/R/test_calibration_prior_controls.R",
  "tests/testthat/test_calibration_driver_adapters.R",
  "tests/testthat/test_calibration_compact_outputs.R",
  "tests/testthat/test_calibration_compact_plots.R",
  "tests/testthat/test_ndlm_hist_forward_retention.R",
  "tests/testthat/test_model_audit_gaussian_core.R",
  "tests/testthat/test_ndlm_univar_wh_recursions.R",
  "tests/testthat/test_unified_stage_report_quantiles.R",
  "tests/testthat/test_authoritative_selected_support_projection.R")
tests <- unique(tests)
receipt <- list(scope = "bounded synthetic structural and integration checks",
  real_data_fits = 0L, calibration_launched = FALSE, reference_replacement = FALSE,
  source_revision = system2("git", c("rev-parse", "HEAD"), stdout = TRUE),
  source_records = sources, R = unclass(R.version),
  test_sources = stats::setNames(lapply(tests, function(p)
    digest::digest(file = p, algo = "sha256", serialize = FALSE)), tests),
  results = list(), complete = FALSE)
write_receipt <- function() jsonlite::write_json(receipt, file.path(out, "checks.json"),
  pretty = TRUE, auto_unbox = TRUE, null = "null", digits = 16)
write_receipt()
for (path in tests) {
  start <- Sys.time()
  result <- tryCatch(testthat::test_file(path, reporter = "summary", stop_on_failure = FALSE),
    error = function(e) e)
  if (inherits(result, "error")) row <- list(file = path, error = conditionMessage(result), failed = 1L)
  else {
    frame <- as.data.frame(result)
    row <- list(file = path, cases = nrow(frame), assertions = sum(frame$nb),
      failed = sum(frame$failed), errors = sum(frame$error),
      warnings = sum(frame$warning), skipped = sum(frame$skipped))
  }
  row$elapsed_seconds <- as.numeric(difftime(Sys.time(), start, units = "secs"))
  receipt$results[[length(receipt$results) + 1L]] <- row
  write_receipt()
}
legacy_log <- file.path(out, "legacy_input_equivalence.log")
receipt$legacy_input_equivalence_exit <- system2(file.path(R.home("bin"), "Rscript"),
  "tests/R/test_calibration_legacy_defaults.R", stdout = legacy_log, stderr = legacy_log)
receipt$source_unchanged_during_checks <- identical(sources, unified_direct_source_records(root))
receipt$complete <- TRUE
receipt$passed <- receipt$legacy_input_equivalence_exit == 0L &&
  receipt$source_unchanged_during_checks && all(vapply(receipt$results, function(x)
    x$failed == 0L && (is.null(x$errors) || x$errors == 0L), logical(1)))
write_receipt()
if (!receipt$passed) stop("Qualification failed; inspect checks.json and test output")
cat("All bounded direct-regression qualification checks passed.\n")
