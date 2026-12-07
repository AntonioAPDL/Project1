# Shared mathematical primitives for the bounded quantile preparation audit.
# Definitions only: sourcing does not fit, sample, compile, or change options.

qsm_broadcast_pair <- function(x, y, labels = c("x", "y")) {
  x <- as.numeric(x); y <- as.numeric(y)
  n <- max(length(x), length(y))
  if (!length(x) || !length(y) || !length(n) ||
      !(length(x) %in% c(1L, n)) || !(length(y) %in% c(1L, n))) {
    stop(paste(labels, collapse = "/"), " must have equal lengths or a scalar input.", call. = FALSE)
  }
  list(x = rep_len(x, n), y = rep_len(y, n))
}

# For a>0, J_r(a)=integral x^r exp(-a*x-x^2/2) dx on (0,Inf).
# Integration by parts gives J_r/J_(r-1)=r/(a+J_(r+1)/J_r).
# Thus m=J_1/J_0=1/(a+2/(a+3/(...))) and J_2/J_0=m*r_2.
# Consecutive finite fractions bracket the positive infinite fraction.
qsm_tn_tail_fraction <- function(a, relative_tolerance = 2e-13,
                                  max_depth = 1024L) {
  if (length(a) != 1L || !is.finite(a) || a < 5) stop("Tail fraction requires finite a>=5.", call. = FALSE)
  evaluate <- function(depth) {
    tail <- 0; r2 <- NA_real_
    for (j in seq.int(depth, 1L)) {
      tail <- j / (a + tail)
      if (j == 2L) r2 <- tail
    }
    c(mean = tail, second = tail * r2)
  }
  depth <- 8L
  repeat {
    lo <- evaluate(depth); hi <- evaluate(depth + 1L)
    bounds <- rbind(pmin(lo, hi), pmax(lo, hi))
    midpoint <- (lo + hi) / 2
    relative_width <- max(abs(hi - lo) / pmax(abs(midpoint), .Machine$double.xmin))
    if (is.finite(relative_width) && relative_width <= relative_tolerance) break
    depth <- depth * 2L
    if (depth > max_depth) stop("Truncated-normal continued fraction did not resolve.", call. = FALSE)
  }
  list(mean = unname(midpoint[1L]), second = unname(midpoint[2L]),
    relative_bracket_width = relative_width, brackets = bounds, depth = depth)
}

# Moments of N(mu,variance) conditioned to be positive. Entropy is per row,
# in nats, against the original x measure; the caller sums it if required.
qsm_tn_moments <- function(mu, variance, relative_tolerance = 2e-13) {
  p <- qsm_broadcast_pair(mu, variance, c("mu", "variance"))
  mu <- p$x; variance <- p$y
  if (any(!is.finite(mu)) || any(!is.finite(variance)) || any(variance <= 0) ||
      length(relative_tolerance) != 1L || !is.finite(relative_tolerance) || relative_tolerance <= 0) {
    stop("TN inputs require finite mu, positive finite variance and tolerance.", call. = FALSE)
  }
  sd <- sqrt(variance); z <- mu / sd
  if (any(!is.finite(z))) stop("TN standardized means are outside the finite numerical domain.", call. = FALSE)
  log_normalizer <- stats::pnorm(z, log.p = TRUE)
  first <- second <- var_standard <- entropy <- numeric(length(z))
  backend <- rep("normal_logcdf", length(z)); depth <- integer(length(z))
  bracket <- numeric(length(z))
  tail <- z <= -5
  if (any(!tail)) {
    j <- which(!tail)
    mills <- exp(stats::dnorm(z[j], log = TRUE) - log_normalizer[j])
    first[j] <- z[j] + mills
    second[j] <- 1 + z[j] * first[j]
    var_standard[j] <- 1 - mills * first[j]
    entropy[j] <- .5 * (log(2*pi) + 1 + log(variance[j])) +
      log_normalizer[j] - .5 * z[j] * mills
  }
  for (j in which(tail)) {
    a <- -z[j]; f <- qsm_tn_tail_fraction(a, relative_tolerance)
    first[j] <- f$mean; second[j] <- f$second
    var_standard[j] <- f$second - f$mean^2
    # H(X/sd)=1-log(a+m)-E[(X/sd)^2]/2. This removes cancellation
    # of a^2 terms from the usual log-CDF entropy expression.
    entropy[j] <- .5 * log(variance[j]) + 1 - log(a + f$mean) - f$second/2
    backend[j] <- "laplace_continued_fraction"
    depth[j] <- f$depth; bracket[j] <- f$relative_bracket_width
  }
  result <- list(mean = sd * first, second = variance * second,
    variance = variance * var_standard, entropy = entropy,
    log_normalizer = log_normalizer, z = z, backend = backend,
    diagnostics = list(fraction_depth = depth, relative_bracket_width = bracket,
      relative_tolerance = relative_tolerance,
      scope = "Continued-fraction truncation bracket; not a bound on floating-point rounding"))
  if (any(!is.finite(c(result$mean, result$second, result$variance, entropy, log_normalizer))) ||
      any(result$mean <= 0) || any(result$second <= 0) || any(result$variance <= 0)) {
    stop("TN moments are unresolved or outside the finite representable domain.", call. = FALSE)
  }
  result
}

qsm_ig_entropy <- function(shape, scale) {
  if (shape < 50) return(shape + log(scale) + lgamma(shape) - (shape + 1) * digamma(shape))
  # Combining the Stirling/digamma series before evaluation avoids subtraction
  # of order shape*log(shape) terms. First omitted term is O(shape^-9).
  t <- 1 / shape
  correction <- 2*t/3 + t^2/12 - t^3/90 - t^4/120 +
    t^5/210 + t^6/252 - t^7/210 - t^8/240
  log(scale) - 1.5*log(shape) + .5*(log(2*pi) + 1) + correction
}

# Proper inverse-gamma density scale^shape/Gamma(shape) *
# sigma^(-shape-1)*exp(-scale/sigma), against d sigma.
# For the original-v AL coordinate the caller supplies shape=a0+1.5*N.
qsm_ig_factor <- function(shape, scale, prior_shape = NULL, prior_scale = NULL) {
  if (any(lengths(list(shape, scale)) != 1L) || any(!is.finite(c(shape, scale))) || shape <= 0 || scale <= 0) {
    stop("IG shape and scale must be positive finite scalars.", call. = FALSE)
  }
  if (xor(is.null(prior_shape), is.null(prior_scale))) stop("Supply both prior shape and scale, or neither.", call. = FALSE)
  if (!is.null(prior_shape) && (any(lengths(list(prior_shape, prior_scale)) != 1L) ||
      any(!is.finite(c(prior_shape, prior_scale))) || prior_shape <= 0 || prior_scale <= 0)) {
    stop("IG prior shape and scale must be positive finite scalars.", call. = FALSE)
  }
  es <- if (shape > 1) scale / (shape - 1) else Inf
  es2 <- if (shape > 2) (scale / (shape - 1)) * (scale / (shape - 2)) else Inf
  vs <- if (shape > 2) exp(2*log(scale)-2*log(shape-1)-log(shape-2)) else Inf
  ei <- shape / scale; el <- log(scale) - digamma(shape)
  ep <- if (is.null(prior_shape)) NA_real_ else prior_shape * log(prior_scale) -
    lgamma(prior_shape) - (prior_shape + 1)*el - prior_scale*ei
  out <- list(shape = as.numeric(shape), scale = as.numeric(scale),
    E_sigma = es, E_inv_sigma = ei, E_sigma2 = es2, Var_sigma = vs,
    E_log_sigma = el, Var_log_sigma = trigamma(shape), entropy = qsm_ig_entropy(shape, scale),
    E_log_prior_sigma = ep, prior_shape = prior_shape, prior_scale = prior_scale,
    moment_exists = c(E_sigma = shape > 1, E_inv_sigma = TRUE, E_sigma2 = shape > 2,
      Var_sigma = shape > 2, E_log_sigma = TRUE),
    factorization = "proper_inverse_gamma_scale", measure = "d_sigma",
    gamma_measure = "fixed_zero_if_used_for_AL; no continuous gamma prior or entropy",
    numerical_backend = if (shape < 50) "analytic_IG" else "analytic_IG_stable_entropy_series")
  class(out) <- c("qsm_inverse_gamma_factor", "list")
  out
}

qsm_ig_draw <- function(factor, n) {
  if (!inherits(factor, "qsm_inverse_gamma_factor") || length(n) != 1L ||
      !is.finite(n) || n < 1 || n > .Machine$integer.max || n != floor(n)) stop("Draws require an IG factor and positive integer n.", call. = FALSE)
  # Caller owns RNG and seed. No Gaussian approximation or variance-name alias.
  draws <- 1 / stats::rgamma(as.integer(n), shape = factor$shape, rate = factor$scale)
  if (any(!is.finite(draws)) || any(draws <= 0)) stop("IG draws exceeded the positive finite numerical domain.", call. = FALSE)
  draws
}
