#!/usr/bin/env Rscript
# Bounded component/lifecycle checks only: no driver, fit, compile or authority write.
args <- commandArgs(TRUE); cfg <- list(repo_root = getwd(), suite = "all")
i <- 1L
while (i <= length(args)) {
  if (!startsWith(args[i], "--") || i == length(args)) stop("Expected --key value")
  cfg[[gsub("-", "_", substring(args[i], 3L), fixed = TRUE)]] <- args[i + 1L]; i <- i + 2L
}
if (is.null(cfg$output_dir) || !cfg$suite %in% c("basic", "draws", "all")) stop("--output-dir and a valid --suite are required")
for (pkg in c("jsonlite", "digest")) if (!requireNamespace(pkg, quietly = TRUE)) stop("Missing package ", pkg)
repo <- normalizePath(cfg$repo_root, mustWork = TRUE); out <- normalizePath(cfg$output_dir, mustWork = FALSE)
if (file.exists(out) || dir.exists(out) || identical(out, repo) || startsWith(out, paste0(repo, "/"))) stop("Output must be a new external directory")
dir.create(out, recursive = TRUE)
sources <- c("R/model_audit/quantile_structured_candidate.R", "R/model_audit/quantile_stable_moments.R", "R/model_audit/quantile_factor_engine.R")
for (path in sources) source(file.path(repo, path))
rows <- list(); warnings_seen <- character(); summary <- file.path(out, "factor_engine_summary.json")
record <- function(id, status, scope, metrics = NULL, detail = NULL) {
  row <- list(id = id, status = status, scope = scope, metrics = metrics, detail = detail)
  rows[[length(rows) + 1L]] <<- row
  cat(jsonlite::toJSON(row, auto_unbox = TRUE, digits = 16, null = "null", na = "null"), "\n",
    file = file.path(out, "factor_engine_evidence.jsonl"), append = TRUE)
  jsonlite::write_json(list(configuration = cfg, rows = rows, warnings = warnings_seen), summary,
    pretty = TRUE, auto_unbox = TRUE, digits = 16, null = "null", na = "null")
}
emit <- function(id, scope, fun) {
  tryCatch(withCallingHandlers({
    result <- fun(); record(id, if (isTRUE(result$pass)) "pass" else "fail", scope, result$metrics, result$detail)
  }, warning = function(w) { warnings_seen <<- c(warnings_seen, paste(id, conditionMessage(w))); invokeRestart("muffleWarning") }),
  error = function(e) record(id, "error", scope, detail = list(error = conditionMessage(e), call = paste(deparse(conditionCall(e)), collapse = " "))))
}
throws <- function(fun) inherits(tryCatch({ fun(); NULL }, error = identity), "error")
fixture <- function(change = 0, family = "exal") {
  p <- .2; bounds <- qsc_native_support(p); n <- 6L; eta <- .1 * sin(seq_len(n))
  list(y = eta + c(.2, -.15, .25, .1, -.2, .35) + change * c(1, 0, 0, 0, 0, 0),
    nn = n, prior_g = c(0, .08 * diff(bounds), 8), prior_s = c(3.2, 1.1),
    exps = c(eta, .1, .2), exps2 = c(eta^2 + .02, .1^2 + .03, .2^2 + .04),
    sts = rep(.6, n), sts2 = rep(.55, n), uts = rep(.4, n), inv.uts = rep(3, n),
    p0 = p, bounds = bounds, prior_bounds = bounds, family = family,
    Climate_Center = TRUE, ensembles_j = matrix(c(.2, .4, .7, .1, .6, .5), 2L, 3L),
    num_mem_j = 3L, k_forecast = 2L, sts_f = matrix(.6, 2L, 3L), sts2_f = matrix(.55, 2L, 3L),
    uts_f = matrix(.4, 2L, 3L), inv.uts_f = matrix(3, 2L, 3L), source_id = "synthetic_source2",
    orders = c(12L, 24L, 48L, 96L), tolerance = 1e-8)
}
make <- function(change = 0, family = "exal") do.call(qfe_update, fixture(change, family))
frozen <- new.env(parent = emptyenv())

emit("engine_manifest", "Exact bounded source and execution identity", function() list(pass = TRUE,
  metrics = list(engine = qfe_version(), source_sha256 = setNames(lapply(sources, function(p) digest::digest(file = file.path(repo, p), algo = "sha256")), sources),
    harness_sha256 = digest::digest(file = file.path(repo, "scripts/run_quantile_factor_engine_checks.R"), algo = "sha256"),
    numerical_threads = Sys.getenv(c("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")), suite = cfg$suite),
  detail = "Component and complete-factor lifecycle checks; no native driver fit or publication output."))

if (cfg$suite %in% c("basic", "all")) {
  emit("fixed_prior_normalization", "Same truncated-t prior including native very-wide scale", function() {
    bounds <- qsc_native_support(.05)
    errors <- vapply(c(.15, 1e10), function(s) {
      pr <- qfe_gamma_prior(c(0, s, 8), bounds)
      z <- stats::integrate(function(g) exp(pr$log_density(g)), bounds[1L], bounds[2L], rel.tol = 1e-10)$value
      abs(z - 1)
    }, numeric(1L))
    list(pass = max(errors) < 1e-9, metrics = list(normalization_errors = errors, scales = c(.15, 1e10)),
      detail = "Parameters and native prior support are fixed; broad-prior normalization uses native-gamma integration of the same t density.")
  })
  emit("complete_initialization_commit_hold_rollback", "Whole factors, source IDs and stopping eligibility", function() {
    a <- make(); b <- make(.8)
    frozen$a <- a; frozen$b <- b
    state <- qfe_commit(qfe_state(), a, iteration = 0L, initialization = TRUE)
    initial <- state$current; hash <- qfe_hash(initial)
    state <- qfe_hold(state, iteration = 1L)
    held <- identical(hash, qfe_hash(state$current)) && !qfe_stopping_ready(state)
    state <- qfe_commit(state, b, iteration = 2L)
    committed <- identical(state$current$update_count, 1L) && qfe_stopping_ready(state) &&
      !identical(state$current$commit_id, initial$commit_id)
    state <- qfe_rollback(state, iteration = 3L)
    rolled <- identical(state$current, initial) && !qfe_stopping_ready(state)
    state <- qfe_commit(state, b, iteration = 4L)
    frozen$state <- state
    list(pass = held && committed && rolled, metrics = list(hold_identity = held,
      committed_update_count = committed, rollback_exact_identity = rolled,
      commit_count_total = state$commit_count_total, active_update_count = state$current$update_count,
      initial_factor_id = initial$factor_id, final_factor_id = state$current$factor_id),
      detail = "Holds and rollback preserve grid, prior/support, entropy, conditional parameters and previous commit metadata together.")
  })
  emit("identity_and_overwrite_controls", "Reject altered summaries, factor payloads, priors, damping and premature draws", function() {
    a <- frozen$a
    overwritten <- a; overwritten$E.invb.inv.sigma <- overwritten$E.invb.inv.sigma * 1.1
    tampered <- a$factor_metadata; tampered$payload$math$grid$chi[1L] <- tampered$payload$math$grid$chi[1L] + 1
    wrong_prior <- fixture(); wrong_prior$prior_s <- c(3.2, 1.2); wrong_prior$previous_factor <- frozen$state$current
    damping <- fixture(); damping$policy <- list(damping = .6, draw_phase = "frozen_loop_exit")
    flags <- c(overwrite = throws(function() qfe_assert_result(overwritten, FALSE)),
      payload = throws(function() qfe_assert_factor(tampered)),
      prior_change = throws(function() do.call(qfe_update, wrong_prior)),
      summary_damping = throws(function() do.call(qfe_update, damping)),
      uncommitted_draw = throws(function() qfe_draw(a, 2L)))
    committed <- qfe_as_legacy(frozen$state$current)
    flags <- c(flags, no_Gaussian_seed = !any(c("Hess.LD", "Sigma.LD", "E.theta") %in% names(committed)),
      full_legacy_identity = identical(qfe_assert_result(committed)$factor_id, frozen$state$current$factor_id))
    list(pass = all(flags), metrics = as.list(flags))
  })
  emit("save_reload_identity", "Complete factor and history persistence with tamper refusal", function() {
    path <- file.path(out, "complete_factor_state.rds"); qfe_save(frozen$state, path); reloaded <- qfe_load(path)
    bad <- readRDS(path); bad$object$current$payload$math$grid$psi[1L] <- bad$object$current$payload$math$grid$psi[1L] + 1
    bad_path <- file.path(out, "tampered_factor_state.rds"); saveRDS(bad, bad_path)
    flags <- c(exact_reload = identical(reloaded, frozen$state),
      tamper_rejected = throws(function() qfe_load(bad_path)),
      no_overwrite = throws(function() qfe_save(frozen$state, path)))
    list(pass = all(flags), metrics = as.list(flags))
  })
  emit("compatible_coordinate_objective", "Own-family entropy/target identity and complete coordinate comparison", function() {
    old <- qfe_commit_result(frozen$a, iteration = 0L, initialization = TRUE)$factor_metadata
    new <- frozen$state$current
    own <- qfe_objective(new); old_on_new <- qfe_objective(old, stats = new$payload$statistics)
    new_on_new <- qfe_objective(new, stats = new$payload$statistics)
    gain <- new_on_new$coordinate_objective - old_on_new$coordinate_objective
    list(pass = abs(own$normalizer_identity_error) < 1e-6 && gain >= -1e-7,
      metrics = list(normalizer_identity_error = own$normalizer_identity_error,
        coordinate_gain_same_new_target = gain, scope = own$scope),
      detail = "Frozen original-v coordinate objective only. Gamma entropy is differential; a nodal draw's Shannon entropy is not substituted. No full dynamic ELBO assertion.")
  })
  emit("proper_AL_IG_factor", "Point-gamma AL with exact augmented IG scale and no continuous gamma prior", function() {
    a <- qfe_commit_result(make(family = "al"), iteration = 1L)
    frozen$al <- a$factor_metadata
    p <- a$factor_metadata$payload; stats <- p$statistics; z <- qsc_constants(p$p0, 0)
    alpha <- 3.2 + 1.5 * stats$N
    beta <- 1.1 + stats$sum_v + (stats$sum_r2_inv - 2 * z$A * stats$sum_r + z$A^2 * stats$sum_v) / (2 * z$B)
    objective <- qfe_objective(a)
    err <- max(abs(c(a$E.sigma - beta / (alpha - 1), a$E.inv.sigma - alpha / beta)))
    flags <- c(exact_moments = err < 1e-12, point_gamma = identical(a$E.gam, 0),
      no_gamma_density = identical(a$E.log.prior.gamma, 0), no_halfnormal = stats$sum_s == 0 && stats$sum_s2_inv == 0,
      objective_identity = abs(objective$normalizer_identity_error) < 1e-10)
    list(pass = all(flags), metrics = c(list(alpha = alpha, beta = beta, augmented_count = stats$N), as.list(flags)))
  })
}

# Independent density integrals used solely as sampler references. This code
# does not call qsc_gig/qfe_gig_draw for normalization, moments, or CDFs.
reference <- function(nu, chi, psi, width = 12) {
  if (psi == 0) {
    alpha <- -nu; beta <- chi / 2
    return(list(mean = beta / (alpha - 1), inverse = alpha / beta,
      second = beta^2 / ((alpha - 1) * (alpha - 2)), inv_second = alpha * (alpha + 1) / beta^2,
      log_mean = log(beta) - digamma(alpha), log_variance = trigamma(alpha),
      probes = beta / (alpha - 1) * c(.6, 1, 1.5),
      cdf = function(q) stats::pgamma(1 / q, alpha, rate = beta, lower.tail = FALSE), error = 0))
  }
  d <- sqrt(nu^2 + chi * psi)
  center <- log(if (nu < 0) chi / (d - nu) else (d + nu) / psi)
  scale <- 1 / sqrt(d); lo <- -width; hi <- width
  lk <- function(x) { t <- center + scale * x; nu * t - (chi * exp(-t) + psi * exp(t)) / 2 }
  anchor <- lk(0)
  while (lk(lo) - anchor > -50) lo <- lo * 1.5
  while (lk(hi) - anchor > -50) hi <- hi * 1.5
  integrate <- function(fun, upper = hi) stats::integrate(function(x) fun(x) * exp(lk(x) - anchor),
    lo, upper, rel.tol = 1e-10, abs.tol = 1e-11, subdivisions = 500L)
  den <- integrate(function(x) rep(1, length(x)))
  power <- function(r) integrate(function(x) exp(r * (center + scale * x)))$value / den$value
  l1 <- integrate(function(x) center + scale * x)$value / den$value
  l2 <- integrate(function(x) (center + scale * x)^2)$value / den$value
  list(mean = power(1), inverse = power(-1), second = power(2), inv_second = power(-2),
    log_mean = l1, log_variance = max(0, l2 - l1^2), probes = exp(center + scale * c(-1, 0, 1)),
    cdf = function(q) vapply(q, function(a) {
      upper <- (log(a) - center) / scale
      if (upper <= lo) 0 else if (upper >= hi) 1 else integrate(function(x) rep(1, length(x)), upper)$value / den$value
    }, numeric(1L)), error = den$abs.error / den$value)
}

if (cfg$suite %in% c("draws", "all")) {
  parameters <- list(IG = c(-6, 4, 0), moderate = c(-3.2, 5, .8),
    lowshape = c(-.6, 2, .08), N48 = c(-75.2, 80, 20),
    N1000 = c(-1503.2, 1600, 450), N13000 = c(-19503.2, 20500, 6500),
    positive_order = c(2.4, 3, 2))
  for (name in names(parameters)) local({
    label <- name; par <- parameters[[name]]
    emit(paste0("conditional_draw_", label), "Exact conditional GIG sampler versus independent density integrals", function() {
      n <- 6000L; set.seed(8120L + match(label, names(parameters)))
      ref <- reference(par[1], par[2], par[3], 12); fine <- reference(par[1], par[2], par[3], 16)
      refinement <- max(abs(c(ref$mean - fine$mean, ref$inverse - fine$inverse, ref$log_mean - fine$log_mean)))
      d <- qfe_gig_draw(n, par[1], par[2], par[3]); x <- d$sigma
      actual <- c(mean(x), mean(1 / x), mean(log(x)))
      expected <- c(fine$mean, fine$inverse, fine$log_mean)
      se <- sqrt(pmax(0, c(fine$second - fine$mean^2,
        fine$inv_second - fine$inverse^2, fine$log_variance)) / n)
      tolerance <- 6 * se + 1e-8 * (1 + abs(expected))
      target_cdf <- fine$cdf(fine$probes); actual_cdf <- vapply(fine$probes, function(q) mean(x <= q), numeric(1L))
      cdf_tol <- 6 * sqrt(target_cdf * (1 - target_cdf) / n) + 1e-8
      list(pass = refinement < 1e-8 && max(ref$error, fine$error) < 1e-8 &&
          all(abs(actual - expected) <= tolerance) && all(abs(actual_cdf - target_cdf) <= cdf_tol),
        metrics = list(parameter = par, n = n, actual = actual, reference = expected,
          six_SE_tolerance = tolerance, empirical_cdf = actual_cdf, reference_cdf = target_cdf,
          cdf_six_binomial_SE = cdf_tol, reference_width_refinement = refinement,
          reference_integration_error = fine$error, sampler = d$diagnostics),
        detail = "Unbounded conditional rejection target; Monte Carlo gates use six standard errors. No full posterior or predictive calibration claim.")
    })
  })
  emit("factor_draw_joint_moments_CDF_and_RNG", "Frozen structured joint draws, common moments and replay/advancement", function() {
    if (is.null(frozen$state)) frozen$state <- qfe_commit(qfe_state(), make(), iteration = 1L)
    factor <- frozen$state$current; n <- 8000L; hash <- qfe_hash(factor)
    set.seed(9761); a <- qfe_draw(factor, n); after_a <- .Random.seed
    b <- qfe_draw(factor, 200L); set.seed(9761); replay <- qfe_draw(factor, n)
    set.seed(9762); changed <- qfe_draw(factor, 200L)
    caller <- .Random.seed; local_seed <- qfe_draw(factor, 100L, seed = 123)
    local_replay <- qfe_draw(factor, 100L, seed = 123)
    rng_flags <- c(reset_replay = identical(a$sigma, replay$sigma) && identical(a$gamma, replay$gamma),
      same_seed_no_reset_advances = !identical(head(a$sigma, 200L), b$sigma),
      changed_seed = !identical(head(a$sigma, 200L), changed$sigma),
      explicit_seed_replay = identical(local_seed, local_replay), explicit_seed_preserves_caller = identical(caller, .Random.seed),
      factor_unchanged = identical(hash, qfe_hash(factor)))
    z <- qsc_constants(factor$payload$p0, a$gamma)
    values <- cbind(E.sigma = a$sigma, E.inv.sigma = 1 / a$sigma, E.gam = a$gamma,
      E.invb.inv.sigma = 1 / (z$B * a$sigma), E.a.invb.inv.sigma = z$A / (z$B * a$sigma),
      E.a2.invb.inv.sigma = z$A^2 / (z$B * a$sigma), E.c.invb.absgam = z$D / z$B,
      E.c.a.invb.absgam = z$A * z$D / z$B, E.c2.invb.absgam2.sigma = a$sigma * z$D^2 / z$B,
      E.log.sig = log(a$sigma), E.log.B = log(z$B))
    expected <- unlist(factor$payload$moments[colnames(values)])
    observed <- colMeans(values); tolerance <- 6 * apply(values, 2, stats::sd) / sqrt(n) + 1e-7 * (1 + abs(expected))
    grid <- factor$payload$math$grid; probs <- sum(grid$normalized_weight[grid$gamma <= 0])
    branch_error <- abs(mean(a$gamma <= 0) - probs); branch_tol <- 6 * sqrt(probs * (1 - probs) / n) + 1e-8
    identity <- identical(a$factor_id, factor$factor_id) && identical(a$commit_id, factor$commit_id)
    saveRDS(list(factor = factor, draw = a), file.path(out, "frozen_joint_draw_witness.rds"))
    list(pass = all(rng_flags) && identity && all(abs(observed - expected) <= tolerance) && branch_error <= branch_tol,
      metrics = list(n = n, observed = observed, target = expected, six_SE_tolerance = tolerance,
        branch_error = branch_error, branch_six_SE = branch_tol, RNG = as.list(rng_flags),
        factor_identity = identity, factor_id = factor$factor_id, commit_id = factor$commit_id,
        retained_grid_refinement = factor$payload$math$refinement_error, gamma_measure = a$gamma_measure),
      detail = "Gamma is the saved nodal quadrature approximation; conditional GIG is sampled without a Gaussian surrogate. The factor is never recomputed per state draw.")
  })
  emit("proper_AL_IG_draw", "Frozen proper AL inverse-gamma draws and point gamma", function() {
    if (is.null(frozen$al)) frozen$al <- qfe_commit_result(make(family = "al"), iteration = 1L)$factor_metadata
    factor <- frozen$al; n <- 6000L; set.seed(9921); d <- qfe_draw(factor, n)
    ig <- factor$payload$math; se <- sqrt(ig$Var_sigma / n)
    error <- abs(mean(d$sigma) - ig$E_sigma)
    list(pass = error <= 6 * se + 1e-10 && all(d$gamma == 0), metrics = list(n = n, mean_error = error,
      six_SE_tolerance = 6 * se, all_gamma_zero = all(d$gamma == 0), draw_factor_id = d$factor_id),
      detail = "No continuous gamma prior-density term and no Gaussian/lognormal seed law.")
  })
}

counts <- table(vapply(rows, `[[`, "", "status"))
cat(jsonlite::toJSON(list(counts = as.list(counts), warnings = warnings_seen, artifact = summary), auto_unbox = TRUE), "\n")
if (any(vapply(rows, function(x) x$status != "pass", logical(1L))) || length(warnings_seen)) quit(status = 1L)
