# Source-neutral, preparation-only input adapter. This file does not call a
# filter, fit a model, select scientific controls or open a source data file.
#
# Integration boundary: the current Gaussian/AL/exAL drivers do not consume
# this object. Their likelihood masks, counts, latent updates, covariance
# propagation and fit-to-compact producers need separate qualification before
# a future explicit opt-in dispatch can use these prepared arrays. In
# particular, preparing NA observations does not qualify NA inference.

.shared_inputs_v2_directory <- local({
  paths <- vapply(sys.frames(), function(frame) {
    value <- frame$ofile
    if (is.character(value) && length(value) == 1L) value else ""
  }, "")
  paths <- paths[nzchar(paths) & basename(paths) == "shared_inputs_v2.R"]
  if (length(paths)) dirname(normalizePath(tail(paths, 1L), mustWork = TRUE)) else NULL
})

shared_inputs_v2_require <- function(ok, message) {
  if (!isTRUE(ok)) stop(message, call. = FALSE)
}

shared_inputs_v2_features <- local({
  builder <- NULL
  function(...) {
    if (is.null(builder)) {
      shared_inputs_v2_require(!is.null(.shared_inputs_v2_directory),
        "Source shared_inputs_v2.R with source() so its existing feature dependency can be located")
      owner <- new.env(parent = baseenv())
      sys.source(file.path(.shared_inputs_v2_directory, "input_contract.R"), envir = owner)
      builder <<- owner$calibration_build_features
    }
    builder(...)
  }
})

shared_inputs_v2_dates <- function(value, label) {
  if (inherits(value, "Date")) value <- as.character(value)
  shared_inputs_v2_require(is.character(value) && length(value) > 0L && !anyNA(value) &&
    all(grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", value)), paste(label, "requires ISO dates"))
  dates <- as.Date(value)
  shared_inputs_v2_require(!anyNA(dates) && identical(as.character(dates), unname(value)),
    paste(label, "contains invalid dates"))
  dates
}

shared_inputs_v2_flags <- function() list(preparation_only = TRUE,
  fit_inputs_ready = FALSE, fitting_authorized = FALSE,
  likelihood_mask_support_qualified = FALSE)

shared_inputs_v2_weather <- function(weather_members, origin) {
  required <- c("study_origin", "weather_issue_date", "weather_cycle_hour_utc",
    "target_date", "forecast_day", "member", "precip_mm", "soil_m3_m3",
    "interval_start_utc", "interval_end_utc", "native_precip_intervals", "native_soil_samples",
    "first_native_endpoint_hours", "last_native_endpoint_hours", "soil_daily_statistic", "time_contract")
  shared_inputs_v2_require(is.data.frame(weather_members) && !anyDuplicated(names(weather_members)) &&
    all(required %in% names(weather_members)), "Issued weather omits required prior-cycle CSV columns")
  shared_inputs_v2_require(!"origin" %in% names(weather_members),
    "Ambiguous legacy weather origin column is not accepted alongside study_origin")
  rows <- weather_members[, required, drop = FALSE]
  shared_inputs_v2_require(nrow(rows) == 28L * 31L, "Issued weather requires exactly 868 daily-member rows")
  integer_fields <- c("weather_cycle_hour_utc", "forecast_day", "member", "native_precip_intervals",
    "native_soil_samples", "first_native_endpoint_hours", "last_native_endpoint_hours")
  for (key in integer_fields) shared_inputs_v2_require(is.numeric(rows[[key]]) &&
    all(is.finite(rows[[key]])) && all(rows[[key]] == floor(rows[[key]])),
    paste("Issued weather requires finite integer", key))
  text_fields <- setdiff(required, c(integer_fields, "precip_mm", "soil_m3_m3"))
  for (key in text_fields) shared_inputs_v2_require(is.character(rows[[key]]) &&
    !anyNA(rows[[key]]), paste("Issued weather requires explicit", key))
  shared_inputs_v2_require(all(rows$forecast_day %in% 1:28) && all(rows$member %in% 0:30) &&
    !anyDuplicated(paste(rows$forecast_day, rows$member)), "Issued weather has duplicate or invalid day/member identities")
  target <- as.character(origin + rows$forecast_day)
  contract <- "gefs_point_daily_v3_prior_day00_study_origin_utc_common_6h"
  shared_inputs_v2_require(all(rows$study_origin == as.character(origin)) &&
    all(rows$weather_issue_date == as.character(origin - 1)) && all(rows$weather_cycle_hour_utc == 0) &&
    all(rows$target_date == target) && all(rows$time_contract == contract),
    "Issued weather origin, previous-day cycle, target or v3 contract differs")
  shared_inputs_v2_require(all(rows$interval_start_utc == paste0(target, "T00:00:00Z")) &&
    all(rows$interval_end_utc == paste0(as.character(origin + rows$forecast_day + 1), "T00:00:00Z")) &&
    all(rows$native_precip_intervals == 4) && all(rows$native_soil_samples == 4) &&
    all(rows$first_native_endpoint_hours == 24 * (rows$forecast_day + 1) + 6) &&
    all(rows$last_native_endpoint_hours == 24 * (rows$forecast_day + 2)) &&
    all(rows$soil_daily_statistic == "six_hour_right_endpoint_mean"),
    "Issued weather UTC intervals, native endpoints or daily operators differ")
  for (key in c("precip_mm", "soil_m3_m3")) shared_inputs_v2_require(
    is.numeric(rows[[key]]) && all(is.finite(rows[[key]])) && all(rows[[key]] >= 0),
    paste("Issued weather has invalid physical", key))
  shared_inputs_v2_require(all(rows$soil_m3_m3 <= 1), "Issued weather soil exceeds one m3/m3")
  rows <- rows[order(rows$forecast_day, rows$member), , drop = FALSE]
  rownames(rows) <- NULL
  means <- data.frame(date = as.character(origin + 1:28), ppt_mm = numeric(28), soil_m3_m3 = numeric(28))
  for (day in 1:28) {
    selected <- rows$forecast_day == day
    shared_inputs_v2_require(identical(rows$member[selected], as.numeric(0:30)) ||
      identical(rows$member[selected], 0:30), "Issued weather lacks one of the 31 members")
    means$ppt_mm[day] <- mean(rows$precip_mm[selected])
    means$soil_m3_m3[day] <- mean(rows$soil_m3_m3[selected])
  }
  list(members = rows, physical_means = means, time_contract = contract)
}

shared_inputs_prepare_v2 <- function(history, weather_members, origin,
    recipe = "ppt_soil", history_start = "1993-01-01", diagnostic_start = NULL,
    antecedent_days = 3L, scaling = "zscore", initial_lag = NULL, carry_in = NULL,
    precip_transform = "identity", synthetic_fixture = FALSE) {
  shared_inputs_v2_require(requireNamespace("digest", quietly = TRUE), "digest is required")
  origin <- shared_inputs_v2_dates(origin, "origin")
  declared_start <- shared_inputs_v2_dates(history_start, "history_start")
  shared_inputs_v2_require(length(origin) == 1L && length(declared_start) == 1L && declared_start <= origin,
    "Origin and history_start require ordered scalar dates")
  shared_inputs_v2_require(is.logical(synthetic_fixture) && length(synthetic_fixture) == 1L && !is.na(synthetic_fixture),
    "Declare one logical synthetic_fixture flag")
  shared_inputs_v2_require(synthetic_fixture || identical(as.character(declared_start), "1993-01-01"),
    "Non-fixture preparation retains the common 1993-01-01 declared start")
  effective_start <- declared_start
  if (!is.null(diagnostic_start)) {
    effective_start <- shared_inputs_v2_dates(diagnostic_start, "diagnostic_start")
    shared_inputs_v2_require(length(effective_start) == 1L && effective_start >= as.Date("2010-01-01") &&
      effective_start >= declared_start && effective_start <= origin,
      "A real-data diagnostic view starts no earlier than 2010 and no later than its origin")
  }
  required <- c("date", "ppt_mm", "soil_m3_m3", "gauge_cms", "nwm_cms", "glofas_cms",
                "gauge_observed", "nwm_observed", "glofas_observed")
  shared_inputs_v2_require(is.data.frame(history) && !anyDuplicated(names(history)) &&
    all(required %in% names(history)), "History omits normalized physical values or logical observation masks")
  dates <- shared_inputs_v2_dates(history$date, "history dates")
  complete <- identical(as.character(dates), as.character(seq(declared_start, origin, by = "day")))
  diagnostic <- !is.null(diagnostic_start) &&
    identical(as.character(dates), as.character(seq(effective_start, origin, by = "day")))
  shared_inputs_v2_require(complete || diagnostic,
    "History requires the complete declared calendar through T or the explicit 2010-or-later diagnostic calendar")
  history <- history[dates >= effective_start, required, drop = FALSE]
  history$date <- as.character(dates[dates >= effective_start])
  rownames(history) <- NULL
  for (key in c("ppt_mm", "soil_m3_m3")) shared_inputs_v2_require(is.numeric(history[[key]]) &&
    all(is.finite(history[[key]])) && all(history[[key]] >= 0), paste("History requires finite physical weather:", key))
  shared_inputs_v2_require(all(history$soil_m3_m3 <= 1), "Historical soil exceeds one m3/m3")
  sources <- c("gauge", "nwm", "glofas")
  raw <- matrix(NA_real_, nrow(history), 3L, dimnames = list(history$date, sources))
  masks <- matrix(FALSE, nrow(history), 3L, dimnames = dimnames(raw))
  endpoints <- counts <- stats::setNames(vector("list", 3L), sources)
  for (source in sources) {
    value <- history[[paste0(source, "_cms")]]
    mask <- history[[paste0(source, "_observed")]]
    shared_inputs_v2_require(is.logical(mask) && !anyNA(mask), paste(source, "requires an explicit logical observed mask"))
    shared_inputs_v2_require(is.numeric(value) && !any(is.nan(value)) &&
      all(is.finite(value[mask])) && all(value[mask] >= 0) && all(is.na(value[!mask])),
      paste(source, "observed values must be finite/nonnegative; masked values must be NA, without hidden observations"))
    raw[, source] <- value
    masks[, source] <- mask
    endpoints[[source]] <- if (any(mask)) tail(history$date[mask], 1L) else NA_character_
    counts[[source]] <- sum(mask)
  }
  weather <- shared_inputs_v2_weather(weather_members, origin)
  features <- shared_inputs_v2_features(history, weather$physical_means, as.character(origin), recipe,
    antecedent_days = antecedent_days, scaling = scaling, initial_lag = initial_lag,
    carry_in = carry_in, precip_transform = precip_transform, history_start = as.character(effective_start),
    history_end = as.character(origin), horizon = 28L)
  # The digest identifies prepared designs, not a source edition, inference
  # method or statistical role. All nine routes reference this same object.
  feature_identity <- digest::digest(list(X_history = features$X_history, X_future = features$X_future,
    feature_spec = features$feature_spec, history_dates = history$date,
    forecast_dates = weather$physical_means$date), algo = "sha256", serializeVersion = 2L)
  features$feature_identity_sha256 <- feature_identity
  features$feature_identity_encoding <- "R_digest_serialization_version_2_not_cross_language"
  variants <- as.vector(outer(c("N", "AL", "exAL"), c("U-T1", "M-T0", "M-T1"), paste, sep = "-"))
  routes <- stats::setNames(lapply(variants, function(variant) {
    consumed <- if (grepl("-U-T1$", variant)) "gauge" else sources
    c(list(variant = variant, consumed_sources = consumed,
      observation_columns = match(consumed, sources),
      observed_counts = counts[consumed], feature_names = colnames(features$X_history),
      feature_identity_sha256 = feature_identity, direct_feature_identity_sha256 = feature_identity,
      direct_feature_matrix_prepared = TRUE, direct_model_qualified = FALSE,
      required_forecast_direct_retained = TRUE,
      transfer_timing_applied = FALSE,
      required_transfer_policy = if (grepl("-M-T0$", variant))
        "retain_through_T_remove_from_T_plus_1" else "retain_in_history_and_forecast"), shared_inputs_v2_flags())
  }), variants)
  c(list(schema_version = 2L, kind = "source_neutral_shared_input_preparation_v2",
    origin = as.character(origin), information_cutoff_utc = paste0(origin, "T23:59:00Z"),
    declared_history_start = as.character(declared_start), effective_history_start = as.character(effective_start),
    diagnostic_view = !is.null(diagnostic_start), synthetic_fixture = synthetic_fixture,
    calendar = list(state_dates = history$date, forecast_dates = weather$physical_means$date,
      state_endpoint = as.character(origin), last_observed_dates_within_view = endpoints,
      historical_observation_counts = counts),
    physical = list(history = history, weather_daily_members = weather$members,
      forecast_weather_means = weather$physical_means),
    observations = list(raw_cms = raw, log1p_cms = log1p(raw), observed = masks),
    features = features, routes = routes,
    source_contract = list(source_neutral = TRUE, numerical_editions_qualified = FALSE,
      publication_availability_qualified = FALSE, provenance_supplied_by_separate_manifest = TRUE,
      weather_time_contract = weather$time_contract, weather_mean_order = "physical_daily_member_then_all31_mean",
      forecast_weather_conditioning = "deterministic_mean_path", model_drivers_integrated = FALSE),
    boundary = "Prepared arrays and masks only; no likelihood support, source adoption, production method or fitting authorization is inferred"),
    shared_inputs_v2_flags())
}
