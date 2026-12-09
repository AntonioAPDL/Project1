# Audit-only original-v exAL scale--shape coordinate candidate.
#
# Authority: q(gamma) q(sigma | gamma), with inverse-gamma(a_sigma,b_sigma)
# sigma prior (b_sigma is its scale), and an injected native-gamma log prior.
# This module is independent of qm3_* and does not select or alter any fitter.
# Reference equations: Article-Q-DESN---Version-2 ce54c280153723f97a2ad46dce33cedefbd8a505,
# qdesn-supplement.tex:417--497. Numerical implementation below is local.

qsc_authority <- function() "audit_only_original_v_structured_candidate_v1"

qsc_validate_stats <- function(stats) {
  keys <- c("N", "sum_r2_inv", "sum_r", "sum_v", "sum_sr_inv", "sum_s", "sum_s2_inv")
  if (!is.list(stats) || any(!keys %in% names(stats)) ||
      any(!vapply(stats[keys], function(x) is.numeric(x) && length(x) == 1L && is.finite(x), logical(1L)))) {
    stop("Malformed original-v sufficient statistics.", call. = FALSE)
  }
  if (stats$N <= 0 || stats$sum_v <= 0 || stats$sum_r2_inv < 0 ||
      stats$sum_s < 0 || stats$sum_s2_inv < 0) {
    stop("Invalid original-v sufficient-statistic signs.", call. = FALSE)
  }
  gram <- matrix(c(stats$sum_r2_inv, stats$sum_r, stats$sum_sr_inv,
                   stats$sum_r, stats$sum_v, stats$sum_s,
                   stats$sum_sr_inv, stats$sum_s, stats$sum_s2_inv), 3L, 3L)
  # This is sum w E[(r,v,s)(r,v,s)'/v]. Diagonal rescaling avoids
  # accepting an incoherent small block merely because another entry is large.
  floor_scale <- .Machine$double.eps * max(1, diag(gram))
  diagonal_scale <- sqrt(pmax(diag(gram), floor_scale))
  scaled_gram <- gram / outer(diagonal_scale, diagonal_scale)
  eigenvalues <- eigen(scaled_gram, symmetric = TRUE, only.values = TRUE)$values
  gram_tolerance <- 256 * .Machine$double.eps * max(1, abs(eigenvalues))
  if (any(!is.finite(eigenvalues)) || min(eigenvalues) < -gram_tolerance) {
    stop("Original-v sufficient statistics have an incoherent non-PSD aggregate Gram matrix.", call. = FALSE)
  }
  stats$gram_diagnostics <- list(scaled_min_eigenvalue = min(eigenvalues),
    numerical_tolerance = gram_tolerance, accepted_roundoff = min(eigenvalues) < 0,
    diagonal_scale = diagonal_scale)
  stats
}

qsc_make_stats <- function(y, eta_mean, eta_var, v_mean, inv_v_mean,
                           s_mean, s2_mean, weights = NULL) {
  inputs <- lapply(list(y = y, eta_mean = eta_mean, eta_var = eta_var,
                       v_mean = v_mean, inv_v_mean = inv_v_mean,
                       s_mean = s_mean, s2_mean = s2_mean), as.numeric)
  n <- length(inputs$y)
  if (!n || any(lengths(inputs) != n) || any(!is.finite(unlist(inputs)))) {
    stop("All observation moment vectors must have the same positive length and be finite.", call. = FALSE)
  }
  if (any(inputs$eta_var < 0) || any(inputs$v_mean <= 0) || any(inputs$inv_v_mean <= 0) ||
      any(inputs$s_mean < 0) || any(inputs$s2_mean < inputs$s_mean^2 - 1e-12) ||
      any(inputs$v_mean * inputs$inv_v_mean < 1 - 1e-10)) {
    stop("Observation moments are not coherent positive-v/half-normal moments.", call. = FALSE)
  }
  if (is.null(weights)) weights <- rep(1, n)
  weights <- as.numeric(weights)
  if (length(weights) != n || any(!is.finite(weights)) || any(weights <= 0)) {
    stop("Observation weights must be positive finite values of the observation length.", call. = FALSE)
  }
  r <- inputs$y - inputs$eta_mean
  r2 <- r^2 + inputs$eta_var
  qsc_validate_stats(list(
    N = sum(weights), sum_r2_inv = sum(weights * r2 * inputs$inv_v_mean),
    sum_r = sum(weights * r), sum_v = sum(weights * inputs$v_mean),
    sum_sr_inv = sum(weights * inputs$s_mean * r * inputs$inv_v_mean),
    sum_s = sum(weights * inputs$s_mean),
    sum_s2_inv = sum(weights * inputs$s2_mean * inputs$inv_v_mean),
    observation_rows = n, augmentation = "original_v", authority = qsc_authority()
  ))
}

qsc_member_stats <- function(ensembles, eta_mean, eta_var, v_mean, inv_v_mean,
                             s_mean, s2_mean) {
  ensembles <- as.matrix(ensembles)
  h <- nrow(ensembles); members <- ncol(ensembles)
  if (!h || !members || length(eta_mean) != h || length(eta_var) != h) {
    stop("Member observations require h by member matrices and h state moments.", call. = FALSE)
  }
  local <- list(v_mean = v_mean, inv_v_mean = inv_v_mean, s_mean = s_mean, s2_mean = s2_mean)
  if (any(!vapply(local, function(x) identical(dim(as.matrix(x)), dim(ensembles)), logical(1L)))) {
    stop("Every member latent-moment matrix must match the ensemble matrix.", call. = FALSE)
  }
  out <- qsc_make_stats(as.numeric(ensembles), rep(as.numeric(eta_mean), members),
    rep(as.numeric(eta_var), members), as.numeric(v_mean), as.numeric(inv_v_mean),
    as.numeric(s_mean), as.numeric(s2_mean))
  out$member_layout <- list(horizon = h, members = members, order = "column_major_time_within_member")
  out
}

qsc_combine_stats <- function(...) {
  sets <- list(...)
  if (!length(sets)) stop("At least one statistic block is required.", call. = FALSE)
  sets <- lapply(sets, qsc_validate_stats)
  keys <- c("N", "sum_r2_inv", "sum_r", "sum_v", "sum_sr_inv", "sum_s", "sum_s2_inv")
  out <- setNames(lapply(keys, function(k) sum(vapply(sets, `[[`, numeric(1L), k))), keys)
  out$augmentation <- "original_v"; out$authority <- qsc_authority()
  out$combined_blocks <- length(sets)
  qsc_validate_stats(out)
}

qsc_native_support <- function(p0) {
  if (length(p0) != 1L || !is.finite(p0) || p0 <= 0 || p0 >= 1) stop("p0 must lie in (0,1).", call. = FALSE)
  log_g <- function(x) log(2) + stats::pnorm(-abs(x), log.p = TRUE) + x^2 / 2
  c(stats::uniroot(function(x) log_g(x) - log1p(-p0), c(-1000, 0), tol = 1e-12)$root,
    stats::uniroot(function(x) log_g(x) - log(p0), c(0, 1000), tol = 1e-12)$root)
}

qsc_constants <- function(p0, gamma) {
  gamma <- as.numeric(gamma)
  log_g <- log(2) + stats::pnorm(-abs(gamma), log.p = TRUE) + gamma^2 / 2
  p <- ifelse(gamma < 0, 1 - (1 - p0) * exp(-log_g), p0 * exp(-log_g))
  if (any(!is.finite(p)) || any(p <= 0 | p >= 1)) stop("gamma is outside the native exAL support.", call. = FALSE)
  A <- (1 - 2 * p) / (p * (1 - p)); B <- 2 / (p * (1 - p))
  D <- ifelse(gamma > 0, gamma / (1 - p), gamma / p)
  # The expression above has the continuous value D=0 at gamma=0.
  list(A = A, B = B, D = D, p = p)
}

qsc_terms <- function(gamma, stats, p0, a_sigma, b_sigma, log_prior_gamma) {
  stats <- qsc_validate_stats(stats)
  if (length(gamma) != 1L || !is.finite(gamma) ||
      length(a_sigma) != 1L || !is.finite(a_sigma) || a_sigma <= 0 ||
      length(b_sigma) != 1L || !is.finite(b_sigma) || b_sigma <= 0 || !is.function(log_prior_gamma)) {
    stop("Invalid structured-coordinate parameters.", call. = FALSE)
  }
  z <- qsc_constants(p0, gamma)
  chi <- 2 * b_sigma + 2 * stats$sum_v +
    (stats$sum_r2_inv - 2 * z$A * stats$sum_r + z$A^2 * stats$sum_v) / z$B
  psi <- z$D^2 * stats$sum_s2_inv / z$B
  cross <- z$D * (stats$sum_sr_inv - z$A * stats$sum_s) / z$B
  lp <- as.numeric(log_prior_gamma(gamma))
  if (length(lp) != 1L || is.na(lp) || lp == Inf || !is.finite(chi) || chi <= 0 ||
      !is.finite(psi) || psi < 0 || !is.finite(cross)) stop("Invalid structured GIG kernel or gamma prior.", call. = FALSE)
  log_shape <- -stats$N * log(z$B) / 2
  list(nu = -a_sigma - 1.5 * stats$N, chi = chi, psi = psi,
    cross = cross, log_shape = log_shape, log_prior_gamma = lp,
    log_c = lp + log_shape + cross, A = z$A, B = z$B, D = z$D, gamma = gamma)
}

qsc_joint_log_kernel <- function(sigma, gamma, stats, p0, a_sigma, b_sigma,
                                  log_prior_gamma, integration_support = NULL) {
  if (length(sigma) != 1L || !is.finite(sigma) || sigma <= 0) return(-Inf)
  if (!is.null(integration_support) && (gamma <= integration_support[1L] || gamma >= integration_support[2L])) return(-Inf)
  t <- qsc_terms(gamma, stats, p0, a_sigma, b_sigma, log_prior_gamma)
  # Native measure d sigma d gamma. The IG normalizing constant is omitted
  # here only; reported expected log priors below include it.
  t$log_c + (t$nu - 1) * log(sigma) - (t$chi / sigma + t$psi * sigma) / 2
}

qsc_gig_validate <- function(nu, chi, psi) {
  if (any(lengths(list(nu, chi, psi)) != 1L) || any(!is.finite(c(nu, chi, psi))) || chi <= 0 || psi < 0 || (psi == 0 && nu >= 0)) {
    stop("GIG requires finite nu, chi>0, psi>=0, and nu<0 when psi=0.", call. = FALSE)
  }
}

qsc_inverse_gamma_power <- function(shape, beta, r) {
  if (shape <= r) return(Inf)
  if (r == -1) return(shape / beta)
  if (r == 1) return(beta / (shape - 1))
  if (r == 2) return((beta / (shape - 1)) * (beta / (shape - 2)))
  exp(r * log(beta) + lgamma(shape - r) - lgamma(shape))
}

# Centered, curvature-scaled log-sigma integration is the explicit numerical
# fallback. This is not a Bessel clamp or a change from small positive psi to IG.
qsc_gig_centered <- function(nu, chi, psi, rel.tol = 1e-9, powers = c(-1, 1, 2)) {
  qsc_gig_validate(nu, chi, psi)
  if (psi == 0) {
    alpha <- -nu; beta <- chi / 2
    values <- vapply(powers, function(r) qsc_inverse_gamma_power(alpha, beta, r), numeric(1L))
    elog <- log(beta) - digamma(alpha)
    log_mass <- lgamma(alpha) - alpha * log(beta)
    entropy <- alpha + log(beta) + lgamma(alpha) - (alpha + 1) * digamma(alpha)
    algebra_entropy <- log_mass - (nu - 1) * elog + chi * (alpha / beta) / 2
    return(list(log_mass = log_mass, E_log_sigma = elog, entropy = entropy,
      algebra_entropy = algebra_entropy, entropy_identity_error = abs(entropy - algebra_entropy),
      powers = setNames(values, as.character(powers)),
      numerical_error = 0, backend = "exact_inverse_gamma"))
  }
  z <- sqrt(chi) * sqrt(psi)
  magnitude <- max(abs(nu), z)
  root <- magnitude * sqrt((nu / magnitude)^2 + (z / magnitude)^2)
  log_mode <- if (nu <= 0) log(chi) - log(root - nu) else log(root + nu) - log(psi)
  # Near nu=0 with tiny positive psi the log-density has a broad plateau;
  # an uncapped curvature scale would make that mass numerically invisible.
  scale <- min(1 / sqrt(root), max(1, abs(log(chi) - log(psi)) + 1))
  aa <- exp(log(chi) - log_mode); bb <- exp(log(psi) + log_mode)
  if (any(!is.finite(c(root, log_mode, scale, aa, bb))) || root <= 0) stop("Could not center the GIG integral.", call. = FALSE)
  log_ratio <- function(x) {
    d <- scale * x
    ans <- -0.5 * (aa * (expm1(-d) + d) + bb * (expm1(d) - d))
    ans[!is.finite(ans)] <- -Inf
    pmin(ans, 0)
  }
  lower <- -8; upper <- 8
  target <- log(rel.tol) - 14
  for (i in seq_len(30L)) {
    if (log_ratio(lower) <= target && log_ratio(upper) <= target) break
    if (log_ratio(lower) > target) lower <- lower * 1.5
    if (log_ratio(upper) > target) upper <- upper * 1.5
  }
  if (log_ratio(lower) > target || log_ratio(upper) > target) stop("GIG integration tails were not resolved.", call. = FALSE)
  integral <- function(fun) {
    weighted <- function(x) {
      w <- exp(log_ratio(x)); out <- fun(x) * w
      out[w == 0 & !is.finite(out)] <- 0
      out
    }
    a <- stats::integrate(weighted, lower, 0,
      rel.tol = rel.tol, abs.tol = rel.tol / 100, subdivisions = 300L, stop.on.error = TRUE)
    b <- stats::integrate(weighted, 0, upper,
      rel.tol = rel.tol, abs.tol = rel.tol / 100, subdivisions = 300L, stop.on.error = TRUE)
    list(value = a$value + b$value, abs.error = a$abs.error + b$abs.error)
  }
  den <- integral(function(x) rep(1, length(x)))
  lx <- integral(identity)
  lr <- integral(log_ratio)
  if (!is.finite(den$value) || den$value <= 0) stop("Invalid centered GIG mass.", call. = FALSE)
  anchor <- nu * log_mode - (aa + bb) / 2
  log_mass <- anchor + log(scale) + log(den$value)
  powers <- as.numeric(powers)
  # A tilted numerator can peak far outside the base-density bounds. Each
  # requested power therefore receives its own centered mass and tail search.
  tilted <- lapply(powers, function(r) qsc_gig_centered(nu + r, chi, psi,
    rel.tol = rel.tol, powers = numeric()))
  old_log_powers <- if (length(tilted)) vapply(tilted, function(x)
    x$log_mass - log_mass, numeric(1L)) else numeric()
  # Evaluate the change of anchors through the base centered kernel instead
  # of subtracting two large absolute log masses.
  log_powers <- if (length(tilted)) vapply(seq_along(tilted), function(i) {
    x <- tilted[[i]]
    powers[i] * x$log_sigma_mode +
      log_ratio((x$log_sigma_mode - log_mode) / scale) +
      x$centered_log_mass - (log(scale) + log(den$value))
  }, numeric(1L)) else numeric()
  power_values <- exp(log_powers)
  relative_error <- den$abs.error / den$value
  if (length(tilted)) relative_error <- max(relative_error,
    vapply(tilted, `[[`, numeric(1L), "numerical_error"))
  elog <- log_mode + scale * lx$value / den$value
  expected_log_ratio <- lr$value / den$value
  entropy <- log(scale) + log(den$value) - expected_log_ratio + elog
  entropy_error <- den$abs.error / den$value +
    (lr$abs.error + abs(expected_log_ratio) * den$abs.error) / den$value +
    scale * (lx$abs.error + abs(lx$value / den$value) * den$abs.error) / den$value
  list(log_mass = log_mass,
    E_log_sigma = elog, entropy = entropy, E_log_ratio = expected_log_ratio,
    entropy_numerical_error = entropy_error,
    centered_log_mass = log(scale) + log(den$value),
    powers = setNames(power_values, as.character(powers)),
    log_powers = setNames(log_powers, as.character(powers)),
    absolute_mass_difference_log_powers = setNames(old_log_powers, as.character(powers)),
    power_log_cancellation_difference = setNames(log_powers - old_log_powers, as.character(powers)),
    numerical_error = max(relative_error, entropy_error),
    tail_log_ratio = c(lower = log_ratio(lower), upper = log_ratio(upper)),
    centered_bounds = c(lower, upper), log_sigma_mode = log_mode, log_sigma_scale = scale,
    tilted_integrals = setNames(tilted, as.character(powers)))
}

qsc_gig_logmass <- function(nu, chi, psi, rel.tol = 1e-9) {
  qsc_gig_validate(nu, chi, psi)
  if (psi == 0) return(structure(lgamma(-nu) + nu * log(chi / 2), backend = "exact_inverse_gamma", used_fallback = FALSE, numerical_error = 0))
  z <- sqrt(chi) * sqrt(psi)
  scaled <- suppressWarnings(besselK(z, nu = abs(nu), expon.scaled = TRUE))
  mass <- log(2) + nu * (log(chi) - log(psi)) / 2 + log(scaled) - z
  if (is.finite(scaled) && scaled > 0 && is.finite(mass)) {
    return(structure(mass, backend = "scaled_bessel", used_fallback = FALSE, numerical_error = 0))
  }
  fallback <- qsc_gig_centered(nu, chi, psi, rel.tol = rel.tol, powers = numeric())
  structure(fallback$log_mass, backend = "centered_log_sigma_integral", used_fallback = TRUE,
    numerical_error = fallback$numerical_error, integration = fallback)
}

qsc_gig <- function(nu, chi, psi, rel.tol = 1e-9,
                    absolute_crosscheck_tolerance = NULL) {
  qsc_gig_validate(nu, chi, psi)
  if (!is.null(absolute_crosscheck_tolerance) &&
      (!is.numeric(absolute_crosscheck_tolerance) || length(absolute_crosscheck_tolerance) != 1L ||
       !is.finite(absolute_crosscheck_tolerance) || absolute_crosscheck_tolerance <= 0))
    stop("The absolute log-mass crosscheck tolerance must be one positive finite number.", call. = FALSE)
  if (psi == 0) {
    shape <- -nu; beta <- chi / 2
    moment <- function(r) qsc_inverse_gamma_power(shape, beta, r)
    log_mass <- lgamma(shape) - shape * log(beta)
    es <- moment(1); ei <- moment(-1); es2 <- moment(2)
    elog <- log(beta) - digamma(shape)
    algebra_entropy <- log_mass - (nu - 1) * elog + chi * ei / 2
    entropy <- shape + log(beta) + lgamma(shape) - (shape + 1) * digamma(shape)
    return(list(log_mass = log_mass, E_sigma = es, E_inv_sigma = ei,
      E_sigma2 = es2, E_log_sigma = elog, entropy = entropy,
      algebra_entropy = algebra_entropy, entropy_identity_error = abs(entropy - algebra_entropy),
      entropy_identity_relative_error = abs(entropy - algebra_entropy) / max(1, abs(entropy), abs(algebra_entropy)),
      backend = "exact_inverse_gamma", used_fallback = FALSE, numerical_error = 0,
      parameters = c(nu = nu, chi = chi, psi = psi),
      bessel_logmass = NA_real_, logmass_crosscheck_error = 0,
      active_logmass_crosscheck_error = 0, crosscheck_tolerance = 0,
      fallback_reason = "",
      moment_exists = c(E_sigma = shape > 1, E_sigma2 = shape > 2)))
  }
  z <- sqrt(chi) * sqrt(psi)
  orders <- nu + c(0, -1, 1, 2)
  scaled <- suppressWarnings(besselK(z, nu = abs(orders), expon.scaled = TRUE))
  log_mass <- log(2) + nu * (log(chi) - log(psi)) / 2 + log(scaled[1L]) - z
  bessel_logmass <- log_mass
  finite_bessel_mass <- is.finite(scaled[1L]) && scaled[1L] > 0 && is.finite(log_mass)
  fast <- all(is.finite(scaled) & scaled > 0) && is.finite(log_mass)
  fallback_reason <- if (fast) "" else if (!finite_bessel_mass) {
    "nonfinite_scaled_bessel_logmass"
  } else "nonfinite_scaled_bessel_power_values"
  # Direct integration of log(sigma) avoids noisy large-order Bessel finite
  # differences. The same single centered pass supplies all moments on fallback.
  ints <- qsc_gig_centered(nu, chi, psi, rel.tol = rel.tol,
    powers = if (fast) numeric() else c(-1, 1, 2))
  original_crosscheck_error <- if (finite_bessel_mass) abs(bessel_logmass - ints$log_mass) else NA_real_
  crosscheck_tolerance <- max(10 * rel.tol, 64 * .Machine$double.eps *
    max(1, abs(ints$log_mass), if (finite_bessel_mass) abs(bessel_logmass) else 0))
  # The outer gamma quadrature can require stricter absolute agreement than
  # the relative roundoff allowance for an extremely large log mass. Select
  # the existing centered conditional law when either check fails; do not
  # relax the outer gate, discard tail nodes, or change the GIG distribution.
  # With no explicit absolute budget, retain the previous public behavior.
  exceeds_absolute_budget <- !is.null(absolute_crosscheck_tolerance) &&
    original_crosscheck_error > absolute_crosscheck_tolerance
  if (fast && (original_crosscheck_error > crosscheck_tolerance || exceeds_absolute_budget)) {
    fast <- FALSE
    fallback_reason <- if (exceeds_absolute_budget && original_crosscheck_error <= crosscheck_tolerance)
      "bessel_centered_absolute_logmass_budget" else "bessel_centered_logmass_disagreement"
  }
  if (fast) {
    logs <- c(-1, 1, 2) * (log(chi) - log(psi)) / 2 + log(scaled[-1L]) - log(scaled[1L])
    values <- exp(logs)
    fast <- all(is.finite(values) & values > 0)
    if (!fast) fallback_reason <- "nonfinite_scaled_bessel_moments"
  }
  if (!fast) {
    if (!length(ints$powers)) ints <- qsc_gig_centered(nu, chi, psi, rel.tol = rel.tol, powers = c(-1, 1, 2))
    log_mass <- ints$log_mass; values <- unname(ints$powers)
  }
  ei <- values[1L]; es <- values[2L]; es2 <- values[3L]; elog <- ints$E_log_sigma
  algebra_entropy <- log_mass - (nu - 1) * elog + (chi * ei + psi * es) / 2
  entropy <- ints$entropy
  if (any(!is.finite(c(log_mass, es, ei, es2, elog, entropy)))) stop("GIG moments or entropy are unresolved.", call. = FALSE)
  list(log_mass = log_mass, E_sigma = es, E_inv_sigma = ei,
    E_sigma2 = es2, E_log_sigma = elog, entropy = entropy,
    algebra_entropy = algebra_entropy, entropy_identity_error = abs(entropy - algebra_entropy),
    entropy_identity_relative_error = abs(entropy - algebra_entropy) / max(1, abs(entropy), abs(algebra_entropy)),
    backend = if (fast) "scaled_bessel_with_centered_logmoment" else "centered_log_sigma_integral",
    used_fallback = !fast, numerical_error = ints$numerical_error,
    parameters = c(nu = nu, chi = chi, psi = psi),
    integration = ints, bessel_logmass = bessel_logmass,
    logmass_crosscheck_error = original_crosscheck_error,
    active_logmass_crosscheck_error = abs(log_mass - ints$log_mass),
    crosscheck_tolerance = crosscheck_tolerance, fallback_reason = fallback_reason)
}

qsc_legendre <- function(order) {
  order <- as.integer(order)
  if (length(order) != 1L || !is.finite(order) || order < 2L) stop("Quadrature order must be at least two.", call. = FALSE)
  i <- seq_len(order - 1L); off <- i / sqrt(4 * i^2 - 1)
  J <- matrix(0, order, order)
  J[cbind(i, i + 1L)] <- off; J[cbind(i + 1L, i)] <- off
  eig <- eigen(J, symmetric = TRUE); idx <- order(eig$values)
  list(nodes = eig$values[idx], weights = 2 * eig$vectors[1L, idx]^2)
}

qsc_branch_breaks <- function(a, b, log_density) {
  width <- b - a
  fractions <- sort(unique(c(seq(0.025, 0.975, length.out = 25L), stats::plogis(seq(-18, 18, by = 1.5)))))
  x <- a + width * fractions
  val <- vapply(x, log_density, numeric(1L)); finite <- is.finite(val)
  if (!any(finite)) stop("A gamma branch has no finite probe density.", call. = FALSE)
  peak <- max(val[finite])
  maxima <- which(finite & val >= c(-Inf, head(val, -1L)) & val >= c(tail(val, -1L), -Inf) & val >= peak - 45)
  maxima <- unique(c(which.max(val), maxima))
  maxima <- maxima[order(val[maxima], decreasing = TRUE)]
  maxima <- head(maxima, 4L)
  breaks <- a + width * c(0, .01, .1, .5, .9, .99, 1)
  modes <- list()
  for (j in maxima) {
    bracket <- c(if (j == 1L) a else x[j - 1L], if (j == length(x)) b else x[j + 1L])
    opt <- stats::optimize(function(g) {
      v <- log_density(g); if (is.finite(v)) -v else .Machine$double.xmax / 100
    }, bracket, tol = max(width * 1e-11, 1e-13))
    mode <- opt$minimum
    h <- min(width * 1e-4, (mode - a) / 4, (b - mode) / 4)
    curvature <- if (is.finite(h) && h > 0) {
      (log_density(mode + h) - 2 * log_density(mode) + log_density(mode - h)) / h^2
    } else NA_real_
    sd <- if (is.finite(curvature) && curvature < 0) sqrt(-1 / curvature) else diff(bracket) / 4
    sd <- max(sd, width * 1e-10)
    breaks <- c(breaks, pmax(a, pmin(b, mode + sd * c(-12, -6, -3, -1, 0, 1, 3, 6, 12))))
    modes[[length(modes) + 1L]] <- c(mode = mode, scale = sd, curvature = curvature)
  }
  breaks <- sort(unique(breaks))
  # Full native branch endpoints are panel bounds, never density evaluation nodes.
  list(breaks = breaks, modes = modes, integration_measure = "native_gamma")
}

qsc_update <- function(stats, p0, a_sigma, b_sigma, log_prior_gamma,
                        integration_support = qsc_native_support(p0),
                        prior_support = qsc_native_support(p0),
                        orders = c(8L, 16L, 32L), tolerance = 1e-7) {
  stats <- qsc_validate_stats(stats)
  integration_support <- as.numeric(integration_support); prior_support <- as.numeric(prior_support)
  native <- qsc_native_support(p0)
  if (length(integration_support) != 2L || any(!is.finite(integration_support)) ||
      integration_support[1L] >= integration_support[2L] ||
      integration_support[1L] < native[1L] - 1e-10 || integration_support[2L] > native[2L] + 1e-10 ||
      length(prior_support) != 2L || any(!is.finite(prior_support)) || prior_support[1L] >= prior_support[2L] ||
      integration_support[1L] < prior_support[1L] || integration_support[2L] > prior_support[2L]) {
    stop("Integration support must be an ordered subset of native and declared prior support.", call. = FALSE)
  }
  orders <- as.integer(orders)
  if (!length(orders) || any(!is.finite(orders)) || any(orders < 2L) || any(diff(orders) <= 0) ||
      length(tolerance) != 1L || !is.finite(tolerance) || tolerance <= 0) stop("Invalid refinement controls.", call. = FALSE)
  inner_tol <- min(1e-9, tolerance / 20)
  term_at <- function(g) qsc_terms(g, stats, p0, a_sigma, b_sigma, log_prior_gamma)
  log_density <- function(g) {
    t <- term_at(g)
    if (!is.finite(t$log_c)) return(-Inf)
    t$log_c + as.numeric(qsc_gig_logmass(t$nu, t$chi, t$psi, rel.tol = inner_tol))
  }
  cut <- sort(unique(c(integration_support, 0)))
  cut <- cut[cut >= integration_support[1L] & cut <= integration_support[2L]]
  geometry <- lapply(seq_len(length(cut) - 1L), function(i) {
    g <- qsc_branch_breaks(cut[i], cut[i + 1L], log_density)
    g$branch <- if (cut[i + 1L] <= 0) "negative" else "positive"
    g
  })
  # Canonical engine inputs have plain scalar fields. Keep the original row
  # builder for accepted named/attributed scalars, whose attributes can affect
  # data.frame columns and row names. This inspects no prior callback.
  plain_scalar <- function(x) is.numeric(x) && length(x) == 1L && is.null(attributes(x))
  plain_grid <- !is.object(stats) && all(vapply(list(p0, a_sigma, b_sigma,
    stats$N, stats$sum_r2_inv, stats$sum_r, stats$sum_v,
    stats$sum_sr_inv, stats$sum_s, stats$sum_s2_inv), plain_scalar, logical(1L)))
  if (plain_grid) {
    # Entry and geometry have validated these canonical frozen statistics.
    terms_validated <- function(gamma, stats, p0, a_sigma, b_sigma, log_prior_gamma) {
      if (length(gamma) != 1L || !is.finite(gamma) ||
          length(a_sigma) != 1L || !is.finite(a_sigma) || a_sigma <= 0 ||
          length(b_sigma) != 1L || !is.finite(b_sigma) || b_sigma <= 0 || !is.function(log_prior_gamma)) {
        stop("Invalid structured-coordinate parameters.", call. = FALSE)
      }
      z <- qsc_constants(p0, gamma)
      chi <- 2 * b_sigma + 2 * stats$sum_v +
        (stats$sum_r2_inv - 2 * z$A * stats$sum_r + z$A^2 * stats$sum_v) / z$B
      psi <- z$D^2 * stats$sum_s2_inv / z$B
      cross <- z$D * (stats$sum_sr_inv - z$A * stats$sum_s) / z$B
      lp <- as.numeric(log_prior_gamma(gamma))
      if (length(lp) != 1L || is.na(lp) || lp == Inf || !is.finite(chi) || chi <= 0 ||
          !is.finite(psi) || psi < 0 || !is.finite(cross)) stop("Invalid structured GIG kernel or gamma prior.", call. = FALSE)
      log_shape <- -stats$N * log(z$B) / 2
      list(nu = -a_sigma - 1.5 * stats$N, chi = chi, psi = psi,
        cross = cross, log_shape = log_shape, log_prior_gamma = lp,
        log_c = lp + log_shape + cross, A = z$A, B = z$B, D = z$D, gamma = gamma)
    }
    term_at <- function(g) terms_validated(g, stats, p0, a_sigma, b_sigma, log_prior_gamma)
  }
  active_panels <- sum(vapply(geometry, function(branch)
    sum(branch$breaks[-1L] > branch$breaks[-length(branch$breaks)]), numeric(1L)))
  previous <- NULL; diagnostics <- list(); final <- NULL
  for (ii in seq_along(orders)) {
    rule <- qsc_legendre(orders[ii]); rows <- list()
    node_capacity <- length(rule$nodes) * active_panels
    use_columns <- plain_grid && is.finite(node_capacity) && node_capacity <= .Machine$integer.max
    if (use_columns) {
      node_capacity <- as.integer(node_capacity); row_index <- 0L
      # The final indexed write must extend each column as rbind did. R's
      # growth flag is serialized into immutable factor IDs even though
      # identical() ignores it; allocating at full length loses that flag.
      buffer_capacity <- max(0L, node_capacity - 1L)
      columns <- list(
        gamma = numeric(buffer_capacity), branch = character(buffer_capacity), panel = integer(buffer_capacity),
        quadrature_weight = numeric(buffer_capacity), log_quadrature_weight = numeric(buffer_capacity),
        log_target = numeric(buffer_capacity), log_mass = numeric(buffer_capacity),
        nu = numeric(buffer_capacity), chi = numeric(buffer_capacity), psi = numeric(buffer_capacity),
        A = numeric(buffer_capacity), B = numeric(buffer_capacity), D = numeric(buffer_capacity),
        cross = numeric(buffer_capacity), log_c = numeric(buffer_capacity), log_prior_gamma = numeric(buffer_capacity),
        E_sigma = numeric(buffer_capacity), E_inv_sigma = numeric(buffer_capacity),
        E_sigma2 = numeric(buffer_capacity), E_log_sigma = numeric(buffer_capacity),
        H_sigma_given_gamma = numeric(buffer_capacity), gig_backend = character(buffer_capacity),
        H_sigma_given_gamma_algebra = numeric(buffer_capacity),
        conditional_entropy_identity_error = numeric(buffer_capacity),
        conditional_entropy_identity_relative_error = numeric(buffer_capacity),
        gig_fallback = logical(buffer_capacity), gig_error = numeric(buffer_capacity),
        bessel_logmass = numeric(buffer_capacity), logmass_crosscheck_error = numeric(buffer_capacity),
        active_logmass_crosscheck_error = numeric(buffer_capacity), gig_fallback_reason = character(buffer_capacity))
    }
    for (branch in geometry) for (j in seq_len(length(branch$breaks) - 1L)) {
      a <- branch$breaks[j]; b <- branch$breaks[j + 1L]
      if (b <= a) next
      gamma <- (a + b) / 2 + (b - a) * rule$nodes / 2
      weight <- (b - a) * rule$weights / 2
      for (k in seq_along(gamma)) {
        t <- term_at(gamma[k]); gig <- qsc_gig(t$nu, t$chi, t$psi, rel.tol = inner_tol,
          absolute_crosscheck_tolerance = tolerance)
        if (use_columns) {
          row_index <- row_index + 1L
          columns$gamma[row_index] <- gamma[k]
          columns$branch[row_index] <- branch$branch
          columns$panel[row_index] <- j
          columns$quadrature_weight[row_index] <- weight[k]
          columns$log_quadrature_weight[row_index] <- log(weight[k])
          columns$log_target[row_index] <- t$log_c + gig$log_mass
          columns$log_mass[row_index] <- gig$log_mass
          columns$nu[row_index] <- t$nu
          columns$chi[row_index] <- t$chi
          columns$psi[row_index] <- t$psi
          columns$A[row_index] <- t$A
          columns$B[row_index] <- t$B
          columns$D[row_index] <- t$D
          columns$cross[row_index] <- t$cross
          columns$log_c[row_index] <- t$log_c
          columns$log_prior_gamma[row_index] <- t$log_prior_gamma
          columns$E_sigma[row_index] <- gig$E_sigma
          columns$E_inv_sigma[row_index] <- gig$E_inv_sigma
          columns$E_sigma2[row_index] <- gig$E_sigma2
          columns$E_log_sigma[row_index] <- gig$E_log_sigma
          columns$H_sigma_given_gamma[row_index] <- gig$entropy
          columns$gig_backend[row_index] <- gig$backend
          columns$H_sigma_given_gamma_algebra[row_index] <- gig$algebra_entropy
          columns$conditional_entropy_identity_error[row_index] <- gig$entropy_identity_error
          columns$conditional_entropy_identity_relative_error[row_index] <- gig$entropy_identity_relative_error
          columns$gig_fallback[row_index] <- gig$used_fallback
          columns$gig_error[row_index] <- gig$numerical_error
          columns$bessel_logmass[row_index] <- gig$bessel_logmass
          columns$logmass_crosscheck_error[row_index] <- gig$logmass_crosscheck_error
          columns$active_logmass_crosscheck_error[row_index] <- gig$active_logmass_crosscheck_error
          columns$gig_fallback_reason[row_index] <- gig$fallback_reason
        } else rows[[length(rows) + 1L]] <- data.frame(
          gamma = gamma[k], branch = branch$branch, panel = j,
          quadrature_weight = weight[k], log_quadrature_weight = log(weight[k]),
          log_target = t$log_c + gig$log_mass, log_mass = gig$log_mass,
          nu = t$nu, chi = t$chi, psi = t$psi,
          A = t$A, B = t$B, D = t$D, cross = t$cross, log_c = t$log_c,
          log_prior_gamma = t$log_prior_gamma,
          E_sigma = gig$E_sigma, E_inv_sigma = gig$E_inv_sigma,
          E_sigma2 = gig$E_sigma2, E_log_sigma = gig$E_log_sigma,
          H_sigma_given_gamma = gig$entropy, gig_backend = gig$backend,
          H_sigma_given_gamma_algebra = gig$algebra_entropy,
          conditional_entropy_identity_error = gig$entropy_identity_error,
          conditional_entropy_identity_relative_error = gig$entropy_identity_relative_error,
          gig_fallback = gig$used_fallback, gig_error = gig$numerical_error,
          bessel_logmass = gig$bessel_logmass,
          logmass_crosscheck_error = gig$logmass_crosscheck_error,
          active_logmass_crosscheck_error = gig$active_logmass_crosscheck_error,
          gig_fallback_reason = gig$fallback_reason,
          stringsAsFactors = FALSE)
      }
    }
    grid <- if (use_columns) {
      if (row_index != node_capacity) stop("Internal quadrature column capacity mismatch.", call. = FALSE)
      # Match rbind.data.frame's names, row.names, class attribute order as
      # well as compact automatic row names; factor hashes serialize attributes.
      structure(columns, row.names = .set_row_names(node_capacity), class = "data.frame")
    } else do.call(rbind, rows)
    if (is.null(grid) || !nrow(grid) || any(!is.finite(grid$log_target)) || any(grid$quadrature_weight <= 0)) {
      stop("Structured quadrature has invalid nodes; no nodes were silently removed.", call. = FALSE)
    }
    grid$log_weight <- grid$log_target + grid$log_quadrature_weight
    anchor <- max(grid$log_weight); mass <- sum(exp(grid$log_weight - anchor))
    logZ <- anchor + log(mass); grid$normalized_weight <- exp(grid$log_weight - logZ)
    grid$weight <- grid$normalized_weight
    w <- grid$normalized_weight; avg <- function(x) sum(w * x)
    es <- avg(grid$E_sigma); ei <- avg(grid$E_inv_sigma); el <- avg(grid$E_log_sigma)
    es2 <- avg(grid$E_sigma2)
    raw_variance <- es2 - es^2
    variance_roundoff_tolerance <- 128 * .Machine$double.eps * max(1, es2, es^2)
    if (!is.finite(raw_variance) || raw_variance < -variance_roundoff_tolerance) {
      stop("Structured scale variance is materially negative or nonfinite.", call. = FALSE)
    }
    variance_clipped <- raw_variance < 0
    ep_sig <- a_sigma * log(b_sigma) - lgamma(a_sigma) - (a_sigma + 1) * el - b_sigma * ei
    ep_gam <- avg(grid$log_prior_gamma)
    entropy_gamma <- logZ - avg(grid$log_target)
    entropy_conditional <- avg(grid$H_sigma_given_gamma)
    algebra_entropy <- logZ - avg(grid$log_c + (grid$nu - 1) * grid$E_log_sigma -
      (grid$chi * grid$E_inv_sigma + grid$psi * grid$E_sigma) / 2)
    entropy <- entropy_gamma + entropy_conditional
    entropy_identity_error <- abs(entropy - algebra_entropy)
    entropy_identity_relative_error <- entropy_identity_error / max(1, abs(entropy), abs(algebra_entropy))
    moments <- list(
      E.sigma = es, E.inv.sigma = ei, E.gam = avg(grid$gamma),
      E.c2.invb.absgam2.sigma = avg(grid$D^2 * grid$E_sigma / grid$B),
      E.c.invb.absgam = avg(grid$D / grid$B),
      E.c.a.invb.absgam = avg(grid$D * grid$A / grid$B),
      E.a2.invb.inv.sigma = avg(grid$A^2 * grid$E_inv_sigma / grid$B),
      E.invb.inv.sigma = avg(grid$E_inv_sigma / grid$B),
      E.a.invb.inv.sigma = avg(grid$A * grid$E_inv_sigma / grid$B),
      E.log.sig.b = avg(grid$E_log_sigma + log(grid$B)),
      E.log.sig = el, E.log.B = avg(log(grid$B)),
      E.prior.sig.gam = ep_sig + ep_gam,
      E.log.prior.sigma = ep_sig, E.log.prior.gamma = ep_gam,
      V.gam = avg((grid$gamma - avg(grid$gamma))^2),
      V.sigma = if (variance_clipped) 0 else raw_variance)
    branch_mass <- c(negative = sum(w[grid$branch == "negative"]), positive = sum(w[grid$branch == "positive"]))
    check <- c(log_normalizer = logZ, entropy = entropy, branch_mass, unlist(moments))
    if (any(!is.finite(check))) stop("A required structured moment or entropy is nonfinite.", call. = FALSE)
    err <- if (is.null(previous)) Inf else max(abs(check - previous) / pmax(1, abs(check), abs(previous)))
    gig_error <- max(grid$gig_error)
    active_crosscheck_error <- max(grid$active_logmass_crosscheck_error)
    original_crosscheck_error <- max(c(0, grid$logmass_crosscheck_error[is.finite(grid$logmass_crosscheck_error)]))
    converged <- !is.null(previous) && is.finite(err) && err <= tolerance && gig_error <= tolerance &&
      is.finite(active_crosscheck_error) && active_crosscheck_error <= tolerance
    diagnostics[[ii]] <- data.frame(order = orders[ii], nodes = nrow(grid),
      log_normalizer = logZ, negative_mass = branch_mass[1L], positive_mass = branch_mass[2L],
      refinement_error = err, max_gig_error = gig_error, fallback_nodes = sum(grid$gig_fallback),
      max_original_bessel_logmass_crosscheck_error = original_crosscheck_error,
      max_active_logmass_crosscheck_error = active_crosscheck_error,
      nonfinite_bessel_logmass_nodes = sum(!is.finite(grid$bessel_logmass)),
      entropy_identity_error = entropy_identity_error,
      entropy_identity_relative_error = entropy_identity_relative_error,
      max_conditional_entropy_identity_relative_error = max(grid$conditional_entropy_identity_relative_error),
      raw_sigma_variance = raw_variance, variance_roundoff_tolerance = variance_roundoff_tolerance,
      sigma_variance_roundoff_clipped = variance_clipped,
      converged = converged, stringsAsFactors = FALSE)
    final <- list(moments = moments, grid = grid, branch_mass = branch_mass,
      log_normalizer = logZ, entropy = entropy, entropy_gamma = entropy_gamma,
      algebra_entropy = algebra_entropy, entropy_identity_error = entropy_identity_error,
      entropy_identity_relative_error = entropy_identity_relative_error,
      entropy_sigma_given_gamma = entropy_conditional, diagnostics = do.call(rbind, diagnostics),
      variance_diagnostics = list(raw_sigma_variance = raw_variance,
        roundoff_tolerance = variance_roundoff_tolerance,
        roundoff_clipped = variance_clipped, sigma_second_moment = es2),
      converged = converged, refinement_error = err, tolerance = tolerance,
      factorization = "structured_qgamma_qsigma_given_gamma", authority = qsc_authority(),
      augmentation = "original_v", integration_support = integration_support,
      prior_support = prior_support, p0 = p0, a_sigma = a_sigma, b_sigma = b_sigma,
      statistics = stats, geometry = geometry, integration_measure = "native_gamma_positive_panel_quadrature",
      kernel_constants = "omits IG normalization and parameter-independent likelihood constants",
      convergence_scope = "quadrature_and_conditional_integrals_only_not_cavi_or_full_posterior")
    if (converged) break
    previous <- check
  }
  final$status <- if (final$converged) "converged" else "inconclusive_refinement"
  class(final) <- c("qsc_audit_structured_factor", "list")
  final
}

qsc_as_legacy <- function(factor, allow_inconclusive = FALSE) {
  if (!inherits(factor, "qsc_audit_structured_factor") || !identical(factor$authority, qsc_authority())) {
    stop("The legacy field adapter accepts only this audit candidate factor.", call. = FALSE)
  }
  if (length(allow_inconclusive) != 1L || !is.logical(allow_inconclusive) || is.na(allow_inconclusive)) {
    stop("allow_inconclusive must be one explicit logical value.", call. = FALSE)
  }
  exploratory_override <- !isTRUE(factor$converged) && isTRUE(allow_inconclusive)
  if (!isTRUE(factor$converged) && !exploratory_override) {
    stop("Unconverged quadrature cannot be adapted without explicit exploratory override.", call. = FALSE)
  }
  # There is deliberately no Hess.LD, E.theta, Gaussian draw law or seed
  # variance: these moments and the retained conditional-GIG grid define q.
  c(factor$moments, list(entrop = factor$entropy, factorization = factor$factorization,
    authority = factor$authority, audit_only = TRUE, quadrature_converged = factor$converged,
    adapter_status = if (exploratory_override) "exploratory_inconclusive_override" else "converged_factor",
    exploratory_override = exploratory_override, variance_diagnostics = factor$variance_diagnostics,
    structured = list(grid = factor$grid, integration_support = factor$integration_support,
      prior_support = factor$prior_support, parameterization = "sigma^(nu-1) exp[-(chi/sigma+psi*sigma)/2]",
      log_normalizer = factor$log_normalizer)))
}
