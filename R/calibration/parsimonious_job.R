# Separate exact approval for the 15 PI/.99 fits. Numerical fitter is unchanged.
pi_validate_case <- function(manifest) {
 fg_need(identical(manifest$kind,'approved_parsimonious_case_v1'),'Unknown PI case')
 fg_validate_revision(manifest)
 b<-fg_read(fg_checked(manifest$batch_manifest));a<-fg_read(fg_checked(b$approval))
 p<-fg_read(fg_checked(b$screen_proposal));policy<-fg_read(fg_checked(a$policy))
 prep<-fg_read(fg_checked(policy$preparation))
 denied<-c('assessment_scoring_authorized','reference_replacement_authorized','article_changes_authorized',
  'automatic_retry_authorized','AL_exAL_fitting_authorized','final_study_selection_authorized','higher_lambda_authorized')
 fg_need(identical(b$kind,'approved_parsimonious_batch_v1') &&
  a$kind%in%c('owner_parsimonious_followup_approval_v1','owner_parsimonious_recovery_approval_v1') &&
  isTRUE(a$bounded_completion_fitting_authorized) && isTRUE(a$saved_calibration_scoring_authorized) &&
  a$maximum_new_fits==15L && a$maximum_saved_forecasts==63L &&
  all(denied%in%names(a)) && all(vapply(a[denied],identical,TRUE,FALSE)) &&
  identical(a$batch_proposal,b$screen_proposal) && identical(manifest$approval,b$approval) &&
  identical(p$policy,a$policy) && identical(b$code,policy$code),'Missing exact PI approval')
 fg_need(identical(p$kind,'parsimonious_followup_execution_proposal_v1') &&
  identical(p$preparation,policy$preparation) && identical(p$source_release,prep$source_release) &&
  identical(p$carry_in,prep$carry_in) && identical(p$inherited_template,prep$inherited_template) &&
  identical(p$resources,policy$resources),'PI inheritance changed')
 protocol_ref<-fg_ref(prep$original_protocol$path)
 fg_need(identical(protocol_ref$sha256,prep$original_protocol$sha256),'PI protocol source changed')
 expected_protocol<-fg_read(protocol_ref$path)$protocol
 expected_protocol$tie_preference<-Filter(function(x)x%in%c('N-M-T1-P0-L97','N-M-T1-PAI-L99','N-M-T1-PI-L99'),
  expected_protocol$tie_preference);expected_protocol$maximum_nominees<-2L
 fg_need(identical(p$protocol,expected_protocol),'PI scoring protocol changed')
 release<-fg_read(fg_checked(p$source_release))
 origins<-sort(vapply(Filter(function(x)isTRUE(x$primary_input_eligible) &&
  identical(x$planned_role,'calibration'),release$origins),`[[`,'','origin'))
 fg_need(length(origins)==21L && identical(unlist(p$origins,use.names=FALSE),origins),'Wrong PI origins')
 planned<-Filter(function(x)identical(x$action,'proposed_new_fit'),prep$jobs)
 if(identical(a$kind,'owner_parsimonious_recovery_approval_v1')) {
  recovery<-policy$recovery
  fg_need(identical(policy$kind,'parsimonious_recovery_policy_v1') &&
   isTRUE(a$reviewed_restarts_authorized) && a$maximum_reviewed_restarts==4L &&
   a$maximum_unstarted_fits==11L && identical(a$reviewed_restart_ids,recovery$reviewed_restart_ids),
   'Missing exact reviewed PI restart approval')
  fg_checked(recovery$source_manifest);fg_checked(recovery$terminal_receipt)
  fg_need(length(recovery$cases)==15L && setequal(vapply(recovery$cases,`[[`,'','case_id'),
    vapply(planned,`[[`,'','case_id')),'PI recovery case register changed')
  restarted<-Filter(function(x)identical(x$action,'reviewed_restart_once'),recovery$cases)
  fg_need(length(restarted)==4L && length(Filter(function(x)identical(x$action,'first_attempt'),recovery$cases))==11L &&
    setequal(vapply(restarted,`[[`,'','case_id'),unlist(recovery$reviewed_restart_ids,use.names=FALSE)),
    'PI restart scope widened')
  for(old in recovery$cases) {
   fg_checked(old$manifest)
   if(identical(old$action,'reviewed_restart_once')) {
    fg_checked(old$execution_receipt);lapply(old$evidence,fg_checked)
    previous<-fg_read(fg_checked(old$worker_status))
    fg_need(identical(previous$error,'Invalid metadata source_revision'),'Unreviewed PI failure')
   }
  }
 }
 allowed<-Filter(function(x)identical(x$action,'proposed_new_fit'),p$jobs)
 expected<-vapply(planned,`[[`,'','case_id')
 candidates<-c('N-M-T1-P0-L97','N-M-T1-PAI-L99','N-M-T1-PI-L99')
 fg_need(length(planned)==15L && identical(allowed,planned) && length(b$cases)==15L &&
  length(p$jobs)==63L && p$total_count==63L && p$reused_count==48L && p$new_count==15L &&
  !anyDuplicated(vapply(b$cases,`[[`,'','case_id')) &&
  setequal(vapply(b$cases,`[[`,'','case_id'),expected) &&
  setequal(vapply(p$jobs,`[[`,'','case_id'),as.vector(outer(candidates,origins,paste,sep='-'))) &&
  all(vapply(planned,function(x)identical(x$candidate,'N-M-T1-PI-L99') &&
    identical(x$structure,'PI') && x$lambda==.99,TRUE)),'PI register widened')
 rows<-Filter(function(x)identical(x$case_id,manifest$case_id),b$cases)
 selected<-Filter(function(x)identical(x$case_id,manifest$case_id),allowed)
 fg_need(length(rows)==1L && length(selected)==1L,'Unapproved PI case')
 row<-rows[[1]];chosen<-selected[[1]]
 fg_need(identical(row$proposal,manifest$proposal) && identical(row$proposal,chosen$proposal) &&
  identical(row$input_refs,manifest$input_refs) && identical(row$fit_claim,manifest$fit_claim) &&
  identical(b$code,manifest$code),'PI case binding changed')
 candidate<-fg_read(fg_checked(manifest$proposal));template<-fg_read(fg_checked(p$inherited_template))
 fg_need(identical(candidate,gcc_expected_case(template,chosen,p$carry_in)),'PI scientific settings changed')
 lapply(manifest$code,fg_checked);lapply(manifest$input_refs,fg_checked)
 list(proposal=candidate,authorization=list(approval=manifest$approval,proposal=manifest$proposal,
  batch_manifest=manifest$batch_manifest,case_id=manifest$case_id,
  bounded_screen_fitting_authorized=TRUE,broader_calibration_authorized=TRUE))
}

pi_execute <- function(repo,runtime) {
 m<-fg_read(file.path(runtime,'manifest.json'));v<-pi_validate_case(m);p<-v$proposal
 owner<-covariate_study_inputs(fg_checked(p$adopted_input_pointer),fg_checked(p$carry_in_receipt),repo)
 prepared<-owner$view(p$origin,p$input_recipe)
 fg_execute_verified_case(repo,runtime,m,p,v$authorization,batch=TRUE,inputs_owner=owner,prepared=prepared)
}
