# Opt-in preparation checks for the existing weather feature families.
# Identities describe supplied inputs; they do not establish source eligibility.
shared_feature_preflight_profile_id <- "existing_weather_feature_preflight_v1"

shared_feature_preflight_need <- function(ok, message) {
  if (!isTRUE(ok)) stop(message, call. = FALSE)
}
shared_feature_preflight_hash <- function(value) digest::digest(value, algo = "sha256", serializeVersion = 2L)

shared_feature_preflight_options <- function(profile, recipe, antecedent_days, scaling,
    initial_lag, precip_transform, history_start, effective_start, origin,
    information_cutoff_utc, history, forecast, carry_in) {
  need <- shared_feature_preflight_need
  hash <- function(x) is.character(x) && length(x) == 1L && !is.na(x) && grepl("^[0-9a-f]{64}$", x)
  need(is.list(profile) && identical(profile$profile_id, shared_feature_preflight_profile_id),
    "Unknown feature preparation preflight profile")
  need(requireNamespace("jsonlite", quietly = TRUE) && requireNamespace("digest", quietly = TRUE),
    "Feature preflight requires jsonlite and digest")
  link <- profile$envelope
  need(is.list(link) && is.character(link$path) && length(link$path) == 1L &&
    file.exists(link$path) && hash(link$sha256), "Feature preflight requires an explicit envelope file identity")
  need(identical(digest::digest(file = link$path, algo = "sha256"), link$sha256),
    "Feature envelope file identity changed")
  envelope <- jsonlite::read_json(link$path, simplifyVector = TRUE)
  interaction_extension <- identical(envelope$schema_version, 2L) &&
    identical(envelope$envelope_id, "weather_recipes_with_interaction_only_v2")
  expected_recipes <- if (interaction_extension)
    c("ppt_soil", "ppt_soil_antecedent", "ppt_soil_interaction", "ppt_soil_antecedent_interaction") else
    c("ppt_soil", "ppt_soil_antecedent", "ppt_soil_antecedent_interaction")
  need(identical(envelope$kind, "weather_feature_preparation_envelope") &&
    (interaction_extension || (identical(envelope$schema_version, 1L) &&
      identical(envelope$envelope_id, "existing_weather_recipes_preceding_1_to_28_days_v1"))) &&
    identical(envelope$status, "preparation_scope_only") &&
    identical(envelope$history_start, "1993-01-01") &&
    identical(envelope$recipes, expected_recipes) &&
    identical(envelope$precipitation_transformations, c("identity", "log1p")) &&
    identical(envelope$soil_transformation, "identity") &&
    identical(envelope$scaling_methods, c("none", "sd", "zscore")) &&
    identical(envelope$antecedent_days_minimum, 1L) && identical(envelope$antecedent_days_maximum, 28L) &&
    identical(envelope$antecedent_timing, "preceding_days_excluding_current") &&
    identical(envelope$antecedent_operator, "physical_precipitation_mean_then_declared_transformation") &&
    identical(envelope$interaction_operator, "transformed_current_precipitation_times_current_physical_soil") &&
    identical(envelope$initial_feature_policy, "carry_in") &&
    identical(envelope$maximum_precipitation_carry_in_days, 28L) &&
    identical(envelope$maximum_precipitation_carry_in_start, "1992-12-04") &&
    identical(envelope$maximum_precipitation_carry_in_end, "1992-12-31") &&
    identical(envelope$soil_carry_in_required_by_existing_recipes, FALSE) &&
    identical(envelope$independent_lagged_regressor_columns_supported, FALSE) &&
    identical(envelope$source_adopted, FALSE) && identical(envelope$fitting_authorized, FALSE) &&
    all(vapply(envelope[c("selected_scientific_recipe", "selected_scientific_antecedent_days",
      "selected_scientific_transformation", "selected_scientific_scaling")], is.null, TRUE)),
    "Unsupported or widened feature dependency envelope")
  need(identical(as.character(history_start), envelope$history_start),
    "Feature preflight retains the common declared 1993 history start")
  scalar_member <- function(value, choices) is.character(value) && length(value) == 1L &&
    !is.na(value) && value %in% choices
  need(scalar_member(recipe, envelope$recipes), "Feature recipe lies outside the preparation envelope")
  need(scalar_member(scaling, envelope$scaling_methods), "Feature scaling lies outside the preparation envelope")
  need(scalar_member(precip_transform, envelope$precipitation_transformations),
    "Precipitation transformation lies outside the preparation envelope")
  need(is.numeric(antecedent_days) && length(antecedent_days) == 1L && is.finite(antecedent_days) &&
    antecedent_days == as.integer(antecedent_days) && antecedent_days >= 1 && antecedent_days <= 28,
    "Antecedent window must be an integer from 1 through 28")
  has_antecedent <- recipe %in% c("ppt_soil_antecedent", "ppt_soil_antecedent_interaction")
  if (has_antecedent) {
    need(identical(initial_lag, "carry_in"), "This preparation profile requires physical carry-in, without zero initialization")
    wanted <- as.character(seq(as.Date(effective_start) - as.integer(antecedent_days),
      as.Date(effective_start) - 1, by = "day"))
    need(is.data.frame(carry_in) && all(c("date", "ppt_mm") %in% names(carry_in)) &&
      identical(as.character(carry_in$date), wanted) && is.numeric(carry_in$ppt_mm) &&
      all(is.finite(carry_in$ppt_mm)) && all(carry_in$ppt_mm >= 0),
      "Carry-in must supply exactly A preceding physical precipitation days, excluding the current day")
    need(hash(profile$carry_in_source_identity_sha256) && is.logical(profile$carry_in_eligible) &&
      length(profile$carry_in_eligible) == length(wanted) && !anyNA(profile$carry_in_eligible),
      "Carry-in requires its source identity and explicit eligibility mask")
  } else {
    need(is.null(carry_in) && is.null(profile$carry_in_source_identity_sha256) &&
      is.null(profile$carry_in_eligible) && is.null(initial_lag),
      "The contemporaneous-only recipe has no carry-in dependency or initial-lag setting")
  }
  sources <- c("history_precipitation", "history_soil", "forecast_weather", "response_history")
  need(is.list(profile$physical_source_identities) &&
    setequal(names(profile$physical_source_identities), sources) &&
    !anyDuplicated(names(profile$physical_source_identities)) &&
    all(vapply(profile$physical_source_identities, hash, TRUE)),
    "Feature preflight requires named physical source identities")
  view <- profile$origin_information_view
  need(is.list(view) && identical(view$origin, as.character(origin)) &&
    identical(view$information_cutoff_utc, information_cutoff_utc) && hash(view$identity_sha256),
    "Origin information view does not match the requested origin and cutoff")
  masks <- profile$source_eligibility_masks
  mask_names <- c("history_precipitation", "history_soil", "forecast_precipitation", "forecast_soil")
  need(is.list(masks) && setequal(names(masks), mask_names) && !anyDuplicated(names(masks)),
    "Declare all historical and forecast source eligibility masks")
  for (key in mask_names) need(is.logical(masks[[key]]) && !anyNA(masks[[key]]) &&
    length(masks[[key]]) == if (grepl("^history", key)) nrow(history) else nrow(forecast),
    paste("Source eligibility mask has the wrong calendar:", key))
  expected <- profile$expected_dependency_identity_sha256
  need(is.null(expected) || hash(expected), "Invalid expected feature dependency identity")
  list(profile_id = shared_feature_preflight_profile_id,
    envelope = list(path = normalizePath(link$path), sha256 = link$sha256),
    physical_source_identities = profile$physical_source_identities[sources],
    origin_information_view = view[c("origin", "information_cutoff_utc", "identity_sha256")],
    source_eligibility_masks = masks[mask_names],
    carry_in_source_identity_sha256 = if (has_antecedent) profile$carry_in_source_identity_sha256 else NULL,
    carry_in_eligible = if (has_antecedent) profile$carry_in_eligible else NULL,
    expected_dependency_identity_sha256 = expected)
}

shared_feature_preflight_bind <- function(prepared, profile, carry_in) {
  need <- shared_feature_preflight_need
  spec <- prepared$features$feature_spec
  canonical <- shared_feature_preflight_options(profile, spec$recipe, spec$antecedent_days,
    spec$scaling, spec$initial_lag, spec$precipitation_transform, prepared$declared_history_start,
    prepared$effective_history_start, prepared$origin, prepared$information_cutoff_utc,
    prepared$physical$history, prepared$physical$forecast_weather_means, carry_in)
  dependency <- list(profile_id = canonical$profile_id, envelope_sha256 = canonical$envelope$sha256,
    physical_source_identities = canonical$physical_source_identities,
    origin_information_view = canonical$origin_information_view,
    source_eligibility_masks = canonical$source_eligibility_masks,
    response_observed = prepared$observations$observed,
    response_physical = prepared$observations$raw_cms,
    history_physical = prepared$physical$history[, c("date", "ppt_mm", "soil_m3_m3")],
    forecast_physical = prepared$physical$forecast_weather_means,
    weather_representation_identity_sha256 = prepared$weather_representation_identity_sha256,
    declared_history_start = prepared$declared_history_start,
    effective_history_start = prepared$effective_history_start,
    historical_training_endpoint = prepared$calendar$state_endpoint,
    state_dates = prepared$calendar$state_dates, forecast_dates = prepared$calendar$forecast_dates,
    carry_in_source_identity_sha256 = canonical$carry_in_source_identity_sha256,
    carry_in_eligible = canonical$carry_in_eligible,
    carry_in = if (is.null(carry_in)) NULL else carry_in[, c("date", "ppt_mm")],
    feature_specification = spec, feature_identity_sha256 = prepared$features$feature_identity_sha256)
  actual <- shared_feature_preflight_hash(dependency)
  need(is.null(canonical$expected_dependency_identity_sha256) ||
    identical(actual, canonical$expected_dependency_identity_sha256),
    "Derived feature dependency identity differs from this source, origin view, masks or specification")
  canonical$expected_dependency_identity_sha256 <- NULL
  list(schema_version = 1L, kind = "weather_feature_preparation_preflight_v1", profile = canonical,
    carry_in = dependency$carry_in, dependency = dependency, dependency_identity_sha256 = actual,
    source_eligibility_inferred = FALSE, fitting_authorized = FALSE)
}

shared_feature_preflight_validate <- function(prepared) {
  need <- shared_feature_preflight_need
  receipt <- prepared$feature_preflight
  if (is.null(receipt)) {
    need(is.null(prepared$source_contract$feature_preflight_required) &&
      is.null(prepared$source_contract$feature_dependency_identity_sha256),
      "Required feature preflight receipt is missing")
    return(NULL)
  }
  need(is.list(receipt) && identical(receipt$kind, "weather_feature_preparation_preflight_v1") &&
    identical(receipt$schema_version, 1L) && identical(receipt$source_eligibility_inferred, FALSE) &&
    identical(receipt$fitting_authorized, FALSE) && isTRUE(prepared$source_contract$feature_preflight_required),
    "Invalid feature preflight receipt or qualification claim")
  replay <- shared_feature_preflight_bind(prepared, receipt$profile, receipt$carry_in)
  need(identical(receipt, replay) &&
    identical(prepared$source_contract$feature_dependency_identity_sha256, replay$dependency_identity_sha256) &&
    all(vapply(prepared$routes, function(route)
      identical(route$feature_dependency_identity_sha256, replay$dependency_identity_sha256), TRUE)),
    "Prepared feature dependency identity changed")
  replay$dependency_identity_sha256
}
