# Conditional forecast IW coordinates. No data access or fitting on source().
# The adaptive historical discount anchor is not a fixed-model global ELBO.
qcov_need <- function(ok, message) if (!isTRUE(ok)) stop(message, call. = FALSE)
qcov_sym <- function(x) (x + t(x)) / 2
qcov_matrix <- function(x, label, positive = TRUE) {
  qcov_need(is.matrix(x) && is.numeric(x) && nrow(x) > 0L &&
    nrow(x) == ncol(x) && all(is.finite(x)), paste("Invalid", label))
  scale <- max(abs(x), .Machine$double.xmin)
  qcov_need(max(abs(x - t(x))) <= 1e-10 * scale, paste("Asymmetric", label))
  x <- qcov_sym(x)
  eig <- eigen(x, symmetric = TRUE, only.values = TRUE)$values
  qcov_need(if (positive) min(eig) > 0 else min(eig) >= -1e-10 * scale,
    paste("Inadmissible", label))
  x
}

qcov_iw <- function(mean, concentration) {
  mean <- qcov_matrix(mean, "IW mean")
  qcov_need(length(concentration) == 1L && is.finite(concentration) && concentration > 0,
    "IW concentration must be positive and finite")
  d <- nrow(mean); nu <- d + 1 + concentration; S <- concentration * mean
  logdet <- as.numeric(determinant(S, logarithm = TRUE)$modulus)
  expected_logdet <- logdet - d * log(2) - sum(digamma((nu + 1 - seq_len(d)) / 2))
  precision <- nu * solve(S)
  constant <- nu / 2 * logdet - nu * d / 2 * log(2) -
    d * (d - 1) / 4 * log(pi) - sum(lgamma((nu + 1 - seq_len(d)) / 2))
  entropy <- -constant + (nu + d + 1) / 2 * expected_logdet + nu * d / 2
  list(mean = mean, concentration = concentration, nu = nu, S = S,
    expected_precision = precision, state_covariance = S / nu,
    expected_logdet = expected_logdet, entropy = entropy)
}

qcov_update <- function(anchor, scatter, epsilon, c_factor) {
  anchor <- qcov_matrix(anchor, "origin anchor")
  scatter <- qcov_matrix(scatter, "innovation scatter", positive = FALSE)
  qcov_need(identical(dim(anchor), dim(scatter)), "Anchor/scatter dimensions differ")
  qcov_need(length(epsilon) == 1L && is.finite(epsilon) && epsilon > 0 &&
    length(c_factor) == 1L && is.finite(c_factor) && c_factor > 0,
    "Positive finite epsilon and c are required")
  prior <- qcov_iw(c_factor * anchor, epsilon)
  posterior <- qcov_iw((prior$S + scatter) / (epsilon + 1), epsilon + 1)
  d <- nrow(anchor)
  constant <- prior$nu / 2 * as.numeric(determinant(prior$S, logarithm = TRUE)$modulus) -
    prior$nu * d / 2 * log(2) - d * (d - 1) / 4 * log(pi) -
    sum(lgamma((prior$nu + 1 - seq_len(d)) / 2))
  expected_log_prior <- constant - (prior$nu + d + 1) / 2 * posterior$expected_logdet -
    sum(prior$S * t(posterior$expected_precision)) / 2
  posterior$prior_plus_entropy <- expected_log_prior + posterior$entropy
  posterior$prior_nu <- prior$nu
  posterior
}

qcov_context <- function(epsilon, Tn, frame = parent.frame()) {
  method <- Sys.getenv("QUANTILE_FORECAST_COVARIANCE_METHOD", "legacy_plugin")
  qcov_need(method %in% c("legacy_plugin", "iw_coordinate"), "Unknown forecast covariance method")
  enabled <- identical(method, "iw_coordinate")
  if (enabled) {
    real_guard <- get0(".audit_qcov_real_guard",frame,inherits=TRUE)
    synthetic <- Tn<=512L && !nzchar(Sys.getenv("MODEL_REAL_DIAGNOSTIC_MANIFEST",""))
    real <- Tn==4041L && nzchar(Sys.getenv("MODEL_REAL_DIAGNOSTIC_MANIFEST","")) &&
      identical(Sys.getenv("QUANTILE_FACTOR_SCOPE"),"diagnostic_real") &&
      is.function(real_guard) && isTRUE(real_guard(Tn))
    qcov_need((synthetic || real) &&
      is.function(get0(".audit_cpp",frame,inherits=TRUE)) &&
      identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE","legacy"),"structured_ig"),
      "IW candidate requires a bounded structured/exact synthetic or approved real diagnostic fit")
    qcov_need(!isTRUE(get0("USE_PREV", frame, inherits = TRUE)),
      "IW candidate requires fresh initialization")
  }
  list(method = method, enabled = enabled, concentration = epsilon)
}

# Reconstruct RTS lag moments from filtered covariances and the actual
# E[W^-1]^-1 used by the state solver. Rectangular transitions select head/tail
# blocks when a product disappears; no smoothed-marginal local closure is used.
qcov_scatter <- function(theta, G_list, means, concentration, keep, ppx) {
  qcov_need(length(G_list) == length(means), "Forecast segment count differs")
  previous <- list(mean = theta$sm[, ncol(theta$sm)],
    covariance = theta$sC[, , dim(theta$sC)[3L]],
    filtered = theta$fC[, , dim(theta$fC)[3L]])
  output <- vector("list", length(means))
  for (j in seq_along(means)) {
    dims <- dim(means[[j]]); d <- dims[1L]; n <- dims[3L]
    qcov_need(length(dims) == 3L && dims[2L] == d && n > 0L,
      "Forecast mean covariance must be a nonempty cube")
    sm <- matrix(as.numeric(theta$sm_ens[[j]]), d, n)
    Cs <- array(as.numeric(theta$sC_ens[[j]]), c(d, d, n))
    Cf <- array(as.numeric(theta$fC_ens[[j]]), c(d, d, n))
    qcov_need(length(theta$sm_ens[[j]]) == d*n &&
      length(theta$sC_ens[[j]]) == d*d*n && length(theta$fC_ens[[j]]) == d*d*n,
      "Native forecast shape differs from covariance segments")
    output[[j]] <- array(NA_real_, dims)
    for (h in seq_len(n)) {
      G <- if (length(dim(G_list[[j]])) == 3L) G_list[[j]][, , h] else G_list[[j]]
      prevd <- length(previous$mean)
      ids <- if (prevd == d || !keep) seq_len(d) else
        c(seq_len(d - ppx), seq.int(prevd - ppx + 1L, prevd))
      qcov_need(length(ids) == d && all(ids <= prevd) && !anyDuplicated(ids),
        "Invalid forecast state projection")
      A <- G %*% diag(prevd)[ids, , drop = FALSE]
      Q <- qcov_iw(means[[j]][, , h], concentration)$state_covariance
      R <- qcov_sym(A %*% previous$filtered %*% t(A) + Q)
      B <- previous$filtered %*% t(A) %*% solve(R)
      lag <- B %*% Cs[, , h]  # Cov(previous,current | all conditioning data)
      residual <- sm[, h] - drop(A %*% previous$mean)
      S <- Cs[, , h] + A %*% previous$covariance %*% t(A) -
        A %*% lag - t(lag) %*% t(A) + tcrossprod(residual)
      output[[j]][, , h] <- qcov_matrix(qcov_sym(S), "RTS innovation scatter", FALSE)
      previous <- list(mean = sm[, h], covariance = Cs[, , h], filtered = Cf[, , h])
    }
  }
  output
}

qcov_driver_update <- function(theta, G_list, means, concentration, epsilon,
    c_factor, keep, ppx, state_blend, covariance_blend) {
  # The existing drivers encode an inactive blend as NA; their update branch
  # applies damping only for a finite alpha < 1. NA therefore means full update.
  undamped <- function(x) length(x) == 1L && is.numeric(x) &&
    ((is.na(x) && !is.nan(x)) || identical(as.numeric(x), 1))
  qcov_need(undamped(state_blend) && undamped(covariance_blend),
    "IW candidate requires undamped Gaussian state/covariance coordinates")
  scatter <- qcov_scatter(theta, G_list, means, concentration, keep, ppx)
  next_means <- means; prior_entropy <- 0
  for (j in seq_along(means)) {
    d <- dim(means[[j]])[1L]; full <- nrow(theta$W_T)
    ids <- if (!keep || full == d) seq_len(d) else
      c(seq_len(d - ppx), seq.int(full - ppx + 1L, full))
    for (h in seq_len(dim(means[[j]])[3L])) {
      factor <- qcov_update(theta$W_T[ids, ids, drop = FALSE], scatter[[j]][, , h], epsilon, c_factor)
      next_means[[j]][, , h] <- factor$mean
      prior_entropy <- prior_entropy + factor$prior_plus_entropy
    }
  }
  list(means = next_means, metadata = list(method = "iw_coordinate",
    state_factor_concentration = concentration, updated_concentration = epsilon + 1,
    effective_state_blend = 1, effective_covariance_blend = 1,
    scatter_method = "RTS_filtered_gain_exact_lag", prior_plus_entropy = prior_entropy,
    prior_plus_entropy_phase = "updated_W_factor_given_current_historical_anchor",
    global_fixed_model_ELBO_certified = FALSE, covariance_draws_saved = FALSE))
}
