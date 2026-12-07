# Strict opt-in controls for existing priors, not a new prior or fitting method.
# Call sites invoke these only when CALIBRATION_INPUT_SPEC is nonempty.

calibration_prior_require <- function(ok, message) {
  if (!isTRUE(ok)) stop(message, call. = FALSE)
}

calibration_prior_number <- function(name, default, positive = TRUE) {
  raw <- Sys.getenv(name, "")
  explicit <- nzchar(trimws(raw))
  value <- if (explicit) suppressWarnings(as.numeric(raw)) else as.double(default)
  calibration_prior_require(length(value) == 1L && is.finite(value) &&
    (!positive || value > 0), paste("Invalid explicit prior control:", name))
  list(environment = name, requested_text = raw, explicitly_set = explicit,
       default = as.double(default), requested = as.double(value))
}

calibration_prior_route <- function(variant) {
  calibration_prior_require(is.character(variant) && length(variant) == 1L &&
    grepl("^(N|AL|exAL)-(U-T1|M-T0|M-T1)$", variant), "Unknown prior-control variant")
  list(family = sub("-.*$", "", variant), multivariate = grepl("-M-", variant))
}

calibration_prior_equal <- function(actual, expected, label) {
  calibration_prior_require(is.numeric(actual) && identical(as.numeric(actual), as.numeric(expected)),
    paste("Requested/effective prior mismatch:", label))
}

calibration_gaussian_prior_apply <- function(constants, variant) {
  route <- calibration_prior_route(variant)
  calibration_prior_require(identical(route$family, "N") && is.list(constants),
                            "Gaussian prior controls require existing Gaussian constants")
  if (route$multivariate) {
    controls <- list(a_sigma = calibration_prior_number("NDLM_A_SIGMA", 2),
                     b_sigma = calibration_prior_number("NDLM_B_SIGMA", 2))
    constants$a_sigma <- controls$a_sigma$requested
    constants$b_sigma <- controls$b_sigma$requested
    effective <- constants[c("a_sigma", "b_sigma")]
    units <- list(random_variable = "Gaussian observation variance, not AL/exAL scale",
      a_sigma = "inverse-gamma shape",
      b_sigma = "gamma precision rate / inverse-gamma variance scale")
  } else {
    # U already constructs these controls; validate the actual result rather
    # than silently undoing a clamp or inventing a new a/b parameterization.
    controls <- list(n0 = calibration_prior_number("NDLM_UNIV_N0", 20),
                     S0 = calibration_prior_number("NDLM_UNIV_S0", 1))
    effective <- constants[c("n0", "S0")]
    units <- list(random_variable = "existing conjugate Gaussian U scale prior",
                  n0 = "initial degrees of freedom", S0 = "initial variance scale")
  }
  requested <- lapply(controls, `[[`, "requested")
  for (key in names(requested)) calibration_prior_equal(effective[[key]], requested[[key]], key)
  attr(constants, "calibration_prior_controls") <- list(
    schema_version = 1L, variant = variant, requested = requested, effective = effective,
    environment = controls, units = units, prior_selected = FALSE,
    state_priors_changed = FALSE, method_changed = FALSE)
  constants
}

calibration_quantile_prior_apply <- function(prior_sigma, prior_gamma, variant,
                                             validate_only = FALSE) {
  route <- calibration_prior_route(variant)
  calibration_prior_require(route$family %in% c("AL", "exAL"), "Quantile priors require AL/exAL")
  calibration_prior_require(is.matrix(prior_sigma) && is.matrix(prior_gamma) &&
    nrow(prior_sigma) > 0L && nrow(prior_sigma) == nrow(prior_gamma) &&
    ncol(prior_sigma) == 2L && ncol(prior_gamma) == 3L,
    "Invalid existing PriorSigma/PriorGamma dimensions")
  controls <- list(
    sigma_mean = calibration_prior_number("DISC_GAMSIG_PRIOR_SIGMA_MEAN", 1),
    sigma_variance = calibration_prior_number("DISC_GAMSIG_PRIOR_SIGMA_VARIANCE", 1e10),
    gamma_location = calibration_prior_number("DISC_GAMSIG_PRIOR_GAMMA_LOCATION", 0, FALSE),
    gamma_scale = calibration_prior_number("DISC_GAMSIG_PRIOR_GAMMA_SCALE", 1e10),
    gamma_df = calibration_prior_number("DISC_GAMSIG_PRIOR_GAMMA_DF", 1))
  requested <- lapply(controls, `[[`, "requested")
  if (route$family == "AL") {
    for (key in c("gamma_location", "gamma_scale", "gamma_df"))
      calibration_prior_require(identical(controls[[key]]$requested, controls[[key]]$default),
        "Gamma-prior tuning is inactive for the AL point-skewness model")
  }
  mean <- requested$sigma_mean; variance <- requested$sigma_variance
  # Preserve the exact expression/order used by the legacy constructors.
  sigma <- c(shape = (mean^2)/(variance) + 2, scale = (mean^3)/(variance) + mean)
  gamma <- unlist(requested[c("gamma_location", "gamma_scale", "gamma_df")], use.names = FALSE)
  calibration_prior_require(all(is.finite(sigma)) && sigma[1L] > 2 && sigma[2L] > 0,
    "Sigma mean/variance cannot be represented by the existing finite-moment inverse-gamma prior")
  expected_sigma <- matrix(rep(sigma, nrow(prior_sigma)), nrow(prior_sigma), byrow = TRUE)
  expected_gamma <- matrix(rep(gamma, nrow(prior_gamma)), nrow(prior_gamma), byrow = TRUE)
  if (validate_only) {
    calibration_prior_equal(prior_sigma, expected_sigma, "PriorSigma")
    calibration_prior_equal(prior_gamma, expected_gamma, "PriorGamma")
  } else {
    prior_sigma[,] <- expected_sigma
    prior_gamma[,] <- expected_gamma
  }
  record <- list(schema_version = 1L, variant = variant, requested = requested,
    effective = list(PriorSigma = prior_sigma, PriorGamma = prior_gamma),
    effective_sigma_moments = list(mean = sigma[2L]/(sigma[1L] - 1),
      variance = (sigma[2L]/(sigma[1L] - 1))^2/(sigma[1L] - 2)),
    environment = controls,
    units = list(sigma = "AL/exAL scale, not Gaussian observation variance",
      sigma_prior = "inverse-gamma shape and scale; scale is the gamma-precision rate",
      gamma_prior = "truncated-t location, scale (not variance), degrees of freedom"),
    gamma_prior_active = identical(route$family, "exAL"),
    source_scope = "same requested parameters for each existing source row",
    skewness_support_changed = FALSE, initialization_changed = FALSE,
    prior_selected = FALSE, method_changed = FALSE)
  list(PriorSigma = prior_sigma, PriorGamma = prior_gamma, record = record)
}
