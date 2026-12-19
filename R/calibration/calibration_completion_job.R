# Exact scope for the approved calendar completion; no statistical updates.
gcc_expected_case <- function(template,row,carry) {
  recipes <- list(P0=c('PPT','SOIL'),PA=c('PPT','SOIL','PPT_antecedent3'),
    PI=c('PPT','SOIL','PPT_x_SOIL'),PAI=c('PPT','SOIL','PPT_antecedent3','PPT_x_SOIL'))
  names <- recipes[[row$structure]];fg_need(!is.null(names),'Unknown completion structure')
  p <- template;p$kind <- 'calibration_completion_case_proposal_v1';p$origin <- row$origin
  p$input_recipe <- row$recipe;p$feature_names <- as.list(names)
  p$expected_state_dates <- as.integer(as.Date(row$origin)-as.Date('1993-01-01'))+1L
  p$expected_forecast_state_dimensions <- as.list(as.integer(c(rep(22+2*length(names),8),rep(15+2*length(names),20))))
  p$carry_in_receipt <- carry;p$gauge_last_observed_date <- NULL
  p$gauge_information_rule <- 'eligible observed targets <= T-1; retain shared quality masks'
  p$effective_constants$lambda <- row$lambda
  p$effective_constants$direct_regression$feature_names <- as.list(names)
  p$requested_environment$NDLM_LAMBDA <- sprintf('%.2f',row$lambda)
  p$required_after_approval <- 'Bind exact candidate, inputs and approval; qualify once; stop on hold'
  p
}

gcc_validate_case <- function(manifest) {
  fg_need(identical(manifest$kind,'approved_calibration_completion_case_manifest_v1'),'Unknown completion case')
  b<-fg_read(fg_checked(manifest$batch_manifest));a<-fg_read(fg_checked(b$approval))
  p<-fg_read(fg_checked(b$screen_proposal));policy<-fg_read(fg_checked(a$policy))
  denied<-c('assessment_scoring_authorized','reference_replacement_authorized','article_changes_authorized',
    'automatic_retry_authorized','AL_exAL_fitting_authorized','final_study_selection_authorized')
  fg_need(identical(b$kind,'approved_calibration_completion_manifest_v1') &&
    identical(a$kind,'owner_conditional_overnight_approval_v1') &&
    isTRUE(a$bounded_completion_fitting_authorized) && isTRUE(a$saved_calibration_scoring_authorized) &&
    a$maximum_new_fits==30L && a$maximum_saved_forecasts==42L &&
    all(denied %in% names(a)) && all(vapply(a[denied],identical,TRUE,FALSE)) &&
    identical(a$batch_proposal,b$screen_proposal) && identical(manifest$approval,b$approval) &&
    identical(p$policy,a$policy),'Missing exact overnight approval')
  nomination<-fg_read(fg_checked(p$source_report));nominees<-unlist(nomination$provisional_nominees,use.names=FALSE)
  fg_need(nomination$cases_scored==72L && identical(nominees,unlist(p$nominees,use.names=FALSE)) &&
    length(nominees)%in%c(1L,2L) && nominees[1]=='N-M-T1-P0-L97' && !anyDuplicated(nominees) &&
    all(nominees%in%unlist(policy$allowed_candidates)) && nomination$primary_winner%in%nominees &&
    identical(p$source_release,policy$source_release) && identical(p$carry_in,policy$carry_in) &&
    identical(p$inherited_template,policy$inherited_template),'Completion nominees/settings changed')
  release<-fg_read(fg_checked(p$source_release))
  eligible<-sort(vapply(Filter(function(x)isTRUE(x$primary_input_eligible) &&
    identical(x$planned_role,'calibration'),release$origins),`[[`,'','origin'))
  origins<-unlist(p$origins,use.names=FALSE);screen<-unlist(p$screen_origins,use.names=FALSE)
  fg_need(length(eligible)==21L && identical(origins,eligible) && identical(p$origins,policy$origins) &&
    identical(p$screen_origins,policy$screen_origins) && length(screen)==6L,'Wrong calibration origins')
  allowed<-Filter(function(x)identical(x$action,'proposed_new_fit'),p$jobs)
  expected<-as.vector(outer(nominees,setdiff(origins,screen),paste,sep='-'))
  fg_need(length(allowed)==15L*length(nominees) && p$new_count==length(allowed) && p$new_count<=30L &&
    p$total_count==21L*length(nominees) && p$reused_count==6L*length(nominees) &&
    length(b$cases)==length(allowed) && !anyDuplicated(vapply(allowed,`[[`,'','case_id')) &&
    setequal(vapply(allowed,`[[`,'','case_id'),expected) &&
    setequal(vapply(b$cases,`[[`,'','case_id'),expected),'Completion batch register widened')
  rows<-Filter(function(x)identical(x$case_id,manifest$case_id),b$cases)
  approved<-Filter(function(x)identical(x$case_id,manifest$case_id),allowed)
  fg_need(length(rows)==1L && length(approved)==1L,'Unapproved completion case')
  row<-rows[[1]];chosen<-approved[[1]]
  fg_need(identical(chosen$candidate,paste0('N-M-T1-',chosen$structure,'-L',round(100*chosen$lambda))) &&
    identical(row$proposal,manifest$proposal) && identical(row$input_refs,manifest$input_refs) &&
    identical(b$code,manifest$code) && identical(row$fit_claim,manifest$fit_claim),'Completion case binding differs')
  candidate<-fg_read(fg_checked(manifest$proposal));template<-fg_read(fg_checked(p$inherited_template))
  fg_need(identical(candidate,gcc_expected_case(template,chosen,p$carry_in)),'Completion scientific settings changed')
  lapply(manifest$code,fg_checked);lapply(manifest$input_refs,fg_checked)
  list(proposal=candidate,authorization=list(approval=manifest$approval,proposal=manifest$proposal,
    batch_manifest=manifest$batch_manifest,case_id=manifest$case_id,
    bounded_screen_fitting_authorized=TRUE,broader_calibration_authorized=TRUE))
}

gcc_execute <- function(repo,runtime) {
  m<-fg_read(file.path(runtime,'manifest.json'));v<-gcc_validate_case(m);p<-v$proposal
  owner<-covariate_study_inputs(fg_checked(p$adopted_input_pointer),fg_checked(p$carry_in_receipt),repo)
  prepared<-owner$view(p$origin,p$input_recipe)
  fg_execute_verified_case(repo,runtime,m,p,v$authorization,batch=TRUE,inputs_owner=owner,prepared=prepared)
}
