# Saved-output aggregation only. Source compact_outputs.R, first_gaussian_job.R
# and gaussian_screen_job.R. Never load drivers, regenerate forecasts or score.
gsc_canonical <- function(x)jsonlite::fromJSON(jsonlite::toJSON(x,
  auto_unbox=TRUE,digits=NA,null="null"),simplifyVector=FALSE)

gsc_review_ok <- function(review,proposal) {
  required <- c("native_convergence","warnings_absent","positive_definite_forecast_covariances",
    "sigma_extra_sweep","covariance_extra_sweep")
  below <- function(x,limit)is.numeric(x) && length(x)==1L && is.finite(x) &&
    x>=0 && is.numeric(limit) && length(limit)==1L && is.finite(limit) && limit>=0 && x<=limit
  isTRUE(review$numerically_qualified) && all(required %in% names(review$checks)) &&
    all(vapply(review$checks[required],isTRUE,TRUE)) && length(review$warnings)==0L &&
    isTRUE(review$forecast_replay_exact) && isTRUE(review$forecast_finite) &&
    isTRUE(review$state_factor_consistency$final_state_refreshed) &&
    below(review$state_factor_consistency$sigma_mean_update_max_relative,
      proposal$numerical_acceptance$extra_sweep_sigma_relative_limit) &&
    below(review$state_factor_consistency$forecast_cov_update_max_relative,
      proposal$numerical_acceptance$extra_sweep_covariance_relative_limit) &&
    is.numeric(review$iterations) && length(review$iterations)==1L &&
    is.finite(review$iterations) && review$iterations>=proposal$effective_constants$min_total_iters &&
    review$iterations<=proposal$effective_constants$max_iter
}

gsc_case <- function(row,batch_manifest_ref) {
  if(!file.exists(row$receipt_path))return(list(state="NOT_RETURNED",qualified=FALSE))
  receipt <- fg_read(row$receipt_path)
  if(!identical(receipt$phase,"COMPLETE_QUALIFIED_UNSCORED"))
    return(list(state="HELD_OR_FAILED",qualified=FALSE,execution_phase=receipt$phase,
      receipt=fg_ref(row$receipt_path)))
  m <- fg_read(fg_checked(row$case_manifest));p <- fg_read(fg_checked(row$proposal))
  # Python JSON decodes an integral byte count as integer; file.info() supplies
  # a double. Canonicalize their JSON representation, preserving exact path,
  # byte value and SHA-256 rather than rejecting equivalent storage modes.
  fg_need(identical(gsc_canonical(receipt$manifest),gsc_canonical(row$case_manifest)) && identical(receipt$proposal,row$proposal) &&
    identical(m$batch_manifest,batch_manifest_ref) && identical(m$proposal,row$proposal) &&
    identical(m$case_id,row$case_id) && receipt$exit_code==0L && receipt$model_fits_started==1L,
    "Case receipt or manifest identity mismatch")
  rpath <- file.path(dirname(row$receipt_path),"results/review.json")
  review <- fg_read(rpath)
  fg_need(identical(review$kind,"approved_gaussian_screen_case_review_v1") &&
    identical(review$proposal,row$proposal) && identical(review$approval,m$approval) &&
    identical(review$future_gauge_outcomes_used,FALSE) && identical(review$selection_performed,FALSE) &&
    identical(review$article_changed,FALSE) && gsc_review_ok(review,p),"Saved numerical review did not pass")
  fg_checked(review$forecast_ref)
  fg_need(identical(normalizePath(review$forecast_ref$path),
    normalizePath(file.path(row$record_dir,"forecast.rds"))),"Forecast reference mismatch")
  # Refuse before calling the compact reader, which can replay scores on scored
  # records. The present closeout must never read verification or compute scores.
  preliminary <- readRDS(review$forecast_ref$path)
  fg_need(is.null(preliminary$scores) && is.null(preliminary$verification),"Scored record outside closeout scope")
  record <- cco_read(row$record_dir,expected_role="calibration",expected_origin=row$origin,
    expected_run_id=row$run_id)$record
  expected_inputs <- cco_check_refs(m$input_refs,"case_inputs")
  fg_need(identical(record$metadata$variant,"N-M-T1") &&
    identical(record$metadata$status,"converged") && isTRUE(record$metadata$diagnostics_qualified) &&
    identical(gsc_canonical(record$metadata$effective_config),
      gsc_canonical(gs_configuration(p$effective_constants,p))) &&
    record$metadata$iterations==review$iterations &&
    identical(dim(record$forecast_matrix),c(2000L,28L)) &&
    identical(record$metadata$input_refs,expected_inputs),"Saved configuration, inputs or forecast shape differ")
  for(reference in c(m$code,m$input_refs))fg_checked(reference)
  extra <- lapply(c("forecast_replay.rds","endpoint.rds","numerical_trace.rds"),
    function(name)fg_ref(file.path(dirname(rpath),name)))
  names(extra) <- c("replay","endpoint","trace")
  list(state="READBACK_PASSED_UNSCORED",qualified=TRUE,record=record,
    forecast=review$forecast_ref,review=fg_ref(rpath),receipt=fg_ref(row$receipt_path),
    outputs=extra,iterations=review$iterations,wall_seconds=receipt$elapsed_seconds,
    maximum_RSS_KiB=receipt$maximum_RSS_KiB,
    sigma_update_relative=review$state_factor_consistency$sigma_mean_update_max_relative,
    covariance_update_relative=review$state_factor_consistency$forecast_cov_update_max_relative,
    clipped_values=review$negative_predictions_clipped,
    input_identity=fg_read(file.path(dirname(row$receipt_path),"preflight.json"))[
      c("history_rows","observed_counts","feature_identity","product_identity","observation_identity")])
}

gsc_reused <- function(row,reuse) {
  independent <- fg_read(fg_checked(reuse$independent_readback))
  fg_need(identical(independent$status,"PASS") && identical(independent$forecast,reuse$forecast) &&
    identical(independent$numerical_review,reuse$numerical_review) &&
    identical(independent$execution_receipt,reuse$execution_receipt) &&
    isTRUE(independent$scores_absent) && isTRUE(independent$verification_absent) &&
    isTRUE(independent$forecast_replay_exact),"Reused readback evidence differs")
  fg_checked(reuse$execution_receipt)
  record <- readRDS(fg_checked(reuse$forecast))
  fg_need(is.null(record$scores) && is.null(record$verification) &&
    identical(record$metadata$run_id,row$run_id) && identical(record$metadata$origin,row$origin),
    "Reused record identity or scope differs")
  review <- fg_read(fg_checked(reuse$numerical_review))
  list(state="REUSED_PASSED_UNSCORED",qualified=TRUE,record=record,forecast=reuse$forecast,
    review=reuse$numerical_review,receipt=reuse$execution_receipt,
    iterations=review$iterations,wall_seconds=independent$wall_seconds,
    maximum_RSS_KiB=independent$maximum_RSS_KiB,
    sigma_update_relative=review$state_factor_consistency$sigma_mean_update_max_relative,
    covariance_update_relative=review$state_factor_consistency$forecast_cov_update_max_relative,
    clipped_values=review$negative_predictions_clipped,
    input_identity=fg_read(file.path(dirname(reuse$execution_receipt$path),"preflight.json"))[
      c("history_rows","observed_counts","feature_identity","product_identity","observation_identity")])
}

gsc_collect <- function(plan,terminal_phase,output) {
  fg_need(length(plan$rows)==18L && !dir.exists(output) &&
    !anyDuplicated(vapply(plan$rows,`[[`,"","case_id")) &&
    !anyDuplicated(vapply(plan$rows,function(r)paste(r$origin,r$lambda),"")) &&
    sum(vapply(plan$rows,function(r)isTRUE(r$reused),TRUE))==1L,
    "Exactly 18 unique cases, one reuse and a fresh output are required")
  results <- lapply(plan$rows,function(row)tryCatch(
    if(isTRUE(row$reused))gsc_reused(row,plan$reuse)else gsc_case(row,plan$batch_manifest),
    error=function(e)list(state="HOLD_READBACK",qualified=FALSE,error=conditionMessage(e))))
  # Matching lambda candidates must have identical realized historical inputs.
  for(origin in unique(vapply(plan$rows,`[[`,"","origin"))) {
    ids <- which(vapply(plan$rows,function(row)row$origin==origin,TRUE))
    available <- ids[vapply(results[ids],function(x)isTRUE(x$qualified),TRUE)]
    if(length(available)>1L && !all(vapply(results[available],function(x)
      identical(x$input_identity,results[[available[1]]]$input_identity),TRUE)))
      for(i in ids) {
        results[[i]]$qualified <- FALSE;results[[i]]$state <- "HOLD_COMMON_INPUT_IDENTITY"
      }
  }
  registry <- do.call(rbind,lapply(seq_along(plan$rows),function(i) {
    row <- plan$rows[[i]];r <- results[[i]]
    number <- function(k)if(is.null(r[[k]]))NA_real_ else r[[k]]
    data.frame(candidate=row$candidate,case_id=row$case_id,origin=row$origin,lambda=row$lambda,
      variant="N-M-T1",run_id=row$run_id,record_dir=row$record_dir,reused=row$reused,
      state=r$state,numerically_qualified=isTRUE(r$qualified),iterations=number("iterations"),
      wall_seconds=number("wall_seconds"),maximum_RSS_KiB=number("maximum_RSS_KiB"),
      sigma_update_relative=number("sigma_update_relative"),
      covariance_update_relative=number("covariance_update_relative"),
      clipped_values=number("clipped_values"),error=if(is.null(r$error))""else r$error)
  }))
  quantiles <- lapply(seq_along(results),function(i) {
    r <- results[[i]];row <- plan$rows[[i]]
    if(is.null(r$record))return(NULL)
    do.call(rbind,lapply(seq_len(28),function(h)data.frame(case_id=row$case_id,
      origin=row$origin,lead=h,target_date=r$record$target_dates[h],state=r$state,
      probability=cco_probabilities,quantile_raw=r$record$final_quantiles_raw[,h],
      quantile_log1p=r$record$final_quantiles_log1p[,h])))
  })
  fg_need(dir.create(output),"Cannot create closeout output")
  utils::write.csv(registry,file.path(output,"case_registry.csv"),row.names=FALSE,na="")
  utils::write.csv(do.call(rbind,quantiles),file.path(output,"predictive_quantiles.csv"),row.names=FALSE,na="")
  # Deliberately omit ranking policy: these are lookup rows, not an approved
  # selection index. The first result's original run ID and review are retained.
  index <- registry[c("candidate","origin","variant","run_id","record_dir","state")]
  index$numerical_review_ref <- lapply(seq_along(results),function(i)
    if(isTRUE(plan$rows[[i]]$reused))results[[i]]$review else NULL)
  saveRDS(index,file.path(output,"forecast_registry.rds"),compress=FALSE)
  for(i in seq_along(results)) {
    results[[i]]$record <- NULL;results[[i]]$case_id <- plan$rows[[i]]$case_id
  }
  report <- list(kind="gaussian_screen_unscored_closeout_v1",
    status=if(identical(terminal_phase,"COMPLETE_QUALIFIED_UNSCORED") &&
      all(registry$numerically_qualified))"READY_FOR_PROTOCOL_AGREEMENT_UNSCORED"else"HOLD_REQUIRES_REVIEW",
    expected_cases=18L,qualified_cases=sum(registry$numerically_qualified),
    batch_terminal_phase=terminal_phase,cases=results,
    files=lapply(c("case_registry.csv","predictive_quantiles.csv","forecast_registry.rds"),
      function(name)fg_ref(file.path(output,name))),
    new_fits_started=0L,forecast_regenerations=0L,verification_outcomes_read=FALSE,
    selection_performed=FALSE,posterior_accuracy_assessed=FALSE,predictive_skill_assessed=FALSE)
  fg_json(report,file.path(output,"report.json"));report
}
