#!/usr/bin/env Rscript
# Two deterministic initial historical-filter passes; zero variational fits.
a<-commandArgs(TRUE);stopifnot(length(a)==2L);repo<-normalizePath(a[1],mustWork=TRUE);setwd(repo)
out<-a[2];stopifnot(!file.exists(out));dir.create(out,recursive=TRUE)
for(f in c('first_gaussian_job.R','gaussian_screen_job.R','calibration_completion_job.R',
 'covariate_study_inputs.R','shared_gaussian_consumer.R','driver_adapters.R'))source(file.path(repo,'R/calibration',f))
source_case<-'/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/discount_screen_execution_20261219_r01/01_core/cases/N-M-T1-DS-D0p995-L0p99-2021-01-23'
m<-fg_read(file.path(source_case,'manifest.json'));original<-fg_read(fg_checked(m$proposal))
owner_inputs<-covariate_study_inputs(fg_checked(original$adopted_input_pointer),fg_checked(original$carry_in_receipt),repo)
view<-owner_inputs$view(original$origin,original$input_recipe)
results<-list()
for(delta in c(.999,.995)) {
 p<-original;p$effective_constants$df_discrep<-delta;p$requested_environment$NDLM_DF_DISCREP<-as.character(delta)
 owner<-shared_gaussian_owner(repo);constants<-fg_constants(owner,p,repo)
 inputs<-owner_inputs$map(view,p$variant,constants$direct_regression)
 registry<-owner$ndlm_exact_build_registry(inputs,constants)
 sources<-c('usgs','nws','glofas')
 sigma_init<-vapply(sources,function(nm) {
  x<-if(nm=='usgs')as.numeric(inputs$retros$usgs)else c(as.numeric(inputs$retros[[nm]]),as.numeric(inputs$forecast[[nm]]))
  sdv<-sd(x,na.rm=TRUE);if(!is.finite(sdv)||sdv<.05)sdv<-.05;sdv^2
 },0.0)
 shape<-setNames(rep(constants$a_sigma+1,length(sources)),sources)
 rate<-sigma_init*pmax(shape-1,1.01);tau<-owner$ndlm_exact_sigma_precision(shape,rate)
 native_stabilize<-owner$ndlm_theory_stabilize_covariance_local
 audit<-new.env();audit$calls<-0L;audit$caps<-0L;audit$first<-NULL
 owner$ndlm_theory_stabilize_covariance_local<-function(Sigma,constants) {
  result<-native_stabilize(Sigma,constants);audit$calls<-audit$calls+1L
  if(result$stats$cov_cap_clipped>0L) {
   audit$caps<-audit$caps+1L
   if(is.null(audit$first)) {
    frames<-sys.frames();idx<-which(vapply(frames,function(e)exists('t',envir=e,inherits=FALSE)&&exists('Tn',envir=e,inherits=FALSE),TRUE))
    day<-if(length(idx))get('t',envir=frames[[tail(idx,1)]])else NA_integer_
    eig<-eigen((Sigma+t(Sigma))/2,symmetric=TRUE)
    v<-eig$vectors[,1];groups<-lapply(registry$idx_hist,function(ii)sum(v[ii]^2))
    audit$first<-list(day_index=day,date=if(is.finite(day))as.character(inputs$dates_hist[day])else NA_character_,
     caller=paste(deparse(sys.call(-1)),collapse=' '),largest_eigenvalue=eig$values[1],
     leading_eigenvector_squared_mass_by_state_group=groups,
     max_variance_index=which.max(diag(Sigma)),calls_before_event=audit$calls,
     observations_before_event=if(is.finite(day))lapply(inputs$retros,function(x)sum(is.finite(x[seq_len(day)])))else NULL)
   }
  }
  result
 }
 started<-proc.time()
 history<-owner$ndlm_exact_hist_forward_pass(inputs,registry,tau,constants,retain_intermediates=FALSE)
 anchor<-owner$ndlm_exact_forecast_prior_anchor(registry,history,inputs,constants)
 results[[as.character(delta)]]<-list(delta=delta,first_cap=audit$first,total_cap_calls=audit$caps,
  stabilization_calls=audit$calls,terminal_cov_trace=sum(diag(history$terminal_cov)),
  terminal_Q_trace=anchor$trace_W_T_hist,lead1_Q_trace=anchor$trace_W_T_k[1],
  source_first_observed_date=lapply(inputs$retros,function(x)as.character(inputs$dates_hist[which(is.finite(x))[1]])),
  seconds=unname((proc.time()-started)['elapsed']),variational_iterations=0L)
 rm(history,registry,inputs,owner);gc(FALSE)
}
fg_json(list(kind='initial_covariance_recursion_diagnosis_v1',origin=original$origin,history_start=original$history_start,
 source_case_manifest=fg_ref(file.path(source_case,'manifest.json')),source_proposal=m$proposal,
 results=results,model_fits_started=0L,variational_iterations=0L,forecast_samples_generated=0L,
 interpretation='Initial historical covariance recursion only; unchanged native numerical routines; no candidate scoring or changes to priors/bounds'),file.path(out,'report.json'))
cat('PASS_TWO_INITIAL_COVARIANCE_PASSES_ZERO_MODEL_FITS\n')
