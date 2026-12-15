#!/usr/bin/env Rscript
# Input-only checks; no model engine is loaded and no fit is run.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 3L) stop("Usage: check_completed_input_diagnostic.R REPO RELEASE NEW_RECEIPT")
repo <- normalizePath(args[[1L]], mustWork = TRUE)
output <- args[[3L]]
if (file.exists(output) || !dir.exists(dirname(output))) stop("A fresh receipt path is required")
source(file.path(repo, "R/calibration/completed_input_diagnostic.R"))
owner <- completed_input_diagnostic(args[[2L]], repo)
need <- function(ok, text) if (!isTRUE(ok)) stop(text, call. = FALSE)
refused <- function(expr) inherits(tryCatch(force(expr), error = identity), "error")
need(refused(owner$view("not-an-origin")), "Unknown origin was accepted")
need(refused(owner$view(owner$origins[[1L]], diagnostic_start = "1993-01-01")),
  "Diagnostic reader accepted a full-history diagnostic")
records <- list()
for (recipe in c("ppt_soil", "ppt_soil_antecedent_interaction")) {
  for (origin in owner$origins) {
    x <- owner$view(origin, recipe = recipe, initial_lag = if (recipe == "ppt_soil") NULL else "zero_before_start")
    view <- x$view
    # These controls only exercise coefficient layout; no prior/discount is
    # calibrated and none is selected for the eventual scientific experiment.
    direct <- list(enabled = TRUE, feature_names = colnames(view$features$X_history),
      prior_variance = 1, discount = 1 - 1e-10)
    need(identical(view$effective_history_start, "2010-01-01") && !view$synthetic_fixture &&
      !view$fit_inputs_ready && !view$fitting_authorized &&
      identical(tail(view$calendar$state_dates, 1L), origin) &&
      !tail(view$observations$observed[, "gauge"], 1L), "State T or diagnostic scope differs")
    bindings <- lapply(names(view$routes), function(variant) {
      mapped <- owner$map(x, variant, direct)
      need(identical(mapped$X, view$features$X_history) &&
        identical(mapped$X_future, view$features$X_future) &&
        identical(mapped$X_direct_hist, mapped$X) && identical(mapped$X_direct_future, mapped$X_future) &&
        identical(mapped$observed_mask, view$observations$observed) &&
        is.na(tail(mapped$y, 1L)) && identical(mapped$forecast_start_date, as.Date(origin)+1) &&
        mapped$direct_regression$forecast_direct_active &&
        all(is.na(mapped$forecast$nws_members[9:28, ])) &&
        !mapped$binding$production_fitting_authorized && !mapped$binding$historical_availability_qualified,
        paste("Common model mapping differs", origin, variant))
      if (grepl("^(AL|exAL)-U-T1$", variant)) need(
        identical(mapped$direct_regression$univariate_quantile_forecast_rule, "historical_discount"),
        "Recursive quantile forecast rule differs")
      list(variant = variant, observations = mapped$binding$observation_identity_sha256,
        feature = mapped$binding$feature_identity_sha256, product = mapped$binding$product_identity_sha256)
    })
    need(length(unique(vapply(bindings, `[[`, "", "feature"))) == 1 &&
      length(unique(vapply(bindings, `[[`, "", "product"))) == 1 &&
      length(unique(vapply(bindings, `[[`, "", "observations"))) == 1,
      "Methods do not share the same prepared inputs")
    records[[length(records)+1L]] <- list(origin = origin, recipe = recipe,
      role = owner$release$origins[[origin]]$role, state_days = length(view$calendar$state_dates),
      observed_counts = as.list(colSums(view$observations$observed)),
      feature_columns = colnames(view$features$X_history),
      feature_sha256 = bindings[[1L]]$feature, product_sha256 = bindings[[1L]]$product,
      observation_sha256 = bindings[[1L]]$observations, variants = names(view$routes),
      all_nine_mapping_checks_passed = TRUE, source_acceptance = FALSE)
    if (origin == owner$origins[[1L]] && recipe == "ppt_soil") {
      changed <- x; changed$view$observations$observed[1L, "gauge"] <- FALSE
      need(refused(owner$map(changed, "N-M-T1", direct)), "Tampered observation mask was accepted")
      changed <- x; changed$products$products$nwm$physical_members_cms[1L, 1L] <- 100
      need(refused(owner$map(changed, "exAL-M-T0", direct)), "Tampered product input was accepted")
      changed <- x; changed$view$fitting_authorized <- TRUE; changed$products$common <- changed$view
      need(refused(owner$map(changed, "AL-U-T1", direct)), "Preparation was relabelled as fitting authority")
      retained <- readRDS(file.path(dirname(owner$release$gefs_held_overlay$base_catalog$path),
        "../weather_input_recovery_20261209_r01/shared_mean_weather/continued_summaries/origin=2021-01-23/weather_summary.rds"))
      summary <- owner$weather_summary(origin)
      need(isTRUE(all.equal(summary$days, retained$days, tolerance = 0, check.attributes = FALSE)) &&
        identical(view$weather_representation$provenance$native_fields, retained$provenance$native_fields),
        "Projection differs from retained typed native weather summary")
    }
  }
}
code <- c("R/calibration/completed_input_diagnostic.R", "scripts/check_completed_input_diagnostic.R",
  "R/calibration/shared_inputs_v2.R", "R/calibration/shared_product_forecasts_v2.R",
  "R/calibration/shared_model_inputs.R", "R/calibration/input_contract.R", "R/unified/covariate_state_spec.R")
identity <- function(path) list(path = normalizePath(path), bytes = unname(file.info(path)$size),
  sha256 = digest::digest(file = path, algo = "sha256"))
result <- list(kind = "completed_input_real_diagnostic_mapping_v1", status = "PASS_INPUT_MAPPING_ONLY",
  input_release = identity(args[[2L]]), code = lapply(file.path(repo, code), identity),
  R_version = R.version.string, packages = list(jsonlite = as.character(packageVersion("jsonlite")),
    digest = as.character(packageVersion("digest"))), origins = length(owner$origins),
  feature_recipes = 2L, mapped_configurations = length(records)*9L, rows = records,
  diagnostic_start = "2010-01-01", direct_controls_are_layout_fixture_only = TRUE,
  direct_prior_variance_fixture = 1, direct_discount_fixture = 1 - 1e-10,
  native_weather_projection_matches_retained_typed_reference = TRUE, negative_controls_passed = 5L,
  calibration_selected = FALSE, source_adopted = FALSE, fitting_authorized = FALSE,
  model_fits_started = 0L, article_changed = FALSE)
jsonlite::write_json(result, output, auto_unbox = TRUE, pretty = TRUE, digits = 17, null = "null")
cat("PASS: ", length(owner$origins), " origins, 918 mappings, no fits\n", sep = "")
