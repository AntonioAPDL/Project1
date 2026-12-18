# Keep exactly the forecast marginals/factors required for independent Gaussian
# prediction. No historical states, draws, observations or source arrays copied.
calibration_gaussian_forecast_replay <- function(fit_result, variant) {
  need <- function(ok,msg)if(!isTRUE(ok))stop(msg,call.=FALSE)
  need(variant %in% c("N-M-T0","N-M-T1"), "This replay is for Gaussian M only")
  theta <- fit_result$new_theta
  need(identical(theta$internal_scale,"log1p_cms") &&
    identical(theta$forecast_covariance_type,"gaussian_covariance"), "Require Gaussian forecast marginals")
  if(is.list(fit_result$state_registry$lead_specs))
    theta$forecast_gauge_loading <- lapply(fit_result$state_registry$lead_specs,function(x)as.numeric(x$h_usgs))
  factor <- fit_result$variational_factors$observation_variance
  if(is.null(factor))factor <- theta$observation_variance
  need(is.list(factor) && "usgs" %in% names(factor$shape) && "usgs" %in% names(factor$rate) &&
    all(is.finite(c(factor$shape[["usgs"]],factor$rate[["usgs"]]))) &&
    factor$shape[["usgs"]]>0 && factor$rate[["usgs"]]>0, "Missing Gaussian variance factor")
  need(is.list(theta$sm_ens) && is.list(theta$sC_ens) &&
    is.list(theta$forecast_gauge_loading) && is.list(theta$forecast_horizon),
    "Missing forecast state marginals or loadings")
  keep <- c("internal_scale","forecast_covariance_type","sm_ens","sC_ens",
    "forecast_gauge_loading","forecast_horizon","covariate_state","direct_regression")
  out <- list(new_theta=theta[intersect(keep,names(theta))],
    variational_factors=list(observation_variance=factor))
  if(!is.null(fit_result$model_specification))out$model_specification <- fit_result$model_specification
  attr(out,"replay_contract") <- list(kind="gaussian_M_forecast_replay_v1",variant=variant,
    requires_explicit_resample=TRUE,representation="marginal forecasts, not joint trajectories",
    restart_supported=FALSE,historical_states_retained=FALSE)
  out
}

calibration_gaussian_replay_forecast <- function(replay, seed, n_samp,
    support_policy, repo_root = getwd()) {
  contract <- attr(replay,"replay_contract")
  if(!identical(contract$kind,"gaussian_M_forecast_replay_v1") ||
     !identical(contract$requires_explicit_resample,TRUE))stop("Unknown Gaussian replay contract")
  calibration_gaussian_forecast(replay,contract$variant,seed,n_samp=n_samp,
    resample=TRUE,support_policy=support_policy,repo_root=repo_root)
}
