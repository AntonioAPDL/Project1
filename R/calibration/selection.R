# Paired calibration summaries, never directory discovery or model execution.
# Source compact_outputs.R first. Final scientific policies remain explicit.

# The first production job predates the selection-status convention. Its
# immutable record stays unscored and unchanged. An explicit, hash-bound native
# review can establish numerical eligibility; the status label alone cannot.
calibration_record_eligibility <- function(record, record_dir, eligible_statuses,
    numerical_review = NULL) {
  ordinary <- record$metadata$status %in% eligible_statuses &&
    isTRUE(record$metadata$diagnostics_qualified)
  if (is.null(numerical_review)) return(ordinary)
  cco_require(identical(record$metadata$status, "NUMERICALLY_QUALIFIED_UNSCORED") &&
    identical(record$metadata$variant, "N-M-T1") &&
    identical(record$metadata$role, "calibration"),
    "An external native review is supported only for the first Gaussian qualification record")
  cco_check_refs(list(numerical_review), "numerical_review")
  review <- jsonlite::read_json(numerical_review$path, simplifyVector = FALSE)
  cco_require(identical(review$kind, "approved_first_gaussian_job_review_v1"),
    "Unknown numerical review schema")
  cco_check_refs(list(review$forecast_ref, review$proposal, review$approval), "numerical_review dependencies")
  cco_require(identical(normalizePath(review$forecast_ref$path, mustWork = TRUE),
    normalizePath(file.path(record_dir, "forecast.rds"), mustWork = TRUE)),
    "Numerical review belongs to a different forecast")
  proposal <- jsonlite::read_json(review$proposal$path, simplifyVector = FALSE)
  approval <- jsonlite::read_json(review$approval$path, simplifyVector = FALSE)
  constants <- jsonlite::fromJSON(jsonlite::toJSON(record$metadata$effective_config$constants,
    auto_unbox=TRUE, digits=NA, null="null"), simplifyVector=FALSE)
  cco_require(identical(approval$proposal, review$proposal) &&
    isTRUE(approval$single_job_fitting_authorized) && approval$maximum_fits == 1 &&
    identical(proposal$variant, record$metadata$variant) &&
    identical(proposal$origin, record$metadata$origin) &&
    identical(constants, proposal$effective_constants) &&
    review$iterations == record$metadata$iterations,
    "Numerical review proposal, settings or iterations differ from the forecast")
  required <- c("native_convergence", "warnings_absent",
    "positive_definite_forecast_covariances", "sigma_extra_sweep", "covariance_extra_sweep")
  cco_require(is.list(review$checks) && all(required %in% names(review$checks)),
    "Incomplete native numerical review")
  residual <- review$state_factor_consistency
  below <- function(value, limit) is.numeric(value) && length(value) == 1L &&
    is.finite(value) && value >= 0 && is.numeric(limit) && length(limit) == 1L &&
    is.finite(limit) && limit >= 0 && value <= limit
  qualified <- isTRUE(review$numerically_qualified) &&
    all(vapply(review$checks[required], isTRUE, TRUE)) && length(review$warnings) == 0L &&
    isTRUE(review$forecast_replay_exact) && isTRUE(review$forecast_finite) &&
    isTRUE(residual$final_state_refreshed) &&
    below(residual$sigma_mean_update_max_relative,
      proposal$numerical_acceptance$extra_sweep_sigma_relative_limit) &&
    below(residual$forecast_cov_update_max_relative,
      proposal$numerical_acceptance$extra_sweep_covariance_relative_limit)
  # This is native numerical convergence, not approximation accuracy or skill.
  qualified && "converged" %in% eligible_statuses
}

calibration_objective <- function(scores, short_weight = .5, eligible_leads = 1:28) {
  cco_require(is.numeric(eligible_leads) && length(eligible_leads)>0L &&
    all(is.finite(eligible_leads)) && all(eligible_leads==as.integer(eligible_leads)) &&
    !is.unsorted(eligible_leads,strictly=TRUE) && all(eligible_leads>=1 & eligible_leads<=28),
    "Declare ordered unique eligible leads within 1..28")
  cco_require(is.data.frame(scores) && all(c("target_index", "wis_raw") %in% names(scores)) &&
    identical(as.integer(scores$target_index), as.integer(eligible_leads)) &&
    all(is.finite(scores$wis_raw)) && all(scores$wis_raw >= 0),
    "A common 28-target raw WIS record or exact explicit eligible subset is required")
  cco_require(is.numeric(short_weight) && length(short_weight) == 1L &&
    is.finite(short_weight) && short_weight >= 0 && short_weight <= 1,
    "Declare the lead-group weight")
  cco_require(any(eligible_leads<=8) && any(eligible_leads>=9),
    "Both lead groups require eligible observations; no silent renormalization")
  short <- mean(scores$wis_raw[scores$target_index<=8])
  long <- mean(scores$wis_raw[scores$target_index>=9])
  c(short = short, long = long, objective = short_weight * short + (1 - short_weight) * long)
}

calibration_rank_records <- function(index, origins, eligible_statuses,
    practical_tolerance, numerical_tolerance, short_weight = .5,
    relative_reference = NULL) {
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
  masked <- "verification_dir" %in% names(index)
  if(masked)cco_require(is.character(index$verification_dir) && !anyNA(index$verification_dir) &&
    all(nzchar(index$verification_dir)) && exists("calibration_read_verification",mode="function"),
    "Every masked comparison row requires an explicit verification sidecar reader/path")
  reviewed <- "numerical_review_ref" %in% names(index)
  if(reviewed)cco_require(is.list(index$numerical_review_ref) &&
    length(index$numerical_review_ref)==nrow(index),
    "numerical_review_ref must be an explicit per-row list of references or NULL")
  truth_by_origin <- new.env(parent = emptyenv())
  values <- lapply(seq_len(nrow(index)), function(i) {
    row <- index[i, ]
    read <- cco_read(row$record_dir, expected_role = "calibration",
      expected_origin = row$origin, expected_run_id = row$run_id)
    record <- read$record
    cco_require(identical(record$metadata$variant, row$variant), "Variant identity mismatch")
    verification <- if(masked)calibration_read_verification(row$verification_dir,row$record_dir)else NULL
    if(masked) {
      cco_require(identical(verification$role,"calibration"),"Selection requires calibration verification role")
      truth<-verification$verification_case_sha256
      if(exists(row$origin,truth_by_origin,inherits=FALSE))
        cco_require(identical(truth,get(row$origin,truth_by_origin)),
          "Candidates require identical verification cases, masks and provenance")else
        assign(row$origin,truth,truth_by_origin)
    } else if (!is.null(record$verification)) {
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
    eligible <- calibration_record_eligibility(record, row$record_dir, eligible_statuses,
      if(reviewed)index$numerical_review_ref[[i]]else NULL)
    score_source <- if(masked)verification$scores else record$scores
    score <- if (eligible && !is.null(score_source))
      calibration_objective(score_source$per_target, short_weight,
        if(masked)verification$cases$lead[verification$cases$eligible]else 1:28) else
        c(short = NA_real_, long = NA_real_, objective = NA_real_)
    data.frame(candidate = row$candidate, origin = row$origin,
      eligible = eligible && !is.null(score_source), short = score[[1]],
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
  relative <- NULL
  if (!is.null(relative_reference)) {
    summary$within_tolerance <- NA
    relative <- calibration_relative_choice(summary, relative_reference,
      practical_tolerance, numerical_tolerance)
    winner <- relative$winner
  } else if (any(summary$eligible)) {
    threshold <- min(summary$objective[summary$eligible]) + max(practical_tolerance, numerical_tolerance)
    summary$within_tolerance <- summary$eligible & !is.na(summary$objective) & summary$objective <= threshold
    tied <- summary[summary$within_tolerance, ]
    winner <- tied$candidate[order(tied$complexity_rank, tied$candidate)][1L]
  }
  list(winner = winner, summary = summary, per_origin = per_origin,
    policy = list(origins = origins, short_weight = short_weight,
      practical_tolerance = practical_tolerance, numerical_tolerance = numerical_tolerance,
      tolerance_mode = if(is.null(relative_reference)) "absolute" else "relative_to_declared_reference",
      relative_reference = relative_reference,
      eligible_statuses = eligible_statuses, explicit_masked_sidecars = masked,
      explicit_numerical_reviews = reviewed),
    relative_comparison = relative, assessment_read = FALSE)
}

# A relative threshold is measured against ONE declared reference, not against
# each challenger or an origin-wise ratio. Numerical tolerance remains in score
# units. A zero reference cannot be improved by a nonnegative proper score.
calibration_relative_choice <- function(summary, reference, practical_gain, numerical_tolerance) {
  cco_require(is.data.frame(summary) && all(c("candidate","eligible","objective",
    "complexity_rank") %in% names(summary)) && nrow(summary)>0L &&
    is.character(summary$candidate) && !anyNA(summary$candidate) &&
    all(nzchar(summary$candidate)) && !anyDuplicated(summary$candidate) &&
    is.logical(summary$eligible) && !anyNA(summary$eligible) &&
    is.numeric(summary$objective) &&
    all(is.finite(summary$objective[summary$eligible])) &&
    all(summary$objective[summary$eligible]>=0) &&
    is.numeric(summary$complexity_rank) && all(is.finite(summary$complexity_rank)) &&
    all(summary$complexity_rank>=0 & summary$complexity_rank==floor(summary$complexity_rank)),
    "Invalid relative comparison summary")
  cco_require(is.character(reference) && length(reference)==1L && !is.na(reference) &&
    reference %in% summary$candidate, "Declare an existing reference candidate")
  cco_require(is.numeric(practical_gain) && length(practical_gain)==1L &&
    is.finite(practical_gain) && practical_gain>=0 && practical_gain<1 &&
    is.numeric(numerical_tolerance) && length(numerical_tolerance)==1L &&
    is.finite(numerical_tolerance) && numerical_tolerance>=0,
    "Declare relative gain in [0,1) and absolute numerical tolerance")
  baseline <- summary[summary$candidate==reference,]
  summary$absolute_gain <- NA_real_
  summary$relative_gain <- NA_real_
  summary$clears_reference <- FALSE
  winner <- NULL
  if(baseline$eligible) {
    ok <- summary$eligible
    summary$absolute_gain[ok] <- baseline$objective-summary$objective[ok]
    if(baseline$objective>0)
      summary$relative_gain[ok] <- summary$absolute_gain[ok]/baseline$objective
    summary$clears_reference[ok] <- summary$absolute_gain[ok]>numerical_tolerance &
      summary$absolute_gain[ok]>=practical_gain*baseline$objective
    qualified <- summary[summary$clears_reference,]
    winner <- reference
    if(nrow(qualified)>0L) {
      tied <- qualified[qualified$objective<=min(qualified$objective)+numerical_tolerance,]
      winner <- tied$candidate[order(tied$complexity_rank,tied$candidate)][1L]
    }
  }
  list(winner=winner, summary=summary, reference=reference,
    reference_eligible=baseline$eligible, practical_relative_gain=practical_gain,
    numerical_tolerance_absolute=numerical_tolerance)
}

# Compare predeclared assignment rules using already validated cached forecasts.
# No fit, forecast, verification observation, or season label is reconstructed.
calibration_rank_seasonal_rules <- function(index, origins, eligible_statuses,
    rules, reference_rule, practical_relative_gain, numerical_tolerance,
    wet_months, short_weight=.5) {
  fields <- c("rule","wet_candidate","dry_candidate","complexity_rank")
  cco_require(is.data.frame(rules) && all(fields %in% names(rules)) && nrow(rules)>0L &&
    all(vapply(rules[c("rule","wet_candidate","dry_candidate")],is.character,TRUE)) &&
    !anyNA(rules[fields]) && all(nzchar(rules$rule)) && !anyDuplicated(rules$rule) &&
    all(c(rules$wet_candidate,rules$dry_candidate) %in% index$candidate) &&
    all(is.finite(rules$complexity_rank)) && all(rules$complexity_rank>=0 &
      rules$complexity_rank==floor(rules$complexity_rank)), "Declare a finite complete rule table")
  pooled <- rules$wet_candidate==rules$dry_candidate
  cco_require(any(pooled) && is.character(reference_rule) && length(reference_rule)==1L &&
    reference_rule %in% rules$rule[pooled], "Declare a pooled reference rule")
  cco_require(is.numeric(wet_months) && length(wet_months)>0L && length(wet_months)<12L &&
    all(is.finite(wet_months)) && all(wet_months==floor(wet_months)) &&
    all(wet_months %in% 1:12) && !anyDuplicated(wet_months), "Declare calendar wet months")
  labels <- ifelse(as.integer(format(as.Date(origins),"%m")) %in% wet_months,"wet","dry")
  cco_require(setequal(labels,c("wet","dry")), "Both seasons require calibration origins")
  base <- calibration_rank_records(index,origins,eligible_statuses,0,0,short_weight)
  # The producer must retain the complete effective configuration. Only the
  # declared uncertainty_profile may vary across profiles at the SAME origin.
  # IDs alone would not establish a matched physical specification.
  configs <- lapply(seq_len(nrow(index)),function(i) {
    record <- cco_read(index$record_dir[i],expected_role="calibration",
      expected_origin=index$origin[i],expected_run_id=index$run_id[i])$record
    config <- record$metadata$effective_config
    cco_require(is.list(config$calibration_structure) && length(config$calibration_structure)>0L &&
      is.list(config$uncertainty_profile) && length(config$uncertainty_profile)>0L,
      "Cached rules require retained physical structure and uncertainty profile")
    list(config=config,inputs=record$metadata$input_refs,
      code=record$metadata$source_revision,representation=record$metadata$representation_kind)
  })
  for(i in seq_along(configs)) {
    cco_require(identical(configs[[i]]$config$calibration_structure,
      configs[[1]]$config$calibration_structure), "Seasonal rules require one common physical structure")
    same_candidate <- which(index$candidate==index$candidate[i])[1L]
    cco_require(identical(configs[[i]]$config$uncertainty_profile,
      configs[[same_candidate]]$config$uncertainty_profile), "An uncertainty profile must be fixed across origins")
    same_origin <- which(index$origin==index$origin[i])[1L]
    left <- configs[[i]]; right <- configs[[same_origin]]
    left$config$uncertainty_profile <- right$config$uncertainty_profile <- NULL
    cco_require(identical(left,right), "Only the uncertainty profile may differ at a common origin")
  }
  assignments <- do.call(rbind,lapply(seq_len(nrow(rules)),function(i) {
    chosen <- ifelse(labels=="wet",rules$wet_candidate[i],rules$dry_candidate[i])
    rows <- base$per_origin[match(paste(chosen,origins),
      paste(base$per_origin$candidate,base$per_origin$origin)),]
    cco_require(nrow(rows)==length(origins) && !anyNA(rows$candidate),"Missing cached assignment")
    rows$rule <- rules$rule[i];rows$season <- labels;rows
  }))
  summary <- do.call(rbind,lapply(seq_len(nrow(rules)),function(i) {
    rows <- assignments[assignments$rule==rules$rule[i],]
    eligible <- all(rows$eligible)
    data.frame(candidate=rules$rule[i],eligible=eligible,
      objective=if(eligible)mean(rows$objective)else NA_real_,complexity_rank=rules$complexity_rank[i])
  }))
  # A seasonal challenger must clear the selected pooled fallback, even if it
  # already beats the original pooled reference. Reuse costs zero extra fits.
  pooled_choice <- calibration_relative_choice(summary[pooled,],reference_rule,
    practical_relative_gain,numerical_tolerance)
  final <- NULL
  if(!is.null(pooled_choice$winner))
    final <- calibration_relative_choice(summary[!pooled | summary$candidate==pooled_choice$winner,],
      pooled_choice$winner,practical_relative_gain,numerical_tolerance)
  list(winner=if(is.null(final))NULL else final$winner,pooled=pooled_choice,seasonal=final,
    summary=summary,assignments=assignments,base_comparison=base,
    policy=list(wet_months=wet_months,reference_rule=reference_rule,
      practical_relative_gain=practical_relative_gain,numerical_tolerance_absolute=numerical_tolerance,
      selection_order="pooled_then_seasonal_against_selected_pooled"),
    assessment_read=FALSE,extra_fits=0L)
}
