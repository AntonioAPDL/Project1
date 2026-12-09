# Preparation boundary for the issued hydrological ensembles. Source
# shared_inputs_v2.R first. This operates on explicit physical frames only:
# no source edition, publication time, independence weight or inference method
# is inferred from a table's dimensions.

shared_product_members_v2 <- function(frame, origin, source) {
  shared_inputs_v2_require(source %in% c("nwm", "glofas"), "Unknown hydrological product")
  horizon <- if (source == "nwm") 8L else 28L
  members <- if (source == "nwm") sprintf("member_%02d", 1:7) else sprintf("member_%02d", 0:50)
  shared_inputs_v2_require(is.data.frame(frame) && !anyDuplicated(names(frame)) &&
    setequal(names(frame), c("target_date", members)),
    paste(source, "requires only target_date and its exact issued-member columns"))
  dates <- shared_inputs_v2_dates(frame$target_date, paste(source, "target dates"))
  shared_inputs_v2_require(identical(as.character(dates), as.character(origin + seq_len(horizon))),
    paste(source, "issued members require their exact ordered target calendar"))
  shared_inputs_v2_require(all(vapply(frame[members], is.numeric, logical(1))),
    paste(source, "members must be numeric physical discharge"))
  raw <- as.matrix(frame[members])
  shared_inputs_v2_require(all(is.finite(raw)) && all(raw >= 0),
    paste(source, "issued members must be finite nonnegative discharge"))
  raw <- unname(raw)
  dimnames(raw) <- list(as.character(dates), members)
  transformed <- log1p(raw)
  list(source = source, horizon = horizon, member_names = members,
    physical_members_cms = raw, log1p_members_cms = transformed,
    physical_member_mean_cms = rowMeans(raw),
    log1p_member_mean = rowMeans(transformed),
    observation_count_per_target = rep.int(ncol(raw), horizon),
    quantities_are_issued_members = TRUE,
    conditional_independence_or_likelihood_weight_selected = FALSE)
}

shared_inputs_attach_products_v2 <- function(prepared, nwm_members, glofas_members) {
  shared_inputs_v2_require(is.list(prepared) &&
    identical(prepared$kind, "source_neutral_shared_input_preparation_v2") &&
    identical(prepared$schema_version, 2L) && isTRUE(prepared$preparation_only) &&
    identical(prepared$fit_inputs_ready, FALSE) &&
    identical(prepared$fitting_authorized, FALSE) &&
    identical(prepared$likelihood_mask_support_qualified, FALSE),
    "Require an explicitly unqualified v2 shared preparation object")
  weather_identity <- shared_inputs_mean_identity_v3(prepared)
  origin <- shared_inputs_v2_dates(prepared$origin, "origin")
  shared_inputs_v2_require(length(origin) == 1L, "Require one preparation origin")
  days <- as.character(origin + seq_len(28L))
  shared_inputs_v2_require(identical(prepared$calendar$forecast_dates, days),
    "Shared forecast calendar differs from the origin")
  nwm <- shared_product_members_v2(nwm_members, origin, "nwm")
  glofas <- shared_product_members_v2(glofas_members, origin, "glofas")
  # Padding records structural absence only. It introduces no likelihood row
  # and does not fabricate the unissued NWM targets after day eight.
  padded_nwm <- matrix(NA_real_, 28L, 7L,
    dimnames = list(days, nwm$member_names))
  padded_nwm[seq_len(8L), ] <- nwm$log1p_members_cms
  channel_means <- matrix(NA_real_, 28L, 3L,
    dimnames = list(days, c("gauge", "nwm", "glofas")))
  channel_means[seq_len(8L), "nwm"] <- nwm$log1p_member_mean
  channel_means[, "glofas"] <- glofas$log1p_member_mean
  routes <- lapply(prepared$routes, function(route) {
    route$issued_product_sources <- if (grepl("-U-T1$", route$variant)) character() else c("nwm", "glofas")
    route$product_forecast_arrays_prepared <- TRUE
    route$product_forecast_likelihood_qualified <- FALSE
    route
  })
  result <- list(schema_version = 2L,
    kind = "shared_product_forecast_preparation_v2", origin = as.character(origin),
    common = prepared, forecast_dates = days,
    products = list(nwm = nwm, glofas = glofas),
    log1p_members_padded = list(nwm = padded_nwm, glofas = glofas$log1p_members_cms),
    log1p_channel_member_means = channel_means,
    product_available = is.finite(channel_means),
    routes = routes,
    feature_identity_sha256 = prepared$features$feature_identity_sha256,
    scales = list(physical = "cms", model = "log1p_cms",
      discharge_mean_order = "log1p_each_issued_member_then_arithmetic_mean",
      weather_mean_order = "physical_daily_member_then_all31_mean"),
    scientific_qualification = list(source_editions = FALSE, historical_availability = FALSE,
      source_version_matching = FALSE, source_intervals = FALSE,
      likelihood_independence_or_weights = FALSE, actual_driver_integration = FALSE),
    boundary = "Common input arrays only; source qualification, likelihood choices and actual model consumption remain separate")
  result$physical_array_identity_sha256 <- digest::digest(list(origin = result$origin,
    dates = days, nwm = nwm$physical_members_cms, glofas = glofas$physical_members_cms),
    algo = "sha256", serialize = TRUE, serializeVersion = 2L)
  if (!is.null(weather_identity)) {
    result$weather_representation_identity_sha256 <- weather_identity
    result$scales$weather_mean_order <- prepared$source_contract$weather_mean_order
  }
  c(result, shared_inputs_v2_flags())
}
