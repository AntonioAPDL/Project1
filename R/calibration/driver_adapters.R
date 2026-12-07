# Forecast-only adapters. These call existing prediction/synthesis functions;
# they never fit, update factors, refresh a coordinate, or load a saved fit.

calibration_models <- function() {
  as.vector(outer(c("N", "AL", "exAL"), c("U-T1", "M-T0", "M-T1"), paste, sep = "-"))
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
  result
}

calibration_quantile_forecast <- function(
    forecast_cube_log1p, probabilities, variant, seed,
    n_samp = dim(forecast_cube_log1p)[2L], grid_M = 1001L,
    support_policy = "clip_zero", repo_root = getwd()) {
  if (!variant %in% setdiff(calibration_models(), c("N-U-T1", "N-M-T0", "N-M-T1")))
    stop("Quantile adapter requires an explicit registered AL/exAL variant.")
  seed <- calibration_forecast_seed(seed)
  if (length(dim(forecast_cube_log1p)) != 3L ||
      dim(forecast_cube_log1p)[1L] != length(probabilities) ||
      any(!is.finite(forecast_cube_log1p)) || any(forecast_cube_log1p < 0))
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
  result
}
