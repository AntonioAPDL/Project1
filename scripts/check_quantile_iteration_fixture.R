#!/usr/bin/env Rscript
args<-commandArgs(TRUE);stopifnot(length(args)==6L)
repo<-normalizePath(args[1]);prior<-normalizePath(args[2]);out<-args[3]
variant<-args[4];probability<-as.numeric(args[5]);steps<-as.integer(args[6]);setwd(repo)
stopifnot(steps %in% c(4L,5L),!dir.exists(out));dir.create(out,recursive=TRUE)
source(file.path(repo,"R/calibration/real_diagnostic.R"));qd_load(repo)
Sys.unsetenv(c("MODEL_REAL_DIAGNOSTIC_MANIFEST","QUANTILE_ITERATION_POLICY"))
Sys.setenv(QUANTILE_ITERATION_MONITOR="true",QUANTILE_ITERATION_CHECKPOINTS="4,5",
  MODEL_AUDIT_NATIVE_BUILD_KEY=digest::digest(out,algo="sha256",serialize=FALSE))
policy<-list(UNIV_GAMSIG_MAX_ITER=as.character(steps),UNIV_GAMSIG_MIN_TOTAL_ITERS=as.character(steps),
  DISC_GAMSIG_MAX_ITER=as.character(steps),DISC_GAMSIG_MIN_TOTAL_ITERS=as.character(steps),
  DISC_GAMSIG_MIN_UPDATE_ITERS=as.character(steps),DISC_GAMSIG_FREEZE_ITERS="0")
policy_path<-file.path(out,"policy.json");jsonlite::write_json(policy,policy_path,auto_unbox=TRUE)
f<-pc_quantile_fit(repo,file.path(prior,"fixtures",variant),file.path(out,"driver"),variant,probability,
  policy=normalizePath(policy_path),expected_iterations=steps)
source(file.path(repo,"R/calibration/quantile_iteration_monitor.R"))
actual<-pc_quantile_predict(f)
endpoint<-list(mean=as.numeric(f$capture$new.theta.out$sm[,ncol(f$capture$new.theta.out$sm)]),
  covariance=f$capture$new.theta.out$sC[,,dim(f$capture$new.theta.out$sC)[3L]])
if(steps==4L) {
  old<-readRDS(file.path(prior,"jobs",paste0(variant,".q",sprintf("%02d",round(100*probability))),"forecast_worker.rds"))
  stopifnot(identical(actual$forecast_log1p,old$forecast_log1p),
    identical(endpoint$mean,old$endpoint_summaries$mean),
    identical(endpoint$covariance,old$endpoint_summaries$covariance),
    identical(pc_controls(f$capture$local_scope),old$controls))
}
state<-qim_state(list2env(c(f$capture$local_scope,list(new.theta.out=f$capture$new.theta.out,
  new.gamsig.out=f$capture$new.gamsig.out))))
jsonlite::write_json(list(status="PASS_OBSERVER_FIXTURE",variant=variant,probability=probability,
  diagnostic_code=lapply(c("R/calibration/quantile_iteration_monitor.R","R/calibration/real_diagnostic.R",
    "R/calibration/precalibration_producer.R","scripts/run_quantile_audit_integration.R"),
    function(p)qd_ref(file.path(repo,p))),
  steps=steps,state_digest=qim_hash(state),witness=qd_read(file.path(out,"driver/witness.json")),
  exact_old_forecast_parity=steps==4L,forecast_max_error=if(steps==4L)0 else NULL,
  real_data_fit=FALSE,legacy_rule_unchanged=TRUE),file.path(out,"receipt.json"),
  auto_unbox=TRUE,pretty=TRUE,digits=NA,null="null")
