#!/usr/bin/env Rscript
# Read-only comparison of the actual input constructors before full-history fits.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 2L) stop("Usage: validate_gaussian_refit_inputs.R ARTICLE_MANIFEST OUTPUT_JSON")
manifest_path <- normalizePath(args[[1L]], mustWork = TRUE)
output_path <- args[[2L]]
source("R/unified/families/shared_input_helpers.R")
source("R/unified/families/ndlm_main/01_inputs.R")
source("R/unified/families/ndlm_univar/01_inputs.R")
source("R/disc_w/02_io_loaders.R")
source("R/disc_w/03_covariates_standardize.R")
manifest <- read.csv(manifest_path, colClasses = "character", check.names = FALSE)
expected_n <- c(`20210123` = 12294L, `20211112` = 12587L,
                `20211221` = 12626L, `20220511` = 12767L, `20221225` = 12995L)
gaussian_families <- c("ndlm_univar_keep", "ndlm_main_drop", "ndlm_main_keep")
sha <- function(path) strsplit(system2("sha256sum", shQuote(path), stdout = TRUE), " ", fixed = TRUE)[[1L]][[1L]]
root_for <- function(row) {
  root <- row$artifact_run_root
  if (is.na(root) || !nzchar(root)) root <- row$run_root
  file.path(root, "inputs", "shared")
}
close_numeric <- function(a, b, label, tol = 1e-12) {
  a <- unname(as.matrix(a)); b <- unname(as.matrix(b))
  if (!identical(dim(a), dim(b)) || !identical(is.na(a), is.na(b))) stop(label, ": dimensions/missingness differ")
  if (!identical(is.finite(a), is.finite(b))) stop(label, ": finiteness differs")
  finite <- is.finite(a) & is.finite(b)
  delta <- if (any(finite)) max(abs(a[finite] - b[finite])) else 0
  if (delta > tol) stop(label, ": numerical difference ", delta)
  delta
}
audit <- list()
for (cutoff in names(expected_n)) {
  date <- as.Date(cutoff, "%Y%m%d")
  rows <- manifest[manifest$cutoff == cutoff, , drop = FALSE]
  stopifnot(nrow(rows) == 9L, !anyDuplicated(rows$family))
  ref <- rows[rows$family == "dqlm_multivar_al_drop", , drop = FALSE]
  stopifnot(nrow(ref) == 1L)
  shared <- root_for(ref)
  feature_path <- file.path(shared, "covariates/covariate_features.csv")
  Sys.setenv(DISC_W_CUTOFF_DATE = as.character(date),
             DISC_W_FORECAST_START_DATE = as.character(date + 1),
             UNIFIED_COVARIATE_FEATURES_CSV = feature_path,
             DISC_W_TRANSFER_FEATURE_MODE = "full",
             DISC_W_TRANSFER_FEATURE_SCALING = "sd",
             DISC_W_TRANSFER_FEATURE_COLUMNS = "")
  quantile <- disc_w_build_covariates_and_retro(list(
    retros_path = file.path(shared, "retros/retros.csv"),
    prism_ppt_path = file.path(shared, "covariates/cov_01_PPT.csv"),
    soil_moisture_path = file.path(shared, "covariates/cov_02_SOIL.csv"),
    pca_components_path = file.path(shared, "covariates/cov_03_PCA.csv")
  ), ranges = c(28L, 8L))
  expected_dates <- seq(as.Date("1987-05-29"), date, by = "day")
  if (!identical(as.character(as.Date(quantile$history_dates)), as.character(expected_dates))) {
    stop("Quantile dates differ at ", cutoff, ": n=", length(quantile$history_dates),
      "; range=", paste(range(as.Date(quantile$history_dates)), collapse = ".."),
      "; first missing=", paste(head(as.character(setdiff(expected_dates, as.Date(quantile$history_dates)))), collapse = ","))
  }
  stopifnot(identical(as.character(as.Date(quantile$history_dates)), as.character(expected_dates)),
            ncol(quantile$Y) == expected_n[[cutoff]], ncol(quantile$X) == 12L)
  reference_retros <- read.csv(file.path(shared, "retros/retros.csv"), check.names = FALSE)
  inputs <- list()
  comparisons <- list()
  for (i in seq_len(nrow(rows))) {
    row <- rows[i, , drop = FALSE]
    root <- root_for(row)
    files <- c("retros/retros.csv", "forecasts/nws_forecast.csv", "forecasts/glofas_forecast.csv",
               "covariates/covariate_features.csv", "covariates/cov_01_PPT.csv",
               "covariates/cov_02_SOIL.csv", "covariates/cov_03_PCA.csv")
    stopifnot(all(file.exists(file.path(root, files))))
    hashes <- setNames(vapply(file.path(root, files), sha, character(1L)), files)
    for (filename in files[2:4]) stopifnot(hashes[[filename]] == sha(file.path(shared, filename)))
    retrospective <- read.csv(file.path(root, files[[1L]]), check.names = FALSE)
    stopifnot(identical(as.character(as.Date(retrospective$Date)), as.character(expected_dates)))
    response_delta <- close_numeric(retrospective[, c("USGS", "GloFAS", "NWS3.0")],
      reference_retros[, c("USGS", "GloFAS", "NWS3.0")], paste(cutoff, row$family, "responses"))
    inputs[[row$family]] <- list(run_id = row$run_id, shared_root = root,
      sha256 = as.list(hashes), response_max_abs_difference = response_delta)
    if (!row$family %in% gaussian_families) next
    Sys.setenv(NDLM_SHARED_INPUT_ROOT = root, NDLM_RETROS_CSV = file.path(root, files[[1L]]),
      NDLM_NWS_FORECAST_CSV = file.path(root, files[[2L]]),
      NDLM_GLOFAS_FORECAST_CSV = file.path(root, files[[3L]]),
      UNIFIED_COVARIATE_FEATURES_CSV = file.path(root, files[[4L]]),
      UNIFIED_CUTOFF_DATE = as.character(date))
    if (row$family == "ndlm_univar_keep") {
      loaded <- ndlm_univar_load_inputs(list(horizon_cap = 28L))
      dates <- loaded$dates_hist; X <- loaded$X_hist; X_f <- loaded$X_future
    } else {
      loaded <- ndlm_theory_load_inputs(28L)
      dates <- family_shared_pick_date_column(retrospective, cov_name = "RETROS")[is.finite(retrospective$USGS)]
      X <- loaded$X; X_f <- loaded$X_future
      stopifnot(ncol(loaded$forecast$nws_members) == 7L,
                ncol(loaded$forecast$glofas_members) == 51L,
                all(rowSums(is.finite(loaded$forecast$nws_members))[1:8] == 7L),
                all(rowSums(is.finite(loaded$forecast$nws_members))[9:28] == 0L),
                all(rowSums(is.finite(loaded$forecast$glofas_members)) == 51L))
      close_numeric(do.call(cbind, loaded$retros)[, c("usgs", "glofas", "nws")],
                    t(quantile$Y), paste(cutoff, row$family, "three responses"))
    }
    stopifnot(identical(as.character(as.Date(dates)), as.character(as.Date(quantile$history_dates))),
      identical(colnames(X), colnames(quantile$X)),
      identical(as.character(as.Date(if (!is.null(loaded$forecast_dates)) loaded$forecast_dates else loaded$forecast$forecast_dates)), as.character(as.Date(quantile$forecast_dates))),
      loaded$forecast$K_max == 28L, loaded$forecast$K_vec[["nws"]] == 8L,
      loaded$forecast$K_vec[["glofas"]] == 28L)
    comparisons[[row$family]] <- list(
      response_max_abs_difference = close_numeric(loaded$y, quantile$Y[1L, ], paste(cutoff, row$family, "gauge")),
      X_max_abs_difference = close_numeric(X, quantile$X, paste(cutoff, row$family, "X")),
      X_future_max_abs_difference = close_numeric(X_f, quantile$X_f, paste(cutoff, row$family, "X_future")))
  }
  audit[[cutoff]] <- list(start = "1987-05-29", end = as.character(date),
    historical_rows = expected_n[[cutoff]], feature_names = colnames(quantile$X),
    forecast_start = as.character(date + 1), forecast_end = as.character(date + 28),
    comparisons = comparisons, source_inputs = inputs)
  cat("PASS", cutoff, expected_n[[cutoff]], "historical rows; 3 Gaussian designs match quantile design\n")
}
dir.create(dirname(output_path), recursive = TRUE, showWarnings = FALSE)
jsonlite::write_json(list(passed = TRUE, numerical_tolerance = 1e-12,
  manifest_path = manifest_path, manifest_sha256 = sha(manifest_path),
  cutoffs = audit, scale = "log1p_cms", feature_scaling = "history_sd_only",
  initial_missing_lags = "existing zero fill convention",
  validated_utc = format(Sys.time(), tz = "UTC", usetz = TRUE)),
  output_path, auto_unbox = TRUE, pretty = TRUE, digits = 17, null = "null")
