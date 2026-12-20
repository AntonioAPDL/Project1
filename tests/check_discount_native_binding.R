# Cross-language proposals and actual native constants/discount matrices; no fits.
a<-commandArgs(TRUE);repo<-normalizePath(a[1],mustWork=TRUE);setwd(repo)
for(f in c('first_gaussian_job.R','calibration_completion_job.R','discount_screen_job.R',
 'shared_gaussian_consumer.R'))source(file.path(repo,'R/calibration',f))
x<-fg_read(a[2]);template<-fg_read(fg_checked(x$template));owner<-shared_gaussian_owner(repo)
for(item in x$cases) {
 p<-item$proposal;expected<-ds_expected_case(template,item$row,x$carry)
 for(k in names(expected$requested_environment))if(grepl('^NDLM_(DF_|LAMBDA)',k)) {
  stopifnot(identical(as.numeric(p$requested_environment[[k]]),as.numeric(expected$requested_environment[[k]])))
  expected$requested_environment[[k]]<-p$requested_environment[[k]]
 }
 stopifnot(identical(p,expected))
 constants<-fg_constants(owner,p,repo)
 d<-owner$ndlm_exact_hist_discount_matrix(constants,7L,length(p$feature_names)+1L)
 stopifnot(all(is.finite(d)),max(abs(d-t(d)))<1e-12,min(eigen(d,symmetric=TRUE,only.values=TRUE)$values)>-1e-10)
 expected_common<-(1-constants$df_t)/constants$df_t
 expected_discrep<-(1-constants$df_t*constants$df_discrep)/(constants$df_t*constants$df_discrep)
 stopifnot(abs(d[1,1]-expected_common)<1e-12,
           abs(d[8+length(p$feature_names)+1,8+length(p$feature_names)+1]-expected_discrep)<1e-12,
           constants$direct_regression$discount==item$row$discounts$direct_discount,
           constants$lambda==item$row$lambda)
 # Exercise the actual terminal innovation-to-forecast-prior mapping with
 # a small explicit covariance, without any model fitting or data loading.
 dim_hist<-nrow(d);terminal<-d*diag(dim_hist)+diag(1e-8,dim_hist)
 registry<-list(K_max=2L,hist_dim=dim_hist,lead_specs=list(
   list(hist_to_fore_idx=seq_len(dim_hist),state_dim=dim_hist),
   list(hist_to_fore_idx=seq_len(dim_hist-7L),state_dim=dim_hist-7L)))
 anchor<-owner$ndlm_exact_forecast_prior_anchor(registry,list(Q_hist=list(terminal)),list(T=1L),constants)
 stopifnot(anchor$anchor_mode=='terminal_Q_hist',anchor$c_factor==1,anchor$epsilon0==365,
  all(vapply(anchor$S0,function(M)min(eigen(M,symmetric=TRUE,only.values=TRUE)$values)>0,TRUE)),
  max(abs(anchor$S0[[1]]-(365*anchor$W_T[[1]]+diag(constants$forecast_iw_jitter+constants$stabilization$cov_diag_jitter,dim_hist))))<1e-12)
}
cat('PASS_NATIVE_CONSTANTS_COMPONENT_MATRICES_AND_CROSS_LANGUAGE_PROPOSALS_ZERO_FITS\n')
