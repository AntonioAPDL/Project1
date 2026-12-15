# Explicit verification sidecars for immutable compact forecasts. Missing or
# excluded verification targets do not delete forecast leads or become zeros.
# No ranking, model selection, fitting or external data discovery occurs here.

.verification_scores_source <- local({
  paths <- vapply(sys.frames(), function(frame)
    if (is.character(frame$ofile) && length(frame$ofile) == 1L) frame$ofile else "", "")
  paths <- paths[nzchar(paths) & basename(paths) == "verification_scores.R"]
  if (length(paths)) normalizePath(tail(paths, 1L), mustWork = TRUE) else NULL
})

calibration_verification_score <- function(compact_dir, observations, verification_refs,
    leads = NULL) {
  forecast <- cco_read(compact_dir, verify_refs = TRUE, verify_verification_refs = FALSE)
  record <- forecast$record; dates <- record$target_dates; H <- length(dates)
  cco_require(is.data.frame(observations) && identical(names(observations),
    c("target_date", "observed_raw", "eligible", "exclusion_reason")) &&
    identical(observations$target_date, dates) &&
    is.numeric(observations$observed_raw) && !any(is.nan(observations$observed_raw)) &&
    is.logical(observations$eligible) && !anyNA(observations$eligible) &&
    is.character(observations$exclusion_reason) && !anyNA(observations$exclusion_reason),
    "Verification requires the exact complete forecast calendar, explicit eligibility and reasons")
  mask <- observations$eligible; y <- observations$observed_raw
  cco_require(all(is.finite(y[mask])) && all(y[mask] >= 0) && all(is.na(y[!mask])) &&
    all(observations$exclusion_reason[mask] == "") &&
    all(nzchar(observations$exclusion_reason[!mask])),
    "Eligible verification must be finite; excluded values must be NA with explicit reasons")
  if (is.null(leads)) leads <- seq_len(H)
  cco_require(is.numeric(leads) && length(leads) > 0L && all(is.finite(leads)) &&
    all(leads == floor(leads)) && !is.unsorted(leads, strictly = TRUE) &&
    all(leads >= 1L & leads <= H), "Leads must be explicit ordered unique forecast indices")
  leads <- as.integer(leads); selected <- leads[mask[leads]]
  verification_refs <- cco_check_refs(verification_refs, "verification_refs")
  scores <- if (length(selected)) cco_score(record$forecast_matrix[, selected, drop = FALSE],
    as.double(y[selected]), record$scale) else NULL
  if (!is.null(scores)) {
    # cco_score indexes its finite subset locally. Restore the original lead
    # index in every diagnostic, preserving nonconsecutive eligible targets.
    for (key in c("per_target", "quantile_coverage", "intervals")) {
      i <- scores[[key]]$target_index
      scores[[key]]$target_index <- selected[i]
      scores[[key]]$target_date <- dates[selected[i]]
    }
  }
  cases <- data.frame(origin = record$metadata$origin, lead = leads,
    target_date = dates[leads], eligible = mask[leads],
    exclusion_reason = observations$exclusion_reason[leads], stringsAsFactors = FALSE)
  forecast_refs <- list(cco_file_ref(file.path(compact_dir, "forecast.rds")),
    cco_file_ref(file.path(compact_dir, "manifest.json")))
  cco_require(!is.null(.verification_scores_source), "Source the verification module with source()")
  out <- list(kind = "calibration_masked_verification_v1", schema_version = 1L,
    run_id = record$metadata$run_id, variant = record$metadata$variant,
    origin = record$metadata$origin, role = record$metadata$role,
    forecast_refs = forecast_refs, verification_refs = verification_refs,
    source_refs = c(record$metadata$source_refs, list(cco_file_ref(.verification_scores_source))), target_dates = dates,
    observations = observations, leads = leads, cases = cases,
    eligible_case_count = length(selected), requested_case_count = length(leads),
    status = if (length(selected)) "SCORED_EXPLICIT_ELIGIBLE_CASES" else "NO_ELIGIBLE_CASES",
    scores = scores, selection_performed = FALSE,
    excluded_cases_imputed = FALSE, forecast_leads_removed = FALSE)
  # Case identity includes actual verification and its provenance, but neither
  # the model nor predictions. Compare this identity before comparing methods.
  selected_observations <- observations[leads, , drop = FALSE]
  rownames(selected_observations) <- NULL
  out$verification_case_sha256 <- digest::digest(list(origin = out$origin,
    observations = selected_observations, leads = leads,
    verification_refs = sort(vapply(verification_refs, function(r)
      paste(r$path, r$sha256, sep = "#"), ""))), algo = "sha256", serializeVersion = 2L)
  out
}

calibration_export_verification <- function(compact_dir, observations, verification_refs,
    output_dir, leads = NULL) {
  out <- calibration_verification_score(compact_dir, observations, verification_refs, leads)
  cco_require(!file.exists(output_dir), "Verification sidecar path must be new")
  cco_require(dir.create(output_dir, recursive = TRUE), "Cannot create verification sidecar directory")
  payload <- file.path(output_dir, "verification.rds")
  saveRDS(out, payload, compress = "gzip", version = 2L)
  jsonlite::write_json(list(kind = out$kind, payload = cco_file_ref(payload),
    eligible_case_count = out$eligible_case_count, requested_case_count = out$requested_case_count,
    verification_case_sha256 = out$verification_case_sha256),
    file.path(output_dir, "manifest.json"), pretty = TRUE, auto_unbox = TRUE)
  invisible(out)
}

calibration_read_verification <- function(output_dir, compact_dir) {
  manifest <- jsonlite::read_json(file.path(output_dir, "manifest.json"), simplifyVector = TRUE)
  cco_require(identical(manifest$kind, "calibration_masked_verification_v1") &&
    identical(normalizePath(manifest$payload$path, mustWork = TRUE),
      normalizePath(file.path(output_dir, "verification.rds"), mustWork = TRUE)),
    "Verification manifest must bind its own payload")
  cco_check_refs(list(manifest$payload), "verification payload")
  value <- readRDS(manifest$payload$path)
  lapply(list(value$forecast_refs, value$verification_refs, value$source_refs),
    cco_check_refs, name = "verification evidence")
  rebuilt <- calibration_verification_score(compact_dir, value$observations,
    value$verification_refs, value$leads)
  cco_require(identical(value, rebuilt) &&
    identical(manifest$verification_case_sha256, value$verification_case_sha256) &&
    manifest$eligible_case_count == value$eligible_case_count &&
    manifest$requested_case_count == value$requested_case_count,
    "Verification scores, case identity or denominator changed")
  value
}
