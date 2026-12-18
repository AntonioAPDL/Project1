# Explicit synthetic qualification of the existing Gaussian fitting routines.
# This does not adopt a weather source, authorize a study fit, or alter a native
# statistical update. Source shared_model_inputs.R before calling this module.

shared_gaussian_require <- function(ok, message) {
  if (!isTRUE(ok)) stop(message, call. = FALSE)
}

shared_gaussian_owner <- function(repo_root = getwd()) {
  repo_root <- normalizePath(repo_root, mustWork = TRUE)
  owner <- new.env(parent = globalenv())
  modules <- c(file.path("ndlm_main", c("00_constants.R", "02_model_spec.R",
    "03_vb_updates.R", "07_state_registry.R", "08_vb_cavi_exact.R", "04_elbo.R",
    "06_save_state.R")), file.path("ndlm_univar", c("00_constants.R",
    "02_model_spec.R", "03_filter_forecast_fit.R", "04_save_state.R")))
  paths <- file.path(repo_root, "R/unified/families", modules)
  for (path in paths) sys.source(path, envir = owner)
  attr(owner, "source_refs") <- lapply(paths, function(path) list(
    path = normalizePath(path), sha256 = digest::digest(file = path, algo = "sha256")))
  owner
}

shared_gaussian_environment <- function(repo_root, callback) {
  # Constructors accept ambient settings for production jobs. The bounded
  # fixture must instead use its explicit, recorded constants, and must never
  # inherit another job's output paths or calibration specification.
  keys <- names(Sys.getenv())
  keys <- unique(c(keys[grepl("^(NDLM_|CALIBRATION_|DIRECT_REGRESSION_|UNIFIED_)", keys)],
    "CALIBRATION_CODE_ROOT"))
  # Sys.getenv drops the name for one requested variable. Restoration still
  # needs named arguments, including in a clean worker with only CODE_ROOT set.
  old <- stats::setNames(Sys.getenv(keys, unset = NA_character_), keys)
  on.exit({
    Sys.unsetenv(keys)
    present <- !is.na(old)
    if (any(present)) do.call(Sys.setenv, as.list(old[present]))
  }, add = TRUE)
  Sys.unsetenv(keys)
  Sys.setenv(CALIBRATION_CODE_ROOT = normalizePath(repo_root, mustWork = TRUE))
  callback()
}

shared_gaussian_fixture_controls <- function(seed = 20261208L,
    max_iter = 3L, n_draws = 32L) {
  integer <- function(x, lower, upper) is.numeric(x) && length(x) == 1L &&
    is.finite(x) && x == floor(x) && x >= lower && x <= upper
  shared_gaussian_require(integer(seed, 0, .Machine$integer.max - 100), "Invalid fixture seed")
  shared_gaussian_require(integer(max_iter, 1, 4), "Fixture sweeps must be in 1..4")
  shared_gaussian_require(integer(n_draws, 4, 64), "Fixture draws must be in 4..64")
  list(kind = "synthetic_gaussian_controls_v1", seed = as.integer(seed),
    max_iter = as.integer(max_iter), n_draws = as.integer(n_draws), backend = "r",
    lambda = .98, discount = .999, c = 1, epsilon = 8,
    direct_prior_variance = .7, direct_discount = .9999,
    interpretation = "Bounded numerical fixture; no selection or performance guarantee")
}

shared_gaussian_constants <- function(owner, variant, direct_settings, controls) {
  shared_gaussian_require(variant %in% c("N-U-T1", "N-M-T0", "N-M-T1"),
    "Unknown Gaussian variant")
  shared_gaussian_require(identical(controls,
    shared_gaussian_fixture_controls(controls$seed, controls$max_iter, controls$n_draws)),
    "Use an exact declared bounded Gaussian fixture configuration")
  single <- identical(variant, "N-U-T1")
  out <- if (single) owner$ndlm_univar_theory_constants(controls$seed) else
    owner$ndlm_theory_constants(controls$seed)
  for (key in c("df_t", "df_s1", "df_s2", "df_s67", "df_trans", "df_covs", "df_discrep"))
    if (key %in% names(out)) out[[key]] <- controls$discount
  out$lambda <- controls$lambda
  out$period <- 363.5854; out$harmonics <- c(1, 2, 1/6.8068493)
  out$kalman_backend <- controls$backend; out$n_draws <- controls$n_draws
  out$direct_regression <- direct_settings
  out$forecast_transfer_mode <- if (identical(variant, "N-M-T0")) "drop" else "keep"
  out$transfer_active_forecast_window <- !identical(variant, "N-M-T0")
  out$stabilization$cov_eig_floor <- 1e-12
  out$stabilization$cov_eig_cap <- 1e10
  out$stabilization$cov_diag_jitter <- 0
  if (single) {
    out$n0 <- 20; out$S0 <- 1; out$horizon_cap <- 28L
  } else {
    out$max_iter <- controls$max_iter; out$min_total_iters <- controls$max_iter
    out$forecast_horizon_cap <- 28L
    out$forecast_iw_c_factor <- controls$c
    out$forecast_iw_epsilon0 <- controls$epsilon
    out$a_sigma <- 2; out$b_sigma <- 2
    out$stabilization$sigma_update_damping <- 1
  }
  out
}

shared_gaussian_fit <- function(view, products, variant, direct_settings,
    controls = shared_gaussian_fixture_controls(), repo_root = getwd(), owner = NULL) {
  shared_gaussian_require(isTRUE(view$synthetic_fixture),
    "This qualification entry point accepts synthetic fixtures only")
  shared_gaussian_require(nrow(view$observations$log1p_cms) <= 64L,
    "Synthetic Gaussian qualification is limited to 64 historical states")
  shared_gaussian_require(exists("shared_model_inputs", mode = "function"),
    "Source the common shared_model_inputs adapter first")
  if (is.null(owner)) owner <- shared_gaussian_owner(repo_root)
  inputs <- shared_model_inputs(view, products, variant, direct_settings, repo_root = repo_root)
  shared_gaussian_environment(repo_root, function() {
    constants <- shared_gaussian_constants(owner, variant, direct_settings, controls)
    warnings <- character(); started <- proc.time()
    fit <- withCallingHandlers(if (identical(variant, "N-U-T1"))
      owner$ndlm_univar_run_closed_form(inputs, constants) else
      owner$ndlm_exact_fit(inputs, constants), warning = function(w) {
        warnings <<- c(warnings, conditionMessage(w)); invokeRestart("muffleWarning")
      })
    list(kind = "actual_shared_gaussian_fixture_fit_v1", variant = variant,
      fit = fit, inputs = inputs, constants = constants, controls = controls,
      elapsed_seconds = unname((proc.time() - started)["elapsed"]),
      warnings = unique(warnings), source_refs = attr(owner, "source_refs"),
      source_adopted = FALSE, production_fitting_authorized = FALSE)
  })
}

# Independent full-covariance scalar NIG recursion. No production filter,
# smoother, covariance stabilizer or variance-update helper is called here.
shared_gaussian_univariate_reference <- function(model, constants) {
  nt <- length(model$y); p <- length(model$m0)
  m <- model$m0; C <- model$C0_star; n <- constants$n0; S <- constants$S0
  mean <- predicted <- matrix(NA_real_, p, nt)
  covariance <- prior_covariance <- array(NA_real_, c(p, p, nt))
  count <- scale <- numeric(nt)
  for (t in seq_len(nt)) {
    G <- model$G_hist[, , t]; F <- model$F_hist[t, ]
    a <- drop(G %*% m); P <- G %*% C %*% t(G)
    R <- P + model$discount_mat * P
    predicted[, t] <- a; prior_covariance[, , t] <- R
    if (is.na(model$y[t])) { m <- a; C <- R } else {
      e <- model$y[t] - sum(F*a); Q <- 1 + drop(F %*% R %*% F)
      cross <- drop(R %*% F)
      m <- a + cross*e/Q; C <- R - tcrossprod(cross)/Q
      S <- (n*S + e^2/Q)/(n+1); n <- n+1
    }
    mean[, t] <- m; covariance[, , t] <- C; count[t] <- n; scale[t] <- S
  }
  list(m = mean, C_star = covariance, a = predicted, R_star = prior_covariance,
    n = count, S = scale)
}
