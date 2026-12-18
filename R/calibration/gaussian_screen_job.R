# Exact, separately approved batch scope. Source first_gaussian_job.R first.
gs_expected_case <- function(template,row) {
  p <- template
  p$kind <- "gaussian_screen_case_proposal_v1";p$origin <- row$origin
  p$expected_state_dates <- as.integer(as.Date(row$origin)-as.Date("1993-01-01"))+1L
  p$gauge_last_observed_date <- NULL
  p$gauge_information_rule <- "eligible observed targets <= T-1; retain shared quality masks"
  p$effective_constants$lambda <- row$lambda
  p$requested_environment$NDLM_LAMBDA <- sprintf("%.2f",row$lambda)
  p$required_after_approval <- "Bind case-specific source inputs and approval; qualify once; stop on hold"
  p
}

gs_validate_case <- function(manifest) {
  fg_need(identical(manifest$kind,"approved_gaussian_screen_case_manifest_v1"),"Unknown screen case")
  b <- fg_read(fg_checked(manifest$batch_manifest))
  a <- fg_read(fg_checked(b$approval));s <- fg_read(fg_checked(b$screen_proposal))
  fg_need(identical(a$kind,"owner_gaussian_screen_approval_v1") &&
    isTRUE(a$bounded_screen_fitting_authorized) && a$maximum_new_fits==17L &&
    identical(a$proposal,b$screen_proposal) && identical(manifest$approval,b$approval) &&
    identical(a$assessment_scoring_authorized,FALSE) &&
    identical(a$reference_replacement_authorized,FALSE) &&
    identical(a$calibration_selection_authorized,FALSE),"Missing bounded batch approval")
  allowed <- Filter(function(x)identical(x$action,"proposed_new_fit"),s$jobs)
  fg_need(length(b$cases)==17L && length(allowed)==17L &&
    setequal(vapply(b$cases,`[[`,"","case_id"),vapply(allowed,`[[`,"","case_id")),
    "Batch case register differs from approval")
  rows <- Filter(function(x)identical(x$case_id,manifest$case_id),b$cases)
  approved <- Filter(function(x)identical(x$case_id,manifest$case_id),allowed)
  fg_need(length(rows)==1L && length(approved)==1L,"Case is not one approved new fit")
  row <- rows[[1]]
  fg_need(identical(row$proposal,manifest$proposal) && identical(row$input_refs,manifest$input_refs) &&
    identical(b$code,manifest$code) && identical(row$fit_claim,manifest$fit_claim),
    "Case sources, code or duplicate-fit claim differ")
  p <- fg_read(fg_checked(manifest$proposal));template <- fg_read(fg_checked(s$inherited_template))
  fg_need(identical(p,gs_expected_case(template,approved[[1]])),"Case settings differ from approved inheritance")
  lapply(manifest$code,fg_checked);lapply(manifest$input_refs,fg_checked)
  list(proposal=p,authorization=list(approval=manifest$approval,proposal=manifest$proposal,
    batch_manifest=manifest$batch_manifest,case_id=manifest$case_id,
    bounded_screen_fitting_authorized=TRUE,broader_calibration_authorized=FALSE))
}

gs_configuration <- function(constants,proposal) {
  uncertainty <- c("a_sigma","b_sigma","df_t","df_s1","df_s2","df_s67",
    "df_discrep","df_trans","df_covs","forecast_iw_c_factor","forecast_iw_epsilon0",
    "forecast_iw_dof_offset","forecast_iw_scale_mult")
  numerical <- c("max_iter","min_total_iters","convergence_tol","convergence",
    "stabilization","forecast_iw_jitter","kalman_backend")
  fixed <- constants[setdiff(names(constants),c(uncertainty,numerical,"lambda","direct_regression"))]
  list(calibration_structure=list(recipe=proposal$input_recipe,lambda=constants$lambda,
      direct_feature_names=constants$direct_regression$feature_names,
      direct_enabled=constants$direct_regression$enabled),
    uncertainty_profile=c(constants[uncertainty],list(direct_prior_variance=
      constants$direct_regression$prior_variance,direct_discount=constants$direct_regression$discount)),
    numerical_policy=c(constants[numerical],list(acceptance=proposal$numerical_acceptance)),
    fixed_native_controls=fixed,forecasting=proposal$forecasting)
}

gs_execute <- function(repo,runtime) {
  manifest <- fg_read(file.path(runtime,"manifest.json"))
  verified <- gs_validate_case(manifest)
  fg_execute_verified_case(repo,runtime,manifest,verified$proposal,verified$authorization,batch=TRUE)
}
