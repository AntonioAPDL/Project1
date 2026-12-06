# Opt-in original-v AL/exAL factor engine. Source after
# quantile_structured_candidate.R and quantile_stable_moments.R.
# No driver, prior, installed package, or default selector is changed here.

qfe_version <- function() "original_v_complete_factor_engine_v1"
qfe_hash <- function(x) {
  if (!requireNamespace("digest", quietly = TRUE)) stop("The factor engine requires digest.", call. = FALSE)
  digest::digest(x, algo = "sha256", serialize = TRUE, serializeVersion = 2L)
}
qfe_factor <- function(x) {
  if (is.list(x) && !is.null(x$factor_metadata)) x <- x$factor_metadata
  x
}

qfe_assert_factor <- function(x, committed = FALSE) {
  x <- qfe_factor(x)
  if (!inherits(x, "qfe_factor") || !identical(x$schema_version, 1L) ||
      !identical(x$payload_hash, qfe_hash(x$payload)) ||
      !identical(x$factor_id, paste0("qfe-", x$payload_hash)) ||
      !isTRUE(x$payload$converged)) stop("Missing, altered, or unresolved complete scale factor.", call. = FALSE)
  if (committed && !x$commit_status %in% c("committed", "initialization")) {
    stop("A draw/consumer requires an explicitly committed complete factor.", call. = FALSE)
  }
  if (x$commit_status %in% c("committed", "initialization")) {
    record <- list(factor_id = x$factor_id, previous_commit = x$parent_commit_id,
      iteration = x$commit_iteration, update_count = x$update_count, status = x$commit_status)
    if (!identical(x$commit_id, qfe_hash(record))) stop("Committed factor metadata was altered.", call. = FALSE)
  }
  if (!identical(x$moments, x$payload$moments) || !identical(x$entropy, x$payload$entropy)) {
    stop("Scale-factor summaries do not match their immutable payload.", call. = FALSE)
  }
  invisible(x)
}

qfe_gamma_prior <- function(prior_g, prior_support) {
  prior_g <- as.numeric(prior_g); prior_support <- as.numeric(prior_support)
  if (length(prior_g) != 3L || any(!is.finite(prior_g)) || any(prior_g[2:3] <= 0) ||
      length(prior_support) != 2L || any(!is.finite(prior_support)) || diff(prior_support) <= 0) {
    stop("Invalid fixed truncated-t gamma prior.", call. = FALSE)
  }
  location <- prior_g[1L]; scale <- prior_g[2L]; df <- prior_g[3L]
  lo <- prior_support[1L]; hi <- prior_support[2L]
  a <- (lo - location) / scale; b <- (hi - location) / scale
  logdiff <- function(x, y) if (!is.finite(x) || y >= x) -Inf else x + log(-expm1(y - x))
  logz <- if (a >= 0) {
    logdiff(stats::pt(a, df, lower.tail = FALSE, log.p = TRUE), stats::pt(b, df, lower.tail = FALSE, log.p = TRUE))
  } else logdiff(stats::pt(b, df, log.p = TRUE), stats::pt(a, df, log.p = TRUE))
  # A wide scale or a remote, short support interval makes subtraction of
  # neighboring t CDFs inaccurate. Normalize that same prior directly on gamma.
  direct <- !is.finite(logz) || (b - a) <= 1e-3 * max(1, abs(a), abs(b))
  numerical_error <- 0
  raw <- function(g) stats::dt((g - location) / scale, df = df, log = TRUE) - log(scale)
  if (direct) {
    anchor <- raw(min(max(location, lo), hi))
    z <- stats::integrate(function(g) exp(raw(g) - anchor), lo, hi,
      rel.tol = 1e-11, abs.tol = 1e-12, subdivisions = 300L, stop.on.error = TRUE)
    if (!is.finite(z$value) || z$value <= 0) stop("The fixed gamma prior could not be normalized.", call. = FALSE)
    logz <- anchor + log(z$value); numerical_error <- z$abs.error / z$value
  }
  log_density <- function(g) {
    ans <- raw(g) - logz
    ans[g <= lo | g >= hi] <- -Inf
    ans
  }
  list(log_density = log_density, specification = list(type = "truncated_student_t",
    parameters = prior_g, support = prior_support, log_normalizer = logz,
    normalization_backend = if (direct) "native_gamma_integral" else "log_t_cdf_difference",
    numerical_error = numerical_error))
}

qfe_eta_variance <- function(mean, second) {
  mean <- as.numeric(mean); second <- as.numeric(second)
  if (length(mean) != length(second) || !length(mean) || any(!is.finite(c(mean, second)))) {
    stop("State first/second moments have incompatible lengths or nonfinite entries.", call. = FALSE)
  }
  v <- second - mean^2
  tol <- 128 * .Machine$double.eps * pmax(1, abs(second), mean^2)
  if (any(v < -tol)) stop("State residual uncertainty is materially negative.", call. = FALSE)
  pmax(v, 0)
}

qfe_new_factor <- function(payload) {
  hash <- qfe_hash(payload)
  structure(list(schema_version = 1L, factor_id = paste0("qfe-", hash), payload_hash = hash,
    payload = payload, moments = payload$moments, entropy = payload$entropy,
    factorization = payload$factorization, commit_status = "candidate", commit_id = NULL,
    update_count = 0L, commit_iteration = NA_integer_, parent_factor_id = NULL), class = c("qfe_factor", "list"))
}

qfe_from_stats <- function(stats, p0, prior_g, prior_s, bounds,
                           prior_bounds = bounds, family = c("exal", "al"),
                           source_id = "source1", orders = c(8L, 16L, 32L), tolerance = 1e-7,
                           policy = list(damping = 1, draw_phase = "frozen_loop_exit")) {
  family <- match.arg(family); stats <- qsc_validate_stats(stats)
  prior_s <- as.numeric(prior_s)
  if (length(prior_s) != 2L || any(!is.finite(prior_s)) || any(prior_s <= 0) ||
      length(source_id) != 1L || is.na(source_id) || !nzchar(source_id)) stop("Invalid fixed prior or source ID.", call. = FALSE)
  if (!is.list(policy) || !is.null(policy$damping) && !identical(as.numeric(policy$damping), 1) ||
      !is.null(policy$draw_phase) && !identical(policy$draw_phase, "frozen_loop_exit")) {
    stop("Only complete-factor commits and frozen loop-exit draws are supported; summary damping/refresh is unsupported.", call. = FALSE)
  }
  if (family == "exal") {
    gamma_prior <- qfe_gamma_prior(prior_g, prior_bounds)
    math <- qsc_update(stats, p0, prior_s[1L], prior_s[2L], gamma_prior$log_density,
      integration_support = bounds, prior_support = prior_bounds, orders = orders, tolerance = tolerance)
    legacy <- qsc_as_legacy(math)
    moments <- math$moments; entropy <- math$entropy
    factorization <- math$factorization
    prior <- list(sigma = prior_s, gamma = gamma_prior$specification)
  } else {
    if (!exists("qsm_ig_factor", mode = "function")) stop("Source quantile_stable_moments.R before using the AL IG factor.", call. = FALSE)
    z <- qsc_constants(p0, 0)
    alpha <- prior_s[1L] + 1.5 * stats$N
    beta <- prior_s[2L] + stats$sum_v +
      (stats$sum_r2_inv - 2 * z$A * stats$sum_r + z$A^2 * stats$sum_v) / (2 * z$B)
    math <- qsm_ig_factor(alpha, beta, prior_shape = prior_s[1L], prior_scale = prior_s[2L])
    moments <- list(E.sigma = math$E_sigma, E.inv.sigma = math$E_inv_sigma, E.gam = 0,
      E.c2.invb.absgam2.sigma = 0, E.c.invb.absgam = 0, E.c.a.invb.absgam = 0,
      E.a2.invb.inv.sigma = z$A^2 * math$E_inv_sigma / z$B,
      E.invb.inv.sigma = math$E_inv_sigma / z$B,
      E.a.invb.inv.sigma = z$A * math$E_inv_sigma / z$B,
      E.log.sig.b = math$E_log_sigma + log(z$B), E.log.sig = math$E_log_sigma,
      E.log.B = log(z$B), E.prior.sig.gam = math$E_log_prior_sigma,
      E.log.prior.sigma = math$E_log_prior_sigma, E.log.prior.gamma = 0,
      V.gam = 0, V.sigma = math$Var_sigma)
    entropy <- math$entropy; factorization <- "al_point_gamma_inverse_gamma_sigma"
    prior <- list(sigma = prior_s, gamma = list(type = "point_mass", value = 0,
      unused_legacy_parameters = as.numeric(prior_g), continuous_gamma_prior_term = FALSE))
  }
  if (any(!is.finite(unlist(moments))) || !is.finite(entropy)) stop("A required factor moment does not exist or is nonfinite.", call. = FALSE)
  payload <- list(engine = qfe_version(), family = family, source_id = as.character(source_id),
    p0 = as.numeric(p0), augmentation = "original_v", factorization = factorization,
    prior = prior, integration_support = as.numeric(bounds), prior_support = as.numeric(prior_bounds),
    prior_id = qfe_hash(list(family = family, p0 = p0, prior = prior,
      integration_support = as.numeric(bounds), prior_support = as.numeric(prior_bounds))),
    statistics = stats, statistics_id = qfe_hash(stats), math = math,
    moments = moments, entropy = entropy, converged = TRUE, policy = policy,
    inference_scope = "one_frozen_original_v_scale_shape_coordinate",
    draw_law = if (family == "exal") "quadrature_nodal_gamma_then_exact_conditional_GIG" else "point_gamma_then_exact_inverse_gamma",
    kernel_constants = "omits IG normalization and parameter-independent likelihood constants")
  qfe_new_factor(payload)
}

qfe_update <- function(y, nn, prior_g, prior_s, exps, exps2, sts, sts2, uts, inv.uts,
                        p0, bounds, prior_bounds = bounds, family = c("exal", "al"),
                        Climate_Center = FALSE, ensembles_j = NULL, num_mem_j = NULL,
                        k_forecast = NULL, sts_f = NULL, sts2_f = NULL,
                        uts_f = NULL, inv.uts_f = NULL, source_id = "source1",
                        iteration = NA_integer_, previous_factor = NULL,
                        orders = c(8L, 16L, 32L), tolerance = 1e-7,
                        policy = list(damping = 1, draw_phase = "frozen_loop_exit")) {
  family <- match.arg(family)
  raw_nn <- suppressWarnings(as.numeric(nn))
  if (length(raw_nn)!=1L || !is.finite(raw_nn) || raw_nn!=floor(raw_nn))
    stop("nn must be an integer historical count.", call. = FALSE)
  nn <- as.integer(raw_nn)
  if (length(nn) != 1L || is.na(nn) || nn < 1L) stop("nn must be a positive historical count.", call. = FALSE)
  inputs <- lapply(list(y = y, exps = exps, exps2 = exps2, sts = sts, sts2 = sts2, uts = uts, inv.uts = inv.uts), as.numeric)
  if (any(lengths(inputs) < nn)) stop("Historical moment arrays are shorter than nn.", call. = FALSE)
  take <- seq_len(nn)
  history <- qsc_make_stats(inputs$y[take], inputs$exps[take],
    qfe_eta_variance(inputs$exps[take], inputs$exps2[take]), inputs$uts[take], inputs$inv.uts[take],
    if (family == "al") rep(0, nn) else inputs$sts[take],
    if (family == "al") rep(0, nn) else inputs$sts2[take])
  all_stats <- history
  if (isTRUE(Climate_Center)) {
    k_forecast <- as.integer(k_forecast); num_mem_j <- as.integer(num_mem_j)
    if (length(k_forecast) != 1L || length(num_mem_j) != 1L || anyNA(c(k_forecast, num_mem_j)) ||
        k_forecast < 1L || num_mem_j < 1L || !identical(dim(as.matrix(ensembles_j)), c(k_forecast, num_mem_j))) {
      stop("Forecast ensembles must match their declared horizon and member count.", call. = FALSE)
    }
    idx <- nn + seq_len(k_forecast)
    if (length(exps) < max(idx) || length(exps2) < max(idx)) stop("Forecast state moments are missing.", call. = FALSE)
    zero <- matrix(0, k_forecast, num_mem_j)
    members <- qsc_member_stats(ensembles_j, as.numeric(exps)[idx],
      qfe_eta_variance(as.numeric(exps)[idx], as.numeric(exps2)[idx]),
      uts_f, inv.uts_f, if (family == "al") zero else sts_f, if (family == "al") zero else sts2_f)
    all_stats <- qsc_combine_stats(history, members)
  }
  factor <- qfe_from_stats(all_stats, p0, prior_g, prior_s, bounds, prior_bounds,
    family, source_id, orders, tolerance, policy)
  if (!is.null(previous_factor)) {
    previous_factor <- qfe_assert_factor(previous_factor)
    if (!identical(factor$payload$prior_id, previous_factor$payload$prior_id)) stop("Starting values or updates cannot redefine the fixed prior/support.", call. = FALSE)
  }
  qfe_as_legacy(factor, require_committed = FALSE)
}

qfe_as_legacy <- function(factor, require_committed = TRUE) {
  factor <- qfe_assert_factor(factor, committed = require_committed)
  c(factor$payload$moments, list(entrop = factor$payload$entropy,
    factorization = factor$payload$factorization, factor_id = factor$factor_id,
    factor_metadata = factor, factor_engine = qfe_version(), quadrature_converged = TRUE))
}

qfe_assert_result <- function(result, require_committed = TRUE) {
  factor <- qfe_assert_factor(result, committed = require_committed)
  for (name in names(factor$payload$moments)) {
    if (!identical(as.numeric(result[[name]]), as.numeric(factor$payload$moments[[name]]))) {
      stop(paste("Consumer moment overwrite detected:", name), call. = FALSE)
    }
  }
  if (!identical(as.numeric(result$entrop), as.numeric(factor$payload$entropy))) stop("Consumer entropy overwrite detected.", call. = FALSE)
  invisible(factor)
}

qfe_commit_result <- function(result, previous_factor = NULL, iteration,
                               source_id = NULL, initialization = FALSE) {
  factor <- qfe_assert_result(result, require_committed = FALSE)
  if (length(iteration) != 1L || !is.finite(iteration) || iteration < 0 || iteration != as.integer(iteration)) stop("A commit requires its actual nonnegative iteration ID.", call. = FALSE)
  if (!is.null(source_id) && !identical(as.character(source_id), factor$payload$source_id)) stop("Factor source identity changed at commit.", call. = FALSE)
  previous_count <- 0L
  if (!is.null(previous_factor)) {
    previous_factor <- qfe_assert_factor(previous_factor, committed = TRUE)
    if (!identical(previous_factor$payload$prior_id, factor$payload$prior_id) ||
        !identical(previous_factor$payload$source_id, factor$payload$source_id)) stop("A commit crossed a fixed prior or source boundary.", call. = FALSE)
    previous_count <- previous_factor$update_count
    factor$parent_factor_id <- previous_factor$factor_id
  }
  if (isTRUE(initialization) && !is.null(previous_factor)) stop("Initialization cannot replace an existing committed factor.", call. = FALSE)
  factor$update_count <- if (isTRUE(initialization)) 0L else as.integer(previous_count + 1L)
  factor$commit_iteration <- as.integer(iteration)
  factor$commit_status <- if (isTRUE(initialization)) "initialization" else "committed"
  factor$parent_commit_id <- if (is.null(previous_factor)) NULL else previous_factor$commit_id
  factor$commit_id <- qfe_hash(list(factor_id = factor$factor_id, previous_commit = factor$parent_commit_id,
    iteration = factor$commit_iteration, update_count = factor$update_count, status = factor$commit_status))
  qfe_as_legacy(factor)
}

qfe_state <- function(retain = 2L) {
  retain <- as.integer(retain)
  if (length(retain) != 1L || is.na(retain) || retain < 1L) stop("retain must be positive.", call. = FALSE)
  structure(list(schema_version = 1L, current = NULL, snapshots = list(), retain = retain,
    commit_count_total = 0L, events = list()), class = c("qfe_state", "list"))
}
qfe_event <- function(state, action, iteration, reason, factor_id) {
  state$events[[length(state$events) + 1L]] <- list(action = action, iteration = iteration,
    reason = as.character(reason), factor_id = factor_id)
  state
}
qfe_commit <- function(state, result, iteration, initialization = FALSE, reason = "coordinate_update") {
  if (!inherits(state, "qfe_state")) stop("Invalid factor lifecycle state.", call. = FALSE)
  committed <- qfe_commit_result(result, state$current, iteration, initialization = initialization)
  if (!is.null(state$current)) state$snapshots <- tail(c(state$snapshots, list(state$current)), state$retain)
  state$current <- committed$factor_metadata
  if (!isTRUE(initialization)) state$commit_count_total <- state$commit_count_total + 1L
  qfe_event(state, if (initialization) "initialize" else "commit", iteration, reason, state$current$factor_id)
}
qfe_hold <- function(state, iteration, reason = "scale_factor_hold") {
  qfe_assert_factor(state$current, committed = TRUE)
  qfe_event(state, "hold", iteration, reason, state$current$factor_id)
}
qfe_rollback <- function(state, iteration, factor_id = NULL, reason = "whole_factor_rollback") {
  if (!length(state$snapshots)) stop("No complete factor snapshot is available for rollback.", call. = FALSE)
  index <- if (is.null(factor_id)) length(state$snapshots) else {
    hits <- which(vapply(state$snapshots, function(x) identical(x$factor_id, factor_id), logical(1L)))
    if (!length(hits)) stop("Requested rollback factor is not retained.", call. = FALSE)
    tail(hits, 1L)
  }
  restored <- qfe_assert_factor(state$snapshots[[index]], committed = TRUE)
  state$current <- restored
  state$snapshots <- if (index > 1L) state$snapshots[seq_len(index - 1L)] else list()
  qfe_event(state, "rollback", iteration, reason, restored$factor_id)
}
qfe_stopping_ready <- function(state, min_updates = 1L, min_iteration = 1L) {
  if (is.null(state$current) || !length(state$events)) return(FALSE)
  qfe_assert_factor(state$current, committed = TRUE)
  e <- tail(state$events, 1L)[[1L]]
  identical(e$action, "commit") && state$current$update_count >= min_updates && e$iteration >= min_iteration
}

# Exact adaptive rejection on the strictly log-concave density of log(sigma).
# Tangents bound the density globally, including both infinite tails. No finite
# inverse-CDF window, Bessel approximation, or Gaussian draw surrogate is used.
qfe_gig_draw <- function(n, nu, chi, psi, max_proposals = max(10000L, 200L * n), max_knots = 64L) {
  n <- as.integer(n); qsc_gig_validate(nu, chi, psi)
  if (length(n) != 1L || is.na(n) || n < 1L) stop("n must be positive.", call. = FALSE)
  if (psi == 0) {
    draws <- 1 / stats::rgamma(n, shape = -nu, rate = chi / 2)
    if (any(!is.finite(draws) | draws <= 0)) stop("Inverse-gamma draws are outside representable support.", call. = FALSE)
    return(list(sigma = draws, diagnostics = list(algorithm = "exact_reciprocal_gamma", proposals = n,
      accepted = n, parameter = c(nu = nu, chi = chi, psi = psi))))
  }
  z <- sqrt(chi) * sqrt(psi); magnitude <- max(abs(nu), z)
  root <- magnitude * sqrt((nu / magnitude)^2 + (z / magnitude)^2)
  mode <- if (nu <= 0) log(chi) - log(root - nu) else log(root + nu) - log(psi)
  scale <- min(1 / sqrt(root), max(1, abs(log(chi) - log(psi)) + 1))
  aa <- exp(log(chi) - mode); bb <- exp(log(psi) + mode)
  h <- function(x) {
    d <- scale * x
    value <- -.5 * (aa * (expm1(-d) + d) + bb * (expm1(d) - d))
    value[!is.finite(value)] <- -Inf
    pmin(value, 0)
  }
  dh <- function(x) .5 * scale * (aa * expm1(-scale * x) - bb * expm1(scale * x))
  edge <- function(sign) {
    upper <- 1
    for (i in seq_len(100L)) {
      if (h(sign * upper) <= -1) break
      upper <- upper * 2
    }
    lower <- 0
    for (i in seq_len(45L)) {
      mid <- (lower + upper) / 2
      if (h(sign * mid) < -1) upper <- mid else lower <- mid
    }
    sign * (lower + upper) / 2
  }
  knots <- c(edge(-1), 0, edge(1))
  envelope <- function(knots) {
    hh <- h(knots); slopes <- dh(knots); intercepts <- hh - slopes * knots
    if (any(!is.finite(c(hh, slopes, intercepts))) || any(diff(slopes) >= 0) || slopes[1L] <= 0 || tail(slopes, 1L) >= 0) {
      stop("Could not construct a valid global GIG tangent envelope.", call. = FALSE)
    }
    cuts <- (tail(intercepts, -1L) - head(intercepts, -1L)) / (head(slopes, -1L) - tail(slopes, -1L))
    if (any(cuts < head(knots, -1L) - 1e-9) || any(cuts > tail(knots, -1L) + 1e-9) || any(diff(cuts) < 0)) {
      stop("Invalid ordered tangent intersections.", call. = FALSE)
    }
    limits <- c(-Inf, cuts, Inf)
    mass <- vapply(seq_along(knots), function(i) {
      a <- limits[i]; b <- limits[i + 1L]; s <- slopes[i]; intercept <- intercepts[i]
      if (is.infinite(a)) return(intercept + s * b - log(s))
      if (is.infinite(b)) return(intercept + s * a - log(-s))
      if (s == 0) return(intercept + log(b - a))
      intercept + s * (if (s > 0) b else a) + log(-expm1(-abs(s) * (b - a))) - log(abs(s))
    }, numeric(1L))
    if (any(!is.finite(mass))) stop("Nonfinite GIG envelope mass.", call. = FALSE)
    list(slopes = slopes, intercepts = intercepts, limits = limits, probability = exp(mass - max(mass)))
  }
  proposal <- function(e) {
    j <- sample.int(length(e$slopes), 1L, prob = e$probability)
    a <- e$limits[j]; b <- e$limits[j + 1L]; s <- e$slopes[j]
    u <- stats::runif(1L)
    while (u == 0) u <- stats::runif(1L)
    x <- if (s == 0) a + (b - a) * u else if (s > 0) {
      b + if (is.infinite(a)) log(u) / s else log1p((1 - u) * expm1(s * (a - b))) / s
    } else a + if (is.infinite(b)) log(u) / s else log1p((1 - u) * expm1(s * (b - a))) / s
    list(x = x, upper = e$intercepts[j] + s * x)
  }
  e <- envelope(knots); result <- numeric(n); accepted <- 0L; count <- 0L; worst_upper_violation <- 0
  while (accepted < n) {
    count <- count + 1L
    if (count > max_proposals) stop("GIG rejection proposal budget exhausted; no approximate replacement was used.", call. = FALSE)
    p <- proposal(e); hh <- h(p$x)
    gap <- hh - p$upper
    worst_upper_violation <- max(worst_upper_violation, gap)
    if (gap > 1e-9 * max(1, abs(hh), abs(p$upper))) stop("GIG tangent envelope failed its upper-bound check.", call. = FALSE)
    if (log(stats::runif(1L)) <= min(0, gap)) {
      accepted <- accepted + 1L; result[accepted] <- exp(mode + scale * p$x)
    } else if (length(knots) < max_knots && is.finite(hh) && all(abs(knots - p$x) > 1e-10 * (1 + abs(p$x)))) {
      knots <- sort(c(knots, p$x)); e <- envelope(knots)
    }
  }
  if (any(!is.finite(result) | result <= 0)) stop("GIG draws are outside representable positive support.", call. = FALSE)
  list(sigma = result, diagnostics = list(algorithm = "exact_log_sigma_tangent_rejection_v1",
    proposals = count, accepted = n, rejection_count = count - n, envelope_knots = length(knots),
    maximum_upper_violation = worst_upper_violation, parameter = c(nu = nu, chi = chi, psi = psi)))
}

qfe_draw <- function(factor, n, seed = NULL) {
  factor <- qfe_assert_factor(factor, committed = TRUE); n <- as.integer(n)
  if (length(n) != 1L || is.na(n) || n < 1L) stop("n must be positive.", call. = FALSE)
  caller_had_seed <- exists(".Random.seed", envir = .GlobalEnv, inherits = FALSE)
  caller_seed <- if (caller_had_seed) get(".Random.seed", envir = .GlobalEnv) else NULL
  if (!is.null(seed)) {
    if (length(seed) != 1L || !is.finite(seed)) stop("seed must be one finite value.", call. = FALSE)
    on.exit(if (caller_had_seed) assign(".Random.seed", caller_seed, envir = .GlobalEnv) else if (exists(".Random.seed", envir = .GlobalEnv, inherits = FALSE)) rm(".Random.seed", envir = .GlobalEnv), add = TRUE)
    set.seed(seed)
  }
  before <- if (exists(".Random.seed", envir = .GlobalEnv, inherits = FALSE)) get(".Random.seed", envir = .GlobalEnv) else NULL
  if (factor$payload$family == "al") {
    if (!exists("qsm_ig_draw", mode = "function")) stop("The proper IG draw backend is unavailable.", call. = FALSE)
    sigma <- qsm_ig_draw(factor$payload$math, n); gamma <- rep(0, n); index <- rep(1L, n)
    parameters <- matrix(rep(c(-factor$payload$math$shape, 2 * factor$payload$math$scale, 0), each = n), n, 3L,
      dimnames = list(NULL, c("nu", "chi", "psi")))
    diagnostics <- list(list(algorithm = "exact_reciprocal_gamma", accepted = n, proposals = n))
  } else {
    grid <- factor$payload$math$grid
    index <- sample.int(nrow(grid), n, replace = TRUE, prob = grid$normalized_weight)
    gamma <- grid$gamma[index]; sigma <- numeric(n); diagnostics <- list()
    for (j in unique(index)) {
      hit <- which(index == j); row <- grid[j, ]
      d <- qfe_gig_draw(length(hit), row$nu, row$chi, row$psi)
      sigma[hit] <- d$sigma; diagnostics[[length(diagnostics) + 1L]] <- c(list(grid_index = j), d$diagnostics)
    }
    parameters <- as.matrix(grid[index, c("nu", "chi", "psi")])
  }
  after <- get(".Random.seed", envir = .GlobalEnv)
  list(sigma = sigma, gamma = gamma, factor_id = factor$factor_id, commit_id = factor$commit_id,
    draw_factor_id = factor$factor_id, update_count = factor$update_count,
    draw_law = factor$payload$draw_law, conditional_parameters = parameters, grid_index = index,
    gamma_measure = if (factor$payload$family == "exal") "discrete_nodal_quadrature_approximation" else "point_mass_zero",
    rng = list(kind = RNGkind(), before = before, after = after, explicit_seed = seed,
      explicit_seed_preserves_caller = !is.null(seed)), diagnostics = diagnostics)
}

qfe_objective <- function(factor, stats = NULL, include_prior_normalizer = FALSE) {
  factor <- qfe_assert_factor(factor, committed = FALSE); p <- factor$payload
  if (is.null(stats)) stats <- p$statistics
  stats <- qsc_validate_stats(stats); same_stats <- identical(qfe_hash(stats), p$statistics_id)
  if (p$family == "exal") {
    prior <- qfe_gamma_prior(p$prior$gamma$parameters, p$prior_support)
    grid <- p$math$grid
    target <- vapply(seq_len(nrow(grid)), function(j) {
      t <- qsc_terms(grid$gamma[j], stats, p$p0, p$prior$sigma[1L], p$prior$sigma[2L], prior$log_density)
      t$log_c + (t$nu - 1) * grid$E_log_sigma[j] -
        (t$chi * grid$E_inv_sigma[j] + t$psi * grid$E_sigma[j]) / 2
    }, numeric(1L))
    expected <- sum(grid$normalized_weight * target); logz <- p$math$log_normalizer
  } else {
    z <- qsc_constants(p$p0, 0); alpha <- p$prior$sigma[1L] + 1.5 * stats$N
    beta <- p$prior$sigma[2L] + stats$sum_v +
      (stats$sum_r2_inv - 2 * z$A * stats$sum_r + z$A^2 * stats$sum_v) / (2 * z$B)
    expected <- -stats$N * log(z$B) / 2 - (alpha + 1) * p$moments$E.log.sig - beta * p$moments$E.inv.sigma
    logz <- -stats$N * log(z$B) / 2 + lgamma(alpha) - alpha * log(beta)
  }
  constant <- if (isTRUE(include_prior_normalizer)) p$prior$sigma[1L] * log(p$prior$sigma[2L]) - lgamma(p$prior$sigma[1L]) else 0
  expected <- expected + constant; logz <- if (same_stats) logz + constant else NA_real_
  objective <- expected + p$entropy
  list(expected_log_coordinate_kernel = expected, entropy = p$entropy, coordinate_objective = objective,
    log_normalizer = logz, normalizer_identity_error = if (same_stats) objective - logz else NA_real_,
    same_statistics = same_stats, factor_id = factor$factor_id, commit_id = factor$commit_id,
    prior_normalizer_included = isTRUE(include_prior_normalizer),
    measure = if (p$family == "al") "native_sigma_with_gamma_point_mass" else "native_sigma_gamma_differential",
    scope = "frozen_scale_shape_coordinate_not_full_dynamic_ELBO")
}

qfe_save <- function(object, path) {
  if (file.exists(path)) stop("Factor persistence requires a new output path.", call. = FALSE)
  if (inherits(object, "qfe_state")) {
    qfe_assert_factor(object$current, committed = TRUE)
    invisible(lapply(object$snapshots, qfe_assert_factor, committed = TRUE))
  } else qfe_assert_factor(object, committed = TRUE)
  envelope <- list(schema_version = 1L, engine = qfe_version(), content_hash = qfe_hash(object), object = object)
  saveRDS(envelope, path, version = 2L)
  invisible(envelope$content_hash)
}
qfe_load <- function(path) {
  x <- readRDS(path)
  if (!is.list(x) || !identical(x$schema_version, 1L) || !identical(x$engine, qfe_version()) ||
      !identical(x$content_hash, qfe_hash(x$object))) stop("Saved complete-factor identity failed.", call. = FALSE)
  if (inherits(x$object, "qfe_state")) {
    qfe_assert_factor(x$object$current, committed = TRUE)
    invisible(lapply(x$object$snapshots, qfe_assert_factor, committed = TRUE))
  } else qfe_assert_factor(x$object, committed = TRUE)
  x$object
}
