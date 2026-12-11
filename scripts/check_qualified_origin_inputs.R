#!/usr/bin/env Rscript
# Explicit input-only entry point. No inference program is invoked.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 4L || !args[1L] %in% c("fixture", "origin"))
  stop("Usage: check_qualified_origin_inputs.R fixture|origin REPO OUTPUT_JSON SOURCE_VIEW_OR_REQUEST", call. = FALSE)
mode <- args[1L]; repo <- normalizePath(args[2L], mustWork = TRUE); output <- args[3L]
if (file.exists(output) || !dir.exists(dirname(output))) stop("Fresh output in an admitted directory required")
for (file in c("R/calibration/shared_inputs_v2.R", "R/calibration/shared_product_forecasts_v2.R",
  "R/calibration/shared_model_inputs.R", "R/calibration/qualified_origin_inputs.R")) source(file.path(repo, file))
started <- proc.time(); rng_before <- if (exists(".Random.seed", .GlobalEnv)) get(".Random.seed", .GlobalEnv) else NULL
if (mode == "fixture") {
  source(file.path(repo, "R/model_audit/shared_consumer_fixture.R"))
  source(file.path(repo, "R/calibration/shared_gaussian_consumer.R"))
  source(file.path(repo, "R/model_audit/no_fit_origin_fixture.R"))
  bundle <- qoi_fixture(repo)
  mapping <- qoi_map_nine(bundle, repo)
  matrices <- qoi_matrix_checks(bundle, repo)
  view <- qoi_json(qoi_identity(normalizePath(args[4L], mustWork = TRUE)))
  origins <- names(view$origin_roles)
  statuses <- lapply(origins, function(origin) qoi_source_disposition(view, "nldas_prefix_gefs_recent", origin))
  stopifnot(length(origins) == 51L, all(vapply(statuses, function(x) identical(x$status, "HOLD_SOURCE_QUALIFICATION"), TRUE)))
  # An inaccessible physical canary verifies refusal before any physical asset is opened.
  request <- list(kind = "qualified_origin_input_request_v1", schema_version = 1L, origin = "2021-01-23",
    source_recipe = "nldas_prefix_gefs_recent", source_view = qoi_identity(normalizePath(args[4L], mustWork = TRUE)),
    assets = list(history = list(path = "/physical-canary-must-not-be-opened", bytes = 0, sha256 = "invalid")))
  refusal <- tryCatch({qoi_load_origin(request, repo); "UNEXPECTED_ACCEPTANCE"}, error = function(e) conditionMessage(e))
  stopifnot(startsWith(refusal, "HOLD_SOURCE_QUALIFICATION:"))
  result <- list(kind = "qualified_origin_input_fixture_execution_v1", status = "PASS",
    source_view = request$source_view, mappings = mapping, matrices = matrices,
    real_origins_source_inspected = 51L, real_origins_accepted = 0L, real_origin_mappings_run = 0L,
    actual_source_hold_before_asset_access = refusal,
    fixture_controls_selected_for_study = FALSE, source_adopted = FALSE,
    model_fits_started = 0L, fitting_authorized = FALSE, network_requests = 0L)
} else {
  request_ref <- qoi_identity(normalizePath(args[4L], mustWork = TRUE))
  request <- qoi_json(request_ref)
  loaded <- qoi_load_origin(request, repo)
  result <- qoi_map_nine(loaded, repo)
  result$loader_request <- request_ref
}
rng_after <- if (exists(".Random.seed", .GlobalEnv)) get(".Random.seed", .GlobalEnv) else NULL
stopifnot(identical(rng_before, rng_after))
result$rng_unchanged <- TRUE
result$elapsed_seconds <- unname((proc.time() - started)["elapsed"])
result$R_version <- R.version.string
result$packages <- as.list(vapply(c("jsonlite", "digest"), function(x) as.character(utils::packageVersion(x)), ""))
result$source_identities <- lapply(c("scripts/check_qualified_origin_inputs.R", "R/calibration/qualified_origin_inputs.R",
  "R/calibration/shared_inputs_v2.R", "R/calibration/shared_product_forecasts_v2.R", "R/calibration/shared_model_inputs.R",
  "R/model_audit/shared_consumer_fixture.R", "R/model_audit/no_fit_origin_fixture.R"), function(x) qoi_identity(file.path(repo, x)))
jsonlite::write_json(result, output, auto_unbox = TRUE, pretty = TRUE, digits = 17, null = "null")
cat("PASS; input-only execution; zero fits and network requests\n")
