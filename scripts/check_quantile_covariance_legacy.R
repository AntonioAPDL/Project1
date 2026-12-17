#!/usr/bin/env Rscript
# A single actual-driver comparison with a retained pre-change result.
args<-commandArgs(TRUE);stopifnot(length(args)==3L,!dir.exists(args[2L]),dir.exists(args[3L]))
repo<-normalizePath(args[1L]);out<-args[2L];dir.create(out,recursive=TRUE)
stopifnot(file.symlink(normalizePath(args[3L]),file.path(out,"native_cache")))
setwd(repo);source("R/calibration/precalibration_producer.R");pc_load(repo)
Sys.setenv(QUANTILE_FORECAST_COVARIANCE_METHOD="legacy_plugin")
Sys.unsetenv(c("DISC_GAMSIG_STATE_BLEND_ALPHA","DISC_GAMSIG_COV_BLEND_ALPHA",
  "DISC_GAMSIG_STATE_GUARD_ENABLED","DISC_GAMSIG_MEDIAN_STATE_GUARD_ENABLED"))
base<-"/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/precalibration_qualification_20261215_r01"
old_path<-file.path(base,"reference_drivers/AL-M-T0.q50/loop_exit.rds")
old<-readRDS(old_path)
fit<-pc_quantile_fit(repo,file.path(base,"fixtures/AL-M-T0"),file.path(out,"AL-M-T0"),"AL-M-T0",.5)
new<-fit$capture
fields<-c("exps","exps2","sm","sC","fm","fC","W_T","sm_ens","sC_ens","fm_ens","fC_ens")
saveRDS(list(theta=new$new.theta.out[fields],factors=new$new.gamsig.out,
  covariance_means=new$new.covs_list),file.path(out,"comparison_blocks.rds"),compress="gzip")
errors<-list();identical_values<-TRUE
compare<-function(a,b,key) {
  aa<-as.numeric(unlist(a));bb<-as.numeric(unlist(b))
  stopifnot(length(aa)==length(bb),identical(is.na(aa),is.na(bb)))
  take<-!is.na(aa);aa<-aa[take];bb<-bb[take]
  stopifnot(all(is.finite(aa)),all(is.finite(bb)))
  error<-if(length(aa))max(abs(aa-bb)/pmax(1,abs(bb)))else 0
  errors[[key]]<<-error;identical_values<<-identical_values&&identical(a,b)
}
for(key in fields)compare(new$new.theta.out[[key]],old$new.theta.out[[key]],paste0("theta/",key))
for(key in names(old$new.gamsig.out)[grepl("^E\\.|^entrop$",names(old$new.gamsig.out))])
  compare(new$new.gamsig.out[[key]],old$new.gamsig.out[[key]],paste0("factor/",key))
compare(new$new.covs_list,old$new.covs_list,"forecast_covariances")
stopifnot(max(unlist(errors))<1e-12,is.null(new$new.theta.out$forecast_covariance_coordinate))
report<-list(kind="forecast_covariance_legacy_actual_driver_parity_v1",status="PASS",
  baseline=pc_ref(old_path),maximum_scaled_error=max(unlist(errors)),
  compared_blocks=length(errors),all_compared_objects_identical=identical_values,
  numerical_tolerance=1e-12,iterations=4,real_data_fits=0)
jsonlite::write_json(report,file.path(out,"report.json"),pretty=TRUE,auto_unbox=TRUE,digits=NA)
cat(jsonlite::toJSON(report,auto_unbox=TRUE,digits=NA),"\n")
