#!/usr/bin/env Rscript
# Fixed, bounded synthetic qualification of the actual U AL/exAL entry points.
# No real-data input or reference-fit replacement is accepted by this runner.
args <- commandArgs(TRUE)
if (length(args) != 1L || args[[1L]] %in% c("--help","-h")) {
  cat("Usage: Rscript scripts/run_direct_univar_extension_checks.R NEW_OUTPUT_DIRECTORY\n")
  if (length(args) == 1L) quit(status=0L) else quit(status=2L)
}
root <- normalizePath(Sys.getenv("CALIBRATION_CODE_ROOT",getwd()),mustWork=TRUE)
out <- path.expand(args[[1L]])
if (file.exists(out)) stop("Refusing to overwrite existing synthetic qualification evidence")
dir.create(out,recursive=TRUE,showWarnings=FALSE); out<-normalizePath(out,mustWork=TRUE)
for (pkg in c("jsonlite","digest")) if (!requireNamespace(pkg,quietly=TRUE)) stop("Missing package: ",pkg)
source(file.path(root,"R/unified/univar_quantile_direct.R"))
fixture<-file.path(out,"fixture")
status<-system2("python3",c(shQuote(file.path(root,"scripts/prepare_quantile_audit_fixtures.py")),shQuote(fixture),"12","8","48"),
  stdout=file.path(out,"fixture.log"),stderr=file.path(out,"fixture.log"))
if (status != 0L) stop("Deterministic synthetic fixture generation failed")
controls <- c(DIRECT_REGRESSION_ENABLED="true",DIRECT_REGRESSION_FEATURES="PPT,SOIL",
  DIRECT_REGRESSION_PRIOR_VARIANCE="0.7",DIRECT_REGRESSION_DISCOUNT="0.9999",
  DIRECT_REGRESSION_U_FORECAST_RULE="historical_discount",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
routes<-data.frame(id=c("U_al","U_exal","U_al_structured","U_exal_structured","U_exal_p05","U_exal_p95"),
  family=c("al","exal","al","exal","exal","exal"),
  probability=c(.5,.5,.5,.5,.05,.95),factor=c("legacy","legacy","structured_ig","structured_ig","structured_ig","structured_ig"))
core<-c("OptimalModelSLexAL.r","kalman.cpp","sampling_exal.cpp","sampling_truncnorm.cpp",
  "R/unified/covariate_state_spec.R","R/unified/univar_quantile_direct.R",
  "R/unified/families/shared_input_helpers.R","R/unified/univar_legacy_scale_contract.R",
  "scripts/prepare_quantile_audit_fixtures.py","scripts/run_quantile_audit_integration.R",
  "scripts/run_direct_univar_extension_checks.R")
core<-unique(c(core,file.path("R/model_audit",list.files(file.path(root,"R/model_audit"),pattern="^quantile_.*\\.R$"))))
core<-core[file.exists(file.path(root,core))]
manifest<-list(scope="deterministic synthetic U AL/exAL direct-plus-transfer qualification",
  history_rows=48L,forecast_horizons=c(12L,8L),draws=64L,iteration_cap=4L,
  production_qualification=FALSE,convergence_claim=FALSE,controls=as.list(controls),routes=routes,
  R=unclass(R.version),source_sha256=stats::setNames(lapply(core,function(path)digest::digest(file=file.path(root,path),algo="sha256")),core))
jsonlite::write_json(manifest,file.path(out,"manifest.json"),pretty=TRUE,auto_unbox=TRUE)
results<-list()
for (i in seq_len(nrow(routes))) {
  route<-routes[i,]; route_out<-file.path(out,route$id); log<-file.path(out,paste0(route$id,".log"))
  started<-Sys.time()
  oldwd<-getwd();setwd(root)
  status<-system2(file.path(R.home("bin"),"Rscript"),
    c(shQuote(file.path(root,"scripts/run_quantile_audit_integration.R")),"U",route$family,"sample",shQuote(fixture),shQuote(route_out),as.character(route$probability),"short",route$factor),
    env=paste(names(controls),controls,sep="="),stdout=log,stderr=log)
  setwd(oldwd)
  evidence<-jsonlite::read_json(file.path(route_out,"evidence.json"),simplifyVector=FALSE)
  required<-c("adapter.qualification","route.sample","route.save_reload")
  if(route$factor=="structured_ig") required<-c(required,"factor.actual_save_reload_identity")
  statuses<-stats::setNames(vapply(evidence$rows,function(x)x$status,""),vapply(evidence$rows,function(x)x$id,""))
  if(status!=0L || !all(required%in%names(statuses)) || any(statuses[required]!="pass"))
    stop("Actual bounded U route failed; inspect ",log)
  e<-new.env(parent=baseenv());file<-file.path(route_out,"fit.RData");nms<-load(file,e)
  theta<-get(nms[startsWith(nms,"new.theta.out_")],e);meta<-theta$covariate_state;d<-meta$state_spec$state_dim
  stopifnot(identical(meta$specification_id,"direct_transfer_v1"),identical(meta$forecast_rule,"historical_discount"),
    identical(dim(theta$sm),c(d,48L)),length(meta$state_spec$idx_beta)==2L,
    identical(dim(meta$FF_future),c(d,1L,12L)),all(is.finite(c(theta$sm,theta$sC,theta$exps2))))
  reconstructed<-vapply(seq_len(48L),function(t){F<-meta$FF_history[,1L,t];drop(t(F)%*%theta$sC[,,t]%*%F)},0)
  error<-max(abs(drop(theta$exps2)-drop(theta$exps)^2-reconstructed));stopifnot(error<1e-8)
  sigma<-get(nms[startsWith(nms,"samp.sigma_")],e);gamma<-get(nms[startsWith(nms,"samp.gamma_")],e)
  samples<-get(nms[startsWith(nms,"samp.theta_")],e);post<-get(nms[startsWith(nms,"samp.post.pred_")],e)
  stopifnot(all(is.finite(c(samples,post,sigma,gamma))),all(sigma>0))
  if(route$family=="al")stopifnot(all(gamma==0))
  moments<-univar_quantile_direct_forecast_moments(meta,theta$sm[,48L],theta$sC[,,48L])
  stopifnot(all(is.finite(moments$location)),all(moments$location_variance>0))
  exit<-readRDS(file.path(route_out,"loop_exit.rds"));stopifnot(exit$iter==4L,isTRUE(exit$FLAG))
  results[[i]]<-list(route=route$id,state_dim=d,history_rows=48L,horizon=12L,samples=dim(samples)[3L],
    capped_iterations=exit$iter,converged=FALSE,maximum_residual_moment_error=error,
    minimum_covariance_eigenvalue=min(vapply(seq_len(48L),function(t)min(eigen(theta$sC[,,t],symmetric=TRUE,only.values=TRUE)$values),0)),
    output_bytes=file.info(file)$size,complete_saved_state=TRUE,forecast_rule=meta$forecast_rule,
    elapsed_seconds=as.numeric(difftime(Sys.time(),started,units="secs")),actual_finite_sample_save_reload=TRUE)
  jsonlite::write_json(list(scope=manifest$scope,complete=i==nrow(routes),results=results),
    file.path(out,"saved_output_checks.json"),pretty=TRUE,auto_unbox=TRUE,digits=16)
  cat(route$id,": passed bounded sample/save/readback; capped at four iterations\n")
}
