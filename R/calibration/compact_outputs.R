# Compact forecast records for the proposed calibration study.
# This module never loads model drivers, fits a model, discovers old outputs,
# changes a forecast support policy, or retrieves verification observations.

cco_probabilities <- c(.05, .20, .35, .50, .65, .80, .95)
cco_schema <- "calibration_compact_forecast_v2"
cco_readable_schemas <- c("calibration_compact_forecast_v1", cco_schema)

cco_schema_supported <- function(schema) {
  is.character(schema) && length(schema) == 1L && !is.na(schema) &&
    schema %in% cco_readable_schemas
}

cco_require <- function(ok, message) {
  if (!isTRUE(ok)) stop(message, call. = FALSE)
  invisible(TRUE)
}

cco_sha256 <- function(path) {
  cco_require(is.character(path) && length(path) == 1L &&
                file.exists(path) && !dir.exists(path), "Missing referenced file")
  digest::digest(file = path, algo = "sha256", serialize = FALSE)
}

cco_file_ref <- function(path) {
  path <- normalizePath(path, mustWork = TRUE)
  list(path = path, sha256 = cco_sha256(path))
}

cco_check_refs <- function(refs, name, required = TRUE) {
  cco_require(is.list(refs) && (!required || length(refs) > 0L),
              paste(name, "must be an explicit list of file references"))
  lapply(refs, function(ref) {
    cco_require(is.list(ref) && is.character(ref$path) &&
                  length(ref$path) == 1L && is.character(ref$sha256) &&
                  length(ref$sha256) == 1L &&
                  grepl("^[a-f0-9]{64}$", ref$sha256),
                paste("Invalid", name, "file reference"))
    cco_require(identical(cco_sha256(ref$path), ref$sha256),
                paste(name, "source/hash mismatch:", ref$path))
    ref$path <- normalizePath(ref$path, mustWork = TRUE)
    ref
  })
}

cco_matrix <- function(x, scale) {
  cco_require(is.matrix(x) && is.numeric(x) && length(dim(x)) == 2L &&
                nrow(x) >= 1L && ncol(x) >= 1L,
              "forecast_matrix must be numeric [values x targets]")
  cco_require(scale %in% c("raw_cms", "log1p_cms") && length(scale) == 1L,
              "scale must be raw_cms or log1p_cms")
  cco_require(all(is.finite(x)) && all(x >= 0),
              "Forecast values must be finite and nonnegative; no implicit clipping")
  storage.mode(x) <- "double"
  raw <- if (scale == "raw_cms") x else expm1(x)
  cco_require(all(is.finite(raw)), "Inverse transformation produced nonfinite discharge")
  list(stored = x, raw = raw, log = if (scale == "log1p_cms") x else log1p(x))
}

cco_quantiles <- function(x, probs = cco_probabilities) {
  # Columns are targets. Quantiles are computed after conversion to the
  # requested scoring scale; type-7 interpolation does not commute with expm1.
  out <- vapply(seq_len(ncol(x)), function(j)
    stats::quantile(x[, j], probs = probs, type = 7L, names = FALSE),
    numeric(length(probs)))
  dim(out) <- c(length(probs), ncol(x))
  dimnames(out) <- list(as.character(probs), colnames(x))
  out
}

cco_pinball <- function(error, probability) {
  error * (probability - as.numeric(error < 0))
}

cco_wis <- function(quantiles, observed, probs = cco_probabilities) {
  cco_require(is.matrix(quantiles) && is.numeric(quantiles) &&
                identical(as.numeric(probs), cco_probabilities) &&
                nrow(quantiles) == 7L && length(observed) == ncol(quantiles) &&
                all(is.finite(quantiles)) && all(is.finite(observed)),
              "WIS requires seven finite final quantiles and aligned observations")
  cco_require(all(apply(quantiles, 2L, function(q) all(diff(q) >= 0))),
              "Final predictive quantiles must be nondecreasing")
  vapply(seq_len(ncol(quantiles)), function(j)
    2 * mean(cco_pinball(observed[j] - quantiles[, j], probs)), numeric(1))
}

cco_ecdf_crps <- function(values, observed) {
  # Exact CRPS of the finite equal-weight empirical distribution. This is
  # deliberately not the fair estimator of an underlying continuous law.
  n <- length(values)
  ordered <- sort(values)
  fractions <- if (n > 1L) seq_len(n - 1L) / n else numeric()
  mean(abs(values - observed)) - sum(diff(ordered) * fractions * (1 - fractions))
}

cco_legacy_score <- function(values, observed) {
  ordered <- sort(values)
  2 * mean(cco_pinball(observed - ordered,
                       seq_along(ordered) / (length(ordered) + 1)))
}

cco_score <- function(forecast_matrix, observed_raw, scale = "raw_cms") {
  matrices <- cco_matrix(forecast_matrix, scale)
  cco_require(is.numeric(observed_raw) &&
                length(observed_raw) == ncol(forecast_matrix) &&
                all(is.finite(observed_raw)) && all(observed_raw >= 0),
              "observed_raw must contain one finite nonnegative value per target")
  observed_raw <- as.double(observed_raw)
  observed_log <- log1p(observed_raw)
  qraw <- cco_quantiles(matrices$raw)
  qlog <- cco_quantiles(matrices$log)
  scores <- data.frame(target_index = seq_len(ncol(forecast_matrix)),
    wis_raw = cco_wis(qraw, observed_raw),
    wis_log1p = cco_wis(qlog, observed_log),
    effective_values = nrow(forecast_matrix))
  for (s in c("raw", "log1p")) {
    x <- if (s == "raw") matrices$raw else matrices$log
    y <- if (s == "raw") observed_raw else observed_log
    scores[[paste0("crps_ecdf_", s)]] <- vapply(seq_len(ncol(x)), function(j)
      cco_ecdf_crps(x[, j], y[j]), numeric(1))
    scores[[paste0("legacy_k_over_m_plus_1_", s)]] <-
      vapply(seq_len(ncol(x)), function(j) cco_legacy_score(x[, j], y[j]), numeric(1))
  }
  # These events use final predictive quantiles, never fitted locations or
  # intermediate synthesis anchors.
  coverage <- do.call(rbind, lapply(seq_len(nrow(qraw)), function(k)
    data.frame(target_index = seq_len(ncol(qraw)), probability = cco_probabilities[k],
               quantile_raw = qraw[k, ], observed_below_or_equal = observed_raw <= qraw[k, ])))
  intervals <- do.call(rbind, lapply(c(.80, .90, .95), function(level) {
    alpha <- 1 - level
    q <- cco_quantiles(matrices$raw, c(alpha/2, 1 - alpha/2))
    lower <- q[1L, ]; upper <- q[2L, ]
    data.frame(target_index = seq_len(ncol(q)), level = level,
      lower_raw = lower, upper_raw = upper, width_raw = upper - lower,
      covered = observed_raw >= lower & observed_raw <= upper,
      interval_score_raw = upper - lower +
        2/alpha * pmax(lower - observed_raw, 0) +
        2/alpha * pmax(observed_raw - upper, 0))
  }))
  cco_require(all(is.finite(as.matrix(scores))) &&
                all(is.finite(as.matrix(intervals))), "Scoring produced nonfinite values")
  list(final_quantiles_raw = qraw, final_quantiles_log1p = qlog,
       per_target = scores, quantile_coverage = coverage, intervals = intervals)
}

cco_check_small <- function(x, name) {
  # Permit small configuration/covariance summaries, not workspace-sized arrays.
  cco_require(as.numeric(utils::object.size(x)) <= 1024^2,
              paste(name, "exceeds the small metadata/summary allowance"))
  inspect <- function(value) {
    cco_require(!is.environment(value) && !is.function(value) &&
                  typeof(value) != "externalptr", paste(name, "contains executable/stateful data"))
    if (is.array(value)) cco_require(length(dim(value)) <= 2L &&
      all(dim(value) <= 512L), paste(name, "contains a historical array"))
    if (is.data.frame(value)) cco_require(nrow(value) <= 512L,
      paste(name, "contains a historical table rather than endpoint summaries"))
    if (is.list(value)) lapply(value, inspect)
    invisible(NULL)
  }
  inspect(x)
  invisible(x)
}

cco_metadata <- function(metadata, verify_refs = TRUE) {
  required <- c("run_id", "origin", "role", "variant", "decision_time",
    "source_revision", "effective_config", "seed", "status", "iterations",
    "representation_kind", "source_refs", "input_refs")
  cco_require(is.list(metadata) && !is.null(names(metadata)) &&
                all(required %in% names(metadata)),
              paste("Missing required metadata:", paste(setdiff(required, names(metadata)), collapse = ", ")))
  cco_check_small(metadata, "metadata")
  for (field in c("run_id", "origin", "variant", "decision_time", "source_revision", "status"))
    cco_require(is.character(metadata[[field]]) && length(metadata[[field]]) == 1L &&
      !is.na(metadata[[field]]) && nzchar(metadata[[field]]), paste("Invalid metadata", field))
  cco_require(grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", metadata$origin) &&
                !is.na(as.Date(metadata$origin)), "origin must be an ISO calendar date")
  decision <- as.POSIXct(metadata$decision_time, format = "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")
  cco_require(grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$", metadata$decision_time) &&
    !is.na(decision) && identical(format(decision, "%Y-%m-%dT%H:%M:%SZ", tz = "UTC"), metadata$decision_time),
    "decision_time must be an explicit valid UTC ISO timestamp")
  first_target <- as.POSIXct(paste0(as.Date(metadata$origin) + 1L, "T00:00:00Z"),
                             format = "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")
  cco_require(decision < first_target, "Decision timestamp must precede the first forecast target day")
  cco_require(is.character(metadata$role) && length(metadata$role) == 1L &&
    metadata$role %in% c("calibration", "separation", "assessment", "illustration", "fixture"),
              "Unknown explicit study role")
  cco_require(is.list(metadata$effective_config) && length(metadata$effective_config) > 0L &&
                is.list(metadata$seed) && length(metadata$seed) > 0L,
              "effective_config and seed must be explicit nonempty lists")
  cco_require(is.numeric(metadata$iterations) && length(metadata$iterations) == 1L &&
                is.finite(metadata$iterations) && metadata$iterations >= 0 &&
                metadata$iterations == floor(metadata$iterations), "Invalid iteration count")
  cco_require(is.character(metadata$representation_kind) && length(metadata$representation_kind) == 1L &&
    metadata$representation_kind %in% c("monte_carlo_marginals",
    "deterministic_quantile_grid", "joint_trajectories", "empirical_ensemble"),
    "Unknown forecast representation kind")
  cco_require(is.null(metadata$verification_refs),
              "verification_refs belong in the separate explicit verification argument")
  if (!is.null(metadata$model_specification)) {
    spec <- metadata$model_specification
    validate_spec <- function(spec) {
      cco_require(is.list(spec) && identical(spec$specification_id, "direct_transfer_v1") &&
        is.character(spec$direct_configuration_sha256) && length(spec$direct_configuration_sha256) == 1L &&
        grepl("^[0-9a-f]{64}$", spec$direct_configuration_sha256),
        "Invalid compact direct-regression model specification")
      if (!is.null(spec$constituents)) {
        p <- spec$probabilities
        cco_require(identical(spec$identity_scope, "quantile_constituent_direct_specifications") &&
          is.list(spec$constituents) && length(spec$constituents) >= 2L &&
          is.numeric(p) && length(p) == length(spec$constituents) && all(is.finite(p)) &&
          all(p > 0 & p < 1) && !is.unsorted(p, strictly = TRUE),
          "Invalid compact constituent specifications")
        lapply(spec$constituents, validate_spec)
      } else cco_require(
        is.character(spec$direct_feature_names) && length(spec$direct_feature_names) >= 1L &&
        !anyNA(spec$direct_feature_names) && all(nzchar(spec$direct_feature_names)) &&
        !anyDuplicated(spec$direct_feature_names) &&
        identical(spec$identity_scope, "direct_regression_and_declared_forecast_rule") &&
        is.numeric(spec$prior_variance) && length(spec$prior_variance) == 1L &&
        is.finite(spec$prior_variance) && spec$prior_variance > 0 &&
        is.numeric(spec$discount) && length(spec$discount) == 1L &&
        is.finite(spec$discount) && spec$discount > 0 && spec$discount < 1,
        "Invalid compact direct-regression model specification")
      content <- spec; content$direct_configuration_sha256 <- NULL
      actual <- digest::digest(jsonlite::toJSON(content, auto_unbox = TRUE,
        digits = NA, null = "null"), algo = "sha256", serialize = FALSE)
      cco_require(identical(actual, spec$direct_configuration_sha256),
        "Compact model specification hash mismatch")
      invisible(TRUE)
    }
    validate_spec(spec)
  }
  if (verify_refs) {
    metadata$source_refs <- cco_check_refs(metadata$source_refs, "source_refs")
    metadata$input_refs <- cco_check_refs(metadata$input_refs, "input_refs")
  }
  metadata
}

cco_targets <- function(target_dates, origin) {
  cco_require(is.character(target_dates) && length(target_dates) > 0L && length(target_dates) <= 28L &&
    !anyNA(target_dates) && all(grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", target_dates)),
    "target_dates must be explicit ISO dates")
  expected <- as.character(as.Date(origin) + seq_along(target_dates))
  cco_require(identical(target_dates, expected),
              "Targets must be consecutive dates beginning the day after origin")
  target_dates
}

cco_anchor_record <- function(anchors, horizon) {
  if (is.null(anchors)) return(NULL)
  cco_require(is.list(anchors) && identical(as.numeric(anchors$probabilities), cco_probabilities) &&
    is.character(anchors$stage) && length(anchors$stage) == 1L &&
    anchors$stage %in% c("raw_fitted_locations", "rearranged_synthesis_anchors"),
    "Anchors need explicit probabilities, scale and an intermediate stage")
  # Intermediate fitted locations can precede a separately declared physical
  # support policy. Preserve them without clipping or calling them forecasts.
  cco_require(anchors$scale %in% c("raw_cms", "log1p_cms") &&
    is.matrix(anchors$values) && is.numeric(anchors$values) && all(is.finite(anchors$values)) &&
    identical(dim(anchors$values), c(7L, as.integer(horizon))), "Invalid anchor dimensions or scale")
  storage.mode(anchors$values) <- "double"
  list(stage = anchors$stage, scale = anchors$scale,
       probabilities = cco_probabilities, values = anchors$values,
       used_as_final_predictive_quantiles = FALSE)
}

cco_capabilities <- function(scores, endpoint_summaries, schema = cco_schema) {
  cco_require(cco_schema_supported(schema), "Unknown compact schema")
  capabilities <- list(forecast_replay = TRUE,
    score_replay_with_explicit_observations = TRUE,
    scores_saved = !is.null(scores), predictive_plots = TRUE)
  if (identical(schema, "calibration_compact_forecast_v1")) {
    # Preserve the immutable v1 metadata contract for old records. Its endpoint
    # flag recorded retained summaries, not a qualified parameter-plot reader.
    capabilities$endpoint_parameter_plots <- !is.null(endpoint_summaries)
  } else {
    capabilities$endpoint_summaries_saved <- !is.null(endpoint_summaries)
    capabilities$endpoint_parameter_plots <- FALSE
  }
  capabilities$exact_restart <- FALSE
  capabilities$unrestricted_resynthesis <- FALSE
  capabilities
}

cco_record_validate <- function(record, verify_refs = TRUE,
                                verify_verification_refs = verify_refs) {
  cco_require(is.list(record) && cco_schema_supported(record$schema), "Unknown compact schema")
  record$metadata <- cco_metadata(record$metadata, verify_refs)
  cco_targets(record$target_dates, record$metadata$origin)
  matrices <- cco_matrix(record$forecast_matrix, record$scale)
  cco_require(ncol(matrices$stored) == length(record$target_dates), "Forecast/date count mismatch")
  cco_require(identical(record$final_quantiles_raw, cco_quantiles(matrices$raw)) &&
                identical(record$final_quantiles_log1p, cco_quantiles(matrices$log)),
              "Saved final predictive quantiles do not match the forecast matrix")
  cco_require(identical(record$quantile_definition,
    list(probabilities = cco_probabilities, type = 7L,
         raw_order = "inverse_transform_values_then_type7",
         log_order = "log1p_values_then_type7", final_stage = "issued_forecast_matrix")),
    "Unknown final predictive quantile definition")
  cco_anchor_record(record$anchors, ncol(matrices$stored))
  cco_require(identical(record$capabilities,
    cco_capabilities(record$scores, record$endpoint_summaries, record$schema)),
    "Invalid capabilities; restart/resynthesis are unsupported and other capabilities require saved fields")
  if (!is.null(record$endpoint_summaries)) cco_check_small(record$endpoint_summaries, "endpoint summaries")
  if (!is.null(record$verification)) {
    if (verify_verification_refs) cco_check_refs(record$verification$refs, "verification_refs")
    expected <- cco_score(matrices$stored, record$verification$observed_raw, record$scale)
    expected$per_target$target_date <- record$target_dates
    cco_require(identical(record$scores, expected), "Saved scores do not replay exactly")
  } else cco_require(is.null(record$scores), "Scores require explicit verification")
  invisible(record)
}

cco_export <- function(forecast_matrix, target_dates, metadata, output_dir,
                       scale = "raw_cms", observed_raw = NULL,
                       verification_refs = list(), endpoint_summaries = NULL,
                       anchors = NULL) {
  metadata <- cco_metadata(metadata)
  target_dates <- cco_targets(target_dates, metadata$origin)
  matrices <- cco_matrix(forecast_matrix, scale)
  cco_require(ncol(matrices$stored) == length(target_dates), "Forecast/date count mismatch")
  if (!is.null(endpoint_summaries)) cco_check_small(endpoint_summaries, "endpoint summaries")
  cco_require(is.null(observed_raw) || length(verification_refs) > 0L,
              "Scored export requires explicit verification references")
  cco_require(!is.null(observed_raw) || length(verification_refs) == 0L,
              "Forecast-only export must not inspect verification references")
  verification <- if (is.null(observed_raw)) NULL else
    list(observed_raw = as.double(observed_raw),
         refs = cco_check_refs(verification_refs, "verification_refs"))
  scores <- if (is.null(verification)) NULL else cco_score(matrices$stored, observed_raw, scale)
  if (!is.null(scores)) scores$per_target$target_date <- target_dates
  record <- list(schema = cco_schema, metadata = metadata, target_dates = target_dates,
    scale = scale, forecast_matrix = matrices$stored,
    final_quantiles_raw = cco_quantiles(matrices$raw),
    final_quantiles_log1p = cco_quantiles(matrices$log),
    quantile_definition = list(probabilities = cco_probabilities, type = 7L,
      raw_order = "inverse_transform_values_then_type7", log_order = "log1p_values_then_type7",
      final_stage = "issued_forecast_matrix"),
    anchors = cco_anchor_record(anchors, ncol(matrices$stored)), verification = verification,
    scores = scores, endpoint_summaries = endpoint_summaries,
    capabilities = cco_capabilities(scores, endpoint_summaries))
  cco_record_validate(record)
  cco_require(!file.exists(output_dir) && !dir.exists(output_dir),
              "Refusing an existing output path; exports are immutable")
  parent <- dirname(output_dir)
  dir.create(parent, recursive = TRUE, showWarnings = FALSE)
  parent <- normalizePath(parent, mustWork = TRUE)
  destination <- file.path(parent, basename(output_dir))
  temporary <- tempfile(pattern = paste0(".", basename(output_dir), "."), tmpdir = parent)
  cco_require(dir.create(temporary), "Cannot create compact staging directory")
  on.exit(if (dir.exists(temporary)) unlink(temporary, recursive = TRUE), add = TRUE)
  payload <- file.path(temporary, "forecast.rds")
  saveRDS(record, payload, compress = FALSE, version = 3L)
  cco_require(identical(record, readRDS(payload)), "Lossless RDS read-back failed")
  # Recheck external inputs after writing, not just before it.
  cco_record_validate(readRDS(payload))
  manifest <- list(schema = cco_schema, run_id = metadata$run_id, origin = metadata$origin,
    role = metadata$role, variant = metadata$variant, scale = scale,
    representation_kind = metadata$representation_kind, value_count = nrow(matrices$stored),
    target_count = ncol(matrices$stored), probability_count = 7L,
    quantile_definition = record$quantile_definition,
    scoring = list(primary_proposal = "seven_level_WIS_2_over_7_pinball",
      companions = c("finite_equal_weight_ECDF_CRPS", "legacy_k_over_m_plus_1_check_loss_sum"),
      continuous_raw_CRPS_claimed = FALSE, fair_CRPS_claimed = FALSE),
    capabilities = record$capabilities,
    scientific_status = metadata$status, iterations = metadata$iterations,
    files = list(list(path = "forecast.rds", sha256 = cco_sha256(payload),
                      bytes = unname(file.info(payload)$size))),
    storage = list(float_precision = "float64_lossless", duplicate_scale_matrices = FALSE,
      routine_target_bytes = 5 * 1024^2, payload_bytes = unname(file.info(payload)$size),
      target_is_measured_not_lossy_cap = TRUE))
  if (!is.null(metadata$model_specification)) {
    manifest$model_specification_id <- metadata$model_specification$specification_id
    manifest$model_direct_configuration_sha256 <- metadata$model_specification$direct_configuration_sha256
  }
  jsonlite::write_json(manifest, file.path(temporary, "manifest.json"),
    auto_unbox = TRUE, pretty = TRUE, digits = NA, null = "null")
  cco_read(temporary)
  cco_require(!file.exists(destination) && file.rename(temporary, destination),
              "Cannot publish fresh compact directory")
  invisible(cco_read(destination))
}

cco_read <- function(output_dir, verify_refs = TRUE, expected_role = NULL,
                     expected_origin = NULL, expected_run_id = NULL,
                     verify_verification_refs = verify_refs) {
  manifest_path <- file.path(output_dir, "manifest.json")
  cco_require(file.exists(manifest_path), "Missing explicit compact manifest; no old-file fallback")
  manifest <- jsonlite::read_json(manifest_path, simplifyVector = FALSE)
  cco_require(identical(sort(list.files(output_dir, all.files = TRUE, no.. = TRUE)),
                        c("forecast.rds", "manifest.json")), "Unexpected compact output files")
  cco_require(cco_schema_supported(manifest$schema) && length(manifest$files) == 1L &&
                identical(manifest$files[[1L]]$path, "forecast.rds"), "Invalid compact manifest")
  payload <- file.path(output_dir, "forecast.rds")
  cco_require(identical(cco_sha256(payload), manifest$files[[1L]]$sha256) &&
                identical(as.numeric(file.info(payload)$size), as.numeric(manifest$files[[1L]]$bytes)),
              "Compact payload source/hash mismatch")
  record <- readRDS(payload)
  cco_require(identical(manifest$schema, record$schema), "Manifest/payload compact schema mismatch")
  cco_record_validate(record, verify_refs, verify_verification_refs)
  if (!is.null(record$metadata$model_specification)) {
    cco_require(identical(manifest$model_specification_id,
      record$metadata$model_specification$specification_id) &&
      identical(manifest$model_direct_configuration_sha256,
      record$metadata$model_specification$direct_configuration_sha256),
      "Manifest model specification mismatch")
  } else cco_require(is.null(manifest$model_specification_id) &&
      is.null(manifest$model_direct_configuration_sha256), "Unexpected manifest model specification")
  for (field in c("run_id", "origin", "role", "variant"))
    cco_require(identical(manifest[[field]], record$metadata[[field]]), "Manifest identity mismatch")
  cco_require(identical(manifest$scale, record$scale) &&
    identical(as.numeric(manifest$value_count), as.numeric(nrow(record$forecast_matrix))) &&
    identical(as.numeric(manifest$target_count), as.numeric(ncol(record$forecast_matrix))) &&
    identical(as.numeric(manifest$probability_count), 7), "Manifest forecast counts mismatch")
  cco_require(identical(manifest$representation_kind, record$metadata$representation_kind) &&
    identical(manifest$scientific_status, record$metadata$status) &&
    identical(as.numeric(manifest$iterations), as.numeric(record$metadata$iterations)) &&
    identical(manifest$capabilities, record$capabilities), "Manifest completion metadata mismatch")
  qdef <- manifest$quantile_definition
  cco_require(identical(as.numeric(unlist(qdef$probabilities)), cco_probabilities) &&
    identical(as.integer(qdef$type), 7L) &&
    identical(qdef$raw_order, record$quantile_definition$raw_order) &&
    identical(qdef$log_order, record$quantile_definition$log_order) &&
    identical(qdef$final_stage, "issued_forecast_matrix"), "Manifest quantile convention mismatch")
  expected <- list(role = expected_role, origin = expected_origin, run_id = expected_run_id)
  for (field in names(expected)) if (!is.null(expected[[field]]))
    cco_require(identical(record$metadata[[field]], expected[[field]]),
                paste("Unexpected compact", field))
  measured <- sum(file.info(c(payload, manifest_path))$size)
  all_refs <- isTRUE(verify_refs) &&
    (is.null(record$verification) || isTRUE(verify_verification_refs))
  list(record = record, manifest = manifest, references_verified = all_refs,
       source_input_references_verified = isTRUE(verify_refs),
       verification_references_verified = !is.null(record$verification) && isTRUE(verify_verification_refs),
       storage_measurement = list(total_bytes = unname(measured),
         routine_target_bytes = 5 * 1024^2, exceeds_routine_target = measured > 5 * 1024^2))
}
