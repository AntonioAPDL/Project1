# Strict, opt-in preparation of issued-weather inputs. This file never fits a
# model, reads verification observations, or changes an existing model driver.

calibration_input_error <- function(...) stop(..., call. = FALSE)

calibration_input_sha256 <- function(path) {
  if (!requireNamespace("digest", quietly = TRUE)) calibration_input_error("digest is required")
  if (!is.character(path) || length(path) != 1L || !file.exists(path))
    calibration_input_error("Missing source file: ", paste(path, collapse = ","))
  digest::digest(file = path, algo = "sha256")
}

calibration_input_read_identity <- function(identity) {
  if (!is.list(identity) || is.null(identity$path) || is.null(identity$sha256) ||
      !grepl("^[0-9a-f]{64}$", identity$sha256)) calibration_input_error("Invalid source identity")
  actual <- calibration_input_sha256(identity$path)
  if (!identical(actual, identity$sha256)) calibration_input_error("Source hash mismatch: ", identity$path)
  identity
}

calibration_input_json <- function(path) {
  if (!requireNamespace("jsonlite", quietly = TRUE)) calibration_input_error("jsonlite is required")
  jsonlite::read_json(path, simplifyVector = FALSE)
}

calibration_input_date <- function(x, label) {
  if (inherits(x, "Date")) x <- as.character(x)
  if (!is.character(x) || anyNA(x) || any(!grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", x)))
    calibration_input_error(label, " must contain ISO calendar dates")
  out <- as.Date(x)
  if (anyNA(out) || any(as.character(out) != x)) calibration_input_error("Invalid ", label)
  out
}

calibration_input_scalar_date <- function(x, label) {
  out <- calibration_input_date(x, label)
  if (length(out) != 1L) calibration_input_error(label, " must be one date")
  out
}

calibration_input_same_dates <- function(a, b) identical(as.character(a), as.character(b))

calibration_input_required <- function(frame, columns, label) {
  if (!is.data.frame(frame) || !all(columns %in% names(frame)))
    calibration_input_error(label, " omits required columns: ", paste(setdiff(columns, names(frame)), collapse = ","))
  invisible(NULL)
}

calibration_input_physical <- function(frame, label) {
  calibration_input_required(frame, c("date", "ppt_mm", "soil_m3_m3"), label)
  dates <- calibration_input_date(as.character(frame$date), paste(label, "dates"))
  if (anyDuplicated(dates) || is.unsorted(dates, strictly = TRUE))
    calibration_input_error(label, " dates must be unique and increasing")
  for (key in c("ppt_mm", "soil_m3_m3")) {
    if (!is.numeric(frame[[key]]) || any(!is.finite(frame[[key]])) || any(frame[[key]] < 0))
      calibration_input_error(label, " contains invalid physical ", key)
  }
  if (any(frame$soil_m3_m3 > 1)) calibration_input_error(label, " soil exceeds one m3/m3")
  dates
}

# A catalogue or a release can resolve to the same per-origin 1993 view. Every
# supplied link is checked; paths are not guessed from a directory or old run.
calibration_resolve_input_manifest <- function(path, origin, expected_sha256 = NULL) {
  origin <- as.character(calibration_input_scalar_date(origin, "origin"))
  actual <- calibration_input_sha256(path)
  if (!is.null(expected_sha256) && !identical(actual, expected_sha256))
    calibration_input_error("Manifest/configuration identity mismatch")
  document <- calibration_input_json(path)
  if (!is.null(document$catalogue)) {
    link <- calibration_input_read_identity(document$catalogue)
    return(calibration_resolve_input_manifest(link$path, origin, link$sha256))
  }
  if (!is.null(document$origins)) {
    found <- Filter(function(row) identical(row$origin, origin), document$origins)
    if (length(found) != 1L) calibration_input_error("Catalogue origin is absent or duplicated")
    link <- calibration_input_read_identity(found[[1L]]$manifest)
    return(calibration_resolve_input_manifest(link$path, origin, link$sha256))
  }
  if (!identical(document$kind, "common_1993_model_input_view") ||
      !identical(document$status, "data_qualified") || !identical(document$origin, origin) ||
      !identical(document$start, "1993-01-01") || !identical(document$end, origin))
    calibration_input_error("Expected the selected origin's qualified common-1993 input view")
  list(manifest = document, identity = list(path = normalizePath(path), sha256 = actual))
}

# Features use physical ensemble means before nonlinear transformations. The
# antecedent summary is the mean of the PRECEDING k days (today excluded).
# Initial pre-start precipitation is never silently imputed: the caller must
# explicitly choose zero_before_start, or supply k physical carry-in days.
calibration_build_features <- function(history, forecast, origin,
    recipe = "ppt_soil", antecedent_days = 3L, scaling = "zscore",
    initial_lag = NULL, carry_in = NULL, precip_transform = "identity",
    history_start = "1993-01-01", history_end = origin, horizon = 28L) {
  origin <- calibration_input_scalar_date(origin, "origin")
  start <- calibration_input_scalar_date(history_start, "history_start")
  end <- calibration_input_scalar_date(history_end, "history_end")
  if (end > origin || start > end) calibration_input_error("Historical endpoint lies outside the permitted prefix")
  recipes <- c("ppt_soil", "ppt_soil_antecedent", "ppt_soil_interaction", "ppt_soil_antecedent_interaction")
  if (length(recipe) != 1L || !recipe %in% recipes) calibration_input_error("Unknown feature recipe")
  if (length(scaling) != 1L || !scaling %in% c("none", "sd", "zscore")) calibration_input_error("Unknown scaling rule")
  if (length(precip_transform) != 1L || !precip_transform %in% c("identity", "log1p"))
    calibration_input_error("Unknown precipitation transformation")
  if (length(antecedent_days) != 1L || !is.finite(antecedent_days) ||
      antecedent_days < 1 || antecedent_days != as.integer(antecedent_days)) calibration_input_error("Invalid antecedent length")
  if (length(horizon) != 1L || !is.finite(horizon) || horizon < 1 || horizon != as.integer(horizon))
    calibration_input_error("Invalid forecast horizon")
  hd <- calibration_input_physical(history, "history")
  fd <- calibration_input_physical(forecast, "forecast")
  if (!calibration_input_same_dates(hd, seq(start, end, by = "day"))) calibration_input_error("Historical prefix has a date gap or wrong endpoints")
  if (!calibration_input_same_dates(fd, seq(origin + 1, by = "day", length.out = as.integer(horizon))))
    calibration_input_error("Issued forecast dates are missing, shifted or mismatched")
  transform_p <- if (precip_transform == "identity") identity else log1p
  physical <- rbind(history[, c("date", "ppt_mm", "soil_m3_m3")], forecast[, c("date", "ppt_mm", "soil_m3_m3")])
  all_dates <- c(hd, fd)
  X <- cbind(PPT = transform_p(physical$ppt_mm), SOIL = physical$soil_m3_m3)
  if (recipe %in% c("ppt_soil_antecedent", "ppt_soil_antecedent_interaction")) {
    if (is.null(initial_lag) || !initial_lag %in% c("zero_before_start", "carry_in"))
      calibration_input_error("Antecedent recipes require an explicit initial_lag rule")
    lookup_dates <- as.numeric(all_dates)
    lookup_values <- physical$ppt_mm
    if (initial_lag == "carry_in") {
      calibration_input_required(carry_in, c("date", "ppt_mm"), "carry_in")
      cd <- calibration_input_date(as.character(carry_in$date), "carry-in dates")
      if (!calibration_input_same_dates(cd, seq(start - as.integer(antecedent_days), start - 1, by = "day")) ||
          !is.numeric(carry_in$ppt_mm) || any(!is.finite(carry_in$ppt_mm)) || any(carry_in$ppt_mm < 0))
        calibration_input_error("Carry-in must supply the exact preceding physical precipitation days")
      lookup_dates <- c(as.numeric(cd), lookup_dates)
      lookup_values <- c(carry_in$ppt_mm, lookup_values)
    }
    # Match all preceding dates once. Columns retain lag order 1,...,k;
    # means remain on the physical precipitation scale before transformation.
    lag_days <- outer(as.numeric(all_dates), seq_len(as.integer(antecedent_days)), "-")
    lag_values <- matrix(lookup_values[match(as.vector(lag_days), lookup_dates)],
      nrow = length(all_dates), ncol = as.integer(antecedent_days))
    missing <- is.na(lag_values)
    if (any(missing & lag_days >= as.numeric(start))) calibration_input_error("A required antecedent date is unavailable")
    if (any(missing)) {
      if (initial_lag != "zero_before_start") calibration_input_error("Missing carry-in precipitation")
      lag_values[missing] <- 0
    }
    antecedent <- transform_p(rowMeans(lag_values))
    X <- cbind(X, antecedent)
    colnames(X)[ncol(X)] <- paste0("PPT_antecedent", as.integer(antecedent_days))
  }
  if (recipe %in% c("ppt_soil_interaction", "ppt_soil_antecedent_interaction"))
    X <- cbind(X, PPT_x_SOIL = X[, "PPT"] * X[, "SOIL"])
  h <- seq_len(nrow(history)); f <- nrow(history) + seq_len(nrow(forecast))
  center <- if (scaling == "zscore") colMeans(X[h, , drop = FALSE]) else stats::setNames(rep(0, ncol(X)), colnames(X))
  spread <- if (scaling == "none") stats::setNames(rep(1, ncol(X)), colnames(X)) else apply(X[h, , drop = FALSE], 2L, stats::sd)
  constant <- !is.finite(spread) | spread <= 1e-12
  spread[constant] <- 1 # Explicitly recorded constant-feature convention, never data imputation.
  scaled <- sweep(sweep(X, 2L, center, "-"), 2L, spread, "/")
  list(X_history = scaled[h, , drop = FALSE], X_future = scaled[f, , drop = FALSE],
    raw_history = X[h, , drop = FALSE], raw_future = X[f, , drop = FALSE],
    feature_spec = list(recipe = recipe, columns = colnames(X), antecedent_days = as.integer(antecedent_days),
      antecedent_timing = "preceding_days_excluding_current", initial_lag = initial_lag,
      precipitation_transform = precip_transform, soil_transform = "identity",
      interaction_order = "product_of_transformed_physical_ensemble_means", scaling = scaling,
      center = center, spread = spread, constant_features = names(spread)[constant],
      scaling_fit_start = as.character(start), scaling_fit_end = as.character(end)))
}

calibration_input_policy <- function(policy, origin, history_end) {
  reasons <- character()
  if (is.null(policy$interval$status) || !policy$interval$status %in% c("established", "approximate_accepted") ||
      is.null(policy$interval$evidence) || !nzchar(policy$interval$evidence)) reasons <- c(reasons, "interval_alignment_pending")
  if (!identical(policy$release$status, "declared")) reasons <- c(reasons, "release_policy_pending") else {
    parse_time <- function(x) {
      if (is.null(x) || length(x) != 1L || !grepl("Z$", x)) calibration_input_error("Release times must explicitly use UTC Z")
      out <- as.POSIXct(x, format = "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")
      if (is.na(out)) calibration_input_error("Invalid release timestamp")
      out
    }
    decision <- parse_time(policy$release$decision_time_utc)
    forecast_release <- parse_time(policy$release$gefs_available_utc)
    day_start <- as.POSIXct(paste0(as.character(origin + 1), "T00:00:00Z"), format = "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")
    issue <- as.POSIXct(paste0(as.character(origin), "T00:00:00Z"), format = "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")
    available <- calibration_input_scalar_date(policy$release$historical_available_through, "historical_available_through")
    if (forecast_release < issue || decision < forecast_release || decision >= day_start || available < history_end || available > origin)
      calibration_input_error("Declared release policy cannot support this decision and historical prefix")
    if (is.null(policy$release$evidence) || !nzchar(policy$release$evidence)) calibration_input_error("Release policy requires an evidence reference")
    history_clock_fields <- c("latest_history_interval_end_utc", "historical_available_utc", "historical_evidence")
    has_clock <- vapply(history_clock_fields, function(key) is.character(policy$release[[key]]) &&
      length(policy$release[[key]]) == 1L && nzchar(policy$release[[key]]), logical(1))
    if (!all(has_clock)) reasons <- c(reasons, "historical_interval_and_release_clocks_pending") else {
      history_interval_end <- parse_time(policy$release$latest_history_interval_end_utc)
      history_available <- parse_time(policy$release$historical_available_utc)
      if (history_interval_end > history_available || history_available > decision)
        calibration_input_error("Historical interval end/publication is unavailable at the declared decision")
      utc_sources <- unlist(policy$interval$historical_utc_daily_start_sources, use.names = FALSE)
      if (length(utc_sources)) {
        if (is.null(policy$interval$historical_clock_evidence) || !is.character(policy$interval$historical_clock_evidence) ||
            length(policy$interval$historical_clock_evidence) != 1L || !nzchar(policy$interval$historical_clock_evidence))
          reasons <- c(reasons, "historical_utc_daily_convention_evidence_pending") else {
          minimum_end <- as.POSIXct(paste0(as.character(history_end + 1), "T00:00:00Z"),
            format = "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")
          if (history_interval_end < minimum_end)
            calibration_input_error("Historical interval clock contradicts the established UTC daily-start convention")
        }
      }
    }
  }
  if (history_end != origin) reasons <- c(reasons, "historical_to_origin_bridge_not_qualified")
  list(fit_inputs_ready = length(reasons) == 0L, fitting_authorized = FALSE, pending = reasons, policy = policy)
}

calibration_prepare_inputs <- function(manifest_path, origin, recipe = "ppt_soil",
    policy = list(), expected_manifest_sha256 = NULL, antecedent_days = 3L,
    scaling = "zscore", initial_lag = NULL, carry_in = NULL, precip_transform = "identity") {
  origin <- calibration_input_scalar_date(origin, "origin")
  resolved <- calibration_resolve_input_manifest(manifest_path, as.character(origin), expected_manifest_sha256)
  manifest <- resolved$manifest
  if (!is.null(policy$common_start) && !identical(policy$common_start, "1993-01-01")) calibration_input_error("Configuration does not use the common 1993 start")
  end <- if (is.null(policy$history_end)) origin else calibration_input_scalar_date(policy$history_end, "history_end")
  if (end > origin || end < as.Date("1993-01-01")) calibration_input_error("Invalid available history prefix")
  history_identity <- calibration_input_read_identity(manifest$history_file)
  refs <- manifest$forecast_and_verification_inputs
  mean_identity <- calibration_input_read_identity(refs[["inputs/covariates_forecast_mean.csv"]])
  member_identity <- calibration_input_read_identity(refs[["inputs/covariates_forecast_members.csv"]])
  read <- function(path) utils::read.csv(path, stringsAsFactors = FALSE, check.names = FALSE)
  history <- read(history_identity$path)
  calibration_input_required(history, c("date", "ppt_mm", "soil_m3_m3", "ppt_mm_source_id", "soil_m3_m3_source_id"), "history")
  history_dates <- calibration_input_date(as.character(history$date), "history dates")
  if (!calibration_input_same_dates(history_dates, seq(as.Date("1993-01-01"), origin, by = "day")) ||
      nrow(history) != manifest$rows) calibration_input_error("Saved history dates or rows differ from manifest")
  history <- history[history_dates <= end, , drop = FALSE]
  if (anyNA(history$ppt_mm_source_id) || any(history$ppt_mm_source_id != "prism_ppt") ||
      anyNA(history$soil_m3_m3_source_id) || any(history$soil_m3_m3_source_id != "era5_land_soil"))
    calibration_input_error("Unexpected historical covariate source identities")
  forecast <- read(mean_identity$path)
  members <- read(member_identity$path)
  calibration_input_required(members, c("origin", "target_date", "forecast_day", "member", "precip_mm", "soil_m3_m3",
    "interval_start_utc", "interval_end_utc", "native_precip_intervals", "native_soil_samples", "soil_daily_statistic", "time_contract"), "issued GEFS members")
  dates <- seq(origin + 1, by = "day", length.out = 28L)
  expected_contract <- "gefs_point_daily_v2_calendar_start_utc_common_6h"
  if (nrow(members) != 28L * 31L || anyNA(members$origin) || any(members$origin != as.character(origin)) ||
      anyNA(members$time_contract) || any(members$time_contract != expected_contract) ||
      !is.numeric(members$member) || anyNA(members$member) || any(members$member != as.integer(members$member)) ||
      anyDuplicated(paste(members$target_date, members$member)))
    calibration_input_error("Issued GEFS source/member/time contract differs")
  member_values <- data.frame(date = members$target_date, ppt_mm = members$precip_mm, soil_m3_m3 = members$soil_m3_m3)
  if (any(!is.finite(as.matrix(member_values[, -1L]))) || any(member_values$ppt_mm < 0) ||
      any(member_values$soil_m3_m3 < 0 | member_values$soil_m3_m3 > 1)) calibration_input_error("Invalid issued GEFS physical values")
  calibration_input_physical(forecast, "forecast means")
  if (!calibration_input_same_dates(calibration_input_date(as.character(forecast$date), "forecast dates"), dates))
    calibration_input_error("Forecast means differ from origin target dates")
  for (i in seq_along(dates)) {
    day <- as.character(dates[i]); rows <- members[members$target_date == day, , drop = FALSE]
    if (nrow(rows) != 31L || !identical(sort(as.integer(rows$member)), 0:30) ||
        anyNA(rows$forecast_day) || any(rows$forecast_day != i) ||
        anyNA(rows$native_precip_intervals) || any(rows$native_precip_intervals != 4) ||
        anyNA(rows$native_soil_samples) || any(rows$native_soil_samples != 4) ||
        anyNA(rows$soil_daily_statistic) || any(rows$soil_daily_statistic != "six_hour_right_endpoint_mean") ||
        anyNA(rows$interval_start_utc) || any(rows$interval_start_utc != paste0(day, "T00:00:00Z")) ||
        anyNA(rows$interval_end_utc) || any(rows$interval_end_utc != paste0(as.character(dates[i] + 1), "T00:00:00Z")))
      calibration_input_error("Issued GEFS daily intervals or member identities differ")
    if (max(abs(c(mean(rows$precip_mm) - forecast$ppt_mm[i], mean(rows$soil_m3_m3) - forecast$soil_m3_m3[i]))) > 1e-10)
      calibration_input_error("Saved forecast means do not equal the actual issued member means")
  }
  features <- calibration_build_features(history, forecast, origin, recipe, antecedent_days,
    scaling, initial_lag, carry_in, precip_transform, history_end = end)
  features$history <- history
  features$forecast <- forecast
  features$origin <- as.character(origin)
  features$history_end <- as.character(end)
  features$source_identities <- list(manifest = resolved$identity, history = history_identity,
    issued_mean = mean_identity, issued_members = member_identity)
  features$source_contract <- list(history_ppt = "prism_ppt", history_soil = "era5_land_soil",
    forecast_ppt = "GEFS_31_member_physical_mean", forecast_soil = "GEFS_31_member_physical_mean",
    native_time_contract = expected_contract, future_realized_data_read = FALSE, verification_read = FALSE)
  features$readiness <- calibration_input_policy(policy, origin, end)
  # Recheck consumed file identities after preparation, including the manifest.
  invisible(lapply(features$source_identities, calibration_input_read_identity))
  features
}

calibration_variant_parts <- function(variant) {
  if (length(variant) != 1L || !grepl("^(N|AL|exAL)-(U-T1|M-T0|M-T1)$", variant)) calibration_input_error("Unknown nine-model variant")
  list(family = sub("-.*$", "", variant), multivariate = grepl("-M-", variant), keep = grepl("-T1$", variant))
}

calibration_validate_controls <- function(variant, requested, effective = NULL,
    declared_changes = list(), strict = TRUE, require_complete = TRUE,
    coefficient_prior_policy = "immediate") {
  route <- calibration_variant_parts(variant)
  if (!is.list(requested) || is.null(names(requested)) || anyDuplicated(names(requested))) calibration_input_error("Controls must be a uniquely named list")
  active <- c("lambda", "df_t", "df_s1", "df_s2", "df_s67", "df_trans", "df_covs")
  if (route$multivariate) active <- c(active, "df_discrep", "c", "epsilon")
  if (length(setdiff(names(requested), active))) calibration_input_error("Inapplicable or unknown control for ", variant)
  if (require_complete && length(setdiff(active, names(requested)))) calibration_input_error("Missing explicitly selected active controls")
  for (key in names(requested)) {
    x <- requested[[key]]
    if (!is.numeric(x) || length(x) != 1L || !is.finite(x) || x <= 0 ||
        ((key == "lambda" || startsWith(key, "df_")) && x > 1)) calibration_input_error("Invalid requested ", key)
  }
  calculated <- requested
  if (route$family == "N") {
    for (key in intersect(names(requested), active[!active %in% c("c", "epsilon")]))
      calculated[[key]] <- min(max(requested[[key]], 1e-8), 1 - 1e-8)
  } else if (route$multivariate) {
    defaults <- c(df_trans = 0.99999999, df_covs = 0.99999)
    for (key in intersect(names(requested), names(defaults))) if (requested[[key]] >= 1) calculated[[key]] <- unname(defaults[[key]])
  }
  if (is.null(effective)) effective <- calculated
  if (!is.list(effective) || !setequal(names(effective), names(requested))) calibration_input_error("Effective controls omit or add controls")
  for (key in names(requested)) if (!is.numeric(effective[[key]]) || length(effective[[key]]) != 1L ||
      !is.finite(effective[[key]]) || effective[[key]] <= 0 ||
      ((key == "lambda" || startsWith(key, "df_")) && effective[[key]] > 1)) calibration_input_error("Invalid effective ", key)
  changed <- names(requested)[vapply(names(requested), function(k) !isTRUE(all.equal(requested[[k]], effective[[k]], tolerance = 0)), logical(1))]
  reader_mismatch <- names(requested)[vapply(names(requested), function(k) !isTRUE(all.equal(calculated[[k]], effective[[k]], tolerance = 0)), logical(1))]
  explained <- vapply(changed, function(k) !is.null(declared_changes[[k]]) &&
    isTRUE(all.equal(declared_changes[[k]], effective[[k]], tolerance = 0)), logical(1))
  if (!coefficient_prior_policy %in% c("immediate", "long_run")) calibration_input_error("Declare immediate or long-run coefficient prior")
  pending <- if (coefficient_prior_policy == "long_run") "long_run_coefficient_prior_mapping_requires_qualification" else character()
  eligible <- all(explained) && !length(pending) && !length(reader_mismatch)
  if (strict && !eligible) calibration_input_error("Unexplained effective-control change, reader mismatch or unqualified prior mapping: ", paste(c(changed[!explained], reader_mismatch, pending), collapse = ","))
  list(variant = variant, requested = requested, effective = effective, route_reader_prediction = calculated,
    changed = changed, reader_mismatch = reader_mismatch, eligible = eligible, pending = pending, coefficient_prior_policy = coefficient_prior_policy,
    lambda_historical_active = TRUE, lambda_forecast_active = route$keep,
    exact_static_coefficients_qualified = FALSE, epsilon_explicit = !route$multivariate || !is.null(requested$epsilon))
}

# Independent small-matrix interpretation witness. This is not a fitting update
# or a replacement for route-specific qualified kernels.
calibration_covariance_witness <- function(variant, W_T, c, epsilon,
    stage = "overlap", n_features = 2L, common_dim = 7L,
    dof_offset = 4, scale_mult = 1, jitter = 0, innovation = NULL,
    n_direct = 0L) {
  route <- calibration_variant_parts(variant)
  if (!route$multivariate) calibration_input_error("c/epsilon are inapplicable to U routes")
  if (!stage %in% c("overlap", "tail")) calibration_input_error("Unknown forecast segment")
  for (x in list(c, epsilon, common_dim, scale_mult)) if (length(x) != 1L || !is.finite(x) || x <= 0) calibration_input_error("Invalid covariance control")
  if (length(n_features) != 1L || !is.finite(n_features) || n_features < 0 || n_features != as.integer(n_features) ||
      common_dim != as.integer(common_dim) || !is.finite(dof_offset) || dof_offset < 2 || !is.finite(jitter) || jitter < 0)
    calibration_input_error("Invalid dimension, IW offset or jitter")
  if (length(n_direct) != 1L || !is.numeric(n_direct) || !is.finite(n_direct) ||
      n_direct < 0 || n_direct != as.integer(n_direct)) calibration_input_error("Invalid direct-state dimension")
  d <- common_dim * if (stage == "overlap") 3L else 2L
  d <- d + n_direct
  if (route$keep) d <- d + 1L + n_features
  validate_matrix <- function(A, label, positive = TRUE) {
    if (!is.matrix(A) || !is.numeric(A) || !identical(dim(A), as.integer(c(d, d))) || any(!is.finite(A)) ||
        max(abs(A - t(A))) > 1e-10) calibration_input_error("Invalid ", label, " shape or symmetry")
    eig <- eigen(A, symmetric = TRUE, only.values = TRUE)$values
    if ((positive && min(eig) <= 0) || (!positive && min(eig) < -1e-10)) calibration_input_error(label, " is not admissible")
  }
  validate_matrix(W_T, "W_T")
  if (is.null(innovation)) innovation <- matrix(0, d, d)
  validate_matrix(innovation, "innovation scatter", positive = FALSE)
  if (route$family == "N") {
    nu0 <- d + dof_offset + epsilon
    S0 <- epsilon * c * scale_mult * W_T + diag(jitter, d)
    list(variant = variant, d = d, nu0 = nu0, S0 = S0,
      prior_covariance_mean = S0 / (nu0 - d - 1), expected_prior_precision = nu0 * solve(S0),
      state_pseudo_covariance = S0 / nu0, posterior_nu = nu0 + 1,
      posterior_covariance_mean = (S0 + innovation) / (nu0 - d),
      posterior_state_pseudo_covariance = (S0 + innovation) / (nu0 + 1),
      epsilon_is_observed_year = FALSE, numerical_jitter = jitter)
  } else {
    mean_used <- (epsilon * c * W_T + innovation) / (epsilon + 1)
    nu <- d + 1 + epsilon
    list(variant = variant, d = d, anchor_weight = epsilon / (epsilon + 1),
      covariance_mean_used = mean_used, implied_nu = nu,
      expected_precision_used = (nu / epsilon) * solve(mean_used),
      state_pseudo_covariance = (epsilon / nu) * mean_used,
      conjugate_posterior_claimed = FALSE, epsilon_is_observed_year = FALSE)
  }
}
