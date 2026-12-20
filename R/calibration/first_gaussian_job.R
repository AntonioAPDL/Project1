# Approval-scoped execution helpers. No native statistical update is changed.
fg_need <- function(ok, msg) if(!isTRUE(ok))stop(msg,call.=FALSE)
fg_ref <- function(path)list(path=normalizePath(path,mustWork=TRUE),bytes=unname(file.info(path)$size),
  sha256=digest::digest(file=path,algo="sha256"))
fg_checked <- function(r) {
  fg_need(is.list(r) && file.exists(r$path) && file.info(r$path)$size==r$bytes &&
    identical(digest::digest(file=r$path,algo="sha256"),r$sha256),"Changed first-job dependency")
  r$path
}
fg_read <- function(path)jsonlite::read_json(path,simplifyVector=FALSE)
fg_json <- function(x,path)jsonlite::write_json(x,path,auto_unbox=TRUE,pretty=TRUE,digits=NA,null="null")
fg_status <- function(runtime,phase,...) {
  path <- file.path(runtime,"worker_status.json");tmp <- paste0(path,".new")
  fg_json(c(list(phase=phase,updated_utc=format(Sys.time(),"%Y-%m-%dT%H:%M:%SZ",tz="UTC")),list(...)),tmp)
  fg_need(file.rename(tmp,path),"Could not publish worker status")
}
# Fail before loading inputs or fitting when export provenance is incomplete.
fg_validate_revision <- function(manifest) {
  revision<-manifest$git_revision
  fg_need(is.character(revision) && length(revision)==1L && !is.na(revision) &&
    grepl('^[a-f0-9]{40}$',revision),'Missing or invalid case git_revision before fitting')
  if(!is.null(manifest$batch_manifest)) {
    batch<-fg_read(fg_checked(manifest$batch_manifest))
    fg_need(identical(revision,batch$git_revision),'Case/batch git_revision mismatch before fitting')
  }
  invisible(revision)
}

fg_save_numerical_checkpoint <- function(out,review,manifest) {
  fg_json(list(kind="gaussian_preexport_numerical_checkpoint_v1",review=review,
    proposal=manifest$proposal,approval=manifest$approval,source_revision=manifest$git_revision,
    replay=fg_ref(file.path(out,"forecast_replay.rds")),
    endpoint=fg_ref(file.path(out,"endpoint.rds")),trace=fg_ref(file.path(out,"numerical_trace.rds"))),
    file.path(out,"numerical_review_checkpoint.json"))
}

fg_constants <- function(owner,proposal,repo) {
  env <- unlist(proposal$requested_environment,use.names=TRUE)
  constants <- shared_gaussian_environment(repo,function()withr::with_envvar(env,
    owner$ndlm_theory_constants(as.integer(proposal$effective_constants$seed))))
  direct <- proposal$effective_constants$direct_regression
  direct$feature_names <- unlist(direct$feature_names,use.names=FALSE)
  constants$direct_regression <- direct
  # Compare the same complete serialized constants recorded by the proposal,
  # avoiding an inconsistent int/list representation from JSON decoding.
  canonical <- jsonlite::fromJSON(jsonlite::toJSON(constants,auto_unbox=TRUE,digits=NA,null="null"),simplifyVector=FALSE)
  fg_need(identical(canonical,proposal$effective_constants),"Effective constants differ from approved proposal")
  constants
}
fg_acceptance <- function(fit,policy,warnings=character()) {
  matrices <- list()
  for(segment in fit$new_theta$sC_ens)for(k in seq_len(dim(segment)[3]))
    matrices[[length(matrices)+1L]] <- segment[,,k]
  for(factor in fit$variational_factors$forecast_covariance)
    matrices[[length(matrices)+1L]] <- factor$S
  covariance_ok <- function(x)is.matrix(x) && all(is.finite(x)) &&
    max(abs(x-t(x)))/max(1,max(abs(x)))<=1e-8 &&
    min(eigen((x+t(x))/2,symmetric=TRUE,only.values=TRUE)$values)>0
  consistency <- fit$state_factor_consistency
  scalar_below <- function(x,limit)is.numeric(x) && length(x)==1L && is.finite(x) && x>=0 && x<=limit
  checks <- list(native_convergence=isTRUE(fit$converged),warnings_absent=length(warnings)==0L,
    positive_definite_forecast_covariances=length(matrices)>0L && all(vapply(matrices,covariance_ok,TRUE)),
    sigma_extra_sweep=scalar_below(consistency$sigma_mean_update_max_relative,policy$extra_sweep_sigma_relative_limit),
    covariance_extra_sweep=scalar_below(consistency$forecast_cov_update_max_relative,policy$extra_sweep_covariance_relative_limit))
  list(numerically_qualified=all(unlist(checks)),checks=checks,
    state_factor_consistency=consistency,warnings=warnings,
    posterior_accuracy_assessed=FALSE,predictive_skill_assessed=FALSE)
}

fg_execute <- function(repo,runtime) {
  manifest <- fg_read(file.path(runtime,"manifest.json"))
  lapply(manifest$code,fg_checked);lapply(manifest$input_refs,fg_checked)
  approval <- fg_read(fg_checked(manifest$approval));proposal <- fg_read(fg_checked(manifest$proposal))
  fg_need(identical(approval$proposal,manifest$proposal) && identical(approval$single_job_fitting_authorized,TRUE) &&
    approval$maximum_fits==1L && identical(proposal$variant,"N-M-T1") &&
    identical(proposal$origin,"2021-01-23"),"Missing exact one-job approval")
  fg_execute_verified_case(repo,runtime,manifest,proposal,
    list(approval=manifest$approval,proposal=manifest$proposal,
      single_job_fitting_authorized=TRUE,broader_calibration_authorized=FALSE))
}

# Shared execution after a route-specific exact approval check. Statistical
# updates, native constants, forecast generation and numerical checks are reused.
fg_execute_verified_case <- function(repo,runtime,manifest,proposal,authorization,batch=FALSE,
    inputs_owner=NULL,prepared=NULL) {
  fg_validate_revision(manifest)
  fg_status(runtime,"PREFLIGHT")
  if(is.null(inputs_owner))inputs_owner <- adopted_study_inputs(fg_checked(proposal$adopted_input_pointer),repo)
  if(is.null(prepared))prepared <- inputs_owner$view(proposal$origin,recipe=proposal$input_recipe)
  owner <- shared_gaussian_owner(repo);constants <- fg_constants(owner,proposal,repo)
  inputs <- inputs_owner$map(prepared,proposal$variant,constants$direct_regression)
  fg_need(inputs$T==proposal$expected_state_dates &&
    identical(as.character(inputs$dates_hist[1]),proposal$history_start) &&
    identical(as.character(tail(inputs$dates_hist,1)),proposal$origin) &&
    !tail(inputs$observed_mask[,"gauge"],1) &&
    identical(colnames(inputs$X),if(is.null(proposal$feature_names))c("PPT","SOIL")else
      unlist(proposal$feature_names,use.names=FALSE)) &&
    identical(inputs$binding$adopted_study_input_context$release,proposal$source_release),
    "Production history, mask, features or source release differs")
  observed <- as.character(inputs$dates_hist[inputs$observed_mask[,"gauge"]])
  if(!is.null(proposal$gauge_last_observed_date))
    fg_need(tail(observed,1)==proposal$gauge_last_observed_date,"Gauge information cutoff differs") else
    fg_need(length(observed)>0L && all(as.Date(observed)<as.Date(proposal$origin)),
      "Gauge information must precede the issue date")
  inputs$calibration$job_authorization <- authorization
  fg_status(runtime,"COMPILING_CPP")
  owner$ndlm_theory_kalman_load_cpp()
  fg_need(exists("ndlm_kalman_smoother_tv_cpp",mode="function",inherits=TRUE),"C++ backend not loaded")
  cpp_receipt <- list(source=fg_ref(file.path(repo,"R/unified/families/ndlm_main/ndlm_kalman_backend.cpp")),
    backend="cpp",required_symbols_loaded=TRUE,session_info=capture.output(sessionInfo()))
  fg_json(cpp_receipt,file.path(runtime,"backend.json"))
  # The registry is constructed by the actual fitter. Do not build the full
  # 1993 loading/covariance arrays a second time merely for a preflight.
  preflight <- list(origin=proposal$origin,history_rows=inputs$T,
    observed_counts=inputs$binding$historical_observation_counts,
    feature_identity=inputs$binding$feature_identity_sha256,
    product_identity=inputs$binding$product_identity_sha256,
    observation_identity=inputs$binding$observation_identity_sha256,
    authorization=authorization,effective_constants=constants)
  fg_json(preflight,file.path(runtime,"preflight.json"))
  fg_need(dir.create(manifest$fit_claim,showWarnings=FALSE),"This approved fit has already been claimed")
  fg_json(list(runtime=runtime,proposal=manifest$proposal,started_utc=format(Sys.time(),tz="UTC")),
    file.path(manifest$fit_claim,"claim.json"))
  fg_status(runtime,"FITTING",model_fits_started=1L)
  warnings <- character();started <- proc.time()
  fit <- withCallingHandlers(owner$ndlm_exact_fit(inputs,constants),warning=function(w) {
    warnings <<- c(warnings,conditionMessage(w));invokeRestart("muffleWarning")
  })
  elapsed <- unname((proc.time()-started)["elapsed"])
  review <- fg_acceptance(fit,proposal$numerical_acceptance,unique(warnings))
  out <- file.path(runtime,"results");fg_need(dir.create(out),"Preserve existing job results")
  replay <- calibration_gaussian_forecast_replay(fit,proposal$variant)
  saveRDS(replay,file.path(out,"forecast_replay.rds"),compress=FALSE)
  saveRDS(list(sigma=fit$seq_sigma,objective_proxy=fit$seq_objective_proxy,
    scale=fit$seq_scale),file.path(out,"numerical_trace.rds"),compress=FALSE)
  endpoint <- list(history_state_mean=fit$new_theta$sm[,ncol(fit$new_theta$sm)],
    history_state_covariance=fit$new_theta$sC[,,dim(fit$new_theta$sC)[3]],
    observation_variance=fit$variational_factors$observation_variance,
    convergence_metrics=fit$convergence_metrics,forecast_prior=fit$forecast_prior,
    forecast_covariance_diagnostics=fit$forecast_cov_diagnostics)
  saveRDS(endpoint,file.path(out,"endpoint.rds"),compress=FALSE)
  review$iterations <- fit$iterations_completed;review$convergence_reason <- fit$convergence_reason
  review$fit_seconds <- elapsed;review$state_dimensions <- fit$state_dim_by_lead
  fg_save_numerical_checkpoint(out,review,manifest)
  fg_status(runtime,"FORECAST_REPLAY",model_fits_started=1L,iterations=fit$iterations_completed)
  f <- proposal$forecasting
  full <- calibration_gaussian_forecast(fit,proposal$variant,as.integer(f$seed),
    n_samp=as.integer(f$draws),resample=TRUE,support_policy=f$support_policy,repo_root=repo)
  small <- calibration_gaussian_replay_forecast(readRDS(file.path(out,"forecast_replay.rds")),
    as.integer(f$seed),as.integer(f$draws),f$support_policy,repo)
  fg_need(identical(full$forecast_matrix,small$forecast_matrix),"Forecast-only replay changed predictions")
  fg_need(identical(dim(full$forecast_matrix),c(as.integer(f$draws),as.integer(f$horizon))),"Forecast shape differs")
  review$forecast_replay_exact <- TRUE;review$forecast_finite <- all(is.finite(full$forecast_matrix))
  review$negative_predictions_clipped <- full$negative_values_clipped
  native_dim <- as.numeric(fit$state_dim_by_lead$state_dim)
  expected_dims <- if(is.null(proposal$expected_forecast_state_dimensions))c(rep(26,8),rep(19,20))else
    as.numeric(unlist(proposal$expected_forecast_state_dimensions))
  fg_need(length(native_dim)==28L && identical(native_dim,expected_dims),"Unexpected constructed state dimensions")
  review$numerically_qualified <- review$numerically_qualified && review$forecast_finite
  metadata <- list(run_id=basename(runtime),origin=proposal$origin,role="calibration",variant=proposal$variant,
    decision_time=paste0(proposal$origin,"T23:59:00Z"),source_revision=manifest$git_revision,
    effective_config=if(batch)gs_configuration(constants,proposal)else
      list(calibration_structure=list(recipe=proposal$input_recipe,lambda=constants$lambda),
        uncertainty_profile="one_approved_starting_candidate",constants=constants,authorization=authorization),
    seed=list(fit=constants$seed,forecast=as.integer(f$seed)),
    status=if(review$numerically_qualified)if(batch)"converged"else"NUMERICALLY_QUALIFIED_UNSCORED"else"HOLD_NUMERICAL_REVIEW",
    iterations=fit$iterations_completed,representation_kind="monte_carlo_marginals",
    source_refs=manifest$code,input_refs=if(batch)manifest$input_refs else
      c(list(manifest$proposal,manifest$approval),manifest$input_refs))
  if(batch) {
    metadata$diagnostics_qualified <- isTRUE(review$numerically_qualified)
    metadata$execution_authorization <- authorization
    metadata$execution_refs <- list(manifest$proposal,manifest$approval,manifest$batch_manifest)
  }
  calibration_finalize_forecast(full,as.character(inputs$forecast_dates),metadata,file.path(out,"compact"),
    endpoint_summaries=list(history_state_mean=endpoint$history_state_mean,
      history_state_covariance=endpoint$history_state_covariance),
    adapter_source=file.path(repo,"R/calibration/driver_adapters.R"))
  lapply(manifest$code,fg_checked);lapply(manifest$input_refs,fg_checked)
  review$kind <- if(batch)"approved_gaussian_screen_case_review_v1"else"approved_first_gaussian_job_review_v1"
  review$proposal <- manifest$proposal;review$approval <- manifest$approval
  review$forecast_ref <- fg_ref(file.path(out,"compact/forecast.rds"))
  review$future_gauge_outcomes_used <- FALSE;review$selection_performed <- FALSE;review$article_changed <- FALSE
  fg_json(review,file.path(out,"review.json"))
  fg_status(runtime,if(review$numerically_qualified)"COMPLETE_QUALIFIED_UNSCORED"else"COMPLETE_HOLD_NUMERICAL_REVIEW",
    model_fits_started=1L,iterations=fit$iterations_completed,fit_seconds=elapsed)
  invisible(review)
}
