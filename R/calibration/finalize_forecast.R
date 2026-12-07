# Forecast finalization for the new calibration preparation. Source this after
# driver_adapters.R and compact_outputs.R. No fitting or legacy save hooks run.

calibration_merge_refs <- function(...) {
  refs <- unlist(list(...), recursive = FALSE)
  cco_require(is.list(refs) && length(refs) > 0L, "Explicit source references are required")
  paths <- vapply(refs, function(x) x$path, "")
  for (path in unique(paths)) {
    hashes <- vapply(refs[paths == path], function(x) x$sha256, "")
    cco_require(length(unique(hashes)) == 1L, "Conflicting source identities")
  }
  refs[!duplicated(paths)]
}

calibration_finalize_forecast <- function(
    adapted, target_dates, metadata, output_dir,
    observed_raw = NULL, verification_refs = list(), endpoint_summaries = NULL,
    adapter_source = file.path(getwd(), "R/calibration/driver_adapters.R")) {
  cco_require(is.list(adapted) && is.list(adapted$adapter), "Missing explicit forecast adapter result")
  cco_require(identical(metadata$variant, adapted$adapter$variant), "Adapter/record variant mismatch")
  cco_require(identical(metadata$representation_kind, adapted$adapter$representation_kind),
              "Adapter/record representation mismatch")
  cco_require(is.null(metadata$forecast_adapter), "Do not replace an existing forecast_adapter record")
  declared_seed <- calibration_forecast_seed(metadata$seed$forecast)
  actual_seed <- calibration_forecast_seed(adapted$adapter$seed)
  cco_require(identical(declared_seed, actual_seed),
              "Declare the actual adapter seed as metadata$seed$forecast")
  metadata <- calibration_compact_model_metadata(metadata, adapted)
  metadata$source_refs <- calibration_merge_refs(
    metadata$source_refs, adapted$adapter$source_refs,
    list(cco_file_ref(adapter_source),
         cco_file_ref(file.path(dirname(adapter_source), "finalize_forecast.R")),
         cco_file_ref(file.path(dirname(adapter_source), "compact_outputs.R"))))
  metadata$forecast_adapter <- c(adapted$adapter[setdiff(names(adapted$adapter), "source_refs")],
    list(support_policy = adapted$support_policy,
         negative_values_clipped = adapted$negative_values_clipped))
  anchors <- if (is.null(adapted$anchors)) NULL else list(
    probabilities = adapted$anchors$probabilities, scale = "log1p_cms",
    stage = "rearranged_synthesis_anchors", values = adapted$anchors$synth_anchor_log1p)
  out <- cco_export(adapted$forecast_matrix, target_dates, metadata, output_dir,
    scale = adapted$scale, observed_raw = observed_raw,
    verification_refs = verification_refs, endpoint_summaries = endpoint_summaries,
    anchors = anchors)
  # Completion means the immutable record can be read and its stored scores
  # replayed. It never changes the scientific/numerical status of the fit.
  replay <- cco_read(output_dir, expected_role = metadata$role,
    expected_origin = metadata$origin, expected_run_id = metadata$run_id)
  cco_require(identical(replay$record$forecast_matrix, out$record$forecast_matrix),
              "Forecast changed after compact readback")
  out
}

calibration_finalize_gaussian <- function(
    fit_result, target_dates, metadata, output_dir, seed, n_samp = NULL,
    resample = FALSE, support_policy = "clip_zero", repo_root = getwd(),
    observed_raw = NULL, verification_refs = list(), endpoint_summaries = NULL) {
  adapted <- calibration_gaussian_forecast(fit_result, metadata$variant, seed,
    n_samp, resample, support_policy, repo_root)
  calibration_finalize_forecast(adapted, target_dates, metadata, output_dir,
    observed_raw, verification_refs, endpoint_summaries,
    file.path(repo_root, "R/calibration/driver_adapters.R"))
}

calibration_finalize_quantile <- function(
    forecast_cube_log1p, probabilities, target_dates, metadata, output_dir,
    seed, n_samp = dim(forecast_cube_log1p)[2L], grid_M = 1001L,
    support_policy = "clip_zero", repo_root = getwd(),
    observed_raw = NULL, verification_refs = list(), endpoint_summaries = NULL,
    model_specification = attr(forecast_cube_log1p, "model_specification")) {
  cco_require(identical(as.numeric(probabilities), cco_probabilities),
    "A full compact synthesis requires all seven fitted probabilities; screening cubes remain separate")
  adapted <- calibration_quantile_forecast(forecast_cube_log1p, probabilities,
    metadata$variant, seed, n_samp, grid_M, support_policy, repo_root,
    model_specification = model_specification)
  calibration_finalize_forecast(adapted, target_dates, metadata, output_dir,
    observed_raw, verification_refs, endpoint_summaries,
    file.path(repo_root, "R/calibration/driver_adapters.R"))
}
