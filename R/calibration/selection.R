# Paired calibration summaries, never directory discovery or model execution.
# Source compact_outputs.R first. Final scientific policies remain explicit.

calibration_objective <- function(scores, short_weight = .5) {
  cco_require(is.data.frame(scores) && all(c("target_index", "wis_raw") %in% names(scores)) &&
    identical(as.integer(scores$target_index), 1:28) &&
    all(is.finite(scores$wis_raw)) && all(scores$wis_raw >= 0),
    "A common 28-target raw WIS record is required")
  cco_require(is.numeric(short_weight) && length(short_weight) == 1L &&
    is.finite(short_weight) && short_weight >= 0 && short_weight <= 1,
    "Declare the lead-group weight")
  short <- mean(scores$wis_raw[1:8]); long <- mean(scores$wis_raw[9:28])
  c(short = short, long = long, objective = short_weight * short + (1 - short_weight) * long)
}

calibration_rank_records <- function(index, origins, eligible_statuses,
    practical_tolerance, numerical_tolerance, short_weight = .5) {
  fields <- c("candidate", "origin", "variant", "run_id", "record_dir", "complexity_rank")
  cco_require(is.data.frame(index) && all(fields %in% names(index)) && nrow(index) > 0L,
    "Supply an explicit candidate/run index; directory discovery is unsupported")
  cco_require(is.character(origins) && length(origins) > 0L && !anyDuplicated(origins) &&
    all(!is.na(as.Date(origins))), "Declare the common calibration origins")
  cco_require(length(unique(index$variant)) == 1L,
    "Rank configurations within one variant at a time")
  cco_require(!anyNA(index[fields]) && all(index$complexity_rank >= 0) &&
    all(index$complexity_rank == floor(index$complexity_rank)), "Invalid candidate index")
  cco_require(is.character(eligible_statuses) && length(eligible_statuses) > 0L &&
    all(eligible_statuses %in% c("converged", "conjugate_complete")),
    "Declare qualified convergence statuses; capped or unresolved fits cannot be eligible")
  for (tol in list(practical_tolerance, numerical_tolerance))
    cco_require(is.numeric(tol) && length(tol) == 1L && is.finite(tol) && tol >= 0,
      "Practical and numerical tolerances must each be declared")
  cco_require(!anyDuplicated(paste(index$candidate, index$origin)) &&
    !anyDuplicated(index$run_id) && !anyDuplicated(index$record_dir),
    "Duplicate origin/run/record in explicit index")
  for (candidate in unique(index$candidate)) {
    rows <- index[index$candidate == candidate, ]
    cco_require(setequal(rows$origin, origins) && nrow(rows) == length(origins),
      "Every candidate must cover exactly the same declared origins; no easier subset")
    cco_require(length(unique(rows$complexity_rank)) == 1L,
      "A candidate needs one prespecified complexity rank")
  }
  truth_by_origin <- new.env(parent = emptyenv())
  values <- lapply(seq_len(nrow(index)), function(i) {
    row <- index[i, ]
    read <- cco_read(row$record_dir, expected_role = "calibration",
      expected_origin = row$origin, expected_run_id = row$run_id)
    record <- read$record
    cco_require(identical(record$metadata$variant, row$variant), "Variant identity mismatch")
    if (!is.null(record$verification)) {
      truth <- list(target_dates = record$target_dates,
        observed_raw = record$verification$observed_raw,
        refs = sort(vapply(record$verification$refs,
          function(ref) paste(ref$path, ref$sha256, sep = "#"), "")))
      if (exists(row$origin, envir = truth_by_origin, inherits = FALSE))
        cco_require(identical(truth, get(row$origin, envir = truth_by_origin)),
          "Candidates at one origin must use identical verification observations and provenance") else
        assign(row$origin, truth, envir = truth_by_origin)
    }
    # Eligibility is produced by the route-specific diagnostic checks, not
    # inferred from a low predictive score or a directory's existence.
    eligible <- record$metadata$status %in% eligible_statuses &&
      isTRUE(record$metadata$diagnostics_qualified)
    score <- if (eligible && !is.null(record$scores))
      calibration_objective(record$scores$per_target, short_weight) else
        c(short = NA_real_, long = NA_real_, objective = NA_real_)
    data.frame(candidate = row$candidate, origin = row$origin,
      eligible = eligible && !is.null(record$scores), short = score[[1]],
      long = score[[2]], objective = score[[3]])
  })
  per_origin <- do.call(rbind, values)
  summary <- do.call(rbind, lapply(unique(index$candidate), function(id) {
    rows <- per_origin[per_origin$candidate == id, ]
    eligible <- all(rows$eligible)
    data.frame(candidate = id, eligible = eligible,
      objective = if (eligible) mean(rows$objective) else NA_real_,
      complexity_rank = index$complexity_rank[match(id, index$candidate)])
  }))
  summary$within_tolerance <- FALSE
  winner <- NULL
  if (any(summary$eligible)) {
    threshold <- min(summary$objective[summary$eligible]) + max(practical_tolerance, numerical_tolerance)
    summary$within_tolerance <- summary$eligible & !is.na(summary$objective) & summary$objective <= threshold
    tied <- summary[summary$within_tolerance, ]
    winner <- tied$candidate[order(tied$complexity_rank, tied$candidate)][1L]
  }
  list(winner = winner, summary = summary, per_origin = per_origin,
    policy = list(origins = origins, short_weight = short_weight,
      practical_tolerance = practical_tolerance, numerical_tolerance = numerical_tolerance,
      eligible_statuses = eligible_statuses), assessment_read = FALSE)
}
