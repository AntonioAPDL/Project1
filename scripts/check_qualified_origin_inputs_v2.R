#!/usr/bin/env Rscript
# Explicit input-only exercise. No filter, VB iteration, likelihood or draw.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 4L || !args[1L] %in% c("fixture", "origin"))
  stop("Usage: check_qualified_origin_inputs_v2.R fixture|origin REPO OUTPUT_JSON SOURCE_VIEW_OR_REQUEST", call. = FALSE)
mode <- args[1L]; repo <- normalizePath(args[2L], mustWork = TRUE); output <- args[3L]
if (!startsWith(output, "/") || file.exists(output) || !dir.exists(dirname(output)))
  stop("Fresh absolute output in an admitted directory required", call. = FALSE)
files <- c("R/calibration/shared_inputs_v2.R", "R/calibration/shared_product_forecasts_v2.R",
  "R/calibration/shared_model_inputs.R", "R/calibration/qualified_origin_inputs.R",
  "R/calibration/qualified_origin_inputs_v2.R")
for (file in files) source(file.path(repo, file))
rng_before <- if (exists(".Random.seed", .GlobalEnv)) get(".Random.seed", .GlobalEnv) else NULL
started <- proc.time()
if (mode == "fixture") {
  source(file.path(repo, "R/model_audit/shared_consumer_fixture.R"))
  source(file.path(repo, "R/model_audit/no_fit_origin_fixture.R"))
  bundle <- qoi_fixture(repo)
  stopifnot(nrow(bundle$view$features$X_history) == 48L,
    all(apply(bundle$view$features$X_history, 2L, stats::sd) > 0),
    all(apply(bundle$view$features$X_future, 2L, stats::sd) > 0))
  mapping <- qoi_v2_map_nine(bundle, repo)
  source_ref <- qoi_identity(normalizePath(args[4L], mustWork = TRUE))
  view <- qoi_v2_ref(source_ref, qoi_v2_cache())
  canaries <- lapply(names(view$origin_roles), function(origin) {
    request <- list(kind = "qualified_origin_input_request_v2", schema_version = 2L,
      origin = origin, study_role = view$origin_roles[[origin]], source_recipe = "nldas_prefix_gefs_recent",
      source_view = source_ref,
      origin_manifest = list(path = "/V2-held-manifest-must-not-be-opened", bytes = 0, sha256 = "invalid"),
      nwm_binding = list(path = "/V2-held-native-metadata-must-not-be-opened", bytes = 0, sha256 = "invalid"),
      assets = list(history = list(path = "/V2-held-physical-data-must-not-be-opened", bytes = 0, sha256 = "invalid")))
    message <- tryCatch({qoi_v2_load_origin(request, repo); "UNEXPECTED_ACCEPTANCE"}, error = conditionMessage)
    stopifnot(startsWith(message, "HOLD_SOURCE_QUALIFICATION:"))
    list(origin = origin, study_role = view$origin_roles[[origin]], status = "HOLD_SOURCE_QUALIFICATION",
      physical_assets_read = 0L, native_selector_metadata_read = FALSE)
  })
  stopifnot(length(canaries) == 51L)
  result <- list(kind = "qualified_origin_input_fixture_execution_v2", status = "PASS",
    mappings = mapping, historical_fixture_states = 48L, nonconstant_weather_fixture = TRUE,
    actual_source_view = source_ref, real_origin_canaries = canaries,
    real_origins_source_inspected = 51L, real_origins_accepted = 0L,
    real_origin_mappings_run = 0L, fixture_controls_selected_for_study = FALSE,
    source_adopted = FALSE, network_requests = 0L, model_fits_started = 0L, fitting_authorized = FALSE)
} else {
  request_ref <- qoi_identity(normalizePath(args[4L], mustWork = TRUE))
  request <- qoi_v2_ref(request_ref, qoi_v2_cache())
  result <- qoi_v2_map_nine(qoi_v2_load_origin(request, repo), repo)
  result$loader_request <- request_ref
}
rng_after <- if (exists(".Random.seed", .GlobalEnv)) get(".Random.seed", .GlobalEnv) else NULL
stopifnot(identical(rng_before, rng_after))
result$rng_unchanged <- TRUE
result$elapsed_seconds <- unname((proc.time() - started)["elapsed"])
result$R_version <- R.version.string
result$packages <- as.list(vapply(c("jsonlite", "digest"), function(x) as.character(utils::packageVersion(x)), ""))
result$source_identities <- lapply(c(files, "scripts/check_qualified_origin_inputs_v2.R",
  "R/model_audit/shared_consumer_fixture.R", "R/model_audit/no_fit_origin_fixture.R"), function(file)
  qoi_identity(file.path(repo, file)))
raw <- jsonlite::toJSON(result, auto_unbox = TRUE, pretty = TRUE, digits = 17, null = "null")
if (nchar(raw, type = "bytes") > 256 * 1024) stop("Compact input-only report exceeds limit", call. = FALSE)
con <- file(output, open = "wx"); writeLines(raw, con); close(con)
cat("PASS; V2 input-only execution; zero fits and network requests\n")
