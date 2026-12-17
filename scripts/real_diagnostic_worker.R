#!/usr/bin/env Rscript
args <- commandArgs(TRUE)
stopifnot(length(args) >= 3L)
mode <- args[1]; repo <- normalizePath(args[2]); runtime <- normalizePath(args[3]); setwd(repo)
source(file.path(repo, "R/calibration/real_diagnostic.R")); qd_load(repo)
campaign <- qd_read(file.path(runtime, "campaign.json")); qd_validate_campaign(campaign)
if (mode == "prepare") {
  qd_prepare(repo, runtime)
} else if (mode == "fit") {
  stopifnot(length(args) == 6L)
  id <- args[4]; variant <- args[5]; probability <- if (args[6] == "none") NULL else as.numeric(args[6])
  stopifnot(grepl("^[A-Za-z0-9_.-]+$", id), variant %in% calibration_models())
  driver <- file.path(runtime, "drivers", id)
  out <- file.path(runtime, "jobs", id)
  stopifnot(!file.exists(out), !file.exists(driver)); dir.create(out, recursive = TRUE)
  started <- proc.time()
  manifest <- qd_read(file.path(runtime, "inputs", variant, "driver_manifest.json"))
  input_path <- qd_checked(manifest$prepared_input)
  result <- if (startsWith(variant, "N-")) {
    stopifnot(is.null(probability)); qd_gaussian(repo, readRDS(input_path), variant, campaign)
  } else qd_quantile(repo, runtime, variant, probability, driver)
  result$elapsed_seconds <- unname((proc.time()-started)["elapsed"])
  result$input_refs <- list(qd_ref(input_path), qd_ref(file.path(runtime, "inputs", variant, "driver_manifest.json")))
  result$target_dates <- as.character(as.Date(campaign$origin) + 1:28)
  cco_check_small(result$actual_controls, "Actual diagnostic controls")
  path <- file.path(out, "forecast.rds"); saveRDS(result, path, compress = "gzip")
  jsonlite::write_json(list(kind = result$kind, status = "DIAGNOSTIC_FIT_RETURNED", variant = variant,
    probability = probability, converged = result$converged, numerical_status = result$numerical_status,
    iterations = result$iterations, elapsed_seconds = result$elapsed_seconds,
    factor_quadrature_accepted = result$factor_quadrature_accepted,
    covariance_coordinate = result$covariance_coordinate,
    forecast = qd_ref(path), source_adopted = FALSE, calibration_agreed = FALSE,
    production_fitting_qualified = FALSE), file.path(out, "receipt.json"),
    auto_unbox = TRUE, pretty = TRUE, digits = NA, null = "null")
} else stop("Unknown diagnostic worker mode")
