# Source-only quantile audit contracts. Never source a legacy fitting script.
# Only the selected AST expressions below are evaluated, in fresh base-parent
# environments containing synthetic factors and explicitly bound dependencies.

qsrc_text <- function(x) paste(deparse(x, width.cutoff = 500L), collapse = "\n")

qsrc_walk <- function(x, visit, scope = character()) {
  if (!(is.call(x) || is.expression(x) || is.pairlist(x))) return(invisible(NULL))
  visit(x, scope)
  if (is.call(x) && length(x) >= 3L && is.symbol(x[[1L]]) &&
      as.character(x[[1L]]) %in% c("<-", "=") && is.symbol(x[[2L]]) &&
      is.call(x[[3L]]) && identical(x[[3L]][[1L]], as.name("function"))) {
    qsrc_walk(x[[3L]][[3L]], visit, c(scope, as.character(x[[2L]])))
    return(invisible(NULL))
  }
  for (i in seq_along(x)) {
    if (identical(x[[i]], quote(expr = ))) next
    if (!is.symbol(x[[i]])) qsrc_walk(x[[i]], visit, scope)
  }
  invisible(NULL)
}

qsrc_find <- function(parsed, predicate, scope = "objective_deltas") {
  out <- list()
  qsrc_walk(parsed, function(x, at) {
    if (identical(at, scope) && predicate(x)) out[[length(out) + 1L]] <<- x
  })
  out
}

qsrc_assignment <- function(x, name) {
  is.call(x) && length(x) == 3L && is.symbol(x[[1L]]) &&
    as.character(x[[1L]]) %in% c("<-", "=") && identical(x[[2L]], as.name(name))
}

qsrc_one <- function(xs, label) {
  if (length(xs) != 1L) stop(label, ": expected one AST expression, found ", length(xs))
  xs[[1L]]
}

qsrc_env <- function(values = list()) {
  e <- new.env(parent = baseenv())
  for (nm in names(values)) assign(nm, values[[nm]], e)
  e
}

qsrc_sha256 <- function(path) {
  bin <- Sys.which("sha256sum")
  if (!nzchar(bin)) stop("sha256sum is required for immutable source evidence")
  result <- system2(bin, shQuote(normalizePath(path, mustWork = TRUE)), stdout = TRUE)
  if (length(result) != 1L || !grepl("^[0-9a-f]{64} ", result)) stop("sha256sum failed: ", path)
  substr(result, 1L, 64L)
}

qsrc_objective_block <- function(parsed) {
  loop <- qsrc_one(qsrc_find(parsed, function(x) is.call(x) && identical(x[[1L]], as.name("while"))), "main while")
  body <- as.list(loop[[3L]])[-1L]
  start <- which(vapply(body, function(x) qsrc_assignment(x, "elbo") && identical(x[[3L]], 0), logical(1)))
  if (length(start) != 1L) stop("Expected one direct elbo reset in main loop")
  stop_at <- which(vapply(body, function(x) qsrc_assignment(x, "elbo") &&
    is.call(x[[3L]]) && identical(x[[3L]][[1L]], as.name("/")) &&
    grepl("sum(T_size)", qsrc_text(x), fixed = TRUE), logical(1)))
  if (length(stop_at) != 1L || stop_at <= start) stop("Missing unique M objective normalizer")
  as.call(c(list(as.name("{")), body[seq.int(start, stop_at - 1L)]))
}

qsrc_m_fixture <- function() {
  Tn <- 4L; ranges <- c(3L, 2L); members <- c(2L, 3L)
  y <- matrix(seq(0.2, 1.35, length.out = 3L * Tn), 3L)
  eta <- matrix(seq(-0.15, 0.45, length.out = 3L * (Tn + max(ranges))), 3L)
  sigma <- c(.8, 1.1, 1.3); gamma <- c(-.2, .3, .5); p0 <- .35
  gp <- 2 * stats::pnorm(-abs(gamma)) * exp(gamma^2 / 2)
  prob <- (p0 - as.numeric(gamma < 0)) / gp + as.numeric(gamma < 0)
  aa <- (1 - 2 * prob) / (prob * (1 - prob)); bb <- 2 / (prob * (1 - prob))
  cc <- 1 / (as.numeric(gamma > 0) - prob)
  col <- function(x) matrix(x, ncol = 1L)
  g <- list(E.invb.inv.sigma = col(1 / (sigma * bb)), E.a.invb.inv.sigma = col(aa / (sigma * bb)),
    E.a2.invb.inv.sigma = col(aa^2 / (sigma * bb)), E.c.invb.absgam = col(cc * abs(gamma) / bb),
    E.c.a.invb.absgam = col(aa * cc * abs(gamma) / bb),
    E.c2.invb.absgam2.sigma = col(sigma * cc^2 * gamma^2 / bb),
    E.log.sig.b = col(log(sigma * bb)), E.log.sig = col(log(sigma)), E.inv.sigma = col(1 / sigma),
    E.prior.sig.gam = col(c(-.2, -.3, -.4)), entrop = col(c(.12, .23, .34)))
  ut <- matrix(seq(.7, 1.8, length.out = 3L * Tn), 3L)
  st <- matrix(seq(.15, .4, length.out = 3L * Tn), 3L)
  u <- list(E.uts = ut, E.inv.uts = 1 / ut, E.log.uts = col(rowSums(log(ut))), tot.entrop = col(c(.2,.3,.4)))
  s <- list(E.sts = st, E.sts2 = st^2 + .04, tot.entrop = col(c(.5,.6,.7)))
  ensembles <- lapply(seq_along(ranges), function(j) matrix(seq(.3 + j / 10, 1 + j / 5,
    length.out = ranges[j] * members[j]), ranges[j], members[j]))
  uf <- lapply(seq_along(ranges), function(j) matrix(seq(.6, 1.2 + j / 10,
    length.out = ranges[j] * members[j]), ranges[j], members[j]))
  sf <- lapply(seq_along(ranges), function(j) matrix(seq(.1, .35 + j / 20,
    length.out = ranges[j] * members[j]), ranges[j], members[j]))
  list(J = 2L, TT = Tn, TT_sub = Tn, p = 1L, ppx = 1L, ranges = ranges, num_mem = members,
    # Deliberately the final source horizon, matching the preceding production loop.
    k_forecast = ranges[[length(ranges)]], y = y, ensembles = ensembles,
    new.theta.out = list(exps = eta, exps2 = eta^2 + .06, elbo.part = 1.7, elbo.part_ens = 2.9),
    new.gamsig.out = g, new.uts.out = u, new.sts.out = s,
    new.uts.out_f = list(E.uts = uf, E.inv.uts = lapply(uf, function(x) 1/x),
      E.log.uts = lapply(uf, function(x) colSums(log(x))), tot.entrop = list(c(.11,.12),c(.13,.14,.15))),
    new.sts.out_f = list(E.sts = sf, E.sts2 = lapply(sf, function(x) x^2 + .03),
      tot.entrop = list(c(.21,.22),c(.23,.24,.25))))
}

# Independent observation-wise expansion of the augmented residual square.
# It deliberately preserves the legacy additive constant convention; this is
# an assembly/count/field oracle, not certification of a complete ELBO.
qsrc_m_objective_reference <- function(v) {
  g <- v$new.gamsig.out; out <- 0
  for (j in seq_len(v$J + 1L)) {
    eta <- v$new.theta.out$exps[j, seq_len(v$TT_sub)]
    eta2 <- v$new.theta.out$exps2[j, seq_len(v$TT_sub)]
    obs <- v$y[j, ]; u <- v$new.uts.out$E.uts[j, ]; iu <- v$new.uts.out$E.inv.uts[j, ]
    s <- v$new.sts.out$E.sts[j, ]; s2 <- v$new.sts.out$E.sts2[j, ]
    logu <- v$new.uts.out$E.log.uts[j, ]
    if (j > 1L) {
      z <- j - 1L; h <- v$ranges[z]; m <- v$num_mem[z]
      idx <- v$TT_sub + seq_len(h)
      eta <- c(eta, rep(v$new.theta.out$exps[j, idx], m))
      eta2 <- c(eta2, rep(v$new.theta.out$exps2[j, idx], m))
      obs <- c(obs, as.numeric(v$ensembles[[z]]))
      u <- c(u, as.numeric(v$new.uts.out_f$E.uts[[z]])); iu <- c(iu, as.numeric(v$new.uts.out_f$E.inv.uts[[z]]))
      s <- c(s, as.numeric(v$new.sts.out_f$E.sts[[z]])); s2 <- c(s2, as.numeric(v$new.sts.out_f$E.sts2[[z]]))
      logu <- logu + sum(v$new.uts.out_f$E.log.uts[[z]])
    }
    n <- length(obs); r <- obs - eta; r2 <- obs^2 - 2 * obs * eta + eta2
    out <- out - .5 * n * g$E.log.sig.b[j, ] - .5 * logu - .5 * n * log(pi) -
      .5 * sum(g$E.invb.inv.sigma[j, ] * iu * r2) +
      sum(r * (g$E.c.invb.absgam[j, ] * s * iu + g$E.a.invb.inv.sigma[j, ])) -
      .5 * sum(g$E.c2.invb.absgam2.sigma[j, ] * s2 * iu) -
      sum(g$E.c.a.invb.absgam[j, ] * s) - .5 * sum(g$E.a2.invb.inv.sigma[j, ] * u) -
      n * g$E.log.sig[j, ] - sum(g$E.inv.sigma[j, ] * u) - .5 * sum(s2)
  }
  out + sum(g$E.prior.sig.gam) + sum(v$new.uts.out$tot.entrop) + sum(unlist(v$new.uts.out_f$tot.entrop)) +
    sum(v$new.sts.out$tot.entrop) + sum(unlist(v$new.sts.out_f$tot.entrop)) + sum(g$entrop) +
    v$new.theta.out$elbo.part + v$new.theta.out$elbo.part_ens
}

qsrc_run_contracts <- function(repo_root, output_dir) {
  dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
  specimen_dir <- file.path(output_dir, "specimens")
  dir.create(specimen_dir, showWarnings = FALSE)
  scripts <- c(U = "OptimalModelSLexAL.r", MT0 = "DISC_Optimal_Synth_Ranges_W.r",
    MT1 = "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")
  parsed <- lapply(file.path(repo_root, scripts), parse, keep.source = FALSE)
  names(parsed) <- names(scripts)
  rows <- list(); specimens <- list()
  add <- function(id, ok, scope, detail, metrics = list(), expressions = list(), status = NULL) {
    if (is.null(status)) status <- if (isTRUE(ok)) "pass" else "fail"
    files <- character()
    for (i in seq_along(expressions)) {
      p <- file.path(specimen_dir, sprintf("%s_%02d.R.txt", id, i))
      writeLines(qsrc_text(expressions[[i]]), p, useBytes = TRUE)
      files <- c(files, p)
    }
    rows[[length(rows) + 1L]] <<- list(id = id, status = status, scope = scope, detail = detail,
      metrics = metrics, specimens = lapply(files, function(p) list(path = p, sha256 = qsrc_sha256(p))))
  }
  safe <- function(id, work) tryCatch(work(), error = function(e) {
    add(id, FALSE, "harness", "Required evidence generation did not complete", list(error = conditionMessage(e)), status = "error")
  })

  safe("MT0_FORECAST_GIG_INDEX", function() {
    calls <- qsrc_find(parsed$MT0, function(x) is.call(x) && identical(x[[1L]], as.name("update_uts")) &&
      "exps" %in% names(as.list(x)) && grepl("k_forecast", qsrc_text(x), fixed = TRUE))
    if (length(calls) != 2L) stop("Expected main-loop and sampling forecast GIG calls")
    v <- list(new.theta.out = list(exps = matrix(seq_len(30), 3L)), j = 2L, TT_sub = 6L, k_forecast = 3L)
    results <- lapply(calls, function(x) {
      expr <- as.list(x)[["exps"]]; actual <- eval(expr, qsrc_env(v))
      expected <- matrix(v$new.theta.out$exps[v$j, v$TT_sub + seq_len(v$k_forecast)], ncol = 1L)
      list(actual = as.numeric(actual), expected = as.numeric(expected), equal = isTRUE(all.equal(actual, expected)),
        ambient_T = as.character(get("T", envir = baseenv())))
    })
    add("MT0_FORECAST_GIG_INDEX", all(vapply(results, `[[`, logical(1), "equal")), "M-T0 loop and sampling call arguments",
      "Actual forecast argument evaluated with base T; no convenience T binding supplied", list(cases = results), calls)
  })

  safe("U_OBJECTIVE_FACTOR_TUPLE", function() {
    expr <- qsrc_one(qsrc_find(parsed$U, function(x) qsrc_assignment(x, "elbo") &&
      grepl("E.invb.inv.sigma", qsrc_text(x), fixed = TRUE) && grepl("y[", qsrc_text(x), fixed = TRUE)), "U quadratic objective")
    y <- matrix(c(2,3,4), 1L); eta <- matrix(c(.2,.4,.6), 1L); variance <- .2
    values <- list(elbo = 0, y = y, cur.theta.out = list(exps = matrix(c(-.1,-.2,-.3), 1L)),
      new.theta.out = list(exps = eta, exps2 = eta^2 + variance),
      new.gamsig.out = list(E.invb.inv.sigma = matrix(c(.7,.8,.9), 1L)),
      new.uts.out = list(E.inv.uts = matrix(c(1,2,3), 1L)))
    actual <- eval(expr, qsrc_env(values)); expected <- -.5 * sum(values$new.gamsig.out$E.invb.inv.sigma * values$new.uts.out$E.inv.uts * ((y-eta)^2+variance))
    add("U_OBJECTIVE_FACTOR_TUPLE", abs(actual-expected) < 1e-12, "U active recorded objective residual term",
      "Both first and second state moments must come from the evaluated factor tuple", list(actual = actual, expected = expected), list(expr))
  })

  safe("U_CONVERGENCE_SCALAR_AND_EXTENSION", function() {
    expr <- qsrc_one(qsrc_find(parsed$U, function(x) qsrc_assignment(x, "conv.check") && grepl("old.gam", qsrc_text(x), fixed = TRUE)), "U convergence expression")
    scalar <- list(old.gam = .4, new.gam = .1, old.sig = 1.2, new.sig = 1)
    actual <- eval(expr, qsrc_env(scalar)); expected <- .3^2 + .2^2
    add("U_CONVERGENCE_SCALAR", abs(actual-expected) < 1e-12, "U accepted gauge-only J=0 scalar parameter changes",
      "No cross-source cancellation exists when each change is scalar", list(actual = actual, expected = expected), list(expr))
    vector <- list(old.gam = c(1,-1), new.gam = c(0,0), old.sig = c(2,-2), new.sig = c(0,0))
    actual_v <- eval(expr, qsrc_env(vector)); expected_v <- 10
    add("U_CONVERGENCE_VECTOR_EXTENSION", FALSE, "Hypothetical multi-source extension; not accepted U route",
      "Opposing-change counterexample is recorded without declaring an active gauge-only U defect",
      list(actual = actual_v, componentwise_squared_change = expected_v), status = "not_applicable")
  })

  for (route in c("MT0", "MT1")) local({
    rr <- route
    safe(paste0(rr, "_OBJECTIVE_ASSEMBLY"), function() {
      block <- qsrc_objective_block(parsed[[rr]])
      count_expr <- qsrc_one(qsrc_find(parsed[[rr]], function(x) qsrc_assignment(x, "T_size")), "M T_size")
      v <- qsrc_m_fixture(); e <- qsrc_env(v)
      e$disc_w_scalar_finite_or_default <- function(x, default = NA_real_) if (length(x) == 1L && is.finite(x)) as.numeric(x) else default
      eval(count_expr, e)
      expected_counts <- c(v$TT, v$TT + v$ranges * v$num_mem)
      add(paste0(rr, "_OBJECTIVE_COUNTS"), identical(as.numeric(e$T_size), as.numeric(expected_counts)), paste(rr, "assembled objective normalization counts"),
        "One historical term per source and one forecast term per member/lead", list(actual = e$T_size, expected = expected_counts), list(count_expr))
      actual <- eval(block, e); reference <- qsrc_m_objective_reference(v)
      add(paste0(rr, "_OBJECTIVE_ASSEMBLY"), abs(actual-reference) < 1e-10, paste(rr, "source/member/field assembly modulo existing additive constants"),
        "Independent observation-wise polynomial and actual returned entropy/state fields; not a complete-ELBO certification",
        list(actual = actual, expected = reference, difference = actual-reference), list(block))
      changed <- v; changed$ensembles[[2L]] <- changed$ensembles[[2L]] + .7
      e2 <- qsrc_env(changed); e2$disc_w_scalar_finite_or_default <- e$disc_w_scalar_finite_or_default
      eval(count_expr, e2)
      delta_actual <- eval(block, e2) - actual
      delta_reference <- qsrc_m_objective_reference(changed) - reference
      add(paste0(rr, "_OBJECTIVE_LAST_SOURCE"), abs(delta_actual-delta_reference) < 1e-10, paste(rr, "last forecast source sensitivity"),
        "Only source J+1 forecast observations change; all saved moments remain fixed", list(actual_change = delta_actual, expected_change = delta_reference))
      saveRDS(list(original = v, changed_last_source = changed), file.path(specimen_dir, paste0(rr, "_objective_fixture.rds")))
    })
  })

  for (route in names(scripts)) local({
    rr <- route
    safe(paste0(rr, "_SIGMA_VARIANCE_ARGUMENT"), function() {
      calls <- qsrc_find(parsed[[rr]], function(x) is.call(x) && identical(x[[1L]], as.name("update_gamma_sigma")))
      args <- lapply(calls, function(x) as.list(x)[[9L]])
      if (!length(args) || any(!vapply(args, function(x) grepl("cur.gamsig.out", qsrc_text(x), fixed = TRUE), logical(1)))) stop("Unexpected sigma-variance call schema")
      e <- qsrc_env(list(cur.gamsig.out = list(V.sig = matrix(.37, 1L)), j = 1L))
      result <- lapply(args, function(x) list(expression = qsrc_text(x), value = as.numeric(eval(x, e))))
      ok <- all(vapply(result, function(x) identical(x$value, .37), logical(1)))
      add(paste0(rr, "_SIGMA_VARIANCE_ARGUMENT"), ok, paste(rr, "actual AL/fallback variance argument dispatch"),
        "The fixture contains the initialized V.sig field only; this does not change the declared AL point-update convention", list(calls = result), args)
    })
    safe(paste0(rr, "_NATIVE_SEED_SETTERS"), function() {
      top <- qsrc_find(parsed[[rr]], function(x) is.call(x) && is.symbol(x[[1L]]) &&
        as.character(x[[1L]]) %in% c("set_sampling_exal_seed", "set_sampling_truncnorm_seed"), scope = character())
      names_found <- unique(vapply(top, function(x) as.character(x[[1L]]), character(1)))
      ok <- all(c("set_sampling_exal_seed", "set_sampling_truncnorm_seed") %in% names_found)
      add(paste0(rr, "_NATIVE_SEED_SETTERS"), ok, paste(rr, "driver native RNG initialization call sites"),
        "Static call-site contract only; distributional independence and runtime binding require the sampling witness", list(setters_found = names_found), top)
    })
  })

  safe("U_EFFECTIVE_GAMSIG_KEYS", function() {
    fit <- readLines(file.path(repo_root, "R/unified/stages/stage_fit.R"), warn = FALSE)
    u <- readLines(file.path(repo_root, scripts[["U"]]), warn = FALSE)
    exports <- unique(unlist(regmatches(fit, gregexpr("UNIV_GAMSIG_[A-Z0-9_]+(?= =)", fit, perl = TRUE))))
    consumers <- unique(unlist(regmatches(u, gregexpr("UNIV_GAMSIG_[A-Z0-9_]+", u, perl = TRUE))))
    missing <- sort(setdiff(exports, consumers))
    add("U_EFFECTIVE_GAMSIG_KEYS", length(missing) == 0L, "U legacy direct producer-consumer register",
      "Exports with no direct legacy string consumer are unsupported controls until a separately proven indirect consumer exists",
      list(exported = sort(exports), direct_consumers = sort(consumers), exported_without_direct_consumer = missing), status = if (length(missing)) "unsupported_controls" else "pass")
  })

  list(schema_version = 1L, audit_type = "actual_source_contracts", generated_utc = format(Sys.time(), tz = "UTC", usetz = TRUE),
    source_manifest = lapply(c(unname(scripts), "R/unified/stages/stage_fit.R", "R/model_audit/quantile_source_contracts.R", "scripts/run_quantile_audit_source.R"),
      function(p) list(path = p, sha256 = qsrc_sha256(file.path(repo_root, p)))),
    rows = rows,
    interpretation = "Synthetic selected-expression evidence. No top-level legacy scripts, real inputs, native compilation, optimization or fits are executed.")
}
