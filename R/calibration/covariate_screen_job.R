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
  fg_need(identical(manifest$kind,'approved_covariate_screen_case_manifest_v1'),'Unknown covariate case')
  b <- fg_read(fg_checked(manifest$batch_manifest));a <- fg_read(fg_checked(b$approval))
  s <- fg_read(fg_checked(b$screen_proposal))
  denied <- c('assessment_scoring_authorized','reference_replacement_authorized','article_changes_authorized',
    'automatic_retry_authorized','AL_exAL_fitting_authorized','final_study_selection_authorized')
  fg_need(identical(a$kind,'owner_covariate_screen_approval_v1') &&
    isTRUE(a$bounded_screen_fitting_authorized) && isTRUE(a$carry_in_scope_adopted) &&
    isTRUE(a$saved_calibration_scoring_authorized) && a$maximum_new_fits==54L &&
    a$maximum_saved_forecasts==72L && all(denied %in% names(a)) && all(vapply(a[denied],identical,TRUE,FALSE)) &&
    identical(a$proposal,b$screen_proposal) && identical(manifest$approval,b$approval),
    'Missing exact covariate batch approval')
  allowed <- Filter(function(x)identical(x$action,'proposed_new_fit'),s$jobs)
  fg_need(length(b$cases)==54L && length(allowed)==54L &&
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
    broader_calibration_authorized=FALSE))
}

gcs_execute <- function(repo,runtime) {
  m <- fg_read(file.path(runtime,'manifest.json'));v <- gcs_validate_case(m);p <- v$proposal
  owner <- covariate_study_inputs(fg_checked(p$adopted_input_pointer),fg_checked(p$carry_in_receipt),repo)
  prepared <- owner$view(p$origin,p$input_recipe)
  fg_execute_verified_case(repo,runtime,m,p,v$authorization,batch=TRUE,inputs_owner=owner,prepared=prepared)
}
