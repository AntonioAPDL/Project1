# Scope binding only; retain the native Gaussian algorithm and acceptance rules.
ds_expected_case <- function(template,row,carry) {
 recipes<-c(PI='ppt_soil_interaction',PAI='ppt_soil_antecedent_interaction')
 row$recipe<-unname(recipes[[row$structure]])
 p<-gcc_expected_case(template,row,carry)
 p$kind<-'discount_screen_case_proposal_v1'
 p$requested_environment$NDLM_LAMBDA<-as.character(row$lambda)
 env<-c(df_t='NDLM_DF_T',df_s1='NDLM_DF_S1',df_s2='NDLM_DF_S2',df_s67='NDLM_DF_S67',
        df_discrep='NDLM_DF_DISCREP',df_trans='NDLM_DF_TRANS',df_covs='NDLM_DF_COVS')
 for(k in names(row$discounts)) {
  if(k=='direct_discount')p$effective_constants$direct_regression$discount<-row$discounts[[k]] else {
   p$effective_constants[[k]]<-row$discounts[[k]]
   # Exact environment strings are bound in the saved proposal. Numeric checks
   # avoid R's default seven-digit formatting rounding 0.99999999 to 1.
   p$requested_environment[[env[[k]]]]<-format(row$discounts[[k]],digits=16,scientific=FALSE,trim=TRUE)
  }
 }
 p$discount_profile<-row$profile;p$discount_settings<-row$discounts
 p
}

ds_validate_case <- function(m) {
 fg_need(identical(m$kind,'approved_discount_case_v1'),'Unknown discount case')
 b<-fg_read(fg_checked(m$batch_manifest));a<-fg_read(fg_checked(b$approval))
 policy<-fg_read(fg_checked(a$policy))
 fg_need(identical(b$kind,'approved_discount_batch_v1') &&
   identical(a$kind,'owner_discount_screen_approval_v1') && isTRUE(a$bounded_fitting_authorized) &&
   isTRUE(a$saved_calibration_scoring_authorized) && a$maximum_new_fits==252L &&
   identical(b$policy,a$policy) && identical(b$code,policy$code) &&
   identical(m$approval,b$approval) && identical(m$code,b$code) &&
   all(vapply(a[c('assessment_scoring_authorized','article_changes_authorized','automatic_retry_authorized',
                 'AL_exAL_fitting_authorized','reference_replacement_authorized')],identical,TRUE,FALSE)),
   'Discount approval/scope changed')
 fg_validate_revision(m)
 fg_need(identical(m$git_revision,policy$git_revision),'Discount source revision changed')
 selected<-Filter(function(x)identical(x$case_id,m$case_id),b$cases)
 fg_need(length(selected)==1L && !anyDuplicated(vapply(b$cases,`[[`,'','case_id')),'Unapproved discount case')
 row<-selected[[1]]
 if(is.list(policy$resolution)) {
  resolution<-policy$resolution
  fg_need(isTRUE(a$reviewed_disposition_authorized)&&a$maximum_additional_fits==192L&&
    identical(unlist(resolution$excluded_profiles),'D0p995')&&row$profile!='D0p995',
    'Reviewed discount disposition changed')
  old_ids<-c(vapply(resolution$qualified_cases,`[[`,'','case_id'),vapply(resolution$excluded_cases,`[[`,'','case_id'))
  fg_need(!row$case_id%in%old_ids,'Predecessor fit must not be repeated')
 }
 if(is.list(policy$continuation)) {
  c<-policy$continuation
  fg_need(isTRUE(a$joint_disposition_authorized)&&a$continuation_maximum_new_fits==108L&&
    identical(unlist(c$excluded_profiles),'JTS')&&row$profile!='JTS',
    'Joint continuation disposition changed')
  source<-fg_read(fg_checked(c$joint_manifest));optional<-fg_read(fg_checked(c$optional_manifest))
  attempted<-c(vapply(c$qualified_joint,`[[`,'','case_id'),vapply(c$excluded_joint,`[[`,'','case_id'),
                vapply(optional$cases,`[[`,'','case_id'))
  fg_need(!row$case_id%in%attempted,'Continuation cannot repeat an attempted predecessor case')
 }
 if(is.list(policy$verification_revision)) {
  v<-policy$verification_revision
  fg_need(isTRUE(a$verification_revision_authorized)&&a$maximum_verification_followup_fits==66L&&
    v$maximum_additional_fits==66L&&identical(v$training_inputs_changed,FALSE),
    'Finalized verification follow-up scope changed')
  attempted<-unlist(lapply(v[c('calendar_manifest','joint_manifest')],function(r) {
   b<-fg_read(fg_checked(r));vapply(b$cases,`[[`,'','case_id')
  }))
  fg_need(!row$case_id%in%attempted,'Verification follow-up cannot repeat an existing fit')
 }
 fg_need(row$origin%in%unlist(policy$origins) && row$lambda%in%unlist(policy$lambda_grid) &&
   row$structure%in%c('PI','PAI') && identical(row$proposal,m$proposal) &&
   identical(row$input_refs,m$input_refs) && identical(row$fit_claim,m$fit_claim),'Discount binding changed')
 for(v in row$discounts)fg_need(v%in%c(unlist(policy$grid),.99999999),'Undeclared discount')
 p<-fg_read(fg_checked(m$proposal));expected<-ds_expected_case(fg_read(fg_checked(policy$inherited_template)),row,policy$carry_in)
 # Compare numeric environment entries numerically, preserving every other field.
 for(k in names(expected$requested_environment)) {
  if(grepl('^NDLM_(DF_|LAMBDA)',k)) {
   fg_need(identical(as.numeric(p$requested_environment[[k]]),as.numeric(expected$requested_environment[[k]])),
           'Discount environment changed')
   expected$requested_environment[[k]]<-p$requested_environment[[k]]
  }
 }
 fg_need(identical(p,expected),'Discount scientific settings changed')
 lapply(m$code,fg_checked);lapply(m$input_refs,fg_checked)
 list(proposal=p,authorization=list(approval=m$approval,proposal=m$proposal,batch_manifest=m$batch_manifest,
   case_id=m$case_id,bounded_screen_fitting_authorized=TRUE,broader_calibration_authorized=TRUE))
}

ds_execute <- function(repo,runtime) {
 m<-fg_read(file.path(runtime,'manifest.json'));v<-ds_validate_case(m);p<-v$proposal
 owner<-covariate_study_inputs(fg_checked(p$adopted_input_pointer),fg_checked(p$carry_in_receipt),repo)
 prepared<-owner$view(p$origin,p$input_recipe)
 fg_execute_verified_case(repo,runtime,m,p,v$authorization,batch=TRUE,inputs_owner=owner,prepared=prepared)
}
