# Independent small-problem Gaussian posterior reference.
# This assembles the joint precision directly; it does not call the production
# filter/smoother, covariance stabilizers, or variational update functions.
# Q and G at index 1 are unused because m0/C0 specify the first state prior.
model_audit_gaussian_batch <- function(sequence) {
  n <- length(sequence$y)
  if (n < 1L) stop("At least one state is required.")
  dims <- vapply(sequence$H, ncol, integer(1))
  offsets <- c(0L, cumsum(dims))
  idx <- lapply(seq_len(n), function(t) seq.int(offsets[t] + 1L, offsets[t + 1L]))
  precision <- matrix(0, sum(dims), sum(dims))
  information <- numeric(sum(dims))
  initial_precision <- solve(as.matrix(sequence$C0))
  precision[idx[[1L]], idx[[1L]]] <- initial_precision
  information[idx[[1L]]] <- as.numeric(initial_precision %*% sequence$m0)
  if (n > 1L) for (t in 2:n) {
    g <- as.matrix(sequence$G[[t]])
    qi <- solve(as.matrix(sequence$Q[[t]]))
    prev <- idx[[t - 1L]]
    cur <- idx[[t]]
    precision[prev, prev] <- precision[prev, prev] + crossprod(g, qi %*% g)
    precision[cur, cur] <- precision[cur, cur] + qi
    precision[prev, cur] <- precision[prev, cur] - t(g) %*% qi
    precision[cur, prev] <- precision[cur, prev] - qi %*% g
  }
  for (t in seq_len(n)) {
    h <- as.matrix(sequence$H[[t]])
    y <- as.numeric(sequence$y[[t]])
    r <- as.numeric(sequence$R[[t]])
    if (!length(y)) next
    if (any(!is.finite(r) | r <= 0)) stop("Observation variances must be positive.")
    precision[idx[[t]], idx[[t]]] <- precision[idx[[t]], idx[[t]]] + crossprod(h, h / r)
    information[idx[[t]]] <- information[idx[[t]]] + as.numeric(crossprod(h, y / r))
  }
  covariance <- solve(precision)
  mean <- as.numeric(covariance %*% information)
  list(
    mean = mean, covariance = covariance, precision = precision,
    smooth_mean = lapply(idx, function(i) mean[i]),
    smooth_cov = lapply(idx, function(i) covariance[i, i, drop = FALSE]),
    lag_cov_next = lapply(seq_len(n), function(t) {
      if (t == n) matrix(numeric(), 0L, 0L) else covariance[idx[[t]], idx[[t + 1L]], drop = FALSE]
    }),
    state_dim = dims
  )
}

# Expected innovation scatter from the full joint posterior, using a selection
# matrix rather than the production lag-covariance expansion.
model_audit_gaussian_innovation <- function(reference, sequence, t) {
  dims <- reference$state_dim
  offsets <- c(0L, cumsum(dims))
  prev <- seq.int(offsets[t - 1L] + 1L, offsets[t])
  cur <- seq.int(offsets[t] + 1L, offsets[t + 1L])
  a <- matrix(0, dims[t], sum(dims))
  a[, prev] <- -as.matrix(sequence$G[[t]])
  a[, cur] <- diag(dims[t])
  mu <- as.numeric(a %*% reference$mean)
  a %*% reference$covariance %*% t(a) + tcrossprod(mu)
}

# Deterministic small fixtures for the serial diagnostic harness. These are
# synthetic, have no link to article observations, and retain changing horizons.
model_audit_gaussian_constants <- function(mode = "keep", max_iter = 2L) {
  out <- ndlm_theory_constants(seed = 20261205L)
  for (nm in c("df_t", "df_s1", "df_s2", "df_s67", "df_discrep", "df_trans", "df_covs")) out[[nm]] <- 0.999
  out$lambda <- 0.98
  out$forecast_transfer_mode <- mode
  out$kalman_backend <- "r"
  out$max_iter <- max_iter
  out$min_total_iters <- max_iter
  out$n_draws <- 12L
  out$forecast_iw_epsilon0 <- 8
  out$stabilization$cov_eig_floor <- 1e-12
  out$stabilization$cov_eig_cap <- 1e10
  out$stabilization$cov_diag_jitter <- 0
  out$stabilization$sigma_update_damping <- 1
  out
}

model_audit_gaussian_inputs <- function() {
  tt <- seq_len(12L)
  g <- matrix(c(1.15, 1.21, 1.27, 1.31, 1.25, 1.28, 1.32, 1.36), 4L, 2L)
  n <- matrix(c(1.12, 1.17, NA, NA, 1.22, 1.27, NA, NA, 1.18, 1.23, NA, NA), 4L, 3L)
  y <- 1 + 0.02 * tt + 0.05 * sin(tt)
  list(T = 12L, y = y, retros = list(usgs = y, glofas = y + 0.08, nws = y - 0.04),
       X = cbind(sin(tt / 3), cos(tt / 4)),
       X_future = cbind(sin((12 + 1:4) / 3), cos((12 + 1:4) / 4)),
       forecast = list(glofas = rowMeans(g), nws = c(rowMeans(n[1:2, , drop = FALSE]), NA_real_, NA_real_),
         glofas_members = g, nws_members = n,
         K_vec = c(nws = 2L, glofas = 4L), K_overlap = 2L, K_max = 4L,
         K_cap = 4L, nws_len = 2L, glofas_len = 4L))
}
