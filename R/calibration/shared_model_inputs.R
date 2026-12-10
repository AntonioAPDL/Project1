# Explicit named mapping from normalized arrays to existing model inputs.
# This prepares inputs only. It does not certify sources, fit a model, change
# process controls, read verification, or authorize any production execution.

shared_model_inputs <- function(view, products, variant, direct_settings,
    repo_root = Sys.getenv("CALIBRATION_CODE_ROOT", getwd())) {
  need <- function(ok, message) if (!isTRUE(ok)) stop(message, call. = FALSE)
  need(requireNamespace("digest", quietly = TRUE), "digest is required")
  need(is.list(view) && identical(view$kind, "source_neutral_shared_input_preparation_v2") &&
    identical(view$schema_version, 2L), "Require normalized v2 shared inputs")
  need(is.list(products) && identical(products$kind, "shared_product_forecast_preparation_v2") &&
    identical(products$common, view), "Products must bind exactly the supplied shared view")
  need(is.character(variant) && length(variant) == 1L &&
    variant %in% names(view$routes), "Unknown shared model variant")
  need(identical(view$fit_inputs_ready, FALSE) && identical(view$fitting_authorized, FALSE),
    "This mapping must not relabel preparation as production readiness")
  weather_identity <- NULL
  scalar_weather <- !is.null(view$weather_representation) || !is.null(view$weather_representation_identity_sha256) ||
    !is.null(view$source_contract$weather_representation_identity_sha256) ||
    !is.null(view$physical$weather_daily_summary) ||
    isTRUE(grepl("^gefs_point_daily_mean_control_", view$source_contract$weather_time_contract))
  if (scalar_weather) {
    # A serialized legacy view must still work when only this mapper is
    # sourced. Load the new validator privately only for the scalar route.
    validator_path <- file.path(repo_root, "R/calibration/shared_inputs_v2.R")
    need(file.exists(validator_path), "Scalar weather requires its typed validator in repo_root")
    validator <- new.env(parent = baseenv())
    sys.source(validator_path, envir = validator)
    validator$.shared_inputs_v2_directory <- dirname(normalizePath(validator_path, mustWork = TRUE))
    weather_identity <- validator$shared_inputs_mean_identity_v3(view)
    need(identical(products$weather_representation_identity_sha256, weather_identity) &&
      identical(products$scales$weather_mean_order, view$source_contract$weather_mean_order),
      "Products must preserve the scalar weather representation identity and physical mean order")
  }
  sources <- c("gauge", "nwm", "glofas")
  raw <- view$observations$raw_cms
  transformed <- view$observations$log1p_cms
  mask <- view$observations$observed
  for (x in list(raw, transformed, mask)) need(is.matrix(x) &&
    !is.null(colnames(x)) && !anyDuplicated(colnames(x)) && setequal(colnames(x), sources) &&
    identical(rownames(x), view$calendar$state_dates), "Named source/date matrices required")
  raw <- raw[, sources, drop = FALSE]; transformed <- transformed[, sources, drop = FALSE]
  mask <- mask[, sources, drop = FALSE]
  need(is.logical(mask) && !anyNA(mask), "Observed masks must be explicit logical values")
  need(is.numeric(raw) && !any(is.nan(raw)) && all(is.finite(raw[mask])) &&
    all(raw[mask] >= 0) && all(is.na(raw[!mask])) &&
    is.numeric(transformed) && !any(is.nan(transformed)) &&
    isTRUE(all.equal(transformed, log1p(raw), tolerance = 0)),
    "Physical observations, transformations and masks disagree")
  for (source in sources) need(identical(as.numeric(raw[, source]),
    as.numeric(view$physical$history[[paste0(source, "_cms")]])) &&
    identical(unname(mask[, source]), view$physical$history[[paste0(source, "_observed")]]),
    paste("Physical history and source arrays disagree:", source))
  X <- view$features$X_history; Xf <- view$features$X_future
  dates <- as.Date(view$calendar$state_dates); future <- as.Date(view$calendar$forecast_dates)
  origin <- as.Date(view$origin)
  need(length(dates) >= 2L && identical(as.character(dates), as.character(seq(min(dates), origin, by = "day"))) &&
    identical(as.character(future), as.character(origin + seq_len(28L))), "State and forecast calendars must be complete")
  need(is.matrix(X) && is.matrix(Xf) && is.numeric(X) && is.numeric(Xf) &&
    nrow(X) == length(dates) && nrow(Xf) == 28L &&
    identical(colnames(X), colnames(Xf)) && !anyDuplicated(colnames(X)) &&
    all(is.finite(c(X, Xf))), "Require identical ordered finite historical/future features")
  actual_feature_identity <- digest::digest(list(X_history = X, X_future = Xf,
    feature_spec = view$features$feature_spec, history_dates = view$calendar$state_dates,
    forecast_dates = view$calendar$forecast_dates), algo = "sha256", serializeVersion = 2L)
  need(identical(actual_feature_identity, view$features$feature_identity_sha256) &&
    identical(actual_feature_identity, products$feature_identity_sha256), "Feature identity changed")
  actual_products_identity <- digest::digest(list(origin = products$origin,
    dates = products$forecast_dates, nwm = products$products$nwm$physical_members_cms,
    glofas = products$products$glofas$physical_members_cms), algo = "sha256", serialize = TRUE,
    serializeVersion = 2L)
  need(identical(actual_products_identity, products$physical_array_identity_sha256),
    "Issued product identity changed")
  nwm <- log1p(products$products$nwm$physical_members_cms)
  glofas <- log1p(products$products$glofas$physical_members_cms)
  need(identical(dim(nwm), c(8L, 7L)) && identical(dim(glofas), c(28L, 51L)) &&
    all(is.finite(c(nwm, glofas))) && all(c(nwm, glofas) >= 0), "Invalid product forecast support")
  need(identical(nwm, products$products$nwm$log1p_members_cms) &&
    identical(glofas, products$products$glofas$log1p_members_cms), "Product transformation changed")
  padded <- matrix(NA_real_, 28L, 7L, dimnames = list(as.character(future), colnames(nwm)))
  padded[1:8, ] <- nwm
  need(identical(padded, products$log1p_members_padded$nwm) &&
    identical(glofas, products$log1p_members_padded$glofas), "Product padding differs from structural absence")
  need(is.list(direct_settings) && all(c("enabled", "feature_names", "prior_variance", "discount") %in%
    names(direct_settings)), "Direct settings must declare every numerical control explicitly")
  if (!is.null(direct_settings$univariate_quantile_forecast_rule))
    need(identical(direct_settings$univariate_quantile_forecast_rule, "historical_discount"),
      "The shared route requires recursive historical discount forecast innovations")
  owner <- new.env(parent = baseenv())
  sys.source(file.path(repo_root, "R/unified/covariate_state_spec.R"), envir = owner)
  settings <- owner$covariate_direct_settings(list(direct_regression = direct_settings))
  need(isTRUE(settings$enabled) && all(settings$feature_names %in% colnames(X)),
    "Declare enabled direct coefficients using available named features")
  direct <- c(settings, list(prior_mean = 0, coefficient_scope = "common_gauge_and_product_component",
    forecast_direct_active = TRUE, transfer_input_timing = "current_input_previous_coefficient",
    prior_units = if (variant == "N-U-T1") "conditional_on_common_observation_variance" else "analysis_state_covariance"))
  if (grepl("^(AL|exAL)-U-T1$", variant))
    direct$univariate_quantile_forecast_rule <- "historical_discount"
  multi <- !grepl("-U-T1$", variant)
  legacy_sources <- if (multi) c("gauge", "glofas", "nwm") else "gauge"
  legacy_names <- if (multi) c("USGS", "GloFAS", "NWS3.0") else "USGS"
  Y <- t(transformed[, legacy_sources, drop = FALSE]); rownames(Y) <- legacy_names
  legacy_mask <- t(mask[, legacy_sources, drop = FALSE]); rownames(legacy_mask) <- legacy_names
  means <- rbind(rep(NA_real_, 28L), rowMeans(glofas), c(rowMeans(nwm), rep(NA_real_, 20L)))
  rownames(means) <- c("USGS", "GloFAS", "NWS3.0")
  forecast <- list(nws = as.numeric(rowMeans(nwm)), glofas = as.numeric(rowMeans(glofas)),
    nws_members = padded, glofas_members = glofas, K = 28L, K_overlap = 8L, K_max = 28L,
    K_vec = c(nws = 8L, glofas = 28L), K_cap = 28L, nws_len = 8L, glofas_len = 28L,
    nws_len_raw = 8L, glofas_len_raw = 28L, forecast_dates = future)
  binding <- list(kind = "shared_model_input_binding_v1", variant = variant, origin = view$origin,
    synthetic_fixture = isTRUE(view$synthetic_fixture), history_rows = length(dates),
    information_cutoff_utc = view$information_cutoff_utc,
    feature_identity_sha256 = actual_feature_identity,
    product_identity_sha256 = actual_products_identity,
    observation_identity_sha256 = digest::digest(list(raw = raw, mask = mask), algo = "sha256", serializeVersion = 2L),
    consumed_sources = legacy_sources, legacy_source_names = legacy_names,
    historical_observation_counts = colSums(mask), state_dates = as.character(dates),
    forecast_dates = as.character(future), historical_availability_qualified = FALSE,
    source_editions_qualified = FALSE, production_fitting_authorized = FALSE)
  if (!is.null(weather_identity)) binding$weather_representation_identity_sha256 <- weather_identity
  if (!is.null(view$feature_preflight))
    binding$feature_dependency_identity_sha256 <- view$feature_preflight$dependency_identity_sha256
  direct_history <- X[, settings$feature_names, drop = FALSE]
  direct_future <- Xf[, settings$feature_names, drop = FALSE]
  common <- list(y = as.numeric(transformed[, "gauge"]), X = X, X_hist = X, X_future = Xf,
    retros = list(usgs = as.numeric(transformed[, "gauge"]), nws = as.numeric(transformed[, "nwm"]),
      glofas = as.numeric(transformed[, "glofas"])), T = length(dates),
    dates_hist = dates, cutoff_date = origin, forecast_start_date = origin + 1,
    forecast_dates = future, forecast = forecast, observed_mask = mask,
    X_direct_hist = direct_history, X_direct_future = direct_future, direct_regression = direct,
    input_paths = list(), calibration = list(binding = binding, fitting_authorized = FALSE),
    binding = binding, synthetic_fixture = isTRUE(view$synthetic_fixture))
  frame <- list(Y = Y, X = X, X_f = Xf, TT = nrow(X), J = if (multi) 2L else 0L,
    timestamps = dates, history_dates = dates, forecast_dates = future, forecast_horizon = 28L,
    ensembles = list(glofas, nwm), num_mem = c(51L, 7L), ranges = c(28L, 8L),
    mean_forecast = means, num_ens_glofas = 51L, num_ens_nws = 7L,
    glofas_forecast = data.frame(target_date = future, glofas, check.names = FALSE),
    nws_forecast = data.frame(target_date = future[1:8], nwm, check.names = FALSE),
    run_dates = list(cutoff_date = origin, forecast_start_date = origin + 1),
    cutoff_date_local = origin, specific_date = origin + 1, CFSToCMS_CONVERSION_FACTOR = 0.0283168466,
    San_Lorenzo_Daily_USGS_R = data.frame(Date = dates, timestamp = dates, time = dates, data0 = common$y),
    X_direct_hist = direct_history, X_direct_future = direct_future,
    direct_regression_metadata = direct, observed_mask = legacy_mask,
    shared_input_binding = binding,
    design = list(mode = "synthetic_shared_input_contract_v2", feature_names = colnames(X)))
  common$legacy_frame <- frame
  common
}
