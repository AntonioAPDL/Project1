#!/usr/bin/env Rscript
# Read retained fits and postprocessing; never refit or change publication files.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 7L) stop("Expected run_root family T start end residual_threshold output_json")
run_root <- normalizePath(args[[1L]], mustWork = TRUE)
family <- args[[2L]]
expected_T <- as.integer(args[[3L]])
start <- as.Date(args[[4L]])
end <- as.Date(args[[5L]])
threshold <- as.numeric(args[[6L]])
output <- args[[7L]]
is_uni <- identical(family, "ndlm_univar_keep")
key <- if (is_uni) "ndlm_univar" else "ndlm_main"
suffix <- if (is_uni) "50_NDLM_univar_synth_DISC" else "50_NDLM_synth_DISC"
fit_path <- file.path(run_root, "fit", key, "outputs", paste0("DISC_variables_", suffix, ".RData"))
summary_path <- file.path(run_root, "fit", key, "logs", if (is_uni) "ndlm_univar_theory_summary.log" else "ndlm_theory_summary.log")
checks <- list()
add <- function(name, ok) checks[[name]] <<- isTRUE(ok)
sha <- function(path) strsplit(system2("sha256sum", shQuote(path), stdout = TRUE), " ", fixed = TRUE)[[1L]][[1L]]
result <- tryCatch({
  cfg <- yaml::read_yaml(file.path(run_root, "resolved_config.yaml"))
  manifest <- yaml::read_yaml(file.path(run_root, "run_manifest.yaml"))
  for (stage in c("data_prep_shared", "fit", "post", "validate", "report")) {
    add(paste0("stage_", stage), identical(manifest$stages[[stage]]$status, "pass"))
  }
  add("cold_start", !isTRUE(cfg$fit$warm_start$enabled))
  history <- utils::read.csv(file.path(run_root, "inputs/shared/retros/retros.csv"), check.names = FALSE)
  dates <- as.Date(history[["Date"]])
  add("history_bounds", length(dates) == expected_T && as.character(min(dates)) == as.character(start) && as.character(max(dates)) == as.character(end))
  add("history_daily_unique", !anyNA(dates) && !anyDuplicated(dates) && all(diff(dates) == 1))
  env <- new.env(parent = emptyenv())
  load(fit_path, envir = env)
  state <- get(paste0(key, "_theory_state"), env, inherits = FALSE)
  theta <- get(paste0("new.theta.out_", suffix), env, inherits = FALSE)
  text <- readLines(summary_path, warn = FALSE)
  kv <- strsplit(text, "=", fixed = TRUE)
  summary <- setNames(lapply(kv, function(x) paste(x[-1L], collapse = "=")), vapply(kv, `[[`, character(1), 1L))
  add("completed_or_converged", identical(summary$converged, "true"))
  add("fitted_history_length", identical(as.integer(state$T), expected_T) && ncol(theta$sm) == expected_T)
  add("forecast_horizon", as.integer(state$K_max) == 28L && as.integer(state$K_overlap) == 8L)
  mode <- if (identical(family, "ndlm_main_drop")) "drop" else "keep"
  add("forecast_transfer_mode", identical(theta$forecast_horizon$forecast_transfer_mode, mode))
  add("explicit_scale", identical(theta$internal_scale, "log1p_cms"))
  add("finite_state_means", all(is.finite(theta$sm)) && all(vapply(theta$sm_ens, function(x) all(is.finite(x)), logical(1))))
  add("positive_observation_variance", length(state$sigma_by_source) >= 1L && all(is.finite(state$sigma_by_source)) && all(state$sigma_by_source > 0))
  dims <- state$state_dim_by_lead
  expected_dimensions <- if (is.data.frame(dims) && "state_dim" %in% names(dims)) as.integer(dims$state_dim) else vapply(theta$forecast_gauge_loading, length, integer(1))
  add("full_gauge_loadings", is.list(theta$forecast_gauge_loading) && length(theta$forecast_gauge_loading) == 28L && length(expected_dimensions) == 28L && all(vapply(seq_len(28L), function(k) length(theta$forecast_gauge_loading[[k]]) == expected_dimensions[[k]] && all(is.finite(theta$forecast_gauge_loading[[k]])), logical(1))))
  # Every retained covariance slice is checked, including historical slices.
  covariance_minimum <- function(array) {
    d <- dim(array)
    if (length(d) != 3L || d[[1L]] != d[[2L]] || !all(is.finite(array))) return(-Inf)
    if (d[[3L]] == 0L) return(Inf)
    min(vapply(seq_len(d[[3L]]), function(i) min(eigen((array[, , i] + t(array[, , i])) / 2, symmetric = TRUE, only.values = TRUE)$values), numeric(1)))
  }
  minimum_eigenvalue <- min(c(covariance_minimum(theta$sC), vapply(theta$sC_ens, covariance_minimum, numeric(1))))
  add("finite_positive_semidefinite_covariances", is.finite(minimum_eigenvalue) && minimum_eigenvalue >= -1e-8)
  residual <- NULL
  if (is_uni) {
    add("integrated_student_t", identical(theta$predictive_distribution$family, "student_t") && isTRUE(theta$predictive_distribution$observation_variance_integrated))
  } else {
    residual <- c(sigma = state$state_factor_consistency$sigma_mean_update_max_relative,
                  forecast_covariance = state$state_factor_consistency$forecast_cov_update_max_relative)
    add("final_state_refreshed", isTRUE(state$state_factor_consistency$final_state_refreshed))
    add("factor_update_residual", length(residual) == 2L && all(is.finite(residual)) && max(residual) <= threshold)
    add("honest_objective_metadata", identical(state$objective_type, "partial_objective_proxy"))
    factors <- state$variational_factors$observation_variance
    shape <- factors$shape
    rate <- factors$rate
    add("saved_variational_factors", is.numeric(shape) && is.numeric(rate) && "usgs" %in% names(shape) && "usgs" %in% names(rate) && all(is.finite(c(shape, rate))) && all(shape > 1) && all(rate > 0))
    add("prediction_factor_identity", identical(theta$observation_variance, factors))
    expected_epsilon <- cfg$models$ndlm_main$prior$forecast_cov$epsilon
    if (is.null(expected_epsilon)) expected_epsilon <- expected_T
    add("effective_prior_concentration", abs(state$forecast_prior$epsilon0 - expected_epsilon) <= 1e-8)
  }
  model_id <- switch(family, ndlm_main_keep = "ndlm_main_synth_keep", ndlm_main_drop = "ndlm_main_synth_drop", ndlm_univar_keep = "ndlm_univar_synth_keep")
  post_root <- file.path(run_root, "post/outputs", basename(run_root))
  summary_table <- utils::read.csv(file.path(post_root, "tables/crps_forecast_summary.csv"), check.names = FALSE)
  scores <- summary_table[summary_table$model_id == model_id & summary_table$horizon_days == 28L, , drop = FALSE]
  add("gaussian_score_export", nrow(scores) == 1L && all(is.finite(scores$mean_crps)) && all(scores$n_valid == 28L))
  add("forecast_monte_carlo_count", nrow(scores) == 1L && all(scores$n_samples_nominal == cfg$post$ndlm_forecast_draws) && all(scores$n_samples_eff_min == cfg$post$ndlm_forecast_draws))
  add("score_scale", nrow(scores) == 1L && all(scores$score_scale == "log_cms_plus1"))
  prediction_path <- file.path(run_root, "post/cache/y_reps_ndlm_log1p.rds")
  predictions <- readRDS(prediction_path)
  add("actual_forecast_draws", is.matrix(predictions) && is.numeric(predictions) && identical(dim(predictions), c(as.integer(cfg$post$ndlm_forecast_draws), 28L)) && all(is.finite(predictions)))
  per_time <- utils::read.csv(file.path(post_root, "tables/crps_forecast_per_time.csv"), check.names = FALSE)
  daily <- per_time[per_time$model_id == model_id, , drop = FALSE]
  add("forecast_verification_dates", nrow(daily) == 28L && identical(as.character(as.Date(daily$forecast_date)), as.character(seq(end + 1L, by = "day", length.out = 28L))))
  prediction_metadata <- list(schema_version = 1L, run_id = basename(run_root), cutoff = format(end, "%Y%m%d"),
       family = family, model_id = model_id, internal_scale = theta$internal_scale,
       prediction_path = prediction_path, prediction_sha256 = sha(prediction_path),
       draws = nrow(predictions), horizon_days = ncol(predictions),
       target_dates = as.character(seq(end + 1L, by = "day", length.out = 28L)),
       predictive_method = if (is_uni) "integrated_student_t" else "gaussian_variational_scale_mixture",
       sample_dependence = "marginal_per_lead", seed = cfg$post$ndlm_forecast_seed,
       gauge_projection = if (is_uni) "integrated_student_t" else "full_state",
       requested_forecast_resampling = isTRUE(cfg$post$ndlm_forecast_resample))
  list(passed = all(unlist(checks)), numerical_complete = all(unlist(checks)), checks = checks, model_id = model_id, family = family,
       expected_T = expected_T, effective_start = as.character(start), effective_end = as.character(end),
       convergence = summary[c("converged", "iterations_completed", "convergence_reason")],
       factor_update_residual = residual, residual_threshold = threshold,
       minimum_covariance_eigenvalue = minimum_eigenvalue,
       fit_path = fit_path, fit_sha256 = sha(fit_path), fit_bytes = file.info(fit_path)$size,
       score_summary = scores, score_summary_sha256 = sha(file.path(post_root, "tables/crps_forecast_summary.csv")),
       prediction_metadata = prediction_metadata,
       publication_promotion = FALSE)
}, error = function(e) list(passed = FALSE, checks = checks, error = conditionMessage(e), family = family))
result$checked_at <- format(Sys.time(), tz = "UTC", usetz = TRUE)
dir.create(dirname(output), recursive = TRUE, showWarnings = FALSE)
jsonlite::write_json(result, output, pretty = TRUE, auto_unbox = TRUE, null = "null", na = "null", digits = 16)
if (!isTRUE(result$passed)) quit(save = "no", status = 1L)
