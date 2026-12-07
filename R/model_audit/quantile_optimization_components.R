# Baseline measurement support only. No quantile algorithm is replaced here.
qoc_sources <- c("R/model_audit/quantile_structured_candidate.R",
  "R/model_audit/quantile_stable_moments.R", "R/model_audit/quantile_factor_engine.R")

qoc_parse <- function(args) {
  allowed <- c("source-root", "output-dir", "phase", "baseline-summary")
  if (!length(args) || length(args) %% 2L) stop("Use --key value pairs.")
  out <- list(phase = "w1")
  seen <- character()
  for (i in seq.int(1L, length(args), by = 2L)) {
    key <- sub("^--", "", args[i])
    if (!startsWith(args[i], "--") || !key %in% allowed || key %in% seen) stop("Unknown or duplicate option: ", args[i])
    out[[key]] <- args[i + 1L]
    seen <- c(seen,key)
  }
  if (is.null(out[["source-root"]]) || is.null(out[["output-dir"]]) ||
      !out$phase %in% c("w1", "w2", "all")) stop("Explicit --source-root, --output-dir and valid --phase are required.")
  if (out$phase == "w2" && is.null(out[["baseline-summary"]])) stop("W2 requires --baseline-summary from a passing matched W1.")
  out
}

qoc_environment <- function(root) {
  # Each version owns its complete dependency environment. No lookup into another
  # sourced version is needed. Explicit non-base imports retain the source's
  # normal attached-package resolution without inheriting another version.
  e <- new.env(parent = baseenv()); e$head <- utils::head; e$tail <- utils::tail
  e$setNames <- stats::setNames
  for (path in qoc_sources) sys.source(file.path(root, path), envir = e, keep.source = TRUE)
  e
}

qoc_top_function <- function(path, name, envir) {
  tree <- parse(path, keep.source = TRUE)
  matches <- vapply(as.list(tree), function(x) is.call(x) && length(x) == 3L &&
    identical(x[[1L]], as.name("<-")) && identical(x[[2L]], as.name(name)) &&
    is.call(x[[3L]]) && identical(x[[3L]][[1L]], as.name("function")), logical(1))
  if (sum(matches) != 1L) stop("Expected one exact top-level function owner: ", name)
  eval(tree[[which(matches)]][[3L]], envir)
}

qoc_fixture <- function(root, e, p0, family = "exal") {
  # Execute only the fixture definition from the existing check runner, never
  # its top-level execution, file writes or numerical suites.
  fn <- qoc_top_function(file.path(root, "scripts/run_quantile_factor_engine_checks.R"), "fixture", e)
  f <- fn(family = family)
  f$p0 <- p0; f$bounds <- e$qsc_native_support(p0); f$prior_bounds <- f$bounds
  f$prior_g <- c(0, .08 * diff(f$bounds), 8)
  f$source_id <- sprintf("component_%s_p%02d", family, round(100*p0))
  f
}

qoc_instrument <- function(e) {
  names <- c("qsc_validate_stats", "qsc_make_stats", "qsc_member_stats", "qsc_combine_stats",
    "qsc_native_support", "qsc_constants", "qsc_terms", "qsc_gig_logmass", "qsc_gig_centered",
    "qsc_gig", "qsc_legendre", "qsc_branch_breaks", "qsc_update", "qfe_gamma_prior",
    "qfe_hash", "qfe_new_factor", "qfe_assert_factor", "qfe_assert_result", "qfe_commit_result",
    "qfe_gig_draw", "qfe_draw", "qsm_tn_moments")
  counter <- new.env(parent = emptyenv())
  wrap <- function(name, original) {
    force(name); force(original)
    function(...) {
      counter[[name]] <- counter[[name]] + 1L
      original(...)
    }
  }
  for (name in names) {
    if (!is.function(e[[name]])) stop("Missing measured baseline function: ", name)
    counter[[name]] <- 0L; e[[name]] <- wrap(name, e[[name]])
  }
  list(reset = function() { for (name in names) counter[[name]] <- 0L; invisible(NULL) },
    counts = function() as.list(counter, all.names = TRUE))
}

qoc_rng <- function() {
  if (exists(".Random.seed", .GlobalEnv, inherits = FALSE)) get(".Random.seed", .GlobalEnv) else NULL
}

qoc_repeat <- function(fun, batch = 1L, repetitions = 5L, seed = NULL) {
  if (repetitions != 5L || length(batch) != 1L || batch < 1L || batch != floor(batch)) stop("Five warm repetitions and a positive integer batch are required.")
  run <- function() { for (j in seq_len(batch)) value <- fun(); value }
  if (!is.null(seed)) set.seed(seed)
  warm <- run()
  samples <- vector("list", repetitions)
  for (i in seq_len(repetitions)) {
    if (!is.null(seed)) set.seed(seed)
    before <- proc.time(); value <- run(); after <- proc.time()
    elapsed <- after - before
    samples[[i]] <- list(repetition = i, batch = batch,
      elapsed_seconds = unname(elapsed[["elapsed"]]), user_seconds = unname(elapsed[["user.self"]]),
      system_seconds = unname(elapsed[["sys.self"]]),
      identical_to_warmup = identical(value, warm))
  }
  seconds <- vapply(samples, `[[`, numeric(1), "elapsed_seconds")
  list(repetitions = samples, batch = batch, warmup_runs = 1L,
    median_seconds_per_call = stats::median(seconds)/batch,
    minimum_seconds_per_call = min(seconds)/batch, maximum_seconds_per_call = max(seconds)/batch,
    timer_resolution_warning = any(seconds <= .001),
    all_repeats_identical = all(vapply(samples, `[[`, logical(1), "identical_to_warmup")))
}

qoc_sampler_setup <- function(e) {
  # Qualified lexical prefix of qfe_gig_draw, stopping before the rejection loop.
  # Positive psi is mandatory: its early psi=0 branch would draw Gamma values.
  fn <- e$qfe_gig_draw; statements <- as.list(body(fn))[-1L]
  hit <- which(vapply(statements, function(x) is.call(x) && identical(x[[1L]], as.name("while")), logical(1)))
  if (length(hit) != 1L || hit <= 1L) stop("Conditional sampler lexical prefix changed.")
  prefix <- statements[seq_len(hit - 1L)]
  result <- quote(list(mode = mode, scale = scale, aa = aa, bb = bb, knots = knots, envelope = e))
  body(fn) <- as.call(c(list(as.name("{")),
    list(quote(if (psi <= 0) stop("Measured setup requires positive psi; no RNG branch is executed."))), prefix, list(result)))
  attr(fn, "prefix_statement_count") <- length(prefix)
  fn
}

qoc_direct_kernel <- function(f, sigma, gamma) {
  # Independent expected Gaussian + original-v exponential + normalized priors.
  # This path retains observation/member rows and does not call qsc_terms/stats.
  logg <- log(2) + stats::pnorm(-abs(gamma), log.p = TRUE) + gamma^2/2
  p <- if (gamma < 0) 1 - (1-f$p0)*exp(-logg) else f$p0*exp(-logg)
  A <- (1-2*p)/(p*(1-p)); B <- 2/(p*(1-p)); D <- if (gamma > 0) gamma/(1-p) else gamma/p
  n <- f$nn; r <- f$y[seq_len(n)] - f$exps[seq_len(n)]
  r2 <- r^2 + f$exps2[seq_len(n)] - f$exps[seq_len(n)]^2
  s <- f$sts; s2 <- f$sts2; v <- f$uts; iv <- f$inv.uts
  if (isTRUE(f$Climate_Center)) {
    idx <- n + seq_len(f$k_forecast)
    r <- c(r, as.numeric(f$ensembles_j - f$exps[idx]))
    r2 <- c(r2, as.numeric((f$ensembles_j - f$exps[idx])^2 + f$exps2[idx] - f$exps[idx]^2))
    s <- c(s, as.numeric(f$sts_f)); s2 <- c(s2, as.numeric(f$sts2_f))
    v <- c(v, as.numeric(f$uts_f)); iv <- c(iv, as.numeric(f$inv.uts_f))
  }
  raw_prior <- function(g) stats::dt((g-f$prior_g[1])/f$prior_g[2],f$prior_g[3])/f$prior_g[2]
  prior_mass <- stats::integrate(raw_prior,f$prior_bounds[1],f$prior_bounds[2],rel.tol=1e-11)
  lp <- log(raw_prior(gamma)) - log(prior_mass$value)
  expected_square <- r2*iv - 2*A*r + A^2*v - 2*sigma*D*(r*s*iv-A*s) + sigma^2*D^2*s2*iv
  value <- lp -(f$prior_s[1]+1)*log(sigma)-f$prior_s[2]/sigma -
    length(r)*log(sigma*B)/2 -sum(expected_square)/(2*sigma*B) -
    length(r)*log(sigma)-sum(v)/sigma
  list(value=value,prior_normalization_error=prior_mass$abs.error/prior_mass$value)
}
