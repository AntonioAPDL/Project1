#!/usr/bin/env Rscript
# Full-calendar data/design readback only. No state arrays or fits are created.
args <- commandArgs(trailingOnly = TRUE)
if (identical(args, "--help")) {
  cat("Rscript scripts/qualify_calibration_input_consumers.R --catalogue CATALOGUE.json --output NEW.json\n")
  quit(status = 0L)
}
if (length(args) != 4L || !setequal(args[c(1, 3)], c("--catalogue", "--output")))
  stop("Require --catalogue CATALOGUE.json --output NEW.json")
value <- function(k) args[match(k, args) + 1L]
script <- normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE)[1L]), mustWork = TRUE)
repo <- dirname(dirname(script))
source(file.path(repo, "R/calibration/input_contract.R"))
output <- value("--output")
if (file.exists(output) || !dir.exists(dirname(output))) stop("Use a new output file in an existing directory")
catalogue_path <- normalizePath(value("--catalogue"), mustWork = TRUE)
catalogue_sha <- calibration_input_sha256(catalogue_path)
catalogue <- jsonlite::read_json(catalogue_path, simplifyVector = FALSE)
if (length(catalogue$origins) != 51L) stop("Expected the qualified 51-origin catalogue")
recipes <- c("ppt_soil", "ppt_soil_antecedent", "ppt_soil_antecedent_interaction")
started <- proc.time()[[3L]]
results <- lapply(catalogue$origins, function(item) {
  design <- lapply(recipes, function(recipe) {
    x <- calibration_prepare_inputs(catalogue_path, item$origin, recipe,
      expected_manifest_sha256 = catalogue_sha,
      initial_lag = "zero_before_start", policy = list())
    stopifnot(!x$readiness$fit_inputs_ready, !x$readiness$fitting_authorized,
      identical(as.character(x$history$date[1L]), "1993-01-01"),
      nrow(x$X_future) == 28L, all(is.finite(x$X_future)),
      all(is.finite(x$X_history)))
    list(recipe = recipe, historical_rows = nrow(x$X_history),
      future_rows = nrow(x$X_future), features = colnames(x$X_history),
      pending = x$readiness$pending, readiness = x$readiness,
      source_identities = x$source_identities,
      feature_spec = x$feature_spec)
  })
  list(origin = item$origin, role = item$role, designs = design)
})
stopifnot(identical(calibration_input_sha256(catalogue_path), catalogue_sha))
report <- list(schema_version = 1L, kind = "calibration_input_consumer_qualification",
  model_fitting_executed = FALSE, data_designs_checked = length(results) * length(recipes),
  source = list(path = script, sha256 = calibration_input_sha256(script)),
  consumer = list(path = file.path(repo, "R/calibration/input_contract.R"),
    sha256 = calibration_input_sha256(file.path(repo, "R/calibration/input_contract.R"))),
  catalogue = list(path = catalogue_path, sha256 = catalogue_sha),
  elapsed_seconds = proc.time()[[3L]] - started,
  lag_rule_notice = "zero_before_start is an explicit diagnostic fixture choice, not a frozen scientific study rule",
  scientific_interval_and_release_decisions_pending = TRUE,
  origins = results)
jsonlite::write_json(report, output, auto_unbox = TRUE, pretty = TRUE, digits = NA, null = "null")
cat("Qualified", length(results), "origins and", report$data_designs_checked,
  "past-only feature designs; zero model fits.\n")
