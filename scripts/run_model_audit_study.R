#!/usr/bin/env Rscript
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 4L) stop("Usage: run_model_audit_study.R <config.json> <synthetic|real|terminal> <case-dir> <model>")
cfg <- jsonlite::read_json(args[[1]], simplifyVector = TRUE)
stage <- args[[2]]; out <- normalizePath(args[[3]], mustWork = FALSE); model <- args[[4]]
for (v in c("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")) do.call(Sys.setenv, setNames(list("1"), v))
set.seed(cfg$seed)
source("R/environmetrics/02_helpers_core.R")
source("R/model_audit/study.R")
if (stage == "synthetic") {
  repetition <- suppressWarnings(as.integer(Sys.getenv("MODEL_AUDIT_REPETITION", "1")))
  data <- audit_synthetic_inputs(cfg$simulation_length, 12L, cfg$seed + repetition)
  d <- if (identical(Sys.getenv("MODEL_AUDIT_DISCOUNT_ALTERNATIVE"), "1")) cfg$discount_alternative else cfg$discount_reference
  result <- audit_run_case(data$inputs, data$truth, cfg, model, out, discount = d,
                          native_prior = identical(Sys.getenv("MODEL_AUDIT_NATIVE_PRIOR"), "1"))
} else if (stage == "real") {
  bundle <- normalizePath(file.path(out, "..", "inputs"), mustWork = TRUE)
  Sys.setenv(NDLM_RETROS_CSV = file.path(bundle, "retros.csv"),
    NDLM_NWS_FORECAST_CSV = file.path(bundle, "nws_forecast.csv"),
    NDLM_GLOFAS_FORECAST_CSV = file.path(bundle, "glofas_forecast.csv"),
    UNIFIED_COVARIATE_FEATURES_CSV = file.path(bundle, "covariate_features.csv"),
    UNIFIED_CUTOFF_DATE = cfg$scored_origin)
  family <- if (startsWith(model, "N-U")) "ndlm_univar" else "ndlm_main"
  e <- audit_load_family(family)
  constants <- audit_constants(e, family, cfg, cfg$discount_reference)
  constants$horizon_cap <- constants$forecast_horizon_cap <- as.integer(cfg$forecast_horizon)
  x <- if (family == "ndlm_main") e$ndlm_theory_load_inputs(cfg$forecast_horizon) else e$ndlm_univar_load_inputs(constants)
  if (is.null(x$dates_hist)) x$dates_hist <- as.Date(read.csv(file.path(bundle, "retros.csv"))$Date)
  x$T <- length(x$y)
  x$cutoff_date <- as.Date(cfg$scored_origin)
  x$forecast_start_date <- x$cutoff_date + 1L
  stopifnot(all(x$dates_hist >= as.Date(cfg$observation_start)), all(x$dates_hist <= as.Date(cfg$scored_origin)))
  truth <- read.csv(file.path(bundle, "verification.csv"))
  stopifnot(all(as.Date(truth$Date) <= as.Date(cfg$observation_end)), nrow(truth) == cfg$forecast_horizon)
  result <- audit_run_case(x, truth$USGS, cfg, model, out)
} else if (stage == "terminal") {
  # Historical filtering only. No post-2022 observations or forecast inputs.
  bundle <- normalizePath(file.path(out, "..", "terminal_inputs"), mustWork = TRUE)
  y <- read.csv(file.path(bundle, "retros.csv")); features <- read.csv(file.path(bundle, "covariate_features.csv"))
  stopifnot(identical(y$Date, features$date), all(as.Date(y$Date) >= as.Date(cfg$observation_start)),
            all(as.Date(y$Date) <= as.Date(cfg$observation_end)))
  e <- audit_load_family("ndlm_univar"); constants <- audit_constants(e, "ndlm_univar", cfg, cfg$discount_reference)
  X <- e$family_shared_build_feature_matrices(file.path(bundle, "covariate_features.csv"),
    history_dates = as.Date(y$Date), forecast_dates = as.Date(character()),
    scale_with_history = TRUE, scale_mode = "sd")$history
  inp <- list(y = y$USGS, X_hist = X, X_future = matrix(0, 1, ncol(X)), forecast = list(K_max = 1L))
  m <- e$ndlm_univar_build_model_sequences(inp, constants)
  f <- e$ndlm_univar_filter_forward(y = y$USGS, F_mat = m$F_hist, G_array = m$G_hist, W_star_array = NULL,
    discount_mat = m$discount_mat, m0 = m$m0, C0_star = m$C0_star, n0 = constants$n0, S0 = constants$S0,
    backend = "cpp", stabilization = constants$stabilization)
  dir.create(out, recursive = TRUE, showWarnings = FALSE)
  result <- list(status = "historical_filter_completed", n = nrow(y), dates = range(y$Date),
                 n_T = tail(f$n, 1), S_T = tail(f$S, 1), state_mean = f$m[, nrow(y)])
  jsonlite::write_json(result, file.path(out, "terminal_summary.json"), auto_unbox = TRUE, pretty = TRUE)
  quit(status = 0L)
} else stop("Unknown stage")
write.csv(result, file.path(out, "scores.csv"), row.names = FALSE)
