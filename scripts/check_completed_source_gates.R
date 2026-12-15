#!/usr/bin/env Rscript
# Exercise existing production source guards against the actual successor view.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 3L) stop("Usage: check_completed_source_gates.R REPO HANDOFF NEW_RECEIPT")
repo <- normalizePath(args[[1L]], mustWork = TRUE)
output <- args[[3L]]
if (file.exists(output)) stop("Preserve prior source-gate receipt")
need <- function(ok, message) if (!isTRUE(ok)) stop(message, call. = FALSE)
failure <- function(expr) tryCatch({force(expr); NULL}, error = identity)
id <- function(path) list(path = normalizePath(path), bytes = unname(file.info(path)$size),
  sha256 = digest::digest(file = path, algo = "sha256"))
h <- jsonlite::read_json(args[[2L]], simplifyVector = FALSE)
need(identical(h$kind, "completed_input_source_closeout_handoff_v1") && !h$fitting_authorized &&
  !h$source_adopted && h$accepted_full_model_bundles == 0, "Held actual source handoff required")
owner <- new.env(parent = baseenv()); owner$tail <- utils::tail; owner$head <- utils::head
for (file in c("qualified_origin_inputs.R", "qualified_origin_inputs_v2.R"))
  sys.source(file.path(repo, "R/calibration", file), envir = owner)
view <- owner$qoi_json(h$source_view)
need(length(view$origin_roles) == 51 && identical(view$accepted_for_model_inputs, FALSE), "Unexpected source-view scope")
original <- owner$qoi_checked
accesses <- 0L
owner$qoi_checked <- function(ref, maximum = 32*1024^2) {
  if (!identical(ref$path, h$source_view$path)) {
    accesses <<- accesses + 1L
    stop("Unexpected physical/evidence access before resolving source HOLD", call. = FALSE)
  }
  original(ref, maximum)
}
recipe <- "nldas_prefix_gefs_recent"
records <- lapply(names(view$origin_roles), function(origin) {
  inspection <- owner$qoi_source_disposition(view, recipe, origin)
  need(identical(inspection$status, "HOLD_SOURCE_QUALIFICATION") &&
    !inspection$scientific_flags_ready && inspection$physical_assets_read == 0L,
    "Numerical completion incorrectly promoted source status")
  request <- list(kind = "qualified_origin_input_request_v1", schema_version = 1L,
    origin = origin, study_role = view$origin_roles[[origin]], source_recipe = recipe,
    source_view = h$source_view, assets = list(history = list(path = "/must-not-be-opened", bytes = 0, sha256 = "invalid")))
  v1 <- failure(owner$qoi_load_origin(request, repo))
  request$kind <- "qualified_origin_input_request_v2"; request$schema_version <- 2L
  v2 <- failure(owner$qoi_v2_load_origin(request, repo))
  need(inherits(v1, "error") && inherits(v2, "error") &&
    grepl("HOLD_SOURCE_QUALIFICATION", conditionMessage(v1), fixed = TRUE) &&
    grepl("HOLD_SOURCE_QUALIFICATION", conditionMessage(v2), fixed = TRUE),
    "An unresolved source did not stop the actual accepted-source loader")
  list(origin = origin, role = view$origin_roles[[origin]], profiles = length(inspection$profiles),
    v1_refused_before_assets = TRUE, v2_refused_before_assets = TRUE)
})
# Only in-memory negative controls; no fictional acceptance document is saved.
date_only <- view; date_only$operational_public_starts <- list(v20 = "2019-06-19", v21 = "2021-04-20", v22 = "2022-06-28")
need(!owner$qoi_source_disposition(date_only, recipe, records[[1L]]$origin)$scientific_flags_ready,
  "Operational chronology was accepted as complete source qualification")
object_only <- view; object_only$all_object_dates_before_deadline <- TRUE
need(!owner$qoi_source_disposition(object_only, recipe, records[[1L]]$origin)$scientific_flags_ready,
  "Object timing was accepted as publication evidence for other sources")
forged <- view; forged$accepted_for_model_inputs <- TRUE; forged$diagnostic_only <- FALSE
ids <- unlist(forged$recipes[[recipe]]$required_profile_ids, use.names = FALSE)
for (name in ids) {
  forged$profiles[[name]]$accepted_for_model_inputs <- TRUE
  forged$profiles[[name]]$complete_consumed_support <- TRUE
  for (field in c("physical_status", "attribution_status", "numerical_edition_status", "publication_status"))
    forged$profiles[[name]][[field]] <- "QUALIFIED"
}
need(owner$qoi_source_disposition(forged, recipe, records[[1L]]$origin)$scientific_flags_ready,
  "Boolean-control fixture was not constructed correctly")
denied <- failure(owner$qoi_validate_decisions(forged, recipe, records[[1L]]$origin))
need(inherits(denied, "error") && grepl("Every consumed source", conditionMessage(denied), fixed = TRUE),
  "Manual booleans bypassed identity-bound source decisions")
need(accesses == 0L, "A held source led to physical access")
result <- list(kind = "completed_actual_source_guard_readback_v1", status = "PASS_SOURCE_GUARDS",
  handoff = id(args[[2L]]), source_view = h$source_view, origins = 51L, actual_loader_refusals = 102L,
  negative_controls = 3L, physical_assets_read_or_attempted = 0L, rows = records,
  code = lapply(file.path(repo, c("scripts/check_completed_source_gates.R",
    "R/calibration/qualified_origin_inputs.R", "R/calibration/qualified_origin_inputs_v2.R")), id),
  R_version = R.version.string, packages = list(jsonlite = as.character(packageVersion("jsonlite")),
    digest = as.character(packageVersion("digest"))), source_adopted = FALSE,
  fitting_authorized = FALSE, model_fits_started = 0L, article_changed = FALSE)
jsonlite::write_json(result, output, auto_unbox = TRUE, pretty = TRUE, digits = 17)
cat("PASS: 102 actual loader refusals, 3 negative controls, zero physical reads\n")
