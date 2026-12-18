# Exact finite scope on top of the existing Gaussian worker; no new VB updates.
gcs_expected_case <- function(template,row,carry) {
  features <- list(PA=c('PPT','SOIL','PPT_antecedent3'),PI=c('PPT','SOIL','PPT_x_SOIL'),
    PAI=c('PPT','SOIL','PPT_antecedent3','PPT_x_SOIL'))[[row$structure]]
  fg_need(!is.null(features),'Only the three new declared structures may be fitted')
  p <- template;p$kind <- 'covariate_screen_case_proposal_v1';p$origin <- row$origin
  p$input_recipe <- row$recipe;p$feature_names <- as.list(features)
  p$expected_state_dates <- as.integer(as.Date(row$origin)-as.Date('1993-01-01'))+1L
  p$expected_forecast_state_dimensions <- as.list(as.integer(c(rep(22+2*length(features),8),rep(15+2*length(features),20))))
  p$carry_in_receipt <- carry;p$gauge_last_observed_date <- NULL
  p$gauge_information_rule <- 'eligible observed targets <= T-1; retain shared quality masks'
  p$effective_constants$lambda <- row$lambda
  p$effective_constants$direct_regression$feature_names <- as.list(features)
  p$requested_environment$NDLM_LAMBDA <- sprintf('%.2f',row$lambda)
  p$required_after_approval <- 'Bind exact candidate, inputs and approval; qualify once; stop on hold'
  p
}

gcs_validate_case <- function(manifest) {
  recovery <- identical(manifest$kind,'approved_covariate_recovery_case_manifest_v1')
  fg_need(recovery || identical(manifest$kind,'approved_covariate_screen_case_manifest_v1'),'Unknown covariate case')
  b <- fg_read(fg_checked(manifest$batch_manifest));a <- fg_read(fg_checked(b$approval))
  s <- fg_read(fg_checked(b$screen_proposal))
  denied <- c('assessment_scoring_authorized','reference_replacement_authorized','article_changes_authorized',
    'automatic_retry_authorized','AL_exAL_fitting_authorized','final_study_selection_authorized')
  base_a <- a;expected_count <- 54L
  allowed <- Filter(function(x)identical(x$action,'proposed_new_fit'),s$jobs)
  if(recovery) {
    rp <- fg_read(fg_checked(b$recovery_proposal));original <- fg_read(fg_checked(b$original_manifest))
    fg_need(identical(a$kind,'owner_reviewed_covariate_recovery_approval_v1') &&
      isTRUE(a$reviewed_recovery_authorized) && isTRUE(a$four_reviewed_restarts_authorized) &&
      isTRUE(a$saved_calibration_scoring_authorized) && a$maximum_recovery_cases==42L &&
      a$maximum_reviewed_restarts==4L && a$maximum_saved_forecasts==72L &&
      all(denied %in% names(a)) && all(vapply(a[denied],identical,TRUE,FALSE)) &&
      identical(a$recovery_proposal,b$recovery_proposal) && identical(rp$original_manifest,b$original_manifest) &&
      identical(manifest$approval,b$approval),'Missing exact reviewed recovery approval')
    base_a <- fg_read(fg_checked(rp$original_approval));expected_count <- 42L
    preserved <- vapply(rp$completed_new_to_preserve,`[[`,'','case_id')
    retries <- vapply(rp$interrupted_cases_to_restart_once,`[[`,'','case_id')
    unstarted <- vapply(rp$unstarted_cases_to_continue,`[[`,'','case_id')
    ids <- c(retries,unstarted)
    fg_need(length(preserved)==12L && length(retries)==4L && length(unstarted)==38L &&
      !anyDuplicated(c(preserved,ids)) && setequal(c(preserved,ids),vapply(allowed,`[[`,'','case_id')),
      'Recovery partition differs from original 54 cases')
    allowed <- Filter(function(x)x$case_id %in% ids,allowed)
    prior <- fg_read(fg_checked(manifest$original_case_manifest))
    prior_rows <- Filter(function(x)identical(x$case_id,manifest$case_id),original$cases)
    fg_need(length(prior_rows)==1L && identical(prior$batch_manifest,b$original_manifest) &&
      identical(prior$proposal,manifest$proposal) && identical(prior$input_refs,manifest$input_refs) &&
      identical(manifest$reviewed_restart,manifest$case_id %in% retries),
      'Recovery case no longer matches its original inputs/settings')
    if(manifest$case_id %in% retries) {
      old <- fg_read(fg_checked(manifest$prior_attempt))
      fg_need(identical(old$phase,'STOPPED_SIGNAL_15') && old$model_fits_started==1L && old$exit_code== -15L,
        'Only reviewed controller-interrupted attempts may restart')
    } else fg_need(is.null(manifest$prior_attempt) && !dir.exists(prior$fit_claim),
      'Unstarted continuation has a prior fit claim')
  }
  fg_need(identical(base_a$kind,'owner_covariate_screen_approval_v1') &&
    isTRUE(base_a$bounded_screen_fitting_authorized) && isTRUE(base_a$carry_in_scope_adopted) &&
    isTRUE(base_a$saved_calibration_scoring_authorized) && base_a$maximum_new_fits==54L &&
    base_a$maximum_saved_forecasts==72L && all(denied %in% names(base_a)) &&
    all(vapply(base_a[denied],identical,TRUE,FALSE)) &&
    identical(base_a$proposal,b$screen_proposal) && identical(manifest$approval,b$approval),
    'Missing exact original covariate approval')
  fg_need(length(b$cases)==expected_count && length(allowed)==expected_count &&
    setequal(vapply(b$cases,`[[`,'','case_id'),vapply(allowed,`[[`,'','case_id')),
    'Batch case register differs from approval')
  rows <- Filter(function(x)identical(x$case_id,manifest$case_id),b$cases)
  approved <- Filter(function(x)identical(x$case_id,manifest$case_id),allowed)
  fg_need(length(rows)==1L && length(approved)==1L,'Case outside approved new fits')
  row <- rows[[1]]
  fg_need(identical(row$proposal,manifest$proposal) && identical(row$input_refs,manifest$input_refs) &&
    identical(b$code,manifest$code) && identical(row$fit_claim,manifest$fit_claim),
    'Case bindings differ from batch')
  p <- fg_read(fg_checked(manifest$proposal));template <- fg_read(fg_checked(s$inherited_template))
  expected <- gcs_expected_case(template,approved[[1]],s$carry_in)
  # Ignore JSON object key insertion order; retain every key, type and value.
  canonical <- function(x) {
    if(is.list(x)) {
      if(!is.null(names(x)))x <- x[sort(names(x))]
      x <- lapply(x,canonical)
    };x
  }
  fg_need(identical(canonical(p),canonical(expected)),'Case differs from exact approved settings')
  lapply(manifest$code,fg_checked);lapply(manifest$input_refs,fg_checked)
  list(proposal=p,authorization=list(approval=manifest$approval,proposal=manifest$proposal,
    batch_manifest=manifest$batch_manifest,case_id=manifest$case_id,
    bounded_screen_fitting_authorized=TRUE,carry_in_scope_adopted=TRUE,
    broader_calibration_authorized=FALSE,reviewed_recovery=recovery,
    original_case_manifest=if(recovery)manifest$original_case_manifest else NULL,
    prior_attempt=if(recovery)manifest$prior_attempt else NULL))
}

gcs_execute <- function(repo,runtime) {
  m <- fg_read(file.path(runtime,'manifest.json'));v <- gcs_validate_case(m);p <- v$proposal
  owner <- covariate_study_inputs(fg_checked(p$adopted_input_pointer),fg_checked(p$carry_in_receipt),repo)
  prepared <- owner$view(p$origin,p$input_recipe)
  fg_execute_verified_case(repo,runtime,m,p,v$authorization,batch=TRUE,inputs_owner=owner,prepared=prepared)
}

# Select successful attempts without changing original run IDs or manifests.
gcs_saved_case_sources <- function(b,batch_ref) {
  cases <- b$cases;refs <- rep(list(batch_ref),length(cases))
  if(identical(b$kind,'approved_covariate_recovery_manifest_v1')) {
    rp <- fg_read(fg_checked(b$recovery_proposal));original <- fg_read(fg_checked(b$original_manifest))
    reused_ids <- vapply(rp$completed_new_to_preserve,`[[`,'','case_id')
    preserved <- Filter(function(x)x$case_id %in% reused_ids,original$cases)
    fg_need(length(cases)==42L && length(preserved)==12L,'Incomplete recovery source partition')
    cases <- c(preserved,cases);refs <- c(rep(list(b$original_manifest),12L),refs)
  }
  fg_need(length(cases)==54L && !anyDuplicated(vapply(cases,`[[`,'','case_id')),
    'Require 54 unique scientific cases from the successful attempts')
  list(cases=cases,batch_refs=refs)
}
