# Bounded diagnostic experiments. These never write into article/campaign roots.
audit_load_family <- function(family, repo = getwd()) {
  e <- new.env(parent = globalenv())
  sys.source(file.path(repo, "R/unified/families/shared_input_helpers.R"), e)
  files <- if (family == "ndlm_main") {
    c("00_constants.R", "01_inputs.R", "02_model_spec.R", "03_vb_updates.R",
      "07_state_registry.R", "08_vb_cavi_exact.R", "04_elbo.R", "05_fitloop.R", "06_save_state.R")
  } else {
    c("00_constants.R", "01_inputs.R", "02_model_spec.R", "03_filter_forecast_fit.R",
      "04_save_state.R", "05_fitloop.R")
  }
  for (f in files) sys.source(file.path(repo, "R/unified/families", family, f), e)
  e
}

audit_constants <- function(e, family, cfg, discount, Tn = NULL, native_prior = FALSE) {
  x <- if (family == "ndlm_main") e$ndlm_theory_constants(cfg$seed) else e$ndlm_univar_theory_constants(cfg$seed)
  x$kalman_backend <- "cpp"
  for (n in c("df_t", "df_s1", "df_s2", "df_s67", "df_trans", "df_covs", "df_discrep")) x[[n]] <- discount
  x$lambda <- cfg$transfer_persistence
  x$n_draws <- as.integer(cfg$predictive_draws)
  x$max_iter <- as.integer(cfg$max_iterations)
  x$min_total_iters <- as.integer(cfg$minimum_iterations)
  x$convergence <- list(elbo_tol = cfg$objective_absolute_tolerance,
                        elbo_rel_tol = cfg$parameter_tolerance)
  x$forecast_iw_epsilon0 <- if (native_prior) NA_real_ else cfg$forecast_prior_concentration
  x
}

audit_synthetic_inputs <- function(Tn = 90L, K = 12L, seed = 20261205L) {
  set.seed(seed)
  n <- Tn + K
  X <- cbind(x1 = sin(seq_len(n) / 8), x2 = cos(seq_len(n) / 15))
  level <- 1.8 + cumsum(rnorm(n, 0, 0.015))
  transfer <- numeric(n)
  for (i in seq_len(n)) transfer[i] <- (if (i == 1) 0 else 0.97 * transfer[i - 1]) + 0.03 * X[i, 1]
  mu <- level + transfer
  y <- mu + rnorm(n, 0, 0.12)
  z_g <- mu[seq_len(Tn)] + 0.15 + rnorm(Tn, 0, 0.15)
  z_n <- mu[seq_len(Tn)] - 0.1 + rnorm(Tn, 0, 0.18)
  km <- min(8L, K)
  g <- matrix(mu[Tn + seq_len(K)] + 0.15, K, 3) + matrix(rnorm(K * 3, 0, 0.15), K, 3)
  nw <- matrix(NA_real_, K, 2)
  nw[seq_len(km), ] <- matrix(mu[Tn + seq_len(km)] - 0.1, km, 2) + matrix(rnorm(km * 2, 0, 0.18), km, 2)
  dates <- as.Date("2018-01-01") + seq_len(Tn) - 1L
  common <- list(y = y[seq_len(Tn)], retros = list(usgs = y[seq_len(Tn)], glofas = z_g, nws = z_n),
    X = X[seq_len(Tn), , drop = FALSE], X_future = X[Tn + seq_len(K), , drop = FALSE], T = Tn,
    dates_hist = dates, cutoff_date = tail(dates, 1), forecast_start_date = tail(dates, 1) + 1,
    forecast_dates = tail(dates, 1) + seq_len(K),
    forecast = list(nws = rowMeans(nw), glofas = rowMeans(g), nws_members = nw, glofas_members = g,
      K = K, K_overlap = km, K_max = K, K_vec = c(nws = km, glofas = K), K_cap = K,
      nws_len = km, glofas_len = K, nws_len_raw = km, glofas_len_raw = K,
      forecast_dates = tail(dates, 1) + seq_len(K)))
  common$X_hist <- common$X
  list(inputs = common, truth = y[Tn + seq_len(K)], generating_location = mu[Tn + seq_len(K)])
}

audit_prediction <- function(fit, e, family, draws) {
  packed <- if (family == "ndlm_main") e$ndlm_theory_pack_compat_outputs(fit) else e$ndlm_univar_pack_compat_outputs(fit)
  obj <- get("new.theta.out_50_NDLM_synth_DISC", packed)
  helper <- get("post_ndlm_fitted_predictive_draws", envir = globalenv())
  out <- helper(obj, sigma_draws = fit$samp_sigma,
    direct_predictive_draws = if (family == "ndlm_univar") fit$y_fore_draws else NULL,
    family = if (family == "ndlm_main") "multivariate" else "univariate", seed = 20261205L)
  out
}

audit_score <- function(draws, truth, model, origin, converged, elapsed, method) {
  stopifnot(ncol(draws) == length(truth), all(is.finite(draws)), all(is.finite(truth)))
  by_lead <- vapply(seq_along(truth), function(k) {
    z <- sort(draws[, k]); n <- length(z)
    mean(abs(z - truth[k])) - sum((2 * seq_len(n) - n - 1) * z) / n^2
  }, numeric(1))
  qs <- apply(draws, 2, quantile, probs = c(.025, .5, .975), type = 8, names = FALSE)
  do.call(rbind, lapply(unique(pmin(c(8L, 28L), length(truth))), function(h) {
    idx <- seq_len(h)
    data.frame(model = model, origin = origin, horizon = h, n = h, converged = converged,
      score_definition = "empirical_predictive_distribution_crps", scale = "log1p_cms",
      predictive_method = method, seconds = elapsed, crps = mean(by_lead[idx]),
      coverage95 = mean(truth[idx] >= qs[1, idx] & truth[idx] <= qs[3, idx]),
      width95 = mean(qs[3, idx] - qs[1, idx]), median_mae = mean(abs(qs[2, idx] - truth[idx])))
  }))
}

audit_run_case <- function(inputs, truth, cfg, label, out, discount = cfg$discount_reference, native_prior = FALSE) {
  family <- if (startsWith(label, "N-U")) "ndlm_univar" else "ndlm_main"
  e <- audit_load_family(family)
  constants <- audit_constants(e, family, cfg, discount, inputs$T, native_prior)
  constants$forecast_transfer_mode <- if (grepl("T0", label)) "drop" else "keep"
  constants$transfer_active_forecast_window <- constants$forecast_transfer_mode == "keep"
  dir.create(out, recursive = TRUE, showWarnings = FALSE)
  Sys.setenv(NDLM_THEORY_PROGRESS_LOG = file.path(out, "progress.log"),
             NDLM_THEORY_SUMMARY_LOG = file.path(out, "summary.log"))
  start <- proc.time()[[3]]
  fit <- if (family == "ndlm_main") e$ndlm_theory_fit(inputs, constants) else e$ndlm_univar_fit(inputs, constants)
  elapsed <- proc.time()[[3]] - start
  writeLines(capture.output(sessionInfo()), file.path(out, "R_sessionInfo.txt"))
  jsonlite::write_json(list(library_paths = .libPaths(),
    loaded_namespaces = lapply(loadedNamespaces(), function(p) list(package = p,
      version = as.character(utils::packageVersion(p)), path = find.package(p)))),
    file.path(out, "loaded_environment.json"), auto_unbox = TRUE, pretty = TRUE)
  predictions <- audit_prediction(fit, e, family, cfg$predictive_draws)
  # Retain compact factors, moments and predictions for independent follow-up.
  keep <- intersect(names(fit), c("converged", "convergence_reason", "iterations_completed", "sigma_by_source",
    "sigma", "n_T", "S_T", "forecast_prior", "forecast_cov_factors", "forecast_cov_diagnostics",
    "fit_diagnostics", "objective_type", "state_factor_consistency", "variational_factors",
    "final_update_diagnostics", "final_state_refresh", "stabilization", "state_registry"))
  compact <- list(model = label, constants = constants, fit = fit[keep], predictions = predictions,
                  observation_dates = range(inputs$dates_hist), T = inputs$T, elapsed_seconds = elapsed)
  saveRDS(compact, file.path(out, "compact_fit.rds"))
  jsonlite::write_json(list(model = label, historical_rows = inputs$T, date_range = as.character(range(inputs$dates_hist)),
    converged = isTRUE(fit$converged), convergence_reason = fit$convergence_reason,
    iterations = fit$iterations_completed, seconds = elapsed, discount = discount,
    prior_concentration = if (native_prior) inputs$T else cfg$forecast_prior_concentration,
    predictive_method = predictions$predictive_method, objective_type = fit$objective_type,
    state_factor_consistency = fit$state_factor_consistency, fit_diagnostics = fit$fit_diagnostics),
    file.path(out, "case_summary.json"), pretty = TRUE, auto_unbox = TRUE, null = "null")
  if (is.null(truth)) return(invisible(compact))
  quant <- apply(predictions$predictive_log1p, 2, quantile, c(.025, .5, .975), type = 8, names = FALSE)
  write.csv(data.frame(lead = seq_along(truth), observed_log1p = truth,
    lower95 = quant[1, ], median = quant[2, ], upper95 = quant[3, ]),
    file.path(out, "forecast_quantiles.csv"), row.names = FALSE)
  grDevices::pdf(file.path(out, "forecast_diagnostic.pdf"), width = 7, height = 4)
  plot(seq_along(truth), truth, type = "b", pch = 16, xlab = "Lead (days)", ylab = "log(1 + discharge)",
       main = label, ylim = range(c(truth, quant), finite = TRUE))
  polygon(c(seq_along(truth), rev(seq_along(truth))), c(quant[1, ], rev(quant[3, ])),
          col = grDevices::adjustcolor("steelblue", .2), border = NA)
  lines(seq_along(truth), quant[2, ], col = "steelblue", lwd = 2)
  points(seq_along(truth), truth, pch = 16)
  grDevices::dev.off()
  audit_score(predictions$predictive_log1p, truth, label, as.character(inputs$cutoff_date),
              isTRUE(fit$converged), elapsed, predictions$predictive_method)
}
