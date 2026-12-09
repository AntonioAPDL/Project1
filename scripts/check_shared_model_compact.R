#!/usr/bin/env Rscript
# Actual bounded-fit forecasts through the established compact producers.
# No fitting, source access or production-result replacement occurs here.
args <- commandArgs(TRUE)
if (length(args) != 4L) stop("Usage: check_shared_model_compact.R REPO NEW_OUTPUT GAUSSIAN_FITS QUANTILE_CONSTITUENTS")
root <- normalizePath(args[1], mustWork = TRUE)
out <- normalizePath(args[2], mustWork = FALSE)
if (file.exists(out)) stop("Use a fresh output directory")
setwd(root)
for (name in c("compact_outputs.R", "driver_adapters.R", "finalize_forecast.R", "producer_handoff.R",
               "shared_inputs_v2.R", "shared_product_forecasts_v2.R", "shared_model_inputs.R"))
  source(file.path(root, "R/calibration", name))
source(file.path(root, "R/model_audit/shared_consumer_fixture.R"))
gaussian_path <- normalizePath(args[3], mustWork = TRUE)
quantile_path <- normalizePath(args[4], mustWork = TRUE)
gaussian <- readRDS(gaussian_path); quantiles <- readRDS(quantile_path)
expected <- calibration_models()
stopifnot(setequal(names(gaussian), expected[startsWith(expected, "N-")]),
          setequal(names(quantiles), expected[!startsWith(expected, "N-")]))
fixture <- shared_model_fixture()
origin <- fixture$view$origin
dates <- fixture$view$calendar$forecast_dates
expected_binding <- shared_model_inputs(fixture$view, fixture$products, "N-U-T1",
  list(enabled = TRUE, feature_names = c("PPT", "SOIL"), prior_variance = .7,
    discount = .9999), repo_root = root)$binding
check_binding <- function(binding, variant, target_dates) {
  keys <- c("origin", "history_rows", "information_cutoff_utc", "feature_identity_sha256",
    "product_identity_sha256", "observation_identity_sha256", "state_dates", "forecast_dates")
  stopifnot(identical(binding$kind, "shared_model_input_binding_v1"),
    identical(binding$variant, variant), isTRUE(binding$synthetic_fixture),
    identical(binding$historical_availability_qualified, FALSE),
    identical(binding$source_editions_qualified, FALSE),
    identical(binding$production_fitting_authorized, FALSE),
    identical(as.character(target_dates), as.character(dates)))
  for (key in keys) stopifnot(identical(binding[[key]], expected_binding[[key]]))
}
actual_quantile_controls <- function(item) {
  path <- file.path(item$output, "bounded_fit.rds")
  captured <- readRDS(path)
  scope <- captured$local_scope
  stopifnot(captured$iter == item$iterations,
    identical(scope$shared_input_binding, item$binding),
    all(c("lambda", "PriorSigma", "PriorGamma", "m0", "C0") %in% names(scope)))
  keys <- c("lambda", "c_factor", "epsilon", "df", "df1", "df2", "df.discrep",
    "df_covs", "df_trans", "df_t", "df_s1", "df_s2", "df_s67", "dim.df",
    "PriorSigma", "PriorGamma", "m0", "C0", "fix.gamma", "fix.sigma",
    "trend.comp", "seas.comp", "harmonics")
  controls <- scope[intersect(keys, names(scope))]
  cco_check_small(controls, "actual constituent controls")
  list(probability = item$probability, controls = controls,
    numerical_factor = list(orders = c(8L, 16L, 32L, 64L, 128L), tolerance = 1e-7),
    captured_fit = cco_file_ref(path))
}
dir.create(out, recursive = TRUE)
truth_file <- file.path(out, "synthetic_verification.rds")
saveRDS(data.frame(target_date = dates, observed_raw = fixture$truth_raw), truth_file)
truth_ref <- cco_file_ref(truth_file)
source_revision <- paste0(trimws(system2("git", c("rev-parse", "HEAD"), stdout = TRUE)),
                          "+explicit_executed_source_hashes")
own_ref <- cco_file_ref(file.path(root, "scripts/check_shared_model_compact.R"))
records <- list()
rng_state <- function() {
  present <- exists(".Random.seed", envir = .GlobalEnv, inherits = FALSE)
  list(present = present, seed = if (present) get(".Random.seed", envir = .GlobalEnv) else NULL)
}
make_metadata <- function(variant, run_id, effective, iterations, input_refs, source_refs,
                          fit_seed, forecast_seed, status = "bounded_fixture_iteration_cap") {
  list(run_id = run_id, origin = origin, role = "fixture", variant = variant,
    decision_time = paste0(origin, "T23:59:00Z"), source_revision = source_revision,
    effective_config = effective,
    seed = list(fit = fit_seed, forecast = forecast_seed,
      kind = "explicit_fixture_seeds_not_a_production_selection"),
    status = status, iterations = iterations, diagnostics_qualified = FALSE,
    representation_kind = "monte_carlo_marginals", input_refs = input_refs,
    source_refs = calibration_merge_refs(source_refs, list(own_ref)))
}
check_record <- function(variant, path, predicted, input_object, before_rng) {
  reloaded <- cco_read(path, expected_role = "fixture", expected_origin = origin)
  expected_scores <- cco_score(predicted, fixture$truth_raw)
  expected_scores$per_target$target_date <- dates
  stopifnot(identical(reloaded$record$forecast_matrix, predicted),
    identical(reloaded$record$scores, expected_scores),
    all(apply(reloaded$record$final_quantiles_raw, 2, function(x) all(diff(x) >= 0))),
    identical(input_object, readRDS(if (startsWith(variant, "N-")) gaussian_path else quantile_path)),
    identical(rng_state(), before_rng),
    !reloaded$record$capabilities$exact_restart,
    !reloaded$record$capabilities$unrestricted_resynthesis)
  files <- list.files(path, full.names = TRUE)
  list(variant = variant, status = "PASS", role = "fixture", targets = ncol(predicted),
    forecast_values_per_target = nrow(predicted), compact_files = lapply(files, function(p)
      c(cco_file_ref(p), list(bytes = unname(file.info(p)$size)))),
    retained_bytes = sum(file.info(files)$size),
    exact_score_replay = TRUE, input_fit_object_unchanged = TRUE,
    score_readback_changed_rng = FALSE,
    maximum_payload_bytes = unname(file.info(file.path(path, "forecast.rds"))$size),
    scientific_inference = "synthetic implementation check; no forecast-skill or convergence claim")
}
for (variant in names(gaussian)) {
  result <- gaussian[[variant]]; forecast_seed <- as.integer(result$controls$seed + 101L)
  check_binding(result$inputs$binding, variant, result$inputs$forecast_dates)
  meta <- make_metadata(variant, paste0("shared_", variant), result$controls,
    result$fit$iterations_completed, list(cco_file_ref(gaussian_path)), result$source_refs,
    result$controls$seed, forecast_seed,
    if (identical(variant, "N-U-T1")) "closed_form_fixture" else
      paste0("bounded_fixture_", result$fit$convergence_reason))
  # Independent invocation of the established adapter proves finalization did
  # not change the predicted matrix, while cco_read must leave RNG untouched.
  reference <- calibration_gaussian_forecast(result$fit, variant, forecast_seed,
    n_samp = result$controls$n_draws, repo_root = root)
  finalized <- calibration_finalize_gaussian(result$fit, dates, meta, file.path(out, variant),
    forecast_seed, n_samp = result$controls$n_draws, repo_root = root,
    observed_raw = fixture$truth_raw, verification_refs = list(truth_ref))
  rng <- rng_state()
  records[[variant]] <- check_record(variant, file.path(out, variant), reference$forecast_matrix,
    gaussian, rng)
}
for (variant in names(quantiles)) {
  group <- quantiles[[variant]]
  stopifnot(length(group) == 7L)
  probabilities <- unname(vapply(group, function(x) x$probability, numeric(1)))
  stopifnot(identical(sort(probabilities), cco_probabilities))
  group <- group[order(probabilities)]
  cohort <- paste0("shared_", variant)
  forecast_seed <- 4811L
  effective <- list(numerical_method = "actual_legacy_coordinates_structured_ig_synthetic",
    max_sweeps = 4L, forecast_horizon = 28L, direct_regression = TRUE,
    purpose = "bounded_shared_input_qualification",
    actual_constituent_controls = lapply(group, actual_quantile_controls))
  constituents <- lapply(seq_along(group), function(k) {
    item <- group[[k]]
    check_binding(item$binding, variant, item$target_dates)
    stopifnot(is.matrix(item$forecast_log1p), ncol(item$forecast_log1p) == 28L,
      all(is.finite(item$forecast_log1p)), is.list(item$model_specification),
      item$iterations == 4L, length(item$fit_seed) == 1L,
      is.list(item$projection_rng), length(item$projection_rng) > 0L)
    refs <- calibration_merge_refs(item$source_refs, list(own_ref))
    metadata <- make_metadata(variant, paste0(cohort, "_", k), effective, item$iterations,
      list(cco_file_ref(quantile_path)), refs, item$fit_seed, forecast_seed)
    calibration_quantile_constituent(item$forecast_log1p, item$probability, dates, metadata,
      cohort, scale = "log1p_cms",
      projection = list(method = item$projection_method,
        rng = item$projection_rng,
        source_refs = item$source_refs), model_specification = item$model_specification)
  })
  all_refs <- do.call(calibration_merge_refs, lapply(group, function(x) x$source_refs))
  metadata <- make_metadata(variant, cohort, effective, 4L, list(cco_file_ref(quantile_path)),
    all_refs, group[[1]]$fit_seed, forecast_seed)
  prepared <- calibration_assemble_quantile_constituents(constituents, metadata)
  reference <- calibration_quantile_forecast(prepared$forecast_cube_log1p,
    prepared$probabilities, variant, forecast_seed, grid_M = 101L, repo_root = root)
  calibration_finalize_quantile_constituents(TRUE, constituents, metadata, file.path(out, variant),
    forecast_seed, grid_M = 101L, repo_root = root,
    observed_raw = fixture$truth_raw, verification_refs = list(truth_ref))
  rng <- rng_state()
  records[[variant]] <- check_record(variant, file.path(out, variant), reference$forecast_matrix,
    quantiles, rng)
}
stopifnot(setequal(names(records), expected))
report <- list(kind = "actual_all9_compact_production_qualification", schema_version = 1L,
  status = "PASS", synthetic_fixture = TRUE, variants = records,
  variants_completed = length(records), fitted_quantile_constituents = 42L,
  total_final_compact_bytes = sum(vapply(records, function(x) x$retained_bytes, numeric(1))),
  retained_forecast_draws = TRUE, exact_restart_qualified = FALSE,
  common_physical_input_binding_verified = TRUE,
  common_binding = expected_binding,
  source_editions_qualified = FALSE, input_release_promoted = FALSE,
  full_history_models = 0L, source_adopted = FALSE,
  input_refs = list(cco_file_ref(gaussian_path), cco_file_ref(quantile_path)),
  source_refs = list(own_ref, cco_file_ref(file.path(root, "R/calibration/compact_outputs.R")),
    cco_file_ref(file.path(root, "R/calibration/producer_handoff.R")),
    cco_file_ref(file.path(root, "R/calibration/finalize_forecast.R")),
    cco_file_ref(file.path(root, "R/calibration/driver_adapters.R")),
    cco_file_ref(file.path(root, "R/calibration/shared_model_inputs.R")),
    cco_file_ref(file.path(root, "R/model_audit/shared_consumer_fixture.R"))))
jsonlite::write_json(report, file.path(out, "assessment.json"), pretty = TRUE, auto_unbox = TRUE, digits = NA)
cat(jsonlite::toJSON(list(status = "PASS", actual_variants = length(records),
  compact_bytes = report$total_final_compact_bytes), auto_unbox = TRUE), "\n")
