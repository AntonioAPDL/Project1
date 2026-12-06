# An independent one-dimensional integrated-posterior reference for Gaussian VB.
# theta ~ N(0,C0), V ~ IG(a0,b0), y_i | theta,V ~ N(theta,V).
model_audit_scalar_vb_reference <- function(y = c(0.8, 1.2, 1.1, 0.9, 1.3, 1.0), C0 = 2, a0 = 2, b0 = 1) {
  n <- length(y); sy <- sum(y); sy2 <- sum(y^2)
  log_kernel <- function(u) {
    v <- exp(u)
    # determinant lemma and Sherman-Morrison; integrate theta analytically.
    quadratic <- sy2 / v - C0 * sy^2 / (v * (v + n * C0))
    -a0 * u - b0 / v - 0.5 * ((n - 1) * u + log(v + n * C0) + quadratic)
  }
  center <- optimize(function(u) -log_kernel(u), c(-18, 18))$minimum
  peak <- log_kernel(center)
  weight <- function(u) exp(log_kernel(u) - peak)
  norm <- integrate(weight, -24, 24, rel.tol = 1e-10, subdivisions = 1000L)$value
  norm_variance_coordinate <- integrate(function(v) exp(log_kernel(log(v)) - peak) / v,
    0, Inf, rel.tol = 1e-10, subdivisions = 1000L)$value
  E <- function(fun) integrate(function(u) fun(exp(u)) * weight(u), -24, 24,
                               rel.tol = 1e-9, subdivisions = 1000L)$value / norm
  conditional_C <- function(v) 1 / (1 / C0 + n / v)
  conditional_m <- function(v) conditional_C(v) * sy / v
  exact_mean <- E(conditional_m)
  exact_var <- E(function(v) conditional_C(v) + conditional_m(v)^2) - exact_mean^2
  exact_v <- E(identity)
  exact_cdf <- function(z) E(function(v) pnorm(z, conditional_m(v), sqrt(v + conditional_C(v))))
  probs <- c(.025, .5, .975)
  exact_quantiles <- vapply(probs, function(p) uniroot(function(z) exact_cdf(z) - p, c(-20, 20), tol = 1e-8)$root, numeric(1))

  e <- audit_load_family("ndlm_main")
  constants <- e$ndlm_theory_constants(); constants$a_sigma <- a0; constants$b_sigma <- b0
  constants$stabilization$cov_eig_floor <- 1e-12
  constants$stabilization$cov_diag_jitter <- 0
  seq <- list(y = list(y), H = list(matrix(1, n, 1)), sources = list(rep("usgs", n)))
  shape <- a0 + n / 2; rate <- b0 + sy2 / 2
  for (iter in seq_len(1000L)) {
    sm <- e$ndlm_theory_tv_kalman_smoother_r(seq$y, seq$H, list(rep(rate / shape, n)),
      list(matrix(1)), list(matrix(0)), m0 = 0, C0 = matrix(C0), stabilization = constants$stabilization)
    update <- e$ndlm_exact_sigma_update(seq, sm, "usgs", constants)
    next_rate <- unname(update$rate[[1]])
    if (abs(next_rate - rate) <= 1e-11 * max(1, rate)) { rate <- next_rate; break }
    rate <- next_rate
  }
  sm <- e$ndlm_theory_tv_kalman_smoother_r(seq$y, seq$H, list(rep(rate / shape, n)),
    list(matrix(1)), list(matrix(0)), m0 = 0, C0 = matrix(C0), stabilization = constants$stabilization)
  final_update <- e$ndlm_exact_sigma_update(seq, sm, "usgs", constants)
  residual <- abs(final_update$rate[[1]] - rate) / max(1, abs(rate))
  m <- as.numeric(sm$smooth_mean[[1]]); C <- as.numeric(sm$smooth_cov[[1]])
  vb_v <- rate / (shape - 1)
  # Independent q(theta)q(V) predictive mixture, integrated over log(V).
  vb_log_weight <- function(u) -shape * u - rate / exp(u)
  vb_peak <- vb_log_weight(log(rate / shape))
  vb_weight <- function(u) exp(vb_log_weight(u) - vb_peak)
  vb_norm <- integrate(vb_weight, -24, 24, rel.tol = 1e-10)$value
  vb_cdf <- function(z) integrate(function(u) pnorm(z, m, sqrt(C + exp(u))) * vb_weight(u),
                                  -24, 24, rel.tol = 1e-9)$value / vb_norm
  vb_quantiles <- vapply(probs, function(p) uniroot(function(z) vb_cdf(z) - p, c(-20, 20), tol = 1e-8)$root, numeric(1))
  list(model = "independent_normal_inverse_gamma_static_gaussian", observations = y,
       reference = "analytic_theta_integration_adaptive_log_variance_quadrature",
       normalization_check = norm_variance_coordinate / norm,
       tail_mass_check = 1 - integrate(weight, -18, 18, rel.tol = 1e-10)$value / norm,
       exact = list(theta_mean = exact_mean, theta_variance = exact_var, observation_variance = exact_v,
                    predictive_quantiles = exact_quantiles),
       vb = list(theta_mean = m, theta_variance = C, observation_variance = vb_v,
                 predictive_quantiles = vb_quantiles, iterations = iter,
                 converged = is.finite(residual) && residual < 1e-10, update_relative_residual = residual),
       differences = list(theta_mean = m - exact_mean, theta_variance = C - exact_var,
                          predictive_quantiles = vb_quantiles - exact_quantiles),
       interpretation = "Measured approximation error on one fixed-model scalar case; not a certification of the adaptive full model")
}
