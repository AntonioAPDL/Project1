# Source-neutral, preparation-only input adapter. This file does not call a
# filter, fit a model, select scientific controls or open a source data file.
#
# The separately qualified shared model mapper consumes these normalized
# arrays in bounded fixtures. This preparation module itself certifies no
# source edition, production method, inference result or fitting permission.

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

# Loaded only for the explicit new profile; old member preparation is unchanged.
shared_inputs_feature_preflight_engine <- local({
  owner <- NULL
  function() {
    if (is.null(owner)) {
      shared_inputs_v2_require(!is.null(.shared_inputs_v2_directory),
        "Feature preflight requires the sourced shared-input module")
      owner <<- new.env(parent = baseenv())
      sys.source(file.path(.shared_inputs_v2_directory, "feature_preflight.R"), envir = owner)
    }
    owner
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

.shared_inputs_prepare_core_v2 <- function(history, origin, weather_decoder,
    recipe = "ppt_soil", history_start = "1993-01-01", diagnostic_start = NULL,
    antecedent_days = 3L, scaling = "zscore", initial_lag = NULL, carry_in = NULL,
    precip_transform = "identity", synthetic_fixture = FALSE, feature_preflight = NULL) {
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
  weather <- weather_decoder(origin)
  if (!is.null(feature_preflight)) feature_preflight <-
    shared_inputs_feature_preflight_engine()$shared_feature_preflight_options(
      feature_preflight, recipe, antecedent_days, scaling, initial_lag, precip_transform,
      as.character(declared_start), as.character(effective_start), as.character(origin),
      paste0(origin, "T23:59:00Z"), history, weather$physical_means, carry_in)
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
  out <- c(list(schema_version = 2L, kind = "source_neutral_shared_input_preparation_v2",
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
  if (!is.null(weather$representation)) {
    out$weather_representation <- weather$representation
    out$physical$weather_daily_summary <- weather$summary
    out$weather_representation_identity_sha256 <- digest::digest(
      list(representation = weather$representation, summary = weather$summary),
      algo = "sha256", serializeVersion = 2L)
    out$source_contract$weather_mean_order <- weather$representation$definition$weather_mean_order
    out$source_contract$weather_representation_identity_sha256 <- out$weather_representation_identity_sha256
    out$source_contract$weather_member_paths_available <- FALSE
    out$source_contract$weather_ensemble_spread_available <- FALSE
    out$routes <- lapply(out$routes, function(route) {
      route$weather_representation_identity_sha256 <- out$weather_representation_identity_sha256
      route
    })
  }
  if (!is.null(feature_preflight)) {
    out$feature_preflight <- shared_inputs_feature_preflight_engine()$shared_feature_preflight_bind(
      out, feature_preflight, carry_in)
    identity <- out$feature_preflight$dependency_identity_sha256
    out$source_contract$feature_preflight_required <- TRUE
    out$source_contract$feature_dependency_identity_sha256 <- identity
    out$routes <- lapply(out$routes, function(route) {
      route$feature_dependency_identity_sha256 <- identity
      route
    })
  }
  out
}

# Preserve the original public signature and normalized legacy output exactly.
shared_inputs_prepare_v2 <- function(history, weather_members, origin,
    recipe = "ppt_soil", history_start = "1993-01-01", diagnostic_start = NULL,
    antecedent_days = 3L, scaling = "zscore", initial_lag = NULL, carry_in = NULL,
    precip_transform = "identity", synthetic_fixture = FALSE) {
  .shared_inputs_prepare_core_v2(history, origin,
    weather_decoder = function(origin) shared_inputs_v2_weather(weather_members, origin),
    recipe = recipe, history_start = history_start, diagnostic_start = diagnostic_start,
    antecedent_days = antecedent_days, scaling = scaling, initial_lag = initial_lag,
    carry_in = carry_in, precip_transform = precip_transform, synthetic_fixture = synthetic_fixture)
}

shared_mean_weather_v3_specification <- function() list(
  schema_version = 1L, kind = "gefs_mean_control_daily_physical_summary_v1",
  time_contract = "gefs_point_daily_mean_control_v1_prior_day00_study_origin_utc_common_6h",
  definition = list(kind = "provider_mean30_plus_control_physical_daily",
    formula = "(30*provider_perturbed_mean+control)/31", provider_mean_perturbed_count = 30L,
    control_included = TRUE, nominal_combined_count = 31L,
    weather_mean_order = "physical_mean30_plus_control_then_daily_operator"),
  precision_kind = "conditional_numerical_discrepancy_not_forecast_uncertainty",
  bound_reference = "decoded_individual31_physical_mean_under_declared_assumptions",
  daily_columns = c("study_origin", "weather_issue_date", "weather_cycle_hour_utc", "target_date",
    "forecast_day", "precip_mm", "soil_m3_m3", "interval_start_utc", "interval_end_utc",
    "native_precip_intervals", "native_soil_samples", "first_native_endpoint_hours",
    "last_native_endpoint_hours", "soil_daily_statistic", "time_contract",
    "precip_numerical_bound_mm", "soil_numerical_bound_m3_m3"),
  native_columns = c("target_date", "lead_hours", "variable", "role", "native_perturbed_count", "message_sha256"))

shared_inputs_mean_weather_v3 <- function(weather_summary, origin) {
  spec <- shared_mean_weather_v3_specification()
  need <- shared_inputs_v2_require
  origin <- shared_inputs_v2_dates(origin, "origin")
  need(length(origin) == 1L, "Mean weather requires one origin")
  hash <- function(x) is.character(x) && length(x) > 0L && !anyNA(x) &&
    all(grepl("^[0-9a-f]{64}$", x))
  scalar_hash <- function(x) hash(x) && length(x) == 1L
  exact_names <- function(x, wanted) is.list(x) && !anyDuplicated(names(x)) && setequal(names(x), wanted)
  need(exact_names(weather_summary, c("schema_version", "kind", "definition", "precision", "provenance", "days")),
    "Mean weather requires the explicit typed summary, not member rows or readiness claims")
  need(identical(weather_summary$schema_version, 1L) && identical(weather_summary$kind, spec$kind),
    "Unsupported mean-weather summary schema or kind")
  definition <- weather_summary$definition
  need(exact_names(definition, names(spec$definition)) && isTRUE(definition$control_included) &&
    isTRUE(all.equal(definition[names(spec$definition)], spec$definition, tolerance = 0, check.attributes = FALSE)),
    "Mean weather requires the explicit 30-perturbation mean plus control definition")
  precision <- weather_summary$precision
  need(exact_names(precision, c("kind", "bound_reference", "rule_sha256", "assumptions")) &&
    identical(precision$kind, spec$precision_kind) && identical(precision$bound_reference, spec$bound_reference) &&
    scalar_hash(precision$rule_sha256) && is.character(precision$assumptions) &&
    length(precision$assumptions) > 0L && !anyNA(precision$assumptions) && all(nzchar(precision$assumptions)),
    "Mean weather requires conditional numerical bounds and their rule/assumptions, not predictive uncertainty")
  precision <- precision[c("kind", "bound_reference", "rule_sha256", "assumptions")]
  provenance <- weather_summary$provenance
  need(exact_names(provenance, c("source_inventory_sha256", "native_qualification_sha256", "fixed_point_sha256", "native_fields")) &&
    all(vapply(provenance[c("source_inventory_sha256", "native_qualification_sha256", "fixed_point_sha256")], scalar_hash, TRUE)),
    "Mean weather requires inventory, native-qualification and fixed-point evidence identities")
  rows <- weather_summary$days
  need(is.data.frame(rows) && !anyDuplicated(names(rows)) && setequal(names(rows), spec$daily_columns) && nrow(rows) == 28L,
    "Mean weather requires exactly 28 explicitly typed daily rows")
  rows <- rows[, spec$daily_columns, drop = FALSE]
  integers <- c("weather_cycle_hour_utc", "forecast_day", "native_precip_intervals", "native_soil_samples",
    "first_native_endpoint_hours", "last_native_endpoint_hours")
  numbers <- c("precip_mm", "soil_m3_m3", "precip_numerical_bound_mm", "soil_numerical_bound_m3_m3")
  for (key in integers) need(is.numeric(rows[[key]]) && all(is.finite(rows[[key]])) &&
    all(rows[[key]] == floor(rows[[key]])), paste("Mean weather requires finite integer", key))
  for (key in numbers) need(is.numeric(rows[[key]]) && all(is.finite(rows[[key]])) &&
    all(rows[[key]] >= 0), paste("Mean weather requires finite nonnegative", key))
  for (key in setdiff(spec$daily_columns, c(integers, numbers))) need(is.character(rows[[key]]) &&
    !anyNA(rows[[key]]), paste("Mean weather requires explicit", key))
  need(setequal(rows$forecast_day, 1:28) && !anyDuplicated(rows$forecast_day), "Mean weather has missing or duplicate forecast days")
  target <- as.character(origin + rows$forecast_day)
  need(all(rows$study_origin == as.character(origin)) && all(rows$weather_issue_date == as.character(origin-1)) &&
    all(rows$weather_cycle_hour_utc == 0) && all(rows$target_date == target) &&
    all(rows$time_contract == spec$time_contract), "Mean weather origin, previous-day cycle, target or contract differs")
  need(all(rows$interval_start_utc == paste0(target, "T00:00:00Z")) &&
    all(rows$interval_end_utc == paste0(as.character(origin+rows$forecast_day+1), "T00:00:00Z")) &&
    all(rows$native_precip_intervals == 4) && all(rows$native_soil_samples == 4) &&
    all(rows$first_native_endpoint_hours == 24*(rows$forecast_day+1)+6) &&
    all(rows$last_native_endpoint_hours == 24*(rows$forecast_day+2)) &&
    all(rows$soil_daily_statistic == "six_hour_right_endpoint_mean") && all(rows$soil_m3_m3 <= 1),
    "Mean weather UTC intervals, native endpoints, soil bounds or daily operators differ")
  rows <- rows[order(rows$forecast_day), , drop = FALSE]; rownames(rows) <- NULL
  fields <- provenance$native_fields
  need(is.data.frame(fields) && !anyDuplicated(names(fields)) && setequal(names(fields), spec$native_columns) &&
    nrow(fields) == 448L, "Mean weather requires 448 distinct typed mean/control native references")
  fields <- fields[, spec$native_columns, drop = FALSE]
  for (key in c("lead_hours", "native_perturbed_count")) need(is.numeric(fields[[key]]) &&
    all(is.finite(fields[[key]])) && all(fields[[key]] == floor(fields[[key]])),
    paste("Mean native evidence requires finite integer", key))
  need(all(vapply(fields[c("target_date", "variable", "role", "message_sha256")], function(x)
    is.character(x) && !anyNA(x), TRUE)) && hash(fields$message_sha256) &&
    !anyDuplicated(fields$message_sha256) && all(fields$native_perturbed_count == 30),
    "Mean native evidence requires unique message hashes and count 30")
  expected <- expand.grid(day = 1:28, endpoint = 1:4, variable = c("SOILW", "APCP"),
    role = c("provider_perturbed_mean", "control"), stringsAsFactors = FALSE)
  expected$target_date <- as.character(origin + expected$day)
  expected$lead_hours <- 24*(expected$day+1)+6*expected$endpoint
  key <- function(x) paste(x$target_date, x$lead_hours, x$variable, x$role, sep = "|")
  need(!anyDuplicated(key(fields)) && setequal(key(fields), key(expected)),
    "Mean native evidence has missing, duplicate or wrong role/variable/endpoint identities")
  fields <- fields[order(fields$target_date, fields$lead_hours,
    match(fields$variable, c("SOILW", "APCP")), match(fields$role, c("provider_perturbed_mean", "control"))), , drop = FALSE]
  rownames(fields) <- NULL
  provenance <- provenance[c("source_inventory_sha256", "native_qualification_sha256", "fixed_point_sha256", "native_fields")]
  provenance$native_fields <- fields
  representation <- list(schema_version = 1L, kind = "gefs_scalar_mean_control_representation_v1",
    definition = spec$definition, precision = precision, provenance = provenance,
    member_paths_available = FALSE, ensemble_spread_available = FALSE,
    actual_all30_participation_proven = FALSE, source_adopted = FALSE)
  list(members = NULL, physical_means = data.frame(date = rows$target_date,
    ppt_mm = rows$precip_mm, soil_m3_m3 = rows$soil_m3_m3), time_contract = spec$time_contract,
    summary = rows, representation = representation)
}

shared_inputs_prepare_mean_v3 <- function(history, weather_summary, origin,
    recipe = "ppt_soil", history_start = "1993-01-01", diagnostic_start = NULL,
    antecedent_days = 3L, scaling = "zscore", initial_lag = NULL, carry_in = NULL,
    precip_transform = "identity", synthetic_fixture = FALSE, feature_preflight = NULL) {
  .shared_inputs_prepare_core_v2(history, origin,
    weather_decoder = function(origin) shared_inputs_mean_weather_v3(weather_summary, origin),
    recipe = recipe, history_start = history_start, diagnostic_start = diagnostic_start,
    antecedent_days = antecedent_days, scaling = scaling, initial_lag = initial_lag,
    carry_in = carry_in, precip_transform = precip_transform, synthetic_fixture = synthetic_fixture,
    feature_preflight = feature_preflight)
}

shared_inputs_mean_identity_v3 <- function(prepared) {
  need <- shared_inputs_v2_require
  spec <- shared_mean_weather_v3_specification()
  if (is.null(prepared$weather_representation)) {
    need(is.null(prepared$weather_representation_identity_sha256) &&
      is.null(prepared$source_contract$weather_representation_identity_sha256) &&
      is.null(prepared$physical$weather_daily_summary) &&
      !identical(prepared$source_contract$weather_time_contract, spec$time_contract),
      "Incomplete scalar weather representation cannot masquerade as the member route")
    return(NULL)
  }
  rep <- prepared$weather_representation
  summary <- prepared$physical$weather_daily_summary
  need(is.list(rep) && identical(rep$kind, "gefs_scalar_mean_control_representation_v1") &&
    identical(rep$member_paths_available, FALSE) && identical(rep$ensemble_spread_available, FALSE) &&
    identical(rep$actual_all30_participation_proven, FALSE) && identical(rep$source_adopted, FALSE),
    "Scalar weather must retain its explicit lost capabilities and unqualified source status")
  replay <- shared_inputs_mean_weather_v3(list(schema_version = 1L, kind = spec$kind,
    definition = rep$definition, precision = rep$precision, provenance = rep$provenance,
    days = summary), prepared$origin)
  need(identical(replay$representation, rep) && identical(replay$summary, summary),
    "Scalar weather submitted structure is not canonical")
  actual <- digest::digest(list(representation = rep, summary = summary), algo = "sha256", serializeVersion = 2L)
  need(identical(actual, prepared$weather_representation_identity_sha256) &&
    identical(actual, prepared$source_contract$weather_representation_identity_sha256),
    "Scalar weather representation/provenance identity changed")
  need(is.null(prepared$physical$weather_daily_members) &&
    identical(prepared$source_contract$weather_member_paths_available, FALSE) &&
    identical(prepared$source_contract$weather_ensemble_spread_available, FALSE) &&
    identical(prepared$source_contract$numerical_editions_qualified, FALSE) &&
    identical(prepared$source_contract$publication_availability_qualified, FALSE) &&
    identical(prepared$source_contract$model_drivers_integrated, FALSE) &&
    identical(prepared$source_contract$weather_time_contract, spec$time_contract) &&
    identical(prepared$source_contract$weather_mean_order, spec$definition$weather_mean_order) &&
    identical(prepared$physical$forecast_weather_means, data.frame(date = summary$target_date,
      ppt_mm = summary$precip_mm, soil_m3_m3 = summary$soil_m3_m3)),
    "Scalar weather physical means, time contract or member capabilities disagree")
  if (!is.null(prepared$feature_preflight) ||
      !is.null(prepared$source_contract$feature_preflight_required) ||
      !is.null(prepared$source_contract$feature_dependency_identity_sha256))
    shared_inputs_feature_preflight_engine()$shared_feature_preflight_validate(prepared)
  actual
}
