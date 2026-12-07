#!/usr/bin/env Rscript
# Explicit export only. This command never sources a model or searches old runs.
arguments <- commandArgs(trailingOnly = TRUE)
if (length(arguments) == 1L && arguments == "--help") {
  cat("Rscript scripts/export_calibration_compact.R --spec SPEC.json --output NEW_DIRECTORY [--with-verification]\n",
      "SPEC keys: forecast_rds, target_dates, metadata, scale; optional endpoint_summaries_rds, anchors_rds, verification_rds.\n",
      "forecast_rds must contain a numeric [values x targets] matrix.\n",
      "verification_rds must contain data.frame(target_date, observed_raw); reading it requires --with-verification.\n", sep = "")
  quit(status = 0L)
}
flag <- "--with-verification" %in% arguments
arguments <- arguments[arguments != "--with-verification"]
if (length(arguments) != 4L || anyDuplicated(arguments[c(1L, 3L)]) ||
    !setequal(arguments[c(1L, 3L)], c("--spec", "--output"))) {
  stop("Require --spec SPEC.json --output NEW_DIRECTORY [--with-verification]", call. = FALSE)
}
value <- function(key) arguments[match(key, arguments) + 1L]
file_argument <- grep("^--file=", commandArgs(), value = TRUE)
script <- normalizePath(sub("^--file=", "", file_argument[1L]), mustWork = TRUE)
source(file.path(dirname(dirname(script)), "R/calibration/compact_outputs.R"), local = TRUE)
spec <- jsonlite::read_json(value("--spec"), simplifyVector = FALSE)
if (is.null(spec$forecast_rds) || is.null(spec$target_dates) || is.null(spec$metadata) || is.null(spec$scale))
  stop("Export specification lacks required fields", call. = FALSE)
if (!is.null(spec$verification_rds) && !flag)
  stop("Verification is not read without explicit --with-verification", call. = FALSE)
if (flag && is.null(spec$verification_rds)) stop("--with-verification requires verification_rds", call. = FALSE)
verification <- if (flag) readRDS(spec$verification_rds) else NULL
target_dates <- as.character(unlist(spec$target_dates))
if (flag) {
  cco_require(is.data.frame(verification) &&
    identical(names(verification), c("target_date", "observed_raw")) &&
    identical(as.character(verification$target_date), target_dates),
    "Verification RDS must contain exactly aligned target_date and observed_raw columns")
}
# JSON arrays remain lists to retain reference objects. Convert only declared
# scalar/list fields that require numeric vectors in the canonical R record.
metadata <- spec$metadata
if (!is.null(metadata$model_specification)) {
  normalize_model_specification <- function(x) {
    if (!is.null(x$constituents)) {
      x$probabilities <- as.numeric(unlist(x$probabilities, use.names = FALSE))
      x$constituents <- lapply(x$constituents, normalize_model_specification)
    } else x$direct_feature_names <- as.character(unlist(x$direct_feature_names, use.names = FALSE))
    x
  }
  metadata$model_specification <- normalize_model_specification(metadata$model_specification)
}
out <- cco_export(readRDS(spec$forecast_rds), target_dates, metadata,
  output_dir = value("--output"), scale = spec$scale,
  observed_raw = if (flag) verification$observed_raw else NULL,
  verification_refs = if (flag) list(cco_file_ref(spec$verification_rds)) else list(),
  endpoint_summaries = if (is.null(spec$endpoint_summaries_rds)) NULL else readRDS(spec$endpoint_summaries_rds),
  anchors = if (is.null(spec$anchors_rds)) NULL else readRDS(spec$anchors_rds))
cat(jsonlite::toJSON(list(schema = cco_schema, run_id = out$record$metadata$run_id,
  role = out$record$metadata$role, targets = length(out$record$target_dates),
  forecast_values = nrow(out$record$forecast_matrix), storage = out$storage_measurement,
  capabilities = out$record$capabilities), auto_unbox = TRUE, digits = NA), "\n", sep = "")
