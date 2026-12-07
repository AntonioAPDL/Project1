# Forecast-only adapters. These call existing prediction/synthesis functions;
# they never fit, update factors, refresh a coordinate, or load a saved fit.

calibration_models <- function() {
  as.vector(outer(c("N", "AL", "exAL"), c("U-T1", "M-T0", "M-T1"), paste, sep = "-"))
}

# Keep the small mathematical specification with forecasts, without carrying
# historical loading cubes or sampled state paths into routine compact records.
calibration_model_specification <- function(x) {
  if (is.null(x)) return(NULL)
  if (!is.list(x)) stop("Model specification must be an explicit list.")
  if (is.list(x$model_specification)) x <- x$model_specification
  else if (is.list(x$covariate_state)) x <- x$covariate_state
  else if (is.list(x$direct_regression_metadata)) x <- x$direct_regression_metadata
  if (!identical(x$specification_id, "direct_transfer_v1"))
    stop("Unknown direct-regression model specification.")
  if (!is.null(x$constituents)) {
    probabilities <- as.numeric(x$probabilities)
    if (!is.list(x$constituents) || length(x$constituents) < 2L ||
        length(probabilities) != length(x$constituents) || any(!is.finite(probabilities)) ||
        any(probabilities <= 0 | probabilities >= 1) || is.unsorted(probabilities, strictly = TRUE))
      stop("Constituent specifications require aligned increasing quantile probabilities.")
    out <- list(specification_id = "direct_transfer_v1",
      identity_scope = "quantile_constituent_direct_specifications", probabilities = probabilities,
      constituents = lapply(x$constituents, calibration_model_specification))
    out$direct_configuration_sha256 <- digest::digest(jsonlite::toJSON(out,
      auto_unbox = TRUE, digits = NA, null = "null"), algo = "sha256", serialize = FALSE)
    return(out)
  }
  settings <- x$direct
  if (is.null(settings)) settings <- x$direct_settings
  if (is.null(settings)) settings <- x$settings
  if (is.null(settings)) settings <- x
  if (is.null(settings$feature_names) && !is.null(settings$direct_feature_names))
    settings$feature_names <- settings$direct_feature_names
  features <- as.character(settings$feature_names)
  if (!length(features) || anyNA(features) || any(!nzchar(features)) || anyDuplicated(features) ||
      length(settings$prior_variance) != 1L || !is.finite(settings$prior_variance) ||
      settings$prior_variance <= 0 || length(settings$discount) != 1L ||
      !is.finite(settings$discount) || settings$discount <= 0 || settings$discount >= 1)
    stop("Incomplete explicit direct-regression settings.")
  out <- list(specification_id = "direct_transfer_v1", direct_feature_names = features,
    identity_scope = "direct_regression_and_declared_forecast_rule",
    prior_mean = 0, prior_variance = as.numeric(settings$prior_variance),
    discount = as.numeric(settings$discount),
    coefficient_scope = "common_gauge_and_product_component",
    forecast_direct_active = TRUE)
  if (!is.null(x$forecast_rule)) out$univariate_quantile_forecast_rule <- x$forecast_rule
  if (!is.null(x$univariate_quantile_forecast_rule))
    out$univariate_quantile_forecast_rule <- x$univariate_quantile_forecast_rule
  out$direct_configuration_sha256 <- digest::digest(jsonlite::toJSON(out,
    auto_unbox = TRUE, digits = NA, null = "null"), algo = "sha256", serialize = FALSE)
  out
}

calibration_compact_model_metadata <- function(metadata, forecast_result) {
  spec <- forecast_result$adapter$model_specification
  if (is.null(spec)) {
    if (!is.null(metadata$model_specification))
      stop("A forecast without new-model identity cannot be labelled as direct regression.")
    return(metadata)
  }
  if (!identical(spec, calibration_model_specification(spec)))
    stop("Forecast adapter model specification is not canonical or has an invalid identity.")
  if (!is.null(metadata$model_specification) &&
      !identical(metadata$model_specification, spec))
    stop("Forecast and compact metadata model specifications differ.")
  metadata$model_specification <- spec
  metadata
}

calibration_forecast_seed <- function(seed) {
  if (!is.numeric(seed) || length(seed) != 1L || !is.finite(seed) ||
      seed < 0 || seed > .Machine$integer.max || seed != floor(seed))
    stop("Declare one finite nonnegative integer forecast seed.")
  as.integer(seed)
}

calibration_post_helpers <- local({
  cache <- NULL
  function(repo_root = getwd()) {
    repo_root <- normalizePath(repo_root, mustWork = TRUE)
    paths <- file.path(repo_root, "R", "environmetrics",
                       c("utils_data.R", "02_helpers_core.R"))
    hashes <- vapply(paths, digest::digest, "", file = TRUE, algo = "sha256")
    if (is.null(cache) || !identical(cache$hashes, hashes)) {
      owner <- new.env(parent = globalenv())
      owner[["%||%"]] <- function(x, y) if (is.null(x)) y else x
      for (path in paths) sys.source(path, envir = owner)
      cache <<- list(owner = owner, hashes = hashes, paths = paths)
    }
    cache
  }
})

calibration_physical_forecast <- function(log1p_values, support_policy) {
  if (!is.matrix(log1p_values) || !is.numeric(log1p_values) ||
      nrow(log1p_values) < 2L || ncol(log1p_values) < 1L ||
      any(!is.finite(log1p_values))) stop("Invalid forecast-only log1p matrix.")
  if (!support_policy %in% c("clip_zero", "reject_negative"))
    stop("Declare clip_zero or reject_negative as the physical support policy.")
  raw <- expm1(log1p_values)
  if (any(!is.finite(raw))) stop("Inverse transformation produced nonfinite forecasts.")
  clipped <- sum(raw < 0)
  if (clipped && support_policy == "reject_negative")
    stop("Negative physical predictions under reject_negative policy.")
  if (support_policy == "clip_zero") raw <- pmax(raw, 0)
  list(forecast_matrix = raw, scale = "raw_cms",
       support_policy = support_policy, negative_values_clipped = clipped)
}

calibration_gaussian_forecast <- function(
    fit_result, variant, seed, n_samp = NULL, resample = FALSE,
    support_policy = "clip_zero", repo_root = getwd()) {
  if (!variant %in% c("N-U-T1", "N-M-T0", "N-M-T1"))
    stop("Gaussian adapter requires an explicit registered Gaussian variant.")
  seed <- calibration_forecast_seed(seed)
  if (!is.list(fit_result$new_theta)) stop("Missing fitted Gaussian state.")
  theta <- fit_result$new_theta
  if (!identical(theta$internal_scale, "log1p_cms"))
    stop("The calibration adapter requires explicit log1p_cms fitted scale.")
  if (!is.null(fit_result$variational_factors$observation_variance))
    theta$observation_variance <- fit_result$variational_factors$observation_variance
  if (!is.null(fit_result$state_registry$lead_specs)) {
    theta$forecast_gauge_loading <- lapply(
      fit_result$state_registry$lead_specs, function(x) as.numeric(x$h_usgs))
    theta$forecast_covariance_type <- "gaussian_covariance"
  }
  family <- if (variant == "N-U-T1") "univariate" else "multivariate"
  helper <- calibration_post_helpers(repo_root)
  # Ambient forecast controls must not override the explicit export specification.
  keys <- c("UNIFIED_NDLM_FORECAST_DRAWS", "UNIFIED_NDLM_FORECAST_RESAMPLE",
            "UNIFIED_NDLM_FORECAST_SEED")
  old <- Sys.getenv(keys, unset = NA_character_)
  on.exit({
    Sys.unsetenv(keys)
    present <- !is.na(old)
    if (any(present)) do.call(Sys.setenv, as.list(old[present]))
  }, add = TRUE)
  Sys.unsetenv(keys)
  pred <- helper$owner$post_ndlm_fitted_predictive_draws(
    ndlm_obj = theta, sigma_draws = fit_result$samp_sigma,
    direct_predictive_draws = if (family == "univariate") fit_result$y_fore_draws else NULL,
    n_samp = n_samp, seed = seed, family = family, resample = resample,
    context = "calibration.gaussian")
  result <- calibration_physical_forecast(pred$predictive_log1p, support_policy)
  result$adapter <- list(
    variant = variant, seed = seed, method = pred$predictive_method,
    internal_scale = pred$internal_scale, representation_kind = "monte_carlo_marginals",
    forecast_draw_control = pred$forecast_draw_control,
    source_refs = Map(function(p, h) list(path = p, sha256 = h), helper$paths, helper$hashes))
  specs <- Filter(Negate(is.null), list(fit_result$model_specification, theta$covariate_state))
  if (length(specs)) {
    specs <- lapply(specs, calibration_model_specification)
    if (length(specs) > 1L && !identical(specs[[1L]], specs[[2L]]))
      stop("Fitted Gaussian result and state model specifications differ.")
    result$adapter$model_specification <- specs[[1L]]
  }
  result
}

calibration_quantile_forecast <- function(
    forecast_cube_log1p, probabilities, variant, seed,
    n_samp = dim(forecast_cube_log1p)[2L], grid_M = 1001L,
    support_policy = "clip_zero", repo_root = getwd(),
    model_specification = attr(forecast_cube_log1p, "model_specification")) {
  if (!variant %in% setdiff(calibration_models(), c("N-U-T1", "N-M-T0", "N-M-T1")))
    stop("Quantile adapter requires an explicit registered AL/exAL variant.")
  seed <- calibration_forecast_seed(seed)
  if (length(dim(forecast_cube_log1p)) != 3L ||
      dim(forecast_cube_log1p)[1L] != length(probabilities) ||
      any(!is.finite(forecast_cube_log1p)))
    stop("Expected a finite forecast-only [quantile, draw, lead] log1p cube.")
  if (any(!is.finite(probabilities)) || any(probabilities <= 0 | probabilities >= 1) ||
      is.unsorted(probabilities, strictly = TRUE))
    stop("Quantile probabilities must be strictly increasing in (0,1).")
  helper <- calibration_post_helpers(repo_root)
  out <- helper$owner$post_synthesize_rearranged_sample_cube(
    sample_cube = forecast_cube_log1p, q_probs = probabilities,
    n_samp = n_samp, seed = seed, enforce_isotonic = TRUE, rearrange = TRUE,
    grid_M = grid_M, sort_draws_by_time = TRUE, context = "calibration.quantile")
  result <- calibration_physical_forecast(out$sample_mat, support_policy)
  result$anchors <- list(
    probabilities = probabilities,
    raw_fitted_log1p = out$raw_quantile_curve,
    synth_anchor_log1p = out$anchor_quantiles,
    synth_empirical_log1p = out$quantiles,
    stage_notice = "Anchors are not the final raw-scale type-7 predictive quantiles.")
  result$adapter <- list(
    variant = variant, representation_kind = "monte_carlo_marginals",
    sorted_marginals_not_joint_paths = TRUE, seed = seed, grid_M = grid_M,
    source_refs = Map(function(p, h) list(path = p, sha256 = h), helper$paths, helper$hashes))
  if (!is.null(model_specification)) {
    spec <- calibration_model_specification(model_specification)
    cube_spec <- attr(forecast_cube_log1p, "model_specification")
    if (!is.null(cube_spec) &&
        !identical(spec, calibration_model_specification(cube_spec)))
      stop("Forecast cube and supplied model specifications differ.")
    if (!is.null(spec$constituents) &&
        !identical(spec$probabilities, as.numeric(probabilities)))
      stop("Forecast probabilities and constituent model specifications differ.")
    result$adapter$model_specification <- spec
  }
  result
}
