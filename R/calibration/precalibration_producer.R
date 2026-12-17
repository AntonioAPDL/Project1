# Bounded synthetic fitting and forecast production. No production permission,
# source acceptance, parameter selection or reference-result replacement.

pc_require <- function(ok, message) if (!isTRUE(ok)) stop(message, call. = FALSE)
pc_hash <- function(path) digest::digest(file = path, algo = "sha256")
pc_ref <- function(path) list(path = normalizePath(path, mustWork = TRUE),
  sha256 = pc_hash(path), bytes = unname(file.info(path)$size))

pc_load <- function(repo) {
  for (name in c("shared_inputs_v2.R", "shared_product_forecasts_v2.R",
    "shared_model_inputs.R", "shared_gaussian_consumer.R", "shared_quantile_consumer.R",
    "compact_outputs.R", "driver_adapters.R", "finalize_forecast.R", "producer_handoff.R"))
    base::source(file.path(repo, "R/calibration", name), local = parent.frame())
  base::source(file.path(repo, "R/model_audit/shared_consumer_fixture.R"), local = parent.frame())
  base::source(file.path(repo, "R/model_audit/no_fit_origin_fixture.R"), local = parent.frame())
}

pc_direct <- function() list(enabled = TRUE, feature_names = c("PPT", "SOIL"),
  prior_variance = .7, discount = .9999,
  univariate_quantile_forecast_rule = "historical_discount")

pc_make_fixture <- function(repo, out, variant) {
  pc_require(variant %in% calibration_models(), "Unknown model variant")
  pc_require(!file.exists(out), "Fixture path must be new")
  x <- shared_model_fixture(48L, missing = TRUE)
  scalar <- qoi_fixture(repo, missing = TRUE)
  x$view <- scalar$view; x$products <- scalar$products
  input <- shared_model_inputs(x$view, x$products, variant, pc_direct(), repo)
  if (startsWith(variant, "N-")) dir.create(out, recursive = TRUE) else {
    ans <- system2("python3", c(shQuote(file.path(repo,
      "scripts/prepare_quantile_audit_fixtures.py")), shQuote(out), "28", "8", "48"),
      stdout = TRUE, stderr = TRUE)
    pc_require(is.null(attr(ans, "status")), paste(ans, collapse = "\n"))
    manifest <- file.path(out, "fixture_manifest.json")
    spec <- jsonlite::read_json(manifest, simplifyVector = TRUE)
    spec$origin <- x$view$origin
    parameters <- readLines(file.path(out, "parameters.txt"))
    parameters[grepl("^start_forecast=", parameters)] <- paste0("start_forecast='",
      as.Date(x$view$origin) + 1L, "'")
    writeLines(parameters, file.path(out, "parameters.txt"))
    spec$files[["parameters.txt"]] <- pc_hash(file.path(out, "parameters.txt"))
    jsonlite::write_json(spec, manifest, pretty = TRUE, auto_unbox = TRUE)
    shared_quantile_fixture_frame(input, out)
  }
  saveRDS(list(kind = "precalibration_synthetic_fixture_v1", variant = variant,
    fixture = x, direct = pc_direct(), binding = input$binding), file.path(out, "fixture.rds"))
  invisible(out)
}

# Intercept only the existing audit adapter's two read-only captures. The
# original driver, coordinate order and mask substitutions are unchanged.
# Its complete small numerical scope exists in RAM, but no sampled historical
# paths or full fit workspace are written by this mode.
pc_quantile_fit <- function(repo, fixture, out, variant, probability,
    capture = c("memory", "disk_reference"), policy="short", expected_iterations=4L,
    checkpoint_callback=NULL) {
  capture <- match.arg(capture)
  pc_require(variant %in% setdiff(calibration_models(), c("N-U-T1", "N-M-T0", "N-M-T1")),
    "Require a quantile variant")
  pc_require(probability %in% cco_probabilities, "Unknown constituent probability")
  pc_require(!file.exists(out), "Attempt directory must be new")
  input <- file.path(fixture, "shared_quantile_input.rds")
  spec <- jsonlite::read_json(file.path(fixture, "fixture_manifest.json"), simplifyVector = TRUE)
  f <- readRDS(input)
  pc_require(identical(spec$kind, "deterministic_synthetic") && spec$history_rows == 48L &&
    isTRUE(f$synthetic_fixture) && identical(f$input_binding$variant, variant) &&
    identical(pc_hash(input), unname(spec$files[[basename(input)]])),
    "Require the matching hash-verified 48-row synthetic input")
  pc_require(all(rowSums(is.finite(f$legacy_frame$Y)) > 0),
    "Wholly absent source histories are not supported")
  route <- if (grepl("-U-T1$", variant)) "U" else if (grepl("-M-T0$", variant)) "drop" else "keep"
  family <- if (startsWith(variant, "AL-")) "al" else "exal"
  saved_env <- Sys.getenv(); saved_wd <- getwd()
  on.exit({setwd(saved_wd); Sys.unsetenv(setdiff(names(Sys.getenv()), names(saved_env)))
    do.call(Sys.setenv, as.list(saved_env))}, add = TRUE)
  setwd(repo)
  Sys.setenv(SHARED_QUANTILE_INPUT_RDS = normalizePath(input),
    SHARED_QUANTILE_MASK_MODE = "exact_observed", MODEL_AUDIT_CAPTURE_MODE = "full",
    CALIBRATION_CODE_ROOT = repo, SHARED_QUANTILE_FACTOR_ORDERS = "8,16,32,64,128",
    SHARED_QUANTILE_FACTOR_TOLERANCE = "1e-7", UNIV_LAMBDA = ".97", DISC_W_LAMBDA = ".97",
    DISC_W_C_FACTOR = "1", DISC_W_FORECAST_COV_EPSILON = "365",
    DIRECT_REGRESSION_ENABLED = "true", DIRECT_REGRESSION_FEATURES = "PPT,SOIL",
    DIRECT_REGRESSION_PRIOR_VARIANCE = ".7", DIRECT_REGRESSION_DISCOUNT = ".9999",
    DIRECT_REGRESSION_U_FORECAST_RULE = "historical_discount", UNIV_USE_COVARIATES = "true")
  owner <- new.env(parent = globalenv()); captures <- new.env(parent = emptyenv())
  if(!is.null(checkpoint_callback)) {
    pc_require(is.function(checkpoint_callback),"Synthetic checkpoint callback must be a function")
    owner$.iteration_checkpoint<-checkpoint_callback
  }
  adapter_args <- c(route, family, "fit", normalizePath(fixture), out,
    as.character(probability), policy, "structured_ig")
  owner$commandArgs <- function(trailingOnly = FALSE)
    if (trailingOnly) adapter_args else base::commandArgs(FALSE)
  capture_path <- function(path) {
    if (!is.character(path) || length(path) != 1L) return(FALSE)
    path <- normalizePath(path, mustWork = FALSE)
    identical(dirname(path), normalizePath(out, mustWork = FALSE)) &&
      basename(path) %in% c("initialization.rds", "loop_exit.rds")
  }
  if (capture == "memory") {
    owner$saveRDS <- function(object, file = "", ...) {
      if (capture_path(file)) {assign(basename(file), object, captures); return(invisible(NULL))}
      base::saveRDS(object, file, ...)
    }
    owner$readRDS <- function(file, ...) {
      if (capture_path(file)) {
        pc_require(exists(basename(file), captures, inherits = FALSE), "Requested capture was not executed")
        return(get(basename(file), captures, inherits = FALSE))
      }
      base::readRDS(file, ...)
    }
  }
  started <- proc.time()
  base::source(file.path(repo, "scripts/run_quantile_audit_integration.R"), local = owner)
  report <- jsonlite::read_json(file.path(out, "evidence.json"), simplifyVector = FALSE)
  pc_require(length(report$rows) > 0 && all(vapply(report$rows,
    function(row) identical(row$status, "pass"), FALSE)), "Actual quantile driver did not pass")
  cap <- if (capture == "memory") get("loop_exit.rds", captures) else
    readRDS(file.path(out, "loop_exit.rds"))
  pc_require(cap$iter == expected_iterations && identical(cap$local_scope$shared_input_binding, f$input_binding),
    "Actual fit changed the input identity or bounded iteration limit")
  if (capture == "memory") pc_require(!any(file.exists(file.path(out,
    c("initialization.rds", "loop_exit.rds")))), "In-memory capture wrote a full capture")
  list(capture = cap, owner = owner, variant = variant, probability = probability,
    elapsed_seconds = unname((proc.time() - started)["elapsed"]), capture_mode = capture)
}

pc_quantile_predict <- function(result) {
  p <- result$probability
  location <- shared_quantile_location_draws(result, n_draws = 64L, seed = 4811L + round(p*100))
  # Deliberately preserve the established sequence: state-location RNG,
  # scale/skewness RNG on that continuing stream, then a separate residual seed.
  factor <- result$capture$new.gamsig.out$factors[[1L]]
  draws <- result$owner$e$qfe_draw(factor, 64L)
  set.seed(5831L + round(p*100)); predictive <- location
  for (h in 1:28) for (i in 1:64) predictive[i, h] <- exdqlm::rexal(1L, p,
    location[i, h], draws$sigma[i], draws$gamma[i])
  pc_require(all(is.finite(predictive)), "Nonfinite predictive observation draws")
  list(forecast_log1p = predictive,
    rng_after = get(".Random.seed", .GlobalEnv), location_seed = 4811L + round(p*100),
    residual_seed = 5831L + round(p*100))
}

pc_controls <- function(scope) scope[intersect(c("lambda", "c_factor", "epsilon",
  "df", "df1", "df2", "df.discrep", "df_covs", "df_trans", "df_t", "df_s1",
  "df_s2", "df_s67", "dim.df", "PriorSigma", "PriorGamma", "m0", "C0",
  "fix.gamma", "fix.sigma", "trend.comp", "seas.comp", "harmonics"), names(scope))]

pc_make_result <- function(repo, fixture, out, variant, probability = NULL, driver_out = NULL) {
  f <- readRDS(file.path(fixture, "fixture.rds"))
  pc_require(identical(f$kind, "precalibration_synthetic_fixture_v1") &&
    identical(f$variant, variant) && isTRUE(f$fixture$view$synthetic_fixture),
    "Only the registered synthetic fixture may be fitted")
  started <- proc.time()
  if (startsWith(variant, "N-")) {
    pc_require(is.null(probability), "Gaussian jobs have no constituent probability")
    controls <- shared_gaussian_fixture_controls(n_draws = 64L)
    fit <- shared_gaussian_fit(f$fixture$view, f$fixture$products, variant, f$direct, controls, repo)
    forecast_seed <- controls$seed + 101L
    pred <- calibration_gaussian_forecast(fit$fit, variant, forecast_seed,
      n_samp = 64L, repo_root = repo, support_policy = "clip_zero")
    theta <- fit$fit$new_theta
    small <- list(mean = as.numeric(theta$sm[, ncol(theta$sm)]),
      covariance = theta$sC[, , dim(theta$sC)[3L]])
    result <- list(forecast_matrix = pred$forecast_matrix, adapted = pred,
      endpoint_summaries = small, controls = fit$controls,
      diagnostics = list(status = if (variant == "N-U-T1") "closed_form_fixture" else
        paste0("bounded_fixture_", fit$fit$convergence_reason),
        iterations = fit$fit$iterations_completed, warnings = fit$warnings,
        diagnostics_qualified = FALSE),
      model_specification = pred$adapter$model_specification,
      seed = list(fit = controls$seed, forecast = forecast_seed))
  } else {
    if (is.null(driver_out)) driver_out <- file.path(out, "driver")
    fit <- pc_quantile_fit(repo, fixture, driver_out, variant, probability)
    pred <- pc_quantile_predict(fit); cap <- fit$capture; scope <- cap$local_scope
    theta <- cap$new.theta.out
    actual <- if (grepl("-U-T1$", variant)) scope$univ_covariate_state else theta$direct_regression_metadata
    result <- list(probability = probability, forecast_log1p = pred$forecast_log1p,
      endpoint_summaries = list(mean = as.numeric(theta$sm[, ncol(theta$sm)]),
        covariance = theta$sC[, , dim(theta$sC)[3L]],
        sigma_mean = as.numeric(cap$new.gamsig.out$E.sigma),
        gamma_mean = as.numeric(cap$new.gamsig.out$E.gam)),
      controls = pc_controls(scope), model_specification = calibration_model_specification(actual),
      diagnostics = list(status = "bounded_fixture_iteration_cap", iterations = as.integer(cap$iter),
        diagnostics_qualified = FALSE, warnings = fit$owner$warnings_seen,
        observation_counts = rowSums(is.finite(scope$y)),
        factor_observation_counts = vapply(cap$new.gamsig.out$factors,
          function(a) a$payload$statistics$N, 0),
        factor_ids = vapply(cap$new.gamsig.out$factors, function(a) a$factor_id, ""),
        commit_ids = vapply(cap$new.gamsig.out$factors, function(a) a$commit_id, ""),
        factor_quadrature_accepted = all(vapply(cap$new.gamsig.out$factors,
          function(a) isTRUE(a$payload$converged), FALSE))),
      seed = list(fit = 20261206L, forecast = 4811L,
        state_location = pred$location_seed, predictive_residual = pred$residual_seed,
        scale_shape_stream = "continues_after_state_location_without_reset"),
      projection = list(method = if (grepl("-U-T1$", variant))
        "joint_endpoint_recursive_discount_full_loading_then_exal_replicates" else
        "native_forecast_gaussian_marginals_full_loading_then_exal_replicates"))
  }
  result$kind <- "bounded_precalibration_worker_result_v1"
  result$variant <- variant; result$target_dates <- f$fixture$view$calendar$forecast_dates
  result$binding <- f$binding; result$elapsed_seconds <- unname((proc.time() - started)["elapsed"])
  result$synthetic_fixture <- TRUE; result$production_fitting_qualified <- FALSE
  result$source_adopted <- FALSE; result$historical_draws_saved <- FALSE
  result$exact_restart <- FALSE
  cco_check_small(result$endpoint_summaries, "endpoint summaries")
  result
}
