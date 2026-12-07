# Input-only adapter shared by AL/exAL U-T1, M-T0 and M-T1. It does not fit,
# initialize variational factors, change supports or grant production eligibility.

calibration_quantile_load_inputs <- function(spec_path, variant, scale_contract = NULL,
    expected_spec_sha256 = NULL) {
  route <- calibration_variant_parts(variant)
  if (!route$family %in% c("AL", "exAL")) calibration_input_error("Quantile adapter requires AL/exAL")
  if (!is.null(scale_contract) && !identical(scale_contract$analysis_scale_fit_internal, "log1p_cms"))
    calibration_input_error("Issued quantile input adapter is qualified only for the explicit log1p_cms contract")
  active_scale <- Sys.getenv("UNIFIED_ANALYSIS_SCALE_FIT_INTERNAL", "")
  if (nzchar(active_scale) && !identical(active_scale, "log1p_cms"))
    calibration_input_error("Active quantile scale differs from the qualified issued-input contract")
  prefix <- if (route$multivariate) "DISC_W" else "UNIV"
  selected <- calibration_gaussian_read_spec(spec_path, expected_spec_sha256)
  for (suffix in c("CUTOFF_DATE", "FORECAST_START_DATE")) {
    active <- Sys.getenv(paste0(prefix, "_", suffix), "")
    expected <- if (suffix == "CUTOFF_DATE") selected$spec$origin else as.character(as.Date(selected$spec$origin) + 1)
    if (nzchar(active) && !identical(active, expected)) calibration_input_error("Active quantile cutoff/forecast-date mismatch")
  }
  prepared <- calibration_issued_load_inputs(spec_path, variant, 28L, expected_spec_sha256)
  H <- prepared$dates_hist; F <- prepared$forecast_dates
  X <- if (route$multivariate) prepared$X else prepared$X_hist
  history <- if (route$multivariate) prepared$retros else list(usgs = prepared$y)
  Y <- do.call(rbind, history[if (route$multivariate) c("usgs", "glofas", "nws") else "usgs"])
  rownames(Y) <- if (route$multivariate) c("USGS", "GloFAS", "NWS3.0") else "USGS"
  glofas <- prepared$forecast$glofas_members
  nws <- prepared$forecast$nws_members[1:8, , drop = FALSE]
  ensembles <- list(glofas, nws)
  mean_forecast <- rbind(rep(NA_real_, 28L), rowMeans(glofas), c(rowMeans(nws), rep(NA_real_, 20L)))
  historical_gauge <- data.frame(Date = H, timestamp = H, time = H, data0 = prepared$y)
  # No empty PCA or invented climate columns are supplied. Unused old readers
  # must be bypassed by the opt-in branch, rather than satisfied with fake files.
  frame <- list(Y = Y, X = X, X_f = prepared$X_future, TT = nrow(X),
    J = if (route$multivariate) 2L else 0L, timestamps = H,
    history_dates = H, forecast_dates = F, forecast_horizon = 28L,
    ensembles = ensembles, num_mem = c(51L, 7L), ranges = c(28L, 8L), mean_forecast = mean_forecast,
    num_ens_glofas = 51L, num_ens_nws = 7L,
    glofas_forecast = data.frame(target_date = F, glofas, check.names = FALSE),
    nws_forecast = data.frame(target_date = F[1:8], nws, check.names = FALSE),
    run_dates = list(cutoff_date = prepared$cutoff_date, forecast_start_date = prepared$forecast_start_date),
    cutoff_date_local = prepared$cutoff_date, specific_date = prepared$forecast_start_date,
    CFSToCMS_CONVERSION_FACTOR = 0.0283168466, San_Lorenzo_Daily_USGS_R = historical_gauge,
    design = list(mode = "strict_issued_forecast_contract", feature_names = colnames(X)))
  if (!is.null(prepared$direct_regression)) {
    frame$X_direct_hist <- prepared$X_direct_hist
    frame$X_direct_future <- prepared$X_direct_future
    frame$direct_regression_metadata <- prepared$direct_regression
  }
  list(legacy_frame = frame, calibration = prepared$calibration,
    input_preparation_qualified = TRUE, production_fit_qualified = FALSE,
    preserved_guard = "existing_quantile_factor_synthetic_only_guard_not_modified")
}

calibration_quantile_load_opt_in <- function(spec_path, variant, scale_contract = NULL) {
  root <- Sys.getenv("CALIBRATION_CODE_ROOT", getwd())
  isolated <- new.env(parent = baseenv())
  for (name in c("input_contract.R", "gaussian_inputs.R", "quantile_inputs.R"))
    sys.source(file.path(root, "R", "calibration", name), envir = isolated)
  hash <- Sys.getenv("CALIBRATION_INPUT_SPEC_SHA256", "")
  isolated$calibration_quantile_load_inputs(spec_path, variant, scale_contract,
    expected_spec_sha256 = if (nzchar(hash)) hash else NULL)
}
