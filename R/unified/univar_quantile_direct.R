# Direct covariate states for the actual AL/exAL univariate legacy route.
# This module constructs matrices and forecasts; sourcing it never reads inputs,
# compiles code, or fits a model. Existing states are permuted explicitly once.

univar_quantile_direct_extend <- function(model, X_history, X_future,
    direct_history, direct_future, settings, base_dim, source_names = character(),
    discount_matrix, discount_matrix_k, lambda, k = 10L, forecast_rule = NULL) {
  if (!isTRUE(settings$enabled)) {
    return(list(model = model, discount_matrix = discount_matrix,
      discount_matrix_k = discount_matrix_k, metadata = NULL))
  }
  if (length(forecast_rule) != 1L || is.na(forecast_rule) ||
      !forecast_rule %in% c("legacy_endpoint_anchor", "historical_discount")) {
    stop("Enabled U direct regression requires an explicit forecast rule: legacy_endpoint_anchor or historical_discount", call. = FALSE)
  }
  stopifnot(exists("covariate_state_spec", mode = "function"))
  X_history <- as.matrix(X_history); X_future <- as.matrix(X_future)
  Z <- as.matrix(direct_history); Zf <- as.matrix(direct_future)
  Tn <- dim(model$FF)[3L]; horizon <- nrow(X_future)
  p <- as.integer(base_dim); J <- length(source_names)
  m <- ncol(X_history); r <- ncol(Z); d_old <- length(model$m0)
  if (p < 1L || m < 1L || r < 1L || nrow(X_history) != Tn ||
      nrow(Z) != Tn || nrow(Zf) != horizon || ncol(Zf) != r ||
      ncol(X_future) != m || horizon < 1L ||
      d_old != p * (J + 1L) + 1L + m ||
      !identical(dim(model$FF), c(d_old, J + 1L, Tn)) ||
      !identical(dim(model$GG), c(d_old, d_old, Tn)) ||
      !identical(dim(as.matrix(model$C0)), c(d_old, d_old)) ||
      !identical(dim(as.matrix(discount_matrix)), c(d_old, d_old)) ||
      !identical(dim(as.matrix(discount_matrix_k)), c(d_old, d_old)) ||
      any(!is.finite(c(X_history, X_future, Z, Zf))) ||
      !is.finite(lambda) || lambda < 0 || lambda >= 1 ||
      !is.finite(settings$prior_variance) || settings$prior_variance <= 0 ||
      !is.finite(settings$discount) || settings$discount <= 0 || settings$discount >= 1) {
    stop("Invalid direct/transfer univariate dimensions, priors or evolution controls", call. = FALSE)
  }
  if (is.null(colnames(Z)) || is.null(colnames(X_history)) ||
      !identical(colnames(Z), colnames(Zf)) ||
      !identical(colnames(X_history), colnames(X_future))) {
    stop("Direct and transfer feature names/order must match history and future", call. = FALSE)
  }
  spec <- covariate_state_spec(p, colnames(Z), colnames(X_history), source_names,
    transfer_active = TRUE)
  d <- d_old + r
  old_transfer <- seq.int(p * (J + 1L) + 1L, d_old)
  old_discrepancies <- if (J) seq.int(p + 1L, p * (J + 1L)) else integer()
  # Permutation indexes the augmented old representation by canonical order:
  # theta, beta, zeta, psi, and then each original p-dimensional discrepancy.
  permutation <- c(seq_len(p), d_old + seq_len(r), old_transfer, old_discrepancies)
  FF <- array(0, c(d, J + 1L, Tn))
  GG <- array(0, c(d, d, Tn))
  for (t in seq_len(Tn)) {
    FF[seq_len(d_old), , t] <- model$FF[, , t]
    FF[d_old + seq_len(r), , t] <- matrix(Z[t, ], r, J + 1L)
    GG[seq_len(d_old), seq_len(d_old), t] <- model$GG[, , t]
    GG[d_old + seq_len(r), d_old + seq_len(r), t] <- diag(r)
  }
  C0 <- matrix(0, d, d)
  C0[seq_len(d_old), seq_len(d_old)] <- as.matrix(model$C0)
  C0[d_old + seq_len(r), d_old + seq_len(r)] <- diag(settings$prior_variance, r)
  D <- Dk <- matrix(0, d, d)
  D[seq_len(d_old), seq_len(d_old)] <- as.matrix(discount_matrix)
  Dk[seq_len(d_old), seq_len(d_old)] <- as.matrix(discount_matrix_k)
  D[d_old + seq_len(r), d_old + seq_len(r)] <- (1 - settings$discount) / settings$discount
  Dk[d_old + seq_len(r), d_old + seq_len(r)] <- (1 - settings$discount^k) / settings$discount^k
  # Future direct inputs change the loading; future transfer inputs change GG.
  FFf <- array(0, c(d, J + 1L, horizon))
  GGf <- array(0, c(d, d, horizon))
  for (h in seq_len(horizon)) {
    FFf[seq_len(d_old), , h] <- model$FF[, , Tn]
    FFf[d_old + seq_len(r), , h] <- matrix(Zf[h, ], r, J + 1L)
    GGf[seq_len(d_old), seq_len(d_old), h] <- model$GG[, , Tn]
    GGf[old_transfer[1L], old_transfer[1L], h] <- lambda
    GGf[old_transfer[1L], old_transfer[-1L], h] <- X_future[h, ]
    GGf[d_old + seq_len(r), d_old + seq_len(r), h] <- diag(r)
  }
  model$m0 <- c(model$m0, rep(0, r))[permutation]
  model$C0 <- C0[permutation, permutation, drop = FALSE]
  model$FF <- FF[permutation, , , drop = FALSE]
  model$GG <- GG[permutation, permutation, , drop = FALSE]
  D <- D[permutation, permutation, drop = FALSE]
  Dk <- Dk[permutation, permutation, drop = FALSE]
  metadata <- list(specification_id = settings$specification_id,
    model_structure = "common_direct_plus_current_input_transfer",
    state_spec = spec, direct_settings = settings,
    canonical_from_legacy_augmented = permutation,
    direct_feature_names = colnames(Z), transfer_feature_names = colnames(X_history),
    FF_history = model$FF,
    FF_future = FFf[permutation, , , drop = FALSE],
    GG_future = GGf[permutation, permutation, , drop = FALSE],
    discount_matrix = D, lambda = lambda, forecast_rule = forecast_rule,
    innovation_rule = if (forecast_rule == "historical_discount")
      "W_h = D * (G_h C_previous G_h_transpose)" else
      "W_h = G_h C_endpoint G_h_transpose")
  list(model = model, discount_matrix = D, discount_matrix_k = Dk, metadata = metadata)
}

# Deterministic future state moments, with complete posterior cross-covariance.
# A supplied joint endpoint posterior is propagated; no coefficient variances
# or component intervals are added separately.
univar_quantile_direct_forecast_moments <- function(covariate_state, mean, covariance) {
  meta <- covariate_state
  G <- meta$GG_future; F <- meta$FF_future; D <- meta$discount_matrix
  d <- dim(G)[1L]; H <- dim(G)[3L]
  mean <- as.numeric(mean); covariance <- as.matrix(covariance)
  if (length(mean) != d || !identical(dim(covariance), c(d, d)) ||
      any(!is.finite(c(mean, covariance)))) stop("Invalid joint endpoint posterior", call. = FALSE)
  if (length(meta$forecast_rule) != 1L || is.na(meta$forecast_rule) ||
      !meta$forecast_rule %in% c("historical_discount", "legacy_endpoint_anchor"))
    stop("Saved U metadata lacks an explicit qualified forecast rule", call. = FALSE)
  endpoint_covariance <- covariance
  means <- matrix(0, d, H); covs <- innovations <- array(0, c(d, d, H))
  locations <- variances <- numeric(H)
  for (h in seq_len(H)) {
    mean <- drop(G[, , h] %*% mean)
    P <- G[, , h] %*% covariance %*% t(G[, , h])
    W <- if (meta$forecast_rule == "historical_discount") D * P else
      G[, , h] %*% endpoint_covariance %*% t(G[, , h])
    covariance <- (P + W + t(P + W)) / 2
    means[, h] <- mean; covs[, , h] <- covariance; innovations[, , h] <- W
    loading <- F[, 1L, h]
    locations[h] <- sum(loading * mean)
    variances[h] <- drop(crossprod(loading, covariance %*% loading))
  }
  list(mean = means, covariance = covs, innovation_covariance = innovations,
    location = locations, location_variance = variances, gauge_loadings = F[, 1L, , drop = FALSE])
}

# Forward sampling is conditional on existing JOINT endpoint draws. Innovation
# covariances use the same deterministic propagation as the moment calculation.
# This returns locations; the caller adds its existing AL/exAL observation law.
univar_quantile_direct_forecast_draws <- function(covariate_state, endpoint_draws,
    endpoint_mean, endpoint_covariance) {
  draws <- as.matrix(endpoint_draws)
  moments <- univar_quantile_direct_forecast_moments(covariate_state,
    endpoint_mean, endpoint_covariance)
  d <- nrow(moments$mean); H <- ncol(moments$mean); n <- ncol(draws)
  if (nrow(draws) != d || n < 1L || any(!is.finite(draws)))
    stop("Invalid joint endpoint draws", call. = FALSE)
  out <- matrix(0, n, H)
  for (h in seq_len(H)) {
    W <- moments$innovation_covariance[, , h]
    eig <- eigen((W + t(W))/2, symmetric = TRUE)
    tolerance <- 1e-10 * max(1, max(abs(eig$values)))
    if (min(eig$values) < -tolerance) stop("Forecast innovation covariance is not positive semidefinite", call. = FALSE)
    L <- eig$vectors %*% diag(sqrt(pmax(eig$values, 0)), d)
    draws <- covariate_state$GG_future[, , h] %*% draws +
      L %*% matrix(stats::rnorm(d*n), d, n)
    out[, h] <- drop(crossprod(covariate_state$FF_future[, 1L, h], draws))
  }
  out
}
