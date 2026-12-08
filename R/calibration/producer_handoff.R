# Opt-in handoff of already projected quantile forecasts. Source compact_outputs,
# driver_adapters and finalize_forecast first. This module never runs a fitter,
# projects a state, samples historical paths, or changes a legacy save routine.

calibration_handoff_hash <- function(x) {
  digest::digest(serialize(x, NULL, version = 2L), algo = "sha256", serialize = FALSE)
}

calibration_handoff_refs <- function(refs) {
  sort(vapply(refs, function(x) paste(x$path, x$sha256, sep = "#"), ""))
}

calibration_quantile_constituent <- function(
    forecast_log1p, probability, target_dates, metadata, group_id,
    scale, projection,
    model_specification = attr(forecast_log1p, "model_specification")) {
  cco_require(identical(scale, "log1p_cms"),
    "A constituent must explicitly declare forecast scale log1p_cms")
  cco_require(is.matrix(forecast_log1p) && is.numeric(forecast_log1p) &&
    nrow(forecast_log1p) >= 2L && ncol(forecast_log1p) >= 1L &&
    all(is.finite(forecast_log1p)),
    "A constituent requires a finite forecast-only [draw, target] matrix")
  cco_require(is.numeric(probability) && length(probability) == 1L &&
    is.finite(probability) && probability %in% cco_probabilities,
    "A constituent requires one of the seven fitted probabilities")
  cco_require(is.character(group_id) && length(group_id) == 1L &&
    !is.na(group_id) && nzchar(group_id), "Declare a nonempty cohort group_id")
  metadata <- cco_metadata(metadata)
  cco_require(metadata$variant %in% setdiff(calibration_models(),
    c("N-U-T1", "N-M-T0", "N-M-T1")), "A constituent requires a quantile variant")
  cco_require(identical(metadata$representation_kind, "monte_carlo_marginals"),
    "Constituents must declare Monte Carlo marginals, not joint trajectories")
  target_dates <- cco_targets(target_dates, metadata$origin)
  cco_require(ncol(forecast_log1p) == length(target_dates),
    "Constituent forecast/date count mismatch")
  cco_require(is.list(projection) && is.character(projection$method) &&
    length(projection$method) == 1L && !is.na(projection$method) &&
    nzchar(projection$method) && is.list(projection$rng) && length(projection$rng) > 0L,
    "Declare the actual projection method, source references and RNG description")
  cco_check_small(projection, "projection description")
  projection$source_refs <- cco_check_refs(projection$source_refs, "projection source_refs")
  cco_require(is.null(metadata$quantile_constituents) && is.null(metadata$forecast_adapter),
    "A constituent must not reuse finalized forecast metadata")

  attached <- attr(forecast_log1p, "model_specification")
  spec <- calibration_model_specification(model_specification)
  if (!is.null(attached)) cco_require(!is.null(spec) &&
    identical(spec, calibration_model_specification(attached)),
    "Constituent matrix and supplied model specifications differ")
  cco_require(is.null(spec$constituents), "Supply one actual model specification per constituent")
  # Requested metadata cannot supply a missing actual fitted/projection identity.
  metadata <- calibration_compact_model_metadata(metadata,
    list(adapter = list(model_specification = spec)))
  value <- list(schema = "calibration_quantile_constituent_v1",
    group_id = group_id, probability = as.numeric(probability), scale = scale,
    target_dates = target_dates, metadata = metadata, projection = projection,
    model_specification = spec,
    forecast_log1p = matrix(as.double(forecast_log1p), nrow(forecast_log1p),
      ncol(forecast_log1p)))
  # This is a content checksum, not proof that the declared projection was run.
  value$payload_sha256 <- calibration_handoff_hash(value)
  value
}

calibration_validate_quantile_constituent <- function(x) {
  cco_require(is.list(x) && identical(x$schema, "calibration_quantile_constituent_v1"),
    "Unknown quantile constituent handoff schema")
  payload <- x; payload$payload_sha256 <- NULL
  cco_require(identical(x$payload_sha256, calibration_handoff_hash(payload)),
    "Constituent content checksum mismatch")
  # Revalidate hashes, dates, actual identity and the matrix before assembly;
  # no inference about a constituent is made from its filename or arrival order.
  rebuilt <- calibration_quantile_constituent(x$forecast_log1p, x$probability,
    x$target_dates, x$metadata, x$group_id, x$scale, x$projection,
    model_specification = x$model_specification)
  cco_require(identical(rebuilt, x), "Constituent is not in canonical handoff form")
  invisible(x)
}

calibration_assemble_quantile_constituents <- function(constituents, metadata) {
  cco_require(is.list(constituents) && length(constituents) == 7L,
    "Exactly seven prepared constituents are required")
  lapply(constituents, calibration_validate_quantile_constituent)
  probabilities <- unname(vapply(constituents, function(x) x$probability, numeric(1)))
  cco_require(identical(sort(probabilities), cco_probabilities),
    "Constituents must cover all seven probabilities exactly once")
  constituents <- unname(constituents[order(probabilities)])
  metadata <- cco_metadata(metadata)
  cco_require(is.null(metadata$quantile_constituents),
    "Do not replace an existing constituent handoff record")
  shared <- c("origin", "variant", "role", "decision_time", "source_revision",
    "representation_kind", "effective_config")
  reference <- constituents[[1L]]
  for (x in constituents) {
    cco_require(identical(x$group_id, metadata$run_id), "Constituent cohort/run identity mismatch")
    for (key in shared) cco_require(identical(x$metadata[[key]], metadata[[key]]),
      paste("Constituent cohort metadata mismatch:", key))
    cco_require(identical(x$target_dates, reference$target_dates),
      "Constituent target dates differ")
    cco_require(identical(dim(x$forecast_log1p), dim(reference$forecast_log1p)),
      "Constituent draw/target dimensions differ; no implicit truncation")
    cco_require(identical(calibration_handoff_refs(x$metadata$input_refs),
      calibration_handoff_refs(metadata$input_refs)), "Constituent input identities differ")
    cco_require(identical(x$projection$method, reference$projection$method),
      "Constituent projection methods differ")
  }
  worker_ids <- vapply(constituents, function(x) x$metadata$run_id, "")
  cco_require(!anyDuplicated(worker_ids), "Constituent worker run identities must be unique")
  statuses <- vapply(constituents, function(x) x$metadata$status, "")
  if (length(unique(statuses)) == 1L) {
    cco_require(identical(metadata$status, statuses[[1L]]),
      "Final status must preserve the common constituent status")
  } else cco_require(identical(metadata$status, "constituent_statuses_differ"),
    "Mixed constituent statuses require final status constituent_statuses_differ")
  cco_require(metadata$iterations == max(vapply(constituents,
    function(x) as.numeric(x$metadata$iterations), numeric(1))),
    "Final iterations must report the maximum constituent iteration count")
  cco_require(!isTRUE(metadata$diagnostics_qualified) ||
    all(vapply(constituents, function(x) isTRUE(x$metadata$diagnostics_qualified), logical(1))),
    "Final diagnostics cannot be qualified when a constituent is unqualified")

  specs <- lapply(constituents, function(x) x$model_specification)
  direct <- !vapply(specs, is.null, logical(1))
  cco_require(all(direct) || !any(direct),
    "Cannot assemble mixed legacy and direct-regression constituents")
  spec <- NULL
  if (all(direct)) {
    common_direct <- c("direct_feature_names", "coefficient_scope", "forecast_direct_active",
      "univariate_quantile_forecast_rule")
    for (x in specs) for (key in common_direct)
      cco_require(identical(x[[key]], specs[[1L]][[key]]),
        paste("Constituent direct-regression layout/rule mismatch:", key))
    spec <- calibration_model_specification(list(specification_id = "direct_transfer_v1",
      probabilities = cco_probabilities, constituents = specs))
  }
  metadata <- calibration_compact_model_metadata(metadata,
    list(adapter = list(model_specification = spec)))
  cube <- array(NA_real_, c(7L, dim(reference$forecast_log1p)))
  for (i in seq_len(7L)) cube[i, , ] <- constituents[[i]]$forecast_log1p
  if (!is.null(spec)) attr(cube, "model_specification") <- spec
  metadata$quantile_constituents <- lapply(constituents, function(x) list(
    probability = x$probability, worker_run_id = x$metadata$run_id,
    content_sha256 = x$payload_sha256, status = x$metadata$status,
    iterations = x$metadata$iterations, diagnostics_qualified = isTRUE(x$metadata$diagnostics_qualified),
    seed = x$metadata$seed, model_specification = x$model_specification,
    projection = x$projection))
  all_refs <- c(lapply(constituents, function(x) x$metadata$source_refs),
    lapply(constituents, function(x) x$projection$source_refs))
  metadata$source_refs <- do.call(calibration_merge_refs, c(list(metadata$source_refs), all_refs))
  # Validate the final small metadata before drawing or creating any output.
  metadata <- cco_metadata(metadata)
  list(forecast_cube_log1p = cube, probabilities = cco_probabilities,
    target_dates = reference$target_dates, metadata = metadata)
}

calibration_finalize_quantile_constituents <- function(
    enabled = FALSE, constituents, metadata, output_dir, seed,
    n_samp = NULL, grid_M = 1001L, support_policy = "clip_zero",
    repo_root = getwd(), observed_raw = NULL, verification_refs = list(),
    endpoint_summaries = NULL) {
  cco_require(is.logical(enabled) && length(enabled) == 1L && !is.na(enabled),
    "Declare a single logical handoff opt-in")
  # Do not evaluate payloads, change RNG state, or touch output paths by default.
  if (!enabled) return(invisible(NULL))
  prepared <- calibration_assemble_quantile_constituents(constituents, metadata)
  if (is.null(n_samp)) n_samp <- dim(prepared$forecast_cube_log1p)[2L]
  prepared$metadata$source_refs <- calibration_merge_refs(prepared$metadata$source_refs,
    list(cco_file_ref(file.path(repo_root, "R/calibration/producer_handoff.R"))))
  # No additional RNG operation or restoration: retain the existing seeded
  # synthesis/finalizer's exact stream behavior, including on an error.
  calibration_finalize_quantile(prepared$forecast_cube_log1p, prepared$probabilities,
    prepared$target_dates, prepared$metadata, output_dir, seed, n_samp,
    grid_M, support_policy, repo_root, observed_raw, verification_refs, endpoint_summaries)
}
