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
if (!identical(catalogue$kind, "calibration_common1993_inputs") ||
    !identical(catalogue$status, "complete_data_preparation") ||
    !identical(catalogue$common_start, "1993-01-01") ||
    !identical(catalogue$model_fitting_executed, FALSE) ||
    !identical(catalogue$reference_results_changed, FALSE) ||
    !identical(catalogue$article_changes, FALSE) || length(catalogue$origins) != 51L)
  stop("Expected the published, non-fitting common-1993 51-origin catalogue")
regular <- as.character(as.Date("2021-01-23") + 15L * 0:46)
expected <- sort(unique(c(regular, "2021-11-12", "2021-12-21", "2022-05-11", "2022-12-25")))
expected_roles <- ifelse(!expected %in% regular, "illustration",
  ifelse(expected <= "2021-11-19", "calibration",
    ifelse(expected >= "2022-01-18", "assessment", "separation")))
if (!identical(vapply(catalogue$origins, function(x) x$origin, ""), expected) ||
    !identical(vapply(catalogue$origins, function(x) x$role, ""), expected_roles))
  stop("Catalogue differs from the frozen date-role mapping")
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
