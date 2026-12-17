#!/usr/bin/env Rscript
# Bounded native/dense references only; no real inputs or reference fits.
args <- commandArgs(TRUE)
stopifnot(length(args)==3L,args[2L]%in%c("drop","keep"),!dir.exists(args[3L]))
repo<-normalizePath(args[1L]);route<-args[2L];out<-args[3L]
dir.create(out,recursive=TRUE)
source(file.path(repo,"R/model_audit/quantile_native_v3.R"))
source(file.path(repo,"R/model_audit/quantile_forecast_covariance.R"))
original_instrument<-qnative_instrument
qnative_instrument<-function(...) {
  x<-original_instrument(...)
  x$text<-paste0(x$text,'\n// Read-only strict IW moment export for the candidate check.\n',
    '// [[Rcpp::export]]\nRcpp::List covariance_strict_moments(const arma::mat& mean, double concentration) {\n',
    'return Rcpp::List::create(Rcpp::Named("precision")=iw_expected_precision_from_mean(mean,concentration,true),',
    'Rcpp::Named("logdet")=iw_expected_logdet_from_mean(mean,concentration,true));\n}\n')
  x$substitutions[[length(x$substitutions)+1L]]<-list(kind="read_only_strict_moment_export")
  x
}
compiled<-qnative_compile(repo,out,route);native<-compiled$native
x<-qnative_fixture(route,changing_W=TRUE);concentration<-x$forecast_cov_epsilon+1
legacy<-qnative_check_fixture(native,x,"legacy_regression")
stopifnot(all(vapply(legacy$evidence,function(z)z$status=="pass",FALSE)))
call_at<-function(conc) {
  wrapped<-list(DISC_update_theta_synth_cpp_W=function(...)native$DISC_update_theta_synth_cpp_W(
    ...,forecast_covariance_variational=TRUE,forecast_cov_concentration=conc))
  qnative_call(wrapped,x)
}
fit<-call_at(concentration);observed<-qnative_observed(fit,x)
sequence<-qnative_sequence(x,observed)
lengths<-c(8L,4L);mean_list<-lapply(1:2,function(j)x$W_list[[j]][,,seq_len(lengths[j]),drop=FALSE])
q_error<-0;lead<-0L
for(j in 1:2)for(h in seq_len(lengths[j])) {
  lead<-lead+1L;i<-x$TT+1L+lead;d<-dim(mean_list[[j]])[1L]
  expected<-mean_list[[j]][,,h]*concentration/(d+1+concentration)
  q_error<-max(q_error,max(abs(sequence$Q[[i]]-expected)))
  sequence$Q[[i]]<-expected
}
reference<-qnative_dense(sequence)
mean_error<-max(vapply(seq_along(observed$means),function(i)
  max(abs(observed$means[[i]]-reference$means[[i]])),0))
cov_error<-max(vapply(seq_along(observed$covs),function(i)
  max(abs(observed$covs[[i]]-reference$covs[[i]])),0))
scatter<-qcov_scatter(fit,x$GG_list,mean_list,concentration,route=="keep",x$ppx)
scatter_error<-0;lead<-0L
for(j in 1:2)for(h in seq_len(lengths[j])) {
  lead<-lead+1L;i<-x$TT+1L+lead;d<-nrow(sequence$G[[i]])
  pair<-c(reference$ids[[i-1L]],reference$ids[[i]])
  D<-cbind(-sequence$G[[i]],diag(d));residual<-drop(D%*%reference$mean[pair])
  oracle<-D%*%reference$covariance[pair,pair]%*%t(D)+tcrossprod(residual)
  scatter_error<-max(scatter_error,max(abs(scatter[[j]][,,h]-oracle)))
}
moment_error<-0
for(j in 1:2) {
  f<-qcov_iw(mean_list[[j]][,,1],concentration)
  z<-native$covariance_strict_moments(f$mean,concentration)
  moment_error<-max(moment_error,max(abs(z$precision-f$expected_precision)),abs(z$logdet-f$expected_logdet))
}
different<-call_at(concentration+20)
contrast<-max(abs(fit$sm-different$sm))
stopifnot(q_error<1e-10,mean_error<1e-8,cov_error<1e-8,scatter_error<1e-8,
  moment_error<1e-10,contrast>1e-6)
report<-list(kind="conditional_iw_native_dense_candidate_v1",status="PASS",route=route,
  legacy_regression_checks=length(legacy$evidence),
  errors=list(state_innovation_covariance=q_error,dense_smoothed_mean=mean_error,
    dense_smoothed_covariance=cov_error,dense_innovation_scatter=scatter_error,
    strict_iw_moments=moment_error),concentration_sensitivity=contrast,
  forecast_leads=sum(lengths),source_disappearance_boundary=c(8L,9L),
  numerical_scope="fixed historical discount covariance path; conditional IW forecast coordinate",
  input_kind="synthetic",real_data_fits=0,calibration_started=FALSE,
  global_fixed_model_ELBO_certified=FALSE,source_adopted=FALSE,
  source=lapply(c("R/model_audit/quantile_forecast_covariance.R",
    "scripts/check_quantile_covariance_candidate.R"),function(p)list(path=file.path(repo,p),
      sha256=qnative_hash(file.path(repo,p)))))
jsonlite::write_json(report,file.path(out,"report.json"),auto_unbox=TRUE,pretty=TRUE,digits=NA)
cat(jsonlite::toJSON(report,auto_unbox=TRUE,digits=NA),"\n")
