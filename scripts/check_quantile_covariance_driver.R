#!/usr/bin/env Rscript
# Four short synthetic fits cover the affected likelihood/forecast structures.
args<-commandArgs(TRUE);stopifnot(length(args)==3L,args[2L]%in%c("drop","keep"),!dir.exists(args[3L]))
repo<-normalizePath(args[1L]);route<-args[2L];out<-args[3L];dir.create(out,recursive=TRUE)
reuse_cache<-Sys.getenv("COVARIANCE_DRIVER_REUSE_CACHE","")
if(nzchar(reuse_cache))stopifnot(dir.exists(reuse_cache),
  file.symlink(normalizePath(reuse_cache),file.path(out,"native_cache")))
setwd(repo);source("R/calibration/precalibration_producer.R");pc_load(repo)
source("R/model_audit/quantile_forecast_covariance.R")
Sys.setenv(QUANTILE_FORECAST_COVARIANCE_METHOD="iw_coordinate",
  DISC_GAMSIG_STATE_BLEND_ALPHA="1",DISC_GAMSIG_COV_BLEND_ALPHA="1",
  DISC_GAMSIG_STATE_GUARD_ENABLED="false",DISC_GAMSIG_MEDIAN_STATE_GUARD_ENABLED="false")
fixtures<-"/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/precalibration_qualification_20261215_r01/fixtures"
variants<-if(route=="drop")c("AL-M-T0","exAL-M-T0")else c("AL-M-T1","exAL-M-T1")
probabilities<-if(route=="drop")c(.5,.05)else c(.95,.5)
records<-list()
for(i in seq_along(variants)) {
  variant<-variants[i];p<-probabilities[i]
  result<-pc_quantile_fit(repo,file.path(fixtures,variant),file.path(out,variant),variant,p)
  cap<-result$capture;s<-cap$local_scope
  stopifnot(cap$iter==4L,s$DISC_COV_CONTEXT$enabled,s$DISC_COV_CONCENTRATION==366,
    s$DISC_DIRECT_DIM==2L,
    identical(cap$new.theta.out$forecast_covariance_coordinate$method,"iw_coordinate"))
  check<-qcov_driver_update(cap$new.theta.out,s$GG_list,s$cur.covs_list,
    s$cur_cov_concentration,s$epsilon,s$c_factor,route=="keep",s$ppx,1,1)
  error<-max(vapply(seq_along(check$means),function(j)
    max(abs(check$means[[j]]-cap$new.covs_list[[j]])),0))
  stopifnot(error<1e-12)
  forecast<-pc_quantile_predict(result)
  path<-file.path(out,paste0(variant,".forecast.rds"))
  saveRDS(forecast,path,compress="gzip")
  records[[variant]]<-list(variant=variant,probability=p,iterations=cap$iter,
    history_rows=48,forecast_days=28,direct_coefficients=s$DISC_DIRECT_DIM,
    actual_coordinate=cap$new.theta.out$forecast_covariance_coordinate,
    consumed_covariance_mean_error=error,finite_predictions=all(is.finite(forecast$forecast_log1p)),
    elapsed_seconds=result$elapsed_seconds,forecast=pc_ref(path),
    warnings=result$owner$warnings_seen,convergence_claimed=FALSE)
  rm(result,cap,forecast);gc(FALSE)
}
report<-list(kind="conditional_iw_actual_driver_checks_v1",status="PASS",route=route,
  records=records,real_data_fits=0,source_adopted=FALSE,calibration_agreed=FALSE,
  history_length=48,short_capped_fits=TRUE,global_fixed_model_ELBO_certified=FALSE)
jsonlite::write_json(report,file.path(out,"report.json"),pretty=TRUE,auto_unbox=TRUE,digits=NA)
cat(jsonlite::toJSON(report,auto_unbox=TRUE,digits=NA),"\n")
