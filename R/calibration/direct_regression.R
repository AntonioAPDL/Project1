# Input/configuration adapter for the opt-in direct-regression specification.
# This module neither selects controls nor changes process environment variables.

calibration_direct_owner <- function(repo_root = Sys.getenv("CALIBRATION_CODE_ROOT", getwd())) {
  roots <- unique(c(repo_root, getwd(), dirname(getwd()), dirname(dirname(getwd())),
                    dirname(dirname(dirname(getwd())))))
  paths <- file.path(roots[nzchar(roots)], "R", "unified", "covariate_state_spec.R")
  paths <- paths[file.exists(paths)]
  if (!length(paths)) stop("Cannot locate the shared covariate state specification", call. = FALSE)
  owner <- new.env(parent = baseenv())
  sys.source(paths[[1L]], envir = owner)
  list(owner = owner, path = normalizePath(paths[[1L]], mustWork = TRUE))
}

calibration_direct_configuration <- function(declared = NULL, variant = NULL,
    repo_root = Sys.getenv("CALIBRATION_CODE_ROOT", getwd())) {
  contract <- calibration_direct_owner(repo_root)
  active <- contract$owner$covariate_direct_settings()
  if (!is.null(declared)) {
    expected <- contract$owner$covariate_direct_settings(list(direct_regression = declared))
    if (!identical(active, expected))
      stop("Declared and active direct-regression settings differ; set the explicit run controls", call. = FALSE)
  }
  if (!isTRUE(active$enabled)) return(NULL)
  if (!is.null(variant) && (!is.character(variant) || length(variant) != 1L ||
      !grepl("^(N|AL|exAL)-(U-T1|M-T0|M-T1)$", variant)))
    stop("Unknown direct-regression model variant", call. = FALSE)
  configuration <- list(enabled = TRUE, specification_id = active$specification_id,
    feature_names = active$feature_names, prior_mean = 0,
    prior_variance = active$prior_variance, discount = active$discount,
    coefficient_scope = "common_gauge_and_product_component",
    forecast_direct_active = TRUE, transfer_input_timing = "current_input_previous_coefficient",
    prior_units = if (identical(variant, "N-U-T1"))
      "conditional_on_common_observation_variance" else "analysis_state_covariance",
    discount_scope = "historical_direct_coefficient_innovation_block",
    forecast_innovation = "existing_route_specific_joint_innovation_construction")
  if (!is.null(variant) && variant %in% c("AL-U-T1", "exAL-U-T1")) {
    rule <- Sys.getenv("DIRECT_REGRESSION_U_FORECAST_RULE", "")
    if (!rule %in% c("historical_discount", "legacy_endpoint_anchor"))
      stop("Explicit univariate quantile forecast innovation rule is required", call. = FALSE)
    configuration$univariate_quantile_forecast_rule <- rule
    if (!is.null(declared$univariate_quantile_forecast_rule) &&
        !identical(declared$univariate_quantile_forecast_rule, rule))
      stop("Declared and active univariate quantile forecast rules differ", call. = FALSE)
  }
  configuration$configuration_sha256 <- digest::digest(
    jsonlite::toJSON(configuration, auto_unbox = TRUE, digits = NA, null = "null"),
    algo = "sha256", serialize = FALSE)
  configuration$contract_source <- list(path = contract$path,
    sha256 = digest::digest(file = contract$path, algo = "sha256", serialize = FALSE))
  configuration
}

calibration_direct_apply_inputs <- function(inputs, declared = NULL, variant = NULL,
    repo_root = Sys.getenv("CALIBRATION_CODE_ROOT", getwd())) {
  configuration <- calibration_direct_configuration(declared, variant, repo_root)
  if (is.null(configuration)) return(inputs)
  contract <- calibration_direct_owner(repo_root)
  history <- if (!is.null(inputs$X_hist)) inputs$X_hist else inputs$X
  if (is.null(history) || is.null(inputs$X_future))
    stop("Direct-regression inputs require historical and future covariate matrices", call. = FALSE)
  settings <- contract$owner$covariate_direct_settings()
  features <- contract$owner$covariate_direct_inputs(inputs, settings,
    history_rows = nrow(history), future_rows = nrow(inputs$X_future))
  inputs$X_direct_hist <- features$history
  inputs$X_direct_future <- features$future
  inputs$direct_regression <- configuration
  if (is.list(inputs$calibration)) inputs$calibration$direct_regression <- configuration
  inputs
}
