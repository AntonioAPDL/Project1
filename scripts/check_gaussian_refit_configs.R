#!/usr/bin/env Rscript
# Read-only configuration and verification-truth preflight; no unified stages.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 1L) stop("Expected campaign.json path")
campaign_path <- normalizePath(args[[1L]], mustWork = TRUE)
for (p in c("utils_hash.R", "utils_scale.R", "utils_env_capture.R", "preflight.R", "utils_artifact_locator.R", "inputs_shared_validate.R", "deterministic_climate_covariates.R", "config.R")) source(file.path("R/unified", p))
source("R/unified/families/shared_input_helpers.R")
campaign <- jsonlite::fromJSON(campaign_path, simplifyVector = FALSE)
observations_path <- file.path(campaign$settings$article_root, "artifacts/no_refit_revision/results/observations.csv")
observations <- read.csv(observations_path)
records <- lapply(campaign$cases, function(case) {
  cfg <- unified_load_config(case$config_path, repo_root = normalizePath(getwd()))
  resolution <- unified_resolve_usgs_daily_path(cfg, snapshot_root = file.path(case$run_root, "inputs/shared/forecats_bundle"))
  truth <- read.csv(resolution$path)
  dates <- as.Date(truth$date)
  expected <- seq(as.Date(case$expected_end) + 1L, by = "day", length.out = 28L)
  parsed_truth <- family_shared_read_usgs_daily(resolution$path)
  parsed_values <- parsed_truth$data0[match(expected, parsed_truth$Date)]
  article_values <- observations$observed_log1p_cms[match(as.character(expected), observations$target_date)]
  maximum_truth_difference <- max(abs(parsed_values - article_values))
  stopifnot(all(expected %in% dates), !anyDuplicated(dates),
            identical(normalizePath(resolution$path), normalizePath(campaign$verification_truth$copied_path)),
            all(vapply(cfg$inputs$fit$covariates, function(x) file.exists(x$path), logical(1))),
            identical(cfg$inputs$shared$exact_source_snapshot_root, case$source_shared_root),
            !isTRUE(cfg$fit$warm_start$enabled), isTRUE(cfg$post$ndlm_forecast_resample),
            cfg$post$ndlm_forecast_draws == 4096L,
            length(parsed_values) == 28L, all(is.finite(parsed_values)), all(is.finite(article_values)),
            maximum_truth_difference <= 1e-12)
  list(run_id = case$run_id, config_path = case$config_path, passed = TRUE,
       post_truth_path = resolution$path, post_truth_resolution = resolution$origin,
       verification_start = as.character(min(expected)), verification_end = as.character(max(expected)),
       parsed_truth_max_abs_difference_from_article = maximum_truth_difference)
})
sha <- function(path) strsplit(system2("sha256sum", shQuote(path), stdout = TRUE), " ", fixed = TRUE)[[1L]][[1L]]
jsonlite::write_json(list(passed = TRUE, cases = records, campaign_sha256 = sha(campaign_path),
                         article_observations_path = observations_path, article_observations_sha256 = sha(observations_path)),
                     file.path(dirname(campaign_path), "config_preflight.json"), auto_unbox = TRUE, pretty = TRUE)
cat(sprintf("All %d Gaussian configurations and full verification-truth resolutions passed; no fits executed.\n", length(records)))
